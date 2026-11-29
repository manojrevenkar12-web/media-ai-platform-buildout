"""Run every design on the same orders and score delivered work against the true quality."""

from __future__ import annotations

import math
from collections import Counter, defaultdict

import numpy as np

from mapb.paths import load
from mapb.platform import decide, fleet, route
from mapb.platform.evaluate import adaptive, estimate
from mapb.world.generate import Raters, World, generate

DESIGNS = {
    "vendor_only": {"policy": "vendor_only", "eval": "none", "autoscale": False, "fleet": "none", "edf": True,
                    "gating": True},
    "cheapest_api": {"policy": "cheapest_api", "eval": "none", "autoscale": False, "fleet": "none", "edf": True,
                     "gating": True},
    "self_host_all": {"policy": "self_host_all", "eval": "none", "autoscale": False, "fleet": "average", "edf": False,
                      "gating": True},
    "platform": {"policy": "platform", "eval": "adaptive", "autoscale": True, "fleet": "auto", "edf": True,
                 "gating": True},
    "platform_no_gating": {"policy": "platform", "eval": "adaptive", "autoscale": True, "fleet": "auto", "edf": True,
                           "gating": False},
    "platform_flat_eval": {"policy": "platform", "eval": "flat", "autoscale": True, "fleet": "auto", "edf": True,
                           "gating": True},
    "platform_static_fleet": {"policy": "platform", "eval": "adaptive", "autoscale": False, "fleet": "average",
                              "edf": True, "gating": True},
    "platform_fifo": {"policy": "platform", "eval": "adaptive", "autoscale": True, "fleet": "auto", "edf": False,
                      "gating": True},
}
LABELS = {
    "vendor_only": "Status quo: everything through the current vendor",
    "cheapest_api": "Cheapest API for every service",
    "self_host_all": "Self-host everything on a fixed fleet",
    "platform": "Platform: eval-gated routing, autoscaling, deadline-first scheduling",
    "platform_no_gating": "Platform, routing on point estimates (ablation)",
    "platform_flat_eval": "Platform, same 20 ratings in every cell (ablation)",
    "platform_static_fleet": "Platform, fixed fleet sized to the first week's average (ablation)",
    "platform_fifo": "Platform, first come first served (ablation)",
}


def static_size(works: list[fleet.Work], cfg: dict, how: str) -> int:
    """Fleet size from the first week of orders (history), as an operator would size it."""
    per_hour = Counter()
    for w in works:
        if w.arrival < 24 * 7:
            per_hour[w.arrival] += w.gpu_seconds
    vals = np.array([per_hour.get(h, 0.0) for h in range(24 * 7)])
    level = vals.mean() if how == "average" else np.percentile(vals, 95)
    return max(cfg["gpu"]["min_gpus"], math.ceil(level / 3600 / cfg["gpu"]["target_utilisation"]))


def run_world(split: str, seed: int, designs: dict | None = None) -> dict:
    world = generate(split, seed)
    w, cfg, team_cfg = load("world"), load("platform"), load("team")
    services, contents = w["services"], w["contents"]
    options = {lang: world.options(lang) for lang in world.languages}
    history: Counter = Counter()  # first week of orders, as the platform team would see them
    for j in world.jobs:
        if j.hour < 24 * 7:
            for st in j.steps:
                history[(st, j.lang, j.content)] += j.minutes * 52
    raters = Raters(world)
    evals = {
        "flat": estimate(raters, services, options, contents, cfg["evaluation"]["samples_per_cell"]),
        "adaptive": adaptive(raters, services, options, contents, history, cfg),
    }
    mix: dict = defaultdict(Counter)
    for j in world.jobs:
        for st in j.steps:
            mix[(st, j.lang)][j.content] += j.minutes
    out = {"world": world, "designs": {}, "eval_samples": {k: v[1] for k, v in evals.items()}}
    for name, d in (designs or DESIGNS).items():
        est, samples = evals[d["eval"]] if d["eval"] != "none" else (evals["flat"][0], 0)
        routing = route.by_policy(d["policy"], est, services, options, contents, cfg, gating=d["gating"])
        works = []
        for j in world.jobs:
            gpu, api = 0.0, Counter()
            for s in j.steps:
                o = routing[(s, j.lang, j.content)]
                if o in ("open", "tuned"):
                    gpu += j.minutes * cfg["gpu"]["seconds_per_media_minute"][s]
                else:
                    api[o] += j.minutes
            works.append(fleet.Work(j.id, j.deadline, j.hour, gpu, dict(api)))
        uses_gpu = any(x.gpu_seconds > 0 for x in works)
        size = 0 if not uses_gpu else (static_size(works, cfg, d["fleet"]) if d["fleet"] in ("average", "peak") else 0)
        res = fleet.run(works, world.hours, cfg, d["autoscale"] and uses_gpu, size, d["edf"])
        out["designs"][name] = score(world, routing, res, cfg, team_cfg, est, mix, options, services, samples)
        out["designs"][name]["label"] = LABELS[name]
    return out


def score(world: World, routing, res, cfg, team_cfg, est, mix, options, services, samples: int) -> dict:
    fees = pe_eur = pe_min = minutes = regressed = 0.0
    by_opt: dict[str, Counter] = defaultdict(Counter)
    late = rush_late = rush_n = 0
    for j in world.jobs:
        minutes += j.minutes
        for s in j.steps:
            o = routing[(s, j.lang, j.content)]
            q = world.quality[(s, o, j.lang, j.content)]
            u = route.unit_cost(s, o, q, cfg)
            pe_eur += u["post_edit"] * j.minutes
            pe_min += u["post_edit_minutes"] * j.minutes
            if o in ("vendor", "api_b"):
                fees += cfg["prices"][o][s] * j.minutes
            by_opt[s][o] += j.minutes
            if q < world.quality[(s, "vendor", j.lang, j.content)] - cfg["evaluation"]["non_inferiority_margin"]:
                regressed += j.minutes
        done = res.finished.get(j.id, 10**9)
        late += done > j.deadline
        if j.rush:
            rush_n += 1
            rush_late += done > j.deadline
    gpu_eur = res.gpu_hours * cfg["gpu"]["eur_per_hour"]
    self_hosted = sorted({s for s in services if any(o in ("open", "tuned") for o in by_opt[s])})
    vendor_cost = {s: sum(by_opt[s].values()) * cfg["prices"]["vendor"][s] for s in services}
    savings = {s: (vendor_cost[s] - by_opt[s].get("vendor", 0) * cfg["prices"]["vendor"][s]) * 365 / 28
               for s in services}
    team = decide.team_plan(self_hosted, savings, team_cfg) if self_hosted else {"hires": [], "annual_cost": 0}
    team_eur = team["annual_cost"] * 28 / 365
    eval_eur = samples * cfg["evaluation"]["eur_per_sample"]
    total = fees + gpu_eur + pe_eur + team_eur + eval_eur
    n = len(world.jobs)
    return {
        "media_minutes": round(minutes),
        "eur_per_media_minute": round(total / minutes, 3),
        "fees_per_min": round(fees / minutes, 3),
        "gpu_per_min": round(gpu_eur / minutes, 3),
        "post_edit_per_min": round(pe_eur / minutes, 3),
        "team_per_min": round(team_eur / minutes, 3),
        "eval_per_min": round(eval_eur / minutes, 3),
        "eval_samples": samples,
        "post_edit_hours_per_1k_min": round(1000 * pe_min / 60 / minutes, 1),
        "late_share": round(late / n, 4),
        "rush_late_share": round(rush_late / max(1, rush_n), 4),
        "gpu_utilisation": round(res.busy_gpu_hours / res.gpu_hours, 3) if res.gpu_hours else None,
        "peak_gpus": max(res.gpus_by_hour) if res.gpus_by_hour else 0,
        "regressed_share": round(regressed / max(1.0, sum(sum(v.values()) for v in by_opt.values())), 4),
        "vendor_exit": decide.vendor_exit({s: dict(v) for s, v in by_opt.items()}, 28, cfg),
        "team": team,
        "self_hosted": self_hosted,
        "scorecard": decide.scorecard(est, options, services, mix, cfg),
        "annual_run_rate_eur": round(total * 365 / 28),
    }

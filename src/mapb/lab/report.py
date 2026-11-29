"""Run the splits, write the reports and the held-out lock, and render the README results block."""

from __future__ import annotations

import hashlib
import json
from statistics import mean

from mapb.lab.run import DESIGNS, LABELS, run_world
from mapb.paths import REPORTS, ROOT, load

NUMERIC = ["eur_per_media_minute", "fees_per_min", "gpu_per_min", "post_edit_per_min", "eval_per_min", "team_per_min",
           "post_edit_hours_per_1k_min", "late_share", "rush_late_share", "gpu_utilisation", "peak_gpus",
           "regressed_share", "annual_run_rate_eur", "media_minutes", "eval_samples"]


def run_split(split: str) -> dict:
    seeds = load("world")["splits"][split]["seeds"]
    runs = [run_world(split, s) for s in seeds]
    designs = {}
    for name in DESIGNS:
        rows = [r["designs"][name] for r in runs]
        agg = {}
        for k in NUMERIC:
            vals = [row[k] for row in rows if row[k] is not None]
            agg[k] = round(mean(vals), 4) if vals else None
        agg["label"] = LABELS[name]
        designs[name] = agg
    p = runs[0]["designs"]["platform"]
    return {"split": split, "seeds": seeds, "languages": list(runs[0]["world"].languages), "designs": designs,
            "platform_first_seed": {k: p[k] for k in ("scorecard", "team", "vendor_exit", "self_hosted")}}


def digest(result: dict) -> str:
    return hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()


def write(split: str) -> dict:
    REPORTS.mkdir(exist_ok=True)
    result = run_split(split)
    (REPORTS / f"{split}.json").write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")
    return result


def lock_heldout() -> str:
    lock = REPORTS / "heldout.lock"
    if lock.exists():
        raise SystemExit("reports/heldout.lock exists: the held-out worlds have been run. Use `mapb lock check`.")
    result = write("heldout")
    h = digest(result)
    lock.write_text(h + "\n")
    return h


def check_lock() -> bool:
    lock = REPORTS / "heldout.lock"
    if not lock.exists():
        raise SystemExit("no reports/heldout.lock yet")
    return digest(run_split("heldout")) == lock.read_text().strip()


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{100 * x:.1f}%"


def table(result: dict) -> str:
    rows = ["| Design | EUR per media minute | of which post-editing | Minutes below vendor quality | Jobs late | "
            "Rush jobs late | GPU utilisation | Annual run-rate |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name in DESIGNS:
        d = result["designs"][name]
        bold = "**" if name == "platform" else ""
        rows.append(f"| {bold}{d['label']}{bold} | {d['eur_per_media_minute']:.2f} | {d['post_edit_per_min']:.2f} | "
                    f"{_pct(d['regressed_share'])} | {_pct(d['late_share'])} | {_pct(d['rush_late_share'])} | "
                    f"{_pct(d['gpu_utilisation'])} | EUR {d['annual_run_rate_eur'] / 1e6:.1f}M |")
    return "\n".join(rows)


def scorecard_table(result: dict) -> str:
    rows = ["| Service | Language | Call | Estimated saving | Content types still open |", "|---|---|---|---:|---|"]
    for r in result["platform_first_seed"]["scorecard"]:
        rows.append(f"| {r['service'].upper()} | {r['lang']} | {r['call']} | {_pct(r['estimated_saving_share'])} | "
                    f"{', '.join(r['evaluate_more']) or '—'} |")
    return "\n".join(rows)


def render_block(dev: dict, held: dict | None) -> str:
    v, p = dev["designs"]["vendor_only"], dev["designs"]["platform"]
    out = ["<!-- results:start -->", "",
           f"Simulated. Dev worlds (seeds {dev['seeds']}, languages {', '.join(dev['languages'])}): the platform "
           f"costs **EUR {p['eur_per_media_minute']:.2f}** per media minute against EUR "
           f"{v['eur_per_media_minute']:.2f} for the vendor "
           f"(**{100 * (p['eur_per_media_minute'] / v['eur_per_media_minute'] - 1):+.0f}%**), with "
           f"{_pct(p['regressed_share'])} of minutes below vendor quality and {_pct(p['late_share'])} of jobs late.",
           "", "### Dev worlds", "", table(dev), ""]
    if held:
        hv, hp = held["designs"]["vendor_only"], held["designs"]["platform"]
        out += ["### Held-out worlds (run once, locked in `reports/heldout.lock`)", "",
                f"Seeds {held['seeds']}; languages {', '.join(held['languages'])} (three without a fine-tuned model); "
                "a three-day order spike at three times the normal load. The platform: EUR "
                f"{hp['eur_per_media_minute']:.2f} against EUR {hv['eur_per_media_minute']:.2f} "
                f"({100 * (hp['eur_per_media_minute'] / hv['eur_per_media_minute'] - 1):+.0f}%).", "", table(held), ""]
        ve = held["platform_first_seed"]["vendor_exit"]
        out += ["### Vendor exit (held-out, first seed)", "",
                f"Annual vendor spend EUR {ve['annual_vendor_before'] / 1e6:.1f}M today, EUR "
                f"{ve['annual_vendor_after'] / 1e6:.1f}M after routing. {ve['advice']}", ""]
    ve = dev["platform_first_seed"]["vendor_exit"]
    team = dev["platform_first_seed"]["team"]
    out += ["### Vendor exit (dev, first seed)", "",
            f"Annual vendor spend EUR {ve['annual_vendor_before'] / 1e6:.1f}M today, EUR "
            f"{ve['annual_vendor_after'] / 1e6:.1f}M after routing. {ve['advice']}", "",
            "### Team plan from zero (dev, first seed)", "",
            "| Month | Role | Location | Annual cost |", "|---:|---|---|---:|"]
    where = {"us": "US", "germany": "Germany"}
    out += [f"| {h['start_month']} | {h['role'].replace('_', ' ')} | {where[h['location']]} | EUR {h['cost']:,} |"
            for h in team["hires"]]
    out += ["", f"Team cost EUR {team['annual_cost']:,} a year, included in the platform's cost per minute.", "",
            "### Build, buy or partner (dev, first seed)", "", scorecard_table(dev), "", "<!-- results:end -->"]
    return "\n".join(out)


def update_readme() -> None:
    dev = json.loads((REPORTS / "dev.json").read_text())
    hp = REPORTS / "heldout.json"
    held = json.loads(hp.read_text()) if hp.exists() else None
    readme = ROOT / "README.md"
    text = readme.read_text()
    a, b = text.index("<!-- results:start -->"), text.index("<!-- results:end -->") + len("<!-- results:end -->")
    readme.write_text(text[:a] + render_block(dev, held) + text[b:])

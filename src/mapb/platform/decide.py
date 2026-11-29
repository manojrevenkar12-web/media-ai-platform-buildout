"""What a platform director hands to leadership: build-buy-partner calls, the vendor exit, and the team to hire.

Everything here uses estimates and observed orders, never the truth.
"""

from __future__ import annotations

import math
from collections import Counter

from mapb.platform.evaluate import Estimate, proven_not_worse
from mapb.platform.route import unit_cost

CALL = {"vendor": "keep the vendor", "api_b": "buy: alternative API", "open": "build: self-host open model",
        "tuned": "build: self-host fine-tuned model"}


def scorecard(est: dict[tuple, Estimate], options: dict[str, list[str]], services: list[str],
              mix: dict[tuple[str, str], Counter], cfg: dict) -> list[dict]:
    """Per service and language: the cheapest proven option for each content type, summarised as the call that
    carries most minutes, plus the content types where a cheaper option is still open (not proven either way)."""
    margin = cfg["evaluation"]["non_inferiority_margin"]
    rows = []
    for lang, opts in options.items():
        for s in services:
            w = mix.get((s, lang), Counter())
            total = sum(w.values()) or 1
            minutes_by_choice: Counter = Counter()
            still_open = []
            eur_now = eur_after = 0.0
            for c, n in w.items():
                base = est[(s, "vendor", lang, c)]
                v_cost = unit_cost(s, "vendor", base.mean, cfg)["total"]
                best, best_cost, open_here = "vendor", v_cost, False
                for o in opts:
                    k = (s, o, lang, c)
                    if o == "vendor" or k not in est:
                        continue
                    e = est[k]
                    cost = unit_cost(s, o, e.mean, cfg)["total"]
                    if proven_not_worse(e, base, margin):
                        if cost < best_cost:
                            best, best_cost = o, cost
                    elif cost < v_cost and (e.mean - base.mean) + 1.645 * math.hypot(e.se, base.se) >= -margin:
                        open_here = True
                if open_here and best == "vendor":
                    still_open.append(c)
                minutes_by_choice[best] += n
                eur_now += v_cost * n
                eur_after += best_cost * n
            choice, n = minutes_by_choice.most_common(1)[0]
            rows.append({"service": s, "lang": lang, "minutes": round(total), "choice": choice,
                         "call": f"{CALL[choice]} ({100 * n / total:.0f}% of minutes)",
                         "estimated_saving_share": round(1 - eur_after / max(eur_now, 1e-9), 3),
                         "evaluate_more": still_open})
    return rows


def vendor_exit(minutes_by_option: dict[str, dict[str, float]], days: int, cfg: dict) -> dict:
    """minutes_by_option: service -> option -> media minutes routed in the period."""
    fees = cfg["prices"]["vendor"]
    before = sum(sum(v.values()) * fees[s] for s, v in minutes_by_option.items()) * 365 / days
    after = sum(v.get("vendor", 0.0) * fees[s] for s, v in minutes_by_option.items()) * 365 / days
    share = {s: round(v.get("vendor", 0.0) / max(1.0, sum(v.values())), 3) for s, v in minutes_by_option.items()}
    minimum = cfg["vendor_contract"]["minimum_annual_eur"]
    if after < minimum:
        advice = (f"Projected vendor spend falls below the EUR {minimum:,.0f} minimum: renegotiate to a usage-based "
                  f"tier at least {cfg['vendor_contract']['notice_days']} days before renewal, then move traffic in "
                  "phases (shadow, 10%, 50%, 100% per language) once each cell is proven.")
    else:
        advice = "Vendor spend stays above the minimum commitment; keep the contract and revisit at renewal."
    return {"annual_vendor_before": round(before), "annual_vendor_after": round(after), "vendor_share": share,
            "advice": advice}


def team_plan(self_hosted: list[str], savings: dict[str, float], cfg_team: dict) -> dict:
    """Hiring order: shared platform roles first (nothing self-hosted runs without them), then the applied roles in
    order of the annual savings they unlock."""
    roles = cfg_team["roles"]
    needed: list[str] = []
    for s in sorted(self_hosted, key=lambda s: -savings.get(s, 0.0)):
        for r in cfg_team["needs"][s]:
            if r not in needed:
                needed.append(r)
    shared = [r for r in needed if "fleet" in roles[r]["unlocks"] or "registry" in roles[r]["unlocks"]]
    order = shared + [r for r in needed if r not in shared]
    plan, month = [], 1
    for i, r in enumerate(order):
        where = "germany" if i < math.ceil(len(order) * cfg_team["locations"]["germany"]) else "us"
        plan.append({"role": r, "start_month": month, "location": where, "cost": roles[r]["cost"]})
        month += 1 if i % 2 else 0
    return {"hires": plan, "annual_cost": sum(roles[r]["cost"] for r in order)}

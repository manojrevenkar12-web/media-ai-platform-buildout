"""Which option serves each service, language and content type. The cost of an option is its fee or its GPU time
plus the human post-editing its quality leaves behind."""

from __future__ import annotations

from mapb.platform.evaluate import Estimate, proven_not_worse


def unit_cost(service: str, option: str, quality: float, cfg: dict) -> dict:
    if option in ("vendor", "api_b"):
        fee = cfg["prices"][option][service]
    else:
        fee = cfg["gpu"]["seconds_per_media_minute"][service] / 3600 * cfg["gpu"]["eur_per_hour"]
    pe_min = max(0.0, 100 - quality) * cfg["post_edit"]["per_point"][service]
    pe = pe_min / 60 * cfg["post_edit"]["linguist_eur_per_hour"]
    return {"fee": fee, "post_edit": pe, "post_edit_minutes": pe_min, "total": fee + pe}


def by_policy(policy: str, est: dict[tuple, Estimate] | None, services: list[str], options: dict[str, list[str]],
              contents: list[str], cfg: dict, gating: bool = True) -> dict[tuple, str]:
    """(service, lang, content) -> option."""
    out = {}
    for lang, opts in options.items():
        for s in services:
            for c in contents:
                if policy == "vendor_only":
                    out[(s, lang, c)] = "vendor"
                elif policy == "cheapest_api":
                    out[(s, lang, c)] = min(("vendor", "api_b"), key=lambda o: cfg["prices"][o][s])
                elif policy == "self_host_all":
                    out[(s, lang, c)] = "tuned" if "tuned" in opts else "open"
                else:
                    base = est[(s, "vendor", lang, c)]
                    best, best_cost = "vendor", unit_cost(s, "vendor", base.mean, cfg)["total"]
                    for o in opts:
                        if o == "vendor" or (s, o, lang, c) not in est:
                            continue
                        e = est[(s, o, lang, c)]
                        if gating and not proven_not_worse(e, base, cfg["evaluation"]["non_inferiority_margin"]):
                            continue
                        cost = unit_cost(s, o, e.mean, cfg)["total"]
                        if cost < best_cost:
                            best, best_cost = o, cost
                    out[(s, lang, c)] = best
    return out

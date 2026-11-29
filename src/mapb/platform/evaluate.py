"""Quality estimates per service, option, language and content type, from a budget of human-rated samples."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol


class Raters(Protocol):
    def rate(self, service: str, option: str, lang: str, content: str, n: int) -> list[float]: ...


@dataclass
class Estimate:
    mean: float
    se: float
    n: int


def estimate(raters: Raters, services: list[str], options: dict[str, list[str]], contents: list[str],
             n: int) -> tuple[dict, int]:
    """options: lang -> options available there. Returns ({(service, option, lang, content): Estimate}, samples)."""
    table, used = {}, 0
    for lang, opts in options.items():
        for s in services:
            for o in opts:
                for c in contents:
                    xs = raters.rate(s, o, lang, c, n)
                    if not xs:
                        continue
                    m = sum(xs) / len(xs)
                    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / max(1, len(xs) - 1))
                    table[(s, o, lang, c)] = Estimate(m, sd / math.sqrt(len(xs)), len(xs))
                    used += len(xs)
    return table, used


def _est(xs: list[float]) -> Estimate:
    m = sum(xs) / len(xs)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / max(1, len(xs) - 1))
    return Estimate(m, sd / math.sqrt(len(xs)), len(xs))


def adaptive(raters: Raters, services: list[str], options: dict[str, list[str]], contents: list[str],
             annual_minutes: dict[tuple[str, str, str], float], cfg: dict) -> tuple[dict, int]:
    """Spend rating budget where a decision is worth money.

    Start every cell at `initial` samples. Then, per service, language and content type, take the cheapest
    challenger to the vendor that is neither proven nor proven worse, and rate `batch` more samples of it (and of
    the vendor) while the annual saving it would unlock is worth at least `value_multiple` times the batch's cost
    and the cell is below `max_samples`. A challenger proven worse is dropped and the next one is tried.
    """
    from mapb.platform.route import unit_cost  # local import: route imports this module

    ev = cfg["evaluation"]
    margin, batch, cap = ev["non_inferiority_margin"], ev["batch"], ev["max_samples"]
    n: dict[tuple, int] = {}
    table: dict[tuple, Estimate] = {}

    def draw(key: tuple, k: int) -> None:
        xs = raters.rate(*key, k)
        if xs:
            n[key], table[key] = len(xs), _est(xs)

    for lang, opts in options.items():
        for s in services:
            for o in opts:
                for c in contents:
                    draw((s, o, lang, c), ev["initial"])
    changed = True
    while changed:
        changed = False
        for lang, opts in options.items():
            for s in services:
                for c in contents:
                    vk = (s, "vendor", lang, c)
                    base = table[vk]
                    v_cost = unit_cost(s, "vendor", base.mean, cfg)["total"]
                    live = []
                    for o in opts:
                        k = (s, o, lang, c)
                        if o == "vendor" or k not in table:
                            continue
                        e = table[k]
                        diff, se = e.mean - base.mean, math.sqrt(e.se**2 + base.se**2)
                        if diff + 1.645 * se < -margin:
                            continue  # proven worse
                        saving = (v_cost - unit_cost(s, o, e.mean, cfg)["total"]) * annual_minutes.get((s, lang, c), 0)
                        if saving > 0:
                            live.append((-saving, o, proven_not_worse(e, base, margin)))
                    if not live:
                        continue
                    live.sort()
                    neg_saving, o, proven = live[0]
                    k = (s, o, lang, c)
                    if proven or n[k] >= cap or -neg_saving < ev["value_multiple"] * 2 * batch * ev["eur_per_sample"]:
                        continue
                    draw(k, min(cap, n[k] + batch))
                    if n[vk] < n[k]:
                        draw(vk, n[k])
                    changed = True
    return table, sum(n.values())


def proven_not_worse(a: Estimate, b: Estimate, margin: float, z: float = 1.645) -> bool:
    """True if option a is shown (one-sided 95%) to be at most `margin` points worse than b."""
    diff, se = a.mean - b.mean, math.sqrt(a.se**2 + b.se**2)
    return diff - z * se >= -margin

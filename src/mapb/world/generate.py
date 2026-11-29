"""The simulated localisation business: jobs arriving, and the true quality of every model option.

The platform sees jobs (as a customer order would describe them) and noisy human ratings, never the truth.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import numpy as np

from mapb.paths import load

STEPS = {"subtitle": ["asr", "mt"], "dubbing": ["asr", "mt", "tts"]}


@dataclass
class Job:
    id: str
    hour: int  # arrival hour
    minutes: float  # media minutes
    kind: str  # subtitle or dubbing
    rush: bool
    deadline: int  # hour by which it must be delivered
    lang: str
    content: str

    @property
    def steps(self) -> list[str]:
        return STEPS[self.kind]


@dataclass
class World:
    split: str
    seed: int
    hours: int
    jobs: list[Job]
    languages: list[str]
    quality: dict[tuple[str, str, str, str], float]  # (service, option, lang, content) -> true quality

    def options(self, lang: str) -> list[str]:
        return [o for o in ("vendor", "api_b", "open", "tuned") if ("mt", o, lang, "drama") in self.quality]


def _u(*key) -> float:
    h = hashlib.sha256("|".join(map(str, key)).encode()).digest()
    return int.from_bytes(h[:8], "big") / 2**64


def true_quality(w: dict, languages: list[str]) -> dict:
    q = w["quality"]
    out = {}
    for opt, base in q["base"].items():
        for lang in languages:
            if lang not in q["language"][opt]:
                continue  # no fine-tuned model for this language
            for s in w["services"]:
                for c in w["contents"]:
                    noise = (_u(s, opt, lang, c) - 0.5) * 2 * q["cell_noise_sd"] * 1.7
                    out[(s, opt, lang, c)] = round(base[s] + q["language"][opt][lang] + q["content"][s][c] + noise, 2)
    return out


def generate(split: str, seed: int) -> World:
    w = load("world")
    spec = w["splits"][split]
    rng = np.random.default_rng([seed, {"dev": 0, "heldout": 1}[split], 3])
    langs, lp = list(spec["languages"]), np.array(list(spec["languages"].values()))
    contents, cp = list(w["load"]["content_mix"]), np.array(list(w["load"]["content_mix"].values()))
    L = w["load"]
    jobs, hours = [], w["days"] * 24
    for h in range(hours):
        day = h // 24
        rate = L["jobs_per_hour"] * L["daily_shape"][h % 24]
        for sp in spec["spikes"]:
            if sp["from_day"] <= day < sp["to_day"]:
                rate *= sp["factor"]
        for _ in range(int(rng.poisson(rate))):
            kind = "dubbing" if rng.random() < L["dubbing_share"] else "subtitle"
            rush = rng.random() < L["rush_share"]
            lo, hi = L["deadline_hours"]["rush" if rush else kind]
            jobs.append(Job(f"{split[0]}{seed}-{len(jobs):06d}", h, round(max(3.0, rng.normal(**_mv(L))), 1), kind,
                            rush, h + int(rng.integers(lo, hi + 1)), langs[int(rng.choice(len(langs), p=lp))],
                            contents[int(rng.choice(len(contents), p=cp))]))
    return World(split, seed, hours, jobs, langs, true_quality(w, langs))


def _mv(L: dict) -> dict:
    return {"loc": L["minutes"]["mean"], "scale": L["minutes"]["sd"]}


class Raters:
    """Human raters scoring sample outputs. Each rating is the true quality plus rater noise."""

    def __init__(self, world: World):
        self.w = world
        self.sd = load("world")["rater_noise_sd"]

    def rate(self, service: str, option: str, lang: str, content: str, n: int) -> list[float]:
        q = self.w.quality.get((service, option, lang, content))
        if q is None:
            return []
        rng = np.random.default_rng(int(_u(self.w.seed, service, option, lang, content, "rate") * 2**62))
        return [float(x) for x in np.clip(rng.normal(q, self.sd, size=n), 0, 100)]

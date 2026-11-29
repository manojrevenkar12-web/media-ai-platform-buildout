import math

from mapb.paths import load
from mapb.platform.evaluate import Estimate, adaptive, estimate, proven_not_worse


class FakeRaters:
    """Deterministic ratings around a fixed truth; asking for more returns the same first samples plus new ones."""

    def __init__(self, truth, sd=8.0):
        self.truth, self.sd = truth, sd

    def rate(self, s, o, lang, c, n):
        q = self.truth.get((s, o, lang, c))
        if q is None:
            return []
        return [q + self.sd * math.sin(i * 1.7 + hash((s, o, lang, c)) % 7) for i in range(n)]


def test_proven_not_worse_needs_both_mean_and_precision():
    vendor = Estimate(85, 0.5, 300)
    assert proven_not_worse(Estimate(85, 0.4, 300), vendor, 1.5)
    assert not proven_not_worse(Estimate(85, 2.0, 20), vendor, 1.5)  # same mean, too noisy
    assert not proven_not_worse(Estimate(80, 0.1, 999), vendor, 1.5)  # precise, but worse


def test_flat_estimate_counts_samples():
    truth = {("mt", "vendor", "de", "drama"): 84, ("mt", "open", "de", "drama"): 82}
    table, used = estimate(FakeRaters(truth), ["mt"], {"de": ["vendor", "open", "tuned"]}, ["drama"], 20)
    assert used == 40 and set(table) == set(truth)


def test_adaptive_spends_where_the_money_is():
    cfg = load("platform")
    truth = {}
    for c in ("big", "small"):
        truth[("tts", "vendor", "de", c)] = 85
        truth[("tts", "tuned", "de", c)] = 85  # equal quality, far cheaper: worth proving
    minutes = {("tts", "de", "big"): 2_000_000, ("tts", "de", "small"): 100}
    table, used = adaptive(FakeRaters(truth), ["tts"], {"de": ["vendor", "tuned"]}, ["big", "small"], minutes, cfg)
    assert table[("tts", "tuned", "de", "big")].n > table[("tts", "tuned", "de", "small")].n
    assert table[("tts", "tuned", "de", "small")].n == cfg["evaluation"]["initial"]
    assert used <= 4 * cfg["evaluation"]["max_samples"]

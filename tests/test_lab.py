import pytest

pytestmark = pytest.mark.pipeline


def test_platform_beats_status_quo_without_regressions(dev1):
    d = dev1["designs"]
    assert d["platform"]["eur_per_media_minute"] < d["vendor_only"]["eur_per_media_minute"]
    assert d["platform"]["regressed_share"] == 0 and d["platform"]["late_share"] == 0


def test_ablations_show_what_each_part_does(dev1):
    d = dev1["designs"]
    assert d["platform_no_gating"]["regressed_share"] > 0  # cheaper on paper, worse for viewers
    assert d["platform_flat_eval"]["eur_per_media_minute"] > d["platform"]["eur_per_media_minute"]
    assert d["cheapest_api"]["regressed_share"] > 0.5


def test_costs_add_up(dev1):
    p = dev1["designs"]["platform"]
    parts = sum(p[k] for k in ("fees_per_min", "gpu_per_min", "post_edit_per_min", "eval_per_min", "team_per_min"))
    assert abs(parts - p["eur_per_media_minute"]) < 0.01


def test_world_is_reproducible():
    from mapb.world.generate import generate

    a, b = generate("dev", 1), generate("dev", 1)
    assert [j.minutes for j in a.jobs[:50]] == [j.minutes for j in b.jobs[:50]]

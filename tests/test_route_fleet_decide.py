from collections import Counter

from mapb.paths import load
from mapb.platform import decide, fleet
from mapb.platform.evaluate import Estimate
from mapb.platform.route import by_policy, unit_cost

CFG, TEAM = load("platform"), load("team")


def test_unit_cost_adds_post_editing_for_lower_quality():
    hi, lo = unit_cost("mt", "vendor", 90, CFG), unit_cost("mt", "vendor", 80, CFG)
    assert lo["fee"] == hi["fee"] and lo["post_edit"] > hi["post_edit"]
    assert unit_cost("mt", "open", 84, CFG)["fee"] < unit_cost("mt", "vendor", 84, CFG)["fee"]


def test_gate_keeps_vendor_until_the_challenger_is_proven():
    est = {("mt", "vendor", "ko", "drama"): Estimate(81, 0.5, 300),
           ("mt", "open", "ko", "drama"): Estimate(80, 2.0, 20)}
    args = (est, ["mt"], {"ko": ["vendor", "open"]}, ["drama"], CFG)
    assert by_policy("platform", *args)[("mt", "ko", "drama")] == "vendor"
    assert by_policy("platform", *args, gating=False)[("mt", "ko", "drama")] == "open"


def _works(n, hour, deadline, gpu_s):
    return [fleet.Work(f"{hour}-{i}", deadline, hour, gpu_s, {}) for i in range(n)]


def test_deadline_aware_autoscaler_absorbs_a_spike_a_small_fixed_fleet_does_not():
    works = _works(40, 0, 6, 3600 * 4) + _works(40, 10, 16, 3600 * 4)
    auto = fleet.run(works, 24, CFG, autoscale=True, static_gpus=0, edf=True)
    small = fleet.run(_works(40, 0, 6, 3600 * 4) + _works(40, 10, 16, 3600 * 4), 24, CFG, False, 8, True)
    late = lambda r, ws: sum(r.finished[w.job_id] > w.deadline for w in ws)  # noqa: E731
    assert late(auto, works) < late(small, works)


def test_edf_serves_rush_work_first():
    def mix():
        return _works(10, 0, 100, 3600 * 4) + [fleet.Work("rush", 4, 1, 3600 * 4, {})]

    edf = fleet.run(mix(), 10, CFG, autoscale=False, static_gpus=4, edf=True)
    fifo = fleet.run(mix(), 10, CFG, autoscale=False, static_gpus=4, edf=False)
    assert edf.finished["rush"] <= 4 < fifo.finished["rush"]


def test_vendor_exit_flags_the_minimum_commitment():
    low = decide.vendor_exit({"mt": {"vendor": 1000.0, "tuned": 99_000.0}}, 28, CFG)
    high = decide.vendor_exit({"mt": {"vendor": 2_000_000.0}}, 28, CFG)
    assert "minimum" in low["advice"] and "renegotiate" in low["advice"]
    assert "keep the contract" in high["advice"]


def test_team_plan_hires_shared_platform_roles_first():
    plan = decide.team_plan(["mt", "tts"], {"mt": 5e6, "tts": 1e6}, TEAM)
    roles = [h["role"] for h in plan["hires"]]
    assert roles[:3] == ["platform_lead", "mlops_engineer", "sre"]
    assert roles.index("applied_ml_mt") < roles.index("applied_ml_tts")
    assert "applied_ml_asr" not in roles
    assert plan["annual_cost"] == sum(TEAM["roles"][r]["cost"] for r in roles)


def test_scorecard_marks_open_cells():
    est = {("mt", "vendor", "de", "drama"): Estimate(84, 0.4, 300),
           ("mt", "tuned", "de", "drama"): Estimate(85, 2.5, 20)}
    rows = decide.scorecard(est, {"de": ["vendor", "tuned"]}, ["mt"], {("mt", "de"): Counter(drama=100)}, CFG)
    assert rows[0]["choice"] == "vendor" and rows[0]["evaluate_more"] == ["drama"]

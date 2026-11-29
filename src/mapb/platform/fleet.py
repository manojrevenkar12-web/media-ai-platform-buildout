"""Hour-by-hour operation: API providers with capacity limits, a GPU fleet with an autoscaler, and a scheduler
that serves the earliest deadline first (or first come, first served)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class Work:
    job_id: str
    deadline: int
    arrival: int
    gpu_seconds: float
    api_minutes: dict[str, float]
    done_hour: int | None = None
    left_gpu: float = 0.0
    left_api: dict[str, float] = field(default_factory=dict)


@dataclass
class FleetResult:
    finished: dict[str, int]
    gpu_hours: float
    busy_gpu_hours: float
    gpus_by_hour: list[int]
    api_minutes: dict[str, float]


def _deadline_rate(pending: list[Work], ready: int) -> float:
    """GPUs needed from `ready` on so that every pending job can meet its deadline: the largest
    (work due by deadline d) / (hours until d) over all deadlines d."""
    need, cum = 0.0, 0.0
    for w in sorted(pending, key=lambda w: w.deadline):
        cum += w.left_gpu
        need = max(need, cum / 3600 / max(1, w.deadline - ready))
    return need


def run(works: list[Work], hours: int, cfg: dict, autoscale: bool, static_gpus: int, edf: bool) -> FleetResult:
    g = cfg["gpu"]
    pending: list[Work] = []
    by_hour: dict[int, list[Work]] = {}
    for w in works:
        w.left_gpu, w.left_api = w.gpu_seconds, dict(w.api_minutes)
        by_hour.setdefault(w.arrival, []).append(w)
    gpus = static_gpus if not autoscale else g["min_gpus"]
    pipeline: list[tuple[int, int]] = []  # (hour the GPUs become available, how many)
    finished, gpu_hours, busy, trace = {}, 0.0, 0.0, []
    api_used: dict[str, float] = {}
    smoothed = 0.0
    horizon = hours + 24 * 14
    for h in range(horizon):
        new = by_hour.get(h, [])
        pending += new
        if autoscale:
            gpus += sum(n for t, n in pipeline if t == h)
            pipeline = [(t, n) for t, n in pipeline if t > h]
            smoothed = 0.7 * smoothed + 0.3 * sum(w.gpu_seconds for w in new)
            want = math.ceil(max(_deadline_rate(pending, h + g["provision_lag_hours"]), smoothed / 3600)
                             / g["target_utilisation"])
            want = max(g["min_gpus"], min(g["max_gpus"], want))
            inflight = sum(n for _, n in pipeline)
            if want > gpus + inflight:
                pipeline.append((h + g["provision_lag_hours"], want - gpus - inflight))
            elif want < gpus:
                gpus = want
        key = (lambda w: (w.deadline, w.arrival)) if edf else (lambda w: (w.arrival, w.deadline))
        pending.sort(key=key)
        cap = gpus * 3600.0
        used = 0.0
        for w in pending:
            if cap <= 0:
                break
            take = min(cap, w.left_gpu)
            w.left_gpu -= take
            cap -= take
            used += take
        for prov, per_hour in cfg["api_capacity_minutes_per_hour"].items():
            capm = float(per_hour)
            for w in pending:
                need = w.left_api.get(prov, 0.0)
                if need <= 0 or capm <= 0:
                    continue
                take = min(capm, need)
                w.left_api[prov] = need - take
                capm -= take
                api_used[prov] = api_used.get(prov, 0.0) + take
        still = []
        for w in pending:
            if w.left_gpu <= 1e-6 and all(v <= 1e-6 for v in w.left_api.values()):
                finished[w.job_id] = h + 1
            else:
                still.append(w)
        pending = still
        gpu_hours += gpus
        busy += used / 3600
        trace.append(gpus)
        if h >= hours and not pending:
            break
    return FleetResult(finished, gpu_hours, busy, trace, api_used)

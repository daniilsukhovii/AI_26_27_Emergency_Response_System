"""experiments/timing.py helpers (D-25): percentiles, the run grid, the report. No simulation."""
from __future__ import annotations

import math

import pytest

from experiments import timing


def test_percentile_nearest_rank():
    assert timing.percentile([4.0, 1.0, 3.0, 2.0], 50) == 2.0
    assert timing.percentile([1.0, 2.0, 3.0, 4.0], 99) == 4.0
    assert timing.percentile([5.0], 0) == 5.0
    assert timing.percentile([], 50) == 0.0
    with pytest.raises(ValueError):
        timing.percentile([1.0], 101)


def test_build_jobs_runs_csp_modes_per_node_limit_and_greedy_once():
    assert timing.build_jobs([0], [1.0], ["a1", "greedy"], [50, 200], False) == [
        (0, 1.0, "a1", 50, False), (0, 1.0, "a1", 200, False), (0, 1.0, "greedy", None, False)]
    assert len(timing.build_jobs([0, 1], [1.0, 1.3], ["team"], [50], True)) == 4


def _run(mode, nl, scale, wall, completed=True, sim=43_200.0, ref=False):
    return {"day": 0, "scale": scale, "mode": mode, "node_limit": nl, "reference": ref,
            "completed": completed, "error": None, "wall_s": wall, "sim_time": sim,
            "planner_calls": 10, "max_pending": 3, "mean_pending": 1.5, "limit_hits": 1,
            "limit_hit_share": 0.1, "call_p50_s": 0.01, "call_p99_s": 0.2, "call_max_s": 0.3,
            "csp_nodes": 100, "max_team_domain": 4, "max_a1_domain": 2, "peak_rss_mb": 120.0,
            "result_sha256": "ab" * 32}


def test_per_day_estimates_extrapolate_stopped_runs_as_lower_bounds():
    est = timing.per_day_estimates([_run("a1", 50, 1.0, 60.0), _run("a1", 50, 1.0, 900.0, False, 21_600.0)])
    assert est[("a1", 50, False, 1.0)] == ((60.0 + 1800.0) / 2, True)
    est = timing.per_day_estimates([_run("a1", 50, 1.0, 900.0, False, 0.0)])
    assert math.isinf(est[("a1", 50, False, 1.0)][0])


def test_report_core_hours():
    # 3600 s per day at both scales -> 360 day-runs = 360 core-hours; 6 jobs -> 60 h
    text = timing.report([_run("a1", 50, 1.0, 3600.0), _run("a1", 50, 1.3, 3600.0),
                          _run("greedy", None, 1.0, 36.0)], 900.0, 2, "cmd")
    assert "| --a1-kernels, limit 50 | 360.0 | 360.0 h | 60.0 h | 30.0 h |" in text
    assert "| --planner greedy | 3.6 | 3.6 h | 36.0 min | 18.0 min |" in text
    assert "120 MB" in text and "abababababab" in text

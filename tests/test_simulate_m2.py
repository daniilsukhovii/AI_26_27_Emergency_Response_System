"""Forecast mode in the simulator, run.py and the validator hook (SPEC_A2 §3.4, §4, §6.7, §7.1, §8.4),
the t_back cap of OQ-48 (b) / OQ-49 (c), and L-DYN1 / L-DYN2 in forecast mode (§10.12).

Infra only: the team greedy planner and the hourly / persistence forecasters (no STUDENT kernel).
"""
from __future__ import annotations

import json
import shutil

import numpy as np
import pytest

import run
from erp.afterjob import StationPolicy
from erp.config import DEFAULT_MODEL_DIR, Config, config_from_args
from erp.forecast import Forecaster
from erp.io_load import load_scenario
from erp.output import plan_to_json
from erp.release import GeneratorSource
from erp.replay import CsvReplaySource
from erp.simulate import simulate_day
from erp.validate import validate_plan_a2
from tests.fixtures import incident, node, reference_router, responder, two_way
from tests.fixtures_a2 import EVAL_DAY0, PlannerSpy, SourceSpy, pipeline_cfg, run_day, write_a2_scenario
from tests.fixtures_m2 import TRAIN_DIR, city_prep, run_forecast_day, save_untrained_model

needs_days = pytest.mark.skipif(not (EVAL_DAY0.is_dir() and (TRAIN_DIR / "splits.csv").is_file()),
                                reason="generated days missing (SPEC_A2 §9.6 step 1)")


# ------------------------------------------------------------------ hand fixture (roads of 100 s)

def _triangle(tmp_path, incidents, shifts=(("R1", 0, 43_200),), responders=None):
    roads = two_way("A", "B", 1000) + two_way("B", "C", 1000) + two_way("A", "C", 1000)
    return write_a2_scenario(tmp_path / "tri", [node("A", 0, 0), node("B", 0, 0), node("C", 0, 0)], roads,
                             responders or [responder("R1", "A", ["X"])], incidents, list(shifts))


WITH_IDLE_R2 = dict(shifts=(("R1", 0, 43_200), ("R2", 0, 43_200)),
                   responders=[responder("R1", "A", ["X"]), responder("R2", "A", ["Y"])])   # R2: idle, never capable


def _run_stub(d, cfg, target="C"):
    from erp.greedy import greedy_team_planner
    from erp.roadnet import build_network
    s = load_scenario(d)
    net = build_network(s, cfg)
    spy_p = PlannerSpy(greedy_team_planner(cfg))
    spy_s = SourceSpy(CsvReplaySource(s.incidents))
    calls = []

    def target_fn(rid, t):
        calls.append((rid, t))
        return target
    res = simulate_day(s, net, cfg, spy_p, reference_router(net), spy_s, StationPolicy(target_fn))
    return s, net, res, spy_p, spy_s, calls


def test_forecast_mode_moves_to_the_station_and_plans_with_move_target(tmp_path):
    # I1 at B: dispatch 0, arrival 100, F = 605 (not a tick), move B -> C (100 s), free at 705 at C.
    # I2 at A, timestamp 610: released at the tick 615 while R1 moves; dispatched at 705 from C.
    d = _triangle(tmp_path, [incident("I1", "B", "Critical", 300, "X", 0, 505),
                             incident("I2", "A", "Critical", 2000, "X", 610, 50)], **WITH_IDLE_R2)
    cfg = pipeline_cfg(after_job="forecast", planner="greedy")
    s, net, res, spy_p, spy_s, calls = _run_stub(d, cfg)
    a1, a2 = res.assignments
    assert (a1.incident_id, a1.time, a1.path) == ("I1", 0.0, ("A", "B"))
    assert (a2.incident_id, a2.time, a2.path) == ("I2", 705.0, ("C", "A"))
    assert res.forecast_decisions == 2 and res.forecast_away == 2      # after I1 and after I2
    assert res.moves == 2
    assert 605.0 in [t for t, _ in spy_s.calls]                         # release at the service end F
    p0 = spy_p.problems[0]
    assert p0.after_job == "forecast" and dict(p0.move_target) == {"R1": "C", "R2": "C"}   # OQ-38
    p615 = [p for p in spy_p.problems if p.now == 615.0][0]
    snap = {r.id: r for r in p615.responders}["R1"]
    assert (snap.position, snap.free_at) == ("C", 705.0)                # the real move in progress
    assert ("R1", 605.0) in calls                                       # destination chosen at F
    assert not [p for p in spy_p.problems if p.now == 605.0]            # F: after-job decision only
    # the validator recomputes the move with an injected policy and accepts the plan
    raw = json.loads(plan_to_json(res.assignments))
    ok, _, _, overtime, issues = validate_plan_a2(s, net, cfg, raw, after_job_policy=lambda r, f, loc, known: "C")
    assert ok and not [i for i in issues if i.severity == "error"], issues


def test_forecast_mode_plans_a_busy_responder_as_moving_to_move_target(tmp_path):
    # at t = 15 R1 is on its job (F = 605 at B); the planner sees it at s*(r, 15) = C, free at 705
    d = _triangle(tmp_path, [incident("I1", "B", "Critical", 300, "X", 0, 505),
                             incident("I2", "A", "Critical", 2000, "X", 10, 50)], **WITH_IDLE_R2)
    _, _, res, spy_p, _, _ = _run_stub(d, pipeline_cfg(after_job="forecast", planner="greedy"))
    p15 = [p for p in spy_p.problems if p.now == 15.0][0]
    snap = {r.id: r for r in p15.responders}["R1"]
    assert (snap.position, snap.free_at) == ("C", 705.0)
    assert dict(p15.move_target) == {"R1": "C", "R2": "C"}
    assert [(a.incident_id, a.time) for a in res.assignments] == [("I1", 0.0), ("I2", 705.0)]


def test_on_site_and_return_modes_do_not_count_forecast_decisions(tmp_path):
    d = _triangle(tmp_path, [incident("I1", "B", "Critical", 300, "X", 0, 500)])
    for mode in ("on-site", "return"):
        _, _, res = run_day(d, pipeline_cfg(after_job=mode))
        assert res.forecast_decisions == 0 and res.forecast_away == 0


# ------------------------------------------------------------------ OQ-48 (b): t_back capped at s_{j+1}

def test_drive_back_running_at_the_next_shift_start_is_capped(tmp_path):
    # on-site: R1 idle at B from 900; shift end 1000 -> drive back to A until 1100 > s_1 = 1050
    d = _triangle(tmp_path, [incident("I1", "B", "High", 9000, "X", 0, 800)],
                  shifts=(("R1", 0, 1000), ("R1", 1050, 5000)))
    s, net, res = run_day(d, pipeline_cfg())
    assert res.overtime == {("R1", 0): 50.0, ("R1", 1): 0.0}          # min(1100, 1050) - 1000
    raw = json.loads(plan_to_json(res.assignments))
    _, _, _, overtime, _ = validate_plan_a2(s, net, pipeline_cfg(), raw)
    assert overtime == pytest.approx(res.overtime)


def test_forecast_move_into_the_next_shift_is_capped(tmp_path):
    # F = 950 at B (on duty), forecast move B -> C until 1050 crosses e_0 = 1000 and s_1 = 1020
    d = _triangle(tmp_path, [incident("I1", "B", "High", 9000, "X", 0, 850)],
                  shifts=(("R1", 0, 1000), ("R1", 1020, 5000)))
    _, _, res, _, _, _ = _run_stub(d, pipeline_cfg(after_job="forecast", planner="greedy"))
    assert res.overtime[("R1", 0)] == 20.0                               # min(1050, 1020) - 1000


# ------------------------------------------------------------------ CLI and config (§8.4)

def test_cli_m2_flags():
    ra = run.parse_run_args(["--scenario", "x", "--after-job", "forecast", "--forecaster", "hourly",
                             "--forecast-skill-weight", "none"])
    assert (ra.cfg.after_job, ra.cfg.forecaster, ra.cfg.forecast_skill_weight) == ("forecast", "hourly", "none")
    assert ra.cfg.model_dir == DEFAULT_MODEL_DIR
    ra = run.parse_run_args(["--scenario", "x", "--after-job", "forecast", "--model", "m/dir"])
    assert str(ra.cfg.model_dir) == "m/dir" and ra.cfg.forecaster == "mlp"
    assert run.parse_run_args(["--scenario", "x"]).cfg == Config()
    with pytest.raises(SystemExit):
        config_from_args(["--scenario", "x", "--after-job", "forecast"])     # A1 entry: M1 choices only


def test_describe_a2_in_forecast_mode():
    cfg = Config(after_job="forecast", forecaster="persistence", model_digest="0123456789abcdef" * 4)
    assert cfg.describe_a2().endswith("after_job=forecast, forecaster=persistence, model=0123456789ab")
    assert Config().describe() == Config(after_job="on-site", forecaster="hourly").describe()
    with pytest.raises(ValueError):
        Config(forecaster="oracle")
    with pytest.raises(ValueError):
        Config(forecast_skill_weight="all")


# ------------------------------------------------------------------ L-DYN1 / L-DYN2 in forecast mode

class _SpyForecaster(Forecaster):
    calls: list = []

    def predict(self, t, released):
        released = list(released)
        _SpyForecaster.calls.append((t, max((i.timestamp for i in released), default=-1.0), len(released),
                                     tuple(np.round(super().predict(t, released), 15))))
        return super().predict(t, released)


@needs_days
def test_L_DYN1_no_incident_after_its_time_forecast_mode():
    _SpyForecaster.calls = []
    holder = {}

    def pspy(inner):
        holder["p"] = PlannerSpy(inner)
        return holder["p"]
    src = SourceSpy(GeneratorSource(73, "evaluation", 0, 1.0))
    cfg = Config(planner="greedy", after_job="forecast", forecaster="persistence")
    _, _, res, _ = run_forecast_day(EVAL_DAY0, cfg, city_prep(), source=src, planner_spy=pspy,
                                    forecaster_cls=_SpyForecaster)
    seen: set[str] = set()
    for t, rows in src.calls:
        for iid, ts in rows:
            assert ts <= t and iid not in seen
            seen.add(iid)
    for p in holder["p"].problems:
        assert all(i.timestamp <= p.now for i in p.incidents)
    assert _SpyForecaster.calls and res.forecast_decisions > 0
    for t, newest, _, _ in _SpyForecaster.calls:
        assert newest < t                                    # only timestamp < t reaches the forecaster


@needs_days
def test_L_DYN2_counterfactual_extra_incident_forecast_mode(tmp_path):
    s = load_scenario(EVAL_DAY0)
    prep = city_prep()
    late = [i for i in s.incidents if 36_400.0 <= i.timestamp < 40_000.0]
    counts = [sum(1 for i in late if prep.zone_of_node.get(i.location) == z) for z in range(9)]
    z_empty = counts.index(min(counts))
    loc = prep.stations[z_empty]                             # a node of the quietest zone
    day = shutil.copytree(EVAL_DAY0, tmp_path / "with_extra")
    f = day / "incidents.csv"
    f.write_text(f.read_text().rstrip("\n") + f"\nIX1,{loc},Critical,40600,Fire,40000,300\n")
    cfg = Config(planner="greedy", after_job="forecast", forecaster="persistence")
    out = []
    for folder in (EVAL_DAY0, day):
        _SpyForecaster.calls = []
        choices: list = []
        _, _, res, _ = run_forecast_day(folder, cfg, prep, forecaster_cls=_SpyForecaster, choice_log=choices)
        out.append(([a for a in res.assignments if a.time <= 39_999],
                    [c for c in _SpyForecaster.calls if c[0] <= 39_999],
                    [c for c in choices if c[1] <= 39_999], res))
    assert out[0][0] == out[1][0]
    assert out[0][1] == out[1][1] and out[0][1]
    assert out[0][2] == out[1][2] and out[0][2]
    assert any(i.id == "IX1" for i in out[1][3].released)


# ------------------------------------------------------------------ run.py pipeline (forecast mode)

@needs_days
def test_run_forecast_mode_pipeline_valid_and_deterministic(tmp_path):
    model = save_untrained_model(tmp_path / "model", city_prep())
    cfg = Config(planner="greedy", after_job="forecast", forecaster="hourly", model_dir=model)
    outs = []
    for k in range(2):
        res = run.run_scenario(EVAL_DAY0, tmp_path / f"out{k}", cfg)
        assert res.exit_code == 0
        assert not [i for i in res.issues if i.severity == "error"]
        outs.append(tmp_path / f"out{k}")
    for name in ("plan.json", "statistics.txt", "metrics.json"):
        assert (outs[0] / name).read_bytes() == (outs[1] / name).read_bytes(), name
    m = json.loads((outs[0] / "metrics.json").read_text())
    assert m["forecast_decisions"] > 0 and 0 <= m["forecast_away"] <= m["forecast_decisions"]
    assert m["validation_errors"] == 0
    stats = (outs[0] / "statistics.txt").read_text()
    assert "after_job=forecast, forecaster=hourly, model=" in stats

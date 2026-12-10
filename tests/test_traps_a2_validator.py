"""Trap cases T-21 … T-26, validator side (SPEC_A2 §10.9; TRAPCASES.md; E- and W-codes of §7.2, §7.3).

The planner side is tests/test_traps_a2.py. Here every plan comes from the pipeline with
validation off (both planners: "greedy" = team greedy, "csp" = team CSP), is checked with
validate_plan_a2, and is then mutated where the trap names a validator error.
"""
from __future__ import annotations

import pytest

from tests.fixtures_a2 import pipeline_cfg
from tests.fixtures_validate_a2 import (
    entry, errors, pipeline_plan, t21, t22, t23, t24, t25, t26, validate, warnings,
)

PLANNERS = ["greedy", "csp"]


# ------------------------------------------------------------------ T-21

@pytest.mark.parametrize("planner", PLANNERS)
def test_T21_pair_service_starts_at_last_arrival(tmp_path, planner):
    s, net, cfg, raw = pipeline_plan(t21(tmp_path), planner=planner)
    _, timeline, outcomes, _, issues = validate(s, net, cfg, raw)
    assert errors(issues) == set()
    o = outcomes["I1"]
    assert o.team == ("R1", "R2") and o.departures == {"R1": 0.0, "R2": 0.0}
    assert o.service_start == pytest.approx(250.0, abs=1e-3)          # the later member arrives
    assert o.response_time == pytest.approx(250.0, abs=1e-3) and o.deadline_met
    for rid in ("R1", "R2"):                                          # both busy until the end
        assert timeline[rid][0].free_at == pytest.approx(850.0, abs=1e-3)


# ------------------------------------------------------------------ T-22

@pytest.mark.parametrize("planner", PLANNERS)
def test_T22_departure_before_shift_start_is_E405(tmp_path, planner):
    s, net, cfg, raw = pipeline_plan(t22(tmp_path), planner=planner)
    issues = validate(s, net, cfg, raw)[4]
    assert errors(issues) == set() and "W403" not in warnings(issues)
    assert entry(raw, "I1", "R1")["time"] == 3600
    entry(raw, "I1", "R1")["time"] = 3500
    codes = {i.code for i in validate(s, net, cfg, raw)[4]}
    assert "E405" in codes and "E403" not in codes
    assert errors(validate(s, net, cfg, raw)[4]) == {"E405"}


# ------------------------------------------------------------------ T-23

@pytest.mark.parametrize("planner", PLANNERS)
def test_T23_overtime_W404_and_start_location_after_shift_end(tmp_path, planner):
    s, net, cfg, raw = pipeline_plan(t23(tmp_path), planner=planner)
    _, timeline, _, overtime, issues = validate(s, net, cfg, raw)
    assert errors(issues) == set()
    assert overtime[("R1", 0)] == pytest.approx(790.0 + 250.0, abs=1e-3)
    assert any(i.code == "W404" and "shift 1" in i.message for i in issues)
    first, second = timeline["R1"]
    assert first.finish == pytest.approx(7990.0) and first.free_at == pytest.approx(8240.0)
    assert first.position_after == "A"                               # A-36 drive back
    assert second.departure >= 10800 and second.start_node == "A"


@pytest.mark.parametrize("planner", PLANNERS)
def test_T23_strict_plan_valid_and_6990_is_E406(tmp_path, planner):
    cfg = pipeline_cfg(duty_rule="strict")
    s, net, cfg, raw = pipeline_plan(t23(tmp_path, with_i2=False), cfg, planner)
    assert errors(validate(s, net, cfg, raw)[4]) == set()
    entry(raw, "I1", "R1")["time"] = 6990
    assert errors(validate(s, net, cfg, raw)[4]) == {"E406"}


# ------------------------------------------------------------------ T-24

@pytest.mark.parametrize("planner", PLANNERS)
def test_T24_tick_departure_is_a_decision_time(tmp_path, planner):
    s, net, cfg, raw = pipeline_plan(t24(tmp_path), planner=planner)
    assert entry(raw, "I1", "R1")["time"] == 120
    issues = validate(s, net, cfg, raw)[4]
    assert errors(issues) == set() and not ({"W402", "W403"} & warnings(issues))
    entry(raw, "I1", "R1")["time"] = 107                            # between ticks, tick mode
    issues = validate(s, net, cfg, raw)[4]
    assert errors(issues) == set() and "W403" in warnings(issues)


@pytest.mark.parametrize("planner", PLANNERS)
def test_T24_event_timing_incident(tmp_path, planner):
    s, net, cfg, raw = pipeline_plan(t24(tmp_path), pipeline_cfg(event_timing="incident"), planner)
    assert entry(raw, "I1", "R1")["time"] == 107
    issues = validate(s, net, cfg, raw)[4]
    assert errors(issues) == set() and "W403" not in warnings(issues)


# ------------------------------------------------------------------ T-25

@pytest.mark.parametrize("planner", PLANNERS)
def test_T25_queue_at_day_end_is_W503(tmp_path, planner):
    s, net, cfg, raw = pipeline_plan(t25(tmp_path), planner=planner)
    _, _, outcomes, overtime, issues = validate(s, net, cfg, raw)
    assert errors(issues) == set()
    assert sorted(i.message.split()[0] for i in issues if i.code == "W503") == ["I2", "I3"]
    assert set(outcomes) == {"I1"}
    assert overtime[("R1", 0)] == pytest.approx(43500.0 + 100.0 - 43200.0, abs=1e-3)
    entry(raw, "I1", "R1")["time"] = 43200                          # a dispatch at H
    assert "E407" in errors(validate(s, net, cfg, raw)[4])


# ------------------------------------------------------------------ T-26

@pytest.mark.parametrize("planner", PLANNERS)
def test_T26_overlap_in_two_teams_is_E404(tmp_path, planner):
    s, net, cfg, raw = pipeline_plan(t26(tmp_path), planner=planner)
    _, timeline, outcomes, _, issues = validate(s, net, cfg, raw)
    assert errors(issues) == set()
    assert [e.assignment.incident_id for e in timeline["R1"]] == ["I1", "I2"]
    assert outcomes["I2"].team == ("R1", "R4")
    assert outcomes["I2"].departures["R1"] >= outcomes["I1"].finish - 1e-9
    for e in raw:
        if e["incident_id"] == "I2":
            e["time"] = 800
    issues = validate(s, net, cfg, raw)[4]
    assert errors(issues) == {"E404"}
    assert {raw[i.entry]["responder_id"] for i in issues if i.code == "E404"} == {"R1"}

"""A2 validator: one mutation per code (SPEC_A2 §7.2, §7.3, §10.7).

Every mutation starts from a valid pipeline plan (validation off, tests.fixtures_a2.run_day as a
black box), changes the parsed plan.json entries, and asserts the expected code and no unrelated
error code. Valid plans give zero errors. Also: overtime of SPEC_A2 §3.5 with OQ-48 (option 2 and
its addition), the injected after-job policy of SPEC_A2 §7.1 item 3 (stub, M2 has no forecaster
yet), the A1 profile (E501, agreement with the A1 validator) and a generated evaluation day.
"""
from __future__ import annotations

import copy
import math
from pathlib import Path

import pytest

import run
from erp.config import Config
from erp.io_load import load_scenario
from erp.roadnet import build_network
from erp.validate import (
    PlanLoadError, load_plan_json, reconstruct_timeline_a2, validate_plan, validate_plan_a2,
)
from tests.fixtures import incident, node, responder, two_way
from tests.fixtures_a2 import EVAL_DAY0, pipeline_cfg, write_a2_scenario
from tests.fixtures_validate_a2 import (
    entry, errors, pipeline_plan, t21, t22, t23, t25, t26, uncovered, validate, warnings,
)

PLANNERS = ["greedy", "csp"]


@pytest.fixture
def t21_plan(tmp_path):
    s, net, cfg, raw = pipeline_plan(t21(tmp_path))
    assert sorted((e["responder_id"], e["time"]) for e in raw) == [("R1", 0), ("R2", 0)]
    return s, net, cfg, raw


def only_error(s, net, cfg, raw, code):
    issues = validate(s, net, cfg, raw)[4]
    assert errors(issues) == {code}, [(i.code, i.entry, i.message) for i in issues]
    return issues


# ------------------------------------------------------------------ valid plans

@pytest.mark.parametrize("planner", PLANNERS)
@pytest.mark.parametrize("fixture", [t21, t22, t23, t25, t26, uncovered])
def test_valid_pipeline_plans_have_zero_errors(tmp_path, fixture, planner):
    s, net, cfg, raw = pipeline_plan(fixture(tmp_path), planner=planner)
    accepted, _, _, _, issues = validate(s, net, cfg, raw)
    assert errors(issues) == set(), [(i.code, i.message) for i in issues]
    assert len(accepted) == len(raw)
    assert "W403" not in warnings(issues)


@pytest.mark.parametrize("planner", PLANNERS)
def test_valid_strict_plan_has_zero_errors(tmp_path, planner):
    s, net, cfg, raw = pipeline_plan(t23(tmp_path), pipeline_cfg(duty_rule="strict"), planner)
    assert errors(validate(s, net, cfg, raw)[4]) == set()


@pytest.mark.parametrize("after_job", ["on-site", "return"])
def test_valid_plan_return_mode_and_reconstruct_alone(tmp_path, after_job):
    s, net, cfg, raw = pipeline_plan(t26(tmp_path), pipeline_cfg(after_job=after_job))
    accepted, timeline, outcomes, overtime, issues = validate(s, net, cfg, raw)
    assert errors(issues) == set()
    # reconstruct_timeline_a2 alone (run.py --no-validate) gives the same timeline and outcomes
    tl2, out2, ot2, iss2 = reconstruct_timeline_a2(s, net, cfg, accepted)
    assert (tl2, out2, ot2) == (timeline, outcomes, overtime)
    assert errors(iss2) == set()


# ------------------------------------------------------------------ E2xx: teams (OQ-34)

def test_E204_copied_entry(t21_plan):
    s, net, cfg, raw = t21_plan
    raw.append(copy.deepcopy(entry(raw, "I1", "R1")))
    issues = only_error(s, net, cfg, raw, "E204")
    assert [i.entry for i in issues if i.code == "E204"] == [2]


def test_E205_third_entry(t21_plan):
    s, net, cfg, raw = t21_plan
    raw.append({"responder_id": "R4", "incident_id": "I1", "path": ["D", "X"], "time": 0})
    issues = only_error(s, net, cfg, raw, "E205")
    assert [i.entry for i in issues if i.code == "E205"] == [2]
    assert len(validate(s, net, cfg, raw)[0]) == 2          # the third entry is not accepted


def test_E206_team_does_not_cover(t21_plan):
    s, net, cfg, raw = t21_plan
    e = entry(raw, "I1", "R2")
    e.update(responder_id="R4", path=["D", "X"])
    only_error(s, net, cfg, raw, "E206")
    assert "I1" not in validate(s, net, cfg, raw)[2]         # no outcome: incomplete team


def test_E207_team_not_minimal(t21_plan):
    s, net, cfg, raw = t21_plan
    entry(raw, "I1", "R1").update(responder_id="R3", path=["C", "X"], time=2000)   # after its busy time
    entry(raw, "I1", "R2")["time"] = 2000
    only_error(s, net, cfg, raw, "E207")


def test_E401_one_entry_lacks_a_skill(t21_plan):
    s, net, cfg, raw = t21_plan
    raw.remove(entry(raw, "I1", "R2"))                        # I1 with only R1 {Med}
    only_error(s, net, cfg, raw, "E401")


def test_E408_team_times_differ(t21_plan):
    s, net, cfg, raw = t21_plan
    entry(raw, "I1", "R2")["time"] += 15
    only_error(s, net, cfg, raw, "E408")


# ------------------------------------------------------------------ E4xx: time and duty

def test_E402_departure_before_timestamp(tmp_path):
    s, net, cfg, raw = pipeline_plan(t23(tmp_path))
    entry(raw, "I1", "R1")["time"] = 6975                     # a tick, on duty, before ts 6990
    only_error(s, net, cfg, raw, "E402")


def test_E403_busy_at_start(t21_plan):
    s, net, cfg, raw = t21_plan
    raw[:] = [{"responder_id": "R3", "incident_id": "I1", "path": ["C", "X"], "time": 0}]
    only_error(s, net, cfg, raw, "E403")                      # R3 is Busy until 2000


def test_E405_departure_off_duty_T22(tmp_path):
    s, net, cfg, raw = pipeline_plan(t22(tmp_path))
    entry(raw, "I1", "R1")["time"] = 3500                     # shift starts at 3600
    issues = only_error(s, net, cfg, raw, "E405")
    assert "E403" not in {i.code for i in issues}


def test_E406_strict_finish_and_drive_back_after_shift_end_T23(tmp_path):
    s, net, cfg, raw = pipeline_plan(t23(tmp_path, with_i2=False), pipeline_cfg(duty_rule="strict"))
    assert entry(raw, "I1", "R1")["time"] == 10800
    entry(raw, "I1", "R1")["time"] = 6990                     # 7990 + 250 > 7200
    only_error(s, net, cfg, raw, "E406")
    # the same plan under the overtime rule is valid
    assert errors(validate(s, net, pipeline_cfg(), raw)[4]) == set()


def test_E407_departure_at_day_end(t21_plan):
    s, net, cfg, raw = t21_plan
    for e in raw:
        e["time"] = 43200
    only_error(s, net, cfg, raw, "E407")


def test_E301_position_after_shift_end(tmp_path):
    s, net, cfg, raw = pipeline_plan(t23(tmp_path))
    e2 = entry(raw, "I2", "R1")
    assert (e2["time"], e2["path"][0]) == (10800, "A")
    e2["path"] = ["X"]                                        # from the I1 location: wrong after 7200
    only_error(s, net, cfg, raw, "E301")


def test_E404_overlap_in_two_teams_T26(tmp_path):
    s, net, cfg, raw = pipeline_plan(t26(tmp_path))
    assert {e["time"] for e in raw if e["incident_id"] == "I2"} == {850}
    for e in raw:
        if e["incident_id"] == "I2":
            e["time"] = 800                                   # R1 is busy with I1 until 850
    issues = only_error(s, net, cfg, raw, "E404")
    assert [raw[i.entry]["responder_id"] for i in issues if i.code == "E404"] == ["R1"]


def test_E404_includes_the_return_move(tmp_path):
    s, net, cfg, raw = pipeline_plan(t26(tmp_path), pipeline_cfg(after_job="return"))
    # return mode: R1 is free at 850 + X->A 100 = 950 at A
    r1 = sorted((e for e in raw if e["responder_id"] == "R1"), key=lambda e: e["time"])
    assert r1[1]["time"] == 950 and r1[1]["path"][0] == "A"
    for e in raw:
        if e["incident_id"] == "I2":
            e["time"] = 900
    only_error(s, net, cfg, raw, "E404")


# ------------------------------------------------------------------ warnings

def test_W403_departure_not_at_a_decision_time(t21_plan):
    s, net, cfg, raw = t21_plan
    for e in raw:
        e["time"] = 7                                         # no tick, boundary or free time at 7
    issues = validate(s, net, cfg, raw)[4]
    assert errors(issues) == set()
    assert [i.entry for i in issues if i.code == "W403"] == [0, 1]


def test_W404_overtime_T23(tmp_path):
    s, net, cfg, raw = pipeline_plan(t23(tmp_path))
    _, _, _, overtime, issues = validate(s, net, cfg, raw)
    assert errors(issues) == set()
    assert overtime[("R1", 0)] == pytest.approx(1040.0, abs=1e-3)    # 790 + 250
    w404 = [i for i in issues if i.code == "W404"]
    assert w404 and "1040.0 s" in w404[0].message and "R1" in w404[0].message
    assert all(i.entry is None for i in w404)


def test_W501_W502_absent_incidents(tmp_path):
    s, net, cfg, raw = pipeline_plan(uncovered(tmp_path))
    assert {e["incident_id"] for e in raw} == {"I1"}
    issues = validate(s, net, cfg, raw)[4]
    assert errors(issues) == set()
    by_code = {i.code: i.message for i in issues if i.code in ("W501", "W502", "W503")}
    assert set(by_code) == {"W501", "W502"}
    assert by_code["W501"].startswith("I2") and by_code["W502"].startswith("I3")


def test_W503_end_of_day_T25(tmp_path):
    s, net, cfg, raw = pipeline_plan(t25(tmp_path))
    issues = validate(s, net, cfg, raw)[4]
    assert errors(issues) == set()
    assert sorted(i.message.split()[0] for i in issues if i.code == "W503") == ["I2", "I3"]
    assert "E501" not in {i.code for i in issues}                     # OQ-35


def test_W503_empty_plan(t21_plan):
    s, net, cfg, raw = t21_plan
    issues = validate(s, net, cfg, [])[4]
    assert {i.code for i in issues} == {"W503"}


# ------------------------------------------------------------------ structure, outcomes

def test_E101_returns_overtime_of_the_empty_plan(t21_plan):
    s, net, cfg, _ = t21_plan
    accepted, timeline, outcomes, overtime, issues = validate_plan_a2(
        s, net, cfg, PlanLoadError("plan.json", "broken"))
    assert [i.code for i in issues] == ["E101"]
    assert (accepted, timeline, outcomes) == ([], {}, {})
    assert overtime == {(r, 0): 0.0 for r in ("R1", "R2", "R3", "R4", "R5")}


def test_outcome_and_timeline_of_a_team_T21(t21_plan):
    s, net, cfg, raw = t21_plan
    _, timeline, outcomes, _, _ = validate(s, net, cfg, raw)
    o = outcomes["I1"]
    assert o.team == ("R1", "R2")
    assert o.arrivals == pytest.approx({"R1": 100.0, "R2": 250.0})
    assert (o.service_start, o.finish, o.response_time, o.deadline_met) == pytest.approx(
        (250.0, 850.0, 250.0, True))
    for rid in ("R1", "R2"):
        (e,) = timeline[rid]
        assert (e.service_start, e.finish, e.free_at, e.team) == (pytest.approx(250.0),
                                                                  pytest.approx(850.0),
                                                                  pytest.approx(850.0), ("R1", "R2"))


def test_validate_written_plan_file(tmp_path):
    out = tmp_path / "out"
    d = t26(tmp_path)
    run.run_scenario(d, out, pipeline_cfg(validate=False))
    s = load_scenario(d)
    net = build_network(s, pipeline_cfg())
    assert errors(validate_plan_a2(s, net, pipeline_cfg(), load_plan_json(out / "plan.json"))[4]) == set()


# ------------------------------------------------------------------ overtime, OQ-48

def _oq48(tmp_path, shifts, after_job="on-site"):
    d = write_a2_scenario(tmp_path / "oq48", [node("A", 0, 0), node("B", 0, 0)], two_way("A", "B", 1000),
                          [responder("R1", "A", ["X"])],
                          [incident("I1", "B", "High", 9000, "X", 900, 600)], shifts)
    s, net, cfg, raw = pipeline_plan(d, pipeline_cfg(after_job=after_job))
    assert [e["time"] for e in raw] == [900]                  # arrival 1000, finish 1600
    _, _, _, overtime, issues = validate(s, net, cfg, raw)
    assert errors(issues) == set()
    return overtime


@pytest.mark.parametrize("after_job, ot1", [("on-site", 100.0), ("return", 0.0)])
def test_overtime_job_ends_inside_next_shift(tmp_path, after_job, ot1):
    ot = _oq48(tmp_path, [("R1", 0, 1000), ("R1", 1200, 5000)], after_job)
    assert ot == pytest.approx({("R1", 0): 200.0, ("R1", 1): ot1})   # t_back = s_1 = 1200


def test_overtime_job_spans_a_whole_shift(tmp_path):
    ot = _oq48(tmp_path, [("R1", 0, 1000), ("R1", 1100, 1300), ("R1", 1400, 5000)])
    assert ot == pytest.approx({("R1", 0): 100.0, ("R1", 1): 100.0, ("R1", 2): 100.0})


def test_overtime_job_ends_off_duty(tmp_path):
    ot = _oq48(tmp_path, [("R1", 0, 1000), ("R1", 2000, 5000)])
    assert ot == pytest.approx({("R1", 0): 700.0, ("R1", 1): 0.0})


def test_overtime_return_move_capped_at_next_shift_start(tmp_path):
    # return mode: finish 1600 inside shift 0 [0, 1650); move B->A ends 1700 > s_1 = 1680:
    # OQ-48 addition (b): t_back = min(1700, 1680) = 1680
    ot = _oq48(tmp_path, [("R1", 0, 1650), ("R1", 1680, 5000)], "return")
    assert ot == pytest.approx({("R1", 0): 30.0, ("R1", 1): 0.0})


def test_overtime_return_move_ends_in_the_gap(tmp_path):
    # move ends at 1700 inside the gap [1650, 3000): it is at start_location, t_back = 1700
    ot = _oq48(tmp_path, [("R1", 0, 1650), ("R1", 3000, 5000)], "return")
    assert ot == pytest.approx({("R1", 0): 50.0, ("R1", 1): 0.0})


def test_overtime_idle_away_at_shift_end(tmp_path):
    # on-site: idle at B from 1600; the shift ends at 2000: A-36 drive, t_back = 2100
    ot = _oq48(tmp_path, [("R1", 0, 2000), ("R1", 3000, 5000)])
    assert ot == pytest.approx({("R1", 0): 100.0, ("R1", 1): 0.0})


# ------------------------------------------------------------------ injected after-job policy (M2 hook)

def forecast_cfg(**kw):
    """Config with after_job = "forecast". The M1 Config does not accept the value yet (M2 adds
    it), so the frozen field is set directly; only the validator reads it here."""
    cfg = pipeline_cfg(**kw)
    object.__setattr__(cfg, "after_job", "forecast")
    return cfg


class StubPolicy:
    """Drives every responder back to its start_location; records (responder, F, location, known)."""

    def __init__(self):
        self.calls = []

    def __call__(self, r, t, location, known):
        self.calls.append((r.id, t, location, tuple(i.id for i in known), tuple(i.timestamp for i in known)))
        return r.start_location


def test_forecast_without_policy_raises(t21_plan):
    s, net, _, raw = t21_plan
    cfg = forecast_cfg()
    with pytest.raises(ValueError):
        validate_plan_a2(s, net, cfg, raw)
    with pytest.raises(ValueError):
        reconstruct_timeline_a2(s, net, cfg, [])


def test_forecast_policy_drives_the_reconstruction(tmp_path):
    s, net, _, raw = pipeline_plan(t26(tmp_path))             # on-site plan: R1 I2 at 850 from X
    stub = StubPolicy()
    _, timeline, _, _, issues = validate(s, net, forecast_cfg(), raw, after_job_policy=stub)
    first = timeline["R1"][0]
    assert first.position_after == "A" and first.free_at == pytest.approx(950.0)   # 850 + X->A 100
    codes = {(i.code, raw[i.entry]["responder_id"]) for i in issues if i.severity == "error"}
    assert codes == {("E404", "R1"), ("E301", "R1")}          # departs 850 from X, but free at 950 at A
    assert stub.calls and all(all(ts < t for ts in c[4]) for c in stub.calls for t in [c[1]])
    assert ("R1", pytest.approx(850.0), "X", ("I1", "I2"), (0.0, 0.0)) in stub.calls


def test_forecast_policy_to_start_equals_return_mode(tmp_path):
    s, net, cfg_ret, raw = pipeline_plan(t26(tmp_path), pipeline_cfg(after_job="return"))
    a = validate(s, net, cfg_ret, raw)
    b = validate(s, net, forecast_cfg(), raw, after_job_policy=StubPolicy())
    assert a[:4] == b[:4]
    assert errors(b[4]) == set()


def test_forecast_policy_not_called_off_duty(tmp_path):
    s, net, _, raw = pipeline_plan(t23(tmp_path, with_i2=False))   # I1 ends at 7990, off duty: A-36
    stub = StubPolicy()
    _, _, _, overtime, issues = validate(s, net, forecast_cfg(), raw, after_job_policy=stub)
    assert stub.calls == [] and errors(issues) == set()
    assert overtime[("R1", 0)] == pytest.approx(1040.0)


# ------------------------------------------------------------------ A1 profile (OQ-35, OQ-36 c)

def _scenario(k):
    return Path(__file__).resolve().parent.parent / "data" / "Scenarios" / f"Scenario{k}"


@pytest.mark.parametrize("k", [1, 2, 3])
def test_a1_profile_agrees_with_a1_validator(tmp_path, k):
    s = load_scenario(_scenario(k))
    assert s.shifts is None
    cfg = Config(validate=False)
    run.run_scenario(_scenario(k), tmp_path, cfg)
    net = build_network(s, Config())
    raw = load_plan_json(tmp_path / "plan.json")
    acc1, tl1, iss1 = validate_plan(s, net, Config(), raw)
    acc2, tl2, out2, ot2, iss2 = validate_plan_a2(s, net, Config(), raw)
    assert acc1 == acc2 and ot2 == {}
    assert {i.code for i in iss1} == {i.code for i in iss2}
    for rid, entries in tl1.items():
        for e1, e2 in zip(entries, tl2[rid], strict=True):
            assert (e1.departure, e1.arrival, e1.finish, e1.free_at, e1.position_after) == \
                   (e2.departure, e2.arrival, e2.finish, e2.free_at, e2.position_after)
    assert set(out2) == {e.assignment.incident_id for lst in tl1.values() for e in lst}


def test_E501_a1_profile(tmp_path):
    s = load_scenario(_scenario(1))
    run.run_scenario(_scenario(1), tmp_path, Config(validate=False))
    net = build_network(s, Config())
    raw = load_plan_json(tmp_path / "plan.json")
    assert errors(validate_plan_a2(s, net, Config(), raw)[4]) == set()
    last = max(range(len(raw)), key=lambda k: raw[k]["time"])     # no later job of its responder
    issues = validate_plan_a2(s, net, Config(), raw[:last] + raw[last + 1:])[4]
    assert errors(issues) == {"E501"}


# ------------------------------------------------------------------ a generated evaluation day

needs_days = pytest.mark.skipif(not EVAL_DAY0.is_dir(), reason="generated days missing (SPEC_A2 §9.6 step 1)")


@needs_days
@pytest.mark.parametrize("after_job", ["on-site", "return"])
def test_eval_day0_greedy_plan_is_valid(after_job):
    s, net, cfg, raw = pipeline_plan(EVAL_DAY0, Config(planner="greedy", after_job=after_job))
    accepted, timeline, outcomes, overtime, issues = validate(s, net, cfg, raw)
    assert errors(issues) == set(), [(i.code, i.message) for i in issues if i.severity == "error"][:5]
    assert {"W402", "W403"}.isdisjoint(warnings(issues))
    assert len(accepted) == len(raw)
    assert len(overtime) == sum(len(v) for v in s.shifts.values())
    assert all(v >= 0 and math.isfinite(v) for v in overtime.values())
    teams = [o for o in outcomes.values() if len(o.team) == 2]
    assert teams and all(o.service_start == max(o.arrivals.values()) for o in teams)

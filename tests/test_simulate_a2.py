"""A2 simulation loop simulate_day (SPEC_A2 §3, §4, §5.7, §10.6: T-SIM-A2-1, T-SIM-A2-2).

Infra only: the team greedy planner (or a hand-written planner) and the reference Dijkstra router.
"""
from __future__ import annotations

import pytest

from erp.afterjob import OnSitePolicy, ReturnPolicy, StationPolicy, end_of_shift_destination, policy_for
from erp.config import Config
from erp.greedy import greedy_planner
from erp.io_load import load_scenario
from erp.model import Incident, Responder
from erp.replay import CsvReplaySource
from erp.roadnet import build_network
from erp.shifts import is_on_duty
from erp.simulate import as_team_planner, simulate, simulate_day
from tests.fixtures import SCENARIO_DIRS, incident, node, reference_router, responder, road, two_way
from tests.fixtures_a2 import (
    EVAL_DAY0, PlannerSpy, pipeline_cfg, run_day, write_a2_scenario,
)

H = 43_200.0
ALL_DAY = 43_200


def line(tmp_path, responders, incidents, shifts, name="sc", extra_roads=()):
    return write_a2_scenario(tmp_path / name, [node("A", 0, 0), node("B", 0, 0), node("C", 0, 0)],
                             two_way("A", "B", 1000) + list(extra_roads), responders, incidents, shifts)


# ------------------------------------------------------------------ T-SIM-A2-1, T-SIM-A2-2

@pytest.mark.skipif(not EVAL_DAY0.is_dir(), reason="generated days missing (SPEC_A2 §9.6 step 1)")
def test_T_SIM_A2_1_spy_planner_on_a_generated_day():
    s, _, res = run_day(EVAL_DAY0, Config(), spy=PlannerSpy)
    assert res.planner_calls > 0
    for a in res.assignments:
        assert is_on_duty(s.shifts[a.responder_id], a.time), a
        assert a.time < H
        assert a.time >= s.incident(a.incident_id).timestamp
    # every entry of a team has the same time (OQ-37 c)
    times: dict[str, set[float]] = {}
    for a in res.assignments:
        times.setdefault(a.incident_id, set()).add(a.time)
    assert all(len(v) == 1 for v in times.values())
    assert {i.id for i in res.released} == {i.id for i in s.incidents}


@pytest.mark.skipif(not EVAL_DAY0.is_dir(), reason="generated days missing (SPEC_A2 §9.6 step 1)")
def test_T_SIM_A2_1_no_future_knowledge_in_problems():
    spy_holder = {}

    def make(inner):
        spy_holder["spy"] = PlannerSpy(inner)
        return spy_holder["spy"]
    run_day(EVAL_DAY0, Config(), spy=make)
    problems = spy_holder["spy"].problems
    assert problems
    for p in problems:
        assert all(i.timestamp <= p.now for i in p.incidents)


def test_T_SIM_A2_2_never_coverable_incident_terminates(tmp_path):
    d = line(tmp_path, [responder("R1", "A", ["X"])],
             [incident("I1", "B", "High", 5000, "Pumping", 100, 10),
              incident("I2", "B", "High", 5000, "X;Pumping", 100, 10)],
             [("R1", 0, ALL_DAY)])
    _, _, res = run_day(d)
    assert res.assignments == ()
    assert res.unhandled == {"I1": "no capable responder", "I2": "no capable responder"}


def test_unhandled_unreachable_and_end_of_day(tmp_path):
    # C has no road at all; R2 never on duty again after 100 s
    d = line(tmp_path, [responder("R1", "A", ["X"]), responder("R2", "A", ["Y"])],
             [incident("I1", "C", "High", 5000, "X", 0, 10), incident("I2", "B", "High", 5000, "Y", 200, 10)],
             [("R1", 0, ALL_DAY), ("R2", 0, 100)])
    _, _, res = run_day(d)
    assert res.unhandled == {"I1": "unreachable", "I2": "end of day"}


def test_two_member_team_one_entry_per_member(tmp_path):
    d = line(tmp_path, [responder("R1", "A", ["X"]), responder("R2", "B", ["Y"])],
             [incident("I1", "B", "Critical", 5000, "X;Y", 0, 50)],
             [("R1", 0, ALL_DAY), ("R2", 0, ALL_DAY)])
    _, net, res = run_day(d)
    assert [(a.responder_id, a.incident_id, a.time, a.path) for a in res.assignments] == \
        [("R1", "I1", 0.0, ("A", "B")), ("R2", "I1", 0.0, ("B",))]


def test_team_waits_for_partner_and_departs_together(tmp_path):
    # R2 is Busy until 300: the pair departs together at 300 (OQ-37 c); R1 stays re-plannable
    d = line(tmp_path, [responder("R1", "A", ["X"]), responder("R2", "B", ["Y"], busy_for=300)],
             [incident("I1", "B", "Critical", 5000, "X;Y", 0, 50)],
             [("R1", 0, ALL_DAY), ("R2", 0, ALL_DAY)])
    _, _, res = run_day(d, planner="greedy")
    assert {(a.responder_id, a.time) for a in res.assignments} == {("R1", 300.0), ("R2", 300.0)}


def test_off_duty_at_start_departs_at_shift_start_from_start_location(tmp_path):
    d = line(tmp_path, [responder("R1", "A", ["X"])], [incident("I1", "B", "High", 9000, "X", 100, 10)],
             [("R1", 3600, 7200)])
    _, _, res = run_day(d)
    (a,) = res.assignments
    assert a.time == 3600.0 and a.path == ("A", "B")


def test_return_mode_counts_moves_and_overtime(tmp_path):
    d = line(tmp_path, [responder("R1", "A", ["X"])], [incident("I1", "B", "High", 9000, "X", 0, 10)],
             [("R1", 0, 7200)])
    _, _, res = run_day(d, pipeline_cfg(after_job="return"))
    assert res.moves == 1 and res.drives_back == 0
    assert res.overtime == {("R1", 0): 0.0}


def test_on_site_idle_away_at_shift_end_drives_back(tmp_path):
    d = line(tmp_path, [responder("R1", "A", ["X"])], [incident("I1", "B", "High", 9000, "X", 0, 10)],
             [("R1", 0, 7200), ("R1", 10800, 14400)])
    _, _, res = run_day(d)
    assert res.drives_back == 1                          # at 7200 from B; none needed at 14400
    assert res.overtime == {("R1", 0): 100.0, ("R1", 1): 0.0}


def test_planner_team_outside_domain_is_rejected(tmp_path):
    d = line(tmp_path, [responder("R1", "A", ["X"]), responder("R2", "A", ["Y"])],
             [incident("I1", "B", "High", 50, "X")], [("R1", 0, ALL_DAY), ("R2", 0, ALL_DAY)])
    s = load_scenario(d)
    cfg = pipeline_cfg()
    net = build_network(s, cfg)
    with pytest.raises(ValueError):
        simulate_day(s, net, cfg, lambda p: {"I1": ("R2",)}, reference_router(net),
                     CsvReplaySource(s.incidents), policy_for("on-site"))


class _FutureSource:
    def release_until(self, t):
        return [Incident("I1", "B", "High", 900.0, "X", t + 5.0, 0.0)]


def test_source_releasing_a_future_incident_is_rejected(tmp_path):
    d = line(tmp_path, [responder("R1", "A", ["X"])], [incident("I1", "B", "High", 50, "X")],
             [("R1", 0, ALL_DAY)])
    s = load_scenario(d)
    cfg = pipeline_cfg()
    net = build_network(s, cfg)
    with pytest.raises(ValueError, match="future knowledge"):
        simulate_day(s, net, cfg, lambda p: {}, reference_router(net), _FutureSource(), policy_for("on-site"))


def test_incident_timing_needs_csv_replay(tmp_path):
    d = line(tmp_path, [responder("R1", "A", ["X"])], [incident("I1", "B", "High", 50, "X")],
             [("R1", 0, ALL_DAY)])
    s = load_scenario(d)
    cfg = pipeline_cfg(event_timing="incident")
    net = build_network(s, cfg)

    class Gen:
        def release_until(self, t):
            return []
    with pytest.raises(ValueError, match="OQ-39"):
        simulate_day(s, net, cfg, lambda p: {}, reference_router(net), Gen(), policy_for("on-site"))


# ------------------------------------------------------------------ A1 wrapper (OQ-47)

def test_a1_wrapper_equals_simulate_day_with_adapter():
    s = load_scenario(SCENARIO_DIRS[2])
    cfg = Config(planner="greedy")
    net = build_network(s, cfg)
    a = simulate(s, net, cfg, greedy_planner(cfg), reference_router(net))
    b = simulate_day(s, net, cfg, as_team_planner(greedy_planner(cfg)), reference_router(net),
                     CsvReplaySource(s.incidents), policy_for("on-site"))
    assert a == b
    assert a.overtime == {} and a.drives_back == 0          # A1 profile: no A-36 (OQ-36 c)


def test_as_team_planner_wraps_values_and_attributes():
    class P:
        messages = ["m"]

        def __call__(self, p):
            return {"I1": "R2", "I2": ("R1", "R3")}
    w = as_team_planner(P())
    assert w(None) == {"I1": ("R2",), "I2": ("R1", "R3")}
    assert w.messages == ["m"]


# ------------------------------------------------------------------ after-job policies

def test_after_job_policies():
    r = Responder("R1", "Unit", "A", frozenset({"X"}), True, 0.0)
    assert OnSitePolicy().destination(r, "B", 5.0) == "B"
    assert ReturnPolicy().destination(r, "B", 5.0) == "A"
    assert StationPolicy(lambda rid, t: f"S{rid}{t:g}").destination(r, "B", 5.0) == "SR15"
    assert end_of_shift_destination(r) == "A"
    assert policy_for("on-site").name == "on-site" and policy_for("return").name == "return"
    with pytest.raises(ValueError):
        policy_for("forecast")

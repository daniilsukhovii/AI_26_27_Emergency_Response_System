"""Trap cases T-21 … T-26, planner side (SPEC_A2 §10.9; TRAPCASES.md).

Each trap runs simulate_day twice where the expected behaviour does not depend on the planner:
"greedy" = team greedy planner (infra only, passes now) and "csp" = the default team CSP (STUDENT
kernels; fails with NotImplementedError until they exist). The validator-side assertions (E-codes,
W-codes) are written in the separate validator session (SPEC_A2 §10.7).
Fixtures: roads with distance / speed equal to the travel times; use_bayes = use_hmm = False.
"""
from __future__ import annotations

import time

import pytest

from tests.fixtures import incident, node, responder, road
from tests.fixtures_a2 import PlannerSpy, pipeline_cfg, run_day, ts_graph, write_a2_scenario

PLANNERS = ["greedy", "csp"]
DAY = 43_200


def entries(res, incident_id=None, responder_id=None):
    return [a for a in res.assignments
            if (incident_id is None or a.incident_id == incident_id)
            and (responder_id is None or a.responder_id == responder_id)]


def two_nodes(tmp_path, ab, ba, responders, incidents, shifts):
    """A (start) and X (incident), travel A->X = ab s, X->A = ba s."""
    return write_a2_scenario(tmp_path / "sc", [node("A", 0, 0), node("X", 0, 0)],
                             [road("A", "X", 10.0 * ab), road("X", "A", 10.0 * ba)],
                             responders, incidents, shifts)


# ------------------------------------------------------------------ T-21

def _t21(tmp_path):
    nodes, roads = ts_graph()
    return write_a2_scenario(
        tmp_path / "t21", nodes, roads,
        [responder("R1", "A", ["Med"]), responder("R2", "B", ["Rescue"]),
         responder("R3", "C", ["Med", "Rescue"], busy_for=2000), responder("R4", "D", ["Security"]),
         responder("R5", "C", ["Med", "Rescue"], busy_for=2000)],
        [incident("I1", "X", "Critical", 300, "Med;Rescue", 0, 600)],
        [(r, 0, DAY) for r in ("R1", "R2", "R3", "R4", "R5")])


@pytest.mark.parametrize("planner", PLANNERS)
def test_T21_pair_when_single_coverers_busy(tmp_path, planner):
    _, net, res = run_day(_t21(tmp_path), planner=planner)
    team = entries(res, "I1")
    assert sorted(a.responder_id for a in team) == ["R1", "R2"]
    assert all(a.time == 0.0 for a in team)
    service_start = max(a.time + net.path_cost(a.path) for a in team)
    assert service_start == pytest.approx(250.0, abs=1e-3)          # = last arrival; response 250, met
    finish = service_start + 600
    for rid in ("R1", "R2"):
        assert not [a for a in entries(res, responder_id=rid) if a.incident_id != "I1" and a.time < finish]
    assert res.unhandled == {}


# ------------------------------------------------------------------ T-22

@pytest.mark.parametrize("planner", PLANNERS)
def test_T22_available_but_off_duty_at_start(tmp_path, planner):
    d = two_nodes(tmp_path, 200, 200, [responder("R1", "A", ["Med"])],
                  [incident("I1", "X", "Critical", 9000, "Med", 100, 50)], [("R1", 3600, 7200)])
    _, net, res = run_day(d, planner=planner)
    (a,) = res.assignments
    assert a.time == 3600.0                                         # a shift-start decision time
    assert a.path[0] == "A"
    assert a.time + net.path_cost(a.path) == pytest.approx(3800.0, abs=1e-3)


# ------------------------------------------------------------------ T-23

def _t23(tmp_path):
    return two_nodes(tmp_path, 200, 250, [responder("R1", "A", ["Med"])],
                     [incident("I1", "X", "High", 20000, "Med", 6990, 800),
                      incident("I2", "X", "Low", 30000, "Med", 8000, 100)],
                     [("R1", 0, 7200), ("R1", 10800, 14400)])


@pytest.mark.parametrize("planner", PLANNERS)
def test_T23_job_past_shift_end_overtime(tmp_path, planner):
    _, net, res = run_day(_t23(tmp_path), planner=planner)
    (a1,) = entries(res, "I1")
    assert a1.time == 6990.0
    arrival = a1.time + net.path_cost(a1.path)
    assert arrival == pytest.approx(7190.0, abs=1e-3)               # finish 7990, back at 8240
    assert res.overtime[("R1", 0)] == pytest.approx(790.0 + 250.0, abs=1e-3)
    later = [a for a in entries(res, responder_id="R1") if a.incident_id != "I1"]
    assert all(not (7990.0 < a.time < 10800.0) for a in later)
    (a2,) = entries(res, "I2")
    assert a2.time == 10800.0 and a2.path[0] == "A"
    assert res.drives_back >= 1


@pytest.mark.parametrize("planner", PLANNERS)
def test_T23_strict_rule_moves_departure(tmp_path, planner):
    _, _, res = run_day(_t23(tmp_path), pipeline_cfg(duty_rule="strict"), planner=planner)
    (a1,) = entries(res, "I1")
    assert a1.time == 10800.0                                       # 6990 is not allowed (8240 > 7200)


# ------------------------------------------------------------------ T-24

def _t24(tmp_path):
    return two_nodes(tmp_path, 100, 100, [responder("R1", "A", ["Med"])],
                     [incident("I1", "X", "High", 9000, "Med", 107, 10)], [("R1", 0, DAY)])


@pytest.mark.parametrize("planner", PLANNERS)
def test_T24_incident_between_ticks(tmp_path, planner):
    holder = {}

    def spy(inner):
        holder["spy"] = PlannerSpy(inner)
        return holder["spy"]
    _, _, res = run_day(_t24(tmp_path), planner=planner, spy=spy)
    first = next(p for p in holder["spy"].problems if any(i.id == "I1" for i in p.incidents))
    assert first.now == 120.0
    (a,) = res.assignments
    assert a.time == 120.0


@pytest.mark.parametrize("planner", PLANNERS)
def test_T24_event_timing_incident(tmp_path, planner):
    _, _, res = run_day(_t24(tmp_path), pipeline_cfg(event_timing="incident"), planner=planner)
    (a,) = res.assignments
    assert a.time == 107.0


# ------------------------------------------------------------------ T-25

@pytest.mark.parametrize("planner", PLANNERS)
def test_T25_queue_at_day_end(tmp_path, planner):
    d = two_nodes(tmp_path, 100, 100, [responder("R1", "A", ["Med"])],
                  [incident("I1", "X", "High", 50000, "Med", 42600, 800),
                   incident("I2", "X", "High", 50000, "Med", 43000, 10),
                   incident("I3", "X", "High", 50000, "Med", 43100, 10)],
                  [("R1", 0, DAY)])
    t0 = time.monotonic()
    _, _, res = run_day(d, planner=planner)
    assert time.monotonic() - t0 < 10.0                            # no hang
    (a,) = res.assignments
    assert (a.incident_id, a.time) == ("I1", 42600.0)               # job ends at 43500
    assert all(x.time < DAY for x in res.assignments)
    assert res.unhandled == {"I2": "end of day", "I3": "end of day"}
    assert res.overtime[("R1", 0)] == pytest.approx(43500.0 + 100.0 - DAY, abs=1e-3)
    assert res.drives_back == 1


# ------------------------------------------------------------------ T-26

def _t26(tmp_path):
    nodes, roads = ts_graph()
    return write_a2_scenario(
        tmp_path / "t26", nodes, roads,
        [responder("R1", "A", ["Med"]), responder("R2", "B", ["Rescue"]),
         responder("R3", "C", ["Med", "Rescue"], busy_for=2000), responder("R4", "D", ["Security"])],
        [incident("I1", "X", "Critical", 300, "Med;Rescue", 0, 600),
         incident("I2", "Y", "High", 1000, "Med;Security", 0, 400)],
        [(r, 0, DAY) for r in ("R1", "R2", "R3", "R4")])


@pytest.mark.parametrize("planner", PLANNERS)
def test_T26_one_responder_in_two_teams(tmp_path, planner):
    _, net, res = run_day(_t26(tmp_path), planner=planner)
    r1 = sorted(entries(res, responder_id="R1"), key=lambda a: a.time)
    assert [a.incident_id for a in r1] == ["I1", "I2"]
    i1_finish = max(a.time + net.path_cost(a.path) for a in entries(res, "I1")) + 600
    assert i1_finish == pytest.approx(850.0, abs=1e-3)
    assert r1[1].time >= i1_finish - 1e-9                           # no overlap: I2 departs >= 850
    assert sorted(a.responder_id for a in entries(res, "I2")) == ["R1", "R4"]
    assert {a.time for a in entries(res, "I2")} == {r1[1].time}     # the team departs together

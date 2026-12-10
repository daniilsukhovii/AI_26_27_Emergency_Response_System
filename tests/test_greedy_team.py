"""Greedy planners for teams (SPEC_A2 §5.6, §10.5, OQ-45). Infra only."""
from __future__ import annotations

from dataclasses import replace

from erp.config import Config
from erp.greedy import greedy_team_assignment, greedy_team_planner
from tests.fixtures import inc
from tests.fixtures_a2 import TS_MATRIX, t_ts1_problem, t_ts3_problem, team_problem, ts_responders, tsnap


def test_T_TS1_greedy_team_assignment():
    assert greedy_team_assignment(t_ts1_problem()) == {"I1": ("R1", "R2")}


def test_greedy_team_assignment_t_ts3_chains_r1():
    assert greedy_team_assignment(t_ts3_problem()) == {"I1": ("R1", "R2"), "I2": ("R1", "R4")}


def test_greedy_team_assignment_omits_incident_without_feasible_team():
    p = team_problem([inc("I1", "X", "High", 900, "Fire", 0, 10)], ts_responders(), TS_MATRIX)
    assert greedy_team_assignment(p) == {}


def test_greedy_team_planner_all_free():
    plan = greedy_team_planner(Config(planner="greedy"))
    assert plan(t_ts1_problem()) == {"I1": ("R1", "R2")}


def test_greedy_team_planner_no_reservations_when_r2_busy():
    resps = ts_responders()
    resps[1] = tsnap("R2", "B", {"Rescue"}, free_at=500.0)
    p = team_problem([inc("I1", "X", "Critical", 300, "Med;Rescue", 0, 600)], resps, TS_MATRIX)
    assert greedy_team_assignment(p) == {"I1": ("R1", "R2")}          # incumbent reserves R2
    assert greedy_team_planner(Config(planner="greedy"))(p) == {}      # comparison: I1 omitted


def test_greedy_team_planner_skips_off_duty_and_uses_each_responder_once():
    resps = [tsnap("R1", "A", {"Med"}, duty=((1000.0, 2000.0),)), tsnap("R3", "C", {"Med", "Rescue"})]
    p = team_problem([inc("I1", "X", "Critical", 300, "Med", 0, 10), inc("I2", "X", "High", 300, "Med", 0, 10)],
                     resps, TS_MATRIX, day_end=43_200.0)
    assert greedy_team_planner(Config())(p) == {"I1": ("R3",)}
    p2 = replace(p, responders=(tsnap("R1", "A", {"Med"}), resps[1]))
    p2 = team_problem(p2.incidents, p2.responders, TS_MATRIX)
    assert greedy_team_planner(Config())(p2) == {"I1": ("R3",), "I2": ("R1",)}

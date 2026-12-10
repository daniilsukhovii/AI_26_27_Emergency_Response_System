"""Team schedule, domains and cost, hand-computed (SPEC_A2 §5.1–§5.3, §10.3). Infra only."""
from __future__ import annotations

import math
import random

import pytest

from erp.allocation import (
    compute_domains, compute_team_domains, minimal_covers, planning_position, schedule_cost,
    simulate_schedule, simulate_team_schedule, team_schedule_cost,
)
from erp.model import TeamTimes
from tests.fixtures import inc, random_problem
from tests.fixtures_a2 import (
    TS_MATRIX, t_ts1_problem, t_ts3_problem, team_problem, ts_responders, tsnap,
)
from tests.reference_a2 import a1_simulate_schedule

H = 43_200.0


# ------------------------------------------------------------------ covers and domains

def test_minimal_covers_t_ts1():
    resps = ts_responders()
    assert minimal_covers(frozenset({"Med", "Rescue"}), resps) == (("R3",), ("R1", "R2"))
    assert minimal_covers(frozenset({"Med", "Security"}), resps) == (("R1", "R4"), ("R3", "R4"))
    assert minimal_covers(frozenset({"Med"}), resps) == (("R1",), ("R3",))   # one skill: no pair
    assert minimal_covers(frozenset({"Fire"}), resps) == ()


def test_T_TS1_team_domain_order():
    p = t_ts1_problem()
    assert p.team_domains["I1"] == (("R1", "R2"), ("R3",))       # est_start 250 < 2050
    assert p.domains["I1"] == ("R3",)                            # A1 domain: one-member teams only


def test_T_TS3_unreachable_pair_left_out():
    p = t_ts3_problem()
    assert p.team_domains["I2"] == (("R1", "R4"),)                # C -> Y has no route: (R3, R4) out


def test_domain_excludes_team_without_duty_left():
    resps = [tsnap("R1", "A", {"Med"}, duty=((0.0, 100.0),)), tsnap("R2", "B", {"Rescue"})]
    p = team_problem([inc("I1", "X", "High", 900, "Med;Rescue", 0, 10)], resps, TS_MATRIX, now=200.0,
                     day_end=H)
    assert p.team_domains["I1"] == ()


def test_domain_uses_next_shift_start_and_start_location():
    # R1 is at X (after a job in interval 0); the next shift starts at 1000, from A (position rule)
    resps = [tsnap("R1", "X", {"Med"}, start="A", duty=((0.0, 500.0), (1000.0, 5000.0)), duty_index=0)]
    p = team_problem([inc("I1", "Y", "High", 9000, "Med", 0, 10)], resps, TS_MATRIX, now=600.0, day_end=H)
    assert p.team_domains["I1"] == (("R1",),)
    times = simulate_team_schedule(p, {"I1": ("R1",)})
    assert times["I1"].departure == 1000.0 and times["I1"].arrivals == {"R1": 1350.0}   # A -> Y


def test_planning_position():
    r = tsnap("R1", "X", {"Med"}, start="A", duty=((0.0, 500.0), (1000.0, 5000.0)), duty_index=0)
    assert planning_position(r, "X", 0, 400.0) == "X"
    assert planning_position(r, "X", 0, 500.0) == "A"
    assert planning_position(r, "X", None, 100.0) == "A"
    a1 = tsnap("R1", "X", {"Med"}, start="A")                       # duty None: never triggers
    assert planning_position(a1, "X", None, 1e9) == "X"


# ------------------------------------------------------------------ T-TS1 .. T-TS5

def test_T_TS1_pair_and_single():
    p = t_ts1_problem()
    times = simulate_team_schedule(p, {"I1": ("R1", "R2")})
    assert times == {"I1": TeamTimes(0.0, {"R1": 100.0, "R2": 250.0}, 250.0, 850.0)}
    assert team_schedule_cost(p, {"I1": ("R1", "R2")}) == (0, 0, 0, 250.0)
    times = simulate_team_schedule(p, {"I1": ("R3",)})
    assert times["I1"].departure == 2000.0 and times["I1"].service_start == 2050.0
    assert team_schedule_cost(p, {"I1": ("R3",)}) == (1, 0, 0, 2050.0)


@pytest.mark.parametrize("after_job, r1_dep, r2_dep", [("return", 950.0, 1100.0), ("on-site", 850.0, 850.0)])
def test_T_TS2_return_mode_free_times(after_job, r1_dep, r2_dep):
    extra = (inc("I2", "A", "Low", 9000, "Med", 0, 0), inc("I3", "B", "Low", 9000, "Rescue", 0, 0))
    p = t_ts1_problem(after_job, extra)
    times = simulate_team_schedule(p, {"I1": ("R1", "R2"), "I2": ("R1",), "I3": ("R2",)})
    assert times["I2"].departure == r1_dep and times["I3"].departure == r2_dep
    if after_job == "return":       # R1 back at A at 950, R2 back at B at 1100: zero-length legs
        assert times["I2"].arrivals == {"R1": 950.0} and times["I3"].arrivals == {"R2": 1100.0}


def test_T_TS3_one_responder_in_two_teams():
    p = t_ts3_problem()
    times = simulate_team_schedule(p, {"I1": ("R1", "R2"), "I2": ("R1", "R4")})
    assert times["I1"] == TeamTimes(0.0, {"R1": 100.0, "R2": 250.0}, 250.0, 850.0)
    assert times["I2"] == TeamTimes(850.0, {"R1": 1150.0, "R4": 900.0}, 1150.0, 1550.0)
    assert team_schedule_cost(p, {"I1": ("R1", "R2"), "I2": ("R1", "R4")}) == (0, 1, 0, 1400.0)


def test_T_TS4_departure_waits_for_shift_start():
    resps = [tsnap("R1", "A", {"Med"}, duty=((3600.0, 7200.0),))]
    p = team_problem([inc("I3", "X", "High", 9000, "Med", 100, 0)], resps, TS_MATRIX, now=100.0, day_end=H)
    times = simulate_team_schedule(p, {"I3": ("R1",)})
    assert times["I3"].departure == 3600.0 and times["I3"].service_start == 3700.0


def _t_ts5(duty_rule):
    resps = [tsnap("R1", "A", {"Med"}, duty=((0.0, 7200.0), (10800.0, 14400.0)))]
    incs = [inc("I4", "X", "High", 20000, "Med", 7000, 800), inc("I5", "X", "Medium", 20000, "Med", 7000, 100)]
    return team_problem(incs, resps, TS_MATRIX, now=7000.0, day_end=H, duty_rule=duty_rule)


def test_T_TS5_next_departure_off_duty_moves_to_next_shift():
    times = simulate_team_schedule(_t_ts5("overtime"), {"I4": ("R1",), "I5": ("R1",)})
    assert (times["I4"].departure, times["I4"].service_start, times["I4"].finish) == (7000.0, 7100.0, 7900.0)
    assert (times["I5"].departure, times["I5"].service_start, times["I5"].finish) == (10800.0, 10900.0, 11000.0)


def test_T_TS5_strict_rule():
    times = simulate_team_schedule(_t_ts5("strict"), {"I4": ("R1",), "I5": ("R1",)})
    assert (times["I4"].departure, times["I4"].service_start, times["I4"].finish) == (10800.0, 10900.0, 11700.0)
    assert (times["I5"].departure, times["I5"].service_start, times["I5"].finish) == (11700.0, 11700.0, 11800.0)


def test_strict_rule_in_domain():
    p = _t_ts5("strict")
    assert p.team_domains["I4"] == (("R1",),)       # still in the domain, departing at 10800


def test_day_end_makes_schedule_infeasible():
    resps = [tsnap("R1", "A", {"Med"}, free_at=H)]
    p = team_problem([inc("I1", "X", "High", 9e4, "Med", 0, 10)], resps, TS_MATRIX, now=100.0, day_end=H)
    assert p.team_domains["I1"] == ()
    assert simulate_team_schedule(p, {"I1": ("R1",)}) is None
    assert team_schedule_cost(p, {"I1": ("R1",)}) is None


def test_unknown_ids_raise_key_error():
    p = t_ts1_problem()
    with pytest.raises(KeyError):
        simulate_team_schedule(p, {"I9": ("R1",)})
    with pytest.raises(KeyError):
        simulate_team_schedule(p, {"I1": ("R1", "R9")})


def test_forecast_mode_uses_move_target():
    p = t_ts1_problem("forecast", (inc("I2", "A", "Low", 9000, "Med", 0, 0),))
    from dataclasses import replace
    p = replace(p, move_target={"R1": "B"})          # X -> B 250 s, then B -> A has no route
    times = simulate_team_schedule(p, {"I1": ("R1", "R2"), "I2": ("R1",)})
    assert times is None                             # R1 waits at B, which cannot reach A
    p = replace(p, move_target={"R1": "A"})
    times = simulate_team_schedule(p, {"I1": ("R1", "R2"), "I2": ("R1",)})
    assert times["I2"].departure == 950.0


# ------------------------------------------------------------------ T-TS6: one-member case = A1

def _random_partial(rng, p):
    vars_ = [i.id for i in p.incidents if p.domains[i.id]]
    k = rng.randint(0, len(vars_))
    return {v: rng.choice(p.domains[v]) for v in rng.sample(vars_, k)}


def test_T_TS6_single_member_schedule_equals_a1():
    rng = random.Random(6)
    for seed in range(200):
        p = random_problem(seed)
        for _ in range(5):
            a = _random_partial(rng, p)
            ref = a1_simulate_schedule(p, a)
            team = simulate_team_schedule(p, {k: (v,) for k, v in a.items()})
            if ref is None:
                assert team is None, seed
                continue
            assert {k: (t.departure, t.service_start) for k, t in team.items()} == ref, seed
            assert simulate_schedule(p, a) == ref, seed
            assert schedule_cost(p, a) == team_schedule_cost(p, {k: (v,) for k, v in a.items()})


def test_T_TS6_single_member_domains_equal_a1_domains():
    for seed in range(200):
        p = random_problem(seed)
        tdom = compute_team_domains(p.now, p.incidents, p.responders, p.travel, math.inf, "overtime")
        assert {k: tuple(t[0] for t in v) for k, v in tdom.items()} == \
            compute_domains(p.now, p.incidents, p.responders, p.travel), seed
        assert all(len(t) == 1 for v in tdom.values() for t in v)

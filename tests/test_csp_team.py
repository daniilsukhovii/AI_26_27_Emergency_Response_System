"""Team CSP (SPEC_A2 §5.4, §10.4). Fixtures use AllocationProblem with an explicit travel matrix.

Calls the STUDENT kernels of erp/csp_team.py, except T-TC8 (team_schedule_cost, infra) and the
TeamCSPPlanner wiring tests, which replace solve_team_allocation by a stand-in.
"""
from __future__ import annotations

import random

import pytest

import erp.csp_team as csp_team
from erp.allocation import build_problem, schedule_cost, team_schedule_cost
from erp.config import Config
from erp.csp import solve_allocation
from erp.csp_team import (
    TeamCSPPlanner, forward_check_teams, select_unassigned_incident, solve_team_allocation,
    team_csp_planner,
)
from erp.greedy import greedy_team_assignment
from erp.io_load import load_scenario
from erp.model import TeamAllocationResult
from erp.roadnet import build_network
from tests.fixtures import REPO, inc, random_problem, reference_router
from tests.fixtures_a2 import random_team_problem, t_ts1_problem, t_ts3_problem, team_problem, tsnap
from tests.reference_a2 import exhaustive_team_allocation

LIMIT = Config().csp_node_limit
N_RANDOM = 200


def _same_cost(a, b):
    if a is None or b is None:
        return a is b
    return a[:3] == b[:3] and a[3] == pytest.approx(b[3], abs=1e-9)


def _complete_feasible(p, g):
    return all(i.id in g for i in p.incidents if p.team_domains[i.id]) and team_schedule_cost(p, g) is not None


# ------------------------------------------------------------------ kernels (STUDENT)

def test_T_TC1_pair_chosen():
    res = solve_team_allocation(t_ts1_problem(), LIMIT)
    assert isinstance(res, TeamAllocationResult)
    assert dict(res.assignment) == {"I1": ("R1", "R2")}
    assert res.cost == (0, 0, 0, 250.0) and res.optimal


@pytest.mark.parametrize("with_incumbent", [False, True], ids=["no-incumbent", "greedy-incumbent"])
def test_T_TC2_optimal_vs_brute_force(with_incumbent):
    for seed in range(N_RANDOM):
        p = random_team_problem(seed)
        best, _ = exhaustive_team_allocation(p, team_schedule_cost)
        incumbent = None
        if with_incumbent:
            g = greedy_team_assignment(p)
            incumbent = g if _complete_feasible(p, g) else None
        res = solve_team_allocation(p, LIMIT, incumbent)
        assert _same_cost(res.cost, best), (seed, res.cost, best)
        assert res.optimal, seed
        if best is not None:
            vars_ = {i.id for i in p.incidents if p.team_domains[i.id]}
            assert set(res.assignment) == vars_, seed
            assert all(res.assignment[v] in p.team_domains[v] for v in vars_)
            assert _same_cost(team_schedule_cost(p, res.assignment), res.cost), seed


def _three(priorities=("High", "High", "High")):
    return team_problem([inc("I1", "P", priorities[0], cap="a"), inc("I2", "P", priorities[1], cap="a"),
                         inc("I3", "P", priorities[2], cap="a")],
                        [tsnap("R1", "X", {"a"}), tsnap("R2", "X", {"a"}), tsnap("R3", "X", {"a"})],
                        {("X", "P"): 1})


def test_T_TC3_mrv_smallest_domain():
    domains = {"I1": (("R1",), ("R2",), ("R1", "R3")), "I2": (("R1", "R2"),), "I3": (("R1",), ("R2",))}
    assert select_unassigned_incident(_three(), domains, {}) == "I2"


def test_T_TC3_mrv_ties_by_order_key():
    domains = {"I1": (("R1",), ("R2", "R3")), "I2": (("R1",), ("R2",)), "I3": (("R1",), ("R2",))}
    p = _three(("High", "Critical", "Low"))
    assert select_unassigned_incident(p, domains, {}) == "I2"
    assert select_unassigned_incident(p, domains, {"I2": ("R1",)}) == "I1"
    assert select_unassigned_incident(_three(), domains, {}) == "I1"


def test_T_TC4_forward_check_wipe_out():
    p = team_problem([inc("I1", "P", "Critical", cap="a"), inc("I2", "Q", "High", cap="a")],
                     [tsnap("R1", "X", {"a"})], {("X", "P"): 5, ("X", "Q"): 5})
    assert p.team_domains == {"I1": (("R1",),), "I2": (("R1",),)}
    assert forward_check_teams(p, p.team_domains, {"I1": ("R1",)}, None) is None


def test_forward_check_keeps_order_and_assigned_singletons():
    p = t_ts3_problem()
    out = forward_check_teams(p, p.team_domains, {"I2": ("R1", "R4")}, None)
    assert out == {"I2": (("R1", "R4"),), "I1": (("R1", "R2"), ("R3",))}
    # cost-based: with incumbent (0, 1, 0, 1400.0) no value of I1 is strictly better
    assert forward_check_teams(p, p.team_domains, {"I2": ("R1", "R4")}, (0, 1, 0, 1400.0)) is None


def test_T_TC5_branch_and_bound_pruning():
    with_inc = without = 0
    for seed in range(60):
        p = random_team_problem(seed, n_incidents=5, n_responders=5)
        g = greedy_team_assignment(p)
        if not _complete_feasible(p, g):
            continue
        a = solve_team_allocation(p, LIMIT, None)
        b = solve_team_allocation(p, LIMIT, g)
        assert _same_cost(a.cost, b.cost), seed
        without += a.nodes_expanded
        with_inc += b.nodes_expanded
    assert without > 0
    assert with_inc < without


def test_T_TC6_empty_team_domain_is_omitted():
    p = team_problem([inc("I1", "P", cap="a"), inc("I2", "P", cap="a;z"), inc("I3", "Z", cap="a")],
                     [tsnap("R1", "X", {"a"})], {("X", "P"): 1})
    assert p.team_domains["I2"] == () and p.team_domains["I3"] == ()
    res = solve_team_allocation(p, LIMIT)
    assert dict(res.assignment) == {"I1": ("R1",)}
    assert res.cost == (0, 0, 0, 1.0)


def test_T_TC7_node_limit_returns_incumbent():
    for seed in range(N_RANDOM):
        p = random_team_problem(seed, n_incidents=4, n_responders=4)
        g = greedy_team_assignment(p)
        vars_ = [i.id for i in p.incidents if p.team_domains[i.id]]
        if len(vars_) >= 3 and _complete_feasible(p, g):
            break
    else:
        pytest.fail("no suitable instance")
    res = solve_team_allocation(p, 1, g)
    assert res.optimal is False
    assert dict(res.assignment) == g
    assert _same_cost(res.cost, team_schedule_cost(p, g))


def test_T_TC9_deterministic():
    for seed in (1, 7, 42):
        p = random_team_problem(seed, n_incidents=5, n_responders=5)
        assert solve_team_allocation(p, LIMIT) == solve_team_allocation(p, LIMIT)


def test_T_TC10_single_skill_equals_a1_kernels():
    for seed in range(N_RANDOM):
        p = random_problem(seed)                              # A1 instance: one skill per incident
        tp = team_problem(p.incidents, p.responders, {}, now=p.now, after_job=p.after_job)
        from dataclasses import replace
        tp = replace(tp, travel=p.travel, team_domains={k: tuple((r,) for r in v) for k, v in p.domains.items()})
        a1 = solve_allocation(p, LIMIT)
        team = solve_team_allocation(tp, LIMIT)
        assert {k: (v,) for k, v in a1.assignment.items()} == dict(team.assignment), seed
        assert a1.cost == team.cost, seed


def test_T_TC11_one_responder_in_two_teams():
    res = solve_team_allocation(t_ts3_problem(), LIMIT)
    assert dict(res.assignment) == {"I1": ("R1", "R2"), "I2": ("R1", "R4")}
    assert res.cost == (0, 1, 0, 1400.0)


# ------------------------------------------------------------------ T-TC8 (infra)

def _check_monotone(p, rng, tries=10):
    checked = 0
    vars_ = [i.id for i in p.incidents if p.team_domains.get(i.id)]
    for _ in range(tries):
        if not vars_:
            break
        k = rng.randint(0, len(vars_) - 1)
        partial = {v: rng.choice(p.team_domains[v]) for v in rng.sample(vars_, k)}
        rest = [v for v in vars_ if v not in partial]
        y = rng.choice(rest)
        ext = dict(partial, **{y: rng.choice(p.team_domains[y])})
        a, b = team_schedule_cost(p, partial), team_schedule_cost(p, ext)
        if b is None:
            continue
        assert a is not None, "infeasible partial assignment became feasible"
        assert all(x <= y_ + 1e-9 for x, y_ in zip(a, b)), (partial, ext, a, b)
        checked += 1
    return checked


def test_T_TC8_cost_monotone_random():
    rng = random.Random(88)
    checked = sum(_check_monotone(random_team_problem(seed), rng) for seed in range(N_RANDOM))
    assert checked > 500


class _State:
    def __init__(self, position, free_at, duty_index):
        self.position, self.free_at, self.duty_index = position, free_at, duty_index


@pytest.mark.parametrize("now", [7000.0, 14000.0, 35000.0])
def test_T_TC8_cost_monotone_on_the_city_with_shifts(now):
    day = REPO / "data" / "generated" / "s73_eval_x1.0" / "Scenario1"
    if not day.is_dir():
        pytest.skip("generated days missing (SPEC_A2 §9.6 step 1)")
    s = load_scenario(day)
    cfg = Config()
    net = build_network(s, cfg)
    router = reference_router(net)
    rng = random.Random(int(now))
    nodes = list(s.nodes)
    states = {}
    for rid, r in s.responders.items():
        busy = rng.random() < 0.5
        states[rid] = _State(rng.choice(nodes) if busy else r.start_location,
                             now + rng.randint(1, 1800) if busy else now - 1.0,
                             None if not busy else rng.choice([0, 1]) if len(s.shifts[rid]) > 1 else 0)
    pending = [i for i in s.incidents if now - 1800 <= i.timestamp <= now][-7:]
    p = build_problem(now, pending, states, s, router, cfg)
    assert any(len(t) == 2 for v in p.team_domains.values() for t in v)
    checked = sum(_check_monotone(p, rng, 40) for _ in range(5))
    assert checked > 50


# ------------------------------------------------------------------ TeamCSPPlanner wiring (infra)

def test_team_planner_uses_solver_result(monkeypatch):
    calls = []

    def fake(p, limit, incumbent=None):
        calls.append(incumbent)
        return TeamAllocationResult({"I1": ("R3",)}, (1, 0, 0, 2050.0), 7, False)
    monkeypatch.setattr(csp_team, "solve_team_allocation", fake)
    planner = team_csp_planner(Config())
    assert isinstance(planner, TeamCSPPlanner)
    assert planner(t_ts1_problem()) == {"I1": ("R3",)}
    assert calls == [{"I1": ("R1", "R2")}]                       # greedy incumbent passed
    assert (planner.nodes_expanded, planner.all_optimal, planner.limit_hits, planner.fallbacks) == \
        (7, False, 1, 0)


def test_team_planner_falls_back_to_greedy(monkeypatch):
    monkeypatch.setattr(csp_team, "solve_team_allocation",
                        lambda p, limit, incumbent=None: TeamAllocationResult({}, None, 3, True))
    planner = TeamCSPPlanner(Config())
    assert planner(t_ts1_problem()) == {"I1": ("R1", "R2")}
    assert planner.fallbacks == 1 and any("WARNING" in m for m in planner.messages)


def test_team_planner_with_student_kernels():
    planner = TeamCSPPlanner(Config())
    assert planner(t_ts1_problem()) == {"I1": ("R1", "R2")}
    assert planner.all_optimal and planner.fallbacks == 0


def test_greedy_team_assignment_single_skill_equals_a1_greedy():
    from erp.greedy import greedy_assignment
    for seed in range(N_RANDOM):
        p = random_problem(seed)
        tp = team_problem(p.incidents, p.responders, {}, now=p.now, after_job=p.after_job)
        from dataclasses import replace
        tp = replace(tp, travel=p.travel, team_domains={k: tuple((r,) for r in v) for k, v in p.domains.items()})
        assert {k: (v,) for k, v in greedy_assignment(p).items()} == greedy_team_assignment(tp), seed
        assert schedule_cost(p, greedy_assignment(p)) == team_schedule_cost(tp, greedy_team_assignment(tp))

"""Memoised schedule evaluation (D-25 (2)): the cached path equals the reference path exactly.

Every answer of simulate_schedule, schedule_cost, simulate_team_schedule and team_schedule_cost
(schedules, cost tuples with their float sums, None) must be == to the uncached reference
(``allocation.reference_evaluation``), and the kernels must give the same assignment, cost and
nodes_expanded with the cache on and off. Problems: seeded random ones (one-member and team
domains, duty intervals, both duty rules, every after-job mode) and at most 20 problems recorded
from a generated day (their caches are dropped after use).
"""
from __future__ import annotations

import heapq
import math
import random
from dataclasses import replace

import pytest

from erp import allocation as al
from erp.allocation import (
    reference_evaluation, schedule_cost, simulate_schedule, simulate_team_schedule,
    team_schedule_cost,
)
from erp.csp import solve_allocation
from erp.greedy import greedy_assignment, greedy_team_assignment
from tests.fixtures import inc
from tests.fixtures_a2 import EVAL_DAY0, pipeline_cfg, team_problem, tsnap
from tests.reference import floyd_warshall

AFTER_JOB = ("on-site", "return", "forecast")


def fresh(p):
    """A copy of the problem without any cache (dataclasses.replace runs __init__)."""
    return replace(p)


def drop_cache(p):
    p.__dict__.pop("_erp_eval", None)


def random_problem(seed: int, after_job: str, duty_rule: str, team: bool = True):
    """Up to 6 incidents and 6 responders; rosters with gaps; day end; skills 1-2 per incident
    (team) or exactly 1 (one-member domains only)."""
    rng = random.Random(seed)
    nodes = [f"L{k}" for k in range(1, 7)]
    edges = {(u, v): float(rng.randint(1, 40)) for u in nodes for v in nodes
             if u != v and rng.random() < 0.5}
    matrix = {k: v for k, v in floyd_warshall(nodes, edges).items() if math.isfinite(v) and k[0] != k[1]}
    skills = ["a", "b", "c"]
    now = float(rng.randint(0, 30))
    responders = []
    for k in range(1, rng.randint(2, 6) + 1):
        caps = [c for c in skills if rng.random() < 0.45] or [rng.choice(skills)]
        duty = None
        if rng.random() < 0.7:
            t, duty = 0.0, []
            for _ in range(rng.randint(1, 3)):
                a = t + rng.randint(0, 40)
                b = a + rng.randint(10, 80)
                duty.append((float(a), float(b)))
                t = b
            duty = tuple(duty)
        free_at = now if rng.random() < 0.6 else now + rng.randint(1, 40)
        duty_index = None if duty is None or rng.random() < 0.5 else rng.randrange(len(duty))
        responders.append(tsnap(f"R{k}", rng.choice(nodes), caps, free_at, start=rng.choice(nodes),
                                duty=duty, duty_index=duty_index))
    incidents = []
    for k in range(1, rng.randint(1, 6) + 1):
        ts = float(rng.randint(0, int(now)))
        req = rng.sample(skills, rng.choice([1, 2]) if team else 1)
        incidents.append(inc(f"I{k}", rng.choice(nodes), rng.choice(["Critical", "High", "Medium", "Low"]),
                             ts + rng.randint(5, 90), ";".join(req), ts, float(rng.randint(0, 25))))
    day_end = rng.choice([math.inf, 150.0, 250.0])
    p = team_problem(incidents, responders, matrix, now=now, after_job=after_job, day_end=day_end,
                     duty_rule=duty_rule)
    if after_job == "forecast":
        p = replace(p, move_target={r.id: rng.choice(nodes) for r in p.responders})
    return p, rng


def random_assignments(p, rng, n: int = 25):
    """Partial team assignments built one incident at a time (the kernels' pattern, so the
    incremental path is used), with values from the team domains or any covering team."""
    out = []
    ids = [i.id for i in p.incidents]
    for _ in range(n):
        rng.shuffle(ids)
        a: dict = {}
        for iid in ids[:rng.randint(0, len(ids))]:
            dom = p.team_domains.get(iid) or ()
            if not dom:
                continue
            a = dict(a) | {iid: rng.choice(dom)}
            out.append(a)
    return out


def check_equal(p, assignments):
    """Every assignment: cached answers (fresh cache, in call order) == reference answers."""
    q = fresh(p)
    for a in assignments:
        a1 = {k: v[0] for k, v in a.items() if len(v) == 1}
        got = (simulate_team_schedule(q, a), team_schedule_cost(q, a),
               simulate_schedule(q, a1), schedule_cost(q, a1))
        with reference_evaluation():
            want = (simulate_team_schedule(p, a), team_schedule_cost(p, a),
                    simulate_schedule(p, a1), schedule_cost(p, a1))
        assert got == want, a
        if got[1] is not None:                       # the float sum bit for bit, also ordering
            assert got[1][3].hex() == want[1][3].hex()
            assert list(got[0]) == list(want[0])
        if got[3] is not None:
            assert list(got[2]) == list(want[2])
    assert "_erp_eval" in q.__dict__ or not assignments
    drop_cache(q)


# ------------------------------------------------------------------ property tests, random problems

@pytest.mark.parametrize("after_job", AFTER_JOB)
@pytest.mark.parametrize("duty_rule", ["overtime", "strict"])
@pytest.mark.parametrize("team", [True, False], ids=["team", "one-member"])
def test_cached_equals_reference_on_random_problems(after_job, duty_rule, team):
    for seed in range(60):
        p, rng = random_problem(seed, after_job, duty_rule, team)
        check_equal(p, random_assignments(p, rng))


def test_cached_path_sees_infeasible_and_feasible_supersets():
    # infeasibility is not monotone (position rule); a superset of an infeasible assignment is
    # computed again, never derived from the infeasible one
    for seed in range(200):
        p, rng = random_problem(seed, "on-site", "overtime")
        assignments = random_assignments(p, rng, 10)
        check_equal(p, assignments + [dict(reversed(list(a.items()))) for a in assignments])


def test_unknown_ids_and_unusual_values_raise_as_the_reference():
    p, _ = random_problem(3, "on-site", "overtime")
    r1 = p.responders[0].id
    i1 = p.incidents[0].id
    with pytest.raises(KeyError):
        simulate_schedule(fresh(p), {"I99": r1})
    with pytest.raises(KeyError):
        schedule_cost(fresh(p), {i1: "R99"})
    with pytest.raises(KeyError):
        team_schedule_cost(fresh(p), {i1: ("R99",)})
    # unhashable or list values go to the reference path, which accepts any iterable team
    q = fresh(p)
    assert team_schedule_cost(q, {i1: [r1]}) == team_schedule_cost(p, {i1: (r1,)})
    assert team_schedule_cost(q, {i1: (r1,), **{x.id: [r1] for x in p.incidents[1:2]}}) == \
        team_schedule_cost(p, {i1: (r1,), **{x.id: (r1,) for x in p.incidents[1:2]}})


def test_reference_flag_is_restored():
    assert al._reference_flag[0] is False
    with pytest.raises(RuntimeError):
        with reference_evaluation():
            assert al._reference_flag[0] is True
            raise RuntimeError
    assert al._reference_flag[0] is False


def test_cache_is_bounded_and_reset_keeps_results(monkeypatch):
    monkeypatch.setattr(al, "_STATE_CAP", 5)
    monkeypatch.setattr(al, "_COMP_CAP", 7)
    for seed in range(40):
        p, rng = random_problem(seed, "return", "overtime")
        q = fresh(p)
        for a in random_assignments(p, rng, 10):
            got = team_schedule_cost(q, a)
            with reference_evaluation():
                assert got == team_schedule_cost(p, a)
            ctx = q.__dict__.get("_erp_eval")
            if ctx is not None:
                assert len(ctx.memo_team) <= 6 and len(ctx.comps) <= 8
        drop_cache(q)


# ------------------------------------------------------------------ kernels with cache on and off

def kernel_results(p, node_limit):
    q = fresh(p)
    out = (solve_allocation(q, node_limit, None), greedy_assignment(q), greedy_team_assignment(q))
    drop_cache(q)
    return out


@pytest.mark.parametrize("after_job", AFTER_JOB)
@pytest.mark.parametrize("duty_rule", ["overtime", "strict"])
def test_a1_kernels_identical_with_and_without_cache(after_job, duty_rule):
    for seed in range(40):
        p, _ = random_problem(seed, after_job, duty_rule, team=False)
        got = kernel_results(p, 200)
        with reference_evaluation():
            want = kernel_results(p, 200)
        assert got == want                       # assignment, cost, nodes_expanded, optimal
        assert got[0].nodes_expanded == want[0].nodes_expanded


@pytest.mark.parametrize("after_job", AFTER_JOB)
def test_team_kernels_identical_with_and_without_cache(after_job):
    from erp.csp_team import solve_team_allocation
    for seed in range(20):
        p, _ = random_problem(seed, after_job, "overtime")
        q = fresh(p)
        got = solve_team_allocation(q, 200, None)
        drop_cache(q)
        with reference_evaluation():
            want = solve_team_allocation(fresh(p), 200, None)
        assert got == want


# ------------------------------------------------------------------ problems from a generated day

N_RECORDED = 20


@pytest.fixture(scope="module")
def recorded_problems():
    """The 20 largest problems (most pending incidents) of eval day 0 (seed 73, scale 1.0),
    on-site, recorded through the team greedy planner (no schedule evaluation, so no cache).
    Only 20 problems are kept alive at any time."""
    if not EVAL_DAY0.is_dir():
        pytest.skip("generated days missing (SPEC_A2 §9.6 step 1)")
    from tests.fixtures_a2 import run_day
    heap: list = []
    count = [0]

    class Keep:
        def __init__(self, inner):
            self.inner = inner

        def __call__(self, p):
            count[0] += 1
            item = (len(p.incidents), count[0], p)
            if len(heap) < N_RECORDED:
                heapq.heappush(heap, item)
            else:
                heapq.heappushpop(heap, item)
            return self.inner(p)

        def __getattr__(self, name):
            return getattr(self.inner, name)

    run_day(EVAL_DAY0, pipeline_cfg(), spy=Keep)
    problems = [item[2] for item in sorted(heap, key=lambda x: x[1])]
    heap.clear()
    yield problems
    for p in problems:
        drop_cache(p)
    problems.clear()


def test_recorded_problems_are_nontrivial(recorded_problems):
    assert len(recorded_problems) == N_RECORDED
    assert max(len(p.incidents) for p in recorded_problems) >= 5
    assert any(len(t) == 2 for p in recorded_problems for d in p.team_domains.values() for t in d)


def test_cached_equals_reference_on_recorded_problems(recorded_problems):
    for k, p in enumerate(recorded_problems):
        rng = random.Random(k)
        check_equal(p, random_assignments(p, rng, 15))


def test_a1_kernels_identical_on_recorded_problems(recorded_problems):
    for p in recorded_problems[-6:]:
        got = kernel_results(p, 100)
        with reference_evaluation():
            want = kernel_results(p, 100)
        assert got == want


def test_team_kernels_identical_on_recorded_problems(recorded_problems):
    from erp.csp_team import solve_team_allocation
    for p in recorded_problems[-4:]:
        q = fresh(p)
        got = solve_team_allocation(q, 100, None)
        drop_cache(q)
        with reference_evaluation():
            want = solve_team_allocation(fresh(p), 100, None)
        assert got == want

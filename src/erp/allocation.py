"""Allocation problem, schedule simulation and lexicographic cost (SPEC §5.8, §6.7).

Shared by the CSP, the greedy planners and the tests.

A2 (SPEC_A2 §5.1–§5.3, §5.5): teams of 1 or 2 responders (minimal covers, A-21), duty-aware
common departures (``shifts.earliest_common_departure``, OQ-37 (c)), service start = last arrival
(A-22) and the position rule of SPEC_A2 §3.2. The A1 functions ``simulate_schedule`` and
``schedule_cost`` keep their signatures and are the one-member case of the team schedule.
"""
from __future__ import annotations

import math
from bisect import bisect_left
from contextlib import contextmanager
from functools import reduce
from itertools import chain
from operator import add
from typing import Callable, Iterator, Mapping, Sequence

from erp.config import Config
from erp.model import (
    EPS, AllocationProblem, CostTuple, Incident, NodeId, ResponderSnapshot, ResponderState,
    Scenario, Team, TeamTimes, natural_key, order_key,
)
from erp.routing import RouteCache
from erp.shifts import duty_interval, earliest_common_departure

__all__ = ["ResponderSnapshot", "AllocationProblem", "build_problem", "compute_domains",
           "simulate_schedule", "schedule_cost", "compute_team_domains", "minimal_covers",
           "simulate_team_schedule", "team_schedule_cost", "planning_position",
           "reference_evaluation"]


def compute_domains(now: float, incidents: Sequence[Incident],
                    responders: Sequence[ResponderSnapshot],
                    travel: Callable[[NodeId, NodeId], float]) -> dict[str, tuple[str, ...]]:
    """incident id -> responders that have the required capability [A §3.1] and can reach the
    incident from their ``position``; sorted by (arrival estimate, natural id), where
    arrival estimate = max(now, free_at) + travel(position, location)."""
    domains: dict[str, tuple[str, ...]] = {}
    for inc in incidents:
        cands: list[tuple[float, tuple[str, int], str]] = []
        for r in responders:
            if inc.required_capability not in r.capabilities:
                continue
            t = travel(r.position, inc.location)
            if math.isinf(t):
                continue
            cands.append((max(now, r.free_at) + t, natural_key(r.id), r.id))
        cands.sort()
        domains[inc.id] = tuple(c[2] for c in cands)
    return domains


def build_problem(now: float, pending: Sequence[Incident],
                  states: Mapping[str, ResponderState], s: Scenario,
                  router: RouteCache, cfg: Config) -> AllocationProblem:
    """Snapshot of the current decision point. Every pending incident must already be known
    (timestamp <= now, exact) [C]; otherwise raises ValueError. An explicit check, not an
    ``assert``, so the guard also holds under ``python -O``."""
    for inc in pending:
        if not inc.timestamp <= now:
            raise ValueError(f"future knowledge: incident {inc.id} has timestamp {inc.timestamp} "
                             f"> now {now}")
    incidents = tuple(sorted(pending, key=order_key))
    shifts = getattr(s, "shifts", None)          # None = A1 profile: always on duty (OQ-36 c)
    responders = tuple(
        ResponderSnapshot(id=rid, capabilities=s.responders[rid].capabilities,
                          start_location=s.responders[rid].start_location,
                          position=states[rid].position, free_at=states[rid].free_at,
                          type=s.responders[rid].type,
                          duty=None if shifts is None else tuple(shifts.get(rid, ())),
                          duty_index=getattr(states[rid], "duty_index", None))
        for rid in sorted(states, key=natural_key))
    travel = router.travel_time
    team_domains = compute_team_domains(now, incidents, responders, travel, cfg.day_end,
                                        cfg.duty_rule)
    domains = {iid: tuple(t[0] for t in teams if len(t) == 1)
               for iid, teams in team_domains.items()}
    return AllocationProblem(now=now, incidents=incidents, responders=responders,
                             domains=domains, travel=travel, after_job=cfg.after_job,
                             team_domains=team_domains, day_end=cfg.day_end,
                             duty_rule=cfg.duty_rule)


def simulate_schedule(p: AllocationProblem, assignment: Mapping[str, str]
                      ) -> dict[str, tuple[float, float]] | None:
    """For a (partial) mapping incident->responder returns incident -> (departure, arrival) in s,
    or None if some chained leg is unreachable. Per responder the assigned incidents are served in
    order_key order (OQ-4), §6.7."""
    if not _reference_flag[0]:
        st = _cached_state(p, assignment, False)
        if st is not _MISS:
            return None if st is _INFEASIBLE else _a1_out(p, st)
    sched = _schedule(p, {iid: (rid,) for iid, rid in assignment.items()})
    if sched is None:
        return None
    return {iid: (v[0], v[2]) for iid, v in sched.items()}


def schedule_cost(p: AllocationProblem, assignment: Mapping[str, str]) -> CostTuple | None:
    """Lexicographic cost §6.7 over the incidents in `assignment`. Monotone: adding an incident
    to a partial assignment never decreases any component ⇒ valid lower bound for B&B."""
    if not _reference_flag[0]:
        st = _cached_state(p, assignment, False)
        if st is not _MISS:
            return None if st is _INFEASIBLE else st[2]
    return _team_schedule_cost_reference(p, {iid: (rid,) for iid, rid in assignment.items()})


# ------------------------------------------------------------------ A2: teams (SPEC_A2 §5)

def planning_position(r: ResponderSnapshot, position: NodeId, prev_interval: int | None,
                      departure: float) -> NodeId:
    """Node a responder departs from, by the position rule of SPEC_A2 §3.2 (A-23 a, A-36).

    Contract
        r: the snapshot (roster ``r.duty``, ``r.start_location``); position: where it is or
        will be after its previous job and after-job move; prev_interval: index j' of the duty
        interval of its previous departure (None = no previous departure); departure: d in s.
        Returns a node id; never raises.
    Invariants
        r.duty None (always on duty, A1 tests and A1 profile) -> ``position`` (the rule never
        triggers, so A1 positions are unchanged). Otherwise ``start_location`` if j' is None or
        d >= e_{j'} (a shift end lies between the two departures), else ``position``.
        T-TS5: R1 at X after a job in [0, 7200), departure 10800 -> start_location A.
    References: SPEC_A2 §3.2, §5.2; A-23 a, A-36, OQ-36
    """
    if r.duty is None:
        return position
    if prev_interval is None or departure >= r.duty[prev_interval][1]:
        return r.start_location
    return position


def minimal_covers(skills: frozenset[str], responders: Sequence[ResponderSnapshot]) -> tuple[Team, ...]:
    """Minimal covering teams of a skill set among the given responders (A-21).

    Contract
        skills: req(i); responders: any order. Returns every (r,) with req ⊆ cap(r), then every
        (r1, r2) with r1 <nat r2, req ⊆ cap(r1) ∪ cap(r2), req ⊄ cap(r1) and req ⊄ cap(r2);
        singles and pairs each in natural id order. Duty and reachability are not checked.
    Invariants
        T-TS1 (R1 {Med}, R2 {Rescue}, R3 {Med, Rescue}, R4 {Security}), req {Med, Rescue} ->
        ((R3,), (R1, R2)). For a one-skill set no pair is ever minimal, so only one-member teams
        are returned (SPEC_A2 §0.2). A pair is returned even if a single coverer exists (T-21).
    References: SPEC_A2 §5.1; A-21, T-21
    """
    rs = sorted(responders, key=lambda r: natural_key(r.id))
    singles = [(r.id,) for r in rs if skills <= r.capabilities]
    pairs: list[Team] = []
    partial = [r for r in rs if not skills <= r.capabilities and skills & r.capabilities]
    for a in range(len(partial)):
        ca = partial[a].capabilities
        for b in range(a + 1, len(partial)):
            if skills <= (ca | partial[b].capabilities):
                pairs.append((partial[a].id, partial[b].id))
    return tuple(singles) + tuple(pairs)


def _work_end_fn(team_snaps: Sequence[ResponderSnapshot], positions: Sequence[NodeId],
                 prev: Sequence[int | None], inc: Incident,
                 travel: Callable[[NodeId, NodeId], float]) -> Callable[[float], list[float]]:
    """Strict rule (A-23 option 2, OQ-40 b): d -> F + T(loc, start_location(m)) per member; the
    drive term is 0 without a route back (and in the A1 profile, where duty is None)."""
    def work_end(d: float) -> list[float]:
        arrivals = []
        for r, pos, j in zip(team_snaps, positions, prev):
            leg = travel(planning_position(r, pos, j, d), inc.location)
            arrivals.append(d + leg)
        finish = max(arrivals) + inc.time_required
        out = []
        for r in team_snaps:
            back = 0.0 if r.duty is None else travel(inc.location, r.start_location)
            out.append(finish + (back if math.isfinite(back) else 0.0))
        return out
    return work_end


def compute_team_domains(now: float, incidents: Sequence[Incident],
                         responders: Sequence[ResponderSnapshot],
                         travel: Callable[[NodeId, NodeId], float], day_end: float,
                         duty_rule: str) -> dict[str, tuple[Team, ...]]:
    """incident id -> covering teams that can still depart today and reach the incident.

    Contract
        now: decision time t in s; incidents: pending incidents; responders: snapshots;
        travel: s, inf = no route; day_end: H in s; duty_rule: "overtime" or "strict".
        Returns, for every incident, the teams T of ``minimal_covers(req(i))`` with
        earliest_common_departure(T, max(t, free_at of the members)) not None (A-23 b, A-25;
        with the strict rule the work end of this one job is checked, OQ-40 b) and every member
        reaching loc(i) with finite travel time from its planning position (position rule).
        Never raises; an incident without such a team gets ().
    Invariants
        Order: by (est_start(T), |T|, natural ids), where est_start(T) is the service start of
        T if this were its members' only job. T-TS1: team_domains[I1] = ((R1, R2), (R3,))
        (est_start 250 < 2050). With duty None and one-skill incidents, the one-member teams
        equal compute_domains (same values, same order: the A1 domains, SPEC_A2 §5.1).
    Hints
        Covers depend only on the skill set and are computed once per distinct set per call.
    Complexity: O(|incidents| · (n + n²)) for n responders
    References: SPEC_A2 §5.1; A-21, A-23, A-25, A-32, OQ-40
    """
    by_id = {r.id: r for r in responders}
    covers_cache: dict[frozenset[str], tuple[Team, ...]] = {}
    out: dict[str, tuple[Team, ...]] = {}
    for inc in incidents:
        skills = inc.skills
        if skills not in covers_cache:
            covers_cache[skills] = minimal_covers(skills, responders)
        cands: list[tuple[float, int, tuple, Team]] = []
        for team in covers_cache[skills]:
            snaps = [by_id[m] for m in team]
            x = max([now] + [r.free_at for r in snaps])
            work_end = (_work_end_fn(snaps, [r.position for r in snaps],
                                     [r.duty_index for r in snaps], inc, travel)
                        if duty_rule == "strict" else None)
            d = earliest_common_departure([r.duty for r in snaps], x, day_end, work_end)
            if d is None:
                continue
            est = -math.inf
            for r in snaps:
                leg = travel(planning_position(r, r.position, r.duty_index, d), inc.location)
                if math.isinf(leg):
                    est = math.inf
                    break
                est = max(est, d + leg)
            if math.isinf(est):
                continue
            cands.append((est, len(team), tuple(natural_key(m) for m in team), team))
        cands.sort()
        out[inc.id] = tuple(c[3] for c in cands)
    return out


def simulate_team_schedule(p: AllocationProblem, assignment: Mapping[str, Team]
                           ) -> dict[str, TeamTimes] | None:
    """Times of a (partial) assignment incident -> team, or None if it is infeasible.

    Contract
        p: the problem; assignment: incident id -> team (1 or 2 responder ids). Returns
        incident id -> TeamTimes(departure, arrivals per member, service_start, finish) in s,
        or None if some departure is impossible (no duty left before p.day_end, or the strict
        rule cannot be met) or some leg has infinite travel time. Raises KeyError for an
        unknown incident or responder id.
    Invariants
        Incidents are processed in order_key order; each member serves its incidents one after
        another (C4, OQ-04 b). For incident i with team T: x = max(ts_i, max_m τ_m), where
        τ_m starts at max(now, free_at_m); d = earliest_common_departure(T, x) (OQ-37 (c));
        a_m = d + travel(position-rule position, loc); S = max_m a_m (A-22); F = S + tr. Then
        on-site: τ = F at loc; return: τ = F + T(loc, start) at start (on-site if no route,
        OQ-07); forecast: as return with destination p.move_target[m] (OQ-38).
        T-TS1 {I1: (R1, R2)}: departure 0, arrivals R1 100, R2 250, S 250, F 850.
        T-TS3: I2 with (R1, R4) after I1: departure 850, arrivals R1 1150, R4 900, S 1150.
        For one-member teams this equals SPEC §6.7 exactly (same float operations, T-TS6).
        The result does not depend on whether the memoised evaluation or the reference path
        (``reference_evaluation``) computes it (D-25 (2)).
    Hints
        Called very often by the CSP kernels. The evaluation is memoised per problem (D-25 (2)):
        responders that share no incident form independent groups, and a group's times do not
        depend on the rest of the assignment. Every call returns new TeamTimes objects.
    Complexity: O(k log k) for k assigned incidents on a cache hit (plus travel lookups on a
        miss)
    References: SPEC_A2 §5.2, §3.2, §3.4; SPEC §6.7; A-22, A-23, A-25, OQ-04, OQ-07, OQ-37, OQ-38,
        D-25
    """
    if not _reference_flag[0]:
        st = _cached_state(p, assignment, True)
        if st is not _MISS:
            if st is _INFEASIBLE:
                return None
            return {e[1]: TeamTimes(departure=e[2], arrivals=dict(e[3]), service_start=e[4], finish=e[5])
                    for e in _entries(p, st)}
    sched = _schedule(p, assignment)
    if sched is None:
        return None
    return {iid: TeamTimes(departure=d, arrivals=arr, service_start=st, finish=fin)
            for iid, (d, arr, st, fin) in sched.items()}


def _problem_index(p: AllocationProblem) -> tuple[dict, dict, dict]:
    """Per-problem lookup tables (incident by id, order_key by id, responder by id), cached on
    the frozen problem object (ENG: the CSP kernels call the schedule very often; the cache is
    not a dataclass field, so equality and repr are unchanged)."""
    cache = p.__dict__.get("_erp_index")
    if cache is None:
        cache = ({i.id: i for i in p.incidents}, {i.id: order_key(i) for i in p.incidents},
                 {r.id: r for r in p.responders})
        object.__setattr__(p, "_erp_index", cache)
    return cache


def _schedule(p: AllocationProblem, assignment: Mapping[str, Team]
              ) -> dict[str, tuple[float, dict[str, float], float, float]] | None:
    """simulate_team_schedule without the TeamTimes objects: iid -> (d, arrivals, S, F).

    The uncached reference path (D-25 (2)): every call simulates the whole assignment."""
    incidents, okey, responders = _problem_index(p)
    for iid, team in assignment.items():
        if iid not in incidents:
            raise KeyError(f"unknown incident {iid}")
        for m in team:
            if m not in responders:
                raise KeyError(f"unknown responder {m}")
    tau: dict[str, float] = {}
    pos: dict[str, NodeId] = {}
    prev: dict[str, int | None] = {}
    for team in assignment.values():
        for m in team:
            if m not in tau:
                r = responders[m]
                tau[m] = max(p.now, r.free_at)
                pos[m] = r.position
                prev[m] = r.duty_index
    strict = p.duty_rule == "strict"
    mode = p.after_job
    travel = p.travel
    day_end = p.day_end
    out: dict[str, tuple[float, dict[str, float], float, float]] = {}
    for iid in sorted(assignment, key=okey.__getitem__):
        inc = incidents[iid]
        team = assignment[iid]
        x = inc.timestamp
        for m in team:
            x = max(x, tau[m])
        snaps = [responders[m] for m in team]
        d: float | None
        if not strict and len(snaps) == 1:            # inline earliest_departure (shifts.py), one member
            duty = snaps[0].duty
            if duty is None:
                d = x if x < day_end else None
            else:
                d = None
                for s_, e_ in duty:
                    if x < e_:
                        cand = x if s_ <= x else s_
                        d = cand if cand < day_end else None
                        break
        else:
            work_end = (_work_end_fn(snaps, [pos[m] for m in team], [prev[m] for m in team], inc,
                                     travel) if strict else None)
            d = earliest_common_departure([r.duty for r in snaps], x, day_end, work_end)
        if d is None:
            return None
        arrivals: dict[str, float] = {}
        for r in snaps:
            start = pos[r.id]
            if r.duty is not None:                    # position rule (planning_position)
                j = prev[r.id]
                if j is None or d >= r.duty[j][1]:
                    start = r.start_location
            leg = travel(start, inc.location)
            if leg == math.inf:
                return None
            arrivals[r.id] = d + leg
        service_start = max(arrivals.values())
        finish = service_start + inc.time_required
        for r in snaps:
            m = r.id
            if mode == "on-site":
                tau[m], pos[m] = finish, inc.location
            else:
                dest = r.start_location if mode == "return" else p.move_target.get(m, inc.location)
                back = travel(inc.location, dest)
                if back == math.inf:                  # OQ-07: stays at the incident location
                    tau[m], pos[m] = finish, inc.location
                else:
                    tau[m], pos[m] = finish + back, dest
            if r.duty is not None:
                prev[m] = duty_interval(r.duty, d)
        out[iid] = (d, arrivals, service_start, finish)
    return out


def team_schedule_cost(p: AllocationProblem, assignment: Mapping[str, Team]) -> CostTuple | None:
    """Lexicographic cost of a (partial) team assignment, or None if it is infeasible.

    Contract
        p, assignment as ``simulate_team_schedule``. Returns (#missed Critical, #missed High,
        #missed Medium + #missed Low, Σ_i (S_i − timestamp_i) in s) over the assigned
        incidents, where missed(i) ⇔ S_i > deadline_i + EPS and S_i is the service start (last
        arrival, A-22 b, c). None if the schedule is None.
    Invariants
        The sum is taken in natural incident id order (deterministic float). T-TS1:
        {I1: (R1, R2)} -> (0, 0, 0, 250.0); {I1: (R3,)} -> (1, 0, 0, 2050.0). T-TS3 -> (0, 1, 0,
        1400.0). Monotone: adding an incident never decreases a component (lower bound for
        B&B; caveat of a departure pushed into the next shift, tested by T-TC8). For one-member
        teams it equals schedule_cost with r -> (r,). The memoised evaluation (D-25 (2)) and the
        reference path (``reference_evaluation``) give the same tuple, bit for bit, the float
        sum included.
    Hints
        Memoised per problem (D-25 (2)): a repeated assignment is answered from the cache; the
        sum is still taken over every assigned incident in natural id order.
    References: SPEC_A2 §5.3; SPEC §6.7; A-11, A-22, OQ-46, T-TC8, D-25
    """
    if not _reference_flag[0]:
        st = _cached_state(p, assignment, True)
        if st is not _MISS:
            return None if st is _INFEASIBLE else st[2]
    return _team_schedule_cost_reference(p, assignment)


def _team_schedule_cost_reference(p: AllocationProblem, assignment: Mapping[str, Team]
                                  ) -> CostTuple | None:
    """team_schedule_cost without the cache (the reference path, D-25 (2))."""
    sched = _schedule(p, assignment)
    if sched is None:
        return None
    incidents = _problem_index(p)[0]
    crit = high = medlow = 0
    total = 0.0
    for iid in sorted(sched, key=natural_key):   # fixed summation order -> deterministic float
        inc = incidents[iid]
        arr = sched[iid][2]
        if arr > inc.deadline + EPS:
            if inc.priority == "Critical":
                crit += 1
            elif inc.priority == "High":
                high += 1
            else:
                medlow += 1
        total += arr - inc.timestamp
    return (crit, high, medlow, total)


# ------------------------------------------------------------------ memoised evaluation (D-25 (2))
#
# The schedule of a group of responders that share no incident with the rest of an assignment
# does not depend on the rest: _schedule reads and writes τ, pos and j' only of the members of the
# incident it processes, in order_key order. A *component* is such a group with its incidents;
# its times are computed once per problem by the same statements as _schedule (``_component``).
# Every (incident, team) pair gets a small integer code per problem (validated once), so an
# assignment is identified by the sorted tuple of its codes. A *state* is one evaluated, feasible
# assignment: (responder -> component index, natural rank -> S_i − ts_i, cost, A1 output by
# order_key rank or None). A new assignment is usually an evaluated one plus one incident (the
# kernels build partial ∪ {Y: v}), so its state is derived from that base state by recomputing
# only the component that receives Y. The cost sum is still taken over every assigned incident in
# natural id order: functools.reduce with operator.add is the same sequential float sum as the
# reference loop. Keys and states hold only ints, strings, floats and tuples of them, so the
# cyclic garbage collector can untrack them. All caches live on the problem object and are
# cleared together when one reaches its bound.

_STATE_CAP = 20_000             # evaluated assignments kept per problem and kind (A1 / team)
_COMP_CAP = 50_000              # components kept per problem
_reference_flag = [False]       # True: every call takes the uncached reference path


class _Miss:
    """Marker: the cached path cannot answer this call; use the reference path."""


_MISS = _Miss()
_INFEASIBLE = _Miss()           # marker for an infeasible assignment (stored in the memo)


@contextmanager
def reference_evaluation(on: bool = True) -> Iterator[None]:
    """Context in which schedule evaluations take the uncached reference path (or the cache).

    Contract
        on: True = every call of simulate_schedule, schedule_cost, simulate_team_schedule and
        team_schedule_cost inside the block simulates the whole assignment from scratch (the
        evaluation before D-25 (2)); False = the memoised path. Restores the previous setting
        on exit, also after an exception. Yields None.
    Invariants
        Results are the same with and without the cache: every schedule, cost and None answer,
        bit for bit, so the kernels' search order and node counts do not change. Used only by
        tests and ``experiments/timing.py --reference``; it holds no cached data.
    References: SPEC_A2 §5.2, §5.3, §0.3; D-25
    """
    prev = _reference_flag[0]
    _reference_flag[0] = on
    try:
        yield
    finally:
        _reference_flag[0] = prev


class _Comp:
    """Times of one component: entries (rank, iid, d, arrivals, S, F) in order_key order, or
    None if it is infeasible; A1 output items by rank; cost terms by natural rank; miss counts."""

    __slots__ = ("cid", "codes", "members", "entries", "a1_items", "nat_terms", "counts")

    def __init__(self, cid: int, codes: tuple, members: tuple, entries: tuple | None,
                 nat_terms: tuple, counts: tuple[int, int, int]) -> None:
        self.cid, self.codes, self.members, self.entries = cid, codes, members, entries
        self.a1_items = () if entries is None else tuple((e[0], (e[1], (e[2], e[4]))) for e in entries)
        self.nat_terms, self.counts = nat_terms, counts


class _Ctx:
    """Per-problem cache (stored on the problem object, dropped with it)."""

    __slots__ = ("ok", "rank", "nat", "responders", "code_a1", "code_team", "pairs",
                 "memo_a1", "memo_team", "comps", "comp_list")

    def __init__(self, p: AllocationProblem) -> None:
        _, okey, responders = _problem_index(p)
        ids = [i.id for i in p.incidents]
        by_okey = sorted(ids, key=okey.__getitem__)
        by_nat = sorted(by_okey, key=natural_key)
        # the cached path needs a strict order of the incidents: with equal keys the reference
        # order would depend on the dict order of the assignment
        self.ok = (len(set(ids)) == len(ids) and len({okey[i] for i in ids}) == len(ids)
                   and len({natural_key(i) for i in ids}) == len(ids))
        self.rank = {iid: k for k, iid in enumerate(by_okey)}
        self.nat = {iid: k for k, iid in enumerate(by_nat)}
        self.responders = responders
        self.code_a1: dict = {}           # (iid, responder id) -> code
        self.code_team: dict = {}         # (iid, team) -> code
        self.pairs: list = []             # code -> (iid, team)
        self._reset()

    def _reset(self) -> None:
        empty = ({}, {}, (0, 0, 0, 0.0))  # reduce(add, [], 0.0) == 0.0, as the reference loop
        self.memo_a1: dict = {(): empty + ({},)}
        self.memo_team: dict = {(): empty + (None,)}
        self.comps: dict = {}             # sorted codes -> _Comp
        self.comp_list: list[_Comp] = []  # component index -> _Comp

    def _register(self, assignment: Mapping, as_team: bool) -> bool:
        """Give every new (iid, value) pair of the assignment a code; False if a pair is not
        valid for the cached path (the reference path then answers, or raises as before)."""
        codes = self.code_team if as_team else self.code_a1
        for iid, v in assignment.items():
            if (iid, v) in codes:
                continue
            if as_team:
                if type(v) is not tuple or not v:
                    return False
                team = v
            else:
                if type(v) is not str:
                    return False
                team = (v,)
            if iid not in self.rank or any(type(m) is not str or m not in self.responders for m in team):
                return False
            code = self.code_team.get((iid, team))   # one code per (iid, team) for both kinds
            if code is None:
                code = len(self.pairs)
                self.pairs.append((iid, team))
                self.code_team[(iid, team)] = code
            codes[(iid, v)] = code
        return True


def _ctx(p: AllocationProblem) -> _Ctx:
    ctx = p.__dict__.get("_erp_eval")
    if ctx is None:
        ctx = _Ctx(p)
        object.__setattr__(p, "_erp_eval", ctx)
    return ctx


def _a1_out(p: AllocationProblem, st: tuple) -> dict[str, tuple[float, float]]:
    """simulate_schedule's result for a state: iid -> (d, S) in order_key order (a new dict)."""
    vals = st[3]
    return dict(map(vals.__getitem__, sorted(vals)))


def _entries(p: AllocationProblem, st: tuple) -> list:
    """Entries (rank, iid, d, arrivals, S, F) of a state in order_key order."""
    comp_list = _ctx(p).comp_list
    return sorted(chain.from_iterable(comp_list[c].entries for c in set(st[0].values())))


def _component(p: AllocationProblem, ctx: _Ctx, codes: tuple) -> _Comp:
    """The component of the pairs with these (sorted) codes, from the cache or computed by the
    statements of _schedule restricted to these incidents."""
    comp = ctx.comps.get(codes)
    if comp is not None:
        return comp
    incidents, _, responders = _problem_index(p)
    rank = ctx.rank
    items = sorted(map(ctx.pairs.__getitem__, codes), key=lambda it: rank[it[0]])
    tau: dict[str, float] = {}
    pos: dict[str, NodeId] = {}
    prev: dict[str, int | None] = {}
    for _, team in items:
        for m in team:
            if m not in tau:
                r = responders[m]
                tau[m] = max(p.now, r.free_at)
                pos[m] = r.position
                prev[m] = r.duty_index
    members = tuple(tau)
    strict = p.duty_rule == "strict"
    mode = p.after_job
    travel = p.travel
    day_end = p.day_end
    entries: list | None = []
    for iid, team in items:
        inc = incidents[iid]
        x = inc.timestamp
        for m in team:
            x = max(x, tau[m])
        snaps = [responders[m] for m in team]
        d: float | None
        if not strict and len(snaps) == 1:            # inline earliest_departure (shifts.py), one member
            duty = snaps[0].duty
            if duty is None:
                d = x if x < day_end else None
            else:
                d = None
                for s_, e_ in duty:
                    if x < e_:
                        cand = x if s_ <= x else s_
                        d = cand if cand < day_end else None
                        break
        else:
            work_end = (_work_end_fn(snaps, [pos[m] for m in team], [prev[m] for m in team], inc,
                                     travel) if strict else None)
            d = earliest_common_departure([r.duty for r in snaps], x, day_end, work_end)
        if d is None:
            entries = None
            break
        arrivals: dict[str, float] = {}
        for r in snaps:
            start = pos[r.id]
            if r.duty is not None:                    # position rule (planning_position)
                j = prev[r.id]
                if j is None or d >= r.duty[j][1]:
                    start = r.start_location
            leg = travel(start, inc.location)
            if leg == math.inf:
                break
            arrivals[r.id] = d + leg
        else:
            service_start = max(arrivals.values())
            finish = service_start + inc.time_required
            for r in snaps:
                m = r.id
                if mode == "on-site":
                    tau[m], pos[m] = finish, inc.location
                else:
                    dest = r.start_location if mode == "return" else p.move_target.get(m, inc.location)
                    back = travel(inc.location, dest)
                    if back == math.inf:                  # OQ-07: stays at the incident location
                        tau[m], pos[m] = finish, inc.location
                    else:
                        tau[m], pos[m] = finish + back, dest
                if r.duty is not None:
                    prev[m] = duty_interval(r.duty, d)
            entries.append((rank[iid], iid, d, arrivals, service_start, finish))
            continue
        entries = None                                # a leg with infinite travel time
        break
    cid = len(ctx.comp_list)
    if entries is None:
        comp = _Comp(cid, codes, members, None, (), (0, 0, 0))
    else:
        crit = high = medlow = 0
        terms = []
        nat = ctx.nat
        for e in entries:
            inc = incidents[e[1]]
            arr = e[4]
            if arr > inc.deadline + EPS:
                if inc.priority == "Critical":
                    crit += 1
                elif inc.priority == "High":
                    high += 1
                else:
                    medlow += 1
            terms.append((nat[e[1]], arr - inc.timestamp))
        comp = _Comp(cid, codes, members, tuple(entries), tuple(terms), (crit, high, medlow))
    ctx.comps[codes] = comp
    ctx.comp_list.append(comp)
    return comp


def _extend(p: AllocationProblem, ctx: _Ctx, base: tuple, code: int, a1: bool) -> tuple | _Miss:
    """State of base ∪ {pair of code} (its incident not in base): only the component that
    receives the incident changes; it absorbs the components of the team's members."""
    comp_of = base[0]
    comp_list = ctx.comp_list
    olds: list[int] = []
    for m in ctx.pairs[code][1]:
        c = comp_of.get(m)
        if c is not None and c not in olds:
            olds.append(c)
    if not olds:
        codes: tuple = (code,)
    elif len(olds) == 1:
        old = comp_list[olds[0]].codes
        i = bisect_left(old, code)
        codes = old[:i] + (code,) + old[i:]
    else:
        codes = tuple(sorted(chain.from_iterable([comp_list[c].codes for c in olds] + [(code,)])))
    comp = _component(p, ctx, codes)
    if comp.entries is None:
        return _INFEASIBLE
    new_of = comp_of.copy()
    cid = comp.cid
    for m in comp.members:
        new_of[m] = cid
    terms = base[1].copy()
    terms.update(comp.nat_terms)
    c0, c1, c2, _ = base[2]
    for c in olds:
        k = comp_list[c].counts
        c0, c1, c2 = c0 - k[0], c1 - k[1], c2 - k[2]
    k = comp.counts
    cost = (c0 + k[0], c1 + k[1], c2 + k[2], reduce(add, map(terms.__getitem__, sorted(terms)), 0.0))
    if a1:
        vals = base[3].copy()
        vals.update(comp.a1_items)
        return (new_of, terms, cost, vals)
    return (new_of, terms, cost, None)


def _scratch(p: AllocationProblem, ctx: _Ctx, codes: list, a1: bool) -> tuple | _Miss:
    """State of an assignment given by its codes, grouped into components with a union-find
    over responders."""
    parent: dict[str, str] = {}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    pairs = ctx.pairs
    for code in codes:
        team = pairs[code][1]
        for m in team:
            parent.setdefault(m, m)
        r0 = find(team[0])
        for m in team[1:]:
            r = find(m)
            if r != r0:
                parent[r] = r0
    groups: dict[str, list] = {}
    for code in codes:
        groups.setdefault(find(pairs[code][1][0]), []).append(code)
    comps = [_component(p, ctx, tuple(sorted(g))) for g in groups.values()]
    for comp in comps:
        if comp.entries is None:
            return _INFEASIBLE
    comp_of: dict[str, int] = {}
    terms: dict[int, float] = {}
    vals: dict | None = {} if a1 else None
    c0 = c1 = c2 = 0
    for comp in comps:
        for m in comp.members:
            comp_of[m] = comp.cid
        terms.update(comp.nat_terms)
        if vals is not None:
            vals.update(comp.a1_items)
        c0, c1, c2 = c0 + comp.counts[0], c1 + comp.counts[1], c2 + comp.counts[2]
    return (comp_of, terms, (c0, c1, c2, reduce(add, map(terms.__getitem__, sorted(terms)), 0.0)), vals)


def _cached_state(p: AllocationProblem, assignment: Mapping, as_team: bool) -> tuple | _Miss:
    """The state of ``assignment`` (values are teams if as_team, else responder ids), _INFEASIBLE,
    or _MISS when the reference path must answer (unknown ids, unhashable or unusual values, a
    problem whose incident order has ties)."""
    ctx = p.__dict__.get("_erp_eval")
    if ctx is None:
        ctx = _ctx(p)
    if not ctx.ok:
        return _MISS
    code_of = ctx.code_team if as_team else ctx.code_a1
    try:
        codes = list(map(code_of.__getitem__, assignment.items()))
    except KeyError:
        try:
            if not ctx._register(assignment, as_team):
                return _MISS
        except TypeError:                             # unhashable values: reference path
            return _MISS
        codes = list(map(code_of.__getitem__, assignment.items()))
    except TypeError:                                 # unhashable values: reference path
        return _MISS
    key = tuple(sorted(codes))
    memo = ctx.memo_team if as_team else ctx.memo_a1
    st = memo.get(key)
    if st is not None:
        return st
    if len(memo) >= _STATE_CAP or len(ctx.comps) >= _COMP_CAP:
        ctx._reset()                                   # bounded memory; states refer to components
        memo = ctx.memo_team if as_team else ctx.memo_a1
    st = None
    if key:
        last = codes[-1]                              # the last item: usually the new incident
        i = bisect_left(key, last)
        base = memo.get(key[:i] + key[i + 1:])
        if base is not None and base is not _INFEASIBLE:
            st = _extend(p, ctx, base, last, not as_team)
    if st is None:
        st = _scratch(p, ctx, codes, not as_team)
    memo[key] = st
    return st

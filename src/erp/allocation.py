"""Allocation problem, schedule simulation and lexicographic cost (SPEC §5.8, §6.7).

Shared by the CSP, the greedy planners and the tests.

A2 (SPEC_A2 §5.1–§5.3, §5.5): teams of 1 or 2 responders (minimal covers, A-21), duty-aware
common departures (``shifts.earliest_common_departure``, OQ-37 (c)), service start = last arrival
(A-22) and the position rule of SPEC_A2 §3.2. The A1 functions ``simulate_schedule`` and
``schedule_cost`` keep their signatures and are the one-member case of the team schedule.
"""
from __future__ import annotations

import math
from typing import Callable, Mapping, Sequence

from erp.config import Config
from erp.model import (
    EPS, AllocationProblem, CostTuple, Incident, NodeId, ResponderSnapshot, ResponderState,
    Scenario, Team, TeamTimes, natural_key, order_key,
)
from erp.routing import RouteCache
from erp.shifts import duty_interval, earliest_common_departure

__all__ = ["ResponderSnapshot", "AllocationProblem", "build_problem", "compute_domains",
           "simulate_schedule", "schedule_cost", "compute_team_domains", "minimal_covers",
           "simulate_team_schedule", "team_schedule_cost", "planning_position"]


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
    sched = _schedule(p, {iid: (rid,) for iid, rid in assignment.items()})
    if sched is None:
        return None
    return {iid: (v[0], v[2]) for iid, v in sched.items()}


def schedule_cost(p: AllocationProblem, assignment: Mapping[str, str]) -> CostTuple | None:
    """Lexicographic cost §6.7 over the incidents in `assignment`. Monotone: adding an incident
    to a partial assignment never decreases any component ⇒ valid lower bound for B&B."""
    return team_schedule_cost(p, {iid: (rid,) for iid, rid in assignment.items()})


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
    Hints
        Called very often by the CSP kernels; it builds two dicts per call and sorts the
        assignment once.
    Complexity: O(k log k) for k assigned incidents (plus travel lookups)
    References: SPEC_A2 §5.2, §3.2, §3.4; SPEC §6.7; A-22, A-23, A-25, OQ-04, OQ-07, OQ-37, OQ-38
    """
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
    """simulate_team_schedule without the TeamTimes objects: iid -> (d, arrivals, S, F)."""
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
        teams it equals schedule_cost with r -> (r,).
    References: SPEC_A2 §5.3; SPEC §6.7; A-11, A-22, OQ-46, T-TC8
    """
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

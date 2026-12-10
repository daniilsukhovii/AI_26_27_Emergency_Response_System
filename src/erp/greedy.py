"""Greedy planners (SPEC §5.10, OQ-8; team versions SPEC_A2 §5.6, OQ-45)."""
from __future__ import annotations

from erp.allocation import planning_position, simulate_schedule, simulate_team_schedule
from erp.config import Config
from erp.model import EPS, AllocationProblem, Planner, Team, TeamPlanner, natural_key
from erp.shifts import is_on_duty


def greedy_assignment(p: AllocationProblem) -> dict[str, str]:
    """Incidents in order_key order; each takes the capable responder (free now or busy) with the
    earliest arrival given the responders' already-built queues (simulate_schedule); ties by
    natural responder id. Used as CSP incumbent.

    An incident is omitted if its domain is empty or every candidate makes the chained
    schedule infeasible (the result is then not a complete assignment)."""
    mapping: dict[str, str] = {}
    for inc in p.incidents:                      # already sorted by order_key
        best: tuple[float, tuple[str, int], str] | None = None
        for rid in p.domains.get(inc.id, ()):
            cand = dict(mapping)
            cand[inc.id] = rid
            sched = simulate_schedule(p, cand)
            if sched is None:
                continue
            key = (sched[inc.id][1], natural_key(rid), rid)
            if best is None or key < best:
                best = key
        if best is not None:
            mapping[inc.id] = best[2]
    return mapping


def greedy_planner(cfg: Config) -> Planner:
    """Baseline for comparison: incidents in order_key order; each takes the capable responder
    that is free NOW with the earliest arrival; a responder takes at most one incident per event;
    no reservations of busy responders."""

    def plan(p: AllocationProblem) -> dict[str, str]:
        free = {r.id: r for r in p.responders if r.free_at <= p.now + EPS}
        used: set[str] = set()
        mapping: dict[str, str] = {}
        for inc in p.incidents:
            best: tuple[float, tuple[str, int], str] | None = None
            for rid in p.domains.get(inc.id, ()):
                if rid not in free or rid in used:
                    continue
                arr = p.now + p.travel(free[rid].position, inc.location)
                key = (arr, natural_key(rid), rid)
                if best is None or key < best:
                    best = key
            if best is not None:
                mapping[inc.id] = best[2]
                used.add(best[2])
        return mapping

    return plan


def greedy_team_assignment(p: AllocationProblem) -> dict[str, Team]:
    """CSP incumbent for the team kernels: each incident takes its earliest-starting team.

    Contract
        p: the problem (``p.team_domains``). Returns incident id -> team. Incidents are taken in
        order_key order; each takes the team T of p.team_domains[i] with the smallest
        (S_i, len(T), natural ids), where S_i is the service start given the teams already
        chosen (simulate_team_schedule). Infeasible teams are skipped; an incident with no
        feasible team is omitted, so the result may be incomplete. Never raises.
    Invariants
        T-TS1 -> {I1: (R1, R2)} (S = 250 < 2050). Busy and off-duty responders may be chosen
        (a planned later departure). With one-skill incidents and duty None it chooses the same
        responders as greedy_assignment.
    References: SPEC_A2 §5.6; SPEC §5.10; OQ-08, OQ-45
    """
    mapping: dict[str, Team] = {}
    for inc in p.incidents:                      # already sorted by order_key
        best: tuple[float, int, tuple, Team] | None = None
        for team in p.team_domains.get(inc.id, ()):
            cand = dict(mapping)
            cand[inc.id] = team
            sched = simulate_team_schedule(p, cand)
            if sched is None:
                continue
            key = (sched[inc.id].service_start, len(team), tuple(natural_key(m) for m in team), team)
            if best is None or key < best:
                best = key
        if best is not None:
            mapping[inc.id] = best[3]
    return mapping


def greedy_team_planner(cfg: Config) -> TeamPlanner:
    """Comparison baseline (--planner greedy with the team kernels): free teams only, no reservations.

    Contract
        cfg: the run configuration. Returns a callable AllocationProblem -> {incident: team}.
        Incidents are taken in order_key order; each takes, from p.team_domains[i], the team
        whose members are all on duty and idle NOW (free_at <= now + EPS) and not yet used in
        this event, with the smallest (now + max_m travel(position_m, loc), len(T), natural
        ids). A responder takes at most one incident per event. Never raises.
    Invariants
        No reservations of busy or off-duty responders: T-TS1 with R2 busy -> I1 is omitted
        (the only free team would need R2; (R3,) is busy). T-TS1 with everyone free ->
        {I1: (R1, R2)}. The departure position follows the position rule (SPEC_A2 §3.2).
    References: SPEC_A2 §5.6; SPEC §5.10; OQ-08, OQ-45
    """

    def plan(p: AllocationProblem) -> dict[str, Team]:
        snaps = {r.id: r for r in p.responders
                 if r.free_at <= p.now + EPS and is_on_duty(r.duty, p.now)}
        used: set[str] = set()
        mapping: dict[str, Team] = {}
        for inc in p.incidents:
            best: tuple[float, int, tuple, Team] | None = None
            for team in p.team_domains.get(inc.id, ()):
                if any(m not in snaps or m in used for m in team):
                    continue
                arr = max(p.now + p.travel(planning_position(snaps[m], snaps[m].position,
                                                             snaps[m].duty_index, p.now),
                                           inc.location) for m in team)
                key = (arr, len(team), tuple(natural_key(m) for m in team), team)
                if best is None or key < best:
                    best = key
            if best is not None:
                mapping[inc.id] = best[3]
                used.update(best[3])
        return mapping

    return plan

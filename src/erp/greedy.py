"""Greedy planners (SPEC §5.10, OQ-8; team versions SPEC_A2 §5.6, OQ-45)."""
from __future__ import annotations

from erp.allocation import simulate_schedule, simulate_team_schedule
from erp.config import Config
from erp.model import EPS, AllocationProblem, Planner, Team, natural_key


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

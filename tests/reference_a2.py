"""Reference implementations for the A2 tests ONLY (never imported by erp/).

A new file instead of additions to tests/reference.py, so that no existing test file changes
(SPEC_A2 §1.3; `git diff --diff-filter=MD` on tests/ stays empty).

* Exhaustive enumeration of team assignments (itertools.product over p.team_domains).
* The A1 schedule of SPEC §6.7, copied verbatim from src/erp/allocation.py at tag a2-migrated,
  so T-TS6 compares the team schedule with the frozen A1 numbers, not with itself.
"""
from __future__ import annotations

import itertools
import math
from typing import Callable, Mapping

from erp.model import AllocationProblem, CostTuple, Incident, Team, natural_key, order_key


def exhaustive_team_allocation(p: AllocationProblem,
                               cost_fn: Callable[[AllocationProblem, Mapping[str, Team]], CostTuple | None]
                               ) -> tuple[CostTuple | None, list[dict[str, Team]]]:
    """Minimum cost over every complete assignment of the variables with a non-empty team domain."""
    variables = [i.id for i in p.incidents if p.team_domains.get(i.id)]
    best: CostTuple | None = None
    best_assignments: list[dict[str, Team]] = []
    for values in itertools.product(*(p.team_domains[v] for v in variables)):
        a = dict(zip(variables, values))
        c = cost_fn(p, a)
        if c is None:
            continue
        if best is None or c < best:
            best, best_assignments = c, [a]
        elif c == best:
            best_assignments.append(a)
    return best, best_assignments


def a1_simulate_schedule(p: AllocationProblem, assignment: Mapping[str, str]
                         ) -> dict[str, tuple[float, float]] | None:
    """SPEC §6.7 as implemented in A1 (tag a2-migrated), unchanged."""
    incidents = {i.id: i for i in p.incidents}
    responders = {r.id: r for r in p.responders}
    queues: dict[str, list[Incident]] = {}
    for iid, rid in assignment.items():
        queues.setdefault(rid, []).append(incidents[iid])
    out: dict[str, tuple[float, float]] = {}
    for rid in sorted(queues, key=natural_key):
        r = responders[rid]
        t = max(p.now, r.free_at)
        pos = r.position
        for inc in sorted(queues[rid], key=order_key):
            dep = max(t, inc.timestamp)
            leg = p.travel(pos, inc.location)
            if math.isinf(leg):
                return None
            arr = dep + leg
            fin = arr + inc.time_required
            if p.after_job == "return":
                back = p.travel(inc.location, r.start_location)
                if math.isinf(back):
                    t, pos = fin, inc.location
                else:
                    t, pos = fin + back, r.start_location
            else:
                t, pos = fin, inc.location
            out[inc.id] = (dep, arr)
    return out

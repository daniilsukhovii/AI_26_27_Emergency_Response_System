"""Team CSP allocation: backtracking + MRV + forward checking + branch-and-bound over teams
(SPEC_A2 §5.4; SPEC §5.9 with the value "responder" replaced by "team").

Variables: pending incidents with a non-empty ``p.team_domains`` entry. Values: teams of 1 or 2
responders (minimal covers, A-21). Objective: the lexicographic cost of SPEC_A2 §5.3
(``allocation.team_schedule_cost``); deadlines are soft. This is the default planner (A-32); the
A1 kernels of ``csp.py`` run only with ``--a1-kernels``.

STUDENT kernels: ``select_unassigned_incident``, ``forward_check_teams``,
``solve_team_allocation``. Infra: ``TeamCSPPlanner``, ``team_csp_planner``.
"""
from __future__ import annotations

from typing import Mapping, Sequence


from erp.allocation import team_schedule_cost
from erp.config import Config
from erp.greedy import greedy_team_assignment
from erp.model import AllocationProblem, CostTuple, Team, TeamAllocationResult, TeamPlanner, order_key, natural_key

__all__ = ["select_unassigned_incident", "forward_check_teams", "solve_team_allocation",
           "TeamCSPPlanner", "team_csp_planner"]


# STUDENT:
def select_unassigned_incident(p: AllocationProblem, domains: Mapping[str, Sequence[Team]],
                               assignment: Mapping[str, Team]) -> str:
    """MRV: the unassigned incident with the fewest remaining teams; ties by order_key.

    Contract
        p: the allocation problem (its ``incidents`` give the Incident of each id).
        domains: current domains, incident id -> teams still allowed.
        assignment: the partial assignment, incident id -> team.
        Returns the id of an unassigned incident (a key of ``domains`` that is not in
        ``assignment``) with the smallest current domain, i.e. the fewest remaining teams.
    Invariants
        A one-member and a two-member team count the same (one value each).
        Ties are broken by order_key (SPEC §0): (rank(priority), deadline, timestamp,
        natural id).
        Domain sizes {I1: 3, I2: 1, I3: 2} -> "I2" (T-TC3).
        For problems whose domains hold only one-member teams, the result is the same
        incident as csp.select_unassigned_variable.
    Hints
        The domain size counts teams, not responders: (R1, R2) is one value.
        order_key takes an Incident object, not an id; the incidents are in p.incidents.
        Assigned incidents can still be keys of ``domains``.
    References: SPEC_A2 §5.4; SPEC §0, §5.9; A-21, A-32, T-TC3
    """

    by_id = {}
    for inc in p.incidents:
        by_id[inc.id] = inc

    candidates = []
    for inc_id in domains:
        if inc_id not in assignment:
            candidates.append(inc_id)

    if len(candidates) == 0:
        raise ValueError("There are no unassigned incidents")

    best_id: str = ""
    best_key = None

    for inc_id in candidates:
        key = (len(domains[inc_id]), order_key(by_id[inc_id]))

        if best_key is None or key < best_key:
            best_key = key
            best_id = inc_id

    return best_id


# STUDENT:
def forward_check_teams(p: AllocationProblem, domains: Mapping[str, Sequence[Team]],
                        assignment: Mapping[str, Team], incumbent: CostTuple | None
                        ) -> dict[str, tuple[Team, ...]] | None:
    """Cost-based forward checking after an assignment; None on a wipe-out.

    Contract
        p: the allocation problem; domains: current domains, incident id -> teams;
        assignment: the partial assignment, incident id -> team; incumbent: the cost of the
        best complete assignment known so far, or None.
        Returns the reduced domains as a dict incident id -> tuple of teams, or None if some
        unassigned incident has no team left (wipe-out).
    Invariants
        Every assigned incident Y gets the domain (assignment[Y],).
        For every unassigned incident Y, a team T of domains[Y] is kept iff
        team_schedule_cost(p, assignment ∪ {Y: T}) is not None (chained reachability, duty,
        day end; SPEC_A2 §5.2) and, if incumbent is not None, that cost is lexicographically
        smaller than incumbent.
        Kept teams stay in the order of domains[Y].
        T-TC4: the only value of I1 and of I2 is (R1,), and I2 is reachable from R1's position
        but not from I1's location; after I1 = (R1,) the result is None.
    Hints
        "Lexicographically smaller" is strict: a team whose cost equals the incumbent is
        removed.
        team_schedule_cost returns None for an infeasible schedule; never compare None with
        a tuple.
        The incumbent is a cost tuple, not an assignment.
    References: SPEC_A2 §5.2, §5.3, §5.4; SPEC §5.9; A-23, A-25, T-TC4
    """
    reduced = {}

    for y_id, team in assignment.items():
        reduced[y_id] = (team,)

    for y_id in domains:
        if y_id in assignment:
            continue

        kept = []
        for team in domains[y_id]:
            trial = dict(assignment)
            trial[y_id] = team
            cost = team_schedule_cost(p, trial)
            if cost is None:
                continue

            if incumbent is not None and not (cost < incumbent):
                continue

            kept.append(team)

        if len(kept) == 0:
            return None

        reduced[y_id] = tuple(kept)

    return reduced


# STUDENT:
def solve_team_allocation(p: AllocationProblem, node_limit: int,
                          incumbent: Mapping[str, Team] | None = None) -> TeamAllocationResult:
    """Backtracking + MRV + forward checking + branch-and-bound over teams.

    Contract
        p: the allocation problem; node_limit: maximum number of search nodes (>= 1);
        incumbent: an optional complete assignment incident id -> team (the greedy one).
        Returns TeamAllocationResult(assignment, cost, nodes_expanded, optimal): the
        lexicographically optimal complete assignment under the cost of SPEC_A2 §5.3, its
        cost, the number of search nodes, and optimal = False iff node_limit was hit (then
        the best assignment found so far is returned).
        Variables: the incidents with a non-empty p.team_domains entry; the others are left
        out, without an exception (T-TC6).
        The incumbent is accepted only if it assigns exactly these variables, every value is
        in its domain, and its schedule is feasible; its cost is then the initial bound.
    Invariants
        Value order: increasing team_schedule_cost(partial ∪ {Y: T}); infeasible values are
        skipped; ties broken by (len(T), natural ids of the members).
        Because values are tried in increasing order of this lower bound, the first value
        whose cost is >= the best cost ends the loop (branch-and-bound break, D-08).
        A complete assignment replaces the best one only if its cost is smaller.
        T-TC1 (T-TS1 problem): {I1: (R1, R2)}, cost (0, 0, 0, 250.0).
        T-TC11 (T-TS3 problem): {I1: (R1, R2), I2: (R1, R4)}, cost (0, 1, 0, 1400.0).
        T-TC7: node_limit = 1 with a feasible incumbent -> that incumbent, optimal = False.
        T-TC9: the same problem twice gives an identical result.
        T-TC10: for problems whose domains hold only one-member teams, the result equals
        csp.solve_allocation with r -> (r,) (assignment and cost).
    Hints
        Use select_unassigned_incident and forward_check_teams; the cost and the feasibility
        come from allocation.team_schedule_cost (None = infeasible).
        One responder may appear in the values of several incidents; there is no
        AllDifferent (OQ-04 d, T-26): the schedule serves them one after another.
        Compare costs as tuples (lexicographic, A-11); the last component is a float sum.
        A pair is a valid value even when a single coverer exists (T-21).
    References: SPEC_A2 §5.1, §5.3, §5.4; SPEC §5.9; A-11, A-21, A-32, D-08, OQ-46
    """

    variables = [inc.id for inc in p.incidents if p.team_domains.get(inc.id)]

    domains0 = {id_: tuple(p.team_domains[id_]) for id_ in variables}

    best_assignment = None
    best_cost = None
    nodes: int = 0
    limit_hit: bool = False

    if incumbent is not None:
        if set(incumbent.keys()) == set(variables) and all(incumbent[id_] in domains0[id_] for id_ in variables):
            c = team_schedule_cost(p, incumbent)
            if c is not None:
                best_assignment = dict(incumbent)
                best_cost = c

    if len(variables) == 0:
        return TeamAllocationResult({}, team_schedule_cost(p, {}), nodes_expanded=0, optimal=True)

    root = forward_check_teams(p, domains0, {}, best_cost)
    if root is None:
        return TeamAllocationResult(best_assignment or {}, best_cost, nodes_expanded=nodes, optimal=True)

    def search(assignment, domains):
        nonlocal nodes
        nonlocal limit_hit
        nonlocal best_cost
        nonlocal best_assignment

        if nodes >= node_limit:
            limit_hit = True
            return
        nodes += 1

        if len(assignment) == len(variables):
            cost = team_schedule_cost(p, assignment)
            if cost is not None and (best_cost is None or cost < best_cost):
                best_cost = cost
                best_assignment = dict(assignment)
            return

        y = select_unassigned_incident(p, domains, assignment)

        candidates = []
        for team in domains[y]:
            trial = dict(assignment)
            trial[y] = team
            cost = team_schedule_cost(p, trial)
            if cost is None:
                continue

            tie = (len(team), tuple(natural_key(r) for r in team))
            candidates.append((cost, tie, team))

        candidates.sort(key=lambda x: (x[0], x[1]))

        for cost, tie, team in candidates:
            if best_cost is not None and not (cost < best_cost):
                break

            new_assignment = dict(assignment)
            new_assignment[y] = team

            new_domains = forward_check_teams(p, domains, new_assignment, best_cost)
            if new_domains is None:
                continue

            search(new_assignment, new_domains)

            if limit_hit:
                return
        return

    search({}, root)

    if best_assignment is None:
        return TeamAllocationResult({}, None, nodes_expanded=nodes, optimal=not limit_hit)

    return TeamAllocationResult(best_assignment, best_cost, nodes_expanded=nodes, optimal= not limit_hit)


# infra:
def _is_complete(p: AllocationProblem, mapping: Mapping[str, Team]) -> bool:
    return all(i.id in mapping for i in p.incidents if p.team_domains.get(i.id))


class TeamCSPPlanner:
    """Team planner (callable) wrapping solve_team_allocation; accumulates statistics and log
    messages, like csp.CSPPlanner (SPEC_A2 §5.4)."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.nodes_expanded = 0
        self.all_optimal = True
        self.calls = 0
        self.limit_hits = 0  # calls that hit csp_node_limit (optimal = False)
        self.fallbacks = 0  # calls that used the greedy mapping
        self.messages: list[str] = []

    def __call__(self, p: AllocationProblem) -> dict[str, Team]:
        self.calls += 1
        greedy = greedy_team_assignment(p)
        feasible = _is_complete(p, greedy) and team_schedule_cost(p, greedy) is not None
        res = solve_team_allocation(p, self.cfg.csp_node_limit, greedy if feasible else None)
        self.nodes_expanded += res.nodes_expanded
        self.all_optimal = self.all_optimal and res.optimal
        self.limit_hits += 0 if res.optimal else 1
        self.messages.append(
            f"t={p.now:g}: team CSP {len(p.incidents)} variables, nodes_expanded={res.nodes_expanded}, "
            f"optimal={'yes' if res.optimal else 'no'}, cost={res.cost}")
        if res.cost is None or not _is_complete(p, res.assignment):
            self.fallbacks += 1
            self.messages.append(f"t={p.now:g}: WARNING team CSP found no feasible complete "
                                 f"assignment; falling back to the greedy team mapping")
            return dict(greedy)
        return dict(res.assignment)


def team_csp_planner(cfg: Config) -> TeamPlanner:
    """The default A2 planner: a TeamCSPPlanner for this configuration.

    Contract
        cfg: the run configuration (``csp_node_limit``). Returns a callable
        AllocationProblem -> {incident id: team} with the attributes ``nodes_expanded``,
        ``all_optimal``, ``calls``, ``limit_hits``, ``fallbacks`` and ``messages``.
    Invariants
        Each call runs greedy_team_assignment as the incumbent (used only if complete and
        feasible), then solve_team_allocation; if that returns no feasible complete
        assignment, the greedy team mapping is returned and a warning is logged (SPEC §5.9).
        Until the STUDENT kernels exist, a call raises NotImplementedError.
    References: SPEC_A2 §5.4; SPEC §5.9; A-32
    """
    return TeamCSPPlanner(cfg)

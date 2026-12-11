"""Event-driven rolling-horizon simulation (SPEC §5.11, [D 3]; A2 loop SPEC_A2 §3, §4, §5.7).

Decisions are taken only at decision times; only departures that start now are committed;
everything else is re-planned at the next decision time. A component never sees an incident whose
timestamp is later than the current time [C]: incidents reach ``simulate_day`` only through
``source.release_until(t)``.

``simulate_day`` is the A2 loop (OQ-47 option 3). ``simulate`` keeps the A1 signature: it builds
a ``CsvReplaySource`` from the scenario incidents, the after-job policy of ``cfg.after_job`` and
an A1 planner adapter, then calls ``simulate_day``. It is the only reader of ``.incidents`` of the
scenario in this module (L-AST3).

Profiles (SPEC_A2 §0.2): ``s.shifts is None`` = A1 profile: decision times follow the A1 rule
(incident timestamps and free times, OQ-36 a), every responder is always on duty, and there are
no shift events, no A-36 drives and no overtime (OQ-36 c). Otherwise the A2 profile.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field, replace
from typing import Any, Mapping

from erp.afterjob import AfterJobPolicy, end_of_shift_destination, policy_for
from erp.allocation import build_problem, minimal_covers, planning_position, simulate_team_schedule
from erp.config import Config
from erp.model import (
    EPS, Assignment, Incident, NodeId, Planner, Responder, ResponderSnapshot, Scenario, Team,
    TeamPlanner, natural_key, order_key,
)
from erp.replay import CsvReplaySource, IncidentSource
from erp.roadnet import RoadNetwork
from erp.routing import RouteCache
from erp.shifts import duty_interval, is_on_duty, shift_boundaries

# order of state transitions with equal times (SPEC_A2 §4): service ends, move ends, shift ends,
# drive-back ends, shift starts
_RANK = {"service_end": 2, "move_end": 3, "idle_end": 3, "shift_end": 4, "drive_end": 5,
         "shift_start": 6}


@dataclass(frozen=True)
class SimulationResult:
    assignments: tuple[Assignment, ...]
    unhandled: Mapping[str, str]          # incident id -> reason ("no capable responder" | "unreachable" | "end of day")
    event_log: tuple[str, ...]
    planner_calls: int
    csp_nodes_expanded: int
    csp_all_optimal: bool
    overtime: Mapping[tuple[str, int], float] = field(default_factory=dict)   # (responder, shift) -> s, A2 only
    released: tuple[Incident, ...] = ()   # every incident released during the run, in release order
    moves: int = 0                        # after-job moves (return mode) started
    drives_back: int = 0                  # end-of-shift drives (A-36) started
    csp_limit_hits: int = 0               # planner calls that hit csp_node_limit
    forecast_decisions: int = 0           # forecast mode: after-job decisions of on-duty responders
    forecast_away: int = 0                # ... in which the station is not the responder's own base


class _A1PlannerAdapter:
    """Turns an A1 planner (incident -> responder id) into a team planner (incident -> (r,))."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner

    def __call__(self, p: Any) -> dict[str, Team]:
        return {iid: (v,) if isinstance(v, str) else tuple(v) for iid, v in dict(self.inner(p)).items()}

    def __getattr__(self, name: str) -> Any:            # messages, nodes_expanded, all_optimal, ...
        return getattr(self.inner, name)


def as_team_planner(planner: Planner | TeamPlanner) -> TeamPlanner:
    """Wrap an A1 planner so that it returns teams: each responder id r becomes (r,).

    Contract
        planner: a callable AllocationProblem -> {incident: responder id} (A1: csp_planner,
        greedy_planner) or -> {incident: team}. Returns a callable AllocationProblem ->
        {incident: team}; values that are already tuples pass through. Attributes of the
        inner planner (messages, nodes_expanded, all_optimal, ...) are readable on the wrapper.
    Invariants
        {"I1": "R2"} -> {"I1": ("R2",)}; {"I1": ("R1", "R2")} unchanged. csp.py stays unchanged.
    References: SPEC_A2 §4; OQ-47
    """
    return _A1PlannerAdapter(planner)


@dataclass
class _Resp:
    """Simulator state of one responder (SPEC_A2 §3.1)."""
    r: Responder
    duty: tuple[tuple[float, float], ...] | None      # None = always on duty (A1 profile)
    activity: str
    position: NodeId                 # where it is, or where it will be when it becomes idle
    free_at: float                   # time it becomes idle (planning model, SPEC_A2 §3.4)
    duty_index: int | None = None    # interval of its last departure (position rule)
    open_shift: int | None = None    # a shift that ended; its t_back is still unknown
    job_location: NodeId | None = None
    job_finish: float | None = None  # service end F of the current job (forecast mode)


@dataclass(frozen=True)
class _PlanView:
    """Planning view of a responder (position, free time) handed to build_problem."""
    position: NodeId
    free_at: float
    duty_index: int | None



def _push(heap: list, t: float, kind: str, rid: str, payload: Any = None) -> None:
    heapq.heappush(heap, (t, _RANK[kind], natural_key(rid), rid, kind, payload))


def simulate_day(s: Scenario, net: RoadNetwork, cfg: Config, planner: TeamPlanner,
                 router: RouteCache, source: IncidentSource,
                 after_job: AfterJobPolicy) -> SimulationResult:
    """Simulate one day: release incidents at decision times, plan teams, commit departures.

    Contract
        s: city, responders and roster (``s.shifts``; None = A1 profile); its ``incidents`` are
        never read. net/router: the road network and route cache. cfg: tick, day_end H,
        duty_rule, event_timing, after_job. planner: AllocationProblem -> {incident: team}.
        source: the only supplier of incidents (release_until; next_timestamp_after for
        incident timing). after_job: destination of on-duty responders after a job.
        Returns a SimulationResult (assignments, unhandled reasons, event log, planner and CSP
        counters, overtime per (responder, shift), released incidents, move counts).
        Raises ValueError if the planner returns a non-pending incident or a team that is not
        in p.team_domains[i]; ValueError from the source for bad times; InputError I024.
    Invariants
        Decision times: ticks kΔ < H, shift boundaries, every time a responder becomes idle,
        and H (final release, no planning); with incident timing (and always in the A1
        profile) the ticks are replaced by the incident timestamps (OQ-36 a, OQ-39). After H
        only state transitions happen. A team is committed at t iff every member is on duty and
        idle, the incident heads each member's planned queue, and its planned departure is t
        (SPEC_A2 §5.7); one Assignment per member. T-21: (R1, R2) depart at 0. T-24: an
        incident at 107 is first planned at 120. T-25: nothing departs at or after H; pending
        incidents are "end of day". Deterministic for equal inputs.
        Overtime of shift j whose job ends after the next shift start s_{j+1} (OQ-48, option
        2): t_back(r, j) = s_{j+1}, so overtime(r, j) = s_{j+1} − e_j; with shifts [0, 1000)
        and [1200, 5000) and a job from 900 to 1600, overtime(r, 0) = 200. Every t_back is
        capped at s_{j+1}, also for a drive back or a move still running then (OQ-48 addition
        b) and for the end of a move without a route back (OQ-49 c).
        Forecast mode (cfg.after_job "forecast", after_job = the StationPolicy of the model):
        every service end F is a decision time for the after-job decision only (release up to
        F, destination s*(r, F)); planning happens there only if it is also a decision time of
        (i)–(iii), e.g. a responder becomes idle at F. The planner gets p.move_target[r] =
        s*(r, now) for every responder, and a responder still on a job is planned as moving to
        it after F (OQ-38). In the on-site and return modes nothing of this applies (A-28).
    Hints
        State transitions at equal times run in the order service ends, move ends, shift ends,
        drive-back ends, shift starts; responders in natural id order. Free means
        free_at <= t + EPS (SPEC §0).
    Complexity: O(#decision times · planner cost)
    References: SPEC_A2 §3, §4, §5.7, §6.7; SPEC §5.11; A-03, A-22 … A-25, A-30, A-31, A-36, OQ-36, OQ-37, OQ-38, OQ-47, OQ-48, OQ-49
    """
    a1_profile = s.shifts is None
    day_end = cfg.day_end
    forecast = cfg.after_job == "forecast"
    incident_timing = a1_profile or cfg.event_timing == "incident"
    if incident_timing and not hasattr(source, "next_timestamp_after"):
        raise ValueError("incident event timing needs a CSV replay source (OQ-39)")

    log: list[str] = []
    heap: list = []
    state: dict[str, _Resp] = {}
    for rid in sorted(s.responders, key=natural_key):
        r = s.responders[rid]
        duty = None if a1_profile else tuple(s.shifts.get(rid, ()))   # type: ignore[union-attr]
        free = r.free_at_start
        busy = free > 0.0
        state[rid] = _Resp(r=r, duty=duty, activity="initial_busy" if busy else "idle",
                           position=r.start_location, free_at=free)
        if busy:
            _push(heap, free, "idle_end", rid)
        if duty is not None:
            for j, (a, b) in enumerate(duty):
                if a > 0.0:
                    _push(heap, a, "shift_start", rid, j)
                if b <= day_end:
                    _push(heap, b, "shift_end", rid, j)
    boundaries = list(shift_boundaries(None if a1_profile else s.shifts, day_end))

    overtime: dict[tuple[str, int], float] = {}
    if not a1_profile:
        for rid, st in state.items():
            for j in range(len(st.duty or ())):
                overtime[(rid, j)] = 0.0
    released: list[Incident] = []
    pending: dict[str, Incident] = {}
    assignments: list[Assignment] = []
    counters = {"planner_calls": 0, "moves": 0, "drives_back": 0, "fc_decisions": 0, "fc_away": 0}

    def on_duty(st: _Resp, t: float) -> bool:
        return st.duty is None or is_on_duty(st.duty, t)

    def record_back(st: _Resp, t_back: float) -> None:
        if st.open_shift is not None:
            j = st.open_shift
            if j + 1 < len(st.duty):                                     # type: ignore[arg-type]
                t_back = min(t_back, st.duty[j + 1][0])                  # type: ignore[index]  # OQ-48 b, OQ-49 c
            overtime[(st.r.id, j)] = max(0.0, t_back - st.duty[j][1])    # type: ignore[index]
            st.open_shift = None

    def drive_back(st: _Resp, t: float, where: NodeId) -> None:
        """A-36: drive from ``where`` to start_location starting at t."""
        home = end_of_shift_destination(st.r)
        if where == home:
            st.activity, st.position, st.free_at = "idle", home, t
            record_back(st, t)
            return
        route = router.route(where, home)
        if route is None:
            log.append(f"t={t:g}: WARNING {st.r.id} has no route back from {where} to {home}; "
                       f"stays at {where}")
            st.activity, st.position, st.free_at = "idle", where, t
            record_back(st, t)
            return
        st.activity, st.position, st.free_at = "driving_back", home, t + route.cost
        counters["drives_back"] += 1
        _push(heap, st.free_at, "drive_end", st.r.id)
        log.append(f"t={t:g}: {st.r.id} drives back {where} -> {home}, arrives {st.free_at:g}")

    def after_job_outcome(st: _Resp, loc: NodeId, f: float,
                          planned: NodeId | None = None) -> tuple[str, NodeId, float, NodeId]:
        """(activity, position, free_at, intended destination) after a service end at f; the
        planning model equals the executed rule in M1 (SPEC_A2 §3.4). planned: the planning
        destination of a forecast move that has not started (OQ-38)."""
        if a1_profile or on_duty(st, f):
            dest = planned if planned is not None else after_job.destination(st.r, loc, f)
            kind = "moving"
        else:
            dest = end_of_shift_destination(st.r)                     # A-36
            kind = "driving_back"
        if dest == loc:
            return "idle", loc, f, dest
        route = router.route(loc, dest)
        if route is None:                                             # OQ-07: stays on site
            return "idle", loc, f, dest
        return kind, dest, f + route.cost, dest

    def process_until(t: float) -> None:
        while heap and heap[0][0] <= t + EPS:
            te, _, _, rid, kind, payload = heapq.heappop(heap)
            st = state[rid]
            if kind == "service_end":
                loc = payload
                st.job_location = None
                st.job_finish = None
                if not a1_profile and on_duty(st, te) and st.open_shift is not None:
                    # a job of shift j ended inside a later shift (OQ-48, option 2):
                    # t_back(r, j) = s_{j+1}, so overtime(r, j) = s_{j+1} - e_j
                    record_back(st, st.duty[st.open_shift + 1][0])          # type: ignore[index]
                activity, pos, free, dest = after_job_outcome(st, loc, te)
                if forecast and (a1_profile or on_duty(st, te)):
                    counters["fc_decisions"] += 1
                    if dest != st.r.start_location:
                        counters["fc_away"] += 1
                if activity == "idle":
                    if dest != loc:
                        log.append(f"t={te:g}: WARNING {rid} has no route from {loc} to {dest}; "
                                   f"stays at {loc}")
                    st.activity, st.position, st.free_at = "idle", pos, free
                    if not a1_profile and not on_duty(st, te):
                        record_back(st, te)                           # t_back = end of the last job
                elif activity == "moving":
                    st.activity, st.position, st.free_at = "moving", pos, free
                    counters["moves"] += 1
                    _push(heap, free, "move_end", rid)
                else:
                    st.activity, st.position, st.free_at = "driving_back", pos, free
                    counters["drives_back"] += 1
                    _push(heap, free, "drive_end", rid)
            elif kind == "move_end":
                if a1_profile or on_duty(st, te) or st.position == st.r.start_location:
                    st.activity, st.free_at = "idle", te
                    if st.position == st.r.start_location and not a1_profile:
                        record_back(st, te)
                    elif forecast and not a1_profile and st.open_shift is not None:
                        record_back(st, te)          # a forecast move into the next shift (OQ-48 b)
                else:
                    drive_back(st, te, st.position)
            elif kind in ("idle_end", "drive_end"):
                st.activity, st.free_at = "idle", te
                if not a1_profile and (kind == "drive_end" or not on_duty(st, te)):
                    record_back(st, te)
            elif kind == "shift_end":
                if st.activity == "idle":
                    st.open_shift = payload
                    drive_back(st, te, st.position)
                else:
                    if st.activity == "job" and st.open_shift is not None:
                        # one job spans the whole next shift: OQ-48 option 2 for the earlier one
                        record_back(st, st.duty[st.open_shift + 1][0])      # type: ignore[index]
                    st.open_shift = payload
            elif kind == "shift_start":
                if st.activity == "idle":
                    st.position = st.r.start_location                  # A-23 a

    def forecast_view(t: float) -> tuple[dict[str, NodeId], dict[str, Any]]:
        """move_target = s*(r, t) for every responder, and the planning view in which a
        responder still on a job moves to its s*(r, t) after F (OQ-38, SPEC_A2 §3.4)."""
        targets = {rid: after_job.destination(st.r, st.r.start_location, t) for rid, st in state.items()}
        view: dict[str, Any] = {}
        for rid, st in state.items():
            if st.activity == "job" and st.job_finish is not None and (a1_profile or on_duty(st, st.job_finish)):
                _, pos, free, _ = after_job_outcome(st, st.job_location, st.job_finish,   # type: ignore[arg-type]
                                                    planned=targets[rid])
                view[rid] = _PlanView(pos, free, st.duty_index)
            else:
                view[rid] = st
        return targets, view

    def plan_and_commit(t: float) -> bool:
        """One planner call at t; returns True if a commit produced a zero-length job."""
        if forecast:
            targets, view = forecast_view(t)
            p = replace(build_problem(t, list(pending.values()), view, s, router, cfg), move_target=targets)
        else:
            p = build_problem(t, list(pending.values()), state, s, router, cfg)
        counters["planner_calls"] += 1
        mapping = dict(planner(p))
        msgs = getattr(planner, "messages", None)
        if msgs is not None:
            log.extend(msgs)
            msgs.clear()
        for iid, team in mapping.items():
            if iid not in pending:
                raise ValueError(f"planner assigned unknown or non-pending incident {iid}")
            if tuple(team) not in p.team_domains.get(iid, ()):
                raise ValueError(f"planner assigned team {team} to {iid}, which is not in its domain "
                                 f"(capability, duty or reachability)")
        heads: dict[str, str] = {}
        for iid in sorted(mapping, key=lambda k: order_key(pending[k])):
            for m in mapping[iid]:
                heads.setdefault(m, iid)
        snaps: dict[str, ResponderSnapshot] = {r.id: r for r in p.responders}
        used: set[str] = set()
        new: list[Assignment] = []
        repeat = False
        for iid in sorted(mapping, key=lambda k: order_key(pending[k])):
            team = tuple(mapping[iid])
            if not all(state[m].activity == "idle" and state[m].free_at <= t + EPS and on_duty(state[m], t)
                       and m not in used and heads[m] == iid for m in team):
                continue
            if cfg.duty_rule == "strict":
                one = simulate_team_schedule(p, {iid: team})
                if one is None or one[iid].departure > t + EPS:
                    continue                                       # planned later (strict rule)
            inc = pending[iid]
            routes = {}
            for m in team:
                st = state[m]
                start = planning_position(snaps[m], st.position, st.duty_index, t)
                routes[m] = router.route(start, inc.location)
            if any(rt is None for rt in routes.values()):
                log.append(f"t={t:g}: WARNING planner chose {team} for {iid}, but {inc.location} is "
                           f"unreachable; not dispatched")
                continue
            arrivals = {m: t + routes[m].cost for m in team}
            service_start = max(arrivals.values())
            finish = service_start + inc.time_required
            for m in team:
                st = state[m]
                st.duty_index = duty_interval(st.duty, t)
                st.job_location = inc.location
                st.job_finish = finish
                activity, pos, free, _ = after_job_outcome(st, inc.location, finish,
                                                           p.move_target.get(m) if forecast else None)
                st.activity, st.position, st.free_at = "job", pos, free
                _push(heap, finish, "service_end", m, inc.location)
                new.append(Assignment(m, iid, routes[m].path, t))
                log.append(f"t={t:g}: dispatch {m} -> {iid} via {'-'.join(routes[m].path)}, "
                           f"arrival {arrivals[m]:g}, service start {service_start:g}, "
                           f"free at {st.free_at:g} at {st.position}")
                if st.free_at <= t + EPS:                          # zero-length job: free again now
                    repeat = True
            used.update(team)
            del pending[iid]
        new.sort(key=lambda a: natural_key(a.responder_id))
        assignments.extend(new)
        return repeat

    t = 0.0
    tick_k = 0
    plan_ok = True                       # False only at a forecast service end that is no other decision time
    while True:
        if t <= day_end:
            new_incs = source.release_until(t)
            for inc in new_incs:
                if inc.timestamp > t:
                    raise ValueError(f"future knowledge: source released {inc.id} "
                                     f"(timestamp {inc.timestamp}) at {t}")
                released.append(inc)
                pending[inc.id] = inc
        process_until(t)
        if forecast and not plan_ok:     # (iv): after-job decision only, unless someone became idle at t
            plan_ok = any(st.activity == "idle" and abs(st.free_at - t) <= EPS for st in state.values())
        if t < day_end and plan_ok:
            guard = 0
            while pending and any(st.activity == "idle" and on_duty(st, t) for st in state.values()):
                repeat = plan_and_commit(t)
                guard += 1
                if not (repeat and pending) or guard > 10_000:
                    break
                process_until(t)
        # next decision time
        cands: list[float] = []
        if t < day_end:
            if incident_timing:
                nxt = source.next_timestamp_after(t)                      # type: ignore[attr-defined]
                if nxt is not None and nxt <= day_end:
                    cands.append(nxt)
            else:
                while tick_k * cfg.tick <= t:
                    tick_k += 1
                if tick_k * cfg.tick < day_end:
                    cands.append(tick_k * cfg.tick)
            cands.append(day_end)
        cands += [b for b in boundaries if b > t][:1]
        if forecast:                     # a job's planned free time is not an event; its service end is (iv)
            cands += [st.free_at for st in state.values() if st.activity != "job" and st.free_at > t + EPS]
            ends = [st.job_finish for st in state.values()
                    if st.activity == "job" and st.job_finish is not None and st.job_finish > t + EPS]
            if not cands and not ends:
                break
            t_reg = min(cands, default=math.inf)
            t = min(t_reg, min(ends, default=math.inf))
            plan_ok = t_reg <= t
            continue
        cands += [st.free_at for st in state.values() if st.free_at > t + EPS]
        if not cands:
            break
        t = min(cands)
    process_until(math.inf)

    unhandled: dict[str, str] = {}
    for inc in sorted(pending.values(), key=lambda i: natural_key(i.id)):
        if a1_profile:
            capable = any(inc.skills <= r.capabilities for r in s.responders.values())
            reason = "unreachable" if capable else "no capable responder"         # OQ-6, [T 1], [T 2]
        else:
            snaps_all = [ResponderSnapshot(r.id, r.capabilities, r.start_location, r.start_location, 0.0)
                         for r in s.responders.values()]
            covers = minimal_covers(inc.skills, snaps_all)
            if not covers:
                reason = "no capable responder"
            elif all(any(math.isinf(router.travel_time(s.responders[m].start_location, inc.location))
                         for m in team) for team in covers):
                reason = "unreachable"
            else:
                reason = "end of day"
        unhandled[inc.id] = reason
        log.append(f"end: {inc.id} unhandled ({reason})")

    return SimulationResult(
        assignments=tuple(assignments), unhandled=unhandled, event_log=tuple(log),
        planner_calls=counters["planner_calls"],
        csp_nodes_expanded=int(getattr(planner, "nodes_expanded", 0)),
        csp_all_optimal=bool(getattr(planner, "all_optimal", True)),
        overtime=overtime, released=tuple(released), moves=counters["moves"],
        drives_back=counters["drives_back"],
        csp_limit_hits=int(getattr(planner, "limit_hits", 0)),
        forecast_decisions=counters["fc_decisions"], forecast_away=counters["fc_away"])


def simulate(s: Scenario, net: RoadNetwork, cfg: Config,
             planner: Planner | TeamPlanner, router: RouteCache) -> SimulationResult:
    """A1 entry point (OQ-47): replay ``s.incidents`` through the A2 loop ``simulate_day``.

    Contract
        Same signature and result type as A1: s, net, cfg, planner (A1: incident -> responder
        id, or a team planner), router. Builds CsvReplaySource(s.incidents), the after-job
        policy of cfg.after_job and as_team_planner(planner), then returns simulate_day(...).
        Raises as simulate_day.
    Invariants
        The only read of ``s.incidents`` in this module (L-AST3). On the A1 scenarios (A1
        profile) the plan equals the A1 plan, so the five A1 test calls keep working and
        results/ is reproduced byte for byte (T-A1REG).
    References: SPEC_A2 §4, §10.12, §10.14; OQ-36, OQ-47
    """
    source = CsvReplaySource(s.incidents)
    return simulate_day(s, net, cfg, as_team_planner(planner), router, source,
                        policy_for(cfg.after_job))

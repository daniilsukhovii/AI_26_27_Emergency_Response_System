"""Plan validator (SPEC §5.12, checks §7).

Independent check of the planner: every responder timeline is rebuilt only from
``plan + scenario + network`` (§7, rules of §6.7). The module shares the edge model of
``erp.roadnet`` with the planner (limitation L2) but never imports simulate, csp, greedy,
search, routing or allocation (dependency rule, SPEC §3.2); shortest paths come from the
module's own ``dijkstra_all``.

Malformed plan.json (choice for SPEC §5.12 / E101): ``load_plan_json`` never raises on a
bad file. If the file cannot be read or is not valid JSON it returns a ``PlanLoadError``
value instead of the parsed JSON; ``validate_plan`` turns that value into E101 with the
reason in the message. A file that parses but whose top level is not a list also gives E101.

Units: all times in seconds (s).
"""
from __future__ import annotations

import bisect
import heapq
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Sequence

from erp.config import Config
from erp.model import (
    EPS, Assignment, Incident, IncidentOutcome, Interval, Issue, NodeId, Responder, Scenario, Team,
    TimelineEntry, natural_key,
)
from erp.roadnet import RoadNetwork

PLAN_KEYS: tuple[str, ...] = ("responder_id", "incident_id", "path", "time")
W302_TOL = 1e-6   # s, tolerance of the route-optimality cross-check (§7.2 W302)


@dataclass(frozen=True)
class PlanLoadError:
    """Returned by ``load_plan_json`` instead of raising; reported as E101 by validate_plan."""
    path: str
    reason: str


# ------------------------------------------------------------------ shortest paths

def dijkstra_all(net: RoadNetwork, source: NodeId) -> dict[NodeId, float]:
    """Shortest expected travel time (s) from ``source`` to every node of the network, over
    usable roads only (``net.neighbours``). Unreachable nodes map to ``math.inf``.

    Own implementation, independent of erp/search.py. Raises ValueError for an unknown node.
    """
    if source not in net.nodes:
        raise ValueError(f"unknown node {source!r}")
    dist: dict[NodeId, float] = {n: math.inf for n in net.nodes}
    dist[source] = 0.0
    settled: set[NodeId] = set()
    heap: list[tuple[float, tuple[str, int], NodeId]] = [(0.0, natural_key(source), source)]
    while heap:
        d, _, u = heapq.heappop(heap)
        if u in settled:
            continue
        settled.add(u)
        for v, w in net.neighbours(u):
            if v in settled:
                continue
            nd = d + w
            if nd < dist[v]:
                dist[v] = nd
                heapq.heappush(heap, (nd, natural_key(v), v))
    return dist


class _Distances:
    """Memoised dijkstra_all per source node (one validation run)."""

    def __init__(self, net: RoadNetwork) -> None:
        self._net = net
        self._cache: dict[NodeId, dict[NodeId, float]] = {}

    def __call__(self, u: NodeId, v: NodeId) -> float:
        if u not in self._cache:
            self._cache[u] = dijkstra_all(self._net, u)
        return self._cache[u].get(v, math.inf)


# ------------------------------------------------------------------ timeline reconstruction

def _issue(code: str, entry: int | None, message: str) -> Issue:
    severity = "error" if code.startswith("E") else "warning"
    return Issue(code=code, severity=severity, entry=entry, message=message)


def _initial_state(r: Responder) -> tuple[NodeId, float]:
    """(position, free time in s) at t = 0 [D 2]: start_location, time_until_available if Busy.
    Derived from the raw CSV fields, not from ``Responder.free_at_start`` (which the simulator
    uses), so this rule is checked independently."""
    return r.start_location, (0.0 if r.available else r.time_until_available)


def _check_path(s: Scenario, net: RoadNetwork, k: int, a: Assignment,
                inc: Incident, pos: NodeId, dist: _Distances) -> tuple[float, list[Issue]]:
    """Path checks E301-E304, W301, W302. Returns (path cost in s, issues)."""
    issues: list[Issue] = []
    path = a.path
    if path[0] != pos:
        issues.append(_issue("E301", k, f"{a.responder_id}: path starts at {path[0]}, but the "
                                        f"responder is at {pos} at departure"))
    if path[-1] != inc.location:
        issues.append(_issue("E302", k, f"path ends at {path[-1]}, but {inc.id} is at {inc.location}"))
    for u, v in zip(path, path[1:]):
        if (u, v) not in s.roads:
            issues.append(_issue("E303", k, f"{u}->{v} is not a road of the graph"))
        elif not net.is_usable(u, v):
            b = net.beliefs[(u, v)].status["Blocked"] if (u, v) in net.beliefs else math.nan
            issues.append(_issue("E304", k, f"{u}->{v} is a removed road (P(Blocked) = {b:.6f} "
                                            f">= tau)"))
    if len(set(path)) < len(path):
        issues.append(_issue("W301", k, "path visits a node more than once"))
    cost = net.path_cost(path)
    if math.isfinite(cost):
        best = dist(path[0], path[-1])
        if cost > best + W302_TOL:
            issues.append(_issue("W302", k, f"path cost {cost:.4f} s > shortest {path[0]}->"
                                            f"{path[-1]} {best:.4f} s"))
    return cost, issues


def reconstruct_timeline(s: Scenario, net: RoadNetwork, cfg: Config,
                         plan: Sequence[Assignment]) -> tuple[dict[str, list[TimelineEntry]], list[Issue]]:
    """Rebuild every responder's timeline from plan + scenario + network only (SPEC §7).

    Per responder r: pos = start_location, free = time_until_available if Busy else 0 [D 2].
    Its entries are processed in order of ``time`` (ties: plan order). For each entry:
    departure = time, arrival = time + net.path_cost(path), finish = arrival + time_required;
    on-site: pos = incident location, free = finish; return: pos = start_location,
    free = finish + dijkstra(incident location -> start_location), or (no route back, OQ-7)
    pos = incident location, free = finish.

    Usable on its own (run.py --no-validate). Entries with an unknown responder / incident /
    node, an empty path or an already-seen incident are reported (E201/E202/E203/E106/E204)
    and left out of the timeline; ``Issue.entry`` is the index in ``plan``.
    Checks E301-E304, E401-E404, W301, W302, W401, W402 are reported here.

    If an entry's path cost is infinite (E303/E304), its arrival is ∞ in the timeline, but the
    responder's free time for the *next* entry is taken as the lower bound
    ``departure + time_required``, so a broken path does not cascade into E404 on later jobs.

    Returns ({responder id: entries in time order} for responders with ≥ 1 entry, issues).
    """
    issues: list[Issue] = []
    incidents = {i.id: i for i in s.incidents}
    dist = _Distances(net)

    seen: set[str] = set()
    per_resp: dict[str, list[tuple[int, Assignment]]] = {}
    for k, a in enumerate(plan):
        bad = False
        if a.responder_id not in s.responders:
            issues.append(_issue("E201", k, f"unknown responder {a.responder_id!r}"))
            bad = True
        if a.incident_id not in incidents:
            issues.append(_issue("E202", k, f"unknown incident {a.incident_id!r}"))
            bad = True
        if len(a.path) == 0:
            issues.append(_issue("E106", k, "path is empty"))
            bad = True
        else:
            unknown = [n for n in a.path if n not in s.nodes]
            if unknown:
                issues.append(_issue("E203", k, f"path node(s) not in the graph: {unknown}"))
                bad = True
        if a.incident_id in seen:
            issues.append(_issue("E204", k, f"{a.incident_id} appears in more than one entry"))
            bad = True
        if a.incident_id in incidents:
            seen.add(a.incident_id)
        if not bad:
            per_resp.setdefault(a.responder_id, []).append((k, a))

    timeline: dict[str, list[TimelineEntry]] = {}
    for rid in sorted(per_resp, key=natural_key):
        r = s.responders[rid]
        entries = sorted(per_resp[rid], key=lambda ka: (ka[1].time, ka[0]))   # stable: plan order
        pos, free = _initial_state(r)
        first = True
        out: list[TimelineEntry] = []
        for k, a in entries:
            inc = incidents[a.incident_id]
            t = float(a.time)
            if inc.required_capability not in r.capabilities:
                issues.append(_issue("E401", k, f"{rid} lacks capability {inc.required_capability!r} "
                                                f"required by {inc.id}"))
            if t < inc.timestamp:                                        # exact, no EPS [C]
                issues.append(_issue("E402", k, f"departure {t:g} s before {inc.id} is known "
                                                f"(timestamp {inc.timestamp:g} s)"))
            if first:
                if not r.available and t < r.time_until_available - EPS:
                    issues.append(_issue("E403", k, f"{rid} is Busy until {r.time_until_available:g} s "
                                                    f"but departs at {t:g} s"))
            elif t < free - EPS:
                issues.append(_issue("E404", k, f"{rid} departs at {t:g} s but is busy with its "
                                                f"previous job until {free:.4f} s"))
            earliest = max(inc.timestamp, free)
            if t > earliest + EPS:
                issues.append(_issue("W402", k, f"{rid} departs at {t:g} s, could depart at "
                                                f"{earliest:.4f} s"))

            cost, path_issues = _check_path(s, net, k, a, inc, pos, dist)
            issues.extend(path_issues)
            arrival = t + cost
            finish = arrival + inc.time_required
            if math.isfinite(arrival) and arrival > inc.deadline + EPS:
                issues.append(_issue("W401", k, f"{inc.id} ({inc.priority}) arrives at {arrival:.4f} s, "
                                                f"deadline {inc.deadline:g} s"))
            next_free = finish if math.isfinite(finish) else t + inc.time_required   # lower bound
            new_pos: NodeId = inc.location
            if cfg.after_job == "return":
                back = dist(inc.location, r.start_location)
                if math.isfinite(back):
                    new_pos, next_free = r.start_location, next_free + back
                # else OQ-7: stays at the incident location, free at finish
            out.append(TimelineEntry(
                assignment=a, start_node=a.path[0], departure=t, arrival=arrival, finish=finish,
                free_at=next_free if math.isfinite(finish) else math.inf,
                position_after=new_pos,
                deadline_met=arrival <= inc.deadline + EPS,
                response_time=arrival - inc.timestamp))
            pos, free, first = new_pos, next_free, False
        timeline[rid] = out
    return timeline, issues


# ------------------------------------------------------------------ raw plan parsing

def _is_number(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _as_float(x: int | float) -> float:
    """JSON integers may exceed the float range: such a time is treated as +inf (E105)."""
    try:
        return float(x)
    except OverflowError:
        return math.inf if x > 0 else -math.inf


def _parse_entry(k: int, e: object, issues: list[Issue]) -> Assignment | None:
    """Structural checks E102-E106, W101 for one plan entry. None if the entry is rejected."""
    if not isinstance(e, dict):
        issues.append(_issue("E102", k, f"entry is not a JSON object ({type(e).__name__})"))
        return None
    missing = [key for key in PLAN_KEYS if key not in e]
    extra = sorted(str(key) for key in e if key not in PLAN_KEYS)
    if extra:
        issues.append(_issue("W101", k, f"extra key(s) {extra}"))
    if missing:
        issues.append(_issue("E103", k, f"missing key(s) {missing}"))
        return None
    wrong: list[str] = []
    if not isinstance(e["responder_id"], str):
        wrong.append("responder_id is not a string")
    if not isinstance(e["incident_id"], str):
        wrong.append("incident_id is not a string")
    path = e["path"]
    if not isinstance(path, list) or not all(isinstance(n, str) for n in path):
        wrong.append("path is not a list of strings")
    if not _is_number(e["time"]):
        wrong.append(f"time is not a number ({type(e['time']).__name__})")
    if wrong:
        issues.append(_issue("E104", k, "; ".join(wrong)))
        return None
    t = _as_float(e["time"])
    if not math.isfinite(t) or t < 0:
        issues.append(_issue("E105", k, f"time {e['time']!r} is NaN, infinite or negative"))
        return None
    return Assignment(responder_id=e["responder_id"], incident_id=e["incident_id"],
                      path=tuple(path), time=t)


def _final_positions(s: Scenario, timeline: Mapping[str, list[TimelineEntry]]) -> dict[str, NodeId]:
    """Responder position at the end of its timeline (start_location if it has no entry)."""
    out: dict[str, NodeId] = {}
    for rid, r in s.responders.items():
        entries = timeline.get(rid)
        out[rid] = entries[-1].position_after if entries else r.start_location
    return out


def validate_plan(s: Scenario, net: RoadNetwork, cfg: Config,
                  raw_plan: object) -> tuple[list[Assignment], dict[str, list[TimelineEntry]], list[Issue]]:
    """Validate a parsed plan.json (or a PlanLoadError from load_plan_json) against SPEC §7.

    ``net`` must be built with the run's tau / multipliers; ``cfg.after_job`` selects the
    reconstruction mode. Returns (accepted assignments, timeline, issues). Accepted =
    entries that pass the structural and reference checks (E101-E106, E201-E204); only those
    enter the timeline. Issues are sorted by entry index (global issues last).
    """
    if isinstance(raw_plan, PlanLoadError):
        return [], {}, [_issue("E101", None, f"{raw_plan.path}: {raw_plan.reason}")]
    if not isinstance(raw_plan, list):
        return [], {}, [_issue("E101", None, f"top level of plan.json is {type(raw_plan).__name__}, "
                                             f"not a list")]
    issues: list[Issue] = []
    parsed: list[tuple[int, Assignment]] = []
    mentioned: set[str] = set()      # incident ids named by any object entry (even rejected ones)
    for k, e in enumerate(raw_plan):
        if isinstance(e, dict) and isinstance(e.get("incident_id"), str):
            mentioned.add(e["incident_id"])
        a = _parse_entry(k, e, issues)
        if a is not None:
            parsed.append((k, a))

    # E201-E204 and the timeline checks; map the timeline's indices back to plan indices.
    index = [k for k, _ in parsed]
    timeline, tl_issues = reconstruct_timeline(s, net, cfg, [a for _, a in parsed])
    issues.extend(Issue(i.code, i.severity, None if i.entry is None else index[i.entry], i.message)
                  for i in tl_issues)
    accepted_ids = {id(e.assignment) for lst in timeline.values() for e in lst}
    accepted = [a for _, a in parsed if id(a) in accepted_ids]

    # Coverage: E501 / W501 / W502 against the final positions (OQ-6).
    final = _final_positions(s, timeline)
    dist = _Distances(net)
    for inc in s.incidents:
        if inc.id in mentioned:
            continue
        capable = [rid for rid, r in s.responders.items() if inc.required_capability in r.capabilities]
        if not capable:
            issues.append(_issue("W501", None, f"{inc.id} unhandled: no responder has "
                                               f"{inc.required_capability!r}"))
            continue
        reach = [rid for rid in capable if math.isfinite(dist(final[rid], inc.location))]
        if reach:
            issues.append(_issue("E501", None, f"{inc.id} is not in the plan, but capable responder(s) "
                                               f"{reach} can reach {inc.location}"))
        else:
            issues.append(_issue("W502", None, f"{inc.id} unhandled: capable responder(s) {capable} "
                                               f"cannot reach {inc.location}"))

    issues.sort(key=lambda i: (i.entry is None, i.entry if i.entry is not None else 0))  # stable
    return accepted, timeline, issues


def load_plan_json(path: Path) -> object:
    """Parse plan.json. Never raises on a bad file: an unreadable file or invalid JSON
    (including nesting too deep for the parser) returns a ``PlanLoadError``, which
    validate_plan reports as E101. ``NaN`` / ``Infinity`` literals are accepted by the parser
    and reported as E105 by validate_plan."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return PlanLoadError(str(path), f"cannot read file ({exc})")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        return PlanLoadError(str(path), f"not valid JSON ({exc})")
    except RecursionError:
        return PlanLoadError(str(path), "not valid JSON (nesting too deep)")


# ------------------------------------------------------------------ A2 entry points (SPEC_A2 §7)
# Written in a separate session that does not see the planner code (independent check, as in A1).
# Own duty-interval logic (SPEC_A2 §3.2), own Dijkstra; no import of shifts, afterjob, allocation,
# simulate, csp*, greedy, search, routing, release or replay (SPEC_A2 §1.4).

AfterJobDestination = Callable[[Responder, float, NodeId, Sequence[Incident]], NodeId]
"""Injected forecast policy (SPEC_A2 §7.1 item 3): (responder, service end F, incident location,
incidents with timestamp < F) -> destination node of the after-job move."""

_MAX_DUTY_ITERATIONS = 10_000   # bound of the common-departure fixpoint (values only increase)


def _duty_roster(s: Scenario, cfg: Config) -> dict[str, tuple[Interval, ...]]:
    """D(r) per responder: shifts.csv in the A2 profile, ((0, H),) in the A1 profile (A-32)."""
    if s.shifts is None:
        return {rid: ((0.0, float(cfg.day_end)),) for rid in s.responders}
    return {rid: tuple(sorted(s.shifts.get(rid, ()))) for rid in s.responders}


def _interval_of(duty: Sequence[Interval], t: float) -> int | None:
    """Index j with s_j <= t < e_j (exact comparisons, SPEC_A2 §0.3), else None."""
    for j, (a, b) in enumerate(duty):
        if a <= t < b:
            return j
    return None


def _end_after(duty: Sequence[Interval], t: float) -> float:
    """Smallest shift end > t: the end of the interval of t if on duty at t; inf if none."""
    for _, b in duty:
        if b > t:
            return b
    return math.inf


def _start_after(duty: Sequence[Interval], t: float) -> float | None:
    """Smallest shift start > t, else None."""
    for a, _ in duty:
        if a > t:
            return a
    return None


def _earliest_on_duty(duty: Sequence[Interval], x: float, day_end: float) -> float | None:
    """SPEC_A2 §3.2 earliest_departure: x if on duty at x and x < H; else the next s_j < H."""
    if x < day_end and _interval_of(duty, x) is not None:
        return x
    nxt = _start_after(duty, x)
    return nxt if nxt is not None and nxt < day_end else None


@dataclass(frozen=True)
class _Job:
    """One accepted entry of a responder, with its reconstructed after-job state."""
    k: int                 # index in the plan given to reconstruct_timeline_a2
    departure: float       # s
    finish: float          # s, team finish F (lower bound if a path cost is infinite)
    idle_at: float         # s, end of the job, its after-job move and an A-36 drive after it
    position: NodeId       # position at idle_at
    ends: tuple[float, ...]  # s, ends of the move / drive segments after F


class _Walk:
    """State shared by the per-responder reconstruction of one plan (SPEC_A2 §7.1)."""

    def __init__(self, s: Scenario, cfg: Config, dist: _Distances,
                 policy: AfterJobDestination | None) -> None:
        self.s = s
        self.cfg = cfg
        self.dist = dist
        self.policy = policy
        self.a2 = s.shifts is not None
        self.duty = _duty_roster(s, cfg)
        self._by_time = sorted(s.incidents, key=lambda i: (i.timestamp, natural_key(i.id)))
        self._stamps = [i.timestamp for i in self._by_time]

    def _known_before(self, t: float) -> tuple[Incident, ...]:
        """Scenario incidents with timestamp < t (strict, SPEC_A2 §7.1 item 3)."""
        return tuple(self._by_time[:bisect.bisect_left(self._stamps, t)])

    def _on_duty(self, rid: str, t: float) -> bool:
        return _interval_of(self.duty[rid], t) is not None

    def _settle(self, r: Responder, finish: float, loc: NodeId) -> tuple[float, NodeId, tuple[float, ...]]:
        """After-job state of r whose job at loc ends at finish: (idle time, position, segment ends).

        On duty at F (always in the A1 profile): the rule of the mode (SPEC_A2 §3.4); a move that
        ends off duty away from start_location continues as an A-36 drive. Off duty at F (A2
        profile): A-36 drive to start_location. No route: the responder stays (OQ-07, A-36).
        """
        st = r.start_location
        t, p = finish, loc
        ends: list[float] = []
        if not self.a2 or self._on_duty(r.id, finish):
            mode = self.cfg.after_job
            if mode == "on-site":
                dest = loc
            elif mode == "return":
                dest = st
            else:
                assert self.policy is not None
                dest = self.policy(r, finish, loc, self._known_before(finish))
                if dest not in self.s.nodes:
                    raise ValueError(f"after_job_policy returned unknown node {dest!r} for {r.id}")
            if dest != p:
                leg = self.dist(p, dest)
                if math.isfinite(leg):
                    t, p = t + leg, dest
                    ends.append(t)
                    if self.a2 and p != st and not self._on_duty(r.id, t):      # A-36 after the move
                        back = self.dist(p, st)
                        if math.isfinite(back):
                            t, p = t + back, st
                            ends.append(t)
        elif p != st:                                                         # A-36 after the job
            back = self.dist(p, st)
            if math.isfinite(back):
                t, p = t + back, st
                ends.append(t)
        return t, p, tuple(ends)

    def _shift_end_drive(self, r: Responder, job: _Job, next_departure: float) -> float | None:
        """End of the A-36 drive that starts at the shift end e_j while r is idle away from
        start_location (on duty in interval j, no departure before e_j); None if there is none."""
        if not self.a2 or job.position == r.start_location:
            return None
        j = _interval_of(self.duty[r.id], job.idle_at)
        if j is None:
            return None
        e = self.duty[r.id][j][1]
        if next_departure < e:
            return None
        back = self.dist(job.position, r.start_location)
        return e + back if math.isfinite(back) else None

    def _overtime(self, r: Responder, jobs: Sequence[_Job]) -> dict[int, float]:
        """overtime(r, j) = max(0, t_back(r, j) − e_j) for every shift j (SPEC_A2 §3.5, OQ-48)."""
        duty = self.duty[r.id]
        st = r.start_location
        deps = [jb.departure for jb in jobs]
        out: dict[int, float] = {}
        for j, (sj, ej) in enumerate(duty):
            nxt = duty[j + 1][0] if j + 1 < len(duty) else None
            n = bisect.bisect_left(deps, ej)            # jobs that departed before e_j
            if n == 0:
                t_back = ej                             # idle at start_location (initial state)
            else:
                last = jobs[n - 1]
                if last.idle_at >= ej:                  # job, move or drive running at e_j
                    t_back = last.idle_at
                elif last.position == st or last.idle_at < sj:
                    t_back = ej                         # at start_location (A-23 a at s_j)
                else:                                   # idle away at e_j: A-36 drive from e_j
                    back = self.dist(last.position, st)
                    t_back = ej + back if math.isfinite(back) else ej
            if nxt is not None:
                t_back = min(t_back, nxt)               # OQ-48 option 2 and its addition
            out[j] = max(0.0, t_back - ej)
        return out

    def _earliest_team_departure(self, members: Sequence[str], x: float,
                                finish_at: Callable[[float], float],
                                back: Mapping[str, float]) -> float | None:
        """SPEC_A2 §3.2 earliest_common_departure from x; with the strict rule, a member whose
        finish + drive back exceeds its interval end moves the search to its next shift start."""
        h = self.cfg.day_end
        strict = self.cfg.duty_rule == "strict"
        t = x
        for _ in range(_MAX_DUTY_ITERATIONS):
            cands: list[float] = []
            for m in members:
                e = _earliest_on_duty(self.duty[m], t, h)
                if e is None:
                    return None
                if strict:
                    j = _interval_of(self.duty[m], e)
                    f = finish_at(e)
                    if j is not None and math.isfinite(f) and f + back[m] > self.duty[m][j][1] + EPS:
                        e = _start_after(self.duty[m], e)
                        if e is None or e >= h:
                            return None
                cands.append(e)
            t2 = max(cands)
            if t2 == t:
                return t
            t = t2
        return None


def _decision_time_index(times: Sequence[float]) -> list[float]:
    return sorted(set(times))


def _first_decision_time(dts: Sequence[float], y: float, tick: float, day_end: float) -> float:
    """Smallest decision time >= y (EPS): reconstructed event times or a tick kΔ < H."""
    best = math.inf
    i = bisect.bisect_left(dts, y - EPS)
    if i < len(dts):
        best = dts[i]
    k = math.ceil((y - EPS) / tick)
    if k * tick < day_end:
        best = min(best, k * tick)
    return best


def _is_decision_time(dts: Sequence[float], t: float, tick: float, day_end: float) -> bool:
    """t in {kΔ : 0 <= kΔ < H} ∪ dts, with EPS (SPEC_A2 §7.3 W403)."""
    k = round(t / tick)
    if 0 <= k * tick < day_end and abs(t - k * tick) <= EPS:
        return True
    i = bisect.bisect_left(dts, t - EPS)
    return i < len(dts) and dts[i] <= t + EPS


def reconstruct_timeline_a2(s: Scenario, net: RoadNetwork, cfg: Config, plan: Sequence[Assignment],
                            *, after_job_policy: AfterJobDestination | None = None
                            ) -> tuple[dict[str, list[TimelineEntry]], dict[str, IncidentOutcome],
                                       dict[tuple[str, int], float], list[Issue]]:
    """Rebuild every responder timeline, the team outcomes and the overtime of an A2 plan.

    Contract
        s: the scenario (its incidents: the CSV day, or the incidents released during the run;
        ``s.shifts`` the roster, None = A1 profile with D(r) = ((0, H),)); net: the network of
        the run; cfg: after_job, duty_rule, day_end (H), tick (Δ), event_timing; plan: the
        entries of plan.json (``Issue.entry`` = index in ``plan``). after_job_policy: the
        injected forecast policy of SPEC_A2 §7.1 item 3, called as policy(responder, F,
        incident location, incidents with timestamp < F) -> destination node; used only with
        cfg.after_job == "forecast". Returns (timeline: responder id -> entries in time order,
        for responders with >= 1 accepted entry; outcomes: incident id -> IncidentOutcome for
        every incident whose accepted entries form a covering team; overtime: (responder id,
        shift index from 0) -> s for every shift of the roster ({} in the A1 profile); issues).
        Raises ValueError with after_job "forecast" and no policy, or if the policy returns a
        node that is not in the graph.
    Invariants
        Entries with an unknown responder / incident / node or an empty path (E201, E202,
        E203, E106), a repeated (responder, incident) pair (E204, OQ-34) or a third entry of
        an incident (E205) are reported and left out; the rest are accepted. Per incident:
        arrival_e = time_e + path cost, S = max arrival, F = S + time_required (A-22); team
        checks E401 (1 entry), E206, E207 (2 entries), E408 (different times). Per responder,
        in order of time (ties: plan order): position at departure = start_location for the
        first entry or after a shift end (departure >= end of the interval of the previous
        departure), otherwise the position after the previous job and its move (SPEC_A2 §3.2);
        E301-E304, W301, W302 as SPEC §7; E402 exact; E403 (first entry, Busy at t = 0);
        E404 against the free time, which includes the wait for the partner, the after-job
        move and A-36 drives; E407 time >= H (then E405 / E406 are not checked); E405 off
        duty; E406 with duty_rule strict: F + T(loc, start_location) > end of the interval +
        EPS (drive term 0 without a route back or in the A1 profile). Warnings W401 (once per
        incident, S > deadline + EPS), W402 (later than the first decision time at or after
        the team's earliest common departure), W403 (not a decision time), W404 (overtime > 0).
        Overtime (SPEC_A2 §3.5, OQ-48 option 2 and addition): T-23 (shift [0, 7200), finish
        7990, drive back 250 s) -> 1040 s; a job, move or drive still running at the next
        shift start s_{j+1} gives t_back = s_{j+1}.
    Hints
        Usable on its own (run.py --no-validate). The response time of a TimelineEntry is
        S − timestamp (A-22), its finish the team finish F, its service_start S.
        If a path cost is infinite (E303 / E304), S and F are infinite, but the free time used
        for later entries is the lower bound from the finite arrivals, so the error does not
        cascade into E404 (as in A1).
    Complexity: O(E log E + R · D + Dijkstra per distinct source node) time, O(E + V) memory
    References: SPEC_A2 §3.2, §3.4, §3.5, §7.1, §7.2, §7.3; SPEC §7; A-21 … A-25, A-31, A-36,
        OQ-34, OQ-37, OQ-40, OQ-48
    """
    if cfg.after_job == "forecast" and after_job_policy is None:
        raise ValueError("after_job 'forecast' needs an after_job_policy (SPEC_A2 §7.1 item 3)")
    issues: list[Issue] = []
    incidents = {i.id: i for i in s.incidents}
    dist = _Distances(net)
    walk = _Walk(s, cfg, dist, after_job_policy if cfg.after_job == "forecast" else None)
    h = float(cfg.day_end)

    # 1. reference checks, E204 (narrowed, OQ-34) and E205
    pairs: set[tuple[str, str]] = set()
    team_entries: dict[str, list[int]] = {}
    accepted: list[int] = []
    for k, a in enumerate(plan):
        bad = False
        if a.responder_id not in s.responders:
            issues.append(_issue("E201", k, f"unknown responder {a.responder_id!r}"))
            bad = True
        if a.incident_id not in incidents:
            issues.append(_issue("E202", k, f"unknown incident {a.incident_id!r}"))
            bad = True
        if len(a.path) == 0:
            issues.append(_issue("E106", k, "path is empty"))
            bad = True
        else:
            unknown = [n for n in a.path if n not in s.nodes]
            if unknown:
                issues.append(_issue("E203", k, f"path node(s) not in the graph: {unknown}"))
                bad = True
        pair = (a.responder_id, a.incident_id)
        if pair in pairs:
            issues.append(_issue("E204", k, f"{a.responder_id} appears twice for {a.incident_id}"))
            bad = True
        if a.incident_id in incidents:
            pairs.add(pair)
        if not bad:
            ks = team_entries.setdefault(a.incident_id, [])
            if len(ks) >= 2:
                issues.append(_issue("E205", k, f"{a.incident_id} has more than 2 entries (a team has "
                                                f"at most 2 members, A-21)"))
                bad = True
            else:
                ks.append(k)
        if not bad:
            accepted.append(k)

    # 2. team checks and team times (A-21, A-22, OQ-34, OQ-37)
    arrival: dict[int, float] = {k: float(plan[k].time) + net.path_cost(plan[k].path) for k in accepted}
    team_of: dict[str, Team] = {}
    covers: dict[str, bool] = {}
    service: dict[str, float] = {}
    finish: dict[str, float] = {}
    finish_lb: dict[str, float] = {}
    for iid, ks in team_entries.items():
        inc = incidents[iid]
        req = inc.skills
        rids = [plan[k].responder_id for k in ks]
        team_of[iid] = tuple(sorted(rids, key=natural_key))
        caps = [s.responders[rid].capabilities for rid in rids]
        if len(ks) == 1:
            covers[iid] = req <= caps[0]
            if not covers[iid]:
                issues.append(_issue("E401", ks[0], f"{rids[0]} lacks {sorted(req - caps[0])} required "
                                                    f"by {iid} ({inc.required_capability!r})"))
        else:
            covers[iid] = req <= (caps[0] | caps[1])
            if not covers[iid]:
                issues.append(_issue("E206", ks[0], f"team {'+'.join(team_of[iid])} lacks "
                                                    f"{sorted(req - (caps[0] | caps[1]))} required by {iid}"))
            else:
                alone = [rid for rid, c in zip(rids, caps) if req <= c]
                if alone:
                    issues.append(_issue("E207", ks[0], f"team {'+'.join(team_of[iid])} for {iid} is not "
                                                        f"minimal: {alone[0]} covers "
                                                        f"{inc.required_capability!r} alone"))
            t0, t1 = float(plan[ks[0]].time), float(plan[ks[1]].time)
            if t0 != t1:
                issues.append(_issue("E408", ks[1], f"team of {iid}: {rids[1]} departs at {t1:g} s, "
                                                    f"{rids[0]} at {t0:g} s (OQ-37: common departure)"))
        arr = [arrival[k] for k in ks]
        service[iid] = max(arr)
        finish[iid] = service[iid] + inc.time_required
        lb = max(arrival[k] if math.isfinite(arrival[k]) else float(plan[k].time) for k in ks)
        finish_lb[iid] = lb + inc.time_required

    # 3. per-responder walk
    per_resp: dict[str, list[int]] = {}
    for k in accepted:
        per_resp.setdefault(plan[k].responder_id, []).append(k)
    timeline: dict[str, list[TimelineEntry]] = {}
    jobs_of: dict[str, list[_Job]] = {}
    free_before: dict[int, float] = {}
    event_times: list[float] = []
    strict = cfg.duty_rule == "strict"
    for rid in sorted(per_resp, key=natural_key):
        r = s.responders[rid]
        st = r.start_location
        duty = walk.duty[rid]
        ks = sorted(per_resp[rid], key=lambda k: (plan[k].time, k))
        jobs: list[_Job] = []
        out: list[TimelineEntry] = []
        for n, k in enumerate(ks):
            a = plan[k]
            inc = incidents[a.incident_id]
            t = float(a.time)
            if not jobs:
                pos = st
                free = 0.0 if r.available else r.time_until_available
                if not r.available and t < r.time_until_available - EPS:
                    issues.append(_issue("E403", k, f"{rid} is Busy until {r.time_until_available:g} s "
                                                    f"but departs at {t:g} s"))
            else:
                prev = jobs[-1]
                free = prev.idle_at
                drive_end = walk._shift_end_drive(r, prev, t)
                if drive_end is not None:
                    free = drive_end
                pos = st if t >= _end_after(duty, prev.departure) else prev.position   # §3.2, A-23 a
                if t < free - EPS:
                    issues.append(_issue("E404", k, f"{rid} departs at {t:g} s but is busy until "
                                                    f"{free:.4f} s (previous job, wait for the partner, "
                                                    f"after-job move or A-36 drive)"))
            free_before[k] = free
            if t < inc.timestamp:                                        # exact, no EPS [C]
                issues.append(_issue("E402", k, f"departure {t:g} s before {inc.id} is known "
                                                f"(timestamp {inc.timestamp:g} s)"))
            j = _interval_of(duty, t)
            if t >= h:
                issues.append(_issue("E407", k, f"{rid} departs at {t:g} s >= day end {h:g} s (A-25)"))
            elif j is None:
                issues.append(_issue("E405", k, f"{rid} departs at {t:g} s while off duty "
                                                f"(duty intervals {list(duty)})"))
            elif strict and math.isfinite(finish[inc.id]):
                back = dist(inc.location, st) if walk.a2 else 0.0
                back = back if math.isfinite(back) else 0.0
                if finish[inc.id] + back > duty[j][1] + EPS:
                    issues.append(_issue("E406", k, f"{rid}: finish {finish[inc.id]:.4f} s + drive back "
                                                    f"{back:.4f} s > shift end {duty[j][1]:g} s "
                                                    f"(--duty-rule strict)"))
            _, path_issues = _check_path(s, net, k, a, inc, pos, dist)
            issues.extend(path_issues)

            f_team = finish[inc.id]
            f_used = f_team if math.isfinite(f_team) else finish_lb[inc.id]
            idle_at, position, ends = walk._settle(r, f_used, inc.location)
            job = _Job(k, t, f_used, idle_at, position, ends)
            jobs.append(job)
            event_times.extend(ends)
            event_times.append(idle_at)
            if cfg.after_job == "forecast":
                event_times.append(f_used)
            next_dep = float(plan[ks[n + 1]].time) if n + 1 < len(ks) else math.inf
            drive_end = walk._shift_end_drive(r, job, next_dep)
            if drive_end is not None:
                event_times.append(drive_end)
            srv = service[inc.id]
            out.append(TimelineEntry(
                assignment=a, start_node=a.path[0], departure=t, arrival=arrival[k], finish=f_team,
                free_at=idle_at if math.isfinite(f_team) else math.inf, position_after=position,
                deadline_met=srv <= inc.deadline + EPS, response_time=srv - inc.timestamp,
                team=team_of[inc.id], service_start=srv))
        timeline[rid] = out
        jobs_of[rid] = jobs

    # 4. overtime per shift (A2 profile only, OQ-36 c)
    overtime: dict[tuple[str, int], float] = {}
    if walk.a2:
        for rid in sorted(s.responders, key=natural_key):
            ot = walk._overtime(s.responders[rid], jobs_of.get(rid, []))
            for j, v in ot.items():
                overtime[(rid, j)] = v
                if v > 0:
                    sj, ej = walk.duty[rid][j]
                    issues.append(_issue("W404", None, f"overtime {v:.1f} s: {rid}, shift {j + 1} "
                                                       f"[{sj:g}, {ej:g})"))

    # 5. decision times (A-24): W403, W402
    for r in s.responders.values():
        if not r.available:
            event_times.append(r.time_until_available)
    if walk.a2:
        for duty in walk.duty.values():
            for a_, b_ in duty:
                event_times.extend((a_, b_))
    if cfg.event_timing == "incident" or not walk.a2:
        event_times.extend(i.timestamp for i in s.incidents)
    dts = _decision_time_index(event_times)
    for k in accepted:
        t = float(plan[k].time)
        if not _is_decision_time(dts, t, cfg.tick, h):
            issues.append(_issue("W403", k, f"departure {t:g} s is not a decision time (tick, shift "
                                            f"boundary or free time of a responder, A-24)"))
    for iid, ks in team_entries.items():
        inc = incidents[iid]
        members = [plan[k].responder_id for k in ks]
        costs = [arrival[k] - float(plan[k].time) for k in ks]
        x = max([inc.timestamp] + [free_before[k] for k in ks])
        back = {}
        for m in members:
            b = dist(inc.location, s.responders[m].start_location) if walk.a2 else 0.0
            back[m] = b if math.isfinite(b) else 0.0

        def finish_at(d: float, _c: list[float] = costs, _tr: float = inc.time_required) -> float:
            return max(d + c for c in _c) + _tr

        earliest = walk._earliest_team_departure(members, x, finish_at, back)
        if earliest is None:
            continue
        could = _first_decision_time(dts, earliest, cfg.tick, h)
        for k in ks:
            t = float(plan[k].time)
            if t > could + EPS:
                issues.append(_issue("W402", k, f"{plan[k].responder_id} departs at {t:g} s, the team "
                                                f"could depart at {could:.4f} s"))

    # 6. deadlines (W401, once per incident) and outcomes
    outcomes: dict[str, IncidentOutcome] = {}
    for iid in sorted(team_entries, key=natural_key):
        inc = incidents[iid]
        ks = team_entries[iid]
        srv = service[iid]
        if math.isfinite(srv) and srv > inc.deadline + EPS:
            issues.append(_issue("W401", min(ks), f"{iid} ({inc.priority}) service starts at {srv:.4f} s, "
                                                  f"deadline {inc.deadline:g} s"))
        if covers[iid]:
            outcomes[iid] = IncidentOutcome(
                incident_id=iid, team=team_of[iid],
                departures={plan[k].responder_id: float(plan[k].time) for k in ks},
                arrivals={plan[k].responder_id: arrival[k] for k in ks},
                service_start=srv, finish=finish[iid], deadline_met=srv <= inc.deadline + EPS,
                response_time=srv - inc.timestamp)
    return timeline, outcomes, overtime, issues


def _minimal_covers(s: Scenario, inc: Incident) -> list[Team]:
    """cover(i) of SPEC_A2 §5.1 over the whole roster (duty ignored, T-01)."""
    req = inc.skills
    rids = sorted(s.responders, key=natural_key)
    singles = [rid for rid in rids if req <= s.responders[rid].capabilities]
    teams: list[Team] = [(rid,) for rid in singles]
    single_set = set(singles)
    for x, r1 in enumerate(rids):
        if r1 in single_set:
            continue
        c1 = s.responders[r1].capabilities
        for r2 in rids[x + 1:]:
            if r2 not in single_set and req <= (c1 | s.responders[r2].capabilities):
                teams.append((r1, r2))
    return teams


def validate_plan_a2(s: Scenario, net: RoadNetwork, cfg: Config, raw_plan: object,
                     *, after_job_policy: AfterJobDestination | None = None
                     ) -> tuple[list[Assignment], dict[str, list[TimelineEntry]],
                                dict[str, IncidentOutcome], dict[tuple[str, int], float], list[Issue]]:
    """Validate a parsed A2 plan.json: (accepted, timeline, outcomes, overtime, issues).

    Contract
        s, net, cfg, after_job_policy as reconstruct_timeline_a2; raw_plan: parsed plan.json or
        a PlanLoadError. Returns (accepted assignments, timeline, outcomes: dict[str,
        IncidentOutcome], overtime, issues); issues sorted by plan index, global ones last.
        Raises ValueError with after_job "forecast" and no policy.
    Invariants
        Structural checks E101-E106 and W101 as SPEC §7; then reconstruct_timeline_a2 (codes of
        SPEC_A2 §7.2 / §7.3). Accepted = entries that pass E101-E106 and E201-E205. An incident
        that no object entry names: A2 profile (OQ-35) W501 if no team of <= 2 in the roster
        covers it, W502 if no covering team can reach its location from its members'
        start_locations, else W503 "unhandled (end of day)"; never E501. A1 profile (no
        shifts.csv): E501 / W501 / W502 against the final positions, as SPEC §7.
        The A1 functions keep their signatures and A1-profile results; run.py uses this entry
        point only in the A2 profile. A valid pipeline plan gives zero errors.
    References: SPEC_A2 §7.1 item 5, §7.2, §7.3, §10.7; SPEC §7; OQ-34, OQ-35, OQ-36
    """
    if cfg.after_job == "forecast" and after_job_policy is None:
        raise ValueError("after_job 'forecast' needs an after_job_policy (SPEC_A2 §7.1 item 3)")
    if isinstance(raw_plan, PlanLoadError) or not isinstance(raw_plan, list):
        msg = (f"{raw_plan.path}: {raw_plan.reason}" if isinstance(raw_plan, PlanLoadError)
               else f"top level of plan.json is {type(raw_plan).__name__}, not a list")
        _, _, overtime, _ = reconstruct_timeline_a2(s, net, cfg, [], after_job_policy=after_job_policy)
        return [], {}, {}, overtime, [_issue("E101", None, msg)]
    issues: list[Issue] = []
    parsed: list[tuple[int, Assignment]] = []
    mentioned: set[str] = set()      # incident ids named by any object entry (even rejected ones)
    for k, e in enumerate(raw_plan):
        if isinstance(e, dict) and isinstance(e.get("incident_id"), str):
            mentioned.add(e["incident_id"])
        a = _parse_entry(k, e, issues)
        if a is not None:
            parsed.append((k, a))

    index = [k for k, _ in parsed]
    timeline, outcomes, overtime, tl_issues = reconstruct_timeline_a2(
        s, net, cfg, [a for _, a in parsed], after_job_policy=after_job_policy)
    issues.extend(Issue(i.code, i.severity, None if i.entry is None else index[i.entry], i.message)
                  for i in tl_issues)
    accepted_ids = {id(e.assignment) for lst in timeline.values() for e in lst}
    accepted = [a for _, a in parsed if id(a) in accepted_ids]

    dist = _Distances(net)
    final = _final_positions(s, timeline)
    for inc in s.incidents:
        if inc.id in mentioned:
            continue
        teams = _minimal_covers(s, inc)
        if not teams:
            issues.append(_issue("W501", None, f"{inc.id} unhandled: no team of <= 2 responders covers "
                                               f"{inc.required_capability!r}"))
            continue
        if s.shifts is None:                                   # A1 profile: SPEC §7 (OQ-35, OQ-36 c)
            reach = [t for t in teams if all(math.isfinite(dist(final[m], inc.location)) for m in t)]
            if reach:
                issues.append(_issue("E501", None, f"{inc.id} is not in the plan, but covering team(s) "
                                                   f"{['+'.join(t) for t in reach]} can reach {inc.location}"))
            else:
                issues.append(_issue("W502", None, f"{inc.id} unhandled: covering team(s) cannot reach "
                                                   f"{inc.location}"))
            continue
        starts = {m: s.responders[m].start_location for t in teams for m in t}
        if not any(all(math.isfinite(dist(starts[m], inc.location)) for m in t) for t in teams):
            issues.append(_issue("W502", None, f"{inc.id} unhandled: no covering team can reach "
                                               f"{inc.location} from its start locations"))
        else:
            issues.append(_issue("W503", None, f"{inc.id} unhandled (end of day): covering teams exist "
                                               f"and can reach {inc.location}"))

    issues.sort(key=lambda i: (i.entry is None, i.entry if i.entry is not None else 0))  # stable
    return accepted, timeline, outcomes, overtime, issues

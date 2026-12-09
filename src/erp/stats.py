"""Statistics (SPEC §5.13, formulas §6.8, [D 9], [D 10]).

Computed from the validator timeline (never from simulator internals), except the reasons of
unhandled incidents, which come from ``SimulationResult.unhandled`` (plan.json does not record
why an incident was not dispatched):
response time = arrival - incident timestamp (s); % deadlines met is over ALL incidents
(unhandled = missed). Dependency rule (§3.2): no import of simulate / csp / greedy / search /
routing / allocation.

A2 (SPEC_A2 §8.2, §8.3; A-22, A-29, A-36): ``compute_statistics_a2`` works per incident on the
validator outcomes (``IncidentOutcome``, one per incident with a complete team): handled iff a
complete covering team is in the plan; arrive = service start (last arrival); response = S −
timestamp; met ⇔ S ≤ deadline + EPS. It also never imports csp_team, release, afterjob or forecast
(SPEC_A2 §1.4).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Sequence

from erp.model import EPS, Incident, IncidentOutcome, Scenario, TimelineEntry, natural_key

UNHANDLED_REASONS = ("no capable responder", "unreachable", "end of day")   # SPEC_A2 §4


@dataclass(frozen=True)
class IncidentStat:
    id: str
    priority: str
    responder: str | None
    depart: float | None          # s
    arrive: float | None          # s
    deadline: float               # s
    response: float | None        # s, arrive - timestamp
    status: str                   # "met" | "late" | "unhandled"
    reason: str | None            # unhandled reason


@dataclass(frozen=True)
class Statistics:
    n_total: int
    n_handled: int
    n_unhandled: int
    n_late: int
    responders_used: int
    avg_response_time: float | None          # s
    pct_deadlines_met: float | None          # %
    pct_critical_met: float | None           # %
    missed_by_class: tuple[int, int, int]    # Critical, High, Medium/Low
    per_incident: tuple[IncidentStat, ...]   # natural incident id order
    n_met: int = 0
    n_critical: int = 0
    n_critical_met: int = 0


def compute_statistics(s: Scenario, timeline: Mapping[str, list[TimelineEntry]],
                       unhandled: Mapping[str, str]) -> Statistics:
    entries: dict[str, TimelineEntry] = {}
    for lst in timeline.values():
        for e in lst:
            iid = e.assignment.incident_id
            if iid in entries:
                raise ValueError(f"incident {iid} appears twice in the timeline")
            entries[iid] = e
    responders_used = len({e.assignment.responder_id for e in entries.values()})

    per: list[IncidentStat] = []
    met = late = crit_total = crit_met = 0
    missed = {"Critical": 0, "High": 0, "Medium/Low": 0}
    responses: list[float] = []
    for inc in sorted(s.incidents, key=lambda i: natural_key(i.id)):
        e = entries.get(inc.id)
        if e is None:
            ok = False
            per.append(IncidentStat(inc.id, inc.priority, None, None, None, inc.deadline, None,
                                    "unhandled", unhandled.get(inc.id)))
        else:
            ok = e.arrival <= inc.deadline + EPS
            response = e.arrival - inc.timestamp                 # [D 9]
            responses.append(response)
            per.append(IncidentStat(inc.id, inc.priority, e.assignment.responder_id, e.departure,
                                    e.arrival, inc.deadline, response, "met" if ok else "late", None))
            if not ok:
                late += 1
        if inc.priority == "Critical":
            crit_total += 1
            crit_met += int(ok)
        if ok:
            met += 1
        else:
            cls = inc.priority if inc.priority in ("Critical", "High") else "Medium/Low"
            missed[cls] += 1

    n = len(s.incidents)
    h = len(entries)
    return Statistics(
        n_total=n, n_handled=h, n_unhandled=n - h, n_late=late,
        responders_used=responders_used,
        avg_response_time=(sum(responses) / h) if h else None,
        pct_deadlines_met=(100.0 * met / n) if n else None,          # [D 10]
        pct_critical_met=(100.0 * crit_met / crit_total) if crit_total else None,
        missed_by_class=(missed["Critical"], missed["High"], missed["Medium/Low"]),
        per_incident=tuple(per), n_met=met, n_critical=crit_total, n_critical_met=crit_met)


@dataclass(frozen=True)
class StatisticsA2:
    """A1 statistics with A-22 values plus the A2 details of SPEC_A2 §8.2 / §8.3."""
    base: Statistics                          # A1 header and per-incident table (team column "R1+R2")
    unhandled_by_reason: Mapping[str, int]    # every reason of UNHANDLED_REASONS (+ others seen)
    n_team_incidents: int                     # handled by 2 responders
    n_single_incidents: int                   # handled by 1 responder
    avg_response_1skill: float | None         # s, handled 1-skill incidents
    n_handled_1skill: int
    avg_response_2skill: float | None         # s, handled 2-skill incidents
    n_handled_2skill: int
    pct_met_1skill: float | None              # %, over all 1-skill incidents (unhandled = missed)
    n_met_1skill: int
    n_total_1skill: int
    pct_met_2skill: float | None
    n_met_2skill: int
    n_total_2skill: int
    overtime_total: float                     # s
    overtime_shifts: int                      # shifts with overtime > 0
    n_shifts: int                             # shifts in the roster
    overtime_max: float                       # s
    overtime_max_at: tuple[str, int] | None   # (responder, shift index from 0) of the maximum


def outcomes_from_timeline(s: Scenario, timeline: Mapping[str, list[TimelineEntry]]
                           ) -> dict[str, IncidentOutcome]:
    """One-member IncidentOutcomes from an A1 validator timeline (A1 profile metrics).

    Contract
        s: the scenario (incidents); timeline: responder id -> entries (A1 validator). Returns
        incident id -> IncidentOutcome with team (r,), service_start = arrival (A-22 for one
        member). Raises ValueError if an incident appears twice.
    Invariants
        An entry departing at 0 and arriving at 100 for an incident with timestamp 0 and
        deadline 300 -> IncidentOutcome(team=("R1",), service_start=100, deadline_met=True,
        response_time=100).
    References: SPEC_A2 §2.7, §8.3; SPEC §6.8; A-22
    """
    incidents = {i.id: i for i in s.incidents}
    out: dict[str, IncidentOutcome] = {}
    for lst in timeline.values():
        for e in lst:
            iid = e.assignment.incident_id
            if iid in out:
                raise ValueError(f"incident {iid} appears twice in the timeline")
            inc = incidents[iid]
            rid = e.assignment.responder_id
            out[iid] = IncidentOutcome(incident_id=iid, team=(rid,), departures={rid: e.departure},
                                       arrivals={rid: e.arrival}, service_start=e.arrival,
                                       finish=e.finish, deadline_met=e.arrival <= inc.deadline + EPS,
                                       response_time=e.arrival - inc.timestamp)
    return out


def _mean(xs: Sequence[float]) -> float | None:
    return (sum(xs) / len(xs)) if xs else None


def compute_statistics_a2(incidents: Sequence[Incident], outcomes: Mapping[str, IncidentOutcome],
                          unhandled: Mapping[str, str],
                          overtime: Mapping[tuple[str, int], float]) -> StatisticsA2:
    """Statistics per incident from validator outcomes (A-22), with the A2 details.

    Contract
        incidents: every incident of the day (CSV, or released during the run); outcomes:
        incident id -> IncidentOutcome for incidents with a complete team in the plan;
        unhandled: incident id -> reason (from the simulation); overtime: (responder, shift
        index) -> s for every shift of the roster ({} in the A1 profile). Returns StatisticsA2.
        Raises KeyError if an outcome names an unknown incident.
    Invariants
        handled = len(outcomes); response = S − timestamp; met ⇔ S ≤ deadline + EPS; % met over
        all incidents (unhandled = missed); responders used = distinct members of the outcome
        teams. 1-skill / 2-skill = incidents with 1 / 2 required skills (an incident with more
        skills is in neither group, only in the totals). Example (SPEC_A2 §10.8): two 1-skill
        incidents handled with responses 100 and 200, one 2-skill handled with 250, one 2-skill
        unhandled -> handled 3, average 183.3 s, 1-skill 150.0 s, 2-skill 250.0 s (1), % met
        over 4. Overtime: T-23 -> total 1040 s, 1 shift > 0.
    Hints
        Sums run in natural incident id order, so the floats are deterministic.
    References: SPEC_A2 §8.2, §8.3, §3.5, §10.8; SPEC §6.8; A-09, A-10, A-22, A-29, A-36
    """
    by_id = {i.id: i for i in incidents}
    for iid in outcomes:
        if iid not in by_id:
            raise KeyError(f"outcome for unknown incident {iid}")
    per: list[IncidentStat] = []
    met = late = crit_total = crit_met = 0
    missed = {"Critical": 0, "High": 0, "Medium/Low": 0}
    responses: list[float] = []
    resp_k: dict[int, list[float]] = {1: [], 2: []}
    met_k = {1: 0, 2: 0}
    total_k = {1: 0, 2: 0}
    teams = singles = 0
    used: set[str] = set()
    for inc in sorted(incidents, key=lambda i: natural_key(i.id)):
        k = len(inc.skills)
        if k in total_k:
            total_k[k] += 1
        o = outcomes.get(inc.id)
        if o is None:
            ok = False
            per.append(IncidentStat(inc.id, inc.priority, None, None, None, inc.deadline, None,
                                    "unhandled", unhandled.get(inc.id)))
        else:
            ok = o.service_start <= inc.deadline + EPS
            response = o.service_start - inc.timestamp
            responses.append(response)
            if k in resp_k:
                resp_k[k].append(response)
            used.update(o.team)
            if len(o.team) >= 2:
                teams += 1
            else:
                singles += 1
            per.append(IncidentStat(inc.id, inc.priority, "+".join(o.team), min(o.departures.values()),
                                    o.service_start, inc.deadline, response,
                                    "met" if ok else "late", None))
            if not ok:
                late += 1
        if inc.priority == "Critical":
            crit_total += 1
            crit_met += int(ok)
        if ok:
            met += 1
            if k in met_k:
                met_k[k] += 1
        else:
            cls = inc.priority if inc.priority in ("Critical", "High") else "Medium/Low"
            missed[cls] += 1
    n, h = len(incidents), len(outcomes)
    base = Statistics(
        n_total=n, n_handled=h, n_unhandled=n - h, n_late=late, responders_used=len(used),
        avg_response_time=_mean(responses),
        pct_deadlines_met=(100.0 * met / n) if n else None,
        pct_critical_met=(100.0 * crit_met / crit_total) if crit_total else None,
        missed_by_class=(missed["Critical"], missed["High"], missed["Medium/Low"]),
        per_incident=tuple(per), n_met=met, n_critical=crit_total, n_critical_met=crit_met)
    reasons = {r: 0 for r in UNHANDLED_REASONS}
    for p in per:
        if p.status == "unhandled":
            key = p.reason or "unknown"
            reasons[key] = reasons.get(key, 0) + 1
    ot_items = sorted(overtime.items(), key=lambda kv: (natural_key(kv[0][0]), kv[0][1]))
    ot_total = 0.0
    ot_max, ot_at = 0.0, None
    for key, v in ot_items:
        ot_total += v
        if v > ot_max:
            ot_max, ot_at = v, key
    return StatisticsA2(
        base=base, unhandled_by_reason=reasons, n_team_incidents=teams, n_single_incidents=singles,
        avg_response_1skill=_mean(resp_k[1]), n_handled_1skill=len(resp_k[1]),
        avg_response_2skill=_mean(resp_k[2]), n_handled_2skill=len(resp_k[2]),
        pct_met_1skill=(100.0 * met_k[1] / total_k[1]) if total_k[1] else None,
        n_met_1skill=met_k[1], n_total_1skill=total_k[1],
        pct_met_2skill=(100.0 * met_k[2] / total_k[2]) if total_k[2] else None,
        n_met_2skill=met_k[2], n_total_2skill=total_k[2],
        overtime_total=ot_total, overtime_shifts=sum(1 for _, v in ot_items if v > 0.0),
        n_shifts=len(ot_items), overtime_max=ot_max, overtime_max_at=ot_at)

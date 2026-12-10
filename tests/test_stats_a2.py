"""A2 statistics, statistics.txt block and metrics.json on hand-made outcomes (SPEC_A2 §8.2,
§8.3, §10.8). Infra only."""
from __future__ import annotations

import json

import pytest

from erp.config import Config
from erp.model import Incident, IncidentOutcome, Issue, Scenario
from erp.output import a2_block, format_statistics, metrics_dict, metrics_to_json
from erp.stats import compute_statistics_a2, outcomes_from_timeline

INCS = [Incident("I1", "A", "Critical", 500.0, "Med", 0.0, 10.0),
        Incident("I2", "A", "High", 150.0, "Rescue", 100.0, 10.0),
        Incident("I3", "B", "Medium", 400.0, "Med;Rescue", 50.0, 10.0),
        Incident("I4", "B", "Low", 900.0, "Fire;Rescue", 300.0, 10.0)]


def outcome(iid, team, dep, arrivals, ts):
    s = max(arrivals.values())
    return IncidentOutcome(iid, team, {m: dep for m in team}, arrivals, s, s + 10.0, True, s - ts)


OUTCOMES = {
    "I1": outcome("I1", ("R3",), 0.0, {"R3": 100.0}, 0.0),                 # response 100, met
    "I2": outcome("I2", ("R4",), 100.0, {"R4": 300.0}, 100.0),             # response 200, late (150)
    "I3": outcome("I3", ("R1", "R2"), 50.0, {"R1": 120.0, "R2": 300.0}, 50.0),   # S - ts = 250, met
}
UNHANDLED = {"I4": "end of day"}
OVERTIME = {("R1", 0): 1040.0, ("R1", 1): 0.0, ("R10", 0): 0.0, ("R2", 0): 250.0}


def stats():
    return compute_statistics_a2(INCS, OUTCOMES, UNHANDLED, OVERTIME)


def test_counts_and_averages():
    st = stats()
    b = st.base
    assert (b.n_total, b.n_handled, b.n_unhandled, b.n_late) == (4, 3, 1, 1)
    assert b.avg_response_time == pytest.approx(550.0 / 3)              # 183.3 s
    assert st.avg_response_1skill == 150.0 and st.n_handled_1skill == 2
    assert st.avg_response_2skill == 250.0 and st.n_handled_2skill == 1
    assert b.pct_deadlines_met == 50.0 and b.n_met == 2                  # over all 4 incidents
    assert (st.n_met_1skill, st.n_total_1skill, st.n_met_2skill, st.n_total_2skill) == (1, 2, 1, 2)
    assert b.missed_by_class == (0, 1, 1)
    assert b.pct_critical_met == 100.0
    assert b.responders_used == 4
    assert (st.n_team_incidents, st.n_single_incidents) == (1, 2)
    assert st.unhandled_by_reason == {"no capable responder": 0, "unreachable": 0, "end of day": 1}


def test_team_column_and_service_start():
    per = {p.id: p for p in stats().base.per_incident}
    assert per["I3"].responder == "R1+R2"
    assert (per["I3"].depart, per["I3"].arrive, per["I3"].response) == (50.0, 300.0, 250.0)
    assert per["I4"].status == "unhandled" and per["I4"].reason == "end of day"


def test_overtime_sums_t23():
    st = stats()
    assert st.overtime_total == 1290.0 and st.overtime_shifts == 2 and st.n_shifts == 4
    assert st.overtime_max == 1040.0 and st.overtime_max_at == ("R1", 0)
    only_t23 = compute_statistics_a2(INCS, OUTCOMES, UNHANDLED, {("R1", 0): 1040.0, ("R1", 1): 0.0})
    assert only_t23.overtime_total == 1040.0 and only_t23.overtime_shifts == 1


def test_a2_block_format():
    lines = a2_block(stats(), Config())
    assert lines == [
        " * A2 configuration: kernels=team, duty_rule=overtime, event_timing=tick, tick=15, "
        "day_end=43200, after_job=on-site",
        " * Unhandled by reason: no capable responder 0, unreachable 0, end of day 1",
        " * Teams: 1 incidents served by 2 responders, 2 by 1",
        " * Average response time (1-skill / 2-skill): 150.0 s (2) / 250.0 s (1)",
        " * Deadlines met (1-skill / 2-skill, unhandled = missed): 50.0% (1/2) / 50.0% (1/2)",
        " * Overtime: total 1290.0 s, 2/4 shifts, max 1040.0 s (R1, shift 1)",
    ]
    empty = compute_statistics_a2(INCS, {}, {}, {})
    assert a2_block(empty, Config())[-1] == " * Overtime: total 0.0 s, 0/0 shifts, max 0.0 s"


class _Net:
    def removed_roads(self):
        return []


def test_statistics_txt_a2_block_after_validation_line():
    st = stats()
    text = format_statistics(st.base, Config(), _Net(), [], a2_block(st, Config()))
    lines = text.splitlines()
    k = next(i for i, ln in enumerate(lines) if ln.startswith(" * Validation:"))
    assert lines[k + 1].startswith(" * A2 configuration:")
    assert lines[k + 6].startswith(" * Overtime:") and lines[k + 7] == ""
    assert any(ln.startswith(" I3   Medium    R1+R2") for ln in lines)
    plain = format_statistics(st.base, Config(), _Net(), [])
    assert "A2 configuration" not in plain                                 # A1 profile: no block


def test_metrics_json_keys_and_format():
    issues = [Issue("E401", "error", 0, "x"), Issue("W404", "warning", None, "y")]
    m = metrics_dict(stats(), planner_calls=12, csp_nodes=345, csp_all_optimal=True, moves=3, issues=issues)
    assert set(m) == {
        "n_total", "n_handled", "n_unhandled_by_reason", "n_late", "responders_used", "avg_response",
        "avg_response_1skill", "avg_response_2skill", "pct_met", "pct_met_1skill", "pct_met_2skill",
        "pct_critical_met", "missed_by_class", "n_team_incidents", "overtime_total", "overtime_shifts",
        "overtime_max", "planner_calls", "csp_nodes", "csp_all_optimal", "moves", "validation_errors",
        "validation_warnings"}
    assert (m["validation_errors"], m["validation_warnings"]) == (1, 1)
    text = metrics_to_json(m)
    assert text.endswith("}\n") and json.loads(text) == m
    assert text == metrics_to_json(dict(reversed(list(m.items()))))        # sorted keys
    assert metrics_dict(stats(), 0, 0, True, 0, None)["validation_errors"] is None


def test_outcomes_from_a1_timeline():
    from erp.model import Assignment, TimelineEntry
    s = Scenario("x", {}, {}, {}, tuple(INCS[:1]), {}, {}, None, None, ())   # type: ignore[arg-type]
    e = TimelineEntry(Assignment("R1", "I1", ("A",), 0.0), "A", 0.0, 100.0, 110.0, 110.0, "A", True, 100.0)
    out = outcomes_from_timeline(s, {"R1": [e]})
    assert out["I1"].team == ("R1",) and out["I1"].service_start == 100.0 and out["I1"].deadline_met


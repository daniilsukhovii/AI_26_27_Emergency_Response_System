"""Writers for plan.json, statistics.txt and metrics.json (SPEC §2, §5.14; SPEC_A2 §8).

The A2 block of statistics.txt is written only in the A2 profile; in the A1 profile the file is
byte-identical to A1 (OQ-36 b).
"""
from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path
from typing import Sequence

from erp.config import Config
from erp.model import Assignment, Issue, natural_key
from erp.roadnet import RoadNetwork
from erp.stats import Statistics, StatisticsA2


def plan_to_json(plan: Sequence[Assignment]) -> str:
    """Entries ordered by (time, natural responder id); indent 4; trailing newline."""
    ordered = sorted(plan, key=lambda a: (a.time, natural_key(a.responder_id)))
    return json.dumps([a.to_json() for a in ordered], indent=4, ensure_ascii=False) + "\n"


def write_plan(path: Path, plan: Sequence[Assignment]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(plan_to_json(plan), encoding="utf-8")


def _num(x: float | None, suffix: str = "") -> str:
    return "n/a" if x is None else f"{x:.1f}{suffix}"


def _ratio(pct: float | None, num: int, den: int) -> str:
    return "n/a" if pct is None else f"{pct:.1f}% ({num}/{den})"


def _issues_line(issues: Sequence[Issue], cfg: Config) -> str:
    if not cfg.validate:
        return "skipped (--no-validate)"
    errors = [i for i in issues if i.severity == "error"]
    warnings = [i for i in issues if i.severity == "warning"]

    def summary(items: Sequence[Issue]) -> str:
        c = Counter(i.code for i in items)
        return "" if not c else " (" + ", ".join(f"{k} x{c[k]}" for k in sorted(c)) + ")"

    return (f"{len(errors)} error{'s' if len(errors) != 1 else ''}{summary(errors)}, "
            f"{len(warnings)} warning{'s' if len(warnings) != 1 else ''}{summary(warnings)}")


def format_statistics(st: Statistics, cfg: Config, net: RoadNetwork, issues: Sequence[Issue],
                      a2_lines: Sequence[str] = ()) -> str:
    lines = [
        "System statistics:",
        "",
        f" * {st.n_handled} incidents handled",
        f" * {st.responders_used} responders used",
        f" * Average response time: {_num(st.avg_response_time, ' s')}",
        f" * Deadlines met: {_num(st.pct_deadlines_met, '%')}",
        "",
        "Details:",
        ' * The "Deadlines met" line above is the same value as "Deadlines met (all incidents)" '
        "below (§6.8, [D 10])",
        " * Time unit: seconds (s) of simulation time; response time = arrival time - incident timestamp",
    ]
    unhandled = [p for p in st.per_incident if p.status == "unhandled"]
    unh = ""
    if unhandled:
        unh = ": " + ", ".join(f"{p.id} ({p.reason or 'unknown'})" for p in unhandled)
    lines += [
        f" * Incidents: {st.n_total} total, {st.n_handled} handled ({st.n_late} late), "
        f"{st.n_unhandled} unhandled{unh}",
        f" * Deadlines met (all incidents, unhandled = missed): "
        f"{_ratio(st.pct_deadlines_met, st.n_met, st.n_total)}",
        f" * Deadlines met (Critical): {_ratio(st.pct_critical_met, st.n_critical_met, st.n_critical)}",
        f" * Missed deadlines: Critical {st.missed_by_class[0]}, High {st.missed_by_class[1]}, "
        f"Medium/Low {st.missed_by_class[2]}",
        f" * Configuration: {cfg.describe()}",
    ]
    removed = net.removed_roads()
    removed_txt = ", ".join(f"{u}->{v} ({p:.3f})" for (u, v), p in removed) if removed else "none"
    lines += [
        f" * Roads removed (P(Blocked) >= tau): {removed_txt}",
        f" * Validation: {_issues_line(issues, cfg)}",
        *a2_lines,
        "",
        "Per incident:",
        f" {'id':<5}{'priority':<10}{'responder':<11}{'depart':>8} {'arrive':>8} {'deadline':>9} "
        f"{'response':>9}  status",
    ]
    for p in st.per_incident:
        status = p.status if p.reason is None else f"{p.status} ({p.reason})"
        lines.append(f" {p.id:<5}{p.priority:<10}{p.responder or '-':<11}{_num(p.depart):>8} "
                     f"{_num(p.arrive):>8} {p.deadline:>9.1f} {_num(p.response):>9}  {status}")
    return "\n".join(lines) + "\n"


def write_statistics(path: Path, text: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def a2_block(st: StatisticsA2, cfg: Config) -> list[str]:
    """The A2 lines of statistics.txt that follow "Validation:" (A2 profile only).

    Contract
        st: A2 statistics; cfg: the run configuration. Returns 6 lines (each starting with
        " * "): A2 configuration (cfg.describe_a2()), unhandled by reason, teams, average
        response 1-skill / 2-skill, deadlines met 1-skill / 2-skill, overtime. Never raises.
    Invariants
        Format of SPEC_A2 §8.2, e.g. " * Teams: 152 incidents served by 2 responders, 241 by 1"
        and " * Overtime: total 12345.0 s, 40/70 shifts, max 1500.0 s (R7, shift 2)", where the
        shift is numbered from 1 in the responder's roster order; "max 0.0 s" without a
        position if no shift has overtime. Missing averages are "n/a".
    References: SPEC_A2 §8.2; OQ-36; A-22, A-29, A-36
    """
    r = st.unhandled_by_reason
    reasons = ", ".join(f"{k} {r[k]}" for k in r)
    ot_max = f"max {st.overtime_max:.1f} s"
    if st.overtime_max_at is not None:
        ot_max += f" ({st.overtime_max_at[0]}, shift {st.overtime_max_at[1] + 1})"
    return [
        f" * A2 configuration: {cfg.describe_a2()}",
        f" * Unhandled by reason: {reasons}",
        f" * Teams: {st.n_team_incidents} incidents served by 2 responders, {st.n_single_incidents} by 1",
        f" * Average response time (1-skill / 2-skill): {_num(st.avg_response_1skill, ' s')} "
        f"({st.n_handled_1skill}) / {_num(st.avg_response_2skill, ' s')} ({st.n_handled_2skill})",
        f" * Deadlines met (1-skill / 2-skill, unhandled = missed): "
        f"{_ratio(st.pct_met_1skill, st.n_met_1skill, st.n_total_1skill)} / "
        f"{_ratio(st.pct_met_2skill, st.n_met_2skill, st.n_total_2skill)}",
        f" * Overtime: total {st.overtime_total:.1f} s, {st.overtime_shifts}/{st.n_shifts} shifts, {ot_max}",
    ]


def metrics_dict(st: StatisticsA2, planner_calls: int, csp_nodes: int, csp_all_optimal: bool,
                 moves: int, issues: Sequence[Issue] | None) -> dict:
    """The machine-readable statistics of metrics.json (SPEC_A2 §8.3).

    Contract
        st: A2 statistics (also used in the A1 profile, with one-member outcomes); the planner
        counters of the run; moves: after-job moves started; issues: validator issues, or None
        if validation was skipped. Returns a dict with exactly the keys of SPEC_A2 §8.3.
        Times in s, percentages in %. Never raises.
    Invariants
        validation_errors / validation_warnings are counts (None if skipped).
        missed_by_class = {"Critical", "High", "Medium/Low"} counts; n_unhandled_by_reason has
        every reason of the simulator.
    References: SPEC_A2 §8.3, §9.3; A-29
    """
    b = st.base
    return {
        "n_total": b.n_total, "n_handled": b.n_handled,
        "n_unhandled_by_reason": dict(st.unhandled_by_reason), "n_late": b.n_late,
        "responders_used": b.responders_used, "avg_response": b.avg_response_time,
        "avg_response_1skill": st.avg_response_1skill, "avg_response_2skill": st.avg_response_2skill,
        "pct_met": b.pct_deadlines_met, "pct_met_1skill": st.pct_met_1skill,
        "pct_met_2skill": st.pct_met_2skill, "pct_critical_met": b.pct_critical_met,
        "missed_by_class": {"Critical": b.missed_by_class[0], "High": b.missed_by_class[1],
                            "Medium/Low": b.missed_by_class[2]},
        "n_team_incidents": st.n_team_incidents, "overtime_total": st.overtime_total,
        "overtime_shifts": st.overtime_shifts, "overtime_max": st.overtime_max,
        "planner_calls": planner_calls, "csp_nodes": csp_nodes, "csp_all_optimal": csp_all_optimal,
        "moves": moves,
        "validation_errors": None if issues is None else sum(1 for i in issues if i.severity == "error"),
        "validation_warnings": None if issues is None else sum(1 for i in issues if i.severity == "warning"),
    }


def metrics_to_json(metrics: dict) -> str:
    """Serialise metrics.json: sorted keys, indent 2, trailing newline.

    Contract
        metrics: a dict of JSON values (floats must be finite). Returns the text. Raises
        ValueError for NaN or infinite floats.
    Invariants
        Deterministic: equal dicts give byte-identical text.
    References: SPEC_A2 §8.3; SPEC_A2 §0.3 (determinism)
    """
    for k, v in metrics.items():
        if isinstance(v, float) and not math.isfinite(v):
            raise ValueError(f"metrics.json: {k} is not finite ({v})")
    return json.dumps(metrics, sort_keys=True, indent=2, allow_nan=False) + "\n"


def write_text(path: Path, text: str) -> None:
    """Write a UTF-8 text file, creating the parent directory.

    Contract
        path, text. Returns None; OSError propagates.
    Invariants
        The file holds exactly ``text`` (no newline translation added).
    References: SPEC_A2 §8.3
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")

"""Scenario folders and helpers for the A2 validator tests (SPEC_A2 §10.7, §10.9 validator side).

Valid plans come from the pipeline with validation off (tests.fixtures_a2.run_day, used as a black
box); the tests then mutate the parsed plan.json entries. Roads have distance / speed equal to the
travel times of SPEC_A2 §10.3 / TRAPCASES.md; use_bayes = use_hmm = False (SPEC_A2 §10).
"""
from __future__ import annotations

import copy
from pathlib import Path

from erp.model import Issue
from erp.validate import validate_plan_a2
from tests.fixtures import incident, node, responder, road
from tests.fixtures_a2 import pipeline_cfg, run_day, ts_graph, write_a2_scenario

DAY = 43_200


def two_nodes(d: Path, ab, ba, responders, incidents, shifts) -> Path:
    """A (start) and X (incident), travel A->X = ab s, X->A = ba s."""
    return write_a2_scenario(d, [node("A", 0, 0), node("X", 0, 0)],
                             [road("A", "X", 10.0 * ab), road("X", "A", 10.0 * ba)],
                             responders, incidents, shifts)


def t21(tmp_path: Path) -> Path:
    """T-21: I1 needs {Med, Rescue}; the single coverers R3, R5 are busy until 2000."""
    nodes, roads = ts_graph()
    return write_a2_scenario(
        tmp_path / "t21", nodes, roads,
        [responder("R1", "A", ["Med"]), responder("R2", "B", ["Rescue"]),
         responder("R3", "C", ["Med", "Rescue"], busy_for=2000), responder("R4", "D", ["Security"]),
         responder("R5", "C", ["Med", "Rescue"], busy_for=2000)],
        [incident("I1", "X", "Critical", 300, "Med;Rescue", 0, 600)],
        [(r, 0, DAY) for r in ("R1", "R2", "R3", "R4", "R5")])


def t22(tmp_path: Path) -> Path:
    """T-22: R1 Available but on duty only from 3600; I1 at t = 100; travel 200 s."""
    return two_nodes(tmp_path / "t22", 200, 200, [responder("R1", "A", ["Med"])],
                     [incident("I1", "X", "Critical", 9000, "Med", 100, 50)], [("R1", 3600, 7200)])


def t23(tmp_path: Path, with_i2: bool = True) -> Path:
    """T-23: D = ((0, 7200), (10800, 14400)); I1 ts 6990, A->X 200, tr 800, X->A 250."""
    incs = [incident("I1", "X", "High", 20000, "Med", 6990, 800)]
    if with_i2:
        incs.append(incident("I2", "X", "Low", 30000, "Med", 8000, 100))
    return two_nodes(tmp_path / ("t23" if with_i2 else "t23a"), 200, 250, [responder("R1", "A", ["Med"])],
                     incs, [("R1", 0, 7200), ("R1", 10800, 14400)])


def t24(tmp_path: Path) -> Path:
    """T-24: one free responder, I1 ts 107 (between the ticks 105 and 120)."""
    return two_nodes(tmp_path / "t24", 100, 100, [responder("R1", "A", ["Med"])],
                     [incident("I1", "X", "High", 9000, "Med", 107, 10)], [("R1", 0, DAY)])


def t25(tmp_path: Path) -> Path:
    """T-25: R1 dispatched at 42 600 to a job that ends at 43 500; I2, I3 at 43 000 / 43 100."""
    return two_nodes(tmp_path / "t25", 100, 100, [responder("R1", "A", ["Med"])],
                     [incident("I1", "X", "High", 50000, "Med", 42600, 800),
                      incident("I2", "X", "High", 50000, "Med", 43000, 10),
                      incident("I3", "X", "High", 50000, "Med", 43100, 10)],
                     [("R1", 0, DAY)])


def t26(tmp_path: Path) -> Path:
    """T-26 (T-TS3 as a pipeline): R1 is in the only minimal teams of I1 and I2."""
    nodes, roads = ts_graph()
    return write_a2_scenario(
        tmp_path / "t26", nodes, roads,
        [responder("R1", "A", ["Med"]), responder("R2", "B", ["Rescue"]),
         responder("R3", "C", ["Med", "Rescue"], busy_for=2000), responder("R4", "D", ["Security"])],
        [incident("I1", "X", "Critical", 300, "Med;Rescue", 0, 600),
         incident("I2", "Y", "High", 1000, "Med;Security", 0, 400)],
        [(r, 0, DAY) for r in ("R1", "R2", "R3", "R4")])


def uncovered(tmp_path: Path) -> Path:
    """I1 served by R1; I2 needs 'Fire', which nobody has (T-01); I3 at Z, which no road enters (T-02)."""
    return write_a2_scenario(
        tmp_path / "unc", [node("A", 0, 0), node("X", 0, 0), node("Z", 0, 0)],
        [road("A", "X", 1000.0), road("X", "A", 1000.0), road("Z", "A", 1000.0)],
        [responder("R1", "A", ["Med"]), responder("R2", "A", ["Rescue"])],
        [incident("I1", "X", "High", 9000, "Med", 0, 10),
         incident("I2", "X", "High", 9000, "Fire", 0, 10),
         incident("I3", "Z", "High", 9000, "Med;Rescue", 0, 10)],
        [("R1", 0, DAY), ("R2", 0, DAY)])


def pipeline_plan(d: Path, cfg=None, planner: str = "greedy"):
    """(scenario, network, cfg, plan.json entries) of the pipeline with validation off."""
    cfg = cfg or pipeline_cfg()
    s, net, res = run_day(d, cfg, planner=planner)
    return s, net, cfg, [a.to_json() for a in res.assignments]


def validate(s, net, cfg, raw, **kw):
    """validate_plan_a2 on a deep copy of raw (the tests mutate their own copies)."""
    return validate_plan_a2(s, net, cfg, copy.deepcopy(raw), **kw)


def errors(issues: list[Issue]) -> set[str]:
    return {i.code for i in issues if i.severity == "error"}


def warnings(issues: list[Issue]) -> set[str]:
    return {i.code for i in issues if i.severity == "warning"}


def entry(raw, incident_id: str, responder_id: str) -> dict:
    (e,) = [e for e in raw if e["incident_id"] == incident_id and e["responder_id"] == responder_id]
    return e

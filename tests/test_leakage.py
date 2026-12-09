"""Leakage checks (SPEC_A2 §2.6, §10.12): L-AST1 … L-AST3 and, in on-site mode, L-DYN1 / L-DYN2.

The forbidden names appear in this file only as string literals. The forecaster parts of L-DYN1 /
L-DYN2 and L-DYN3 belong to M2.
"""
from __future__ import annotations

import ast
import shutil
from pathlib import Path

import pytest

from erp.config import Config
from erp.io_load import load_scenario
from erp.release import GeneratorSource
from erp.replay import CsvReplaySource
from tests.fixtures import REPO
from tests.fixtures_a2 import EVAL_DAY0, PlannerSpy, SourceSpy, run_day

HIDDEN_GENERATOR = "incident_generator"
HIDDEN_DEMAND = "demand_process"
FORBIDDEN_NAMES = {"generate_incidents", "load_city", "episode_seed", "VERSION", "_incidents",
                   "_index", "_time"}
RELEASE_PY = "src/erp/release.py"
PLANNER_MODULES = ["allocation", "csp", "csp_team", "greedy", "simulate", "afterjob", "zones",
                   "features", "mlp", "forecast"]
HARNESS_IMPORTS = {"erp.release", "release", "run", "experiments"}
HARNESS_ARGS = {"seed", "split", "day", "demand_scale", "splits"}

needs_days = pytest.mark.skipif(not EVAL_DAY0.is_dir(), reason="generated days missing (SPEC_A2 §9.6 step 1)")


# ------------------------------------------------------------------ scanner

def scan_source(source: str, rel: str) -> list[str]:
    """Violations of SPEC_A2 §2.6 in one file (rel = path relative to the repo root)."""
    tree = ast.parse(source)
    out: list[str] = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                root = a.name.split(".")[0]
                if root == HIDDEN_DEMAND:
                    out.append(f"{rel}:{n.lineno}: import {a.name}")
                if root == HIDDEN_GENERATOR:
                    out.append(f"{rel}:{n.lineno}: plain import of {a.name}")
        elif isinstance(n, ast.ImportFrom) and n.module:
            root = n.module.split(".")[0]
            if root == HIDDEN_DEMAND:
                out.append(f"{rel}:{n.lineno}: from {n.module} import")
            if root == HIDDEN_GENERATOR:
                names = [a.name for a in n.names]
                if rel != RELEASE_PY or names != ["IncidentGenerator"]:
                    out.append(f"{rel}:{n.lineno}: from {n.module} import {names}")
        elif isinstance(n, ast.Call):
            f = n.func
            fname = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
            if fname in ("import_module", "__import__") and n.args and isinstance(n.args[0], ast.Constant):
                mod = str(n.args[0].value).split(".")[0]
                if mod in (HIDDEN_DEMAND, HIDDEN_GENERATOR):
                    out.append(f"{rel}:{n.lineno}: dynamic import of {mod}")
        name = None
        if isinstance(n, ast.Name):
            name = n.id
        elif isinstance(n, ast.Attribute):
            name = n.attr
        elif isinstance(n, ast.arg):
            name = n.arg
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            name = n.name
        elif isinstance(n, ast.alias):
            name = n.asname or n.name.split(".")[-1]
        elif isinstance(n, ast.keyword):
            name = n.arg
        if name in FORBIDDEN_NAMES:
            out.append(f"{rel}:{getattr(n, 'lineno', '?')}: forbidden name {name}")
    return out


def python_files() -> list[Path]:
    return sorted(p for d in ("src", "tests") for p in (REPO / d).rglob("*.py"))


# ------------------------------------------------------------------ L-AST1 / L-AST2

def test_L_AST1_hidden_package_rules():
    violations: list[str] = []
    importers: list[str] = []
    for path in python_files():
        rel = path.relative_to(REPO).as_posix()
        src = path.read_text(encoding="utf-8")
        violations += scan_source(src, rel)
        if any(isinstance(n, ast.ImportFrom) and n.module == HIDDEN_GENERATOR for n in ast.walk(ast.parse(src))):
            importers.append(rel)
    assert not violations, "\n".join(violations)
    assert importers == [RELEASE_PY]


@pytest.mark.parametrize("snippet", [
    "from demand_process import TEMPLATES\n",
    "import demand_process\n",
    "def f(gen):\n    return gen._incidents\n",
    "import importlib\nm = importlib.import_module('demand_process')\n",
    "m = __import__('incident_generator')\n",
    "from incident_generator import generate_incidents\n",
    "def load_city():\n    pass\n",
])
def test_L_AST2_scanner_reports_violations(tmp_path, snippet):
    f = tmp_path / "bad.py"
    f.write_text(snippet)
    assert scan_source(f.read_text(), "tests/bad.py")


def test_L_AST2_scanner_accepts_release_py_import_only():
    ok = "from incident_generator import IncidentGenerator\n"
    assert scan_source(ok, RELEASE_PY) == []
    assert scan_source(ok, "src/erp/simulate.py")


# ------------------------------------------------------------------ L-AST3

def _module_path(name: str) -> Path:
    return REPO / "src" / "erp" / f"{name}.py"


@pytest.mark.parametrize("module", [m for m in PLANNER_MODULES if _module_path(m).exists()])
def test_L_AST3_planner_modules_see_no_harness(module):
    tree = ast.parse(_module_path(module).read_text(encoding="utf-8"))
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            assert not any(a.name.split(".")[0] in HARNESS_IMPORTS or a.name in HARNESS_IMPORTS
                           for a in n.names), (module, n.lineno)
        elif isinstance(n, ast.ImportFrom) and n.module:
            assert n.module not in HARNESS_IMPORTS and n.module.split(".")[0] not in HARNESS_IMPORTS, \
                (module, n.lineno, n.module)
        if isinstance(n, ast.arg):
            assert n.arg not in HARNESS_ARGS, (module, n.lineno, n.arg)
        if isinstance(n, ast.Name):
            assert n.id not in HARNESS_ARGS, (module, n.lineno, n.id)


def _functions(tree) -> dict[str, ast.FunctionDef]:
    return {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}


def test_L_AST3_simulate_reads_incidents_only_in_the_a1_wrapper():
    tree = ast.parse(_module_path("simulate").read_text(encoding="utf-8"))
    funcs = _functions(tree)
    readers = []
    for fname, f in funcs.items():
        for n in ast.walk(f):
            if isinstance(n, ast.Attribute) and n.attr == "incidents":
                readers.append((fname, n.lineno))
    assert [r[0] for r in readers] == ["simulate"], readers
    # no class or module-level code reads .incidents either
    outside = [n for n in tree.body if not isinstance(n, ast.FunctionDef)]
    for stmt in outside:
        assert not any(isinstance(n, ast.Attribute) and n.attr == "incidents" for n in ast.walk(stmt))


def test_L_AST3_simulate_day_calls_only_release_methods_on_source():
    tree = ast.parse(_module_path("simulate").read_text(encoding="utf-8"))
    f = _functions(tree)["simulate_day"]
    used = {n.attr for n in ast.walk(f)
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "source"}
    assert used <= {"release_until", "next_timestamp_after"}, used
    assert "release_until" in used


# ------------------------------------------------------------------ L-DYN1 / L-DYN2 (on-site)

@needs_days
def test_L_DYN1_no_incident_after_its_time_on_site():
    holder = {}

    def spy(inner):
        holder["p"] = PlannerSpy(inner)
        return holder["p"]
    src = SourceSpy(GeneratorSource(73, "evaluation", 0, 1.0))
    run_day(EVAL_DAY0, Config(), spy=spy, source=src)
    seen: set[str] = set()
    for t, rows in src.calls:
        for iid, ts in rows:
            assert ts <= t and iid not in seen
            seen.add(iid)
    assert holder["p"].problems
    for p in holder["p"].problems:
        assert all(i.timestamp <= p.now for i in p.incidents)


@needs_days
def test_L_DYN2_counterfactual_extra_incident_on_site(tmp_path):
    day = shutil.copytree(EVAL_DAY0, tmp_path / "with_extra")
    f = day / "incidents.csv"
    s = load_scenario(EVAL_DAY0)
    loc = s.incidents[0].location
    f.write_text(f.read_text().rstrip("\n") + f"\nIX1,{loc},Critical,40600,Rescue,40000,300\n")
    _, _, base = run_day(EVAL_DAY0, Config())
    _, _, extra = run_day(day, Config())
    before = lambda res: [a for a in res.assignments if a.time <= 39_999]   # noqa: E731
    assert before(base) == before(extra)
    assert any(i.id == "IX1" for i in extra.released)

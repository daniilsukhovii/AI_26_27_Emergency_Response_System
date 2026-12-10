"""T-BASEFREEZE (SPEC_A2 §10.13, D-27, OQ-49 d): M2 does not change M1 behaviour.

B-onsite and B-return on evaluation days 0 and 1 are re-run with the settings of the stored
baseline run and must reproduce its per_day.csv rows byte for byte. Opt-in, because the four
day runs with the team CSP take about 30–50 min each:

    ERP_BASEFREEZE=1 ERP_BASEFREEZE_JOBS=4 python -m pytest tests/test_basefreeze.py

ERP_BASEFREEZE_ONLY=<text> keeps only the stored baselines whose folder path contains <text>
(e.g. x1.0). Skipped with a reason while results/a2_baseline/ is missing.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

from experiments import evaluate
from tests.fixtures import REPO

BASE = REPO / "results" / "a2_baseline"

pytestmark = [
    pytest.mark.skipif(os.environ.get("ERP_BASEFREEZE") != "1",
                       reason="T-BASEFREEZE is opt-in: set ERP_BASEFREEZE=1 (OQ-49 d)"),
    pytest.mark.skipif(not BASE.is_dir(), reason="results/a2_baseline/ is missing (OQ-49 d, SPEC_A2 §9.6 step 2)"),
]


def stored_baselines() -> list[Path]:
    """Folders under results/a2_baseline/ that hold a per_day.csv and a summary.md."""
    only = os.environ.get("ERP_BASEFREEZE_ONLY", "")
    return sorted(p.parent for p in BASE.rglob("per_day.csv")
                  if (p.parent / "summary.md").is_file() and only in str(p.parent))


def rerun_args(summary: str) -> list[str]:
    """evaluate.py arguments that repeat the stored run on days 0 and 1 (settings of its header)."""
    src = re.search(r"^Source: (.*)$", summary, re.M)
    conf = re.search(r"^Configuration: (.*)$", summary, re.M)
    assert src and conf, "summary.md has no Source / Configuration line"
    settings = dict(re.findall(r"(\w+)=([^,;]+)", conf.group(1)))
    gen = re.fullmatch(r"generator seed (\d+), split (\w+), days 0-\d+, demand scale (\S+)", src.group(1))
    csv_src = re.fullmatch(r"CSV replay of (.+), split (\w+)", src.group(1))
    if gen:
        args = ["--seed", gen.group(1), "--split", gen.group(2), "--demand-scale", gen.group(3)]
    else:
        assert csv_src, f"unknown Source line {src.group(1)!r}"
        args = ["--source", "csv", "--days-dir", csv_src.group(1), "--split", csv_src.group(2)]
    args += ["--days", "2", "--after-job", "on-site", "return", "--planner", settings["planner"],
             "--csp-node-limit", settings["csp_node_limit"], "--duty-rule", settings["duty_rule"],
             "--event-timing", settings["event_timing"], "--tick", settings["tick"]]
    if settings.get("kernels") == "a1":
        args.append("--a1-kernels")
    if settings.get("validate") == "no":
        args.append("--no-validate")
    return args


def rows_by_key(text: str) -> tuple[str, dict[tuple[str, str], str]]:
    lines = text.splitlines()
    return lines[0], {tuple(ln.split(",", 2)[:2]): ln for ln in lines[1:]}   # type: ignore[misc]


def test_T_BASEFREEZE_baseline_rows_unchanged(tmp_path, monkeypatch):
    found = stored_baselines()
    assert found, "results/a2_baseline/ holds no per_day.csv with a summary.md"
    jobs = os.environ.get("ERP_BASEFREEZE_JOBS", "4")
    for k, stored in enumerate(found):
        out = tmp_path / f"run{k}"
        monkeypatch.chdir(REPO)                                  # stored CSV paths are repo-relative
        assert evaluate.main(rerun_args((stored / "summary.md").read_text(encoding="utf-8"))
                             + ["--jobs", jobs, "--out", str(out)]) == 0
        head_new, new = rows_by_key((out / "per_day.csv").read_text(encoding="utf-8"))
        head_old, old = rows_by_key((stored / "per_day.csv").read_text(encoding="utf-8"))
        assert head_new == head_old, stored
        for key in [(s, d) for s in ("B-onsite", "B-return") for d in ("0", "1")]:
            assert key in old, (stored, key)
            assert new[key] == old[key], (stored, key)

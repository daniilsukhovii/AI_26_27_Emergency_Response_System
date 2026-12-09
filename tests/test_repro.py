"""Reproducibility, first item of SPEC_A2 §10.13: the same generator arguments twice give
byte-identical outputs (generator source and CSV replay)."""
from __future__ import annotations

import pytest

import run
from erp.config import Config
from erp.output import plan_to_json
from erp.release import GeneratorSource
from tests.fixtures_a2 import EVAL_DAY0, run_day

needs_days = pytest.mark.skipif(not EVAL_DAY0.is_dir(), reason="generated days missing (SPEC_A2 §9.6 step 1)")


@needs_days
@pytest.mark.parametrize("source", ["generator", "csv"])
def test_same_arguments_same_plan(source):
    plans = []
    for _ in range(2):
        src = GeneratorSource(73, "evaluation", 0, 1.0) if source == "generator" else None
        _, _, res = run_day(EVAL_DAY0, Config(planner="greedy"), source=src)
        plans.append((plan_to_json(res.assignments), res))
    assert plans[0][0] == plans[1][0]
    assert plans[0][1] == plans[1][1]


@needs_days
@pytest.mark.parametrize("source", ["generator", "csv"])
def test_same_arguments_byte_identical_outputs(tmp_path, source):
    """Full pipeline: plan.json, statistics.txt, metrics.json (needs the A2 validator)."""
    outs = []
    for k in range(2):
        out = tmp_path / f"run{k}"
        cfg = Config(planner="greedy")
        if source == "generator":
            run.run_generator(73, "evaluation", 0, 1.0, out, cfg)
        else:
            run.run_scenario(EVAL_DAY0, out, cfg)
        outs.append(out)
    for name in ("plan.json", "statistics.txt", "metrics.json"):
        assert (outs[0] / name).read_bytes() == (outs[1] / name).read_bytes(), name

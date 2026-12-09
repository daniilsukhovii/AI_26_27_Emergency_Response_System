"""run.py A2 command line and planner selection (SPEC_A2 §8.4). Infra only."""
from __future__ import annotations

from pathlib import Path

import pytest

import run
from erp.config import Config
from erp.csp_team import TeamCSPPlanner


def test_parse_scenario_defaults():
    ra = run.parse_run_args(["--scenario", "data/Scenarios/Scenario1"])
    assert ra.scenario == Path("data/Scenarios/Scenario1") and ra.cfg == Config()
    assert ra.out == Path("outputs") / "Scenario1"


def test_parse_generator():
    ra = run.parse_run_args(["--generator", "--seed", "73", "--split", "evaluation", "--day", "4",
                             "--demand-scale", "1.3", "--a1-kernels", "--after-job", "return"])
    assert (ra.seed, ra.split, ra.day, ra.demand_scale) == (73, "evaluation", 4, 1.3)
    assert ra.out == Path("outputs") / "generated_evaluation_4_x1.3"
    assert ra.cfg == Config(kernels="a1", after_job="return")
    assert run.parse_run_args(["--generator", "--seed", "1", "--split", "training", "--day", "0"]).out == \
        Path("outputs") / "generated_training_0_x1.0"


@pytest.mark.parametrize("argv", [
    ["--generator", "--seed", "1", "--split", "training"],
    ["--scenario", "x", "--seed", "1"],
    ["--generator", "--seed", "1", "--split", "training", "--day", "0", "--event-timing", "incident"],
    ["--generator", "--seed", "1", "--split", "testing", "--day", "0"],
])
def test_parse_invalid_exits_2(argv):
    with pytest.raises(SystemExit) as e:
        run.parse_run_args(argv)
    assert e.value.code == 2


def test_make_planner():
    assert isinstance(run.make_planner(Config()), TeamCSPPlanner)
    assert run.make_planner(Config(kernels="a1")).inner.__class__.__name__ == "CSPPlanner"
    assert run.make_planner(Config(planner="greedy")).__name__ == "plan"


def test_input_error_exit_2(tmp_path, capsys):
    assert run.main(["--scenario", str(tmp_path / "missing"), "--out", str(tmp_path / "o")]) == 2
    assert "I001" in capsys.readouterr().err

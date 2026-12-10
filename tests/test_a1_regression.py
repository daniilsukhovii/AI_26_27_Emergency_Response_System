"""T-A1REG (SPEC_A2 §10.14, OQ-36): on S1–S3 both kernel modes reproduce results/ byte for byte,
and sensitivity.py reproduces results/sensitivity.md. The team-kernel runs need the STUDENT
kernels of csp_team.py."""
from __future__ import annotations

import functools

import pytest

import run
from erp.config import Config
from experiments import sensitivity
from tests.fixtures import REPO, SCENARIO_DIRS

RESULTS = REPO / "results"


@pytest.mark.parametrize("kernels", ["team", "a1"])
@pytest.mark.parametrize("d", SCENARIO_DIRS, ids=lambda d: d.name)
def test_T_A1REG_statistics(tmp_path, d, kernels):
    res = run.run_scenario(d, tmp_path / d.name, Config(kernels=kernels))
    assert res.statistics_path.read_bytes() == (RESULTS / d.name / "statistics.txt").read_bytes()
    assert res.metrics_path.is_file()


@pytest.mark.parametrize("kernels", ["team", "a1"])
@pytest.mark.parametrize("d", SCENARIO_DIRS, ids=lambda d: d.name)
def test_T_A1REG_cli(tmp_path, d, kernels):
    argv = ["--scenario", str(d), "--out", str(tmp_path / "o")] + (["--a1-kernels"] if kernels == "a1" else [])
    assert run.main(argv) == 0
    assert (tmp_path / "o" / "statistics.txt").read_bytes() == (RESULTS / d.name / "statistics.txt").read_bytes()


def test_T_A1REG_sensitivity(tmp_path):
    assert sensitivity.main(["--out", str(tmp_path)]) == 0
    assert (tmp_path / "sensitivity.md").read_bytes() == (RESULTS / "sensitivity.md").read_bytes()


def test_T_A1REG_sensitivity_a1_kernels(tmp_path, monkeypatch):
    """sensitivity.py unchanged; only its Config default is switched to the A1 kernels here."""
    monkeypatch.setattr(sensitivity, "Config", functools.partial(Config, kernels="a1"))
    assert sensitivity.main(["--out", str(tmp_path)]) == 0
    assert (tmp_path / "sensitivity.md").read_bytes() == (RESULTS / "sensitivity.md").read_bytes()

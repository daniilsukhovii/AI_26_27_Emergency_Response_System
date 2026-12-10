"""evaluate.py --jobs N (D-25 (1)): days in separate processes, output independent of N."""
from __future__ import annotations

import os
import time

import pytest

from experiments import evaluate
from tests.fixtures_a2 import GENERATED

S73 = GENERATED / "s73_eval_x1.0"
needs_days = pytest.mark.skipif(not S73.is_dir(), reason="generated days missing (SPEC_A2 §9.6 step 1)")


def _stub(task):
    """Later tasks finish first (shorter sleep), so completion order != task order."""
    k, n = task
    time.sleep(0.05 * (n - k))
    return k, os.getpid()


def _boom(task):
    if task == 2:
        raise ValueError("task 2 failed")
    return task


@pytest.mark.parametrize("jobs", [1, 2])
def test_run_parallel_yields_in_task_order(jobs):
    tasks = [(k, 4) for k in range(4)]
    out = list(evaluate.run_parallel(_stub, tasks, jobs))
    assert [k for k, _ in out] == [0, 1, 2, 3]
    pids = {pid for _, pid in out}
    if jobs == 1:
        assert pids == {os.getpid()}
    else:
        assert os.getpid() not in pids and len(pids) == 4        # a fresh process per task


def test_run_parallel_raises_the_worker_exception_and_rejects_zero_jobs():
    with pytest.raises(ValueError, match="task 2 failed"):
        list(evaluate.run_parallel(_boom, [0, 1, 2, 3], 2))
    with pytest.raises(ValueError):
        list(evaluate.run_parallel(_stub, [(0, 1)], 0))


def test_jobs_is_not_recorded_in_the_command_line():
    assert evaluate._without_jobs(["--seed", "73", "--jobs", "3", "--days", "2", "--jobs=4"]) == \
        ["--seed", "73", "--days", "2"]
    with pytest.raises(SystemExit) as e:
        evaluate.main(["--seed", "73", "--days", "1", "--jobs", "0", "--out", "x"])
    assert e.value.code == 2


@needs_days
def test_per_day_csv_same_for_jobs_1_and_3(tmp_path, monkeypatch):
    """End to end; needs the A2 validator. Both runs use the same relative --out in two working
    directories, so the Command: line of summary.md is the same and both files are compared
    byte for byte (D-26)."""
    common = ["--seed", "73", "--split", "evaluation", "--days", "3", "--planner", "greedy",
              "--after-job", "on-site"]
    out = {}
    for jobs in (1, 3):
        cwd = tmp_path / f"j{jobs}"
        cwd.mkdir()
        monkeypatch.chdir(cwd)
        assert evaluate.main([*common, "--jobs", str(jobs), "--out", "out"]) == 0
        out[jobs] = cwd / "out"
    for name in ("per_day.csv", "summary.md"):
        assert (out[1] / name).read_bytes() == (out[3] / name).read_bytes()

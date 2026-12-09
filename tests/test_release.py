"""Incident sources and the release rule (SPEC_A2 §2.4, §10.6: T-REL1, T-REL2, T-REL-EQ; I024).

The generator is reached only through erp.release.GeneratorSource (SPEC_A2 §2.6).
"""
from __future__ import annotations

import math

import pytest

from erp.io_load import InputError, load_scenario
from erp.model import Incident
from erp.output import plan_to_json
from erp.release import GeneratorSource
from erp.replay import CsvReplaySource, check_release_time
from tests.fixtures_a2 import EVAL_DAY0, GENERATED, SourceSpy, pipeline_cfg, run_day

needs_days = pytest.mark.skipif(not EVAL_DAY0.is_dir(), reason="generated days missing (SPEC_A2 §9.6 step 1)")


def _inc(id_, ts):
    return Incident(id_, "A", "High", ts + 100, "X", float(ts), 0.0)


# ------------------------------------------------------------------ T-REL1

def test_T_REL1_csv_replay_release_rule():
    src = CsvReplaySource([_inc("I4", 300), _inc("I3", 107), _inc("I1", 0), _inc("I2", 107)])
    sizes = [len(src.release_until(t)) for t in (0, 105, 120, 120, 300)]
    assert sizes == [1, 0, 2, 0, 1]


def test_csv_replay_order_and_exact_comparison():
    src = CsvReplaySource([_inc("I10", 5), _inc("I2", 5), _inc("I3", 10.0000000005)])
    assert [i.id for i in src.release_until(10)] == ["I2", "I10"]          # (timestamp, natural id)
    assert src.next_timestamp_after(10) == 10.0000000005
    assert src.release_until(10) == []
    assert [i.id for i in src.release_until(11)] == ["I3"]
    assert src.next_timestamp_after(11) is None


@pytest.mark.parametrize("bad", [-1.0, math.nan, math.inf])
def test_T_REL1_bad_times(bad):
    with pytest.raises(ValueError):
        CsvReplaySource([_inc("I1", 0)]).release_until(bad)


def test_T_REL1_decreasing_time():
    src = CsvReplaySource([_inc("I1", 0)])
    src.release_until(10)
    with pytest.raises(ValueError):
        src.release_until(9)


def test_check_release_time():
    check_release_time(0, None)
    check_release_time(5, 5)
    with pytest.raises(ValueError):
        check_release_time(4, 5)


# ------------------------------------------------------------------ T-REL2 and I024

def test_T_REL2_generator_through_release_py():
    src = GeneratorSource(42, "training", 0)
    seen: set[str] = set()
    total = 0
    for t in range(0, 43201, 60):
        rows = src.release_until(t)
        for inc in rows:
            assert isinstance(inc, Incident)
            assert inc.timestamp <= t
            assert inc.id not in seen
            seen.add(inc.id)
        total += len(rows)
    assert total == 420


def test_generator_bad_times():
    src = GeneratorSource(42, "training", 0)
    src.release_until(100)
    with pytest.raises(ValueError):
        src.release_until(50)
    with pytest.raises(ValueError):
        GeneratorSource(42, "training", 0).release_until(math.nan)


class _FakeGen:
    def __init__(self, batches):
        self.batches = list(batches)

    def release_until(self, t):
        return self.batches.pop(0) if self.batches else []


def _row(iid, ts):
    return {"incident_id": iid, "location": "N1", "priority": "High", "deadline": ts + 600,
            "required_capability": "Rescue", "timestamp": ts, "time_required": 60}


def test_I024_future_row_rejected():
    src = GeneratorSource(42, "training", 0)
    src._gen = _FakeGen([[_row("I1", 200)]])
    with pytest.raises(InputError) as e:
        src.release_until(100)
    assert e.value.code == "I024"


def test_I024_repeated_id_rejected():
    src = GeneratorSource(42, "training", 0)
    src._gen = _FakeGen([[_row("I1", 50)], [_row("I1", 50)]])
    assert [i.id for i in src.release_until(100)] == ["I1"]
    with pytest.raises(InputError) as e:
        src.release_until(200)
    assert e.value.code == "I024"


def test_release_py_does_not_import_generator_at_import_time():
    import subprocess
    import sys
    from tests.fixtures import REPO, SRC
    code = "import sys, erp.release; assert 'incident_generator' not in sys.modules"
    proc = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True,
                          env={"PYTHONPATH": str(SRC)}, timeout=60)
    assert proc.returncode == 0, proc.stderr


# ------------------------------------------------------------------ T-REL-EQ (parts without the A2 validator)

@needs_days
def test_T_REL_EQ_generator_equals_csv_replay():
    """Seed 73, evaluation day 0: identical releases at every decision time and a byte-identical
    plan.json (team greedy planner, on-site). statistics.txt and metrics.json need the A2 validator
    (separate session) and are compared in test_run_a2.py once it exists."""
    cfg = pipeline_cfg()
    s_csv = load_scenario(EVAL_DAY0)
    gen = SourceSpy(GeneratorSource(73, "evaluation", 0, 1.0))
    csv_ = SourceSpy(CsvReplaySource(s_csv.incidents))
    _, _, res_gen = run_day(EVAL_DAY0, cfg, source=gen)
    _, _, res_csv = run_day(EVAL_DAY0, cfg, source=csv_)
    assert gen.calls == csv_.calls
    assert sum(len(c[1]) for c in gen.calls) == len(s_csv.incidents)
    assert plan_to_json(res_gen.assignments) == plan_to_json(res_csv.assignments)
    assert res_gen == res_csv


@needs_days
def test_generated_folders_match_generator_days():
    """Folder numbering (P-README): s42 holds training days 0-95, then validation days 0-23."""
    for folder, args in [(GENERATED / "s42" / "Scenario97", (42, "validation", 0)),
                         (GENERATED / "s73_eval_x1.3" / "Scenario2", (73, "evaluation", 1, 1.3))]:
        src = GeneratorSource(*args)
        rows = src.release_until(43_200)
        assert rows == list(load_scenario(folder).incidents)

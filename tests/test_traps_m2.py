"""Trap cases T-27 … T-29 (SPEC_A2 §10.9; dev_notes/TRAPCASES.md).

T-28 and T-29 are infra tests. T-27 trains a tiny model, so it needs the STUDENT kernels of
mlp.py (NotImplementedError until they exist).
"""
from __future__ import annotations

import numpy as np
import pytest

from erp.features import build_dataset, grid_times, index_incidents, target, zone_counts
from tests.fixtures_a2 import EVAL_DAY0
from tests.fixtures_m2 import TRAIN_DIR, hand_prep, zinc

W = 1_800.0


def _busy_day(gaps=()):
    """One incident every 120 s in zones 0 … 8, except inside the given (a, b) gaps."""
    out = []
    k = 0
    for j in range(360):
        t = 120.0 * j
        if not any(a <= t < b for a, b in gaps):
            out.append(zinc(f"I{k}", k % 9, t))
            k += 1
    return out


# ------------------------------------------------------------------ T-28 (dataset part)

def test_T28_dataset_training_and_evaluation_samples():
    prep = hand_prep()
    day = _busy_day(gaps=[(10_000.0, 13_000.0)])
    idx = index_incidents(day, prep.zone_of_node)
    nonzero = [t for t in grid_times(180.0, 43_200.0)
               if zone_counts(idx, t, min(t + 1_800.0, 43_200.0), 9).sum() > 0]
    tr = build_dataset([day], prep, W, 1_800.0, 180.0, t_min=0.0)
    ev = build_dataset([day], prep, W, 1_800.0, 180.0, t_min=W)
    # training: every grid t with a non-zero target (<= 240); evaluation: only t >= 1800 (<= 230)
    assert list(tr.times) == nonzero and len(nonzero) <= 240
    assert tr.X.shape == (len(nonzero), 32) and tr.Y.shape == (len(nonzero), 9)
    assert tr.n_skipped == 240 - len(nonzero) > 0
    assert list(ev.times) == [t for t in nonzero if t >= W] and len(ev.times) <= 230
    assert ev.n_skipped == 230 - len(ev.times)
    assert not np.isnan(tr.X).any() and not np.isnan(tr.Y).any()
    full = build_dataset([_busy_day()], prep, W, 1_800.0, 180.0)
    assert full.X.shape[0] == 240 and full.n_skipped == 0
    assert build_dataset([_busy_day()], prep, W, 1_800.0, 180.0, t_min=W).X.shape[0] == 230


# ------------------------------------------------------------------ T-29

def test_T29_truncated_target_window_at_day_end():
    prep = hand_prep()
    day = [zinc("I1", 0, 42_500.0), zinc("I2", 1, 42_600.0), zinc("I3", 2, 43_199.0)]
    y, n = target(42_600.0, day, prep.zone_of_node, 9, 1_800.0, 43_200.0)
    assert n == 2                                       # window [42 600, 43 200): I2 and I3 only
    expected = np.zeros(9)
    expected[1] = expected[2] = 0.5
    np.testing.assert_array_equal(y, expected)
    assert not np.isnan(y).any()


def test_T29_empty_window_is_skipped_and_counted():
    prep = hand_prep()
    day = [zinc("I1", 0, 100.0)]
    y, n = target(42_600.0, day, prep.zone_of_node, 9, 1_800.0, 43_200.0)
    assert y is None and n == 0
    ds = build_dataset([day], prep, W, 1_800.0, 180.0)
    assert ds.X.shape[0] == 1 and ds.times[0] == 0.0        # only t = 0 sees I1 in [t, t + 1800)
    assert ds.n_skipped == 239
    assert not np.isnan(ds.X).any() and not np.isnan(ds.Y).any()


# ------------------------------------------------------------------ T-27 (needs the STUDENT kernels)

_SUBPROCESS = r'''
import sys, numpy as np
sys.path.insert(0, "src")
from erp.config import Config
from erp.forecast import load_forecast
from erp.io_load import load_scenario
model, day, out = sys.argv[1], sys.argv[2], sys.argv[3]
s = load_scenario(day)
setup = load_forecast(Config(after_job="forecast", model_dir=model), s)
incs = list(s.incidents)
times = [1800.0 + 810.0 * k for k in range(50)]
P = np.array([setup.forecaster.predict(t, [i for i in incs if i.timestamp <= t]) for t in times])
np.save(out, P)
'''


def _t27_model(tmp_path):
    """Tiny model trained on 2 fixture days (2 epochs), kept in memory and saved. The
    preprocessing comes from the same 2 days with a fixed κ (the m_z(h) > 0 guard of the training
    script needs more days; T-27 checks save and load, not forecast quality)."""
    from erp.features import feature_blocks
    from erp.io_load import load_scenario
    from erp.mlp import ModelConfig, save_model
    from experiments.train_forecast import train_grid
    from tests.fixtures_m2 import city_prep, training_folders
    folders = training_folders(3)
    tr = [load_scenario(p).incidents for p in folders[:2]]
    va = [load_scenario(p).incidents for p in folders[2:]]
    prep = city_prep(2, kappa=1.0)
    ds_tr = build_dataset(tr, prep, W, 1_800.0, 180.0)
    ds_va = build_dataset(va, prep, W, 1_800.0, 180.0, t_min=W)
    res = train_grid(ds_tr.X, ds_tr.Y, ds_va.X, ds_va.Y, 0, (4,), (0.03,), 64, 2)
    mc = ModelConfig(d=32, n_h=4, K=9, activation="tanh", feature_blocks=feature_blocks(9, 43_200.0), W=W,
                     horizon=1_800.0, grid=180.0, lr=0.03, batch=64, epochs_max=2, best_epoch=res.log.best_epoch,
                     init_seed=0, selection=res.selection, validation_ce=res.log.best_validation_ce)
    save_model(tmp_path / "model", res.params, prep, mc)
    return res.params, prep, mc, tmp_path / "model"


needs_days = pytest.mark.skipif(not ((TRAIN_DIR / "splits.csv").is_file() and EVAL_DAY0.is_dir()),
                                reason="generated days missing (SPEC_A2 §9.6 step 1)")


@needs_days
def test_T27_model_after_save_and_load_in_a_new_process(tmp_path, monkeypatch):
    import subprocess
    import sys

    import run
    from erp import forecast as fc
    from erp.config import Config
    from erp.io_load import load_scenario
    from tests.fixtures import REPO
    params, prep, mc, model = _t27_model(tmp_path)
    # forecasts before saving (in memory) on 50 grid times
    s = load_scenario(EVAL_DAY0)
    incs = list(s.incidents)
    times = [1800.0 + 810.0 * k for k in range(50)]
    mem = fc.Forecaster("mlp", prep, params, W)
    before = np.array([mem.predict(t, [i for i in incs if i.timestamp <= t]) for t in times])
    # ... and after loading in a new process
    out = tmp_path / "after.npy"
    subprocess.run([sys.executable, "-c", _SUBPROCESS, str(model), str(EVAL_DAY0), str(out)], cwd=REPO,
                   check=True)
    assert np.array_equal(before, np.load(out))
    # plan.json with --after-job forecast: in-memory model vs model loaded by run.py in a new process
    cfg = Config(planner="greedy", after_job="forecast", forecaster="mlp", model_dir=model)
    monkeypatch.setattr(fc, "load_forecast", lambda c, sc: fc.ForecastSetup(mem, prep, mc, "in-memory"))
    run.run_scenario(EVAL_DAY0, tmp_path / "mem", cfg)
    monkeypatch.undo()
    subprocess.run([sys.executable, "src/run.py", "--scenario", str(EVAL_DAY0), "--planner", "greedy",
                    "--after-job", "forecast", "--model", str(model), "--out", str(tmp_path / "disk")],
                   cwd=REPO, check=True)
    for name in ("plan.json", "metrics.json"):
        assert (tmp_path / "mem" / name).read_bytes() == (tmp_path / "disk" / name).read_bytes(), name

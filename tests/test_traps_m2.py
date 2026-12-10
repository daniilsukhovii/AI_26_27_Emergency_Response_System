"""Trap cases T-27 … T-29 (SPEC_A2 §10.9; dev_notes/TRAPCASES.md).

T-28 and T-29 are infra tests. T-27 trains a tiny model, so it needs the STUDENT kernels of
mlp.py (NotImplementedError until they exist); it is added with the training script.
"""
from __future__ import annotations

import numpy as np

from erp.features import build_dataset, grid_times, index_incidents, target, zone_counts
from tests.fixtures_m2 import hand_prep, zinc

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

"""Features, target, dataset, hourly mean, persistence and CE (SPEC_A2 §6.3, §6.4, §6.10, §10.11).

Infra only: no STUDENT kernel is called here.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from erp.features import (
    build_dataset, clock_hour, combo_counts, combo_key, feature_blocks, feature_dim, feature_vector,
    forecast_ce, grid_times, hourly_mean, index_incidents, n_hours, persistence_from_index, target,
    window_count_mean, zone_counts,
)
from tests.fixtures import inc
from tests.fixtures_m2 import hand_prep, zinc

W = 1800.0


# ------------------------------------------------------------------ clock and blocks

def test_clock_hour_and_blocks():
    assert n_hours(43_200.0) == 12
    assert [clock_hour(t, 43_200.0) for t in (0, 3599.9, 3600, 43_199, 43_200)] == [0, 0, 1, 11, 11]
    assert [k for _, k in feature_blocks(9, 43_200.0)] == [9, 1, 9, 12, 1]
    assert feature_dim(9, 43_200.0) == 32
    assert [n for n, _ in feature_blocks(9, 43_200.0)] == [
        "recent_zone_shares", "recent_volume", "hourly_mean", "clock_hour", "half_hour"]


def test_grid():
    g = grid_times(180.0, 43_200.0)
    assert len(g) == 240 and g[0] == 0.0 and g[-1] == 43_020.0
    assert len(grid_times(180.0, 43_200.0, W)) == 230 and grid_times(180.0, 43_200.0, W)[0] == 1800.0


# ------------------------------------------------------------------ feature vector (§10.11)

def test_feature_vector_blocks_on_hand_day():
    prep = hand_prep(count_scale=4.0)
    t = 5_400.0                                         # hour 1, second half; window [3600, 5400)
    day = [zinc("I1", 0, 3_600.0), zinc("I2", 0, 4_000.0), zinc("I3", 2, 5_399.0), zinc("I4", 0, 5_000.0),
           zinc("I5", 4, 3_599.0),                      # before the window
           zinc("I6", 5, 5_400.0),                      # timestamp = t: target, not feature
           zinc("I7", 6, 6_000.0)]                      # later
    x = feature_vector(t, day, prep, W)
    assert x.shape == (32,) and x.dtype == np.float64
    shares = np.zeros(9)
    shares[0], shares[2] = 3 / 4, 1 / 4
    np.testing.assert_array_equal(x[0:9], shares)       # counts / N
    assert x[9] == 4 / 4.0                              # N / c̄_W
    np.testing.assert_array_equal(x[10:19], hand_prep().hourly_mean[1])
    onehot = np.zeros(12)
    onehot[1] = 1.0
    np.testing.assert_array_equal(x[19:31], onehot)
    assert x[31] == 1.0                                 # (5400 mod 3600) = 1800 >= 1800


def test_incident_at_t_is_not_a_feature():
    prep = hand_prep()
    a = feature_vector(1_900.0, [zinc("I1", 3, 1_900.0)], prep, W)
    assert not a[0:10].any()
    b = feature_vector(1_900.000001, [zinc("I1", 3, 1_900.0)], prep, W)
    assert b[3] == 1.0


def test_window_cut_at_zero_not_renormalised():
    prep = hand_prep(count_scale=2.0)
    x = feature_vector(600.0, [zinc("I1", 1, 0.0), zinc("I2", 1, 300.0)], prep, W)
    assert x[1] == 1.0 and x[9] == 2 / 2.0             # N = 2 over [0, 600), not scaled to 1800 s
    assert x[31] == 0.0 and x[19] == 1.0
    empty = feature_vector(0.0, [], prep, W)
    assert not empty[0:10].any() and not np.isnan(empty).any()


def test_unzoned_incident_left_out():
    prep = hand_prep()
    idx = index_incidents([zinc("I1", 1, 10.0), inc("I2", "NOWHERE", "Low", 900, "Fire", 20.0, 5)],
                          prep.zone_of_node)
    assert idx.n_unzoned == 1 and len(idx.stamps) == 1
    np.testing.assert_array_equal(zone_counts(idx, 0, 100, 9), np.eye(9)[1])


# ------------------------------------------------------------------ target (§6.3, T-29 basics)

def test_target_window_and_skip():
    prep = hand_prep()
    day = [zinc("I1", 0, 100.0), zinc("I2", 1, 1_899.0), zinc("I3", 1, 1_900.0), zinc("I4", 2, 99.0)]
    y, n = target(100.0, day, prep.zone_of_node, 9, 1_800.0, 43_200.0)
    assert n == 2 and y[0] == 0.5 and y[1] == 0.5 and y.sum() == 1.0
    y, n = target(5_000.0, day, prep.zone_of_node, 9, 1_800.0, 43_200.0)
    assert y is None and n == 0


# ------------------------------------------------------------------ dataset (T-28: tests/test_traps_m2.py)

def _busy_day(gaps=()):
    """One incident every 120 s, except inside the given (a, b) gaps."""
    out = []
    t = 0.0
    k = 0
    while t < 43_200.0:
        if not any(a <= t < b for a, b in gaps):
            out.append(zinc(f"I{k}", k % 9, t))
            k += 1
        t += 120.0
    return out


def test_dataset_rows_equal_feature_vector():
    prep = hand_prep()
    day = _busy_day()
    ds = build_dataset([day, day[:50]], prep, W, 1_800.0, 180.0)
    for k in (0, 17, 239, 240, ds.X.shape[0] - 1):
        np.testing.assert_array_equal(ds.X[k], feature_vector(ds.times[k], day if k < 240 else day[:50], prep, W))


# ------------------------------------------------------------------ preprocessing values

def test_hourly_mean_and_combo_counts():
    prep = hand_prep()
    days = [[zinc("A", 0, 10.0, "Fire"), zinc("B", 1, 20.0, "Med;Rescue"), zinc("C", 1, 3_700.0, "Rescue;Med")]]
    for h in range(2, 12):                              # every hour needs an incident
        days[0].append(zinc(f"H{h}", 2, h * 3_600.0 + 1.0))
    days[0].append(zinc("H1b", 0, 3_601.0))
    m = hourly_mean(days, prep.zone_of_node, 9, 43_200.0)
    assert m.shape == (12, 9)
    np.testing.assert_array_equal(m[0], np.eye(9)[0] * 0.5 + np.eye(9)[1] * 0.5)
    np.testing.assert_array_equal(m[1], np.eye(9)[1] * 0.5 + np.eye(9)[0] * 0.5)
    cc = combo_counts(days, 43_200.0)
    assert cc[0] == {"Fire": 1, "Med;Rescue": 1} and cc[1] == {"Fire": 1, "Med;Rescue": 1}
    assert combo_key({"b", "a"}) == "a;b" and set(cc) == set(range(12))
    with pytest.raises(ValueError):
        hourly_mean([[zinc("A", 0, 10.0)]], prep.zone_of_node, 9, 43_200.0)


def test_window_count_mean():
    prep = hand_prep()
    day = _busy_day()                                   # 15 incidents per 1800 s window
    assert window_count_mean([day], prep.zone_of_node, 9, W, 1_800.0, 180.0, 43_200.0) == 15.0


def test_persistence():
    prep = hand_prep(kappa=2.0)
    idx = index_incidents([zinc("I1", 3, 100.0), zinc("I2", 3, 200.0)], prep.zone_of_node)
    q = persistence_from_index(300.0, idx, prep, W)
    m = prep.hourly_mean[0]
    np.testing.assert_allclose(q, (2 * np.eye(9)[3] + 2.0 * m) / 4.0, rtol=0, atol=1e-15)
    assert q.sum() == pytest.approx(1.0, abs=1e-12) and np.all(q > 0)
    np.testing.assert_allclose(persistence_from_index(50.0, idx, prep, W), m, rtol=0, atol=1e-15)
    with pytest.raises(ValueError):
        persistence_from_index(300.0, idx, prep, W, kappa=0.0)


# ------------------------------------------------------------------ CE (§10.11)

def test_forecast_ce_hand_value():
    assert forecast_ce(np.array([0.5, 0.5, 0.0]), np.array([0.25, 0.5, 0.25])) == pytest.approx(1.039721, abs=1e-6)
    assert forecast_ce(np.array([1.0, 0.0]), np.array([1.0, 0.0])) == 0.0          # 0 ln 0 := 0
    assert math.isinf(forecast_ce(np.array([0.5, 0.5]), np.array([1.0, 0.0])))

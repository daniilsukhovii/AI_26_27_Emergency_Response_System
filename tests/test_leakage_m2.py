"""Leakage checks of M2 (SPEC_A2 §10.12): L-DYN3 here; L-DYN1 / L-DYN2 in forecast mode are added
with the forecast mode. The static checks L-AST1 … L-AST3 (tests/test_leakage.py) already scan
zones, features, mlp and forecast.
"""
from __future__ import annotations

import random

import numpy as np
import pytest

from erp.features import feature_vector, hourly_mean, window_count_mean
from erp.io_load import load_scenario, load_static_inputs
from erp.mlp import Preprocessing
from erp.zones import city_zone_map
from tests.fixtures_m2 import TRAIN_DIR, training_folders

needs_train_days = pytest.mark.skipif(not (TRAIN_DIR / "splits.csv").is_file(),
                                      reason="generated training days missing (SPEC_A2 §9.6 step 1)")
CITY = TRAIN_DIR.parent.parent / "a2_package" / "city"


@needs_train_days
def test_L_DYN3_features_from_full_day_equal_features_from_past_rows():
    folders = training_folders(5)
    days = [load_scenario(f).incidents for f in folders]
    stations, zm = city_zone_map(load_static_inputs(CITY))
    K = len(stations)
    prep = Preprocessing(stations=stations, zone_of_node=zm, hourly_mean=hourly_mean(days, zm, K, 43_200.0),
                         count_scale=window_count_mean(days, zm, K, 1_800.0, 1_800.0, 180.0, 43_200.0),
                         combo_counts={}, kappa=1.0, day_end=43_200.0, servable_window=3_600.0)
    rng = random.Random(20261210)
    checked_on_stamp = 0
    for k in range(20):
        incs = days[rng.randrange(len(days))]
        if k % 2:                                       # half of the times sit exactly on an incident
            t = incs[rng.randrange(len(incs))].timestamp
            checked_on_stamp += 1
        else:
            t = float(rng.randrange(0, 43_200))
        full = feature_vector(t, incs, prep, 1_800.0)
        past = feature_vector(t, [i for i in incs if i.timestamp < t], prep, 1_800.0)
        np.testing.assert_array_equal(full, past)
        assert full.shape == (32,)
    assert checked_on_stamp == 10

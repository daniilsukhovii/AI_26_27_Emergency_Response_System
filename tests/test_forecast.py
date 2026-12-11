"""Forecaster, station choice and skill weights (SPEC_A2 §6.7, §10.11; T-28 forecaster part).

Infra tests, except the MLP output checks, which call the STUDENT kernels (NotImplementedError
until they exist).
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from erp import mlp
from erp.config import Config
from erp.features import feature_vector
from erp.forecast import (
    Forecaster, FutureKnowledgeError, ReleaseLog, StationChooser, choose_station, hour_share, load_forecast,
    model_digest, skill_share, skill_weights, station_travel_times,
)
from erp.io_load import InputError, load_static_inputs
from erp.mlp import MODEL_FILES, MLPParams, init_params
from erp.model import Responder
from erp.replay import CsvReplaySource
from tests.fixtures_m2 import CITY_DIR, hand_prep, save_untrained_model, zinc

W = 1_800.0
TT3 = {("s1", "s1"): 0.0, ("s1", "s2"): 600.0, ("s1", "s3"): 900.0,
       ("s2", "s1"): 600.0, ("s2", "s2"): 0.0, ("s2", "s3"): 300.0,
       ("s3", "s1"): 900.0, ("s3", "s2"): 300.0, ("s3", "s3"): 0.0}
P3 = np.array([0.5, 0.3, 0.2])
S3 = ("s1", "s2", "s3")


# ------------------------------------------------------------------ station choice (§10.11)

def test_station_choice_with_skill_weights():
    st, scores = choose_station(P3, np.array([0.0, 1.0, 1.0]), S3, S3, TT3)
    assert scores == pytest.approx({"s1": 360.0, "s2": 60.0, "s3": 90.0}, abs=1e-9)
    assert st == "s2"


def test_station_choice_without_skill_weight_tie_by_natural_id():
    st, scores = choose_station(P3, None, S3, S3, TT3)
    assert scores == pytest.approx({"s1": 360.0, "s2": 360.0, "s3": 540.0}, abs=1e-9)
    assert st == "s1"


def test_station_choice_zero_weights_fall_back_to_option_2a():
    st, scores = choose_station(P3, np.zeros(3), S3, S3, TT3)
    assert st == "s1" and scores["s1"] == pytest.approx(360.0)


def test_station_choice_tolerance_and_candidates():
    one = np.array([1.0])
    near = {("a", "z"): 100.0 + 5e-7, ("b", "z"): 100.0}       # within 1e-6 s: equal -> natural id
    assert choose_station(one, None, ("b", "a"), ("z",), near)[0] == "a"
    far = {("a", "z"): 100.0 + 2e-6, ("b", "z"): 100.0}
    assert choose_station(one, None, ("b", "a"), ("z",), far)[0] == "b"
    st, scores = choose_station(np.array([1.0, 0.0, 0.0]), None, ("s3", "s2"), S3, TT3)
    assert set(scores) == {"s2", "s3"} and st == "s2"         # only stations of the own type
    inf_tt = dict(TT3)
    inf_tt[("s1", "s3")] = math.inf
    st, scores = choose_station(np.array([0.0, 1.0, 0.0]), None, S3, S3, inf_tt)   # 0 · inf -> 0
    assert st == "s2" and scores["s1"] == 600.0


# ------------------------------------------------------------------ skill weights (§10.11)

def test_skill_weight_shares_and_fallback():
    cap = frozenset({"Med", "First aid"})
    assert skill_share(frozenset({"Med"}), cap) == 1.0
    assert skill_share(frozenset({"Med", "Rescue"}), cap) == 0.5
    assert skill_share(frozenset({"Fire"}), cap) == 0.0
    zone = (frozenset({"Med"}), frozenset({"Med", "Rescue"}), frozenset({"Fire"}))
    w = skill_weights([zone, ()], cap, fallback=0.125)
    assert w[0] == 0.5 and w[1] == 0.125                       # empty zone -> m_r(h)


def test_hour_share():
    assert hour_share({"Fire": 2, "First aid;Medical emergency": 2}, frozenset({"Medical emergency"})) == 0.25
    with pytest.raises(ValueError):
        hour_share({}, frozenset({"x"}))


def test_chooser_uses_last_hour_incidents_of_each_zone():
    prep = hand_prep(K=3, stations=("s1", "s2", "s3"))
    rs = {"R1": Responder("R1", "Ambulance", "s1", frozenset({"Med"}), True, 0.0),
          "R2": Responder("R2", "Ambulance", "s2", frozenset({"Med"}), True, 0.0),
          "R3": Responder("R3", "Ambulance", "s3", frozenset({"Med"}), True, 0.0)}
    fc = Forecaster("hourly", prep)
    ch = StationChooser(fc, rs, TT3, "share")
    t = 7_200.0
    known = [zinc("A", 0, 3_000.0, "Med"),                    # older than one hour: not in I_z
             zinc("B", 0, 3_600.0, "Fire"), zinc("C", 1, 7_000.0, "Med"), zinc("D", 2, 7_199.0, "Med;Fire")]
    ctx = ch.context(t, known)
    assert ctx.zone_skills == ((frozenset({"Fire"}),), (frozenset({"Med"}),), (frozenset({"Med", "Fire"}),))
    np.testing.assert_array_equal(ctx.p_hat, prep.hourly_mean[2])
    w = np.array([0.0, 1.0, 0.5])
    expect, _ = choose_station(ctx.p_hat, w, ("s1", "s2", "s3"), ("s1", "s2", "s3"), TT3)
    assert ch.choose(rs["R1"], ctx) == expect
    none = StationChooser(fc, rs, TT3, "none")
    assert none.choose(rs["R1"], ctx) == choose_station(ctx.p_hat, None, S3, S3, TT3)[0]


# ------------------------------------------------------------------ forecaster

def test_forecaster_rejects_future_incidents():
    fc = Forecaster("hourly", hand_prep())
    fc.predict(100.0, [zinc("I1", 0, 100.0)])                 # timestamp = t is allowed (ignored)
    with pytest.raises(FutureKnowledgeError):
        fc.predict(100.0, [zinc("I1", 0, 100.5)])


@pytest.mark.parametrize("kind", ["hourly", "persistence", "mlp"])
def test_T28_fallback_before_W_is_exactly_the_hourly_mean(kind):
    prep = hand_prep()
    params = init_params(32, 4, 9, "tanh", np.random.default_rng(0)) if kind == "mlp" else None
    fc = Forecaster(kind, prep, params, W)
    for t in np.arange(0.0, 601.0, 15.0):
        p = fc.predict(float(t), [])
        assert np.array_equal(p, prep.hourly_mean[0]) and not np.isnan(p).any()
    p = fc.predict(1_799.0, [zinc("I1", 3, 1_000.0)])
    assert np.array_equal(p, prep.hourly_mean[0])


def test_T28_forecaster_at_W_equals_forward_on_feature_vector():
    prep = hand_prep()
    params = init_params(32, 4, 9, "tanh", np.random.default_rng(1))
    params = MLPParams(params.W1, np.full(4, 0.1), params.W2, np.linspace(-0.2, 0.2, 9), "tanh")
    incs = [zinc("I1", 3, 100.0), zinc("I2", 5, 1_500.0), zinc("I3", 5, 1_799.0)]
    p = Forecaster("mlp", prep, params, W).predict(W, incs)
    x = feature_vector(W, incs, prep, W)
    np.testing.assert_array_equal(p, mlp.forward(params, x[None, :]).P[0])


def test_hourly_and_persistence_after_W():
    prep = hand_prep(kappa=2.0)
    incs = [zinc("I1", 3, 2_000.0), zinc("I2", 3, 3_000.0)]
    np.testing.assert_array_equal(Forecaster("hourly", prep).predict(3_600.0, incs), prep.hourly_mean[1])
    q = Forecaster("persistence", prep).predict(3_600.0, incs)
    np.testing.assert_allclose(q, (2 * np.eye(9)[3] + 2.0 * prep.hourly_mean[1]) / 4.0, atol=1e-15)


# ------------------------------------------------------------------ helpers of the wiring

def test_release_log_before_is_half_open_and_forwards_the_clock_oracle():
    src = CsvReplaySource([zinc("I1", 0, 10.0), zinc("I2", 1, 20.0)])
    log = ReleaseLog(src)
    log.release_until(20.0)
    assert [i.id for i in log.before(20.0)] == ["I1"]
    assert [i.id for i in log.before(20.5)] == ["I1", "I2"]
    assert hasattr(log, "next_timestamp_after")
    assert not hasattr(ReleaseLog(object()), "next_timestamp_after")


def test_station_travel_times_pairs():
    tt = station_travel_times(("a", "b"), lambda u, v: 0.0 if u == v else 7.0)
    assert tt == {("a", "a"): 0.0, ("a", "b"): 7.0, ("b", "a"): 7.0, ("b", "b"): 0.0}


def _city_prep_small():
    s = load_static_inputs(CITY_DIR)
    from erp.zones import city_zone_map
    stations, zm = city_zone_map(s)
    prep = hand_prep(stations=stations)
    from dataclasses import replace
    return s, replace(prep, zone_of_node=zm)


def test_load_forecast_and_digest(tmp_path):
    s, prep = _city_prep_small()
    d = save_untrained_model(tmp_path / "m", prep)
    cfg = Config(after_job="forecast", forecaster="hourly", model_dir=d)
    setup = load_forecast(cfg, s)
    combined, per = model_digest(d)
    assert setup.digest == combined and set(per) == set(MODEL_FILES) and len(combined) == 64
    assert setup.forecaster.kind == "hourly"
    (d / "provenance.json").write_text("{}")
    assert model_digest(d)[0] == combined                    # provenance.json is not part of it


@pytest.mark.parametrize("cfg_over", [dict(feature_window=3_600.0), dict(servable_window=1_800.0),
                                      dict(day_end=40_000.0), dict(forecast_horizon=900.0)])
def test_load_forecast_I027_on_config_mismatch(tmp_path, cfg_over):
    s, prep = _city_prep_small()
    d = save_untrained_model(tmp_path / "m", prep)
    with pytest.raises(InputError) as e:
        load_forecast(Config(after_job="forecast", forecaster="hourly", model_dir=d, **cfg_over), s)
    assert e.value.code == "I027"


def test_load_forecast_I027_missing_dir(tmp_path):
    s, _ = _city_prep_small()
    with pytest.raises(InputError) as e:
        load_forecast(Config(after_job="forecast", model_dir=tmp_path / "nothing"), s)
    assert e.value.code == "I027"

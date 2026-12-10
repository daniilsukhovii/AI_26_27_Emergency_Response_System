"""Fixtures of the M2 tests (SPEC_A2 §10.9–§10.13): preprocessing, hand days, generated days.

A new file, so that the M1 fixtures stay unchanged. Generated day folders are read here as
historical days (offline, like the training script); splits.csv only selects folders (A-30 b).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from erp.mlp import Preprocessing
from erp.model import Incident
from tests.fixtures import inc
from tests.fixtures_a2 import GENERATED

CITY_STATIONS = ("F1", "F2", "F3", "H1", "H2", "H3", "P1", "P2", "P3")
TRAIN_DIR = GENERATED / "s42"


def hand_prep(K: int = 9, count_scale: float = 4.0, kappa: float = 2.0, day_end: float = 43_200.0,
              stations: tuple[str, ...] = CITY_STATIONS) -> Preprocessing:
    """Preprocessing fixture: node "N<z>" (and each station) lies in zone z; distinct hourly means
    that are exact binary fractions, so sums and copies are exact."""
    zone_of_node = {f"N{z}": z for z in range(K)}
    zone_of_node.update({s: z for z, s in enumerate(stations[:K])})
    hours = int(np.ceil(day_end / 3600.0))
    hm = np.zeros((hours, K))
    for h in range(hours):
        w = np.array([1.0 + ((h + z) % 3) for z in range(K)])
        hm[h] = w / w.sum()
    combos = {h: {"Fire": 2, "Medical emergency": 1, "First aid;Medical emergency": 1} for h in range(hours)}
    return Preprocessing(stations=tuple(stations[:K]), zone_of_node=zone_of_node, hourly_mean=hm,
                         count_scale=count_scale, combo_counts=combos, kappa=kappa, day_end=day_end,
                         servable_window=3_600.0)


def zinc(iid: str, z: int, ts: float, req: str = "Fire", tr: float = 100.0) -> Incident:
    """Incident at node N<z> (zone z of hand_prep)."""
    return inc(iid, f"N{z}", "High", ts + 600.0, req, ts, tr)


def training_folders(n: int) -> list[Path]:
    """The first n training day folders of data/generated/s42 (via splits.csv), or [] if absent."""
    if not (TRAIN_DIR / "splits.csv").is_file():
        return []
    from experiments.evaluate import select_days
    return select_days(TRAIN_DIR, "training", n)


# ------------------------------------------------------------------ city preprocessing and forecast runs

CITY_DIR = GENERATED.parent / "a2_package" / "city"
_CITY_PREP: dict = {}


def city_prep(n_days: int = 5, kappa: float = 1.0) -> Preprocessing:
    """Preprocessing of the city fitted on the first n training days (no STUDENT kernel needed).
    Needs data/generated/s42 (callers skip otherwise)."""
    key = (n_days, kappa)
    if key not in _CITY_PREP:
        from erp.features import combo_counts, hourly_mean, window_count_mean
        from erp.io_load import load_scenario, load_static_inputs
        from erp.zones import city_zone_map
        days = [load_scenario(f).incidents for f in training_folders(n_days)]
        stations, zm = city_zone_map(load_static_inputs(CITY_DIR))
        K = len(stations)
        _CITY_PREP[key] = Preprocessing(
            stations=stations, zone_of_node=zm, hourly_mean=hourly_mean(days, zm, K, 43_200.0),
            count_scale=window_count_mean(days, zm, K, 1_800.0, 1_800.0, 180.0, 43_200.0),
            combo_counts=combo_counts(days, 43_200.0), kappa=kappa, day_end=43_200.0,
            servable_window=3_600.0)
    return _CITY_PREP[key]


def save_untrained_model(directory: Path, prep: Preprocessing, n_h: int = 4) -> Path:
    """A model folder with the given preprocessing and initial (untrained) weights: enough for the
    hourly and persistence forecasters, which do not use the weights."""
    from erp.features import feature_blocks, feature_dim
    from erp.mlp import ModelConfig, init_params, save_model
    K = len(prep.stations)
    d = feature_dim(K, prep.day_end)
    params = init_params(d, n_h, K, "tanh", np.random.Generator(np.random.PCG64(0)))
    mc = ModelConfig(d=d, n_h=n_h, K=K, activation="tanh", feature_blocks=feature_blocks(K, prep.day_end),
                     W=1_800.0, horizon=1_800.0, grid=180.0, lr=0.03, batch=64, epochs_max=0, best_epoch=0,
                     init_seed=0, selection=(), validation_ce=0.0)
    save_model(directory, params, prep, mc)
    return directory


def run_forecast_day(folder: Path, cfg, prep: Preprocessing, source=None, planner_spy=None,
                     forecaster_cls=None, choice_log: list | None = None):
    """simulate_day in forecast mode on a scenario folder with the team greedy planner (infra only).
    Returns (scenario, network, SimulationResult, forecaster). choice_log collects
    (responder id, t, station) of every station choice of the simulator."""
    from erp.forecast import Forecaster, ReleaseLog, StationChooser, station_policy, station_travel_times
    from erp.greedy import greedy_team_planner
    from erp.io_load import load_scenario
    from erp.replay import CsvReplaySource
    from erp.roadnet import build_network
    from erp.simulate import simulate_day
    from tests.fixtures import reference_router
    s = load_scenario(folder)
    net = build_network(s, cfg)
    router = reference_router(net)
    fc = (forecaster_cls or Forecaster)(cfg.forecaster, prep, None, cfg.feature_window)
    chooser = StationChooser(fc, s.responders, station_travel_times(prep.stations, router.travel_time),
                             cfg.forecast_skill_weight)
    log = ReleaseLog(source if source is not None else CsvReplaySource(s.incidents))
    policy = station_policy(chooser, log.before)
    if choice_log is not None:
        inner = policy._target_fn

        def recording(rid, t):
            st = inner(rid, t)
            choice_log.append((rid, t, st))
            return st
        policy._target_fn = recording
    pl = greedy_team_planner(cfg)
    if planner_spy is not None:
        pl = planner_spy(pl)
    res = simulate_day(s, net, cfg, pl, router, log, policy)
    return s, net, res, fc

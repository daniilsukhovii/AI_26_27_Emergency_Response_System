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

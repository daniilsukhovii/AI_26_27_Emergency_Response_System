"""Zones (SPEC_A2 §6.2, §10.11; A-27)."""
from __future__ import annotations

import math

from erp.io_load import load_static_inputs
from erp.model import Responder
from erp.zones import city_zone_map, stations_by_type, stations_of, zone_map
from tests.fixtures_a2 import GENERATED  # noqa: F401  (same package layout as the other A2 tests)
from tests.fixtures_m2 import CITY_STATIONS

CITY = GENERATED.parent / "a2_package" / "city"


def test_zone_map_hand_case_tie_by_natural_id():
    # SPEC_A2 §10.11: T(S1 -> a, b, c) = (0, 10, 30), T(S2 -> a, b, c) = (40, 10, 0)
    T = {("S1", "a"): 0.0, ("S1", "b"): 10.0, ("S1", "c"): 30.0,
         ("S2", "a"): 40.0, ("S2", "b"): 10.0, ("S2", "c"): 0.0}
    zm = zone_map(["S2", "S1"], ["c", "b", "a"], lambda u, v: T[(u, v)])
    assert zm == {"a": 0, "b": 0, "c": 1}
    assert list(zm) == ["a", "b", "c"]


def test_zone_map_direction_is_station_to_node():
    T = {("S1", "a"): 5.0, ("S2", "a"): 50.0, ("a", "S1"): 99.0, ("a", "S2"): 1.0}
    assert zone_map(["S1", "S2"], ["a"], lambda u, v: T[(u, v)]) == {"a": 0}


def test_unreachable_node_has_no_zone():
    T = {("S1", "a"): math.inf, ("S2", "a"): math.inf, ("S1", "b"): 3.0, ("S2", "b"): math.inf}
    assert zone_map(["S1", "S2"], ["a", "b"], lambda u, v: T[(u, v)]) == {"b": 0}


def test_stations_natural_order_and_types():
    rs = [Responder("R1", "Ambulance", "H10", frozenset({"x"}), True, 0.0),
          Responder("R2", "Ambulance", "H2", frozenset({"x"}), True, 0.0),
          Responder("R3", "FireTruck", "F1", frozenset({"x"}), True, 0.0),
          Responder("R4", "Ambulance", "H2", frozenset({"x"}), True, 0.0)]
    assert stations_of(rs) == ("F1", "H2", "H10")
    assert stations_by_type(rs) == {"Ambulance": ("H2", "H10"), "FireTruck": ("F1",)}


def test_city_zone_map():
    s = load_static_inputs(CITY)
    stations, zm = city_zone_map(s)
    assert stations == CITY_STATIONS
    assert set(zm) == set(s.nodes)                       # no unreachable node in the city (R2)
    assert [zm[x] for x in stations] == list(range(9))   # every station lies in its own zone
    assert set(zm.values()) == set(range(9))
    assert stations_by_type(s.responders.values()) == {
        "Ambulance": ("H1", "H2", "H3"), "FireTruck": ("F1", "F2", "F3"), "PoliceUnit": ("P1", "P2", "P3")}

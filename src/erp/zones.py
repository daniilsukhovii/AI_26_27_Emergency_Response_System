"""Spatial zones of the forecast (SPEC_A2 §6.2; A-27).

One zone per station: the stations are the distinct ``start_location`` values of the responders
(H1–H3, F1–F3, P1–P3 in the city, derived from responders.csv, not hard-coded). A node belongs to
the station with the smallest travel time station → node; ties go to the station with the smaller
natural id. A node that no station reaches has no zone. The zone map is computed once at training
time and saved with the preprocessing (§6.8); evaluation uses the saved map.
"""
from __future__ import annotations

import math
from typing import Callable, Iterable

from erp.config import Config
from erp.model import NodeId, Responder, Scenario, natural_key
from erp.roadnet import build_network
from erp.routing import RouteCache
from erp.search import astar


def stations_of(responders: Iterable[Responder]) -> tuple[NodeId, ...]:
    """The station nodes S = {start_location(r)}, in natural id order (zone index order).

    Contract
        responders: the static responders. Returns the distinct start locations sorted by
        natural_key. Never raises.
    Invariants
        City: ("F1", "F2", "F3", "H1", "H2", "H3", "P1", "P2", "P3"), so K = 9 (R2). Zone z
        is the zone of the z-th station.
    References: SPEC_A2 §6.2; A-27
    """
    return tuple(sorted({r.start_location for r in responders}, key=natural_key))


def stations_by_type(responders: Iterable[Responder]) -> dict[str, tuple[NodeId, ...]]:
    """S(type): the stations of each responder type, in natural id order (A-31).

    Contract
        responders: the static responders. Returns {type: stations of the responders of that
        type}. Never raises.
    Invariants
        City: S(Ambulance) = (H1, H2, H3), S(FireTruck) = (F1, F2, F3),
        S(PoliceUnit) = (P1, P2, P3).
    References: SPEC_A2 §6.2, §6.7; A-31
    """
    out: dict[str, set[NodeId]] = {}
    for r in responders:
        out.setdefault(r.type, set()).add(r.start_location)
    return {t: tuple(sorted(v, key=natural_key)) for t, v in sorted(out.items())}


def zone_map(stations: Iterable[NodeId], nodes: Iterable[NodeId],
             travel: Callable[[NodeId, NodeId], float]) -> dict[NodeId, int]:
    """zone(n) = argmin over stations σ of T(σ → n); ties by natural id of the station.

    Contract
        stations: station nodes (sorted here by natural id; zone z = z-th station); nodes: the
        nodes to classify; travel(u, v): travel time u → v in s (inf = unreachable). Returns
        {node: z} in natural node order; nodes that no station reaches are absent.
    Invariants
        Direction station → node (A-27). Every station reaches itself in 0 s, so a station is
        in its own zone unless another station also reaches it in 0 s and sorts first.
        Example (SPEC_A2 §10.11): T(S1 → a, b, c) = (0, 10, 30), T(S2 → a, b, c) = (40, 10, 0)
        -> {a: 0, b: 0, c: 1} (b is a tie, broken by natural id).
    Complexity: O(|stations| · |nodes|) travel queries
    References: SPEC_A2 §6.2, §10.11; A-27
    """
    ordered = sorted(stations, key=natural_key)
    out: dict[NodeId, int] = {}
    for n in sorted(nodes, key=natural_key):
        best_z: int | None = None
        best_t = math.inf
        for z, sigma in enumerate(ordered):
            t = travel(sigma, n)
            if t < best_t:                    # strict: the earlier (natural) station keeps ties
                best_z, best_t = z, t
        if best_z is not None:
            out[n] = best_z
    return out


def city_zone_map(s: Scenario) -> tuple[tuple[NodeId, ...], dict[NodeId, int]]:
    """Stations and zone map of a city on the network of the default Config (training time).

    Contract
        s: the city (nodes, roads, responders, road inputs). Returns (stations, zone map),
        with the network built by build_network(s, Config()) (Bayes + HMM, τ = 0.5) and travel
        times from RouteCache(net, astar). Raises as build_network / astar.
    Invariants
        Computed once at training time; evaluation uses the saved map (§6.8), never this
        function.
    Complexity: O(K · |nodes|) A* queries
    References: SPEC_A2 §6.2, §6.6 step 2; A-27
    """
    net = build_network(s, Config())
    router = RouteCache(net, astar)
    stations = stations_of(s.responders.values())
    return stations, zone_map(stations, s.nodes.keys(), router.travel_time)


__all__ = ["stations_of", "stations_by_type", "zone_map", "city_zone_map"]


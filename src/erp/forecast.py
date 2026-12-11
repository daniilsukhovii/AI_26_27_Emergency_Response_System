"""Zone forecast at run time and the station choice of the forecast mode (SPEC_A2 §6.7; A-26, A-31,
A-34, OQ-38).

``Forecaster.predict(t, released)`` gives p̂(t) over the K zones from incidents with timestamp < t
(FutureKnowledgeError for a later one); for t < W it returns the hourly mean m(h(t)) (A-34 a).
``StationChooser`` picks the station of the responder's own type with the smallest expected travel
time to the forecast demand, weighted by the share of the required skills the responder holds
(A-31 option 2 b). The simulator reaches it through ``afterjob.StationPolicy`` (built by
``station_policy``); the validator gets ``validator_policy`` with its own Dijkstra (§7.1).

This module never sees a seed, split, day index or folder name (A-30 b): the model directory
holds the frozen weights and preprocessing, and ``provenance.json`` is never read.
"""
from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

import numpy as np

from erp.afterjob import StationPolicy
from erp.config import Config
from erp.features import clock_hour, feature_dim, features_from_index, index_incidents, persistence_from_index
from erp.mlp import MODEL_FILES, MLPParams, ModelConfig, Preprocessing, load_model, predict_proba
from erp.model import Incident, NodeId, Responder, Scenario, natural_key
from erp.zones import stations_by_type, stations_of

FORECASTERS = ("mlp", "hourly", "persistence")
SKILL_WEIGHTS = ("share", "none")
SCORE_TOL = 1e-6          # s: scores within this tolerance count as equal (§6.7, ENG)

TravelFn = Callable[[NodeId, NodeId], float]


class FutureKnowledgeError(ValueError):
    """An incident with timestamp > t was passed to the forecaster at time t (SPEC_A2 §0.3)."""


# ------------------------------------------------------------------ forecaster

class Forecaster:
    """p̂(t) over the K zones in natural station order (mlp, hourly mean or persistence)."""

    def __init__(self, kind: str, prep: Preprocessing, params: MLPParams | None = None,
                 feature_window: float = 1_800.0) -> None:
        if kind not in FORECASTERS:
            raise ValueError(f"forecaster must be one of {FORECASTERS}, got {kind!r}")
        if kind == "mlp" and params is None:
            raise ValueError("the mlp forecaster needs MLP parameters")
        self.kind = kind
        self.prep = prep
        self.params = params
        self.feature_window = float(feature_window)

    def predict(self, t: float, released: Iterable[Incident]) -> np.ndarray:
        """Forecast p̂(t) of the zone distribution of the incidents in [t, t + 30 min).

        Contract
            t: decision time in s; released: incidents released so far (timestamp <= t).
            Returns a float64 vector of length K that sums to 1. Uses only incidents with
            timestamp < t. Raises FutureKnowledgeError if an incident with timestamp > t is
            passed; NotImplementedError from the STUDENT kernels (mlp) until they exist.
        Invariants
            t < W: returns a copy of m(h(t)) exactly, for every variant (A-34 a; T-28: t = 0,
            15, …, 600 with no incidents -> np.array_equal with m(h(t))). t >= W: mlp ->
            predict_proba(params, feature_vector(t)); hourly -> m(h(t)); persistence ->
            (c + κ m(h(t))) / (N + κ) (OQ-43). An incident with timestamp = t is ignored.
        Hints
            For t < W A-34 states that the three variants give the same forecast; the fallback
            is applied in this one place.
        Complexity: O(n log n + d · n_h + n_h · K) for n released incidents
        References: SPEC_A2 §6.4, §6.5, §6.7, §6.10, §10.9 (T-28); A-34, OQ-43
        """
        known = []
        for inc in released:
            if inc.timestamp > t:
                raise FutureKnowledgeError(f"incident {inc.id} has timestamp {inc.timestamp} > t = {t}")
            if inc.timestamp < t:
                known.append(inc)
        prep = self.prep
        if t < self.feature_window or self.kind == "hourly":
            return np.array(prep.hourly_mean[clock_hour(t, prep.day_end)], dtype=np.float64)
        idx = index_incidents(known, prep.zone_of_node)
        if self.kind == "persistence":
            return persistence_from_index(t, idx, prep, self.feature_window)
        x = features_from_index(t, idx, prep, self.feature_window)
        return np.asarray(predict_proba(self.params, x[None, :])[0], dtype=np.float64)   # type: ignore[arg-type]


# ------------------------------------------------------------------ skill weights and station choice

def skill_share(req: frozenset[str], cap: frozenset[str]) -> float:
    """share_i(r) = |req(i) ∩ cap(r)| / |req(i)| (A-31).

    Contract
        req: required skills (non-empty); cap: the responder's skills. Returns a float in
        [0, 1]. Raises ZeroDivisionError for an empty req (I020 prevents it).
    Invariants
        cap {Med, First aid}: {Med} -> 1, {Med, Rescue} -> 0.5, {Fire} -> 0.
    References: SPEC_A2 §6.7; A-31
    """
    return len(req & cap) / len(req)


def hour_share(combos: Mapping[str, int], cap: frozenset[str]) -> float:
    """m_r(h): the mean share_i(r) over the training incidents of one clock hour.

    Contract
        combos: {combo_key: count} of the hour (preprocessing combo_counts[h]); cap: cap(r).
        Returns Σ n · share / Σ n. Raises ValueError if the hour has no incident.
    Invariants
        {"Fire": 2, "First aid;Medical emergency": 2} with cap {Medical emergency} -> 0.25.
    References: SPEC_A2 §6.7, §6.8; A-31, T-27
    """
    total = sum(combos.values())
    if total <= 0:
        raise ValueError("no training incident in this clock hour")
    acc = 0.0
    for key, n in combos.items():
        acc += n * skill_share(frozenset(key.split(";")), cap)
    return acc / total


def skill_weights(zone_skills: Sequence[Sequence[frozenset[str]]], cap: frozenset[str],
                  fallback: float) -> np.ndarray:
    """w_z(r, F): mean share of the incidents released in zone z in the last hour, else m_r(h(F)).

    Contract
        zone_skills: per zone, the required-skill sets of the incidents released in that zone
        with F − 3600 ≤ timestamp < F; cap: cap(r); fallback: m_r(h(F)). Returns a float64
        vector of length K.
    Invariants
        SPEC_A2 §10.11: cap {Med, First aid}, zone incidents {Med}, {Med, Rescue}, {Fire} ->
        w_z = 0.5; a zone without incidents -> m_r(h).
    References: SPEC_A2 §6.7, §10.11; A-31
    """
    out = np.empty(len(zone_skills), dtype=np.float64)
    for z, skills in enumerate(zone_skills):
        out[z] = (sum(skill_share(req, cap) for req in skills) / len(skills)) if skills else fallback
    return out


def choose_station(p_hat: np.ndarray, weights: np.ndarray | None, candidates: Sequence[NodeId],
                   zone_stations: Sequence[NodeId], tt: Mapping[tuple[NodeId, NodeId], float]
                   ) -> tuple[NodeId, dict[NodeId, float]]:
    """s* = argmin over candidate stations σ of score(σ); ties within 1e-6 s by natural id.

    Contract
        p_hat: forecast over K zones; weights: w_z(r, F), or None for
        --forecast-skill-weight none; candidates: S(type(r)); zone_stations: σ_z in zone order;
        tt: travel times T(σ, σ') between stations in s. Returns (s*, {σ: score}).
        score(σ) = Σ_z p̂_z w_z T(σ, σ_z) if Σ_z p̂_z w_z > 0, else Σ_z p̂_z T(σ, σ_z)
        (option 2 a; always with weights None). Raises ValueError for no candidates.
    Invariants
        SPEC_A2 §10.11 (T = [[0, 600, 900], [600, 0, 300], [900, 300, 0]], p̂ = (0.5, 0.3, 0.2)):
        w = (0, 1, 1) -> 360 / 60 / 90 -> σ2; weights None -> 360 / 360 / 540 -> σ1 (tie by
        natural id); w = (0, 0, 0) -> option 2 a -> σ1. A term with coefficient 0 contributes
        0 even if T is infinite.
    Hints
        The tolerance keeps the simulator (A*) and the validator (Dijkstra) choices equal when
        their travel times differ in the last digits.
    Complexity: O(|candidates| · K)
    References: SPEC_A2 §6.7, §10.11; A-31
    """
    if not candidates:
        raise ValueError("no candidate station")
    p = np.asarray(p_hat, dtype=np.float64)
    coef = p if weights is None or not float(np.dot(p, weights)) > 0 else p * np.asarray(weights)
    scores: dict[NodeId, float] = {}
    for sigma in candidates:
        acc = 0.0
        for z, target_station in enumerate(zone_stations):
            c = float(coef[z])
            if c != 0.0:
                acc += c * tt[(sigma, target_station)]
        scores[sigma] = acc
    best = min(scores.values())
    tied = [s for s in candidates if scores[s] <= best + SCORE_TOL]
    return min(tied, key=natural_key), scores


def station_travel_times(stations: Sequence[NodeId], travel: TravelFn) -> dict[tuple[NodeId, NodeId], float]:
    """T(σ, σ') for every ordered pair of stations, on the current network.

    Contract
        stations: station nodes; travel(u, v): travel time in s (inf = unreachable). Returns
        {(σ, σ'): T} for the |S|² pairs (0 on the diagonal is whatever travel returns).
    Invariants
        Computed once per run. The simulator passes RouteCache.travel_time (A*); the validator
        passes its own Dijkstra (§7.1), so both see the same network.
    Complexity: O(|S|²) travel queries
    References: SPEC_A2 §6.7, §7.1; A-31
    """
    return {(a, b): float(travel(a, b)) for a in stations for b in stations}


@dataclass(frozen=True)
class ChoiceContext:
    """What the station choice at time t needs, shared by all responders at that t."""
    t: float
    p_hat: np.ndarray                                   # forecast over K zones
    zone_skills: tuple[tuple[frozenset[str], ...], ...] # per zone: skills of the last-hour incidents
    hour: int                                           # h(t)


class StationChooser:
    """Station choice s*(r, t) of A-31 for every responder of one city."""

    def __init__(self, forecaster: Forecaster, responders: Mapping[str, Responder],
                 tt: Mapping[tuple[NodeId, NodeId], float], skill_weight: str = "share") -> None:
        if skill_weight not in SKILL_WEIGHTS:
            raise ValueError(f"skill weight must be one of {SKILL_WEIGHTS}, got {skill_weight!r}")
        self.forecaster = forecaster
        self.prep = forecaster.prep
        self.responders = responders
        self.tt = tt
        self.skill_weight = skill_weight
        self.by_type = stations_by_type(responders.values())
        self._hour_share = {rid: [hour_share(self.prep.combo_counts.get(h, {}), r.capabilities)
                                  if self.prep.combo_counts.get(h) else math.nan
                                  for h in range(len(self.prep.hourly_mean))]
                            for rid, r in responders.items()}

    def context(self, t: float, known: Iterable[Incident]) -> ChoiceContext:
        """Forecast and last-hour zone incidents at t (incidents with timestamp < t only).

        Contract
            t: time in s; known: released incidents (FutureKnowledgeError for timestamp > t).
            Returns a ChoiceContext.
        Invariants
            I_z(t) = incidents with zone z and t − servable_window ≤ timestamp < t (A-31).
        References: SPEC_A2 §6.7; A-31, A-33
        """
        known = list(known)
        p_hat = self.forecaster.predict(t, known)
        K = len(self.prep.stations)
        lo = t - self.prep.servable_window
        zs: list[list[frozenset[str]]] = [[] for _ in range(K)]
        for inc in known:
            if lo <= inc.timestamp < t:
                z = self.prep.zone_of_node.get(inc.location)
                if z is not None:
                    zs[z].append(inc.skills)
        return ChoiceContext(t, p_hat, tuple(tuple(x) for x in zs), clock_hour(t, self.prep.day_end))

    def choose(self, responder: Responder, ctx: ChoiceContext) -> NodeId:
        """s*(r, t): the station of r's type with the smallest score (A-31 option 2 b / 2 a).

        Contract
            responder: r (type and capabilities); ctx: the context at t. Returns a station
            node of S(type(r)). Raises ValueError if m_r(h) is needed and the hour had no
            training incident (impossible for a model whose hourly mean is positive).
        Invariants
            --forecast-skill-weight none -> option 2 a always. Deterministic.
        References: SPEC_A2 §6.7, §10.11; A-31
        """
        candidates = self.by_type[responder.type]
        weights = None
        if self.skill_weight == "share":
            fallback = self._hour_share[responder.id][ctx.hour]
            needs_fallback = any(not s for s in ctx.zone_skills)
            if needs_fallback and math.isnan(fallback):
                raise ValueError(f"m_r(h) undefined for {responder.id} in hour {ctx.hour}")
            weights = skill_weights(ctx.zone_skills, responder.capabilities, fallback)
        station, _ = choose_station(ctx.p_hat, weights, candidates, self.prep.stations, self.tt)
        return station


def station_policy(chooser: StationChooser, known_before: Callable[[float], Sequence[Incident]]
                   ) -> StationPolicy:
    """The simulator's forecast after-job policy: afterjob.StationPolicy over s*(r, t).

    Contract
        chooser: the StationChooser (travel times from RouteCache.travel_time);
        known_before(t): the released incidents with timestamp < t (ReleaseLog.before).
        Returns StationPolicy whose target_fn(rid, t) = s*(r, t). The context of the last t is
        reused while no new incident has been released (same inputs, same result).
    Invariants
        Called at service ends F (the destination) and at planning times (p.move_target,
        OQ-38); both see only incidents with timestamp < t.
    References: SPEC_A2 §3.4, §6.7; A-31, OQ-38
    """
    cache: dict[str, object] = {"key": None, "ctx": None}

    def target_fn(rid: str, t: float) -> NodeId:
        known = known_before(t)
        key = (t, len(known))
        if cache["key"] != key:
            cache["key"], cache["ctx"] = key, chooser.context(t, known)
        return chooser.choose(chooser.responders[rid], cache["ctx"])   # type: ignore[arg-type]

    return StationPolicy(target_fn)


def validator_policy(chooser: StationChooser) -> Callable[[Responder, float, NodeId, Sequence[Incident]], NodeId]:
    """The injected after-job policy of the validator (SPEC_A2 §7.1 item 3).

    Contract
        chooser: a StationChooser built with the validator's Dijkstra travel times. Returns
        policy(responder, F, location, incidents with timestamp < F) -> s*(r, F).
    Invariants
        Same forecaster and model files as the planner (limitation L6).
    References: SPEC_A2 §7.1, §7.4 (L6); A-31, D-01
    """
    cache: dict[str, object] = {"key": None, "ctx": None}

    def policy(responder: Responder, finish: float, location: NodeId, known: Sequence[Incident]) -> NodeId:
        key = (finish, len(known))
        if cache["key"] != key:
            cache["key"], cache["ctx"] = key, chooser.context(finish, known)
        return chooser.choose(responder, cache["ctx"])   # type: ignore[arg-type]

    return policy


class ReleaseLog:
    """Wraps an incident source and keeps every released incident (append-only)."""

    def __init__(self, inner: object) -> None:
        self.inner = inner
        self.rows: list[Incident] = []
        self._last_key: tuple[float, int] | None = None
        self._last: list[Incident] = []

    def release_until(self, t: float) -> list[Incident]:
        """Release from the wrapped source and remember the result.

        Contract
            As IncidentSource.release_until; returns the inner result unchanged.
        Invariants
            rows holds every incident released so far, in release order.
        References: SPEC_A2 §2.4, §3.4
        """
        out = self.inner.release_until(t)          # type: ignore[attr-defined]
        self.rows.extend(out)
        return out

    def before(self, t: float) -> list[Incident]:
        """Released incidents with timestamp < t.

        Contract
            t: time in s. Returns a new list. Never raises.
        Invariants
            Half-open: an incident at exactly t is excluded (SPEC_A2 §0.3). Repeated calls
            with the same t and no new release return equal lists.
        References: SPEC_A2 §0.3, §6.7
        """
        key = (t, len(self.rows))
        if self._last_key != key:
            self._last_key, self._last = key, [i for i in self.rows if i.timestamp < t]
        return list(self._last)

    def __getattr__(self, name: str) -> object:    # next_timestamp_after of a CSV source only
        if name.startswith("_") or name == "inner":
            raise AttributeError(name)
        return getattr(self.inner, name)


# ------------------------------------------------------------------ model files

def model_digest(directory: Path) -> tuple[str, dict[str, str]]:
    """SHA-256 of the 6 model files the loader reads, per file and combined.

    Contract
        directory: the model folder. Returns (combined hex digest, {file name: hex digest}).
        The combined digest is the SHA-256 of the lines "<hex>  <name>\\n" in the order of
        MODEL_FILES. Raises OSError if a file is missing.
    Invariants
        Equal files give equal digests; provenance.json is not included.
    References: SPEC_A2 §6.8, §8.2
    """
    per = {name: hashlib.sha256((Path(directory) / name).read_bytes()).hexdigest() for name in MODEL_FILES}
    combined = hashlib.sha256("".join(f"{per[n]}  {n}\n" for n in MODEL_FILES).encode("utf-8")).hexdigest()
    return combined, per


@dataclass(frozen=True)
class ForecastSetup:
    """A loaded model ready for one run."""
    forecaster: Forecaster
    prep: Preprocessing
    model_config: ModelConfig
    digest: str


def load_forecast(cfg: Config, s: Scenario) -> ForecastSetup:
    """Load the frozen model of cfg.model_dir and build the forecaster of cfg.forecaster.

    Contract
        cfg: after_job "forecast", model_dir, forecaster, feature_window, forecast_horizon,
        servable_window, day_end; s: the city. Returns a ForecastSetup. Raises
        InputError("I027") if the model files are missing or do not match the city / config;
        ValueError if cfg.model_dir is None.
    Invariants
        The MLP weights are loaded for every variant (the hourly mean, κ and the zone map come
        from the same files); only the mlp variant uses them.
    References: SPEC_A2 §6.7, §6.8, §8.4; A-26, A-34
    """
    if cfg.model_dir is None:
        raise ValueError("--after-job forecast needs --model")
    stations = stations_of(s.responders.values())
    K = len(stations)
    params, prep, mc = load_model(Path(cfg.model_dir), nodes=s.nodes.keys(), stations=stations,
                                  d=feature_dim(K, cfg.day_end), K=K, W=cfg.feature_window,
                                  H=cfg.day_end, servable_window=cfg.servable_window,
                                  horizon=cfg.forecast_horizon)
    fc = Forecaster(cfg.forecaster, prep, params, cfg.feature_window)
    return ForecastSetup(fc, prep, mc, model_digest(Path(cfg.model_dir))[0])


def chooser_for(setup: ForecastSetup, s: Scenario, travel: TravelFn, skill_weight: str) -> StationChooser:
    """A StationChooser of a loaded model with travel times from ``travel``.

    Contract
        setup: the loaded model; s: the city (responders); travel: RouteCache.travel_time
        (simulator) or the validator's Dijkstra; skill_weight: "share" or "none". Returns the
        chooser. Never raises for a model that load_forecast accepted.
    Invariants
        T(σ, σ') is computed once here for the K × K station pairs.
    References: SPEC_A2 §6.7, §7.1; A-31
    """
    tt = station_travel_times(setup.prep.stations, travel)
    return StationChooser(setup.forecaster, s.responders, tt, skill_weight)


__all__ = ["FORECASTERS", "SKILL_WEIGHTS", "FutureKnowledgeError", "Forecaster", "skill_share",
           "hour_share", "skill_weights", "choose_station", "station_travel_times", "ChoiceContext",
           "StationChooser", "station_policy", "validator_policy", "ReleaseLog", "model_digest",
           "ForecastSetup", "load_forecast", "chooser_for"]

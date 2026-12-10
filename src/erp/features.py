"""Features, target, offline dataset, hourly mean and persistence (SPEC_A2 §6.3, §6.4, §6.10).

Every input is built from released and public data only: the feature window of time t is
``[max(0, t − W), t)`` and uses incidents with ``timestamp < t`` (half-open, SPEC_A2 §0.3), so an
incident with timestamp exactly t belongs to the target, never to the features. Targets come from
the later rows of a historical training day ([P-README]); they are built only offline. No seed,
split name, day index or folder name enters an array (A-30 b).

Feature vector (OQ-41, d = 2K + 2 + n_hours = 32 for K = 9 zones and a 12-hour day):
x¹ recent zone shares (K), x² recent volume / c̄_W (1), x³ hourly mean m_z(h(t)) (K),
x⁴ one-hot clock hour (n_hours), x⁵ second-half-of-the-hour flag (1).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Mapping, Sequence

import numpy as np

from erp.mlp import Preprocessing
from erp.model import Incident, NodeId

HOUR = 3_600.0      # s, length of a clock hour (§6.4)


def n_hours(day_end: float) -> int:
    """Number of clock hours of a day: ceil(H / 3600).

    Contract
        day_end: H in s, > 0. Returns an int >= 1.
    Invariants
        n_hours(43200) == 12.
    References: SPEC_A2 §6.4, §6.10
    """
    return max(1, int(math.ceil(day_end / HOUR)))


def clock_hour(t: float, day_end: float) -> int:
    """h(t) = min(⌊t / 3600⌋, n_hours − 1), the clock hour of t.

    Contract
        t: time in s, >= 0; day_end: H in s. Returns an int in 0 … n_hours(H) − 1.
    Invariants
        H = 43200: h(0) = 0, h(3599.9) = 0, h(3600) = 1, h(43199) = 11, h(43200) = 11.
    References: SPEC_A2 §6.4
    """
    return min(int(math.floor(t / HOUR)), n_hours(day_end) - 1)


def feature_blocks(K: int, day_end: float) -> tuple[tuple[str, int], ...]:
    """The feature blocks of §6.4 in order, with their dimensions.

    Contract
        K: number of zones; day_end: H in s. Returns ((name, dim), …) for x¹ … x⁵.
    Invariants
        K = 9, H = 43200: dimensions (9, 1, 9, 12, 1), total d = 32.
    References: SPEC_A2 §6.4; OQ-41
    """
    return (("recent_zone_shares", K), ("recent_volume", 1), ("hourly_mean", K),
            ("clock_hour", n_hours(day_end)), ("half_hour", 1))


def feature_dim(K: int, day_end: float) -> int:
    """d = sum of the block dimensions of feature_blocks.

    Contract
        K, day_end as feature_blocks. Returns d.
    Invariants
        feature_dim(9, 43200) == 32.
    References: SPEC_A2 §6.4; OQ-41
    """
    return sum(k for _, k in feature_blocks(K, day_end))


@dataclass(frozen=True)
class IncidentIndex:
    """Zoned incidents of one day (or of the released incidents), sorted by timestamp."""
    stamps: np.ndarray        # float64, sorted timestamps of the incidents that have a zone
    zones: np.ndarray         # int64, zone of each of them
    n_unzoned: int            # incidents at nodes without a zone (left out and counted, §6.2)


def index_incidents(incidents: Iterable[Incident], zone_of_node: Mapping[NodeId, int]) -> IncidentIndex:
    """Sort incidents by timestamp and attach their zones.

    Contract
        incidents: any incidents; zone_of_node: the zone map. Returns an IncidentIndex.
        Never raises.
    Invariants
        Incidents whose location has no zone are counted in n_unzoned and left out (§6.2).
        Equal timestamps keep a stable order (the order does not change any count).
    Complexity: O(n log n)
    References: SPEC_A2 §6.2, §6.3
    """
    pairs = []
    unzoned = 0
    for inc in incidents:
        z = zone_of_node.get(inc.location)
        if z is None:
            unzoned += 1
        else:
            pairs.append((inc.timestamp, z))
    pairs.sort(key=lambda p: p[0])
    stamps = np.array([p[0] for p in pairs], dtype=np.float64)
    zones = np.array([p[1] for p in pairs], dtype=np.int64)
    return IncidentIndex(stamps, zones, unzoned)


def zone_counts(idx: IncidentIndex, a: float, b: float, K: int) -> np.ndarray:
    """c_z[a, b) for every zone z: the number of indexed incidents with a ≤ timestamp < b.

    Contract
        idx: an IncidentIndex; a, b: window bounds in s (a > b gives zeros); K: zones.
        Returns a float64 array of length K.
    Invariants
        Half-open window: an incident at exactly b is not counted, one at exactly a is.
    Complexity: O(log n + window size + K)
    References: SPEC_A2 §6.3, §6.4
    """
    lo = int(np.searchsorted(idx.stamps, a, side="left"))
    hi = int(np.searchsorted(idx.stamps, b, side="left"))
    if hi <= lo:
        return np.zeros(K, dtype=np.float64)
    return np.bincount(idx.zones[lo:hi], minlength=K)[:K].astype(np.float64)


def features_from_index(t: float, idx: IncidentIndex, prep: Preprocessing, W: float) -> np.ndarray:
    """Feature vector x(t) (§6.4) from an index; only incidents with timestamp < t are used.

    Contract
        t: time in s, >= 0; idx: indexed incidents (may hold later ones: they are not read);
        prep: frozen preprocessing (K = len(prep.stations), hourly_mean, count_scale, day_end);
        W: feature window in s. Returns a float64 vector of dimension feature_dim(K, H).
        Raises ValueError if count_scale <= 0.
    Invariants
        Window [max(0, t − W), t): cut at 0 for t < W and not renormalised. x¹ = c / max(1, N),
        x² = N / c̄_W, x³ = m(h(t)), x⁴ = one-hot h(t), x⁵ = 1[(t mod 3600) >= 1800].
    Complexity: O(log n + window size + d)
    References: SPEC_A2 §6.4; A-34, A-35, OQ-41
    """
    K = len(prep.stations)
    if not prep.count_scale > 0:
        raise ValueError(f"count_scale must be > 0, got {prep.count_scale}")
    c = zone_counts(idx, max(0.0, t - W), t, K)
    n = float(c.sum())
    h = clock_hour(t, prep.day_end)
    onehot = np.zeros(n_hours(prep.day_end), dtype=np.float64)
    onehot[h] = 1.0
    half = 1.0 if math.fmod(t, HOUR) >= HOUR / 2 else 0.0
    return np.concatenate([c / max(1.0, n), [n / prep.count_scale],
                           np.asarray(prep.hourly_mean[h], dtype=np.float64), onehot, [half]])


def feature_vector(t: float, incidents: Iterable[Incident], prep: Preprocessing, W: float) -> np.ndarray:
    """Feature vector x(t) of §6.4 built from incidents with timestamp < t only.

    Contract
        t: time in s; incidents: released incidents (later ones may be passed: they are
        ignored, so the full day and the rows with timestamp < t give the same vector);
        prep: frozen preprocessing; W: feature window in s. Returns a float64 vector of
        dimension d = 32 for the city.
    Invariants
        An incident with timestamp = t is not in x(t). On a hand day with 3 incidents in zone 0
        and 1 in zone 2 inside the window: x¹ = (0.75, 0, 0.25, 0, …), x² = 4 / c̄_W (L-DYN3,
        SPEC_A2 §10.11).
    Complexity: O(n log n)
    References: SPEC_A2 §6.4, §10.11, §10.12 (L-DYN3); A-30, OQ-41
    """
    return features_from_index(t, index_incidents(incidents, prep.zone_of_node), prep, W)


def target_from_index(t: float, idx: IncidentIndex, K: int, horizon: float,
                      day_end: float) -> tuple[np.ndarray | None, int]:
    """Target y(t) = c[t, t_end) / N[t, t_end), t_end = min(t + horizon, H) (§6.3).

    Contract
        t: grid time in s; idx: the incidents of the whole historical day (offline only);
        K: zones; horizon: 1800 s; day_end: H. Returns (y, N): y is None when N = 0 (the
        sample is skipped and counted by the caller).
    Invariants
        T-29: incidents at 42 500, 42 600, 43 199 -> target(42 600) counts 42 600 and 43 199
        (window [42 600, 43 200)): N = 2. Σ y = 1 when N > 0; no NaN.
    Complexity: O(log n + window size + K)
    References: SPEC_A2 §6.3, §10.9 (T-29); A-33
    """
    c = zone_counts(idx, t, min(t + horizon, day_end), K)
    n = int(c.sum())
    if n == 0:
        return None, 0
    return c / n, n


def target(t: float, incidents: Iterable[Incident], zone_of_node: Mapping[NodeId, int], K: int,
           horizon: float, day_end: float) -> tuple[np.ndarray | None, int]:
    """Target y(t) of §6.3 from the incidents of a historical day (offline only).

    Contract
        As target_from_index, with the incidents indexed by zone_of_node.
    Invariants
        Uses the later rows of the same historical day ([P-README]); never called by the
        simulator.
    References: SPEC_A2 §6.3, §2.5; A-33
    """
    return target_from_index(t, index_incidents(incidents, zone_of_node), K, horizon, day_end)


def grid_times(grid: float, day_end: float, t_min: float = 0.0) -> list[float]:
    """Sample grid t = 0, grid, 2·grid, … < H, keeping t >= t_min.

    Contract
        grid: step in s (> 0); day_end: H; t_min: first time kept. Returns the times as floats.
    Invariants
        grid 180, H 43200: 240 times 0 … 43 020; with t_min = 1800: 230 times.
    References: SPEC_A2 §6.3; A-33, A-34
    """
    n = int(math.ceil(day_end / grid))
    return [k * grid for k in range(n) if k * grid < day_end and k * grid >= t_min]


@dataclass(frozen=True)
class Dataset:
    """Samples of build_dataset: no day, seed or folder identifier is stored."""
    X: np.ndarray             # (n, d)
    Y: np.ndarray             # (n, K)
    times: np.ndarray         # (n,) grid time of each sample, s (for per-hour reports)
    n_skipped: int            # samples with N[t, t_end) = 0
    n_unzoned: int            # incidents without a zone


def build_dataset(days: Sequence[Iterable[Incident]], prep: Preprocessing, W: float,
                  horizon: float, grid: float, t_min: float = 0.0) -> Dataset:
    """One sample (x(t), y(t)) per (historical day, grid t), zero-target samples skipped (§6.6).

    Contract
        days: the incidents of each historical day (whole days); prep: frozen preprocessing;
        W, horizon, grid: s; t_min: 0 for the training set (A-34 ii), W for validation and
        evaluation sets. Returns a Dataset; samples are in day order, then time order.
    Invariants
        Features use only incidents with timestamp < t (as features_from_index); targets use
        the same day's incidents in [t, t_end). A day with incidents in every window gives 240
        training samples (t_min = 0) or 230 evaluation samples (t_min = 1800) for H = 43200.
    Complexity: O(#days · #grid · (log n + d))
    References: SPEC_A2 §6.3, §6.6 step 3, §10.9 (T-28); A-33, A-34
    """
    K = len(prep.stations)
    d = feature_dim(K, prep.day_end)
    xs: list[np.ndarray] = []
    ys: list[np.ndarray] = []
    ts: list[float] = []
    skipped = 0
    unzoned = 0
    for incs in days:
        idx = index_incidents(incs, prep.zone_of_node)
        unzoned += idx.n_unzoned
        for t in grid_times(grid, prep.day_end, t_min):
            y, _ = target_from_index(t, idx, K, horizon, prep.day_end)
            if y is None:
                skipped += 1
                continue
            xs.append(features_from_index(t, idx, prep, W))
            ys.append(y)
            ts.append(t)
    X = np.array(xs, dtype=np.float64).reshape(len(xs), d)
    Y = np.array(ys, dtype=np.float64).reshape(len(ys), K)
    return Dataset(X, Y, np.array(ts, dtype=np.float64), skipped, unzoned)


def hourly_mean(days: Sequence[Iterable[Incident]], zone_of_node: Mapping[NodeId, int], K: int,
                day_end: float) -> np.ndarray:
    """m_z(h) = c_z over the incidents of clock hour h / their number (§6.10, A-34).

    Contract
        days: training days only; zone_of_node: zone map; K: zones; day_end: H. Returns an
        (n_hours, K) float64 array whose rows sum to 1. Raises ValueError if some clock hour
        has no zoned incident.
    Invariants
        h = clock_hour(timestamp); incidents without a zone are left out (§6.2). The training
        script stops if an entry is 0 (§6.10).
    Complexity: O(total incidents)
    References: SPEC_A2 §6.10, §6.6 step 2; A-34
    """
    counts = np.zeros((n_hours(day_end), K), dtype=np.float64)
    for incs in days:
        for inc in incs:
            z = zone_of_node.get(inc.location)
            if z is not None:
                counts[clock_hour(inc.timestamp, day_end), z] += 1.0
    totals = counts.sum(axis=1)
    if np.any(totals == 0):
        raise ValueError(f"clock hours without incidents: {np.flatnonzero(totals == 0).tolist()}")
    return counts / totals[:, None]


def window_count_mean(days: Sequence[Iterable[Incident]], zone_of_node: Mapping[NodeId, int], K: int,
                      W: float, horizon: float, grid: float, day_end: float) -> float:
    """c̄_W: mean of N[t − W, t) over the training grid samples with t >= W (§6.4 x²).

    Contract
        days: training days only; zone_of_node, K, W, horizon, grid, day_end as build_dataset.
        Returns the mean as a float. Raises ValueError if there is no such sample or the mean
        is 0.
    Invariants
        The samples are those of the training set (build_dataset rule): grid t >= W with a
        non-zero target N[t, t_end) (§6.3 skip rule).
    Complexity: O(#days · #grid · log n)
    References: SPEC_A2 §6.4, §6.6 step 2; A-35, OQ-41
    """
    total = 0.0
    n = 0
    for incs in days:
        idx = index_incidents(incs, zone_of_node)
        for t in grid_times(grid, day_end, W):
            if zone_counts(idx, t, min(t + horizon, day_end), K).sum() == 0:
                continue
            total += float(zone_counts(idx, t - W, t, K).sum())
            n += 1
    if n == 0 or total <= 0:
        raise ValueError("c̄_W undefined: no training sample with t >= W and recent incidents")
    return total / n


def combo_key(skills: Iterable[str]) -> str:
    """Key of a skill combination in combo_counts: the skills sorted and joined by ";".

    Contract
        skills: the required skills of an incident. Returns e.g. "Evacuation;Traffic control".
    Invariants
        The order of the skills does not matter (§2.2).
    References: SPEC_A2 §6.6 step 2, §6.8
    """
    return ";".join(sorted(skills))


def combo_counts(days: Sequence[Iterable[Incident]], day_end: float) -> dict[int, dict[str, int]]:
    """Per clock hour, the number of training incidents of each skill combination (§6.6, §6.7).

    Contract
        days: training days only; day_end: H. Returns {h: {combo_key: count}} with every clock
        hour 0 … n_hours − 1 present (possibly empty) and keys sorted.
    Invariants
        Used to compute m_r(h) = mean share of the incidents of hour h that r can serve, from
        cap(r) at run time (T-27). All incidents count, also those without a zone.
    Complexity: O(total incidents)
    References: SPEC_A2 §6.6 step 2, §6.7, §6.8; A-31
    """
    out: dict[int, dict[str, int]] = {h: {} for h in range(n_hours(day_end))}
    for incs in days:
        for inc in incs:
            h = clock_hour(inc.timestamp, day_end)
            key = combo_key(inc.skills)
            out[h][key] = out[h].get(key, 0) + 1
    return {h: dict(sorted(c.items())) for h, c in out.items()}


def persistence_from_index(t: float, idx: IncidentIndex, prep: Preprocessing, W: float,
                           kappa: float | None = None) -> np.ndarray:
    """Persistence forecast q_z(t) = (c_z[t − W, t) + κ m_z(h(t))) / (N[t − W, t) + κ) (OQ-43).

    Contract
        t, idx, prep, W as features_from_index; kappa: κ > 0 (None = prep.kappa). Returns a
        float64 vector of length K that sums to 1. Raises ValueError for κ <= 0.
    Invariants
        Uses only incidents with timestamp < t. With no recent incidents q = m(h(t)) up to
        rounding; every entry is > 0 when every m_z(h) > 0, so its CE is finite.
    Complexity: O(log n + window size + K)
    References: SPEC_A2 §6.10; A-35, OQ-43
    """
    k = prep.kappa if kappa is None else kappa
    if not k > 0:
        raise ValueError(f"kappa must be > 0, got {k}")
    K = len(prep.stations)
    c = zone_counts(idx, max(0.0, t - W), t, K)
    m = np.asarray(prep.hourly_mean[clock_hour(t, prep.day_end)], dtype=np.float64)
    return (c + k * m) / (float(c.sum()) + k)


def forecast_ce(y: np.ndarray, q: np.ndarray) -> float:
    """CE(y, q) = −Σ_z y_z ln q_z in nats, with 0 · ln 0 := 0 (§6.10).

    Contract
        y: target distribution; q: forecast distribution (same length). Returns a float;
        inf if some y_z > 0 has q_z = 0.
    Invariants
        CE((0.5, 0.5, 0), (0.25, 0.5, 0.25)) = 1.039721 (SPEC_A2 §10.11).
    Complexity: O(K)
    References: SPEC_A2 §6.10, §9.3 item 5, §10.11; A-29
    """
    y = np.asarray(y, dtype=np.float64)
    q = np.asarray(q, dtype=np.float64)
    pos = y > 0
    with np.errstate(divide="ignore"):
        return float(-np.sum(y[pos] * np.log(q[pos])))


__all__ = ["HOUR", "n_hours", "clock_hour", "feature_blocks", "feature_dim", "IncidentIndex",
           "index_incidents", "zone_counts", "features_from_index", "feature_vector",
           "target_from_index", "target", "grid_times", "Dataset", "build_dataset", "hourly_mean",
           "window_count_mean", "combo_key", "combo_counts", "persistence_from_index", "forecast_ce"]

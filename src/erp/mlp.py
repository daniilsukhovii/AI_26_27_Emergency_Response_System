"""Numpy MLP for the zone forecast (SPEC_A2 §6.5, §6.8, §6.9; A-26, OQ-42).

The five learning kernels (softmax, cross_entropy, forward, backward, sgd_step) are written by the
student (``# STUDENT:``). The rest is infrastructure: parameter initialisation, the training loop
with early stopping on the validation cross-entropy, prediction, and the save / load format of the
frozen model directory (§6.8, check I027).

Row-vector convention: X is B × d, W1 is d × n_h, W2 is n_h × K; every quantity is dimensionless
and the loss is in nats. ``provenance.json`` is written by the training script and never read here
(A-30 b).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Collection, Mapping, Sequence

import numpy as np

from erp.io_load import InputError

ACTIVATIONS = ("tanh", "relu")                        # OQ-42
WEIGHT_FILES = ("W1.npy", "b1.npy", "W2.npy", "b2.npy")
MODEL_FILES = WEIGHT_FILES + ("config.json", "preprocessing.json")   # the 6 files the loader reads
PROVENANCE_FILE = "provenance.json"                   # written, never read (A-30 b)
MODEL_FORMAT = 1


@dataclass(frozen=True)
class MLPParams:
    """Weights of the one-hidden-layer MLP (SPEC_A2 §6.5)."""
    W1: np.ndarray            # (d, n_h)
    b1: np.ndarray            # (n_h,)
    W2: np.ndarray            # (n_h, K)
    b2: np.ndarray            # (K,)
    activation: str           # "tanh" | "relu" (OQ-42)


@dataclass(frozen=True)
class ForwardCache:
    """Intermediate values of one forward pass (shapes of SPEC_A2 §6.5)."""
    X: np.ndarray             # (B, d)
    Z1: np.ndarray            # (B, n_h)
    H: np.ndarray             # (B, n_h)
    A: np.ndarray             # (B, K) logits
    P: np.ndarray             # (B, K) softmax(A)


@dataclass(frozen=True)
class Gradients:
    """Gradients of the mean cross-entropy, one array per parameter (shapes of MLPParams)."""
    W1: np.ndarray
    b1: np.ndarray
    W2: np.ndarray
    b2: np.ndarray


# ------------------------------------------------------------------ STUDENT kernels (§6.9)

# STUDENT:
def softmax(A: np.ndarray) -> np.ndarray:
    """Row-wise softmax of a batch of logits.

    Contract
        A: float array of logits, shape (B, K). Returns an array of the same shape with
        P_bk = exp(A_bk − max_k' A_bk') / Σ_k'' exp(A_bk'' − max_k' A_bk') (stable form,
        SPEC_A2 §6.5).
    Invariants
        Every row of the result is positive and sums to 1. Large logits do not overflow.
    Hints
        exp of a large logit overflows; the stable form subtracts the maximum of each row, not
        of the whole batch.
    Complexity: O(B · K) time and memory
    References: SPEC_A2 §6.5, §6.9; A-26
    """

    # Find the maximum value in each row
    m = np.max(A, axis=1, keepdims=True)
    # Subtract the maximum for numerical stability
    e = np.exp(A - m)
    # Calculate the sum of the exponents in each row
    s = np.sum(e, axis=1, keepdims=True)
    # Normalize each row
    return e/s


# STUDENT:
def cross_entropy(A: np.ndarray, Y: np.ndarray) -> float:
    """Mean cross-entropy in nats between softmax(A) and soft target rows Y.

    Contract
        A: logits, shape (B, K); Y: target distributions, shape (B, K), every row sums to 1.
        Returns the float L = −(1/B) Σ_b Σ_k Y_bk ln P_bk
        = (1/B) Σ_b (logsumexp(A_b) − Σ_k Y_bk A_bk), with
        logsumexp(a) = max a + ln Σ_k exp(a_k − max a) (SPEC_A2 §6.5).
    Invariants
        Computed from the logits (log-softmax), so L is finite even if an entry of softmax(A)
        underflows to 0. The mean is over the B rows; the loss is in nats.
    Hints
        The logarithm of an underflowed softmax entry is ln 0. The second form of L uses
        Σ_k Y_bk = 1.
    Complexity: O(B · K) time and memory
    References: SPEC_A2 §6.5, §6.9, §6.10; A-26
    """
    # Find the maximum value in each row
    m = np.max(A, axis=1, keepdims=True)

    # Calculating the Log-Sum-Exp
    lse = m + np.log(np.sum(np.exp(A - m), axis=1, keepdims=True))

    # Remove the extra dimension: (B, 1) -> (B,)
    lse = lse.squeeze(axis=1)

    # Calculate the dot product of Y and A for each row
    dot = np.sum(Y * A, axis=1)

    # Calculating the Average Cross-Entropy
    return float(np.mean(lse - dot))


# STUDENT:
def forward(params: MLPParams, X: np.ndarray) -> ForwardCache:
    """Forward pass of the MLP for a batch of feature rows.

    Contract
        params: weights and activation; X: features, shape (B, d). Returns a ForwardCache with
        Z1 = X W1 + b1 (b1 added to every row), H = φ(Z1), A = H W2 + b2 (logits) and
        P = softmax(A), plus X itself: every intermediate value that backward needs
        (SPEC_A2 §6.5). φ is tanh (φ(z) = tanh z) or ReLU (φ(z) = max(0, z)) by
        params.activation.
    Invariants
        Shapes: Z1 and H are (B, n_h), A and P are (B, K); every row of P sums to 1.
    Hints
        Row-vector convention: X is B × d and W1 is d × n_h; b1 is added to every row.
    Complexity: O(B · (d · n_h + n_h · K)) time, O(B · (n_h + K)) memory
    References: SPEC_A2 §6.5, §6.9; A-26, OQ-42
    """
    z1 = X @ params.W1 + params.b1

    activation = params.activation
    if activation == "tanh":
        h = np.tanh(z1)
    elif activation == "relu":
        h = np.maximum(0, z1)
    else:
        raise ValueError(f"Unknown activation function: {activation}")

    a = h @ params.W2 + params.b2

    p = softmax(a)
    return ForwardCache(X, z1, h, a, p)



# STUDENT:
def backward(params: MLPParams, cache: ForwardCache, Y: np.ndarray) -> Gradients:
    """Gradients of cross_entropy(cache.A, Y) with respect to W1, b1, W2 and b2.

    Contract
        params: the weights used for ``cache``; cache: the result of forward(params, X); Y:
        targets, shape (B, K), rows sum to 1. Returns Gradients with the shapes of the
        parameters (SPEC_A2 §6.5): G_A = (P − Y)/B, G_W2 = Hᵀ G_A, G_b2 = column sums of G_A,
        G_H = G_A W2ᵀ, G_Z1 = G_H ⊙ φ′(Z1), G_W1 = Xᵀ G_Z1, G_b1 = column sums of G_Z1, where
        φ′(z) = 1 − tanh² z for tanh and φ′(z) = 1[z > 0] for ReLU (φ′(0) := 0).
    Invariants
        G_W1, G_b1, G_W2, G_b2 have the shapes of W1, b1, W2, b2. The loss is a mean over the
        batch, so the factor 1/B enters through G_A.
    Hints
        ⊙ is the elementwise product. The bias gradients are column sums (over the batch
        axis). The 1/B factor belongs to G_A only.
    Complexity: O(B · (d · n_h + n_h · K)) time, O(d · n_h + n_h · K + B · n_h) memory
    References: SPEC_A2 §6.5, §6.9; A-26
    """
    # Number of examples in a batch
    b = cache.X.shape[0]

    # Gradient with logits
    # We only enter the multiplier 1/B here
    g_a = (cache.P - Y) / b

    # Second Layer
    g_w2 = cache.H.T @ g_a
    g_b2 = np.sum(g_a, axis=0)

    # Propagate the gradient back to the hidden layer
    g_h = g_a @ params.W2.T

    # Derivative of the activation function
    activation = params.activation

    if activation == "tanh":
        dphi = 1.0 - cache.H ** 2

    elif activation == "relu":
        dphi = (cache.Z1 > 0).astype(float)

    else:
        raise ValueError(f"Unknown activation function: {activation}")

    # Gradient to the first layer
    g_z1 = g_h * dphi

    # First Layer
    g_w1 = cache.X.T @ g_z1
    g_b1 = np.sum(g_z1, axis=0)


    return Gradients(
        W1=g_w1,
        b1=g_b1,
        W2=g_w2,
        b2=g_b2
    )

# STUDENT:
def sgd_step(params: MLPParams, grads: Gradients, lr: float) -> MLPParams:
    """One stochastic gradient descent update of every parameter.

    Contract
        params: current weights; grads: gradients with the same shapes; lr: learning rate
        η > 0. Returns new MLPParams with θ ← θ − lr · G_θ for θ ∈ {W1, b1, W2, b2} and the
        same activation (SPEC_A2 §6.5).
    Invariants
        Returns new arrays and leaves ``params`` unchanged.
    Hints
        An in-place update of the arrays of ``params`` would change the caller's weights.
    Complexity: O(d · n_h + n_h · K) time and memory
    References: SPEC_A2 §6.5, §6.9; A-26
    """

    w1_new = params.W1 - lr * grads.W1
    b1_new = params.b1 - lr * grads.b1
    w2_new = params.W2 - lr * grads.W2
    b2_new = params.b2 - lr * grads.b2
    return MLPParams(w1_new, b1_new, w2_new, b2_new, params.activation)


# ------------------------------------------------------------------ infrastructure (§6.9)

def init_params(d: int, n_h: int, K: int, activation: str, rng: np.random.Generator) -> MLPParams:
    """Initial weights W ~ N(0, 1/fan_in), biases 0 (SPEC_A2 §6.6 step 4, OQ-42).

    Contract
        d, n_h, K: layer sizes (>= 1); activation: "tanh" or "relu"; rng: the training
        Generator (PCG64(init_seed)). Returns MLPParams with float64 arrays W1 (d, n_h),
        b1 (n_h,), W2 (n_h, K), b2 (K,). Raises ValueError for a size < 1 or an unknown
        activation.
    Invariants
        W1 is drawn before W2, both with rng.normal(0, sqrt(1/fan_in)) where fan_in = d for W1
        and n_h for W2; the biases are zeros. The same rng state gives identical arrays.
    Complexity: O(d · n_h + n_h · K)
    References: SPEC_A2 §6.6, §6.9; OQ-42
    """
    if min(d, n_h, K) < 1:
        raise ValueError(f"layer sizes must be >= 1, got d={d}, n_h={n_h}, K={K}")
    if activation not in ACTIVATIONS:
        raise ValueError(f"activation must be one of {ACTIVATIONS}, got {activation!r}")
    W1 = rng.normal(0.0, math.sqrt(1.0 / d), size=(d, n_h)).astype(np.float64)
    W2 = rng.normal(0.0, math.sqrt(1.0 / n_h), size=(n_h, K)).astype(np.float64)
    return MLPParams(W1=W1, b1=np.zeros(n_h), W2=W2, b2=np.zeros(K), activation=activation)


@dataclass(frozen=True)
class EpochLog:
    """One line of the training log."""
    epoch: int                # 1-based
    train_ce: float           # mean cross-entropy on the whole training set after the epoch, nats
    validation_ce: float      # mean cross-entropy on the validation set after the epoch, nats


@dataclass(frozen=True)
class TrainLog:
    """Result of one training run (one (n_h, η) setting)."""
    epochs: tuple[EpochLog, ...]
    best_epoch: int           # 1-based epoch whose weights were kept
    best_validation_ce: float


def predict_proba(params: MLPParams, X: np.ndarray) -> np.ndarray:
    """Forecast distributions for feature rows: softmax(φ(X W1 + b1) W2 + b2).

    Contract
        params: weights; X: shape (B, d). Returns P, shape (B, K), from the STUDENT kernel
        ``forward``. Raises NotImplementedError until the kernels are written.
    Invariants
        Every row sums to 1 (softmax); the same params and X give bit-identical output.
    References: SPEC_A2 §6.5 (prediction), §6.7, §6.9
    """
    return forward(params, np.asarray(X, dtype=np.float64)).P


def train(params: MLPParams, X_tr: np.ndarray, Y_tr: np.ndarray, X_va: np.ndarray,
          Y_va: np.ndarray, lr: float, batch: int, epochs: int,
          rng: np.random.Generator) -> tuple[MLPParams, TrainLog]:
    """Minibatch SGD with early stopping on the validation cross-entropy (SPEC_A2 §6.6 step 4).

    Contract
        params: initial weights; X_tr, Y_tr: training features / targets (n × d, n × K);
        X_va, Y_va: validation set (m × d, m × K); lr: η > 0; batch: B >= 1; epochs: maximum
        number of epochs >= 1; rng: the training Generator, used for the per-epoch shuffle.
        Returns (weights of the epoch with the lowest validation cross-entropy, TrainLog).
        Raises ValueError for empty sets, mismatched shapes, lr <= 0, batch < 1 or
        epochs < 1; NotImplementedError until the STUDENT kernels exist.
    Invariants
        Every epoch visits the training rows once in the order rng.permutation(n), in
        minibatches of ``batch`` rows (the last one may be smaller); each minibatch does
        forward, backward and sgd_step. After each epoch the training and validation
        cross-entropies are logged. Ties in the validation cross-entropy keep the earlier
        epoch. Every epoch runs (no patience rule); the returned weights are those of the
        best epoch. The same inputs and rng state give bit-identical results.
    Hints
        sgd_step returns new arrays, so the kept weights are not changed by later steps.
    Complexity: O(epochs · n · (d · n_h + n_h · K)) time, O(n · K + d · n_h + n_h · K) memory
    References: SPEC_A2 §6.6, §6.9; OQ-42
    """
    X_tr = np.asarray(X_tr, dtype=np.float64)
    Y_tr = np.asarray(Y_tr, dtype=np.float64)
    X_va = np.asarray(X_va, dtype=np.float64)
    Y_va = np.asarray(Y_va, dtype=np.float64)
    if X_tr.ndim != 2 or Y_tr.ndim != 2 or X_tr.shape[0] != Y_tr.shape[0] or X_tr.shape[0] == 0:
        raise ValueError(f"bad training set shapes {X_tr.shape}, {Y_tr.shape}")
    if X_va.ndim != 2 or Y_va.ndim != 2 or X_va.shape[0] != Y_va.shape[0] or X_va.shape[0] == 0:
        raise ValueError(f"bad validation set shapes {X_va.shape}, {Y_va.shape}")
    if not (lr > 0 and math.isfinite(lr)):
        raise ValueError(f"lr must be finite and > 0, got {lr}")
    if batch < 1 or epochs < 1:
        raise ValueError(f"batch and epochs must be >= 1, got {batch}, {epochs}")
    n = X_tr.shape[0]
    best = params
    best_ce = math.inf
    best_epoch = 0
    log: list[EpochLog] = []
    for epoch in range(1, epochs + 1):
        order = rng.permutation(n)
        for start in range(0, n, batch):
            idx = order[start:start + batch]
            cache = forward(params, X_tr[idx])
            params = sgd_step(params, backward(params, cache, Y_tr[idx]), lr)
        tr_ce = float(cross_entropy(forward(params, X_tr).A, Y_tr))
        va_ce = float(cross_entropy(forward(params, X_va).A, Y_va))
        log.append(EpochLog(epoch, tr_ce, va_ce))
        if va_ce < best_ce:
            best, best_ce, best_epoch = params, va_ce, epoch
    return best, TrainLog(tuple(log), best_epoch, best_ce)


# ------------------------------------------------------------------ frozen model (§6.8)

@dataclass(frozen=True)
class Preprocessing:
    """Frozen preprocessing of the forecast (SPEC_A2 §6.8 preprocessing.json)."""
    stations: tuple[str, ...]                       # σ_z, natural id order (zone index z)
    zone_of_node: Mapping[str, int]                 # node id -> z (unreachable nodes absent)
    hourly_mean: np.ndarray                         # (n_hours, K): m_z(h), rows sum to 1
    count_scale: float                              # c̄_W
    combo_counts: Mapping[int, Mapping[str, int]]   # h -> {"a;b": n} (skills sorted, ";"-joined)
    kappa: float                                    # κ of the persistence forecast (OQ-43)
    day_end: float                                  # H, s
    servable_window: float                          # s (A-31)


@dataclass(frozen=True)
class ModelConfig:
    """Architecture and training settings of the frozen model (SPEC_A2 §6.8 config.json)."""
    d: int
    n_h: int
    K: int
    activation: str
    feature_blocks: tuple[tuple[str, int], ...]     # (block name, dimension) in feature order
    W: float                                        # feature window, s
    horizon: float                                  # forecast horizon, s
    grid: float                                     # sample grid, s
    lr: float
    batch: int
    epochs_max: int
    best_epoch: int
    init_seed: int
    selection: tuple[Mapping[str, Any], ...] = ()   # one entry per (n_h, η) tried
    validation_ce: float = math.nan
    format: int = MODEL_FORMAT


def _dump_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, indent=2) + "\n"


def preprocessing_to_json(prep: Preprocessing) -> dict[str, Any]:
    """The preprocessing.json object of SPEC_A2 §6.8.

    Contract
        prep: the frozen preprocessing. Returns a JSON-ready dict with the keys stations,
        zone_of_node, hourly_mean, count_scale, combo_counts, kappa, day_end, servable_window.
    Invariants
        combo_counts keys are the clock hours as strings ("0" … "11"); hourly_mean is a list of
        n_hours lists of K floats. preprocessing_from_json(preprocessing_to_json(p)) equals p
        bit for bit (Python float repr round-trips).
    References: SPEC_A2 §6.8; A-31, A-34, OQ-43
    """
    return {
        "stations": list(prep.stations),
        "zone_of_node": {n: int(z) for n, z in prep.zone_of_node.items()},
        "hourly_mean": [[float(v) for v in row] for row in np.asarray(prep.hourly_mean)],
        "count_scale": float(prep.count_scale),
        "combo_counts": {str(h): {k: int(v) for k, v in c.items()} for h, c in prep.combo_counts.items()},
        "kappa": float(prep.kappa),
        "day_end": float(prep.day_end),
        "servable_window": float(prep.servable_window),
    }


def preprocessing_from_json(obj: Mapping[str, Any]) -> Preprocessing:
    """Inverse of preprocessing_to_json.

    Contract
        obj: a parsed preprocessing.json. Returns a Preprocessing. Raises KeyError, TypeError
        or ValueError for a missing key or a value of the wrong type.
    Invariants
        hourly_mean becomes a float64 array; combo_counts keys become ints.
    References: SPEC_A2 §6.8
    """
    return Preprocessing(
        stations=tuple(str(x) for x in obj["stations"]),
        zone_of_node={str(n): int(z) for n, z in obj["zone_of_node"].items()},
        hourly_mean=np.asarray(obj["hourly_mean"], dtype=np.float64),
        count_scale=float(obj["count_scale"]),
        combo_counts={int(h): {str(k): int(v) for k, v in c.items()} for h, c in obj["combo_counts"].items()},
        kappa=float(obj["kappa"]),
        day_end=float(obj["day_end"]),
        servable_window=float(obj["servable_window"]),
    )


def model_config_to_json(mc: ModelConfig) -> dict[str, Any]:
    """The config.json object of SPEC_A2 §6.8.

    Contract
        mc: the model configuration. Returns a JSON-ready dict with the keys format, d, n_h, K,
        activation, feature_blocks, W, horizon, grid, lr, batch, epochs_max, best_epoch,
        init_seed, selection, validation_ce.
    Invariants
        feature_blocks is a list of [name, dim] pairs in feature order.
    References: SPEC_A2 §6.8; OQ-41, OQ-42
    """
    return {
        "format": int(mc.format), "d": int(mc.d), "n_h": int(mc.n_h), "K": int(mc.K),
        "activation": mc.activation,
        "feature_blocks": [[name, int(dim)] for name, dim in mc.feature_blocks],
        "W": float(mc.W), "horizon": float(mc.horizon), "grid": float(mc.grid),
        "lr": float(mc.lr), "batch": int(mc.batch), "epochs_max": int(mc.epochs_max),
        "best_epoch": int(mc.best_epoch), "init_seed": int(mc.init_seed),
        "selection": [dict(x) for x in mc.selection],
        "validation_ce": float(mc.validation_ce),
    }


def model_config_from_json(obj: Mapping[str, Any]) -> ModelConfig:
    """Inverse of model_config_to_json.

    Contract
        obj: a parsed config.json. Returns a ModelConfig. Raises KeyError, TypeError or
        ValueError for a missing key or a value of the wrong type.
    Invariants
        model_config_from_json(model_config_to_json(m)) == m.
    References: SPEC_A2 §6.8
    """
    return ModelConfig(
        d=int(obj["d"]), n_h=int(obj["n_h"]), K=int(obj["K"]), activation=str(obj["activation"]),
        feature_blocks=tuple((str(n), int(k)) for n, k in obj["feature_blocks"]),
        W=float(obj["W"]), horizon=float(obj["horizon"]), grid=float(obj["grid"]),
        lr=float(obj["lr"]), batch=int(obj["batch"]), epochs_max=int(obj["epochs_max"]),
        best_epoch=int(obj["best_epoch"]), init_seed=int(obj["init_seed"]),
        selection=tuple(dict(x) for x in obj["selection"]),
        validation_ce=float(obj["validation_ce"]), format=int(obj["format"]),
    )


def save_model(directory: Path, params: MLPParams, prep: Preprocessing, mc: ModelConfig,
               provenance: Mapping[str, Any] | None = None) -> list[Path]:
    """Write the frozen model directory (SPEC_A2 §6.8).

    Contract
        directory: created if missing; params, prep, mc: the model; provenance: written to
        provenance.json if given (never read by load_model, A-30 b). Returns the paths written,
        in the order of MODEL_FILES (+ provenance.json). Raises ValueError if the array shapes
        do not match mc (d, n_h, K) or params.activation != mc.activation; OSError propagates.
    Invariants
        The .npy files are float64, C order, written with numpy.save (deterministic bytes); the
        JSON files use sort_keys=True, indent=2 and a trailing newline. Saving the same model
        twice gives byte-identical files.
    References: SPEC_A2 §6.8, §10.13; A-29, A-30, T-27
    """
    _check_shapes(params, mc.d, mc.n_h, mc.K, ValueError)
    if params.activation != mc.activation:
        raise ValueError(f"activation {params.activation!r} != config {mc.activation!r}")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, arr in zip(WEIGHT_FILES, (params.W1, params.b1, params.W2, params.b2)):
        path = directory / name
        with path.open("wb") as fh:
            np.save(fh, np.ascontiguousarray(arr, dtype=np.float64), allow_pickle=False)
        written.append(path)
    for name, obj in (("config.json", model_config_to_json(mc)),
                      ("preprocessing.json", preprocessing_to_json(prep))):
        path = directory / name
        path.write_text(_dump_json(obj), encoding="utf-8")
        written.append(path)
    if provenance is not None:
        path = directory / PROVENANCE_FILE
        path.write_text(_dump_json(dict(provenance)), encoding="utf-8")
        written.append(path)
    return written


def _check_shapes(params: MLPParams, d: int, n_h: int, K: int, exc: type) -> None:
    want = {"W1": (d, n_h), "b1": (n_h,), "W2": (n_h, K), "b2": (K,)}
    for name, shape in want.items():
        arr = getattr(params, name)
        if tuple(np.shape(arr)) != shape:
            msg = f"{name} has shape {tuple(np.shape(arr))}, expected {shape}"
            raise InputError("I027", msg) if exc is InputError else exc(msg)


def load_model(directory: Path, *, nodes: Collection[str], stations: Sequence[str], d: int,
               K: int, W: float, H: float, servable_window: float, horizon: float
               ) -> tuple[MLPParams, Preprocessing, ModelConfig]:
    """Read and check the frozen model directory (SPEC_A2 §6.8, I027).

    Contract
        directory: the model folder; nodes: node ids of the city; stations: the station nodes
        of the city in natural id order; d, K: expected feature dimension and number of zones;
        W, H, servable_window, horizon: the run's feature window, day end, servable window and
        forecast horizon in s. Reads only the 6 files of MODEL_FILES (never provenance.json).
        Returns (MLPParams, Preprocessing, ModelConfig). Raises InputError("I027") if a file
        is missing or unreadable, or if the model does not match the city or the
        configuration.
    Invariants
        Checked: format 1; activation tanh / relu; array shapes (d, n_h), (n_h,), (n_h, K),
        (K,) with finite values; config d, K, W, horizon equal the expected values;
        preprocessing stations equal ``stations``; every key of zone_of_node is a city node and
        every zone index is in 0 … K − 1; hourly_mean has K columns; day_end equals H and
        servable_window equals the configured value. A loaded model gives bit-identical
        numbers (T-27).
    Hints
        Floats are compared exactly: the JSON values round-trip, and the configuration values
        are the same literals.
    Complexity: O(file sizes)
    References: SPEC_A2 §2.3 (I027), §6.8, §10.9 (T-27); A-30
    """
    directory = Path(directory)
    for name in MODEL_FILES:
        if not (directory / name).is_file():
            raise InputError("I027", f"model file {directory / name} is missing")
    try:
        arrays = [np.load(directory / name, allow_pickle=False) for name in WEIGHT_FILES]
        mc = model_config_from_json(json.loads((directory / "config.json").read_text(encoding="utf-8")))
        prep = preprocessing_from_json(json.loads((directory / "preprocessing.json").read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise InputError("I027", f"cannot read model in {directory}: {exc}") from None
    if mc.format != MODEL_FORMAT:
        raise InputError("I027", f"config.json format {mc.format}, expected {MODEL_FORMAT}")
    if mc.activation not in ACTIVATIONS:
        raise InputError("I027", f"unknown activation {mc.activation!r}")
    params = MLPParams(*(np.asarray(a, dtype=np.float64) for a in arrays), activation=mc.activation)
    _check_shapes(params, mc.d, mc.n_h, mc.K, InputError)
    if not all(np.all(np.isfinite(a)) for a in arrays):
        raise InputError("I027", "a weight array holds a non-finite value")
    checks = [("feature dimension d", mc.d, d), ("K", mc.K, K), ("W", mc.W, W),
              ("horizon", mc.horizon, horizon), ("day_end", prep.day_end, H),
              ("servable_window", prep.servable_window, servable_window),
              ("stations", list(prep.stations), list(stations)),
              ("number of stations", len(prep.stations), K)]
    for what, got, want in checks:
        if got != want:
            raise InputError("I027", f"model {what} = {got!r} does not match the city / config ({want!r})")
    node_set = set(nodes)
    unknown = sorted(n for n in prep.zone_of_node if n not in node_set)
    if unknown:
        raise InputError("I027", f"zone map names nodes that are not in the city: {unknown[:5]}")
    if any(not 0 <= z < K for z in prep.zone_of_node.values()):
        raise InputError("I027", "zone map holds a zone index outside 0 … K-1")
    hm = np.asarray(prep.hourly_mean)
    if hm.ndim != 2 or hm.shape[1] != K or not np.all(np.isfinite(hm)):
        raise InputError("I027", f"hourly_mean has shape {hm.shape}, expected (hours, {K})")
    return params, prep, mc


__all__ = ["MLPParams", "ForwardCache", "Gradients", "softmax", "cross_entropy", "forward",
           "backward", "sgd_step", "init_params", "train", "predict_proba", "EpochLog", "TrainLog",
           "Preprocessing", "ModelConfig", "save_model", "load_model", "MODEL_FILES",
           "WEIGHT_FILES", "PROVENANCE_FILE", "preprocessing_to_json", "preprocessing_from_json",
           "model_config_to_json", "model_config_from_json"]


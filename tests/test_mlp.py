"""Learning kernels and model files (SPEC_A2 §10.10, §6.8; kernels STUDENT).

The hand-computed values come from the table of SPEC_A2 §10.10 (computed independently of the
project code). Tests that call a STUDENT kernel fail with NotImplementedError until the kernels
are written; they are never weakened [C]. The save / load tests use only the infrastructure.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from erp import mlp
from erp.io_load import InputError
from erp.mlp import (
    MODEL_FILES, ModelConfig, MLPParams, Preprocessing, backward, cross_entropy, forward,
    init_params, load_model, save_model, sgd_step, softmax,
)

ABS = 1e-6           # SPEC_A2 §10: learning-kernel values abs = 1e-6
LR = 0.1


def fixture_params(activation: str) -> MLPParams:
    return MLPParams(W1=np.array([[0.1, -0.2], [0.3, 0.4]]), b1=np.array([0.0, 0.1]),
                     W2=np.array([[0.2, -0.1, 0.0], [0.5, 0.3, -0.4]]), b2=np.array([0.0, 0.0, 0.1]),
                     activation=activation)


X1 = np.array([[1.0, 2.0]])
Y1 = np.array([[0.2, 0.5, 0.3]])
X2 = np.array([[1.0, 2.0], [-1.0, 0.5]])
Y2 = np.array([[0.2, 0.5, 0.3], [1.0, 0.0, 0.0]])

# SPEC_A2 §10.10, one row per quantity: (tanh, ReLU)
TABLE = {
    "Z1": ([0.7, 0.7], [0.7, 0.7]),
    "H": ([0.604368, 0.604368], [0.7, 0.7]),
    "A": ([0.423057, 0.120874, -0.141747], [0.49, 0.14, -0.18]),
    "P": ([0.433337, 0.320324, 0.246340], [0.451183, 0.317943, 0.230874]),
    "L": (1.156773, 1.171883),
    "G_A": ([0.233337, -0.179676, -0.053660], [0.251183, -0.182057, -0.069126]),
    "G_W2_row": ([0.141021, -0.108591, -0.032431], [0.175828, -0.127440, -0.048388]),
    "G_Z1": ([0.041026, 0.053464], [0.068442, 0.098625]),
    "G_W1": ([[0.041026, 0.053464], [0.082053, 0.106928]], [[0.068442, 0.098625], [0.136884, 0.197249]]),
    "W1_after": ([[0.095897, -0.205346], [0.291795, 0.389307]], [[0.093156, -0.209862], [0.286312, 0.380275]]),
    "b1_after": ([-0.004103, 0.094654], [-0.006844, 0.090138]),
    "W2_after": ([[0.185898, -0.089141, 0.003243], [0.485898, 0.310859, -0.396757]],
                 [[0.182417, -0.087256, 0.004839], [0.482417, 0.312744, -0.395161]]),
    "b2_after": ([-0.023334, 0.017968, 0.105366], [-0.025118, 0.018206, 0.106913]),
    "L_after": (1.139398, 1.145550),
}
ACTS = ("tanh", "relu")


def expected(name: str, act: str):
    return np.array(TABLE[name][ACTS.index(act)])


# ------------------------------------------------------------------ hand-computed table (B = 1)

@pytest.mark.parametrize("act", ACTS)
def test_forward_hand_values(act):
    c = forward(fixture_params(act), X1)
    for name, arr in (("Z1", c.Z1), ("H", c.H), ("A", c.A), ("P", c.P)):
        assert arr.shape == (1, len(TABLE[name][0]))
        assert arr[0] == pytest.approx(expected(name, act), abs=ABS), name
    np.testing.assert_array_equal(c.X, X1)


@pytest.mark.parametrize("act", ACTS)
def test_loss_hand_value(act):
    c = forward(fixture_params(act), X1)
    assert cross_entropy(c.A, Y1) == pytest.approx(TABLE["L"][ACTS.index(act)], abs=ABS)


@pytest.mark.parametrize("act", ACTS)
def test_backward_hand_values(act):
    p = fixture_params(act)
    g = backward(p, forward(p, X1), Y1)
    assert g.W2.shape == (2, 3) and g.b2.shape == (3,) and g.W1.shape == (2, 2) and g.b1.shape == (2,)
    for row in g.W2:                                     # both rows equal (H has equal entries)
        assert row == pytest.approx(expected("G_W2_row", act), abs=ABS)
    assert g.b2 == pytest.approx(expected("G_A", act), abs=ABS)       # G_b2 = G_A for B = 1
    assert g.b1 == pytest.approx(expected("G_Z1", act), abs=ABS)      # G_b1 = G_Z1 for B = 1
    assert g.W1 == pytest.approx(expected("G_W1", act), abs=ABS)


@pytest.mark.parametrize("act", ACTS)
def test_sgd_step_hand_values_and_loss_decrease(act):
    p = fixture_params(act)
    q = sgd_step(p, backward(p, forward(p, X1), Y1), LR)
    assert q.activation == act
    assert q.W1 == pytest.approx(expected("W1_after", act), abs=ABS)
    assert q.b1 == pytest.approx(expected("b1_after", act), abs=ABS)
    assert q.W2 == pytest.approx(expected("W2_after", act), abs=ABS)
    assert q.b2 == pytest.approx(expected("b2_after", act), abs=ABS)
    l_after = cross_entropy(forward(q, X1).A, Y1)
    assert l_after == pytest.approx(TABLE["L_after"][ACTS.index(act)], abs=ABS)
    assert l_after < TABLE["L"][ACTS.index(act)]


# ------------------------------------------------------------------ batch of 2

@pytest.mark.parametrize("act, loss, g_b2, loss_after", [
    ("tanh", 1.059981, [-0.192494, 0.081563, 0.110931], 1.048679),
    ("relu", 1.061585, [-0.181287, 0.081114, 0.100173], 1.048327),
])
def test_batch_of_two(act, loss, g_b2, loss_after):
    p = fixture_params(act)
    c = forward(p, X2)
    assert cross_entropy(c.A, Y2) == pytest.approx(loss, abs=ABS)
    g = backward(p, c, Y2)
    assert g.b2 == pytest.approx(np.array(g_b2), abs=ABS)
    if act == "tanh":
        assert g.W1 == pytest.approx(np.array([[0.099289, 0.151200], [0.001639, -0.008770]]), abs=ABS)
    q = sgd_step(p, g, LR)
    assert cross_entropy(forward(q, X2).A, Y2) == pytest.approx(loss_after, abs=ABS)


# ------------------------------------------------------------------ softmax / cross-entropy cases

def test_softmax_large_logits_no_overflow():
    with np.errstate(over="raise", invalid="raise"):
        p = softmax(np.array([[1000.0, 1000.0, 999.0]]))
    assert p[0] == pytest.approx(np.array([0.422319, 0.422319, 0.155362]), abs=ABS)


def test_softmax_rows_sum_to_one():
    rng = np.random.default_rng(0)
    A = rng.normal(0.0, 30.0, size=(50, 9))
    P = softmax(A)
    assert P.shape == A.shape
    assert np.all(P > 0)
    assert np.all(np.abs(P.sum(axis=1) - 1.0) <= 1e-12)


def test_cross_entropy_one_hot_is_minus_log_p():
    rng = np.random.default_rng(1)
    A = rng.normal(size=(6, 9))
    labels = rng.integers(0, 9, size=6)
    Y = np.eye(9)[labels]
    P = softmax(A)
    assert cross_entropy(A, Y) == pytest.approx(float(np.mean(-np.log(P[np.arange(6), labels]))), abs=1e-12)


def test_cross_entropy_finite_when_softmax_underflows():
    A = np.array([[0.0, -1000.0, 0.0]])
    Y = np.array([[0.5, 0.0, 0.5]])
    v = cross_entropy(A, Y)
    assert math.isfinite(v)
    assert v == pytest.approx(math.log(2.0), abs=ABS)


# ------------------------------------------------------------------ finite differences

def _random_problem(act: str, seed: int):
    """Seeded random network d = 5, n_h = 4, K = 9, B = 7 (SPEC_A2 §10.10). For ReLU the inputs
    are redrawn until every pre-activation is at least 1e-3 away from the kink at 0."""
    rng = np.random.default_rng(seed)
    p = init_params(5, 4, 9, act, rng)
    p = MLPParams(p.W1, rng.normal(0.0, 0.1, size=4), p.W2, rng.normal(0.0, 0.1, size=9), act)
    while True:
        X = rng.normal(size=(7, 5))
        Z1 = X @ p.W1 + p.b1
        if act == "tanh" or np.min(np.abs(Z1)) > 1e-3:
            break
    Y = rng.dirichlet(np.ones(9), size=7)
    return p, X, Y


@pytest.mark.parametrize("act", ACTS)
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_backward_matches_central_finite_differences(act, seed):
    p, X, Y = _random_problem(act, seed)
    g = backward(p, forward(p, X), Y)
    eps = 1e-6
    for name in ("W1", "b1", "W2", "b2"):
        base = getattr(p, name)
        num = np.zeros_like(base)
        for idx in np.ndindex(base.shape):
            plus, minus = base.copy(), base.copy()
            plus[idx] += eps
            minus[idx] -= eps
            lp = cross_entropy(forward(_with(p, name, plus), X).A, Y)
            lm = cross_entropy(forward(_with(p, name, minus), X).A, Y)
            num[idx] = (lp - lm) / (2 * eps)
        ana = getattr(g, name)
        assert ana.shape == base.shape
        rel = np.linalg.norm(num - ana) / max(np.linalg.norm(num), np.linalg.norm(ana), 1e-12)
        assert rel < 1e-5, (name, rel)


def _with(p: MLPParams, name: str, arr: np.ndarray) -> MLPParams:
    d = {"W1": p.W1, "b1": p.b1, "W2": p.W2, "b2": p.b2}
    d[name] = arr
    return MLPParams(activation=p.activation, **d)


# ------------------------------------------------------------------ sgd_step and training

@pytest.mark.parametrize("act", ACTS)
def test_sgd_step_leaves_input_unchanged(act):
    p, X, Y = _random_problem(act, 3)
    copies = {n: getattr(p, n).copy() for n in ("W1", "b1", "W2", "b2")}
    g = backward(p, forward(p, X), Y)
    gcopies = {n: getattr(g, n).copy() for n in ("W1", "b1", "W2", "b2")}
    q = sgd_step(p, g, 0.05)
    for n, c in copies.items():
        np.testing.assert_array_equal(getattr(p, n), c)
        np.testing.assert_array_equal(getattr(g, n), gcopies[n])
        assert getattr(q, n) is not getattr(p, n)


@pytest.mark.parametrize("act", ACTS)
def test_200_sgd_steps_lower_the_loss(act):
    p, X, Y = _random_problem(act, 4)
    l0 = cross_entropy(forward(p, X).A, Y)
    for _ in range(200):
        p = sgd_step(p, backward(p, forward(p, X), Y), 0.1)
    assert cross_entropy(forward(p, X).A, Y) < l0


# ------------------------------------------------------------------ init (infra)

def test_init_params_shapes_and_determinism():
    a = init_params(32, 16, 9, "tanh", np.random.Generator(np.random.PCG64(0)))
    b = init_params(32, 16, 9, "tanh", np.random.Generator(np.random.PCG64(0)))
    assert a.W1.shape == (32, 16) and a.b1.shape == (16,) and a.W2.shape == (16, 9) and a.b2.shape == (9,)
    for n in ("W1", "b1", "W2", "b2"):
        np.testing.assert_array_equal(getattr(a, n), getattr(b, n))
    assert not a.b1.any() and not a.b2.any()
    assert a.W1.dtype == np.float64
    with pytest.raises(ValueError):
        init_params(2, 2, 3, "sigmoid", np.random.default_rng(0))


# ------------------------------------------------------------------ save / load (§6.8, I027)

STATIONS = ("F1", "F2", "H1")
NODES = ("F1", "F2", "H1", "N1", "N2")


def tiny_model(K: int = 3, d: int = 4, n_h: int = 2):
    rng = np.random.Generator(np.random.PCG64(7))
    params = init_params(d, n_h, K, "tanh", rng)
    params = MLPParams(params.W1, rng.normal(size=n_h), params.W2, rng.normal(size=K), "tanh")
    hm = rng.dirichlet(np.ones(K), size=12)
    prep = Preprocessing(stations=STATIONS[:K], zone_of_node={"F1": 0, "F2": 1, "H1": 2, "N1": 0, "N2": 2},
                         hourly_mean=hm, count_scale=17.123456789, combo_counts={0: {"Fire": 3, "Med;Rescue": 1}},
                         kappa=2.0, day_end=43_200.0, servable_window=3_600.0)
    mc = ModelConfig(d=d, n_h=n_h, K=K, activation="tanh", feature_blocks=(("a", 2), ("b", 2)),
                     W=1800.0, horizon=1800.0, grid=180.0, lr=0.03, batch=64, epochs_max=2, best_epoch=1,
                     init_seed=0, selection=({"n_h": n_h, "lr": 0.03, "validation_ce": 1.25},),
                     validation_ce=1.25)
    return params, prep, mc


def load_tiny(directory, **over):
    kw = dict(nodes=NODES, stations=STATIONS, d=4, K=3, W=1800.0, H=43_200.0, servable_window=3_600.0,
              horizon=1800.0)
    kw.update(over)
    return load_model(directory, **kw)


def test_save_load_round_trip_bit_identical(tmp_path):
    params, prep, mc = tiny_model()
    written = save_model(tmp_path / "m", params, prep, mc, provenance={"note": "x"})
    assert [w.name for w in written] == list(MODEL_FILES) + ["provenance.json"]
    p2, prep2, mc2 = load_tiny(tmp_path / "m")
    for n in ("W1", "b1", "W2", "b2"):
        np.testing.assert_array_equal(getattr(p2, n), getattr(params, n))
        assert getattr(p2, n).dtype == np.float64
    assert p2.activation == "tanh"
    assert mc2 == mc
    assert prep2.stations == prep.stations and dict(prep2.zone_of_node) == dict(prep.zone_of_node)
    np.testing.assert_array_equal(prep2.hourly_mean, prep.hourly_mean)
    assert prep2.count_scale == prep.count_scale and prep2.kappa == prep.kappa
    assert {h: dict(c) for h, c in prep2.combo_counts.items()} == {0: {"Fire": 3, "Med;Rescue": 1}}


def test_save_twice_gives_byte_identical_files(tmp_path):
    params, prep, mc = tiny_model()
    save_model(tmp_path / "a", params, prep, mc)
    save_model(tmp_path / "b", params, prep, mc)
    for name in MODEL_FILES:
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes(), name
    text = (tmp_path / "a" / "config.json").read_text()
    assert text.endswith("}\n") and '\n  "K": 3,' in text      # sort_keys, indent 2, trailing newline


def test_load_never_reads_provenance(tmp_path, monkeypatch):
    params, prep, mc = tiny_model()
    save_model(tmp_path / "m", params, prep, mc, provenance={"seed": 42})
    (tmp_path / "m" / "provenance.json").write_text("not json at all")
    load_tiny(tmp_path / "m")                                      # still loads
    (tmp_path / "m" / "provenance.json").unlink()
    load_tiny(tmp_path / "m")


@pytest.mark.parametrize("missing", MODEL_FILES)
def test_I027_missing_file(tmp_path, missing):
    params, prep, mc = tiny_model()
    save_model(tmp_path / "m", params, prep, mc)
    (tmp_path / "m" / missing).unlink()
    with pytest.raises(InputError) as e:
        load_tiny(tmp_path / "m")
    assert e.value.code == "I027"


@pytest.mark.parametrize("over", [dict(d=5), dict(K=4), dict(W=3600.0), dict(H=40_000.0),
                                  dict(stations=("F1", "F2", "H2")), dict(nodes=("F1", "F2", "H1", "N1")),
                                  dict(servable_window=1800.0), dict(horizon=900.0)])
def test_I027_mismatch_with_city_or_config(tmp_path, over):
    params, prep, mc = tiny_model()
    save_model(tmp_path / "m", params, prep, mc)
    with pytest.raises(InputError) as e:
        load_tiny(tmp_path / "m", **over)
    assert e.value.code == "I027"


def test_I027_corrupt_arrays(tmp_path):
    params, prep, mc = tiny_model()
    save_model(tmp_path / "m", params, prep, mc)
    with (tmp_path / "m" / "W2.npy").open("wb") as fh:
        np.save(fh, np.zeros((3, 3)))
    with pytest.raises(InputError) as e:
        load_tiny(tmp_path / "m")
    assert e.value.code == "I027"
    (tmp_path / "m" / "b1.npy").write_bytes(b"garbage")
    with pytest.raises(InputError):
        load_tiny(tmp_path / "m")


def test_save_rejects_inconsistent_model(tmp_path):
    params, prep, mc = tiny_model()
    with pytest.raises(ValueError):
        save_model(tmp_path / "m", params, prep, ModelConfig(**{**mc.__dict__, "d": 7}))


def test_kernel_names_exist():
    for name in ("softmax", "cross_entropy", "forward", "backward", "sgd_step", "init_params", "train",
                 "predict_proba", "save_model", "load_model"):
        assert callable(getattr(mlp, name))

"""Training and model selection of the zone forecast (SPEC_A2 §6.6, §6.8; A-26, OQ-42, OQ-43). Harness.

    python src/experiments/train_forecast.py --days data/generated/s42 --out data/models/forecast \
        --init-seed 0 --generator-command "python data/a2_package/incident_generator.py --seed 42 \
        --training 96 --validation 24 --output data/generated/s42"

1. ``splits.csv`` chooses the training and validation folders (I025, I026); it is never a model
   input (A-30 b).
2. The preprocessing is fitted on the training days only: zone map (§6.2), hourly mean m_z(h),
   c̄_W and the per-hour skill-combination counts. κ of the persistence forecast is chosen on the
   validation days from {0.5, 1, 2, 5, 10} (OQ-43).
3. Datasets: training = every grid t (A-34 ii); validation = grid t >= W. Zero-target samples are
   skipped and counted (A-33).
4. Grid n_h ∈ {16, 32, 64} × η ∈ {0.01, 0.03, 0.1}, tanh, B = 64, at most 60 epochs with early
   stopping on the validation cross-entropy; each setting starts from
   ``Generator(PCG64(init_seed))`` (initialisation, then the per-epoch shuffle). The setting with
   the lowest validation cross-entropy is kept; no retraining on training + validation (OQ-42).
5. Writes the model folder (§6.8), ``training_log.json`` and ``provenance.json`` (never read by the
   loader). Needs the STUDENT kernels of ``erp/mlp.py``.
"""
from __future__ import annotations

import argparse
import json
import math
import platform
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Sequence

import numpy as np

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from erp.config import Config  # noqa: E402
from erp.features import (  # noqa: E402
    build_dataset, combo_counts, feature_blocks, feature_dim, forecast_ce, grid_times, hourly_mean,
    index_incidents, persistence_from_index, target_from_index, window_count_mean,
)
from erp.io_load import InputError, load_scenario, load_static_inputs  # noqa: E402
from erp.mlp import (  # noqa: E402
    MLPParams, ModelConfig, Preprocessing, TrainLog, init_params, save_model, train,
)
from erp.model import Incident  # noqa: E402
from erp.zones import city_zone_map  # noqa: E402
from experiments.evaluate import select_days  # noqa: E402
from run import DEFAULT_CITY  # noqa: E402

HIDDEN = (16, 32, 64)                  # OQ-42
LEARNING_RATES = (0.01, 0.03, 0.1)     # OQ-42
KAPPAS = (0.5, 1.0, 2.0, 5.0, 10.0)    # OQ-43
BATCH = 64
EPOCHS = 60
GRID = 180.0                           # s, A-33
ACTIVATION = "tanh"
TRAINING_LOG = "training_log.json"


def _dump(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, indent=2) + "\n"


def fit_preprocessing(train_days: Sequence[Sequence[Incident]], city_dir: Path, cfg: Config,
                      grid: float = GRID) -> Preprocessing:
    """Preprocessing fitted on the training days only (SPEC_A2 §6.6 step 2), κ not yet chosen.

    Contract
        train_days: the incidents of each training day; city_dir: the fixed city; cfg: W,
        horizon, H, servable_window. Returns a Preprocessing with kappa = nan. Raises
        ValueError if some m_z(h) = 0 (the CE of the hourly mean would be infinite, §6.10).
    Invariants
        Zone map from city_zone_map (default Config network, A-27); m_z(h), c̄_W and the
        combination counts from the training days; no validation or evaluation day is read.
    References: SPEC_A2 §6.2, §6.4, §6.6, §6.10; A-27, A-31, A-34
    """
    stations, zm = city_zone_map(load_static_inputs(city_dir, cfg.day_end))
    K = len(stations)
    hm = hourly_mean(train_days, zm, K, cfg.day_end)
    if np.any(hm == 0):
        bad = [(int(h), int(z)) for h, z in zip(*np.nonzero(hm == 0))]
        raise ValueError(f"hourly mean m_z(h) = 0 for (h, z) in {bad[:10]}: the CE would be infinite (§6.10)")
    return Preprocessing(
        stations=stations, zone_of_node=zm, hourly_mean=hm,
        count_scale=window_count_mean(train_days, zm, K, cfg.feature_window, cfg.forecast_horizon, grid,
                                      cfg.day_end),
        combo_counts=combo_counts(train_days, cfg.day_end), kappa=math.nan, day_end=cfg.day_end,
        servable_window=cfg.servable_window)


def persistence_ce(days: Sequence[Sequence[Incident]], prep: Preprocessing, kappa: float, cfg: Config,
                   grid: float = GRID) -> tuple[float, int, int]:
    """Mean CE of the persistence forecast with κ over grid t >= W, zero targets skipped.

    Contract
        days: incidents per day; prep: preprocessing; kappa: κ > 0; cfg: W, horizon, H.
        Returns (mean CE in nats, samples used, samples skipped). Raises ValueError if no
        sample is left.
    Invariants
        Same samples as the forecast evaluation (§9.3 item 5, A-34).
    References: SPEC_A2 §6.10, §9.3; OQ-43
    """
    K = len(prep.stations)
    total, n, skipped = 0.0, 0, 0
    for incs in days:
        idx = index_incidents(incs, prep.zone_of_node)
        for t in grid_times(grid, cfg.day_end, cfg.feature_window):
            y, _ = target_from_index(t, idx, K, cfg.forecast_horizon, cfg.day_end)
            if y is None:
                skipped += 1
                continue
            total += forecast_ce(y, persistence_from_index(t, idx, prep, cfg.feature_window, kappa))
            n += 1
    if n == 0:
        raise ValueError("no validation sample with a non-zero target")
    return total / n, n, skipped


def select_kappa(val_days: Sequence[Sequence[Incident]], prep: Preprocessing, cfg: Config,
                 kappas: Sequence[float] = KAPPAS, grid: float = GRID) -> tuple[float, dict[float, float]]:
    """κ with the lowest mean validation CE of the persistence forecast (OQ-43).

    Contract
        val_days: validation days only; prep: preprocessing of the training days; cfg: W,
        horizon, H; kappas: candidates. Returns (κ, {κ: mean CE}). Ties keep the first κ in
        ``kappas``.
    Invariants
        κ is the only preprocessing value chosen on the validation days (§6.6 step 2).
    References: SPEC_A2 §6.6, §6.10; OQ-43
    """
    ces = {float(k): persistence_ce(val_days, prep, float(k), cfg, grid)[0] for k in kappas}
    best = min(ces, key=lambda k: (ces[k], list(ces).index(k)))
    return best, ces


@dataclass(frozen=True)
class GridResult:
    """Result of the (n_h, η) grid."""
    params: MLPParams
    n_h: int
    lr: float
    log: TrainLog
    selection: tuple[dict[str, Any], ...]
    logs: tuple[tuple[int, float, TrainLog], ...]


def train_grid(X_tr: np.ndarray, Y_tr: np.ndarray, X_va: np.ndarray, Y_va: np.ndarray, init_seed: int,
               hidden: Sequence[int] = HIDDEN, lrs: Sequence[float] = LEARNING_RATES, batch: int = BATCH,
               epochs: int = EPOCHS, activation: str = ACTIVATION, progress: bool = False) -> GridResult:
    """Train every (n_h, η) and keep the one with the lowest validation cross-entropy (OQ-42).

    Contract
        Training and validation arrays (n × d, n × K); init_seed: seed of the training
        Generator; hidden, lrs: the grid; batch, epochs, activation. Returns a GridResult.
        Raises NotImplementedError until the STUDENT kernels exist.
    Invariants
        Each setting uses a new Generator(PCG64(init_seed)): first init_params, then the
        shuffles of mlp.train, so its result does not depend on the grid order. Settings are
        tried n_h-major in the given order; ties in the validation CE keep the earlier one.
        Deterministic on the same machine and numpy version (§0.3).
    References: SPEC_A2 §6.6 step 4; OQ-42
    """
    d, K = X_tr.shape[1], Y_tr.shape[1]
    best: tuple[float, int, float, MLPParams, TrainLog] | None = None
    selection: list[dict[str, Any]] = []
    logs: list[tuple[int, float, TrainLog]] = []
    for n_h in hidden:
        for lr in lrs:
            rng = np.random.Generator(np.random.PCG64(init_seed))
            p0 = init_params(d, n_h, K, activation, rng)
            params, log = train(p0, X_tr, Y_tr, X_va, Y_va, lr, batch, epochs, rng)
            selection.append({"n_h": int(n_h), "lr": float(lr), "best_epoch": log.best_epoch,
                              "validation_ce": log.best_validation_ce})
            logs.append((int(n_h), float(lr), log))
            if progress:
                print(f"n_h={n_h} lr={lr}: best epoch {log.best_epoch}, validation CE "
                      f"{log.best_validation_ce:.6f}", file=sys.stderr)
            if best is None or log.best_validation_ce < best[0]:
                best = (log.best_validation_ce, int(n_h), float(lr), params, log)
    assert best is not None
    return GridResult(best[3], best[1], best[2], best[4], tuple(selection), tuple(logs))


def _git_commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True, check=True)
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def build_parser() -> argparse.ArgumentParser:
    """Command line of train_forecast.py (SPEC_A2 §9.6 step 3).

    Contract
        Returns the ArgumentParser; parse errors exit with status 2.
    Invariants
        Defaults are the OQ-42 / OQ-43 settings: --hidden 16 32 64, --lr 0.01 0.03 0.1,
        --batch 64, --epochs 60, --kappas 0.5 1 2 5 10, --init-seed 0, all training and
        validation days. --train-days / --val-days take the first N folders (tests).
    References: SPEC_A2 §6.6, §9.6; OQ-42, OQ-43
    """
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=Path, required=True, help="generator batch folder with splits.csv")
    ap.add_argument("--out", type=Path, required=True, help="model folder (data/models/forecast)")
    ap.add_argument("--init-seed", type=int, default=0)
    ap.add_argument("--hidden", type=int, nargs="+", default=list(HIDDEN))
    ap.add_argument("--lr", type=float, nargs="+", default=list(LEARNING_RATES))
    ap.add_argument("--batch", type=int, default=BATCH)
    ap.add_argument("--epochs", type=int, default=EPOCHS)
    ap.add_argument("--kappas", type=float, nargs="+", default=list(KAPPAS))
    ap.add_argument("--train-days", type=int, default=None, help="first N training days (default: all)")
    ap.add_argument("--val-days", type=int, default=None, help="first N validation days (default: all)")
    ap.add_argument("--city", type=Path, default=DEFAULT_CITY)
    ap.add_argument("--generator-command", default="",
                    help="the command that generated --days (recorded in provenance.json only)")
    return ap


def main(argv: list[str] | None = None) -> int:
    """Fit the preprocessing, choose κ, train the grid and write the frozen model.

    Contract
        argv: command line (None = sys.argv[1:]). Returns 0; 2 on an input error (I025,
        I026) or a preprocessing error. Writes <out>/{W1,b1,W2,b2}.npy, config.json,
        preprocessing.json, training_log.json and provenance.json.
    Invariants
        Running twice with the same arguments gives byte-identical files (§10.13): no wall
        clock time and no --out path is written. Seeds, split names and folder names reach
        only provenance.json / training_log.json, never the arrays or the model inputs (A-30 b).
    References: SPEC_A2 §6.6, §6.8, §9.6, §10.13; A-26, A-29, A-30, OQ-42, OQ-43
    """
    ns = build_parser().parse_args(argv)
    cfg = Config()
    try:
        tr_dirs = select_days(ns.days, "training", ns.train_days)
        va_dirs = select_days(ns.days, "validation", ns.val_days)
    except InputError as exc:
        print(f"input error {exc}", file=sys.stderr)
        return 2
    if not tr_dirs or not va_dirs:
        print("input error: no training or no validation day", file=sys.stderr)
        return 2
    train_days = [load_scenario(p, cfg.day_end).incidents for p in tr_dirs]
    val_days = [load_scenario(p, cfg.day_end).incidents for p in va_dirs]
    try:
        prep = fit_preprocessing(train_days, ns.city, cfg)
    except ValueError as exc:
        print(f"preprocessing error: {exc}", file=sys.stderr)
        return 2
    kappa, kappa_ce = select_kappa(val_days, prep, cfg, ns.kappas)
    prep = replace(prep, kappa=kappa)
    print(f"kappa = {kappa:g} (validation CE {kappa_ce[kappa]:.6f})", file=sys.stderr)
    W = cfg.feature_window
    ds_tr = build_dataset(train_days, prep, W, cfg.forecast_horizon, GRID, t_min=0.0)
    ds_va = build_dataset(val_days, prep, W, cfg.forecast_horizon, GRID, t_min=W)
    print(f"samples: training {ds_tr.X.shape[0]} (skipped {ds_tr.n_skipped}), validation "
          f"{ds_va.X.shape[0]} (skipped {ds_va.n_skipped})", file=sys.stderr)
    res = train_grid(ds_tr.X, ds_tr.Y, ds_va.X, ds_va.Y, ns.init_seed, ns.hidden, ns.lr, ns.batch, ns.epochs,
                     progress=True)
    K = len(prep.stations)
    mc = ModelConfig(d=feature_dim(K, cfg.day_end), n_h=res.n_h, K=K, activation=ACTIVATION,
                     feature_blocks=feature_blocks(K, cfg.day_end), W=W, horizon=cfg.forecast_horizon,
                     grid=GRID, lr=res.lr, batch=ns.batch, epochs_max=ns.epochs, best_epoch=res.log.best_epoch,
                     init_seed=ns.init_seed, selection=res.selection, validation_ce=res.log.best_validation_ce)
    counts = {"training_samples": int(ds_tr.X.shape[0]), "training_skipped": ds_tr.n_skipped,
              "validation_samples": int(ds_va.X.shape[0]), "validation_skipped": ds_va.n_skipped,
              "unzoned_incidents": ds_tr.n_unzoned + ds_va.n_unzoned}
    training_log = {
        "chosen": {"n_h": res.n_h, "lr": res.lr, "best_epoch": res.log.best_epoch,
                   "validation_ce": res.log.best_validation_ce, "kappa": kappa},
        "kappa_validation_ce": {repr(k): v for k, v in kappa_ce.items()},
        "samples": counts,
        "runs": [{"n_h": n_h, "lr": lr, "best_epoch": lg.best_epoch,
                  "epochs": [{"epoch": e.epoch, "train_ce": e.train_ce, "validation_ce": e.validation_ce}
                             for e in lg.epochs]} for n_h, lr, lg in res.logs],
    }
    provenance = {
        "generator_command": ns.generator_command,
        "days_dir": str(ns.days),
        "training_folders": [p.name for p in tr_dirs],
        "validation_folders": [p.name for p in va_dirs],
        "init_seed": ns.init_seed,
        "train_command": "python src/experiments/train_forecast.py " + " ".join(_without_out(argv or sys.argv[1:])),
        "git_commit": _git_commit(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "summary": {**training_log["chosen"], **counts},
    }
    save_model(ns.out, res.params, prep, mc, provenance)
    (Path(ns.out) / TRAINING_LOG).write_text(_dump(training_log), encoding="utf-8")
    print(f"chose n_h={res.n_h}, lr={res.lr:g}, epoch {res.log.best_epoch}, validation CE "
          f"{res.log.best_validation_ce:.6f}; wrote {ns.out}")
    return 0


def _without_out(argv: Sequence[str]) -> list[str]:
    """The command line without --out (the files must not depend on the output folder)."""
    out: list[str] = []
    skip = False
    for a in argv:
        if skip:
            skip = False
        elif a == "--out":
            skip = True
        elif not a.startswith("--out="):
            out.append(a)
    return out


if __name__ == "__main__":
    sys.exit(main())

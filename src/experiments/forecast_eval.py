"""Forecast cross-entropy on held-out days: MLP vs hourly mean vs persistence (SPEC_A2 §9.3 item 5).
Harness.

    python src/experiments/forecast_eval.py --days data/generated/s73_eval_x1.0 \
        --model data/models/forecast --out outputs/a2_eval/forecast_ce_x1.0.md

The frozen model is loaded with the I027 checks; nothing is refitted (§6.8). Samples: grid 180 s,
t >= W, zero-target samples skipped and counted (A-33, A-34). For every sample the three forecasts
use only incidents with timestamp < t; the target uses the same day's incidents in [t, t_end).
The report gives the mean CE per forecaster, overall and per clock hour, and the SHA-256 of the
6 model files. Needs the STUDENT kernels of ``erp/mlp.py`` for the MLP column.
"""
from __future__ import annotations

import argparse
import json
import shlex
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from erp.config import Config  # noqa: E402
from erp.features import (  # noqa: E402
    clock_hour, features_from_index, forecast_ce, grid_times, index_incidents, n_hours,
    persistence_from_index, target_from_index,
)
from erp.forecast import model_digest  # noqa: E402
from erp.io_load import InputError, load_scenario, load_static_inputs  # noqa: E402
from erp.mlp import MLPParams, Preprocessing, load_model, predict_proba  # noqa: E402
from erp.features import feature_dim  # noqa: E402
from erp.model import Incident  # noqa: E402
from erp.zones import stations_of  # noqa: E402
from experiments.evaluate import select_days  # noqa: E402
from run import DEFAULT_CITY  # noqa: E402

FORECASTS = ("mlp", "hourly", "persistence")
GRID = 180.0


@dataclass(frozen=True)
class CEResult:
    """Per-sample cross-entropies of the three forecasts."""
    hours: np.ndarray                  # (n,) clock hour of each sample
    ce: dict[str, np.ndarray]          # forecast -> (n,) CE in nats
    n_skipped: int                     # zero-target samples
    n_days: int


def evaluate_ce(days: Sequence[Sequence[Incident]], params: MLPParams, prep: Preprocessing, cfg: Config,
                grid: float = GRID) -> CEResult:
    """CE of MLP, hourly mean and persistence on every grid t >= W with a non-zero target.

    Contract
        days: incidents of each held-out day; params, prep: the frozen model; cfg: W, horizon,
        H. Returns a CEResult. Raises NotImplementedError until the STUDENT kernels exist.
    Invariants
        The three forecasts are scored on the same samples; for t >= W the MLP is used (no
        fallback). Features and persistence use only incidents with timestamp < t.
    Complexity: O(#days · #grid · (log n + d · n_h))
    References: SPEC_A2 §6.10, §9.3 item 5; A-29, A-33, A-34
    """
    K = len(prep.stations)
    W = cfg.feature_window
    xs, ys, hs, per = [], [], [], []
    skipped = 0
    for incs in days:
        idx = index_incidents(incs, prep.zone_of_node)
        for t in grid_times(grid, cfg.day_end, W):
            y, _ = target_from_index(t, idx, K, cfg.forecast_horizon, cfg.day_end)
            if y is None:
                skipped += 1
                continue
            xs.append(features_from_index(t, idx, prep, W))
            ys.append(y)
            h = clock_hour(t, cfg.day_end)
            hs.append(h)
            per.append((forecast_ce(y, prep.hourly_mean[h]),
                        forecast_ce(y, persistence_from_index(t, idx, prep, W))))
    n = len(ys)
    ce = {"hourly": np.array([p[0] for p in per]), "persistence": np.array([p[1] for p in per])}
    if n:
        P = predict_proba(params, np.array(xs))
        ce["mlp"] = np.array([forecast_ce(ys[k], P[k]) for k in range(n)])
    else:
        ce["mlp"] = np.zeros(0)
    return CEResult(np.array(hs, dtype=np.int64), ce, skipped, len(days))


def report_markdown(res: CEResult, header: Sequence[str], hours: int) -> str:
    """The forecast CE report: overall means and a per-clock-hour table.

    Contract
        res: per-sample CEs; header: provenance lines; hours: number of clock hours. Returns
        Markdown text.
    Invariants
        Means in nats with 4 decimals; hours without samples show "n/a". The difference
        columns are MLP − baseline (negative = the MLP is better).
    References: SPEC_A2 §9.3 item 5, §9.4
    """
    def mean(a: np.ndarray) -> str:
        return f"{float(np.mean(a)):.4f}" if a.size else "n/a"

    n = res.hours.size
    lines = ["# Forecast cross-entropy (nats)", ""] + list(header) + [
        "", f"Days: {res.n_days}; samples (grid 180 s, t >= W): {n}; zero-target samples skipped: {res.n_skipped}",
        "", "| forecast | mean CE |", "|---|---|"]
    for f in FORECASTS:
        lines.append(f"| {f} | {mean(res.ce[f])} |")
    if n:
        lines += ["", f"MLP − hourly mean: {float(np.mean(res.ce['mlp'] - res.ce['hourly'])):.4f}; "
                      f"MLP − persistence: {float(np.mean(res.ce['mlp'] - res.ce['persistence'])):.4f}"]
    lines += ["", "## Per clock hour", "", "| hour | samples | mlp | hourly | persistence | mlp − hourly | mlp − persistence |",
              "|---|---|---|---|---|---|---|"]
    for h in range(hours):
        sel = res.hours == h
        k = int(sel.sum())
        cells = [mean(res.ce[f][sel]) for f in FORECASTS]
        d1 = mean(res.ce["mlp"][sel] - res.ce["hourly"][sel])
        d2 = mean(res.ce["mlp"][sel] - res.ce["persistence"][sel])
        lines.append(f"| {h} | {k} | " + " | ".join(cells) + f" | {d1} | {d2} |")
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    """Command line of forecast_eval.py (SPEC_A2 §9.6 step 4).

    Contract
        Returns the ArgumentParser; parse errors exit with status 2.
    Invariants
        --days: a generator batch folder with splits.csv; --split (default evaluation) and
        --n-days (default: all) choose the folders; --model: the frozen model; --out: the
        Markdown report (a .json with the numbers is written next to it).
    References: SPEC_A2 §9.3, §9.6
    """
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=Path, required=True)
    ap.add_argument("--split", choices=("training", "validation", "evaluation"), default="evaluation")
    ap.add_argument("--n-days", type=int, default=None)
    ap.add_argument("--model", type=Path, default=REPO / "data" / "models" / "forecast")
    ap.add_argument("--city", type=Path, default=DEFAULT_CITY)
    ap.add_argument("--out", type=Path, required=True)
    return ap


def main(argv: list[str] | None = None) -> int:
    """Evaluate the frozen forecast on held-out days and write the report.

    Contract
        argv: command line (None = sys.argv[1:]). Returns 0; 2 on an input error (I025,
        I026, I027). Writes --out (Markdown) and the same name with suffix .json.
    Invariants
        The model is never changed or refitted (§6.8). The same inputs give byte-identical
        reports.
    References: SPEC_A2 §6.8, §9.3 item 5, §9.6; A-29
    """
    ns = build_parser().parse_args(argv)
    cfg = Config()
    try:
        folders = select_days(ns.days, ns.split, ns.n_days)
        city = load_static_inputs(ns.city, cfg.day_end)
        stations = stations_of(city.responders.values())
        K = len(stations)
        params, prep, _ = load_model(ns.model, nodes=city.nodes.keys(), stations=stations,
                                     d=feature_dim(K, cfg.day_end), K=K, W=cfg.feature_window, H=cfg.day_end,
                                     servable_window=cfg.servable_window, horizon=cfg.forecast_horizon)
    except InputError as exc:
        print(f"input error {exc}", file=sys.stderr)
        return 2
    days = [load_scenario(p, cfg.day_end).incidents for p in folders]
    res = evaluate_ce(days, params, prep, cfg)
    combined, per = model_digest(ns.model)
    header = [f"Days: {ns.days} (split {ns.split}, {len(folders)} folders)",
              f"Model: {ns.model} (SHA-256 of the 6 files: {combined})",
              "Command: python src/experiments/forecast_eval.py " + " ".join(shlex.quote(a) for a in (argv or sys.argv[1:]))]
    text = report_markdown(res, header, n_hours(cfg.day_end))
    ns.out.parent.mkdir(parents=True, exist_ok=True)
    ns.out.write_text(text, encoding="utf-8")
    numbers = {"n_samples": int(res.hours.size), "n_skipped": res.n_skipped, "n_days": res.n_days,
               "mean_ce": {f: (float(np.mean(res.ce[f])) if res.ce[f].size else None) for f in FORECASTS},
               "per_hour": {str(h): {f: (float(np.mean(res.ce[f][res.hours == h])) if np.any(res.hours == h) else None)
                                     for f in FORECASTS} | {"n": int(np.sum(res.hours == h))}
                            for h in range(n_hours(cfg.day_end))},
               "model_sha256": combined, "model_files_sha256": per}
    ns.out.with_suffix(".json").write_text(json.dumps(numbers, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {ns.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

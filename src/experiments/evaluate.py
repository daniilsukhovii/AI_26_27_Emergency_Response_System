"""Multi-day evaluation of the A2 baselines and the forecast mode (SPEC_A2 §9; A-28, A-29, D-27). Harness only.

    python src/experiments/evaluate.py --seed 73 --split evaluation --days 30 --demand-scale 1.0 \
        --after-job on-site return --out outputs/a2_eval/baseline_x1.0
    python src/experiments/evaluate.py --source csv --days-dir data/generated/s73_eval_x1.0 \
        --after-job on-site return --event-timing incident --out outputs/a2_eval/abl_timing
    python src/experiments/evaluate.py --seed 73 --split evaluation --days 10 --demand-scale 1.0 \
        --after-job forecast --model data/models/forecast --csp-node-limit 50 \
        --baseline outputs/a2_eval/baseline_x1.0 --out outputs/a2_eval/x1.0

Runs N days × systems (one system per --after-job mode: on-site, return, forecast) through
``release.GeneratorSource`` (one generator per simulated day) or CSV replay of the generated
folders, and writes ``per_day.csv`` (one row per day × system, the metrics of SPEC_A2 §8.3) and
``summary.md`` (SPEC_A2 §9.4: per-system means and paired per-day differences with a 95 %
t-interval and win counts). ``splits.csv`` only selects the folders (A-30 b); I025 / I026 are
checked here. Both sources give the same per_day.csv (T-REL-EQ).

M2: ``--after-job forecast`` (system L-forecast) loads the frozen model (``--model``,
``--forecaster``, ``--forecast-skill-weight``) and records the SHA-256 of its 6 files. With
``--baseline DIR`` (D-27) the baseline per_day.csv of step 2 is read instead of re-running B-onsite
and B-return; its days, source, demand scale and csp_node_limit must match this run (checked
before any simulation), and summary.md pairs L-forecast with both baselines by day (§9.4).
"""
from __future__ import annotations

import argparse
import csv
import filecmp
import io
import math
import re
import shlex
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from multiprocessing import get_context
from pathlib import Path
from typing import Any, Callable, Iterator, Mapping, Sequence

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from erp.config import Config  # noqa: E402
from erp.io_load import FILES, SHIFTS_FILE, InputError, read_csv_rows  # noqa: E402
from erp.model import natural_key  # noqa: E402
from run import DEFAULT_CITY, RunResult, run_generator, run_scenario  # noqa: E402

SPLITS = ("training", "validation", "evaluation")
M1_AFTER_JOB = ("on-site", "return")
AFTER_JOB = M1_AFTER_JOB + ("forecast",)
SYSTEM_NAMES = {"on-site": "B-onsite", "return": "B-return", "forecast": "L-forecast"}
DEFAULT_MODEL = REPO / "data" / "models" / "forecast"
# direction of "better" per metric for the win counts (SPEC_A2 §9.4); others are not counted
LOWER_IS_BETTER = ("avg_response", "avg_response_1skill", "avg_response_2skill", "n_late",
                   "overtime_total", "overtime_shifts", "overtime_max", "missed_by_class.",
                   "n_unhandled_by_reason.")
HIGHER_IS_BETTER = ("n_handled", "pct_met", "pct_met_1skill", "pct_met_2skill", "pct_critical_met")
BASELINE_SYSTEMS = ("B-onsite", "B-return")


# ------------------------------------------------------------------ day folders (I025, I026)

def read_splits(days_dir: Path) -> dict[str, str]:
    """Folder name -> split from ``<days_dir>/splits.csv`` (I025).

    Contract
        days_dir: a folder written by the generator in batch mode. Returns {scenario: split} in
        file order. Raises InputError("I025") if splits.csv is missing, a split value is unknown
        or a named folder does not exist.
    Invariants
        Only the experiment scripts read splits.csv, and only to choose folders (A-30 b).
    References: SPEC_A2 §2.1, §2.2, §2.3; A-30
    """
    path = Path(days_dir) / "splits.csv"
    if not path.is_file():
        raise InputError("I025", f"{path} is missing")
    try:
        rows = read_csv_rows(path, ["scenario", "split"])
    except InputError as exc:
        raise InputError("I025", exc.msg) from None
    out: dict[str, str] = {}
    for row in rows:
        if row["split"] not in SPLITS:
            raise InputError("I025", f"{path.name}: unknown split {row['split']!r} for {row['scenario']}")
        if not (Path(days_dir) / row["scenario"]).is_dir():
            raise InputError("I025", f"{path.name}: folder {row['scenario']} does not exist")
        out[row["scenario"]] = row["split"]
    return out


def check_day_folder(day_dir: Path, city_dir: Path = DEFAULT_CITY) -> None:
    """A generated day must hold shifts.csv and the fixed city files unchanged (I026).

    Contract
        day_dir: one day folder; city_dir: the fixed city. Returns None. Raises
        InputError("I026") if shifts.csv is missing or a city file (every input file except
        incidents.csv) differs byte for byte from city_dir.
    Invariants
        The city, roster and road inputs are identical across days ([A2 §2.2], R1).
    References: SPEC_A2 §2.1, §2.3; R1
    """
    day_dir = Path(day_dir)
    if not (day_dir / SHIFTS_FILE).is_file():
        raise InputError("I026", f"{day_dir.name}: {SHIFTS_FILE} is missing")
    for f in [x for x in FILES if x != "incidents.csv"] + [SHIFTS_FILE]:
        if not (day_dir / f).is_file() or not filecmp.cmp(day_dir / f, Path(city_dir) / f, shallow=False):
            raise InputError("I026", f"{day_dir.name}: {f} differs from {city_dir}")


def select_days(days_dir: Path, split: str, n_days: int | None) -> list[Path]:
    """The day folders of one split, in folder order (day index 0, 1, …), checked (I025, I026).

    Contract
        days_dir: generator output with splits.csv; split: training / validation / evaluation;
        n_days: the first n folders, or None for all. Returns the folder paths. Raises
        InputError (I025, I026) and ValueError if fewer than n_days folders exist.
    Invariants
        Folders are numbered training, then validation, then evaluation ([P-README]); the k-th
        folder of a split is day k of that split.
    References: SPEC_A2 §2.1, §2.5, §9.2; [P-README]
    """
    splits = read_splits(days_dir)
    names = sorted((n for n, sp in splits.items() if sp == split), key=natural_key)
    if n_days is not None:
        if len(names) < n_days:
            raise ValueError(f"{days_dir}: only {len(names)} {split} days, {n_days} requested")
        names = names[:n_days]
    days = [Path(days_dir) / n for n in names]
    for d in days:
        check_day_folder(d)
    return days


# ------------------------------------------------------------------ statistics (SPEC_A2 §9.4)

def t_quantile_975(df: int) -> float:
    """Two-sided 95 % Student-t quantile t_{df, 0.975}, computed numerically (stdlib only).

    Contract
        df >= 1. Returns x with P(T <= x) = 0.975 for T ~ t(df). Raises ValueError for df < 1.
    Invariants
        t_quantile_975(29) ≈ 2.045 (SPEC_A2 §9.4), t_quantile_975(1) ≈ 12.706,
        t_quantile_975(1000) ≈ 1.962. Deterministic (fixed Simpson grid and bisection).
    References: SPEC_A2 §9.4; OQ-44
    """
    if df < 1:
        raise ValueError("df must be >= 1")
    c = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi)

    def pdf(t: float) -> float:
        return c * (1.0 + t * t / df) ** (-(df + 1) / 2)

    def cdf(x: float) -> float:
        n = 4000
        h = x / n
        acc = pdf(0.0) + pdf(x)
        for k in range(1, n):
            acc += (4 if k % 2 else 2) * pdf(k * h)
        return 0.5 + acc * h / 3

    lo, hi = 0.0, 1.0
    while cdf(hi) < 0.975:
        lo, hi = hi, hi * 2
    for _ in range(60):
        mid = (lo + hi) / 2
        if cdf(mid) < 0.975:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def flatten_metrics(m: Mapping[str, object]) -> dict[str, object]:
    """Flatten metrics.json: nested dicts become "key.sub" columns, sorted by key.

    Contract
        m: the metrics dict of SPEC_A2 §8.3. Returns a flat dict in sorted key order.
    Invariants
        {"missed_by_class": {"Critical": 1}} -> {"missed_by_class.Critical": 1}.
    References: SPEC_A2 §8.3, §9.6
    """
    out: dict[str, object] = {}
    for k in sorted(m):
        v = m[k]
        if isinstance(v, dict):
            for sk in sorted(v):
                out[f"{k}.{sk}"] = v[sk]
        else:
            out[k] = v
    return out


def _cell(v: object) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return repr(v)
    return str(v)


def per_day_csv(rows: Sequence[Mapping[str, object]]) -> str:
    """per_day.csv text: columns system, day, then the flattened metrics (sorted).

    Contract
        rows: dicts with "system", "day" and the flattened metrics. Returns CSV text with a
        header and "\\n" line ends; floats as repr (round-trip exact), None as empty.
    Invariants
        Equal rows give byte-identical text (T-REL-EQ compares the two sources with it).
    References: SPEC_A2 §9.6; T-REL-EQ
    """
    keys = sorted({k for r in rows for k in r} - {"system", "day"})
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["system", "day"] + keys)
    for r in rows:
        w.writerow([r["system"], r["day"]] + [_cell(r.get(k)) for k in keys])
    return buf.getvalue()


def _num(x: float | None, digits: int = 1) -> str:
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{digits}f}"


def paired_differences(a: Sequence[float | None], b: Sequence[float | None]) -> dict[str, float | int | None]:
    """Paired per-day differences b − a: mean, sd, 95 % CI and count, over days where both exist.

    Contract
        a, b: per-day values of one metric for two systems (same day order; None = missing).
        Returns {"n", "mean", "sd", "lo", "hi"}; sd / CI are None for n < 2; mean None for n = 0.
    Invariants
        CI = mean ± t_{n-1, 0.975} · sd / √n (t = 2.045 for 30 days). a = (1, 2, 3), b = (2, 4, 6)
        -> mean 2.0, sd 1.0.
    References: SPEC_A2 §9.4; OQ-44
    """
    d = [y - x for x, y in zip(a, b) if x is not None and y is not None]
    n = len(d)
    if n == 0:
        return {"n": 0, "mean": None, "sd": None, "lo": None, "hi": None}
    mean = sum(d) / n
    if n < 2:
        return {"n": n, "mean": mean, "sd": None, "lo": None, "hi": None}
    sd = math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1))
    half = t_quantile_975(n - 1) * sd / math.sqrt(n)
    return {"n": n, "mean": mean, "sd": sd, "lo": mean - half, "hi": mean + half}


def _better(metric: str, base: float, other: float) -> bool | None:
    if any(metric == m or (m.endswith(".") and metric.startswith(m)) for m in LOWER_IS_BETTER):
        return other < base
    if metric in HIGHER_IS_BETTER:
        return other > base
    return None


def summary_markdown(rows: Sequence[Mapping[str, object]], systems: Sequence[str], header: Sequence[str]) -> str:
    """summary.md: per-system means and paired differences against the first system.

    Contract
        rows: per-day rows (system, day, flattened metrics); systems: system names, the first
        is the reference; header: provenance lines (commands, seeds). Returns Markdown text.
    Invariants
        One table with all metrics side by side (mean over days per system), then for every
        other system the paired differences (other − reference): mean, sd, 95 % CI and the
        number of days on which the other system is better (SPEC_A2 §9.4).
    References: SPEC_A2 §9.4; OQ-44
    """
    days = sorted({int(r["day"]) for r in rows})
    by = {(r["system"], int(r["day"])): r for r in rows}
    metrics = sorted({k for r in rows for k, v in r.items()
                      if k not in ("system", "day") and (isinstance(v, (int, float)) and not isinstance(v, bool)
                                                         or v is None)})
    lines = ["# A2 evaluation summary", ""] + list(header) + ["", f"Days: {len(days)}", "",
             "## Means over days", "", "| metric | " + " | ".join(systems) + " |",
             "|---|" + "---|" * len(systems)]
    series: dict[tuple[str, str], list[float | None]] = {}
    for m in metrics:
        cells = []
        for sname in systems:
            vals = [by.get((sname, d), {}).get(m) for d in days]
            series[(sname, m)] = [None if v is None else float(v) for v in vals]   # type: ignore[arg-type]
            got = [v for v in series[(sname, m)] if v is not None]
            cells.append(_num(sum(got) / len(got), 3) if got else "n/a")
        lines.append(f"| {m} | " + " | ".join(cells) + " |")
    ref = systems[0]
    for other in systems[1:]:
        lines += ["", f"## Paired differences: {other} − {ref} (per day)", "",
                  "| metric | n | mean | sd | 95 % CI | days better |", "|---|---|---|---|---|---|"]
        for m in metrics:
            pd = paired_differences(series[(ref, m)], series[(other, m)])
            wins = [_better(m, x, y) for x, y in zip(series[(ref, m)], series[(other, m)])
                    if x is not None and y is not None]
            win_txt = "-" if not wins or wins[0] is None else str(sum(bool(w) for w in wins))
            ci = "n/a" if pd["lo"] is None else f"[{_num(pd['lo'], 3)}, {_num(pd['hi'], 3)}]"
            lines.append(f"| {m} | {pd['n']} | {_num(pd['mean'], 3)} | {_num(pd['sd'], 3)} | {ci} | {win_txt} |")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ parallel days (D-25 (1))

def run_parallel(fn: Callable[[Any], Any], tasks: Sequence[Any], jobs: int) -> Iterator[Any]:
    """Results of fn(task) for every task, in task order, computed in up to ``jobs`` processes.

    Contract
        fn: a module-level (picklable) function; tasks: picklable arguments; jobs >= 1.
        Yields fn(tasks[0]), fn(tasks[1]), … in this order. jobs = 1 runs fn in this process,
        one task after another; jobs > 1 runs every task in a new "spawn" process
        (max_tasks_per_child = 1). Raises ValueError for jobs < 1; an exception of fn is
        raised when its result is reached.
    Invariants
        Workers share no state: each task gets a fresh interpreter, and its only output is its
        return value (and the files it writes). The yielded sequence, and so every file built
        from it, does not depend on ``jobs``.
    Hints
        A process per task keeps the memory of one day from carrying over to the next.
    References: SPEC_A2 §0.3, §9.6; D-25
    """
    if jobs < 1:
        raise ValueError("jobs must be >= 1")
    if jobs == 1 or len(tasks) <= 1:
        for t in tasks:
            yield fn(t)
        return
    with ProcessPoolExecutor(max_workers=min(jobs, len(tasks)), mp_context=get_context("spawn"),
                             max_tasks_per_child=1) as pool:
        yield from pool.map(fn, tasks)


def _day_task(task: tuple) -> dict[str, object]:
    """One (system, day) run: the flattened metrics row (runs in a worker process)."""
    sname, k, cfg, folder, seed, split, scale, out = task
    if folder is not None:
        res: RunResult = run_scenario(folder, out, cfg)
    else:
        res = run_generator(seed, split, k, scale, out, cfg)
    row: dict[str, object] = {"system": sname, "day": k, **flatten_metrics(_metrics_of(res))}
    if "forecast_decisions" in row:                                # forecast mode only (§9.4)
        dec, away = row["forecast_decisions"], row["forecast_away"]
        row["forecast_away_share"] = away / dec if dec else None    # type: ignore[operator]
    return row


# ------------------------------------------------------------------ main

def build_parser() -> argparse.ArgumentParser:
    """Command line of evaluate.py (SPEC_A2 §9.6).

    Contract
        Returns the ArgumentParser; parse errors exit with status 2.
    Invariants
        --source generator (default): --seed, --split, --days, --demand-scale; --source csv:
        --days-dir (+ --split, --days to choose folders). --after-job takes one or more of
        on-site, return, forecast. --jobs N (default 1) runs the days in N processes (D-25 (1)).
        M2: --model (default data/models/forecast of the repository), --forecaster,
        --forecast-skill-weight, --baseline DIR (D-27).
    References: SPEC_A2 §9.6, §8.4; D-25, D-27
    """
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", choices=("generator", "csv"), default="generator")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--split", choices=SPLITS, default="evaluation")
    ap.add_argument("--days", type=int, default=None, help="number of days (day indices 0..N-1)")
    ap.add_argument("--demand-scale", type=float, default=1.0)
    ap.add_argument("--days-dir", type=Path, default=None, help="--source csv: generated folder with splits.csv")
    ap.add_argument("--after-job", nargs="+", choices=AFTER_JOB, default=["on-site", "return"])
    ap.add_argument("--planner", choices=("csp", "greedy"), default="csp")
    ap.add_argument("--a1-kernels", action="store_true")
    ap.add_argument("--duty-rule", choices=("overtime", "strict"), default="overtime")
    ap.add_argument("--event-timing", choices=("tick", "incident"), default="tick")
    ap.add_argument("--tick", type=float, default=15.0)
    ap.add_argument("--csp-node-limit", type=int, default=200_000)
    ap.add_argument("--no-validate", action="store_true")
    ap.add_argument("--jobs", type=int, default=1,
                    help="days run in this many parallel processes (D-25 (1)); output unchanged")
    ap.add_argument("--model", type=Path, default=DEFAULT_MODEL, help="M2: frozen model folder")
    ap.add_argument("--forecaster", choices=("mlp", "hourly", "persistence"), default="mlp")
    ap.add_argument("--forecast-skill-weight", choices=("share", "none"), default="share")
    ap.add_argument("--baseline", type=Path, default=None,
                    help="M2 (D-27): folder of the baseline evaluation (per_day.csv, summary.md)")
    ap.add_argument("--out", type=Path, required=True)
    return ap


def main(argv: list[str] | None = None) -> int:
    """Run the evaluation and write per_day.csv and summary.md.

    Contract
        argv: command line (None = sys.argv[1:]). Returns 0; 2 on an input error (I0xx).
        Writes <out>/per_day.csv, <out>/summary.md and the run folders <out>/runs/<system>/day<k>/.
    Invariants
        One generator per simulated day; the same days, workload, shifts and rules for every
        system ([P-README]). --source csv and --source generator give the same per_day.csv.
        per_day.csv, summary.md and the run folders are the same for every --jobs value
        (rows in system, day order; D-25 (1)).
    References: SPEC_A2 §9.1, §9.2, §9.4, §9.6; A-28, A-29, OQ-39, D-25
    """
    ap = build_parser()
    ns = ap.parse_args(argv)
    if ns.source == "generator" and (ns.seed is None or ns.days is None):
        ap.error("--source generator needs --seed and --days")
    if ns.source == "csv" and ns.days_dir is None:
        ap.error("--source csv needs --days-dir")
    if ns.event_timing == "incident" and ns.source != "csv":
        ap.error("--event-timing incident is accepted only with --source csv (OQ-39)")
    if ns.jobs < 1:
        ap.error("--jobs must be >= 1")
    if ns.baseline is not None and ns.after_job != ["forecast"]:
        ap.error("--baseline pairs the forecast mode with the stored baselines: use --after-job forecast only (D-27)")
    try:
        base_cfg = Config(planner=ns.planner, kernels="a1" if ns.a1_kernels else "team",
                          duty_rule=ns.duty_rule, event_timing=ns.event_timing, tick=ns.tick,
                          csp_node_limit=ns.csp_node_limit, validate=not ns.no_validate)
    except ValueError as exc:
        ap.error(str(exc))
    try:
        folders = select_days(ns.days_dir, ns.split, ns.days) if ns.source == "csv" else None
    except InputError as exc:
        print(f"input error {exc}", file=sys.stderr)
        return 2
    n_days = len(folders) if folders is not None else ns.days
    systems = [SYSTEM_NAMES[m] for m in ns.after_job]
    src_txt = (f"CSV replay of {ns.days_dir}, split {ns.split}" if folders is not None else
               f"generator seed {ns.seed}, split {ns.split}, days 0-{n_days - 1}, demand scale {ns.demand_scale}")
    baseline_rows: list[dict[str, object]] = []
    if ns.baseline is not None:                                    # D-27: checked before any run
        try:
            baseline_rows = read_baseline(ns.baseline, f"Source: {src_txt}", list(range(n_days)),
                                          base_cfg.csp_node_limit)
        except ValueError as exc:
            print(f"baseline mismatch: {exc}", file=sys.stderr)
            return 2
    model_lines: list[str] = []
    if "forecast" in ns.after_job:
        from erp.forecast import model_digest
        try:
            combined, per = model_digest(ns.model)
        except OSError as exc:
            print(f"input error I027: model file missing: {exc}", file=sys.stderr)
            return 2
        model_lines = [f"Model: {ns.model} (forecaster {ns.forecaster}, skill weight "
                       f"{ns.forecast_skill_weight}); SHA-256 of the 6 files: {combined}"]
        model_lines += [f"  {per[n]}  {n}" for n in per]

    def cfg_of(mode: str) -> Config:
        if mode != "forecast":
            return replace(base_cfg, after_job=mode)
        return replace(base_cfg, after_job="forecast", model_dir=ns.model, forecaster=ns.forecaster,
                       forecast_skill_weight=ns.forecast_skill_weight)
    tasks = [(sname, k, cfg_of(mode), folders[k] if folders is not None else None,
              ns.seed, ns.split, ns.demand_scale, ns.out / "runs" / sname / f"day{k}")
             for mode, sname in zip(ns.after_job, systems) for k in range(n_days)]
    rows: list[dict[str, object]] = []
    for row in run_parallel(_day_task, tasks, ns.jobs):           # task order for every --jobs
        rows.append(row)
        print(f"{row['system']} day {row['day']}: handled {row['n_handled']}/{row['n_total']}", file=sys.stderr)
    ns.out.mkdir(parents=True, exist_ok=True)
    (ns.out / "per_day.csv").write_text(per_day_csv(rows), encoding="utf-8")
    header = [f"Source: {src_txt}", f"Configuration: {base_cfg.describe()}; {base_cfg.describe_a2()}",
              "Command: python src/experiments/evaluate.py "
              + " ".join(shlex.quote(a) for a in _without_jobs(argv or sys.argv[1:]))] + model_lines
    if ns.baseline is not None:
        header.append(f"Baseline: {ns.baseline} (per_day.csv rows of {', '.join(BASELINE_SYSTEMS)}, D-27)")
        text = summary_with_baseline(baseline_rows + rows, list(BASELINE_SYSTEMS), systems, header)
    else:
        text = summary_markdown(rows, systems, header)
    (ns.out / "summary.md").write_text(text, encoding="utf-8")
    print(f"wrote {ns.out / 'per_day.csv'} and {ns.out / 'summary.md'}")
    return 0


# ------------------------------------------------------------------ --baseline (D-27)

def _parse_cell(text: str) -> object:
    """Inverse of _cell for per_day.csv values: "" -> None, true/false -> bool, numbers."""
    if text == "":
        return None
    if text in ("true", "false"):
        return text == "true"
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text


def read_per_day_csv(path: Path) -> list[dict[str, object]]:
    """Rows of a per_day.csv written by per_day_csv, with typed values.

    Contract
        path: the file. Returns one dict per row (system, day and the metric columns; empty
        cells become None, "true"/"false" bools, numbers int or float). Raises OSError if the
        file cannot be read, ValueError if "system" or "day" is missing.
    Invariants
        Floats are written as repr, so the values round-trip exactly.
    References: SPEC_A2 §9.6; D-27
    """
    with Path(path).open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    out = []
    for r in rows:
        if "system" not in r or "day" not in r:
            raise ValueError(f"{path}: columns system and day are required")
        out.append({k: (v if k == "system" else int(v) if k == "day" else _parse_cell(v)) for k, v in r.items()})
    return out


def read_baseline(directory: Path, source_line: str, days: Sequence[int], csp_node_limit: int
                  ) -> list[dict[str, object]]:
    """The B-onsite and B-return rows of a baseline evaluation, checked against this run (D-27).

    Contract
        directory: output folder of the baseline evaluate.py run (per_day.csv, summary.md);
        source_line: this run's "Source: …" line (source, seed, split, days, demand scale);
        days: this run's day indices; csp_node_limit: this run's limit. Returns the baseline
        rows of B-onsite and B-return for exactly these days, in system then day order.
        Raises ValueError if a file is missing or unreadable, the Source line differs, the
        csp_node_limit of the baseline's Configuration line differs, or the days of either
        baseline system differ from ``days``.
    Invariants
        Only per_day.csv rows of step 2 are paired with L-forecast; the baseline is never
        re-run here (T-BASEFREEZE checks that it is unchanged).
    References: SPEC_A2 §9.1, §9.4, §9.6; D-27
    """
    directory = Path(directory)
    per_day, summary = directory / "per_day.csv", directory / "summary.md"
    for f in (per_day, summary):
        if not f.is_file():
            raise ValueError(f"{f} is missing")
    lines = summary.read_text(encoding="utf-8").splitlines()
    src = [ln for ln in lines if ln.startswith("Source: ")]
    conf = [ln for ln in lines if ln.startswith("Configuration: ")]
    if len(src) != 1 or len(conf) != 1:
        raise ValueError(f"{summary}: no unique Source / Configuration line")
    if src[0] != source_line:
        raise ValueError(f"source, days or demand scale differ: baseline {src[0]!r}, this run {source_line!r}")
    m = re.search(r"\bcsp_node_limit=(\d+)\b", conf[0])
    if m is None or int(m.group(1)) != csp_node_limit:
        got = None if m is None else int(m.group(1))
        raise ValueError(f"csp_node_limit differs: baseline {got}, this run {csp_node_limit}")
    rows = read_per_day_csv(per_day)
    out: list[dict[str, object]] = []
    for sname in BASELINE_SYSTEMS:
        mine = sorted((r for r in rows if r["system"] == sname), key=lambda r: int(r["day"]))   # type: ignore[arg-type]
        got_days = [int(r["day"]) for r in mine]                                               # type: ignore[arg-type]
        if got_days != list(days):
            raise ValueError(f"days of {sname} differ: baseline {got_days}, this run {list(days)}")
        out.extend(mine)
    return out


def summary_with_baseline(rows: Sequence[Mapping[str, object]], baselines: Sequence[str],
                          systems: Sequence[str], header: Sequence[str]) -> str:
    """summary.md of step 4 (D-27): every system next to the baselines, paired by day with each.

    Contract
        rows: baseline rows plus this run's rows; baselines: ("B-onsite", "B-return");
        systems: this run's systems (["L-forecast"]); header: provenance lines. Returns Markdown.
    Invariants
        One table of means with all systems side by side, then for every system S and baseline
        B the paired per-day differences S − B (mean, sd, 95 % CI with t_{n−1, 0.975}, days on
        which S is better), and the share of after-job decisions to a station other than the
        responder's own base (§9.4).
    References: SPEC_A2 §9.4; OQ-44, D-27
    """
    text = summary_markdown(rows, list(baselines) + list(systems), header).rstrip("\n")
    # summary_markdown pairs every column with the first one; add the pairs with the other baselines
    days = sorted({int(r["day"]) for r in rows})                                           # type: ignore[arg-type]
    by = {(r["system"], int(r["day"])): r for r in rows}                                   # type: ignore[arg-type]
    metrics = sorted({k for r in rows for k, v in r.items()
                      if k not in ("system", "day") and (isinstance(v, (int, float)) and not isinstance(v, bool)
                                                         or v is None)})
    extra: list[str] = []
    for base in baselines[1:]:
        for other in systems:
            extra += ["", f"## Paired differences: {other} − {base} (per day)", "",
                      "| metric | n | mean | sd | 95 % CI | days better |", "|---|---|---|---|---|---|"]
            for m in metrics:
                a = [_num_or_none(by.get((base, d), {}).get(m)) for d in days]
                b = [_num_or_none(by.get((other, d), {}).get(m)) for d in days]
                pd = paired_differences(a, b)
                wins = [_better(m, x, y) for x, y in zip(a, b) if x is not None and y is not None]
                win_txt = "-" if not wins or wins[0] is None else str(sum(bool(w) for w in wins))
                ci = "n/a" if pd["lo"] is None else f"[{_num(pd['lo'], 3)}, {_num(pd['hi'], 3)}]"
                extra.append(f"| {m} | {pd['n']} | {_num(pd['mean'], 3)} | {_num(pd['sd'], 3)} | {ci} | {win_txt} |")
    for sname in systems:
        dec = sum(int(r.get("forecast_decisions") or 0) for r in rows if r["system"] == sname)     # type: ignore[arg-type]
        away = sum(int(r.get("forecast_away") or 0) for r in rows if r["system"] == sname)         # type: ignore[arg-type]
        if dec:
            extra += ["", f"## After-job stations of {sname}", "",
                      f"Decisions to a station other than the responder's own base: {away} of {dec} "
                      f"({100.0 * away / dec:.1f} %)"]
    return text + "\n" + "\n".join(extra) + "\n"


def _num_or_none(v: object) -> float | None:
    return None if v is None or isinstance(v, bool) or not isinstance(v, (int, float)) else float(v)


def _without_jobs(argv: Sequence[str]) -> list[str]:
    """The command line without --jobs (summary.md must not depend on the number of jobs)."""
    out: list[str] = []
    skip = False
    for a in argv:
        if skip:
            skip = False
        elif a == "--jobs":
            skip = True
        elif not a.startswith("--jobs="):
            out.append(a)
    return out


def _metrics_of(res: RunResult) -> dict:
    import json
    return json.loads(Path(res.metrics_path).read_text(encoding="utf-8"))   # type: ignore[arg-type]


if __name__ == "__main__":
    sys.exit(main())

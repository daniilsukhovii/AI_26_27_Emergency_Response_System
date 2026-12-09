"""Runtime measurement of simulate_day on generated days (M1 portion 8; D-25). Harness only.

    python src/experiments/timing.py [--days 0 1] [--scales 1.0 1.3] [--modes a1 greedy team]
                                     [--csp-node-limit 50 200 ...] [--reference]
                                     [--limit 900] [--jobs 2] [--out outputs/a2_timing.md]

Each run is one evaluation day (seed 73) from ``release.GeneratorSource``, ``--after-job
on-site``, simulated with ``simulate_day`` directly (no validator, no statistics). Modes: ``a1`` =
``--a1-kernels`` (A1 CSP kernels), ``greedy`` = ``--planner greedy`` (team greedy, OQ-45), ``team``
= the team CSP (STUDENT kernels; reports NotImplementedError until they exist). The CSP modes run
once per ``--csp-node-limit`` value (D-25 (3)); greedy once. ``--reference`` evaluates schedules
on the uncached reference path (``allocation.reference_evaluation``, D-25 (2)). Every run is a
separate process; a run is stopped after ``--limit`` seconds of wall time and reports the
simulation time it reached. Per run: wall time, planner calls, wall time per call (p50, p99, max),
the share of calls that hit the node limit, total CSP nodes, peak resident memory, and a SHA-256
of the result (assignments, unhandled, nodes, overtime) and of the whole SimulationResult (event
log included) to compare runs. The report extrapolates
to the runs of SPEC_A2 §9 and is written to ``--out`` (and ``--out`` with suffix .json).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

SEED = 73                      # evaluation seed of SPEC_A2 §9.2
SPLIT = "evaluation"
H = 43_200.0
MODE_NAMES = {"a1": "--a1-kernels", "greedy": "--planner greedy", "team": "team CSP (default)"}
# day-runs of SPEC_A2 §9 per scale (30 days per system)
SPEC9_RUNS = (("Baseline (§9.6 step 2): B-onsite + B-return", {1.0: 60, 1.3: 60}),
              ("Forecast mode (§9.6 step 4), the new system only", {1.0: 30, 1.3: 30}),
              ("Ablations 1-6 (§9.5), 30 days at scale 1.0 each", {1.0: 180, 1.3: 0}))


class _Stop(Exception):
    pass


class _Spy:
    """Planner wrapper that measures every call (no influence on the plan)."""

    def __init__(self, inner, mode: str) -> None:
        self.inner = inner
        self.mode = mode
        self.calls = 0
        self.pending: list[int] = []
        self.call_s: list[float] = []
        self.max_team_domain = 0
        self.max_a1_domain = 0
        self.limit_hits = 0
        self.last_now = 0.0

    def __call__(self, p):
        self.calls += 1
        self.last_now = p.now
        self.pending.append(len(p.incidents))
        self.max_team_domain = max([self.max_team_domain] + [len(v) for v in p.team_domains.values()])
        self.max_a1_domain = max([self.max_a1_domain] + [len(v) for v in p.domains.values()])
        t0 = time.perf_counter()
        out = self.inner(p)
        self.call_s.append(time.perf_counter() - t0)
        msgs = getattr(self.inner, "messages", None) or []
        if self.mode == "a1" and any("optimal=no" in m for m in msgs if m.startswith(f"t={p.now:g}: CSP")):
            self.limit_hits += 1
        return out

    def __getattr__(self, name):
        return getattr(self.inner, name)


def percentile(xs: list[float], q: float) -> float:
    """Nearest-rank percentile of a list (0 for an empty list).

    Contract
        xs: values; q in [0, 100]. Returns the value of rank ceil(q / 100 · n) in sorted
        order (rank at least 1); 0.0 if xs is empty. Raises ValueError for q outside [0, 100].
    Invariants
        percentile([1, 2, 3, 4], 50) == 2; percentile([1, 2, 3, 4], 99) == 4;
        percentile(xs, 100) == max(xs).
    References: D-25
    """
    if not 0 <= q <= 100:
        raise ValueError("q must be in [0, 100]")
    if not xs:
        return 0.0
    s = sorted(xs)
    return s[max(1, math.ceil(q / 100 * len(s))) - 1]


def result_fingerprint(res) -> str:
    """SHA-256 of what a run decided: assignments, unhandled, CSP nodes and overtime.

    Contract
        res: a SimulationResult. Returns a hex digest of the repr of (assignments, sorted
        unhandled items, planner_calls, csp_nodes_expanded, csp_all_optimal, csp_limit_hits,
        sorted overtime items, moves, drives_back).
    Invariants
        Equal results give equal digests (floats enter through repr, which round-trips), so
        two runs with the same digest decided the same plan with the same node counts.
    References: SPEC_A2 §0.3; D-25
    """
    key = (res.assignments, sorted(res.unhandled.items()), res.planner_calls, res.csp_nodes_expanded,
           res.csp_all_optimal, res.csp_limit_hits, sorted(res.overtime.items()), res.moves,
           res.drives_back)
    return hashlib.sha256(repr(key).encode("utf-8")).hexdigest()


def run_one(day: int, scale: float, mode: str, limit: float, node_limit: int | None = None,
            reference: bool = False) -> dict:
    """Simulate one evaluation day and return the measurements (runs inside the child process).

    Contract
        day: evaluation day index (seed 73); scale: demand scale; mode: "a1", "greedy" or
        "team"; limit: wall-time limit in s (SIGALRM); node_limit: csp_node_limit (None = the
        Config default); reference: True = uncached schedule evaluation. Returns a
        JSON-serialisable dict.
    Invariants
        The planner sees exactly what simulate_day gives it; the spy only measures.
        "completed" is False if the limit stopped the run; "sim_time" is then the decision
        time of the last planner call. "peak_rss_mb" is ru_maxrss of this process.
    References: SPEC_A2 §4, §9.2; A-24, A-29, D-25
    """
    import resource

    from erp.afterjob import policy_for
    from erp.allocation import reference_evaluation
    from erp.config import Config
    from erp.csp import csp_planner
    from erp.csp_team import team_csp_planner
    from erp.greedy import greedy_team_planner
    from erp.io_load import load_static_inputs
    from erp.release import GeneratorSource
    from erp.roadnet import build_network
    from erp.routing import RouteCache
    from erp.search import astar
    from erp.simulate import as_team_planner, simulate_day

    kw = {} if node_limit is None else {"csp_node_limit": node_limit}
    cfg = Config(kernels="a1" if mode == "a1" else "team", planner="greedy" if mode == "greedy" else "csp", **kw)
    t_start = time.perf_counter()
    s = load_static_inputs(REPO / "data" / "a2_package" / "city", cfg.day_end)
    net = build_network(s, cfg)
    router = RouteCache(net, astar)
    if mode == "a1":
        inner = as_team_planner(csp_planner(cfg))
    elif mode == "greedy":
        inner = greedy_team_planner(cfg)
    else:
        inner = team_csp_planner(cfg)
    spy = _Spy(inner, mode)
    source = GeneratorSource(SEED, SPLIT, day, scale, day_end=cfg.day_end, nodes=s.nodes)

    def alarm(*_):
        raise _Stop()
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, limit)
    completed, error = True, None
    res = None
    try:
        with reference_evaluation(reference):
            res = simulate_day(s, net, cfg, spy, router, source, policy_for("on-site"))
    except _Stop:
        completed = False
    except NotImplementedError as exc:
        completed, error = False, f"NotImplementedError({exc})"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    wall = time.perf_counter() - t_start
    pend, cs = spy.pending, spy.call_s
    hits = spy.limit_hits if mode == "a1" else int(getattr(inner, "limit_hits", 0))
    out = {
        "day": day, "scale": scale, "mode": mode, "node_limit": None if mode == "greedy" else cfg.csp_node_limit,
        "reference": reference, "completed": completed, "error": error,
        "wall_s": wall, "sim_time": cfg.day_end if completed else spy.last_now,
        "planner_calls": spy.calls, "max_pending": max(pend, default=0),
        "mean_pending": (sum(pend) / len(pend)) if pend else 0.0,
        "limit_hits": hits, "limit_hit_share": hits / len(cs) if cs else 0.0,
        "call_p50_s": percentile(cs, 50), "call_p99_s": percentile(cs, 99), "call_max_s": max(cs, default=0.0),
        "csp_nodes": int(getattr(inner, "nodes_expanded", 0)),
        "max_team_domain": spy.max_team_domain, "max_a1_domain": spy.max_a1_domain,
        "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0,
    }
    if res is not None:
        out.update({"n_released": len(res.released), "n_entries": len(res.assignments),
                    "n_unhandled": len(res.unhandled), "csp_nodes": res.csp_nodes_expanded,
                    "result_sha256": result_fingerprint(res),
                    "full_result_sha256": hashlib.sha256(repr(res).encode("utf-8")).hexdigest()})
    return out


def _child(day: int, scale: float, mode: str, limit: float, node_limit: int | None, reference: bool) -> dict:
    cmd = [sys.executable, str(Path(__file__).resolve()), "--one", str(day), str(scale), mode, str(limit),
           "-" if node_limit is None else str(node_limit), "ref" if reference else "cache"]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=REPO, timeout=limit + 600)
    if proc.returncode != 0:
        return {"day": day, "scale": scale, "mode": mode, "node_limit": node_limit, "reference": reference,
                "completed": False,
                "error": proc.stderr.strip().splitlines()[-1] if proc.stderr else f"exit {proc.returncode}"}
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _fmt_s(x: float) -> str:
    if x < 1:
        return f"{x * 1000:.1f} ms"
    if x < 120:
        return f"{x:.1f} s"
    if x < 7200:
        return f"{x / 60:.1f} min"
    return f"{x / 3600:.1f} h"


def _run_label(r: dict) -> str:
    name = MODE_NAMES[r["mode"]]
    if r.get("node_limit") is not None and r["mode"] != "greedy":
        name += f", limit {r['node_limit']}"
    return name + (", reference" if r.get("reference") else "")


def per_day_estimates(results: list[dict]) -> dict[tuple, tuple[float, bool]]:
    """Seconds per simulated day per (mode, node limit, reference, scale), mean over days.

    Contract
        results: dicts of run_one. Returns {(mode, node_limit, reference, scale): (seconds,
        lower_bound)}; runs with an error are left out.
    Invariants
        A run stopped by the wall-time limit is extrapolated linearly in simulation time
        (wall · H / sim_time) and marks the estimate as a lower bound (the backlog grows
        during the day); a stopped run with sim_time 0 gives inf.
    References: SPEC_A2 §9.2; D-25
    """
    est: dict[tuple, list[float]] = {}
    lower: dict[tuple, bool] = {}
    for r in results:
        if "wall_s" not in r or r.get("error"):
            continue
        key = (r["mode"], r.get("node_limit"), bool(r.get("reference")), r["scale"])
        if r["completed"]:
            est.setdefault(key, []).append(r["wall_s"])
        else:
            frac = r["sim_time"] / H
            est.setdefault(key, []).append(r["wall_s"] / frac if frac > 0 else math.inf)
            lower[key] = True
    return {k: (sum(v) / len(v), lower.get(k, False)) for k, v in est.items()}


def report(results: list[dict], limit: float, jobs: int, cmd: str) -> str:
    """Markdown report: one row per run, seconds per day, and core-hours for SPEC_A2 §9.

    Contract
        results: dicts of run_one; limit: the wall-time limit in s; jobs: runs in parallel;
        cmd: the command line. Returns Markdown text.
    Invariants
        A run stopped by the limit is extrapolated linearly (per_day_estimates) and marked
        "≥". Core-hours = seconds per day × day-runs / 3600 per scale; elapsed hours with P
        parallel jobs = core-hours / P (ideal, no contention). A scale without a measurement
        uses the scale 1.0 value.
    References: SPEC_A2 §9.1, §9.5, §9.6; D-25
    """
    lines = ["# A2 runtime measurement", "", f"Command: `{cmd}`", "",
             f"Setting: seed {SEED}, split {SPLIT}, `--after-job on-site`, Δ = 15 s, H = 43 200 s; "
             f"generator source; `simulate_day` only (no validator, no statistics). Wall-time limit "
             f"{limit:.0f} s per run; {jobs} runs in parallel, one process each.", "",
             "| day | scale | run | completed | wall time | sim time reached (s) | planner calls | "
             "call p50 / p99 / max | calls at node limit | CSP nodes | pending max / mean | "
             "peak RSS | result SHA-256 (first 12) |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        if "wall_s" not in r:
            lines.append(f"| {r['day']} | {r['scale']} | {_run_label(r)} | error: {r.get('error')} |" + " |" * 9)
            continue
        status = "yes" if r["completed"] else ("no: " + r["error"] if r.get("error") else "no (stopped)")
        lines.append(
            f"| {r['day']} | {r['scale']} | {_run_label(r)} | {status} | {_fmt_s(r['wall_s'])} | "
            f"{r['sim_time']:.0f} | {r['planner_calls']} | {_fmt_s(r['call_p50_s'])} / "
            f"{_fmt_s(r['call_p99_s'])} / {_fmt_s(r['call_max_s'])} | {r['limit_hits']} "
            f"({100 * r['limit_hit_share']:.1f} %) | {r['csp_nodes']} | {r['max_pending']} / "
            f"{r['mean_pending']:.1f} | {r['peak_rss_mb']:.0f} MB | {r.get('result_sha256', '-')[:12]} |")
    per_day = per_day_estimates(results)
    variants = sorted({k[:3] for k in per_day}, key=lambda v: (v[0], v[1] or 0, v[2]))
    scales = sorted({k[3] for k in per_day})
    lines += ["", "## Seconds per simulated day (mean over the days measured)", "",
              "| run | " + " | ".join(f"scale {sc}" for sc in scales) + " |", "|---|" + "---|" * len(scales)]
    for v in variants:
        lab = _run_label({"mode": v[0], "node_limit": v[1], "reference": v[2]})
        cells = []
        for sc in scales:
            e = per_day.get(v + (sc,))
            cells.append("n/a" if e is None else ("≥ " if e[1] else "") + _fmt_s(e[0]))
        lines.append(f"| {lab} | " + " | ".join(cells) + " |")
    total_runs = sum(sum(c.values()) for _, c in SPEC9_RUNS)
    lines += ["", f"## Core-hours for the runs of SPEC_A2 §9 ({total_runs} day-runs)", "",
              "Day-runs: " + "; ".join(f"{n} = {sum(c.values())}" for n, c in SPEC9_RUNS) + ". "
              "Core-hours = seconds per day × day-runs; elapsed hours with P jobs = core-hours / P "
              "(ideal). The team CSP is the default planner of every §9 system; the A1 kernels are "
              "its proxy until the team kernels can be measured (its domains also hold pairs, so "
              "it is expected to be slower).", "",
              "| run | core-hours | elapsed, 1 job | elapsed, 6 jobs | elapsed, 12 jobs |",
              "|---|---|---|---|---|"]
    for v in variants:
        tot, lb = 0.0, False
        for _, counts in SPEC9_RUNS:
            for sc, c in counts.items():
                e = per_day.get(v + (sc,)) or per_day.get(v + (1.0,)) or (math.inf, False)
                tot += c * e[0] if c else 0.0
                lb = lb or (e[1] and c > 0)
        pre = "≥ " if lb else ""
        ch = tot / 3600
        lab = _run_label({"mode": v[0], "node_limit": v[1], "reference": v[2]})
        lines.append(f"| {lab} | {pre}{ch:.1f} | {pre}{_fmt_s(tot)} | {pre}{_fmt_s(tot / 6)} | "
                     f"{pre}{_fmt_s(tot / 12)} |")
    rss = [r["peak_rss_mb"] for r in results if "peak_rss_mb" in r]
    if rss:
        lines += ["", f"Peak resident memory per run: max {max(rss):.0f} MB (12 jobs need about "
                      f"12 × that)."]
    return "\n".join(lines) + "\n"


def build_jobs(days: list[int], scales: list[float], modes: list[str], node_limits: list[int | None],
               reference: bool) -> list[tuple]:
    """The runs of one invocation: (day, scale, mode, node_limit, reference).

    Contract
        Returns one tuple per run in the order mode, node limit, scale, day. The CSP modes
        ("a1", "team") run once per node limit; "greedy" once, with node_limit None.
    Invariants
        build_jobs([0], [1.0], ["a1", "greedy"], [50, 200], False) ->
        [(0, 1.0, "a1", 50, False), (0, 1.0, "a1", 200, False), (0, 1.0, "greedy", None, False)].
    References: D-25
    """
    out = []
    for m in modes:
        for nl in (node_limits if m != "greedy" else [None]):
            for sc in scales:
                for d in days:
                    out.append((d, sc, m, nl, reference))
    return out


def main(argv: list[str] | None = None) -> int:
    """Run the measurements in parallel child processes and write the Markdown report.

    Contract
        argv: command line (None = sys.argv[1:]). Returns 0. With "--one DAY SCALE MODE LIMIT
        NODE_LIMIT ref|cache" it runs a single measurement and prints its JSON (child mode;
        NODE_LIMIT "-" = Config default).
    Invariants
        Default: days 0 and 1, scales 1.0 and 1.3, modes a1 and greedy, the Config node limit,
        limit 900 s, 2 parallel runs (the machine has 7.5 GB of RAM).
    References: SPEC_A2 §9.2, §9.6; D-25
    """
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "--one":
        day, scale, mode, limit = int(argv[1]), float(argv[2]), argv[3], float(argv[4])
        nl = None if argv[5] == "-" else int(argv[5])
        print(json.dumps(run_one(day, scale, mode, limit, nl, argv[6] == "ref")))
        return 0
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, nargs="+", default=[0, 1])
    ap.add_argument("--scales", type=float, nargs="+", default=[1.0, 1.3])
    ap.add_argument("--modes", nargs="+", choices=tuple(MODE_NAMES), default=["a1", "greedy"])
    ap.add_argument("--csp-node-limit", type=int, nargs="+", default=None,
                    help="one or more csp_node_limit values (D-25 (3)); default: the Config value")
    ap.add_argument("--reference", action="store_true", help="uncached schedule evaluation (D-25 (2))")
    ap.add_argument("--limit", type=float, default=900.0)
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--out", type=Path, default=REPO / "outputs" / "a2_timing.md")
    ns = ap.parse_args(argv)
    jobs = build_jobs(ns.days, ns.scales, ns.modes, ns.csp_node_limit or [None], ns.reference)
    with ThreadPoolExecutor(max_workers=ns.jobs) as pool:
        results = list(pool.map(lambda j: _child(j[0], j[1], j[2], ns.limit, j[3], j[4]), jobs))
    for r in results:
        print(json.dumps(r))
    ns.out.parent.mkdir(parents=True, exist_ok=True)
    ns.out.write_text(report(results, ns.limit, min(ns.jobs, len(jobs)),
                             "python src/experiments/timing.py " + " ".join(argv)), encoding="utf-8")
    (ns.out.with_suffix(".json")).write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {ns.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

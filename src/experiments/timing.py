"""Runtime measurement of simulate_day on generated days (M1, portion 8). Harness only.

    python src/experiments/timing.py [--days 0 1] [--scales 1.0 1.3] [--modes a1 greedy]
                                     [--limit 1800] [--jobs 8] [--out outputs/a2_timing.md]

Each run is one evaluation day (seed 73) from ``release.GeneratorSource``, ``--after-job
on-site``, simulated with ``simulate_day`` directly (the A2 validator does not exist yet, so no
statistics are computed). Modes: ``a1`` = ``--a1-kernels`` (A1 CSP kernels), ``greedy`` =
``--planner greedy`` (team greedy, OQ-45), ``team`` = the team CSP (STUDENT kernels). Every run is
a separate process; a run is stopped after ``--limit`` seconds of wall time and reports the
simulation time it reached. Per run: wall time, planner calls, pending incidents per call (max,
mean), CSP calls that hit ``csp_node_limit``, the largest team domain. The report extrapolates to
the runs of SPEC_A2 §9 and is written to ``--out``.
"""
from __future__ import annotations

import argparse
import json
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
MODE_NAMES = {"a1": "--a1-kernels", "greedy": "--planner greedy", "team": "team CSP (default)"}


class _Stop(Exception):
    pass


class _Spy:
    """Planner wrapper that records the size of every problem (no influence on the plan)."""

    def __init__(self, inner, mode: str) -> None:
        self.inner = inner
        self.mode = mode
        self.calls = 0
        self.pending: list[int] = []
        self.max_team_domain = 0
        self.max_a1_domain = 0
        self.limit_hits = 0
        self.max_call_s = 0.0
        self.last_now = 0.0

    def __call__(self, p):
        self.calls += 1
        self.last_now = p.now
        self.pending.append(len(p.incidents))
        self.max_team_domain = max([self.max_team_domain] + [len(v) for v in p.team_domains.values()])
        self.max_a1_domain = max([self.max_a1_domain] + [len(v) for v in p.domains.values()])
        t0 = time.perf_counter()
        out = self.inner(p)
        self.max_call_s = max(self.max_call_s, time.perf_counter() - t0)
        msgs = getattr(self.inner, "messages", None) or []
        if self.mode == "a1" and msgs and any("optimal=no" in m for m in msgs if m.startswith(f"t={p.now:g}: CSP")):
            self.limit_hits += 1
        return out

    def __getattr__(self, name):
        return getattr(self.inner, name)


def run_one(day: int, scale: float, mode: str, limit: float) -> dict:
    """Simulate one evaluation day and return the measurements (runs inside the child process).

    Contract
        day: evaluation day index (seed 73); scale: demand scale; mode: "a1", "greedy" or
        "team"; limit: wall-time limit in s (SIGALRM). Returns a JSON-serialisable dict.
    Invariants
        The planner sees exactly what simulate_day gives it; the spy only measures.
        "completed" is False if the limit stopped the run; "sim_time" is then the decision
        time of the last planner call.
    References: SPEC_A2 §4, §9.2; A-24, A-29
    """
    from erp.afterjob import policy_for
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

    cfg = Config(kernels="a1" if mode == "a1" else "team", planner="greedy" if mode == "greedy" else "csp")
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
        res = simulate_day(s, net, cfg, spy, router, source, policy_for("on-site"))
    except _Stop:
        completed = False
    except NotImplementedError as exc:
        completed, error = False, f"NotImplementedError({exc})"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    wall = time.perf_counter() - t_start
    pend = spy.pending
    out = {
        "day": day, "scale": scale, "mode": mode, "completed": completed, "error": error,
        "wall_s": wall, "sim_time": cfg.day_end if completed else spy.last_now,
        "planner_calls": spy.calls, "max_pending": max(pend, default=0),
        "mean_pending": (sum(pend) / len(pend)) if pend else 0.0,
        "limit_hits": spy.limit_hits if mode == "a1" else int(getattr(inner, "limit_hits", 0)),
        "max_team_domain": spy.max_team_domain, "max_a1_domain": spy.max_a1_domain,
        "max_call_s": spy.max_call_s,
    }
    if res is not None:
        out.update({"n_released": len(res.released), "n_entries": len(res.assignments),
                    "n_unhandled": len(res.unhandled), "csp_nodes": res.csp_nodes_expanded})
    return out


def _child(day: int, scale: float, mode: str, limit: float) -> dict:
    cmd = [sys.executable, str(Path(__file__).resolve()), "--one", str(day), str(scale), mode, str(limit)]
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=REPO, timeout=limit + 600)
    if proc.returncode != 0:
        return {"day": day, "scale": scale, "mode": mode, "completed": False,
                "error": proc.stderr.strip().splitlines()[-1] if proc.stderr else f"exit {proc.returncode}"}
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _fmt_s(x: float) -> str:
    if x < 120:
        return f"{x:.1f} s"
    if x < 7200:
        return f"{x / 60:.1f} min"
    return f"{x / 3600:.1f} h"


def report(results: list[dict], limit: float, jobs: int, cmd: str) -> str:
    """Markdown report: one row per run, then the extrapolation to the runs of SPEC_A2 §9.

    Contract
        results: dicts of run_one; limit: the wall-time limit in s; jobs: runs in parallel;
        cmd: the command line. Returns Markdown text.
    Invariants
        A run stopped by the limit is extrapolated linearly in simulation time
        (wall · H / sim_time) and marked as a lower bound.
    References: SPEC_A2 §9.1, §9.5, §9.6
    """
    import math
    lines = ["# A2 M1 runtime measurement", "", f"Command: `{cmd}`", "",
             f"Setting: seed {SEED}, split {SPLIT}, `--after-job on-site`, Δ = 15 s, H = 43 200 s, "
             f"default `csp_node_limit` (200 000); generator source; `simulate_day` only (no validator, "
             f"no statistics). Wall-time limit {limit:.0f} s per run; {jobs} runs in parallel, one "
             f"process each (16-core machine).", "",
             "| day | scale | mode | completed | wall time | sim time reached (s) | planner calls | "
             "pending per call max / mean | CSP calls at node limit | largest team domain | "
             "largest A1 domain | slowest call |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        if "wall_s" not in r:
            lines.append(f"| {r['day']} | {r['scale']} | {MODE_NAMES[r['mode']]} | error: {r.get('error')} |"
                         + " |" * 8)
            continue
        lines.append(
            f"| {r['day']} | {r['scale']} | {MODE_NAMES[r['mode']]} | {'yes' if r['completed'] else 'no'} | "
            f"{_fmt_s(r['wall_s'])} | {r['sim_time']:.0f} | {r['planner_calls']} | "
            f"{r['max_pending']} / {r['mean_pending']:.2f} | {r['limit_hits']} | {r['max_team_domain']} | "
            f"{r['max_a1_domain']} | {_fmt_s(r['max_call_s'])} |")
    # per (mode, scale): estimated seconds per day
    est: dict[tuple[str, float], list[float]] = {}
    lower: dict[tuple[str, float], bool] = {}
    for r in results:
        if "wall_s" not in r or r.get("error"):
            continue
        key = (r["mode"], r["scale"])
        if r["completed"]:
            est.setdefault(key, []).append(r["wall_s"])
        else:
            frac = r["sim_time"] / 43_200.0
            est.setdefault(key, []).append(r["wall_s"] / frac if frac > 0 else math.inf)
            lower[key] = True
    per_day = {k: sum(v) / len(v) for k, v in est.items()}
    lines += ["", "## Seconds per simulated day (mean of days 0 and 1)", "",
              "| mode | scale 1.0 | scale 1.3 |", "|---|---|---|"]
    for mode in sorted({k[0] for k in per_day}):
        cells = []
        for sc in (1.0, 1.3):
            v = per_day.get((mode, sc))
            cells.append("n/a" if v is None else ("≥ " if lower.get((mode, sc)) else "") + _fmt_s(v))
        lines.append(f"| {MODE_NAMES[mode]} | " + " | ".join(cells) + " |")
    # SPEC_A2 §9: day-runs per scale
    runs = [("Baseline (§9.6 step 2): B-onsite + B-return", {1.0: 60, 1.3: 60}),
            ("Forecast evaluation (§9.6 step 4): on-site + return + forecast", {1.0: 90, 1.3: 90}),
            ("Ablations 1-6 (§9.5), 30 days at scale 1.0 each", {1.0: 180, 1.3: 0})]
    lines += ["", "## Extrapolation to the runs of SPEC_A2 §9 (30 days per system)", "",
              "Day-runs: baseline 2 systems × 30 days × 2 scales = 120; forecast evaluation (step 4 "
              "re-runs on-site and return next to forecast) 3 × 30 × 2 = 180; ablations 1-6: 6 × 30 = "
              "180 (scale 1.0). Times are sequential (one process); with P parallel processes divide "
              "by about P. The team CSP (default planner) is not measured: its STUDENT kernels do not "
              "exist yet; its domains also contain pairs (largest team domain above), so the A1-kernel "
              "time is a lower-bound proxy, and the greedy time a floor.", "",
              "| runs | day-runs | " + " | ".join(f"{MODE_NAMES[m]}" for m in sorted({k[0] for k in per_day})) + " |",
              "|---|---|" + "---|" * len({k[0] for k in per_day})]
    for name, counts in runs:
        n = sum(counts.values())
        cells = []
        for mode in sorted({k[0] for k in per_day}):
            tot, lb = 0.0, False
            for sc, c in counts.items():
                v = per_day.get((mode, sc))
                if v is None:
                    v = per_day.get((mode, 1.0), math.inf)
                tot += c * v
                lb = lb or lower.get((mode, sc), False)
            cells.append(("≥ " if lb else "") + _fmt_s(tot))
        lines.append(f"| {name} | {n} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Run the measurements in parallel child processes and write the Markdown report.

    Contract
        argv: command line (None = sys.argv[1:]). Returns 0. With "--one DAY SCALE MODE LIMIT"
        it runs a single measurement and prints its JSON (child mode).
    Invariants
        Default: days 0 and 1, scales 1.0 and 1.3, modes a1 and greedy = 8 runs, limit 1800 s.
    References: SPEC_A2 §9.2, §9.6
    """
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "--one":
        day, scale, mode, limit = int(argv[1]), float(argv[2]), argv[3], float(argv[4])
        print(json.dumps(run_one(day, scale, mode, limit)))
        return 0
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, nargs="+", default=[0, 1])
    ap.add_argument("--scales", type=float, nargs="+", default=[1.0, 1.3])
    ap.add_argument("--modes", nargs="+", choices=tuple(MODE_NAMES), default=["a1", "greedy"])
    ap.add_argument("--limit", type=float, default=1800.0)
    ap.add_argument("--jobs", type=int, default=8)
    ap.add_argument("--out", type=Path, default=REPO / "outputs" / "a2_timing.md")
    ns = ap.parse_args(argv)
    jobs = [(d, sc, m) for m in ns.modes for sc in ns.scales for d in ns.days]
    with ThreadPoolExecutor(max_workers=ns.jobs) as pool:
        results = list(pool.map(lambda j: _child(j[0], j[1], j[2], ns.limit), jobs))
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

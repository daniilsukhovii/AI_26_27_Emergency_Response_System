"""Hand-made A2 allocation problems (SPEC_A2 §10.3, §10.4). A new file, so that the A1
tests/fixtures.py stays unchanged (SPEC_A2 §1.3)."""
from __future__ import annotations

import csv
import math
import random
from pathlib import Path

from erp.allocation import compute_team_domains
from erp.model import AllocationProblem, ResponderSnapshot, natural_key, order_key
from tests.fixtures import inc, matrix_travel
from tests.reference import floyd_warshall

# SPEC_A2 §10.3: nodes A, B, C, D, X, Y; every pair not listed is unreachable.
TS_MATRIX = {("A", "X"): 100, ("B", "X"): 250, ("C", "X"): 50, ("X", "Y"): 300, ("D", "Y"): 50,
             ("A", "Y"): 350, ("D", "X"): 400, ("X", "A"): 100, ("X", "B"): 250}


def tsnap(id_, position, caps, free_at=0.0, start=None, duty=None, duty_index=None, type_="Unit"):
    return ResponderSnapshot(id=id_, capabilities=frozenset(caps),
                             start_location=start if start is not None else position,
                             position=position, free_at=free_at, type=type_, duty=duty,
                             duty_index=duty_index)


def team_problem(incidents, responders, matrix, now=0.0, after_job="on-site", day_end=math.inf,
                 duty_rule="overtime") -> AllocationProblem:
    """AllocationProblem with an explicit travel matrix; domains as in build_problem."""
    incs = tuple(sorted(incidents, key=order_key))
    resps = tuple(sorted(responders, key=lambda r: natural_key(r.id)))
    travel = matrix_travel(matrix)
    tdom = compute_team_domains(now, incs, resps, travel, day_end, duty_rule)
    return AllocationProblem(now=now, incidents=incs, responders=resps,
                             domains={k: tuple(t[0] for t in v if len(t) == 1) for k, v in tdom.items()},
                             travel=travel, after_job=after_job, team_domains=tdom, day_end=day_end,
                             duty_rule=duty_rule)


def ts_responders(r1_duty=None):
    return [tsnap("R1", "A", {"Med"}, duty=r1_duty), tsnap("R2", "B", {"Rescue"}),
            tsnap("R3", "C", {"Med", "Rescue"}, free_at=2000.0), tsnap("R4", "D", {"Security"})]


def ts_i1():
    return inc("I1", "X", "Critical", 300, "Med;Rescue", 0, 600)


def ts_i2():
    return inc("I2", "Y", "High", 1000, "Med;Security", 0, 400)


def t_ts1_problem(after_job="on-site", extra=()):
    return team_problem([ts_i1(), *extra], ts_responders(), TS_MATRIX, after_job=after_job)


def t_ts3_problem():
    return team_problem([ts_i1(), ts_i2()], ts_responders(), TS_MATRIX)


def random_team_problem(seed: int, n_incidents: int | None = None, n_responders: int | None = None):
    """Seeded random team instance: <= 5 incidents, <= 5 responders, 1-2 skills per incident,
    always on duty (duty None). Travel = shortest-path closure of a random directed graph."""
    rng = random.Random(seed)
    nodes = [f"L{k}" for k in range(1, 7)]
    edges = {(u, v): float(rng.randint(1, 30)) for u in nodes for v in nodes
             if u != v and rng.random() < 0.45}
    matrix = floyd_warshall(nodes, edges)
    skills = ["a", "b", "c"]
    n_i = n_incidents if n_incidents is not None else rng.randint(1, 5)
    n_r = n_responders if n_responders is not None else rng.randint(1, 5)
    now = float(rng.randint(0, 20))
    responders = []
    for k in range(1, n_r + 1):
        caps = [c for c in skills if rng.random() < 0.45] or [rng.choice(skills)]
        free_at = now if rng.random() < 0.6 else now + rng.randint(1, 30)
        responders.append(tsnap(f"R{k}", rng.choice(nodes), caps, free_at, start=rng.choice(nodes)))
    incidents = []
    for k in range(1, n_i + 1):
        ts = float(rng.randint(0, int(now)))
        req = rng.sample(skills, rng.choice([1, 2]))
        incidents.append(inc(f"I{k}", rng.choice(nodes), rng.choice(["Critical", "High", "Medium", "Low"]),
                             ts + rng.randint(5, 70), ";".join(req), ts, float(rng.randint(0, 20))))
    finite = {k: v for k, v in matrix.items() if math.isfinite(v) and k[0] != k[1]}
    return team_problem(incidents, responders, finite, now=now,
                        after_job=rng.choice(["on-site", "return"]))


# ------------------------------------------------------------------ A2 scenario folders (pipeline)

GENERATED = Path(__file__).resolve().parent.parent / "data" / "generated"
EVAL_DAY0 = GENERATED / "s73_eval_x1.0" / "Scenario1"          # seed 73, evaluation, day 0


def write_shifts(directory: Path, rows) -> None:
    with (directory / "shifts.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["responder_id", "shift_start", "shift_end"])
        w.writerows(rows)


def write_a2_scenario(directory: Path, nodes, roads, responders, incidents, shifts) -> Path:
    """The 7 A1 files plus shifts.csv (A2 profile)."""
    from tests.fixtures import write_scenario
    d = write_scenario(directory, nodes, roads, responders, incidents)
    write_shifts(d, shifts)
    return d


def ts_graph():
    """Roads whose distance / speed equal the travel times of SPEC_A2 §10.3 (speed 10 m/s);
    all nodes at (0, 0), so the A* heuristic is 0."""
    from tests.fixtures import node, road
    nodes = [node(n, 0, 0) for n in ("A", "B", "C", "D", "X", "Y")]
    roads = [road(u, v, 10.0 * t) for (u, v), t in TS_MATRIX.items()]
    return nodes, roads


def pipeline_cfg(**kw):
    """SPEC_A2 §10: numeric pipeline fixtures use use_bayes = use_hmm = False (weight = distance / speed)."""
    from erp.config import Config
    return Config(use_bayes=False, use_hmm=False, **kw)


def run_day(d: Path, cfg=None, planner: str = "greedy", spy=None, source=None):
    """Load a scenario folder and run simulate_day with CSV replay (harness: reads incidents.csv).
    planner: "greedy" (team greedy, infra only) or "csp" (team CSP, STUDENT kernels)."""
    from erp.afterjob import policy_for
    from erp.csp_team import team_csp_planner
    from erp.greedy import greedy_team_planner
    from erp.io_load import load_scenario
    from erp.replay import CsvReplaySource
    from erp.roadnet import build_network
    from erp.simulate import simulate_day
    from tests.fixtures import reference_router
    cfg = cfg or pipeline_cfg()
    s = load_scenario(d)
    net = build_network(s, cfg)
    pl = greedy_team_planner(cfg) if planner == "greedy" else team_csp_planner(cfg)
    if spy is not None:
        pl = spy(pl)
    src = source if source is not None else CsvReplaySource(s.incidents)
    res = simulate_day(s, net, cfg, pl, reference_router(net), src, policy_for(cfg.after_job))
    return s, net, res


class PlannerSpy:
    """Records every AllocationProblem; forwards attributes of the inner planner."""

    def __init__(self, inner):
        self.inner = inner
        self.problems = []

    def __call__(self, p):
        self.problems.append(p)
        return self.inner(p)

    def __getattr__(self, name):
        return getattr(self.inner, name)


class SourceSpy:
    """Records (t, released ids) of every release_until call."""

    def __init__(self, inner):
        self.inner = inner
        self.calls = []

    def release_until(self, t):
        out = self.inner.release_until(t)
        self.calls.append((t, [(i.id, i.timestamp) for i in out]))
        return out

    def next_timestamp_after(self, t):
        return self.inner.next_timestamp_after(t)

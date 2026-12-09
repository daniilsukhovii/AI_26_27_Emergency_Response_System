"""Hand-made A2 allocation problems (SPEC_A2 §10.3, §10.4). A new file, so that the A1
tests/fixtures.py stays unchanged (SPEC_A2 §1.3)."""
from __future__ import annotations

import math
import random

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

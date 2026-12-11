"""Entry point: python src/run.py --scenario data/Scenarios/Scenario1 [options]  (SPEC §5.15).

Writes plan.json and statistics.txt into the output directory.
Exit codes: 0 = OK, 1 = plan has validation errors (files are still written), 2 = input error.

A2 (SPEC_A2 §8.4): ``--scenario DIR`` replays incidents.csv (CSV replay); ``--generator --seed N
--split S --day K [--demand-scale X]`` takes the incidents from the generator source. The profile
follows from shifts.csv (SPEC_A2 §0.2). In the A1 profile the A1 validator functions are used and
statistics.txt is byte-identical to A1; in the A2 profile the ``_a2`` validator entry points are
used and the A2 block is added. Every run also writes metrics.json (SPEC_A2 §8.3). This module is
harness: the generator arguments exist here and in ``erp.release`` only (A-30 b).
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, replace
from pathlib import Path

from erp.afterjob import policy_for
from erp.config import Config, add_m2_arguments, build_arg_parser, config_from_namespace
from erp.csp import csp_planner
from erp.csp_team import team_csp_planner
from erp.greedy import greedy_planner, greedy_team_planner
from erp.io_load import InputError, load_scenario, load_static_inputs
from erp.model import Issue, Scenario, TeamPlanner, natural_key
from erp.output import (
    a2_block, format_statistics, metrics_dict, metrics_to_json, write_plan, write_statistics, write_text,
)
from erp.release import DEFAULT_GENERATOR_DIR, GeneratorSource
from erp.replay import CsvReplaySource, IncidentSource
from erp.roadnet import RoadNetwork, build_network
from erp.routing import RouteCache
from erp.search import astar
from erp.simulate import SimulationResult, as_team_planner, simulate_day
from erp.stats import Statistics, StatisticsA2, compute_statistics, compute_statistics_a2, outcomes_from_timeline
from erp.validate import (
    dijkstra_all, load_plan_json, reconstruct_timeline, reconstruct_timeline_a2, validate_plan,
    validate_plan_a2,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CITY = REPO_ROOT / "data" / "a2_package" / "city"
SPLITS = ("training", "validation", "evaluation")            # [P-README]


@dataclass(frozen=True)
class RunResult:
    scenario: Scenario
    network: RoadNetwork
    simulation: SimulationResult
    statistics: Statistics
    issues: tuple[Issue, ...]
    plan_path: Path
    statistics_path: Path
    metrics_path: Path | None = None
    statistics_a2: StatisticsA2 | None = None
    warnings: tuple[str, ...] = ()

    @property
    def exit_code(self) -> int:
        return 1 if any(i.severity == "error" for i in self.issues) else 0


def make_planner(cfg: Config) -> TeamPlanner:
    """The planner of a run: team CSP (default) or team greedy; A1 kernels with --a1-kernels.

    Contract
        cfg: kernels ("team" / "a1") and planner ("csp" / "greedy"). Returns a team planner
        (A1 planners wrapped with as_team_planner). Never raises.
    Invariants
        team + csp -> team_csp_planner (STUDENT kernels of csp_team.py); team + greedy ->
        greedy_team_planner; a1 + csp -> csp_planner (A1 kernels); a1 + greedy -> greedy_planner.
    References: SPEC_A2 §5.4, §5.5, §5.6, §8.4; A-32, OQ-45, OQ-47
    """
    if cfg.kernels == "a1":
        return as_team_planner(csp_planner(cfg) if cfg.planner == "csp" else greedy_planner(cfg))
    return team_csp_planner(cfg) if cfg.planner == "csp" else greedy_team_planner(cfg)


def dijkstra_travel(net: RoadNetwork):
    """Travel times u -> v from the validator's own Dijkstra, memoised per source node.

    Contract
        net: the road network. Returns travel(u, v) in s (inf = unreachable). Never raises
        for nodes of the network.
    Invariants
        Used only for the validator's station travel times in forecast mode (SPEC_A2 §6.7,
        §7.1), so the validator never uses the planner's router.
    References: SPEC_A2 §6.7, §7.1
    """
    cache: dict = {}

    def travel(u, v) -> float:
        if u not in cache:
            cache[u] = dijkstra_all(net, u)
        return cache[u].get(v, float("inf"))
    return travel


def _pipeline(s: Scenario, source: IncidentSource, out_dir: Path, cfg: Config,
              from_generator: bool, warnings: tuple[str, ...]) -> RunResult:
    net = build_network(s, cfg)
    router = RouteCache(net, astar)
    planner = make_planner(cfg)
    validator_policy = None
    if cfg.after_job == "forecast":                        # M2 (SPEC_A2 §6.7, §7.1 item 3)
        from erp import forecast as fc                     # harness: loads the frozen model
        if s.shifts is None:
            raise InputError("I027", "--after-job forecast needs an A2 day (shifts.csv)")
        setup = fc.load_forecast(cfg, s)
        cfg = replace(cfg, model_digest=setup.digest)
        log = fc.ReleaseLog(source)
        source = log                                       # type: ignore[assignment]
        policy = fc.station_policy(fc.chooser_for(setup, s, router.travel_time, cfg.forecast_skill_weight),
                                   log.before)
        validator_policy = fc.validator_policy(
            fc.chooser_for(setup, s, dijkstra_travel(net), cfg.forecast_skill_weight))
    else:
        policy = policy_for(cfg.after_job)
    sim = simulate_day(s, net, cfg, planner, router, source, policy)

    out_dir = Path(out_dir)
    plan_path = out_dir / "plan.json"
    stats_path = out_dir / "statistics.txt"
    metrics_path = out_dir / "metrics.json"
    write_plan(plan_path, sim.assignments)

    if s.shifts is None:                                   # A1 profile: A1 validator, A1 output
        if cfg.validate:
            _, timeline, issues = validate_plan(s, net, cfg, load_plan_json(plan_path))
        else:
            timeline, _ = reconstruct_timeline(s, net, cfg, list(sim.assignments))
            issues = []
        st = compute_statistics(s, timeline, sim.unhandled)
        write_statistics(stats_path, format_statistics(st, cfg, net, issues))
        st2 = compute_statistics_a2(s.incidents, outcomes_from_timeline(s, timeline), sim.unhandled, {})
    else:                                                  # A2 profile: _a2 entry points
        if from_generator:                                 # the validator gets the released incidents
            s = replace(s, incidents=tuple(sorted(sim.released, key=lambda i: (i.timestamp, natural_key(i.id)))))
        if cfg.validate:
            _, timeline, outcomes, overtime, issues = validate_plan_a2(
                s, net, cfg, load_plan_json(plan_path), after_job_policy=validator_policy)
        else:
            timeline, outcomes, overtime, _ = reconstruct_timeline_a2(
                s, net, cfg, list(sim.assignments), after_job_policy=validator_policy)
            issues = []
        st2 = compute_statistics_a2(s.incidents, outcomes, sim.unhandled, overtime)
        st = st2.base
        write_statistics(stats_path, format_statistics(st, cfg, net, issues, a2_block(st2, cfg)))
    metrics = metrics_dict(st2, sim.planner_calls, sim.csp_nodes_expanded, sim.csp_all_optimal, sim.moves,
                           issues if cfg.validate else None)
    if cfg.after_job == "forecast":                        # M2 only; the M1 metrics.json is unchanged
        metrics["forecast_decisions"] = sim.forecast_decisions
        metrics["forecast_away"] = sim.forecast_away
    write_text(metrics_path, metrics_to_json(metrics))
    return RunResult(s, net, sim, st, tuple(issues), plan_path, stats_path, metrics_path, st2, warnings)


def run_scenario(scenario_dir: Path, out_dir: Path, cfg: Config) -> RunResult:
    """Production pipeline (always the student kernels): beliefs -> network -> simulation ->
    plan.json -> validation of the written file -> statistics.txt. Raises InputError."""
    s = load_scenario(scenario_dir, cfg.day_end)
    return _pipeline(s, CsvReplaySource(s.incidents), out_dir, cfg, False, s.warnings)


def run_generator(seed: int, split: str, day: int, demand_scale: float, out_dir: Path, cfg: Config,
                  city_dir: Path | None = None, generator_dir: Path | None = None) -> RunResult:
    """Pipeline of run_scenario with incidents from the generator source (harness).

    Contract
        seed, split, day, demand_scale: the generator arguments of one day (they only reach
        GeneratorSource); out_dir: output folder; cfg: the configuration; city_dir: the fixed
        city (default data/a2_package/city of the repository); generator_dir: the folder of
        incident_generator.py (default data/a2_package). Returns a RunResult; raises InputError
        (I0xx, exit code 2 in main) and ValueError for bad generator arguments.
    Invariants
        The plan and outputs equal run_scenario on the generated folder of the same day
        (T-REL-EQ). The validator and the statistics get the incidents released during the run.
    References: SPEC_A2 §2.4, §2.5, §8.4, §10.6; A-24, A-30
    """
    s = load_static_inputs(city_dir if city_dir is not None else DEFAULT_CITY, cfg.day_end)
    gdir = generator_dir if generator_dir is not None else DEFAULT_GENERATOR_DIR
    source = GeneratorSource(seed, split, day, demand_scale, gdir, cfg.day_end, nodes=s.nodes)
    res = _pipeline(s, source, out_dir, cfg, True, s.warnings)
    return replace(res, warnings=res.warnings + tuple(source.warnings))


@dataclass(frozen=True)
class RunArgs:
    """Parsed command line of run.py (harness only)."""
    cfg: Config
    out: Path
    scenario: Path | None
    seed: int | None = None
    split: str | None = None
    day: int | None = None
    demand_scale: float = 1.0
    city: Path | None = None
    generator_dir: Path | None = None


def build_run_parser() -> argparse.ArgumentParser:
    """The CLI parser of run.py: the flags of config.build_arg_parser plus the generator arguments.

    Contract
        Returns an ArgumentParser; parse errors exit with status 2.
    Invariants
        Generator arguments: --seed, --split, --day, --demand-scale (default 1.0), --city,
        --generator-dir; they are accepted only with --generator. M2 flags (add_m2_arguments):
        --after-job forecast, --model, --forecaster, --forecast-skill-weight.
    References: SPEC_A2 §8.4; SPEC §5.15
    """
    p = add_m2_arguments(build_arg_parser())
    g = p.add_argument_group("generator source (A2, with --generator)")
    g.add_argument("--seed", type=int, default=None)
    g.add_argument("--split", choices=SPLITS, default=None)
    g.add_argument("--day", type=int, default=None, metavar="K", help="zero-based day index")
    g.add_argument("--demand-scale", type=float, default=None)
    g.add_argument("--city", type=Path, default=None, help="default: data/a2_package/city")
    g.add_argument("--generator-dir", type=Path, default=None, help="default: data/a2_package")
    return p


def parse_run_args(argv: list[str] | None = None) -> RunArgs:
    """Parse the run.py command line of SPEC_A2 §8.4.

    Contract
        argv: arguments (None = sys.argv[1:]). Returns RunArgs. Invalid combinations exit with
        status 2: --generator without --seed / --split / --day, generator arguments with
        --scenario, --event-timing incident with --generator (OQ-39).
    Invariants
        Default --out: outputs/<scenario folder name> for --scenario (A1 rule) and
        outputs/generated_<split>_<day>_x<scale> for --generator, both relative to the working
        directory; --city / --generator-dir default to the repository folders.
    References: SPEC_A2 §8.4; SPEC §5.15; OQ-39
    """
    parser = build_run_parser()
    ns = parser.parse_args(argv)
    cfg = config_from_namespace(ns, parser)
    gen_args = (ns.seed, ns.split, ns.day, ns.demand_scale, ns.city, ns.generator_dir)
    if ns.scenario is not None:
        if any(a is not None for a in gen_args):
            parser.error("--seed/--split/--day/--demand-scale/--city/--generator-dir need --generator")
        out = ns.out if ns.out is not None else Path("outputs") / ns.scenario.resolve().name
        return RunArgs(cfg=cfg, out=out, scenario=ns.scenario)
    if ns.seed is None or ns.split is None or ns.day is None:
        parser.error("--generator needs --seed, --split and --day")
    scale = 1.0 if ns.demand_scale is None else float(ns.demand_scale)
    out = ns.out if ns.out is not None else Path("outputs") / f"generated_{ns.split}_{ns.day}_x{scale}"
    return RunArgs(cfg=cfg, out=out, scenario=None, seed=ns.seed, split=ns.split, day=ns.day,
                   demand_scale=scale, city=ns.city, generator_dir=ns.generator_dir)


def main(argv: list[str] | None = None) -> int:
    ra = parse_run_args(argv)
    try:
        if ra.scenario is not None:
            res = run_scenario(ra.scenario, ra.out, ra.cfg)
        else:
            res = run_generator(ra.seed, ra.split, ra.day, ra.demand_scale, ra.out, ra.cfg,  # type: ignore[arg-type]
                                ra.city, ra.generator_dir)
    except InputError as exc:
        print(f"input error {exc}", file=sys.stderr)
        return 2
    for w in res.warnings:
        print(f"warning {w}", file=sys.stderr)
    for i in res.issues:
        where = "" if i.entry is None else f" [entry {i.entry}]"
        print(f"{i.severity} {i.code}{where}: {i.message}", file=sys.stderr)
    st = res.statistics
    print(f"{res.scenario.name}: {st.n_handled}/{st.n_total} incidents handled, "
          f"{len(res.simulation.assignments)} assignments -> {res.plan_path}, {res.statistics_path}")
    return res.exit_code


if __name__ == "__main__":
    sys.exit(main())

"""Model parameters and CLI parsing (SPEC §5.1, §5.15; SPEC_A2 §1.1, §8.4).

The generator arguments of SPEC_A2 §8.4 are added to the parser by ``run.py`` (harness), so they
never appear in ``Config`` (SPEC_A2 §2.6, A-30 b).
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Mapping

from erp.model import LEVELS, Level

DEFAULT_TRAFFIC_MULTIPLIERS: Mapping[Level, float] = {"Low": 1.0, "Medium": 1.2, "High": 1.5}  # [D 7]

UNOBSERVED_TRAFFIC_MODES = ("initial", "neutral", "stationary")
AFTER_JOB_MODES = ("on-site", "return")
PLANNERS = ("csp", "greedy")
HMM_CONVENTIONS = ("pi_is_t1", "pi_is_t0")
KERNELS = ("team", "a1")                  # SPEC_A2 §1.1, A-32
DUTY_RULES = ("overtime", "strict")       # A-23 option 1 / option 2
EVENT_TIMINGS = ("tick", "incident")      # A-24 option 1 / option 2 (ablation, CSV only, OQ-39)
AFTER_JOB_MODES_M2 = AFTER_JOB_MODES + ("forecast",)   # M2: --after-job forecast (A-26, A-31)
FORECASTERS = ("mlp", "hourly", "persistence")         # M2: --forecaster (§6.7, §9.5)
SKILL_WEIGHTS = ("share", "none")                      # M2: --forecast-skill-weight (A-31 b / a)
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL_DIR = REPO_ROOT / "data" / "models" / "forecast"   # §6.8; resolved against the repo root


def _default_traffic_multipliers() -> dict[Level, float]:
    return dict(DEFAULT_TRAFFIC_MULTIPLIERS)


@dataclass(frozen=True)
class Config:
    tau: float = 0.5                                   # [D 5]
    congested_multiplier: float = 1.5                  # [A §3.3]
    traffic_multipliers: Mapping[Level, float] = field(default_factory=_default_traffic_multipliers)  # [D 7]
    unobserved_traffic: Literal["initial", "neutral", "stationary"] = "initial"  # OQ-2
    after_job: Literal["on-site", "return", "forecast"] = "on-site"   # [D 2]; forecast: M2
    planner: Literal["csp", "greedy"] = "csp"
    csp_node_limit: int = 200_000                      # ENG, anytime B&B guard
    hmm_init_convention: Literal["pi_is_t1", "pi_is_t0"] = "pi_is_t1"  # OQ-1
    validate: bool = True
    use_bayes: bool = True   # False: every road Open with P = 1 (e_mult = 1, nothing removed); ablation
    use_hmm: bool = True     # False: f_traffic = 1 for every road; ablation
    kernels: Literal["team", "a1"] = "team"                       # A-32: team kernels are the default
    duty_rule: Literal["overtime", "strict"] = "overtime"         # A-23
    event_timing: Literal["tick", "incident"] = "tick"            # A-24
    tick: float = 15.0                                            # s, Δ of A-24
    day_end: float = 43_200.0                                     # s, H of A-25 (12-hour day)
    # M2 (SPEC_A2 §1.1, §6, §8.4); only read with after_job = "forecast"
    forecaster: Literal["mlp", "hourly", "persistence"] = "mlp"
    model_dir: Path | None = None                                 # frozen model folder (§6.8)
    forecast_skill_weight: Literal["share", "none"] = "share"     # A-31 option 2 b / 2 a
    feature_window: float = 1_800.0                               # s, W of A-35
    forecast_horizon: float = 1_800.0                             # s, target window of A-33
    servable_window: float = 3_600.0                              # s, A-31
    model_digest: str = ""                                        # SHA-256 of the model files (§6.8), set by run.py

    def __post_init__(self) -> None:
        if not 0.0 < self.tau <= 1.0:
            raise ValueError(f"tau must be in (0, 1], got {self.tau}")
        if self.congested_multiplier < 1.0:
            raise ValueError("congested_multiplier must be >= 1 (A* heuristic admissibility, §6.6)")
        mult = dict(self.traffic_multipliers)
        if set(mult) != set(LEVELS):
            raise ValueError(f"traffic_multipliers must define exactly {LEVELS}, got {sorted(mult)}")
        for level, m in mult.items():
            if not m >= 1.0:   # also rejects NaN
                raise ValueError(f"traffic multiplier for {level} must be >= 1 (§6.6), got {m}")
        # store a private copy so callers cannot mutate the frozen config afterwards
        object.__setattr__(self, "traffic_multipliers", {lv: float(mult[lv]) for lv in LEVELS})
        if self.unobserved_traffic not in UNOBSERVED_TRAFFIC_MODES:
            raise ValueError(f"unobserved_traffic must be one of {UNOBSERVED_TRAFFIC_MODES}")
        if self.after_job not in AFTER_JOB_MODES_M2:
            raise ValueError(f"after_job must be one of {AFTER_JOB_MODES_M2}")
        if self.planner not in PLANNERS:
            raise ValueError(f"planner must be one of {PLANNERS}")
        if self.hmm_init_convention not in HMM_CONVENTIONS:
            raise ValueError(f"hmm_init_convention must be one of {HMM_CONVENTIONS}")
        if self.csp_node_limit < 1:
            raise ValueError("csp_node_limit must be >= 1")
        if self.kernels not in KERNELS:
            raise ValueError(f"kernels must be one of {KERNELS}")
        if self.duty_rule not in DUTY_RULES:
            raise ValueError(f"duty_rule must be one of {DUTY_RULES}")
        if self.event_timing not in EVENT_TIMINGS:
            raise ValueError(f"event_timing must be one of {EVENT_TIMINGS}")
        if not (math.isfinite(self.tick) and self.tick > 0):
            raise ValueError(f"tick must be finite and > 0, got {self.tick}")
        if not (math.isfinite(self.day_end) and self.day_end > 0):
            raise ValueError(f"day_end must be finite and > 0, got {self.day_end}")
        if self.forecaster not in FORECASTERS:
            raise ValueError(f"forecaster must be one of {FORECASTERS}")
        if self.forecast_skill_weight not in SKILL_WEIGHTS:
            raise ValueError(f"forecast_skill_weight must be one of {SKILL_WEIGHTS}")
        for name in ("feature_window", "forecast_horizon", "servable_window"):
            v = getattr(self, name)
            if not (math.isfinite(v) and v > 0):
                raise ValueError(f"{name} must be finite and > 0, got {v}")

    def describe(self) -> str:
        """One-line, deterministic description (used in statistics.txt)."""
        mult = ",".join(f"{lv}={self.traffic_multipliers[lv]:g}" for lv in LEVELS)
        return (f"planner={self.planner}, tau={self.tau:g}, after_job={self.after_job}, "
                f"congested_multiplier={self.congested_multiplier:g}, traffic_multipliers={mult}, "
                f"unobserved_traffic={self.unobserved_traffic}, hmm_init={self.hmm_init_convention}, "
                f"csp_node_limit={self.csp_node_limit}, validate={'yes' if self.validate else 'no'}, "
                f"use_bayes={'yes' if self.use_bayes else 'no'}, use_hmm={'yes' if self.use_hmm else 'no'}")

    def describe_a2(self) -> str:
        """One-line description of the A2 settings, written only in the A2 profile.

        Contract
            Returns "kernels=<k>, duty_rule=<r>, event_timing=<e>, tick=<Δ>, day_end=<H>,
            after_job=<mode>" with numbers in ``:g`` format; with after_job "forecast" it
            ends with ", forecaster=<f>, model=<model_digest[:12]>". Never raises.
        Invariants
            Config().describe_a2() == "kernels=team, duty_rule=overtime, event_timing=tick,
            tick=15, day_end=43200, after_job=on-site". The on-site and return lines are the M1
            lines (A-28). Deterministic; describe() is unchanged, so A1-profile outputs stay
            byte-identical (OQ-36 b).
        References: SPEC_A2 §0.2, §8.2; OQ-36, A-28
        """
        text = (f"kernels={self.kernels}, duty_rule={self.duty_rule}, "
                f"event_timing={self.event_timing}, tick={self.tick:g}, day_end={self.day_end:g}, "
                f"after_job={self.after_job}")
        if self.after_job == "forecast":
            text += f", forecaster={self.forecaster}, model={self.model_digest[:12]}"
        return text


def parse_traffic_multipliers(text: str) -> dict[Level, float]:
    """Parse ``"Low=1.0,Medium=1.2,High=1.5"``. Levels not listed keep their default."""
    result: dict[Level, float] = dict(DEFAULT_TRAFFIC_MULTIPLIERS)
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise ValueError(f"expected LEVEL=VALUE, got {part!r}")
        name, value = (x.strip() for x in part.split("=", 1))
        if name not in LEVELS:
            raise ValueError(f"unknown traffic level {name!r} (expected one of {LEVELS})")
        result[name] = float(value)  # type: ignore[index]
    return result


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="run.py",
        description="Emergency response planner: writes plan.json and statistics.txt.")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--scenario", type=Path, help="scenario directory (7 or 8 input files)")
    source.add_argument("--generator", action="store_true",
                        help="A2: incidents from the generator source (arguments added by run.py)")
    p.add_argument("--out", type=Path, default=None,
                   help="output directory (default: outputs/<scenario dir name>/)")
    p.add_argument("--planner", choices=PLANNERS, default="csp")
    p.add_argument("--after-job", choices=AFTER_JOB_MODES, default="on-site")
    p.add_argument("--tau", type=float, default=0.5, help="remove road if P(Blocked) >= tau")
    p.add_argument("--traffic-mult", default=None, metavar="Low=1.0,Medium=1.2,High=1.5")
    p.add_argument("--unobserved-traffic", choices=UNOBSERVED_TRAFFIC_MODES, default="initial")
    p.add_argument("--hmm-init", choices=HMM_CONVENTIONS, default="pi_is_t1")
    p.add_argument("--csp-node-limit", type=int, default=200_000, metavar="N")
    p.add_argument("--no-validate", action="store_true")
    p.add_argument("--no-bayes", action="store_true",
                   help="ablation: every road Open with P = 1 (no Bayesian road-status inference)")
    p.add_argument("--no-hmm", action="store_true",
                   help="ablation: f_traffic = 1 for every road (no HMM traffic filtering)")
    p.add_argument("--a1-kernels", action="store_true",
                   help="A2: use the A1 CSP kernels (single responders, A-32)")
    p.add_argument("--duty-rule", choices=DUTY_RULES, default="overtime")
    p.add_argument("--event-timing", choices=EVENT_TIMINGS, default="tick",
                   help="incident: decision at every incident timestamp (CSV replay only, OQ-39)")
    p.add_argument("--tick", type=float, default=15.0, metavar="S")
    return p


def add_m2_arguments(p: argparse.ArgumentParser) -> argparse.ArgumentParser:
    """Add the M2 flags of SPEC_A2 §8.4 to a parser built by build_arg_parser.

    Contract
        p: a parser of build_arg_parser. Adds "forecast" to the choices of --after-job and the
        flags --model DIR, --forecaster mlp|hourly|persistence, --forecast-skill-weight
        share|none. Returns p. Raises ValueError if p has no --after-job option.
    Invariants
        run.py (harness) calls it; the A1 entry config_from_args keeps the M1 choices, so
        "--after-job forecast" there still exits with status 2. --model without a value keeps
        the default data/models/forecast of the repository (ENG, §8.4).
    References: SPEC_A2 §8.4; A-26, A-31
    """
    for action in p._actions:                                    # noqa: SLF001 (argparse API)
        if "--after-job" in action.option_strings:
            action.choices = AFTER_JOB_MODES_M2
            break
    else:
        raise ValueError("parser has no --after-job option")
    g = p.add_argument_group("forecast mode (M2, with --after-job forecast)")
    g.add_argument("--model", type=Path, default=None,
                   help="frozen model folder (default: data/models/forecast of the repository)")
    g.add_argument("--forecaster", choices=FORECASTERS, default="mlp")
    g.add_argument("--forecast-skill-weight", choices=SKILL_WEIGHTS, default="share")
    return p


def config_from_namespace(ns: argparse.Namespace, parser: argparse.ArgumentParser) -> Config:
    """Build the Config from parsed CLI arguments; invalid values exit with status 2.

    Contract
        ns: the namespace of ``build_arg_parser`` (possibly extended by run.py). Returns the
        Config of SPEC §5.15 plus the A2 fields of SPEC_A2 §8.4. On an invalid value it calls
        ``parser.error`` (SystemExit, status 2). ``--event-timing incident`` without
        ``--scenario`` is rejected the same way (OQ-39).
    Invariants
        No flag given -> Config() (all defaults). "--a1-kernels" -> kernels="a1".
        The generator arguments (seed, split, day, scale) never enter the Config (A-30 b).
        M2 flags (add_m2_arguments): model_dir is set only with --after-job forecast (the
        repository default data/models/forecast if --model is not given).
    References: SPEC §5.15; SPEC_A2 §8.4; A-24, A-30, A-32, OQ-39
    """
    if ns.event_timing == "incident" and getattr(ns, "scenario", None) is None:
        parser.error("--event-timing incident is accepted only with --scenario (OQ-39)")
    try:
        mult = (parse_traffic_multipliers(ns.traffic_mult) if ns.traffic_mult is not None
                else _default_traffic_multipliers())
        return Config(
            tau=ns.tau,
            traffic_multipliers=mult,
            unobserved_traffic=ns.unobserved_traffic,
            after_job=ns.after_job,
            planner=ns.planner,
            csp_node_limit=ns.csp_node_limit,
            hmm_init_convention=ns.hmm_init,
            validate=not ns.no_validate,
            use_bayes=not ns.no_bayes,
            use_hmm=not ns.no_hmm,
            kernels="a1" if ns.a1_kernels else "team",
            duty_rule=ns.duty_rule,
            event_timing=ns.event_timing,
            tick=ns.tick,
            forecaster=getattr(ns, "forecaster", "mlp"),
            model_dir=(None if ns.after_job != "forecast" else
                       DEFAULT_MODEL_DIR if getattr(ns, "model", None) is None else ns.model),
            forecast_skill_weight=getattr(ns, "forecast_skill_weight", "share"),
        )
    except ValueError as exc:
        parser.error(str(exc))
        raise   # unreachable: parser.error exits


def config_from_args(argv: list[str] | None = None) -> tuple[Path, Path, Config]:
    """Parse the CLI of SPEC §5.15. Returns (scenario dir, output dir, config).

    Invalid values exit with status 2 (argparse convention = input error).
    """
    parser = build_arg_parser()
    ns = parser.parse_args(argv)
    cfg = config_from_namespace(ns, parser)
    if ns.scenario is None:
        parser.error("--generator needs the generator arguments of run.py")
    scenario: Path = ns.scenario
    out: Path = ns.out if ns.out is not None else Path("outputs") / scenario.resolve().name
    return scenario, out, cfg

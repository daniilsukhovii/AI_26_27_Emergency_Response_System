"""A2 config fields, describe_a2 and CLI flags (SPEC_A2 §1.1, §8.2, §8.4). Infra only."""
from __future__ import annotations

import pytest

from erp.config import Config, build_arg_parser, config_from_args, config_from_namespace


def test_a2_defaults_and_describe_unchanged():
    c = Config()
    assert (c.kernels, c.duty_rule, c.event_timing, c.tick, c.day_end) == \
        ("team", "overtime", "tick", 15.0, 43_200.0)
    assert "kernels" not in c.describe() and "duty_rule" not in c.describe()     # OQ-36 b
    assert c.describe_a2() == ("kernels=team, duty_rule=overtime, event_timing=tick, tick=15, "
                               "day_end=43200, after_job=on-site")


@pytest.mark.parametrize("kw", [dict(kernels="x"), dict(duty_rule="lenient"), dict(event_timing="x"),
                                dict(tick=0), dict(tick=float("nan")), dict(day_end=-1),
                                dict(day_end=float("inf"))])
def test_invalid_a2_values(kw):
    with pytest.raises(ValueError):
        Config(**kw)


def test_cli_a2_flags():
    _, _, cfg = config_from_args(["--scenario", "x", "--a1-kernels", "--duty-rule", "strict",
                                  "--event-timing", "incident", "--tick", "30"])
    assert cfg == Config(kernels="a1", duty_rule="strict", event_timing="incident", tick=30.0)
    assert cfg.describe_a2() == ("kernels=a1, duty_rule=strict, event_timing=incident, tick=30, "
                                 "day_end=43200, after_job=on-site")


def test_cli_event_timing_incident_needs_scenario():
    parser = build_arg_parser()
    ns = parser.parse_args(["--generator", "--event-timing", "incident"])
    with pytest.raises(SystemExit) as e:
        config_from_namespace(ns, parser)
    assert e.value.code == 2


@pytest.mark.parametrize("argv", [["--scenario", "x", "--generator"], ["--scenario", "x", "--tick", "-1"],
                                  ["--scenario", "x", "--after-job", "forecast"]])
def test_cli_a2_invalid_exits_2(argv):
    with pytest.raises(SystemExit) as e:
        config_from_args(argv)
    assert e.value.code == 2

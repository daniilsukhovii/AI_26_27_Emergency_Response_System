"""Duty functions (SPEC_A2 §3.2, §10.2). Infra only."""
from __future__ import annotations

import pytest

from erp.shifts import (
    duty_interval, earliest_common_departure, earliest_departure, is_on_duty, next_shift_start,
    overtime, shift_boundaries,
)

H = 43_200.0
D = ((3600.0, 7200.0), (10800.0, 14400.0))


@pytest.mark.parametrize("t, expected", [(3599, False), (3600, True), (7199.999, True), (7200, False),
                                         (10800, True), (14400, False)])
def test_is_on_duty(t, expected):
    assert is_on_duty(D, t) is expected


def test_none_and_empty_rosters():
    assert is_on_duty(None, 1e9) and not is_on_duty((), 0.0)
    assert earliest_departure(None, 5.0, H) == 5.0
    assert earliest_departure(None, H, H) is None
    assert earliest_departure((), 0.0, H) is None
    assert duty_interval(None, 3.0) is None


def test_duty_interval():
    assert [duty_interval(D, t) for t in (100, 3600, 5000, 7200, 12000)] == [None, 0, 0, None, 1]


@pytest.mark.parametrize("x, expected", [(100, 3600), (5000, 5000), (7200, 10800), (14400, None)])
def test_earliest_departure(x, expected):
    assert earliest_departure(D, x, H) == expected


def test_earliest_departure_never_at_or_after_day_end():
    late = ((40000.0, H),)
    assert earliest_departure(late, 43199.0, H) == 43199.0
    assert earliest_departure(late, H, H) is None
    assert next_shift_start(((0.0, 10.0), (H, H + 10)), 20.0, H) is None


def test_earliest_common_departure():
    duties = (((3600.0, 7200.0),), ((0.0, 3700.0), (5000.0, 9000.0)))
    assert earliest_common_departure(duties, 100.0, H) == 3600.0
    assert earliest_common_departure(duties, 3700.0, H) == 5000.0
    assert earliest_common_departure(duties, 7200.0, H) is None


def test_earliest_common_departure_single_member_equals_earliest_departure():
    for x in (0.0, 100.0, 3600.0, 7000.0, 7200.0, 12000.0, 14400.0):
        assert earliest_common_departure((D,), x, H) == earliest_departure(D, x, H)


def test_strict_rule_moves_departure_to_next_shift():
    # departure 7000 with finish 8000 -> 8000 > 7200, moved to 10800 (SPEC_A2 §10.2)
    def work_end(d):
        return [d + 1000.0]
    assert earliest_common_departure((D,), 7000.0, H, work_end) == 10800.0
    assert earliest_common_departure((D,), 5000.0, H, work_end) == 5000.0
    assert earliest_common_departure((((0.0, 7200.0),),), 7000.0, H, work_end) is None


def test_strict_rule_work_end_exactly_at_shift_end_is_allowed():
    assert earliest_common_departure((D,), 7000.0, H, lambda d: [7200.0]) == 7000.0


def test_shift_boundaries():
    shifts = {"R1": ((0.0, 3600.0), (7200.0, 9000.0)), "R2": ((3600.0, H),)}
    assert shift_boundaries(shifts, H) == (0.0, 3600.0, 7200.0, 9000.0, H)
    assert shift_boundaries(None, H) == ()


def test_overtime():
    assert overtime(7200.0, 8240.0) == 1040.0
    assert overtime(7200.0, 7200.0) == 0.0 and overtime(7200.0, 100.0) == 0.0

"""OQ-48 (option 2): overtime of a shift whose job ends inside a later shift (SPEC_A2 §3.3, §3.5).

Fixture rosters whose gap between two shifts is shorter than a job; the city roster cannot
produce the case (gaps of 7 200 s). Infra only: the team greedy planner and the reference router.
Road A-B: 1 000 m at 10 m/s = 100 s each way.
"""
from __future__ import annotations

import pytest

from tests.fixtures import incident, node, responder, two_way
from tests.fixtures_a2 import pipeline_cfg, run_day, write_a2_scenario


def _day(tmp_path, shifts, after_job="on-site"):
    d = write_a2_scenario(tmp_path / "oq48", [node("A", 0, 0), node("B", 0, 0)], two_way("A", "B", 1000),
                          [responder("R1", "A", ["X"])],
                          [incident("I1", "B", "High", 9000, "X", 900, 600)], shifts)
    return run_day(d, pipeline_cfg(after_job=after_job))[2]


@pytest.mark.parametrize("after_job, ot1, drives", [("on-site", 100.0, 1), ("return", 0.0, 0)])
def test_job_ends_inside_the_next_shift(tmp_path, after_job, ot1, drives):
    # gap [1000, 1200) is shorter than the job: dispatch 900, arrival 1000, finish 1600 (shift 1)
    res = _day(tmp_path, [("R1", 0, 1000), ("R1", 1200, 5000)], after_job)
    (a,) = res.assignments
    assert a.time == 900.0
    # shift 0: t_back = s_1 = 1200, overtime = 1200 - 1000 = 200 (the rest is work in shift 1)
    # shift 1: on-site -> idle at B at 5000, drive back 100 s; return -> already at A
    assert res.overtime == {("R1", 0): 200.0, ("R1", 1): ot1}
    assert res.drives_back == drives


def test_job_spans_a_whole_shift(tmp_path):
    # job 900 -> 1600 covers e_0 = 1000, all of shift 1 [1100, 1300) and ends in shift 2
    res = _day(tmp_path, [("R1", 0, 1000), ("R1", 1100, 1300), ("R1", 1400, 5000)])
    # shift 0: t_back = s_1 = 1100; shift 1: t_back = s_2 = 1400; shift 2: drive back B -> A
    assert res.overtime == {("R1", 0): 100.0, ("R1", 1): 100.0, ("R1", 2): 100.0}


def test_job_ending_off_duty_keeps_the_drive_back_rule(tmp_path):
    # the job ends at 1600, before the next shift (2000): A-36 drive back, t_back = 1700;
    # R1 is then at A, so shift 1 ends without overtime
    res = _day(tmp_path, [("R1", 0, 1000), ("R1", 2000, 5000)])
    assert res.overtime == {("R1", 0): 700.0, ("R1", 1): 0.0}
    assert res.drives_back == 1

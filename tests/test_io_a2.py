"""A2 input loading and checks I014–I023 (SPEC_A2 §2.1–§2.3, §10.1). Infra only.

I024 is tested in tests/test_release.py, I025 / I026 in tests/test_evaluate.py. I027 belongs to
the model directory of M2 (SPEC_A2 §6.8) and is not part of M1.
"""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

from erp.config import Config
from erp.io_load import (
    InputError, check_incident_a2, load_scenario, load_static_inputs, parse_released_row,
)
from erp.model import Incident
from tests.fixtures import REPO, SCENARIO_DIRS, incident, node, responder, two_way, write_scenario

CITY = REPO / "data" / "a2_package" / "city"
H = Config().day_end


def write_shifts(directory: Path, rows: list[tuple]) -> None:
    with (directory / "shifts.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["responder_id", "shift_start", "shift_end"])
        w.writerows(rows)


def a2_scenario(tmp_path: Path, shifts: list[tuple] | None = None, incidents: list[dict] | None = None,
                responders: list[dict] | None = None) -> Path:
    d = write_scenario(
        tmp_path / "sc", nodes=[node("A", 0, 0), node("B", 100, 0)], roads=two_way("A", "B", 100),
        responders=responders or [responder("R1", "A", ["Med"]), responder("R2", "B", ["Rescue"])],
        incidents=incidents or [incident("I1", "B", "High", 500, "Med;Rescue", 0, 10)])
    if shifts is not None:
        write_shifts(d, shifts)
    return d


def codes(warnings) -> list[str]:
    return [w.split(":", 1)[0] for w in warnings]


# ------------------------------------------------------------------ the real inputs

def test_city_shifts_load_without_warnings():
    s = load_static_inputs(CITY)
    assert s.incidents == ()
    assert s.warnings == ()
    assert len(s.shifts) == 30
    assert sum(len(v) for v in s.shifts.values()) == 70
    for rid, ivs in s.shifts.items():
        assert list(ivs) == sorted(ivs), rid
        assert all(a < b for a, b in ivs), rid


@pytest.mark.parametrize("d", SCENARIO_DIRS, ids=lambda d: d.name)
def test_a1_scenarios_are_a1_profile(d):
    s = load_scenario(d)
    assert s.shifts is None
    assert s.warnings == ()
    for inc in s.incidents:
        assert inc.skills == frozenset({inc.required_capability})


def test_two_skill_string_is_split():
    inc = Incident("I1", "A", "High", 10.0, "Traffic control;Evacuation", 0.0, 0.0)
    assert inc.skills == frozenset({"Traffic control", "Evacuation"})
    assert inc.required_capability == "Traffic control;Evacuation"
    assert Incident("I2", "A", "High", 10.0, " A ; B ", 0.0, 0.0).skills == frozenset({"A", "B"})


def test_generated_day_has_eight_files_and_loads(tmp_path):
    day = REPO / "data" / "generated" / "s73_eval_x1.0" / "Scenario1"
    if not day.is_dir():
        pytest.skip("generated days missing (SPEC_A2 §9.6 step 1)")
    s = load_scenario(day)
    assert s.shifts == load_static_inputs(CITY).shifts
    assert s.incidents and all(1 <= len(i.skills) <= 2 for i in s.incidents)


def test_load_static_inputs_ignores_incidents_csv(tmp_path):
    d = a2_scenario(tmp_path, shifts=[("R1", 0, 3600), ("R2", 0, 3600)])
    (d / "incidents.csv").write_text("garbage\n")
    s = load_static_inputs(d)
    assert s.incidents == () and s.shifts == {"R1": ((0.0, 3600.0),), "R2": ((0.0, 3600.0),)}


def test_shifts_grouped_and_sorted(tmp_path):
    d = a2_scenario(tmp_path, shifts=[("R1", 7200, 9000), ("R2", 0, 100), ("R1", 0, 3600)])
    s = load_scenario(d)
    assert s.shifts == {"R1": ((0.0, 3600.0), (7200.0, 9000.0)), "R2": ((0.0, 100.0),)}
    assert s.warnings == ()


def test_fractional_shift_times_not_truncated(tmp_path):
    d = a2_scenario(tmp_path, shifts=[("R1", 0.5, 3600.25), ("R2", 0, 1)])
    assert load_scenario(d).shifts["R1"] == ((0.5, 3600.25),)


# ------------------------------------------------------------------ I014 – I019

def test_I014_unknown_responder(tmp_path):
    d = a2_scenario(tmp_path, shifts=[("R1", 0, 3600), ("R9", 0, 3600)])
    with pytest.raises(InputError) as e:
        load_scenario(d)
    assert e.value.code == "I014"


@pytest.mark.parametrize("row", [("R1", 3600, 3600), ("R1", 4000, 3600), ("R1", -5, 3600),
                                 ("R1", 0, "inf"), ("R1", "nan", 100)])
def test_I015_bad_interval(tmp_path, row):
    d = a2_scenario(tmp_path, shifts=[row, ("R2", 0, 10)])
    with pytest.raises(InputError) as e:
        load_scenario(d)
    assert e.value.code == "I015"


def test_I016_overlap(tmp_path):
    d = a2_scenario(tmp_path, shifts=[("R1", 0, 3600), ("R1", 3000, 7200), ("R2", 0, 10)])
    with pytest.raises(InputError) as e:
        load_scenario(d)
    assert e.value.code == "I016"


def test_I017_touching_intervals_merged(tmp_path):
    d = a2_scenario(tmp_path, shifts=[("R1", 0, 3600), ("R1", 3600, 7200), ("R2", 0, 10)])
    s = load_scenario(d)
    assert codes(s.warnings) == ["I017"]
    assert s.shifts["R1"] == ((0.0, 7200.0),)


def test_I018_responder_without_rows(tmp_path):
    d = a2_scenario(tmp_path, shifts=[("R1", 0, 3600)])
    s = load_scenario(d)
    assert codes(s.warnings) == ["I018"]
    assert s.shifts["R2"] == ()


def test_I019_interval_after_day_end(tmp_path):
    d = a2_scenario(tmp_path, shifts=[("R1", 40000, 50000), ("R2", 0, 10), ("R2", H, H + 100)])
    s = load_scenario(d)
    assert codes(s.warnings) == ["I019", "I019"]
    assert s.shifts["R1"] == ((40000.0, H),)
    assert s.shifts["R2"] == ((0.0, 10.0),)


# ------------------------------------------------------------------ I020 – I023

@pytest.mark.parametrize("cap", [";", " ; "])
def test_I020_empty_skill_list(tmp_path, cap):
    d = a2_scenario(tmp_path, incidents=[incident("I1", "B", "High", 500, cap)])
    with pytest.raises(InputError) as e:
        load_scenario(d)
    assert e.value.code == "I020"


def test_I021_duplicate_skill(tmp_path):
    d = a2_scenario(tmp_path, incidents=[incident("I1", "B", "High", 500, "Med;Med")])
    s = load_scenario(d)
    assert codes(s.warnings) == ["I021"]
    assert s.incidents[0].skills == frozenset({"Med"})


def test_I022_three_skills(tmp_path):
    d = a2_scenario(tmp_path, incidents=[incident("I1", "B", "High", 500, "Med;Rescue;Fire")])
    assert codes(load_scenario(d).warnings) == ["I022"]


def test_I023_timestamp_at_day_end(tmp_path):
    d = a2_scenario(tmp_path, incidents=[incident("I1", "B", "High", H + 500, "Med", H, 10),
                                         incident("I2", "B", "High", H, "Med", H - 1, 10)])
    s = load_scenario(d)
    assert codes(s.warnings) == ["I023"]
    assert "I1" in s.warnings[0]


def test_check_incident_a2_order_of_warnings():
    inc = Incident("I1", "A", "High", 10.0, "A;A;B;C", H + 1, 0.0)
    assert codes(check_incident_a2(inc, H)) == ["I021", "I022", "I023"]


# ------------------------------------------------------------------ released rows

def _nodes():
    s = load_static_inputs(CITY)
    return s.nodes


def test_parse_released_row_int_values_equal_csv_row():
    nodes = _nodes()
    row = {"incident_id": "I7", "location": "N10", "priority": "Critical", "deadline": 900,
           "required_capability": "Fire suppression;Rescue", "timestamp": 300, "time_required": 600}
    inc, warnings = parse_released_row(row, nodes, set(), H)
    assert inc == Incident("I7", "N10", "Critical", 900.0, "Fire suppression;Rescue", 300.0, 600.0)
    assert isinstance(inc.timestamp, float) and warnings == []
    as_text = {k: str(v) for k, v in row.items()}
    assert parse_released_row(as_text, nodes, set(), H)[0] == inc


@pytest.mark.parametrize("change, code", [
    ({"location": "NOPE"}, "I003"), ({"priority": "Urgent"}, "I004"), ({"deadline": "x"}, "I006"),
    ({"timestamp": -1}, "I006"), ({"required_capability": ";"}, "I020"),
])
def test_parse_released_row_checks(change, code):
    row = {"incident_id": "I7", "location": "N10", "priority": "Critical", "deadline": 900,
           "required_capability": "Rescue", "timestamp": 300, "time_required": 600}
    row.update(change)
    with pytest.raises(InputError) as e:
        parse_released_row(row, _nodes(), set(), H)
    assert e.value.code == code


def test_parse_released_row_duplicate_and_missing_key():
    row = {"incident_id": "I7", "location": "N10", "priority": "Critical", "deadline": 900,
           "required_capability": "Rescue", "timestamp": 300, "time_required": 600}
    with pytest.raises(InputError) as e:
        parse_released_row(row, _nodes(), {"I7"}, H)
    assert e.value.code == "I002"
    del row["deadline"]
    with pytest.raises(InputError) as e:
        parse_released_row(row, _nodes(), set(), H)
    assert e.value.code == "I001"

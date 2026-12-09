"""Evaluation harness (SPEC_A2 §9.4, §9.6; I025, I026; T-REL-EQ on per_day.csv). Infra only,
except the end-to-end runs, which need the A2 validator (separate session)."""
from __future__ import annotations

import shutil

import pytest

from erp.io_load import InputError
from experiments import evaluate
from tests.fixtures_a2 import GENERATED

S73 = GENERATED / "s73_eval_x1.0"
needs_days = pytest.mark.skipif(not S73.is_dir(), reason="generated days missing (SPEC_A2 §9.6 step 1)")


def _days_dir(tmp_path, n=2):
    d = tmp_path / "days"
    d.mkdir()
    rows = ["scenario,split"]
    for k in range(1, n + 1):
        shutil.copytree(S73 / f"Scenario{k}", d / f"Scenario{k}")
        rows.append(f"Scenario{k},evaluation")
    (d / "splits.csv").write_text("\n".join(rows) + "\n")
    return d


# ------------------------------------------------------------------ I025 / I026

@needs_days
def test_select_days_in_folder_order(tmp_path):
    d = _days_dir(tmp_path, 2)
    assert [p.name for p in evaluate.select_days(d, "evaluation", None)] == ["Scenario1", "Scenario2"]
    assert [p.name for p in evaluate.select_days(d, "evaluation", 1)] == ["Scenario1"]
    with pytest.raises(ValueError):
        evaluate.select_days(d, "evaluation", 3)


@needs_days
def test_select_days_natural_order_of_the_real_folder():
    days = evaluate.select_days(GENERATED / "s42", "validation", 3)
    assert [p.name for p in days] == ["Scenario97", "Scenario98", "Scenario99"]


@needs_days
@pytest.mark.parametrize("mutate", ["missing", "unknown_split", "missing_folder"])
def test_I025(tmp_path, mutate):
    d = _days_dir(tmp_path, 1)
    if mutate == "missing":
        (d / "splits.csv").unlink()
    elif mutate == "unknown_split":
        (d / "splits.csv").write_text("scenario,split\nScenario1,testing\n")
    else:
        (d / "splits.csv").write_text("scenario,split\nScenario1,evaluation\nScenario9,evaluation\n")
    with pytest.raises(InputError) as e:
        evaluate.select_days(d, "evaluation", None)
    assert e.value.code == "I025"


@needs_days
@pytest.mark.parametrize("mutate", ["no_shifts", "changed_city_file"])
def test_I026(tmp_path, mutate):
    d = _days_dir(tmp_path, 1)
    if mutate == "no_shifts":
        (d / "Scenario1" / "shifts.csv").unlink()
    else:
        f = d / "Scenario1" / "responders.csv"
        f.write_text(f.read_text().replace("R1,Ambulance,H1", "R1,Ambulance,H2"))
    with pytest.raises(InputError) as e:
        evaluate.select_days(d, "evaluation", None)
    assert e.value.code == "I026"


# ------------------------------------------------------------------ statistics of §9.4

def test_t_quantile():
    assert evaluate.t_quantile_975(29) == pytest.approx(2.045, abs=5e-4)
    assert evaluate.t_quantile_975(1) == pytest.approx(12.706, abs=5e-3)
    assert evaluate.t_quantile_975(1000) == pytest.approx(1.962, abs=5e-3)


def test_paired_differences():
    pd = evaluate.paired_differences([1.0, 2.0, 3.0], [2.0, 4.0, 6.0])
    assert pd["n"] == 3 and pd["mean"] == 2.0 and pd["sd"] == pytest.approx(1.0)
    half = evaluate.t_quantile_975(2) * 1.0 / 3 ** 0.5
    assert (pd["lo"], pd["hi"]) == pytest.approx((2.0 - half, 2.0 + half))
    assert evaluate.paired_differences([1.0, None], [2.0, 5.0])["n"] == 1
    assert evaluate.paired_differences([], [])["mean"] is None


def test_flatten_and_per_day_csv_are_deterministic():
    m = evaluate.flatten_metrics({"b": 1, "a": {"y": 2, "x": None}, "c": 0.1})
    assert list(m) == ["a.x", "a.y", "b", "c"]
    rows = [{"system": "B-onsite", "day": 0, **m}, {"system": "B-onsite", "day": 1, **m, "b": True}]
    text = evaluate.per_day_csv(rows)
    assert text.splitlines()[0] == "system,day,a.x,a.y,b,c"
    assert text.splitlines()[1] == "B-onsite,0,,2,1,0.1"
    assert text.splitlines()[2] == "B-onsite,1,,2,true,0.1"
    assert text == evaluate.per_day_csv(rows)


def test_summary_markdown_paired_table():
    rows = []
    for d, (a, b) in enumerate([(100.0, 90.0), (200.0, 210.0), (300.0, 280.0)]):
        rows.append({"system": "B-onsite", "day": d, "avg_response": a, "pct_met": 50.0})
        rows.append({"system": "B-return", "day": d, "avg_response": b, "pct_met": 60.0})
    text = evaluate.summary_markdown(rows, ["B-onsite", "B-return"], ["Source: test"])
    assert "| avg_response | 200.000 | 193.333 |" in text
    assert "## Paired differences: B-return − B-onsite (per day)" in text
    line = next(ln for ln in text.splitlines() if ln.startswith("| avg_response | 3 |"))
    assert line.endswith("| 2 |")                                   # lower response on days 0 and 2
    assert next(ln for ln in text.splitlines() if ln.startswith("| pct_met | 3 |")).endswith("| 3 |")


def test_cli_requires_source_arguments(tmp_path):
    with pytest.raises(SystemExit) as e:
        evaluate.main(["--out", str(tmp_path)])
    assert e.value.code == 2
    with pytest.raises(SystemExit) as e:
        evaluate.main(["--seed", "73", "--days", "1", "--event-timing", "incident", "--out", str(tmp_path)])
    assert e.value.code == 2


# ------------------------------------------------------------------ end to end (needs the A2 validator)

@needs_days
def test_T_REL_EQ_per_day_csv_generator_equals_csv(tmp_path):
    d = _days_dir(tmp_path, 1)
    common = ["--days", "1", "--planner", "greedy", "--after-job", "on-site"]
    assert evaluate.main(["--seed", "73", "--split", "evaluation", *common, "--out", str(tmp_path / "g")]) == 0
    assert evaluate.main(["--source", "csv", "--days-dir", str(d), *common, "--out", str(tmp_path / "c")]) == 0
    assert (tmp_path / "g" / "per_day.csv").read_bytes() == (tmp_path / "c" / "per_day.csv").read_bytes()

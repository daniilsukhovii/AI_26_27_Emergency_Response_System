"""evaluate.py in M2: --after-job forecast and --baseline DIR (SPEC_A2 §9.4, §9.6; D-27).

The baseline folders are hand-written (per_day.csv + summary.md in the format of evaluate.py).
Mismatches are rejected before any simulation. The end-to-end run uses the team greedy planner
and the hourly forecaster with untrained weights (infra only).
"""
from __future__ import annotations

from pathlib import Path

import pytest

from experiments import evaluate
from experiments.evaluate import read_baseline, read_per_day_csv, summary_with_baseline
from tests.fixtures_a2 import EVAL_DAY0
from tests.fixtures_m2 import TRAIN_DIR, city_prep, save_untrained_model

needs_days = pytest.mark.skipif(not (EVAL_DAY0.is_dir() and (TRAIN_DIR / "splits.csv").is_file()),
                                reason="generated days missing (SPEC_A2 §9.6 step 1)")
SOURCE = "Source: generator seed 73, split evaluation, days 0-1, demand scale 1.0"
CONF = ("Configuration: planner=csp, tau=0.5, after_job=on-site, congested_multiplier=1.5, "
        "traffic_multipliers=Low=1,Medium=1.2,High=1.5, unobserved_traffic=initial, hmm_init=pi_is_t1, "
        "csp_node_limit={limit}, validate=yes, use_bayes=yes, use_hmm=yes; kernels=team, duty_rule=overtime, "
        "event_timing=tick, tick=15, day_end=43200, after_job=on-site")


def write_baseline(d: Path, days=(0, 1), source=SOURCE, limit=50, systems=("B-onsite", "B-return")) -> Path:
    d.mkdir(parents=True, exist_ok=True)
    lines = ["system,day,avg_response,n_handled,overtime_total,pct_met"]
    for sname in systems:
        for k in days:
            base = 400.0 if sname == "B-onsite" else 380.0
            lines.append(f"{sname},{k},{base + 10.0 * k!r},{300 + k},{1000.0 + k!r},{70.0 + k!r}")
    (d / "per_day.csv").write_text("\n".join(lines) + "\n")
    (d / "summary.md").write_text("\n".join(["# A2 evaluation summary", "", source, CONF.format(limit=limit),
                                             "Command: python src/experiments/evaluate.py ...", ""]) + "\n")
    return d


def test_read_baseline_accepts_matching_rows(tmp_path):
    rows = read_baseline(write_baseline(tmp_path / "b"), SOURCE, [0, 1], 50)
    assert [(r["system"], r["day"]) for r in rows] == [("B-onsite", 0), ("B-onsite", 1),
                                                       ("B-return", 0), ("B-return", 1)]
    assert rows[1]["avg_response"] == 410.0 and rows[0]["n_handled"] == 300


@pytest.mark.parametrize("kw, what", [
    (dict(days=(0, 1, 2)), "days"),
    (dict(days=(0,)), "days"),
    (dict(source=SOURCE.replace("scale 1.0", "scale 1.3")), "source"),
    (dict(source=SOURCE.replace("seed 73", "seed 74")), "source"),
    (dict(limit=200), "csp_node_limit"),
    (dict(systems=("B-onsite",)), "days of B-return"),
])
def test_read_baseline_rejects_mismatch(tmp_path, kw, what):
    with pytest.raises(ValueError) as e:
        read_baseline(write_baseline(tmp_path / "b", **kw), SOURCE, [0, 1], 50)
    assert what in str(e.value)


def test_read_baseline_rejects_missing_files(tmp_path):
    d = write_baseline(tmp_path / "b")
    (d / "summary.md").unlink()
    with pytest.raises(ValueError):
        read_baseline(d, SOURCE, [0, 1], 50)


def test_evaluate_rejects_mismatch_before_running(tmp_path, capsys):
    b = write_baseline(tmp_path / "b", limit=200)
    code = evaluate.main(["--seed", "73", "--days", "2", "--after-job", "forecast", "--csp-node-limit", "50",
                          "--baseline", str(b), "--out", str(tmp_path / "out")])
    assert code == 2
    assert "csp_node_limit" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()                       # nothing was run or written
    with pytest.raises(SystemExit):
        evaluate.main(["--seed", "73", "--days", "2", "--after-job", "on-site", "forecast",
                       "--baseline", str(b), "--out", str(tmp_path / "out")])


def test_summary_pairs_the_forecast_with_both_baselines(tmp_path):
    rows = read_per_day_csv(write_baseline(tmp_path / "b") / "per_day.csv")
    rows += [{"system": "L-forecast", "day": k, "avg_response": 390.0 + k, "n_handled": 301 + k,
              "overtime_total": 1500.0, "pct_met": 71.0 + k, "forecast_decisions": 10, "forecast_away": 4}
             for k in (0, 1)]
    text = summary_with_baseline(rows, ["B-onsite", "B-return"], ["L-forecast"], [SOURCE])
    assert "| metric | B-onsite | B-return | L-forecast |" in text
    assert "## Paired differences: L-forecast − B-onsite (per day)" in text
    assert "## Paired differences: L-forecast − B-return (per day)" in text
    # avg_response: L − B-onsite = (390 − 400, 391 − 410) = (−10, −19) -> mean −14.5, both days better
    assert "| avg_response | 2 | -14.500 |" in text
    seg = text.split("L-forecast − B-return")[1]
    # L − B-return = (390 − 380, 391 − 390) = (10, 1) -> mean 5.5, no day better
    assert "| avg_response | 2 | 5.500 | 6.364 |" in seg and seg.split("| avg_response |")[1].split("\n")[0].endswith("| 0 |")
    assert "8 of 20 (40.0 %)" in text


@needs_days
def test_evaluate_forecast_with_baseline_end_to_end(tmp_path):
    model = save_untrained_model(tmp_path / "model", city_prep())
    b = write_baseline(tmp_path / "b", limit=200_000)
    out = tmp_path / "out"
    code = evaluate.main(["--seed", "73", "--split", "evaluation", "--days", "2", "--demand-scale", "1.0",
                          "--after-job", "forecast", "--forecaster", "hourly", "--model", str(model),
                          "--planner", "greedy", "--baseline", str(b), "--out", str(out)])
    assert code == 0
    rows = read_per_day_csv(out / "per_day.csv")
    assert [(r["system"], r["day"]) for r in rows] == [("L-forecast", 0), ("L-forecast", 1)]
    assert all(r["forecast_decisions"] > 0 and r["validation_errors"] == 0 for r in rows)
    assert all(0.0 <= r["forecast_away_share"] <= 1.0 for r in rows)
    text = (out / "summary.md").read_text()
    assert "SHA-256 of the 6 files" in text and "L-forecast − B-return" in text
    assert "## After-job stations of L-forecast" in text


def test_basefreeze_rebuilds_the_stored_settings(tmp_path):
    """The opt-in T-BASEFREEZE re-runs days 0 and 1 with the settings of the stored summary."""
    from tests.test_basefreeze import rerun_args
    text = (write_baseline(tmp_path / "b", limit=50) / "summary.md").read_text()
    assert rerun_args(text) == ["--seed", "73", "--split", "evaluation", "--demand-scale", "1.0", "--days", "2",
                                "--after-job", "on-site", "return", "--planner", "csp", "--csp-node-limit", "50",
                                "--duty-rule", "overtime", "--event-timing", "tick", "--tick", "15"]

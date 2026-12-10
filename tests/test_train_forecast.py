"""Training script and forecast evaluation (SPEC_A2 §6.6, §9.3 item 5, §10.13).

The reproducibility test trains, so it needs the STUDENT kernels (NotImplementedError until they
exist). The preprocessing, κ selection and report tests are infra only.
"""
from __future__ import annotations

import numpy as np
import pytest

from erp.config import Config
from erp.io_load import load_scenario
from experiments import forecast_eval, train_forecast
from experiments.forecast_eval import CEResult, report_markdown
from experiments.train_forecast import fit_preprocessing, persistence_ce, select_kappa
from tests.fixtures_m2 import CITY_DIR, TRAIN_DIR, save_untrained_model, training_folders

needs_train_days = pytest.mark.skipif(not (TRAIN_DIR / "splits.csv").is_file(),
                                      reason="generated training days missing (SPEC_A2 §9.6 step 1)")
SMALL = ["--train-days", "4", "--val-days", "1", "--epochs", "2", "--hidden", "4", "--lr", "0.03"]


def _days(n):
    return [load_scenario(p).incidents for p in training_folders(n)]


@needs_train_days
def test_train_twice_byte_identical_files(tmp_path):
    """SPEC_A2 §10.13: the same init_seed on a small dataset gives byte-identical .npy and JSON files."""
    for name in ("a", "b"):
        assert train_forecast.main(["--days", str(TRAIN_DIR), "--out", str(tmp_path / name), "--init-seed", "0",
                                    *SMALL]) == 0
    files = sorted(p.name for p in (tmp_path / "a").iterdir())
    assert files == sorted(["W1.npy", "b1.npy", "W2.npy", "b2.npy", "config.json", "preprocessing.json",
                            "provenance.json", "training_log.json"])
    for f in files:
        assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes(), f


@needs_train_days
def test_preprocessing_fitted_on_training_days_only():
    cfg = Config()
    days = _days(4)                                     # 4 days: every m_z(h) > 0
    prep = fit_preprocessing(days, CITY_DIR, cfg)
    assert prep.hourly_mean.shape == (12, 9) and np.all(prep.hourly_mean > 0)
    assert np.allclose(prep.hourly_mean.sum(axis=1), 1.0)
    assert prep.count_scale > 0 and set(prep.combo_counts) == set(range(12))
    assert sum(sum(c.values()) for c in prep.combo_counts.values()) == sum(len(d) for d in days)
    assert np.isnan(prep.kappa)
    with pytest.raises(ValueError):                     # some m_z(h) = 0 with 2 days (§6.10)
        fit_preprocessing(days[:2], CITY_DIR, cfg)
    # one clock hour without incidents -> the training script stops (§6.10)
    holey = [[i for i in d if not 3_600.0 <= i.timestamp < 7_200.0] for d in days]
    with pytest.raises(ValueError):
        fit_preprocessing(holey, CITY_DIR, cfg)


@needs_train_days
def test_select_kappa_takes_the_lowest_validation_ce():
    cfg = Config()
    prep = fit_preprocessing(_days(4), CITY_DIR, cfg)
    val = [load_scenario(p).incidents for p in training_folders(6)[4:]]
    kappa, ces = select_kappa(val, prep, cfg, (0.5, 2.0, 10.0))
    assert set(ces) == {0.5, 2.0, 10.0} and ces[kappa] == min(ces.values())
    mean, n, skipped = persistence_ce(val, prep, kappa, cfg)
    assert mean == ces[kappa] and n + skipped == 2 * 230
    k2, _ = select_kappa(val, prep, cfg, (2.0, 2.0))
    assert k2 == 2.0


def test_train_script_rejects_a_missing_splits_file(tmp_path, capsys):
    assert train_forecast.main(["--days", str(tmp_path), "--out", str(tmp_path / "m")]) == 2
    assert "I025" in capsys.readouterr().err


def test_forecast_report_layout():
    res = CEResult(hours=np.array([0, 0, 1]),
                   ce={"mlp": np.array([1.0, 2.0, 3.0]), "hourly": np.array([2.0, 2.0, 2.0]),
                       "persistence": np.array([1.5, 1.5, 1.5])}, n_skipped=4, n_days=1)
    text = report_markdown(res, ["Model: m"], 3)
    assert "| mlp | 2.0000 |" in text and "| hourly | 2.0000 |" in text and "| persistence | 1.5000 |" in text
    assert "zero-target samples skipped: 4" in text
    assert "| 0 | 2 | 1.5000 | 2.0000 | 1.5000 | -0.5000 | 0.0000 |" in text
    assert "| 2 | 0 | n/a | n/a | n/a | n/a | n/a |" in text


@needs_train_days
def test_forecast_eval_end_to_end(tmp_path):
    """Needs the STUDENT kernels (MLP column)."""
    from tests.fixtures_m2 import city_prep
    model = save_untrained_model(tmp_path / "m", city_prep())
    out = tmp_path / "ce.md"
    assert forecast_eval.main(["--days", str(TRAIN_DIR), "--split", "validation", "--n-days", "2",
                               "--model", str(model), "--out", str(out)]) == 0
    text = out.read_text()
    assert "## Per clock hour" in text and "SHA-256" in text
    assert (tmp_path / "ce.json").is_file()

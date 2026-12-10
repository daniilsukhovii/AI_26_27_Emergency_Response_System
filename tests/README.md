This folder contains all system tests.
If the system has multiple subsystems, libraries, or modules, separate subfolders are created.

In this project:
- One `test_<module>.py` file per module of `src/erp/`, plus `test_traps.py` (trap cases, see `dev_notes/TRAPCASES.md`), `test_integration.py` and `test_ablation.py`.
- `fixtures.py` holds small hand-made scenarios and helpers; `reference.py` holds reference implementations used only by tests (e.g. an independent Dijkstra).
- Run all tests from the repository root with `python -m pytest`; `pytest.ini` puts `src/` and the root on the import path.
- Assignment 2, milestone M2 (`docs/SPEC_A2.md` §10.9–§10.13): `test_mlp.py` (§10.10, student MLP kernels; save / load), `test_zones.py`, `test_features.py`, `test_forecast.py` (§10.11), `test_traps_m2.py` (T-27 … T-29), `test_leakage_m2.py` (L-DYN3), `test_simulate_m2.py` (forecast mode, L-DYN1 / L-DYN2 in forecast mode, OQ-48 b), `test_train_forecast.py` (§10.13 training, forecast evaluation), `test_evaluate_baseline.py` (`--baseline`, D-27) and `test_basefreeze.py` (T-BASEFREEZE, opt-in with `ERP_BASEFREEZE=1`); `fixtures_m2.py` holds their fixtures. Tests that call a student MLP kernel fail with `NotImplementedError` until the kernels are written.

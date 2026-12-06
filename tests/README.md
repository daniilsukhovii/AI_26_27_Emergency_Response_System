This folder contains all system tests.
If the system has multiple subsystems, libraries, or modules, separate subfolders are created.

In this project:
- One `test_<module>.py` file per module of `src/erp/`, plus `test_traps.py` (trap cases, see `dev_notes/TRAPCASES.md`), `test_integration.py` and `test_ablation.py`.
- `fixtures.py` holds small hand-made scenarios and helpers; `reference.py` holds reference implementations used only by tests (e.g. an independent Dijkstra).
- Run all tests from the repository root with `python -m pytest`; `pytest.ini` puts `src/` and the root on the import path.

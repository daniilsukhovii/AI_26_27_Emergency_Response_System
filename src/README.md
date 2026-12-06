This is the folder that all the system code should be in.
If the system has multiple subsystems, libraries, or modules, separate subfolders are created.

In this project:
- `run.py`: command-line entry point (`python src/run.py --scenario data/Scenarios/Scenario1`).
- `erp/`: the system package (input loading, Bayes, HMM, road network, A*, CSP, greedy baseline, simulation, validator, statistics, output).
- `experiments/sensitivity.py`: the sensitivity analysis (`python src/experiments/sensitivity.py`).
- Functions marked `# STUDENT:` are written by the student only (see `CLAUDE.md`).

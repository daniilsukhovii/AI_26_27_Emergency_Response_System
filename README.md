# AI_26_27_Emergency_Response_System

Decision-support system for emergency response: Bayesian road-status inference, HMM traffic
filtering, A* routing and CSP allocation inside an event-driven rolling-horizon simulation.
`docs/SPEC.md` is the binding specification; design decisions are in `dev_notes/ASSUMPTIONS.md`.

## Install

Python ≥ 3.11 (developed on 3.14). Dependencies: numpy, pytest.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
python src/run.py --scenario data/Scenarios/Scenario1
```

This writes `plan.json` and `statistics.txt` to `outputs/<scenario dir name>/` (git-ignored).

| Flag | Values (default first) | Meaning |
|---|---|---|
| `--scenario DIR` | required | scenario directory with the 7 input files |
| `--out DIR` | `outputs/<scenario>/` | output directory |
| `--planner` | `csp`, `greedy` | CSP (backtracking + MRV + FC + B&B) or greedy baseline |
| `--after-job` | `on-site`, `return` | responder stays at the incident or drives back to its start [D 2] |
| `--tau` | `0.5` | a road is removed if P(Blocked) ≥ tau [D 5] |
| `--traffic-mult` | `Low=1.0,Medium=1.2,High=1.5` | travel-time multiplier per traffic level, all ≥ 1 [D 7] (unlisted levels keep their default) |
| `--unobserved-traffic` | `initial`, `neutral`, `stationary` | traffic factor of roads without observations (OQ-2) |
| `--hmm-init` | `pi_is_t1`, `pi_is_t0` | whether `initial` is P(X_1) or P(X_0) (OQ-1) |
| `--csp-node-limit N` | `200000` | node budget of the CSP search per decision |
| `--no-validate` | off | skip the plan validator checks (the timeline is still reconstructed for the statistics) |
| `--no-bayes` | off | ablation: every road Open with P = 1 (e_mult = 1, no road removed); Bayesian inference is skipped (D06) |
| `--no-hmm` | off | ablation: f_traffic = 1 for every road, observed or not; HMM filtering is skipped and `--unobserved-traffic` has no effect (D06) |

Exit codes: `0` OK, `1` the plan has validation errors (files are still written), `2` input error.

Sensitivity analysis (one factor at a time, SPEC §5.16, including the `use_bayes` / `use_hmm`
ablations), writes `outputs/sensitivity.md`:

```bash
python src/experiments/sensitivity.py
```

## Results

`results/` (tracked by git) holds the reference outputs: `results/sensitivity.md` and
`results/Scenario1..3/statistics.txt` (default settings). `outputs/` is git-ignored, so
regenerate them there and copy them over:

```bash
for s in 1 2 3; do python src/run.py --scenario data/Scenarios/Scenario$s; done
python src/experiments/sensitivity.py
for s in 1 2 3; do mkdir -p results/Scenario$s && cp outputs/Scenario$s/statistics.txt results/Scenario$s/; done
cp outputs/sensitivity.md results/
```

## Test

```bash
python -m pytest                # all tests
python -m pytest tests/test_stats.py -q
```

Some tests call the student kernels (`src/erp/bayes.py`, `src/erp/hmm.py`, `src/erp/search.py`,
`src/erp/csp.py`, functions marked `# STUDENT:`), others inject hand-made beliefs and reference
routers so that the infrastructure is tested on its own. Reference implementations used only
by tests (Dijkstra, brute-force HMM, exhaustive CSP) live in `tests/reference.py` and are never
imported by `src/erp/`.

## Layout

```
src/run.py                     CLI entry point
src/erp/config.py              Config + CLI parsing
src/erp/model.py               data classes, natural id order, order keys
src/erp/io_load.py             scenario loading + input checks I001–I012
src/erp/bayes.py               road-status prior/posterior          (student kernels + wrapper)
src/erp/hmm.py                 forward filter, traffic factor        (student kernel + wrapper)
src/erp/roadnet.py             beliefs, edge weights, usable graph
src/erp/search.py              A* + heuristic                        (student kernels)
src/erp/routing.py             memoised route cache
src/erp/allocation.py          allocation problem, schedule, lexicographic cost
src/erp/csp.py                 CSP allocation                        (student kernels + planner wrapper)
src/erp/greedy.py              greedy baseline / CSP incumbent
src/erp/simulate.py            event-driven rolling-horizon simulation
src/erp/validate.py            plan validator                        (independent of the planner)
src/erp/stats.py, output.py    statistics and writers
src/experiments/sensitivity.py sensitivity analysis
tests/                         SPEC §8 tests, fixtures, reference implementations
```

## Repository layout

The repository follows the WDD documentation template (`README.md`, `data/`, `src/`, `tests/`,
`docs/SPEC.md`, `dev_notes/`). Folders and files:

| Path | Contents | Template |
|---|---|---|
| `README.md` | this file | template |
| `data/Scenarios/` | the scenario inputs of Assignment 1 (read only) | template (`data/`) |
| `src/erp/`, `src/run.py` | the system package and its CLI entry point | template (`src/`) |
| `src/experiments/` | the sensitivity analysis script | template (`src/` subfolder) |
| `tests/` | all tests (`python -m pytest`) | template |
| `docs/SPEC.md` | the frozen Assignment 1 specification (with a note on paths and IDs at the top) | template |
| `dev_notes/` | development notes, see below | template |
| `results/` | tracked reference outputs (`statistics.txt` per scenario, `sensitivity.md`) | extension |
| `outputs/` | default output folder of `src/run.py` and the sensitivity script; git-ignored | extension |
| `docs/assignments/` | `Assignment1.pdf`, `Assignment2.pdf` | extension |
| `dev_notes/prompts/A1/`, `dev_notes/prompts/A2/` | verbatim records of the prompts and answers per assignment | extension |
| `CLAUDE.md`, `pytest.ini`, `requirements.txt`, `.gitignore` | project rules, pytest config (`pythonpath = src .`), dependencies, ignore list | extension (root files) |

Every extension and its reason is recorded in `dev_notes/DECISIONS.md`, D-21.

## Development notes

`dev_notes/` holds the development notes. Each notes file starts with an index table
(ID | short name | decision/status | A1 ID), separates entries with `***` and ends with its
`-999` template entry, which shows the entry format and is not listed in the index.

| File | Entries | Fields |
|---|---|---|
| `ASSUMPTIONS.md` | A-entries: assumptions and modelling choices; a frozen A1 preamble (units, formulas) | Date, Who, Context, Options, Analysis, Decision |
| `DECISIONS.md` | D-entries: design decisions and changes, per phase | Phase, Date, Who, How found, Context, Analysis, Change, Decision (A1 entries keep their extra fields, e.g. Lesson) |
| `OPENQ.md` | OQ-entries: open questions and their answers | Date, Who, Context, Question, Answer |
| `TRAPCASES.md` | T-entries: trap cases (expected behaviour on tricky inputs) | Original (A1) line for A1 entries; Date, Who, Context, In/Precondition, Where/Section, Out/Postcondition |
| `ACTIVEQUEUE.md` | AQ-entries: unsolved problems and ambiguities being worked on | Date, Who, Context, Problem, Options, Current state |
| `PLAN.md` | an internal plan, not a specification | — |
| `prompts/` | verbatim records of prompts and answers; never edited | — |

ID convention: IDs below 21 belong to Assignment 1, IDs from 21 on to Assignment 2 (A1 < 21 <= A2).
The A1 entries keep their A1 numbers, so older references stay valid:
- assumption `[D n]` = A-0n (A-01 ... A-11);
- `[D add.]` = one entry per clause: one responder per incident → A-12; static road states → A-13;
  local weather → A-14; direction-dependent reports → A-15; fractional seconds → A-16;
- bare `Dn` in SPEC §9 and in OQ-02 = A1 assumption n = A-0n (not D-0n);
- "decision #n" / "decision n" = A-0n;
- decision `Dnn` = D-nn;
- open question `OQ-n` = OQ-0n;
- trap case `[T n]` / `Tn` = T-0n or T-10;
- "trap n" / "traps n and m" = T-0n.

These older forms still appear in code comments, tests, `docs/SPEC.md` and the prompts; they are
not rewritten.

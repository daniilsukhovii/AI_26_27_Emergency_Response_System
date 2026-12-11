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

### Assignment 2 (milestone M1, `docs/SPEC_A2.md`)

The profile follows from the input folder: without `shifts.csv` (the A1 scenarios) every A1 rule
and output stays as above; with `shifts.csv` (a generated day) the A2 rules apply (teams of up to
two responders, shifts, ticks of 15 s, end of day at 43 200 s, overtime). Every run also writes
`metrics.json`. The default planner is the team CSP (`src/erp/csp_team.py`); `--a1-kernels` selects
the A1 kernels and `--planner greedy` the greedy baseline. Plans in the A2 profile are checked by
the A2 validator (`validate_plan_a2`).

```bash
# 1. generate the days (git-ignored, SPEC_A2 §9.6 step 1)
python data/a2_package/incident_generator.py --seed 42 --training 96 --validation 24 --output data/generated/s42
python data/a2_package/incident_generator.py --seed 73 --evaluation 30 --output data/generated/s73_eval_x1.0
python data/a2_package/incident_generator.py --seed 73 --evaluation 30 --demand-scale 1.3 --output data/generated/s73_eval_x1.3

# one day from the generator source, or the same day replayed from its CSV folder
python src/run.py --generator --seed 73 --split evaluation --day 0 [--demand-scale 1.0]
python src/run.py --scenario data/generated/s73_eval_x1.0/Scenario1

# 2. baseline evaluation (per_day.csv + summary.md); the runs stored in results/a2_baseline/
python src/experiments/evaluate.py --seed 73 --split evaluation --days 10 --demand-scale 1.0 --after-job on-site return --csp-node-limit 50 --out outputs/a2_eval/baseline_x1.0
python src/experiments/evaluate.py --seed 73 --split evaluation --days 5 --demand-scale 1.3 --after-job on-site return --csp-node-limit 50 --out outputs/a2_eval/baseline_x1.3
# --jobs N (add to any evaluate.py command) runs the days in N separate processes (D-25 (1));
# per_day.csv and summary.md do not depend on N. Each process needs a few hundred MB of RAM,
# so choose N by memory, not only by cores.

# A1 regression: both kernel modes must equal results/ byte for byte
for s in 1 2 3; do python src/run.py --scenario data/Scenarios/Scenario$s; done
for s in 1 2 3; do python src/run.py --scenario data/Scenarios/Scenario$s --a1-kernels --out outputs/a1k/Scenario$s; done

# runtime measurement of simulate_day (writes outputs/a2_timing.md)
python src/experiments/timing.py
```

| A2 flag | Values (default first) | Meaning |
|---|---|---|
| `--generator --seed N --split S --day K` | — | incidents from `IncidentGenerator` (only `src/erp/release.py` imports it) |
| `--demand-scale` | `1.0` | generator workload |
| `--city`, `--generator-dir` | `data/a2_package/city`, `data/a2_package` | fixed city and generator folder |
| `--a1-kernels` | off | A1 CSP kernels (single responders, A-32) instead of the team kernels |
| `--duty-rule` | `overtime`, `strict` | A-23 option 1 / 2 (strict: work and drive back inside the shift) |
| `--event-timing` | `tick`, `incident` | A-24: ticks of `--tick` s, or every incident timestamp (CSV replay only) |
| `--tick` | `15` | tick length Δ in s |
| `--jobs` (evaluate.py) | `1` | days in N parallel processes (D-25 (1)); output independent of N |

### Assignment 2 (milestone M2: learned zone forecast, `docs/SPEC_A2.md` §6)

M2 adds the learned zone forecast and `--after-job forecast`: a responder that finishes a job on
duty drives to the station of its own type with the smallest expected travel time to the
forecast demand (A-31). The five MLP kernels in `src/erp/mlp.py` (`softmax`, `cross_entropy`,
`forward`, `backward`, `sgd_step`) are student kernels used by training and the `mlp` forecaster
(the `hourly` and `persistence` forecasters do not use them). Every A2 evaluation run uses
`--csp-node-limit 50` (D-27), except ablation 7 (greedy planner).

```bash
# 3. training and selection (writes data/models/forecast/: 6 model files + training_log.json + provenance.json)
python src/experiments/train_forecast.py --days data/generated/s42 --out data/models/forecast --init-seed 0 \
    --generator-command "python data/a2_package/incident_generator.py --seed 42 --training 96 --validation 24 --output data/generated/s42"
# 4. frozen evaluation: forecast mode only, paired with the stored baseline rows (D-27);
#    the runs stored in results/a2_eval/
python src/experiments/evaluate.py --seed 73 --split evaluation --days 10 --demand-scale 1.0 --after-job forecast --model data/models/forecast --csp-node-limit 50 --baseline results/a2_baseline/baseline_x1.0 --out outputs/a2_eval/x1.0
python src/experiments/evaluate.py --seed 73 --split evaluation --days 5 --demand-scale 1.3 --after-job forecast --model data/models/forecast --csp-node-limit 50 --baseline results/a2_baseline/baseline_x1.3 --out outputs/a2_eval/x1.3
# ablations (abl1 is a CSV replay of the generated days, A-24 option 2, OQ-39)
python src/experiments/evaluate.py --source csv --days-dir data/generated/s73_eval_x1.0 --days 5 --after-job forecast --model data/models/forecast --event-timing incident --csp-node-limit 50 --out outputs/a2_eval/abl1_timing
python src/experiments/evaluate.py --seed 73 --split evaluation --days 5 --demand-scale 1.0 --after-job forecast --model data/models/forecast --csp-node-limit 50 --duty-rule strict --out outputs/a2_eval/abl2_strict
python src/experiments/evaluate.py --seed 73 --split evaluation --days 5 --demand-scale 1.0 --after-job forecast --model data/models/forecast --csp-node-limit 50 --a1-kernels --out outputs/a2_eval/abl3_a1k
python src/experiments/evaluate.py --seed 73 --split evaluation --days 5 --demand-scale 1.0 --after-job forecast --model data/models/forecast --csp-node-limit 50 --forecast-skill-weight none --out outputs/a2_eval/abl4_noskill
python src/experiments/evaluate.py --seed 73 --split evaluation --days 5 --demand-scale 1.0 --after-job forecast --model data/models/forecast --csp-node-limit 50 --forecaster hourly --out outputs/a2_eval/abl5_hourly
python src/experiments/evaluate.py --seed 73 --split evaluation --days 5 --demand-scale 1.0 --after-job forecast --model data/models/forecast --csp-node-limit 50 --forecaster persistence --out outputs/a2_eval/abl6_persist
python src/experiments/evaluate.py --seed 73 --split evaluation --days 10 --demand-scale 1.0 --after-job on-site return forecast --model data/models/forecast --planner greedy --out outputs/a2_eval/abl7_greedy
python src/experiments/forecast_eval.py --days data/generated/s73_eval_x1.0 --model data/models/forecast \
    --out outputs/a2_eval/forecast_ce_x1.0.md
# one day in forecast mode (the hourly forecaster needs no trained weights, only the model folder)
python src/run.py --generator --seed 73 --split evaluation --day 0 --after-job forecast \
    --forecaster hourly --planner greedy --out outputs/forecast_day0
# T-BASEFREEZE (opt-in, OQ-49 d): B-onsite / B-return on days 0 and 1 equal results/a2_baseline/
ERP_BASEFREEZE=1 ERP_BASEFREEZE_JOBS=4 python -m pytest tests/test_basefreeze.py
```

| M2 flag | Values (default first) | Meaning |
|---|---|---|
| `--after-job forecast` | — | after-job move to the station s*(r, F) of A-31 (run.py, evaluate.py) |
| `--model` | `data/models/forecast` | frozen model folder (§6.8, check I027) |
| `--forecaster` | `mlp`, `hourly`, `persistence` | the forecast used in the station choice (ablations 5, 6) |
| `--forecast-skill-weight` | `share`, `none` | A-31 option 2 b / 2 a (ablation 4) |
| `--baseline DIR` (evaluate.py) | — | pair L-forecast with the per_day.csv rows of a stored baseline run (D-27) |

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
src/erp/zones.py               A2: 9 zones by travel time station -> node (A-27)
src/erp/features.py            A2: features, target, dataset, hourly mean, persistence (§6.3–§6.10)
src/erp/mlp.py                 A2: numpy MLP                         (student kernels + training, save / load)
src/erp/forecast.py            A2: forecaster, station choice (A-31), forecast after-job policy
src/experiments/sensitivity.py sensitivity analysis
src/experiments/evaluate.py    A2: multi-day evaluation, --baseline pairing (§9)
src/experiments/train_forecast.py, forecast_eval.py   A2: training / forecast cross-entropy (§6.6, §9.3)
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

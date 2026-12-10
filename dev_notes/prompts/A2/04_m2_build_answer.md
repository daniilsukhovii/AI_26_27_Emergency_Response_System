M2 is built on a2/m2 in five commits, and all the done_when conditions hold except one deviation: `tests/README.md` shows as modified because you asked for the new test files to be listed there. The M1 equivalence check (6a) gave identical files for both modes. The forecast smoke run (6b) exited with code 0 and 0 validator errors. pytest: 859 passed, 1 skipped (T-BASEFREEZE, with its reason), and 28 failed — every failure is a NotImplementedError from your kernel stubs.

**READY FOR KERNELS: 30889786a3ebf844a0842c72c0c702b2035d6bed** (portion 1 commit)

## Commits (nothing merged, pushed or tagged; origin/a2/m2 is still at b44d21d)
| Portion | Commit  | Files                                                                                                                                          |
| ------- | ------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| 1       | 3088978 | `src/erp/mlp.py`, `tests/test_mlp.py`                                                                                                          |
| 2       | 108d947 | `src/erp/zones.py`, `src/erp/features.py`, `tests/{fixtures_m2,test_zones,test_features,test_traps_m2,test_leakage_m2}.py`, TRAPCASES T-29     |
| 3       | e8f2ff2 | `src/erp/forecast.py`, `simulate.py`, `config.py`, `src/run.py`, `tests/{test_forecast,test_simulate_m2}.py`, `fixtures_m2.py`, TRAPCASES T-28 |
| 4       | c695003 | `src/experiments/{train_forecast,forecast_eval}.py`, `tests/test_train_forecast.py`, T-27 in `test_traps_m2.py`, TRAPCASES T-27                |
| 5       | 884fcfd | `src/experiments/evaluate.py`, `tests/{test_evaluate_baseline,test_basefreeze}.py`, `README.md`, `tests/README.md`                             |
| 6       | —       | checks only, nothing to commit                                                                                                                 |

Diff checks against b44d21d:
- **Protected files and docs/:** the `git diff` over validate, csp_team, bayes, hmm, search, csp and docs is empty.
- **dev_notes:** only the three TRAPCASES coverage cells changed.
- **tests/:** `--diff-filter=MD` shows only `tests/README.md`.

## pytest
**888 tests: 859 passed, 28 failed, 1 skipped.** All 28 failures are NotImplementedError from the kernel stubs:
- **`tests/test_mlp.py`, 24 tests:** the §10.10 hand table (forward, loss, backward, sgd_step for tanh and ReLU), the batch of 2, the softmax and cross-entropy cases, finite differences (3 seeds × 2 activations), sgd_step leaving its input unchanged, and 200 steps lowering the loss.
- `test_forecast.py::test_T28_forecaster_at_W_equals_forward_on_feature_vector`
- `test_train_forecast.py::test_train_twice_byte_identical_files` (§10.13)
- `test_train_forecast.py::test_forecast_eval_end_to_end`
- `test_traps_m2.py::test_T27_model_after_save_and_load_in_a_new_process`

To make sure these tests themselves are right, I ran them inside pytest with independent reference kernels kept in my scratch area; all pass, including T-27 across a subprocess. Nothing from that was committed. The skipped test is T-BASEFREEZE ("opt-in: set ERP_BASEFREEZE=1"; with the variable set it skips with "results/a2_baseline/ is missing").

## Checks
- **6a (M1 equivalence):** eval day 0, seed 73, scale 1.0, greedy planner, run in a temporary worktree at a2-baseline and on HEAD. `plan.json`, `statistics.txt` and `metrics.json` are identical for on-site and for return. The worktree is removed.
- **6b (smoke run, forecast mode, hourly forecaster, greedy planner):** exit code 0, 0 errors, 5.1 s.
  - **Model folder:** `data/models/forecast` doesn't exist before training, so I used a scratch folder. It holds the real preprocessing (fitted on the 96 training days, κ chosen on the 24 validation days) and untrained initial weights, which the hourly forecaster doesn't read.
  - **Warnings (315):** W401 221, W404 64, W503 29, W402 1. For comparison, the M1 on-site run had W401 178, W404 68, W503 8.
  - **After-job moves:** 229 of 348 decisions (65.8 %) went to a station other than the responder's own base.
  - **Handled:** 366 of 395 incidents (on-site 387, return 355).

## Commands after you write the kernels, in order
Runtimes are estimates from D-25, D-27 and the 03b timings. Start the CSP runs only after the baseline has finished, because of RAM.
1. **Training**, about 1–5 min (estimated from a 4-day run; depends on how fast your kernels are). I could not time a full run: a full training run with my reference kernels was blocked by the permission check, which fits your "don't train the real model".
   `python src/experiments/train_forecast.py --days data/generated/s42 --out data/models/forecast --init-seed 0 --generator-command "python data/a2_package/incident_generator.py --seed 42 --training 96 --validation 24 --output data/generated/s42"`
2. **forecast_eval**, under 1 min each:
   `python src/experiments/forecast_eval.py --days data/generated/s73_eval_x1.0 --model data/models/forecast --out outputs/a2_eval/forecast_ce_x1.0.md`
   (the same with `x1.3`)
3. **Step 4 with `--baseline`.** About 1.5–2 h at scale 1.0 (10 days, 30–50 min per day, `--jobs 5`). About 1.5 h at scale 1.3 with `--jobs 5` (2.5 h with `--jobs 3`).
   `python src/experiments/evaluate.py --seed 73 --split evaluation --days 10 --demand-scale 1.0 --after-job forecast --model data/models/forecast --csp-node-limit 50 --baseline outputs/a2_eval/baseline_x1.0 --jobs 5 --out outputs/a2_eval/x1.0`
   (`--days 5 --demand-scale 1.3 --baseline outputs/a2_eval/baseline_x1.3 --out outputs/a2_eval/x1.3`)
4. **Ablations at scale 1.0, `--csp-node-limit 50`, days 0–4, `--jobs 5`.** Ablations 1–6 below use L-forecast as the base; §9.5 also allows B-onsite (`--after-job on-site`) for 2 and 3, so that choice is yours.
   1. About 30–50 min: `evaluate.py --source csv --days-dir data/generated/s73_eval_x1.0 --days 5 --after-job forecast --model data/models/forecast --event-timing incident --csp-node-limit 50 --jobs 5 --out outputs/a2_eval/abl1_timing`
   2. About 50–60 min: `evaluate.py --seed 73 --split evaluation --days 5 --demand-scale 1.0 --after-job forecast --model data/models/forecast --csp-node-limit 50 --duty-rule strict --jobs 5 --out outputs/a2_eval/abl2_strict`
   3. Probably 10–30 min (the A1 kernels are cheap at limit 50): the same with `--a1-kernels --out outputs/a2_eval/abl3_a1k`.
   4. About 45–60 min: the same with `--forecast-skill-weight none --out …/abl4_noskill`.
   5. About 45–60 min: the same with `--forecaster hourly --out …/abl5_hourly`.
   6. About 45–60 min: the same with `--forecaster persistence --out …/abl6_persist`.
   7. About 2 min: `evaluate.py --seed 73 --split evaluation --days 10 --demand-scale 1.0 --after-job on-site --planner greedy --out outputs/a2_eval/abl_greedy`. Adding `return forecast` to `--after-job` costs only seconds more.
5. **T-BASEFREEZE:** about 45 min (four day runs in parallel). First copy `per_day.csv` and `summary.md` unchanged into for example `results/a2_baseline/baseline_x1.0/`, then:
   `ERP_BASEFREEZE=1 ERP_BASEFREEZE_JOBS=4 ERP_BASEFREEZE_ONLY=x1.0 python -m pytest tests/test_basefreeze.py`

## New OQ-entries
None. I added none so that dev_notes stays clean, as done_when asks. One draft for you to add if you want it:

**OQ-50 (draft): W402 against §4 (iv) in forecast mode.** §4 (iv) makes a service end an after-job-only decision time, so incidents released there wait for the next tick. The accepted validator W402 rule (OQ-49 b) counts service ends as decision times and warns. This caused the single W402 in 6b (I207, could depart 24 040.72 s, departed 24 045 s). The options are to plan at every forecast service end, or to keep §4 (iv) and treat these W402s as expected. Answer: PENDING — student.

## Points where SPEC_A2 left room (I chose these, each a one-line change)
- **c̄_W:** the mean over the training samples with t ≥ W after zero targets are skipped, not over every grid t ≥ W.
- **Random generator in the grid:** each (n_h, η) setting starts from a fresh `Generator(PCG64(init_seed))`, rather than one generator shared across all 9 settings.
- **Early stopping:** all epochs run and the best one is kept; there is no patience rule.
- **Fallback for t < W:** applied to all three forecasters, following the A-34 analysis.
- **Model hash:** `model=<sha256[:12]>` is the SHA-256 of the six per-file hashes in a fixed order.
- **Extra load checks:** I027 also checks the horizon and servable_window.
- **A1 profile:** forecast mode is rejected there with I027.
- **κ = 10:** the largest value of the OQ-43 grid was chosen. The validation CE was still falling at 10, so persistence is leaning towards the hourly mean.

## Deviations from the prompt
- **afterjob.py is not edited.** SPEC_A2 §1.1 says M2 plugs in without editing it, and an existing test requires `policy_for("forecast")` to raise. The forecast policy is built with `StationPolicy` in forecast.py.
- **The M2 CLI flags are in run.py's parser,** through `config.add_m2_arguments`. An existing test requires `config_from_args(... --after-job forecast)` to exit with code 2.
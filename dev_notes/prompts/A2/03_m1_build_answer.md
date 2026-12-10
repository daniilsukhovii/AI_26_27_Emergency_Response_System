I built M1 except the A2 validator, as asked, with one commit per portion on `a2/m1`. Nothing is merged, pushed or tagged. Two of your done-when conditions can't both hold alongside SPEC_A2, and one result is serious: with the A1 kernels a 12-hour day takes hours, not minutes. No measured run got past 4 875 s of simulated time in 30 minutes. As the spec requires, `results/` is reproduced byte for byte with `--a1-kernels`.

**READY FOR KERNELS: `7a965a10c58b4ab95b2c6a53a5ed5c68b564ae01`**

## Commits per portion
| #   | Commit    | Files                                                                                                                                                                                                                                                                     |
| --- | --------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0   | `26e7d3e` | `.gitignore` (`data/generated/`); days generated with the three §9.6 step 1 commands                                                                                                                                                                                      |
| 1   | `96fc654` | `model.py`, `config.py` (M1 fields, `describe_a2`, CLI flags), `io_load.py` (I014–I023, `load_static_inputs`, `parse_released_row`); `test_io_a2.py`, `test_config_a2.py`                                                                                                 |
| 2   | `878fbe1` | `shifts.py`; `test_shifts.py`                                                                                                                                                                                                                                             |
| 3   | `7a965a1` | `allocation.py` (team domains, team schedule, cost, duty-aware one-member case), `csp_team.py` (3 stubs, `TeamCSPPlanner` with greedy fallback), `greedy.py` (`greedy_team_assignment`); `test_team_schedule.py`, `test_csp_team.py`, `fixtures_a2.py`, `reference_a2.py` |
| 4   | `c1ea75f` | `greedy.py` (`greedy_team_planner`); `test_greedy_team.py`                                                                                                                                                                                                                |
| 5   | `7282403` | `replay.py`, `release.py`, `afterjob.py`, `simulate.py` (`simulate_day` + A1 wrapper `simulate`); `test_release.py`, `test_simulate_a2.py`, `test_traps_a2.py`, `test_leakage.py`; TRAPCASES "Test coverage" column for T-21…T-26                                         |
| 6   | `96c1666` | `stats.py`, `output.py` (A2 block in the A2 profile only, `metrics.json`), `validate.py` (the two `_a2` stubs); `test_stats_a2.py`                                                                                                                                        |
| 7   | `0b8aa57` | `run.py`, `experiments/evaluate.py`, README; `test_run_a2.py`, `test_evaluate.py`, `test_repro.py`, `test_a1_regression.py`                                                                                                                                               |
| 8   | `eec3780` | `experiments/timing.py`, a small fix in `simulate.py`, OQ-48, draft D-25                                                                                                                                                                                                  |

`greedy_team_assignment` went into portion 3 rather than 4, because `TeamCSPPlanner` needs it as the incumbent.

## pytest: 510 passed, 144 `NotImplementedError`, 0 other failures
- **New tests:** 188 pass.
  - 29 fail on your kernel stubs: `test_csp_team` 14, `test_traps_a2` (the CSP variants) 8, `test_a1_regression` (team-kernel variants) 7.
  - 3 fail on the validator stub: the full-output half of T-REL-EQ in `test_evaluate`, and the two full-output tests in `test_repro`.
- **Existing tests:** 322 pass. The other 112 hit your kernel stubs: `test_validate` 72, `test_integration` 21, `test_traps` 11, `test_ablation` 6, `test_search` 1, `test_simulate` 1.
  - They call `run_scenario` or `run.main` with the default `Config()`, and A-32 makes the team kernels the default.
  - With only that default switched to the A1 kernels (a throwaway pytest plugin, no repo change), all 434 existing tests pass on the new pipeline.
- `test_docstrings.py` passes.

## A1 regression
- `--a1-kernels` on S1–S3 gives `statistics.txt` byte-identical to `results/`.
- `sensitivity.py` with the default team kernels fails with `NotImplementedError`. With its `Config` switched to the A1 kernels inside a test (file unchanged), it reproduces `results/sensitivity.md` byte for byte.
- No test file that existed at session start was modified or deleted (`git diff --diff-filter=MD` on `tests/` is empty), and `bayes.py`, `hmm.py`, `search.py` and `csp.py` are unchanged since `a2-migrated`.
- T-REL-EQ: releases at every decision time and `plan.json` are identical between generator and CSV replay; the `statistics.txt`/`metrics.json` part waits for the validator.
- Generated days: `data/generated/s42` (120 days + `splits.csv`), `s73_eval_x1.0` and `s73_eval_x1.3` (30 days each). None are tracked by git.

## Timing (`outputs/a2_timing.md`; git-ignored, so not committed)
Settings: on-site, default limits, 8 runs in parallel, one process each.

| day / scale | `--a1-kernels`                                                                              | `--planner greedy`                    |
| ----------- | ------------------------------------------------------------------------------------------- | ------------------------------------- |
| 0 / 1.0     | stopped at 30 min, reached 4 875 s; 284 calls; pending max 14, mean 4.15; 7 node-limit hits | 2.7 s, 2 956 calls, pending 28 / 10.7 |
| 1 / 1.0     | stopped, reached 2 565 s; 152 calls; 16 / 7.75; 0 hits                                      | 4.7 s, 2 561 calls, 42 / 22.5         |
| 0 / 1.3     | stopped, reached 4 485 s; 238 calls; 13 / 3.98; 1 hit                                       | 3.6 s, 2 706 calls, 47 / 18.0         |
| 1 / 1.3     | stopped, reached 1 755 s; 102 calls; 15 / 7.25; 4 hits                                      | 7.6 s, 2 269 calls, 77 / 42.8         |

- The largest team domain is 84 (against at most 14 single responders). The slowest single A1-kernel call took 3–6 minutes.
- Extrapolating linearly (a lower bound, since the backlog grows during the day): at least 6.4 h per day at scale 1.0 and 8.6 h at 1.3.
- That means at least 900 h for the baseline, 1 350 h for the forecast evaluation and 1 160 h for ablations 1–6, sequentially. With greedy the same runs take 9, 14 and 11 minutes.
- Your team kernels aren't measured yet. Their domains are larger, so expect them to be slower than the A1 kernels.
- I sped up the schedule evaluation the kernels call (no change in behaviour); over 90% of the remaining time is that evaluation repeated inside forward checking.

## New entries (you decide)
- **OQ-48:** what overtime a shift gets when its last job ends after the same responder's next shift has started. §3.5 doesn't cover it. That path raises `NotImplementedError("OQ-48")`; it can't occur with the city roster.
- **D-25 (Decision: PENDING — student):** what to do about the runtime. No limit was changed. Options:
  - run days in parallel;
  - cache the schedule cost (results unchanged);
  - a smaller `--csp-node-limit` for the A2 runs;
  - plan only when something changes;
  - limit the CSP variables per call.

  My proposal is the first three, with the node limit set once your kernels can be measured.

## Conflicts with SPEC_A2
1. **"Every existing test passes" vs A-32.** The default team kernels are stubs, so 112 A1 tests and the default `sensitivity.py` run fail until you write them. I followed SPEC_A2.
2. **"Reference code goes to `tests/reference.py`" vs "existing test files unchanged".** I put the new references and fixtures in new files, `tests/reference_a2.py` and `tests/fixtures_a2.py`.
3. **I027 is not implemented.** It checks the model directory, which is M2.

## Engineering choices to review
- In the A1 profile I treat every responder as always on duty instead of `((0, H),)`. The two behave the same on A1 data, and the strict rule never binds there.
- I019 shifts are clipped to H.
- Under the strict rule, a team is committed only if its planned departure is now.
- Incidents with three or more skills fall in neither the 1-skill nor the 2-skill group; there are none in the data.
- Shifts in the overtime line of `statistics.txt` are numbered from 1.
- `GeneratorSource` takes an extra optional `nodes` argument.

## Not done
- The A2 validator and `tests/test_validate_a2.py` (separate session, as agreed).
- The validator-side assertions of T-21…T-26.
- The full-output halves of T-REL-EQ and §10.13 are written but fail until the validator exists.
- M2 items.
- No full 30-day evaluation was run.
The A2 validator is in place on branch `a2/validator`: `reconstruct_timeline_a2` and `validate_plan_a2` now work. One acceptance test still fails, and not because of the validator. Three of the four acceptance tests pass. The fourth, `test_evaluate_jobs.py::test_per_day_csv_same_for_jobs_1_and_3`, compares `summary.md` between two runs, and that file records the `--out` folder in its `Command:` line, which differs between the runs. `per_day.csv` is byte-identical. I left the test and `evaluate.py` unchanged. Everything else in the done list holds.

Nothing was merged, pushed or tagged. There are two commits on top of `6713b51`:
- `3b3784c`: the validator, in the A2 part of `src/erp/validate.py`. The only change to the A1 part is the import lines.
- `c49d9e3`: the tests, in three new files: `tests/fixtures_validate_a2.py`, `tests/test_validate_a2.py` (55 tests) and `tests/test_traps_a2_validator.py` (35 tests).

## Pytest summary
**766 passed, 1 failed** (the test above), in 121 s.

The A1 regression of §9.6 step 6 is byte-identical to `results/`: `statistics.txt` for S1–S3, with both the team kernels and `--a1-kernels`, and `sensitivity.md`.

## A2 block of `statistics.txt`, eval day 0, generator source, on-site (verbatim)
```
 * Validation: 0 errors, 220 warnings (W401 x139, W402 x3, W404 x68, W503 x10)
 * A2 configuration: kernels=team, duty_rule=overtime, event_timing=tick, tick=15, day_end=43200, after_job=on-site
 * Unhandled by reason: no capable responder 0, unreachable 0, end of day 10
 * Teams: 46 incidents served by 2 responders, 339 by 1
 * Average response time (1-skill / 2-skill): 1030.3 s (237) / 2069.8 s (148)
 * Deadlines met (1-skill / 2-skill, unhandled = missed): 74.1% (180/243) / 43.4% (66/152)
 * Overtime: total 62990.0 s, 68/70 shifts, max 2541.5 s (R19, shift 2)
```

## The six runs on eval day 0 (seed 73, `--csp-node-limit 50`)
All six exited with code 0, wrote `plan.json` and `statistics.txt`, and had no errors. For each mode, the generator and CSV runs gave byte-identical `plan.json`, `statistics.txt` and `metrics.json`.

| Mode    | Warnings                                    | Run time     |
| ------- | ------------------------------------------- | ------------ |
| on-site | 220: W401 ×139, W402 ×3, W404 ×68, W503 ×10 | about 29 min |
| return  | 303: W401 ×204, W402 ×5, W404 ×59, W503 ×35 | about 45 min |
| strict  | 252: W401 ×151, W402 ×2, W404 ×67, W503 ×32 | about 47 min |

- **Strict runs:** my first attempt stopped at my own 3000 s `timeout` (exit 124); the rerun with a longer limit completed.
- **W503 matches the simulator:** the W503 counts equal the simulator's "end of day" counts in every mode.
- **W402:** in a few cases the team CSP held a free, on-duty team for 10–475 s past the first decision time it could have left. These are informational only.
- **Strict overtime:** strict mode still shows overtime (33 169 s, 67/70 shifts). It comes from responders idle away from their base at the end of a shift and driving back, which §3.5 counts. The strict rule only limits jobs.

## Mutations (§10.7), each starting from a valid pipeline plan, one expected error code and nothing else
| Code | Mutation                                                                     |
| ---- | ---------------------------------------------------------------------------- |
| E204 | copy of R1's entry for I1 (T-21)                                             |
| E205 | third entry for I1: R4 from D                                                |
| E206 | R2 replaced by R4 (team doesn't cover)                                       |
| E207 | R1 replaced by R3 at 2000, R2 moved to 2000                                  |
| E401 | I1 served by R1 alone                                                        |
| E402 | T-23 I1 departs at 6975, before its timestamp (extra)                        |
| E403 | R3 alone departs at 0 while Busy (extra)                                     |
| E405 | T-22 departs at 3500; E403 not raised                                        |
| E406 | T-23 strict, departure 6990 (the same plan is valid under the overtime rule) |
| E407 | both entries at 43 200                                                       |
| E408 | R2's time +15                                                                |
| E301 | T-23 I2 path starts at the incident location after the shift end             |
| E404 | T-26 I2 at 800 (R1 busy until 850); also a return-mode variant at 900        |
| W403 | departure at 7                                                               |
| W404 | T-23 gives 1040 s                                                            |
| W501 | incident needs a skill nobody has                                            |
| W502 | incident at a node no road enters                                            |
| W503 | T-25 I2 and I3                                                               |
| E501 | A1 profile, S1 with one entry removed                                        |
| E101 | unreadable plan                                                              |

Valid plans give zero errors: T-21 … T-26, the uncovered fixture and eval day 0, with both the greedy and team CSP planners. Overtime matches the OQ-48 cases. The after-job policy was tested with a stub: without a policy, forecast mode raises `ValueError`; a stub that drives to the start location gives the same result as return mode; and the policy only ever sees incidents with timestamp < F.

## What the validator does not check
- **L1–L5 (SPEC §7.3) still hold.** Travel times are expected values, the edge model is shared with the planner, the τ cut-off is shared, allocation optimality is not checked, and future knowledge is only visible through E402.
- **L6:** in forecast mode the validator uses the same forecaster as the planner, so a wrong station choice is not detected. Only the stub was tested, because no forecaster exists yet.
- **L7:** W403 only checks consistency; the validator cannot tell when an incident was actually released. In generator mode it trusts the released incidents that `run.py` passes in.
- **Decision times (W403):** ticks, shift boundaries, the reconstructed free times, service ends in forecast mode, and incident timestamps with `--event-timing incident` or in the A1 profile. The §4 loop also visits arrival times; a departure at one of those would get W403. None did in the six runs.
- **W402 is my adaptation.** SPEC_A2 does not redefine it, and the A1 formula would warn on almost every departure delayed to the next tick. Here it warns only when the team leaves later than the first decision time after it could first leave together on duty (strict rule included).
- **Rejected entries:**
  - E205 rejects the third and later entries in plan order, so which two count as "the team" depends on plan order.
  - A team with E206 or E401 gets no outcome, so it doesn't count as handled.
  - An entry at or after the day end gets only E407, without E405 or E406.
- **Shared inputs:** shifts come from `io_load` as clipped and merged, the same as the planner sees them.
- **Overtime differs from the simulator only in the last digits** (about 1e-12 s), because my Dijkstra and the planner's A* add up the same edges in a different order.

## Conflicts with SPEC_A2, OPENQ or the tests
1. **The `test_evaluate_jobs` failure** above. Either `evaluate.py` should leave `--out` out of the `Command:` line, or the test should compare `summary.md` without that line.
2. **Position after a job that runs into the next shift (§3.2 vs OQ-40 a).** I follow §3.2 literally: the next departure in that shift must start from `start_location`. Overtime for that shift uses where the responder physically is: on-site, it drives back from the incident location at the shift end, which is what `test_overtime_oq48` expects. The city roster can't produce this case.
3. **No route back after a forecast move (§3.5).** The spec says t_back = "end of its last job". I used the end of the move instead, so time spent on a move after the shift end counts as overtime, in line with the OQ-48 addition (b). This only arises in forecast mode.
4. **The M1 `Config` rejects `after_job="forecast"`.** The stub tests set that field directly on the config object. M2 needs to add the value to `Config.
# Trap cases

Source: A1 `ASSUMPTIONS.md` §3, "Trap cases (expected behaviour, written before any code)".

| ID | Short name | Test coverage | A1 ID |
|---|---|---|---|
| T-01 | No capable responder | tested (2 test functions) | [T 1] / trap 1 |
| T-02 | Unreachable incident location | tested (2 test functions) | [T 2] / trap 2 |
| T-03 | Two Critical incidents, one responder | tested (2 test functions) | [T 3] / trap 3 |
| T-04 | Busy responder at t = 0 | tested (1 test function) | [T 4] / trap 4 |
| T-05 | Deadline that cannot be met | tested (2 test functions) | [T 5] / trap 5 |
| T-06 | Direction-dependent reports | tested (1 test function) | [T 6] / trap 6 |
| T-07 | Empty lines in CSV files | tested (2 test functions) | [T 7] / trap 7 |
| T-08 | Fractional seconds | tested (2 test functions) | [T 8] / trap 8 |
| T-09 | New incident while a responder is driving | tested (2 test functions) | [T 9] / trap 9 |
| T-10 | Node with all outgoing roads removed | tested (2 test functions) | [T 10] / trap 10 |
| T-21 | Two-skill incident, both single coverers busy | planner side tested (1 test function × greedy / team CSP, tests/test_traps_a2.py); validator side pending | — |
| T-22 | "Available" but off duty at t = 0 | planner side tested (1 test function × greedy / team CSP, tests/test_traps_a2.py); validator side pending | — |
| T-23 | Job that runs past the end of a shift | planner side tested (2 test functions × greedy / team CSP, tests/test_traps_a2.py); validator side pending | — |
| T-24 | Incident released between ticks | planner side tested (2 test functions × greedy / team CSP, tests/test_traps_a2.py); validator side pending | — |
| T-25 | Queue at 43 200 s | planner side tested (1 test function × greedy / team CSP, tests/test_traps_a2.py); validator side pending | — |
| T-26 | One responder in two teams | planner side tested (1 test function × greedy / team CSP, tests/test_traps_a2.py); validator side pending | — |
| T-27 | Model after save and load | tested (1 test function, tests/test_traps_m2.py; needs the STUDENT MLP kernels) | — |
| T-28 | No recent incidents at the start of the day | tested (dataset part: 1 test function, tests/test_traps_m2.py; forecaster part: 2 test functions, tests/test_forecast.py, one needs the STUDENT MLP kernels) | — |
| T-29 | Forecast window at the end of the day | tested (2 test functions, tests/test_traps_m2.py) | — |

***
## T-01 — No capable responder

Original (A1): 1. An incident whose required capability no responder has → "unhandled"; the program does not crash.

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

In/Precondition: An incident whose required capability no responder has

Where/Section: `tests/test_traps.py::test_T1_no_capable_responder_pipeline`, `tests/test_traps.py::test_T1_no_capable_responder_injected`; `../docs/SPEC.md` §8.7, row T1

Out/Postcondition: "unhandled"; the program does not crash.

***
## T-02 — Unreachable incident location

Original (A1): 2. An incident location that no capable responder can reach (every route contains a removed road) → "unhandled" and reported; no infinite loop.

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

In/Precondition: An incident location that no capable responder can reach (every route contains a removed road)

Where/Section: `tests/test_traps.py::test_T2_unreachable_pipeline`, `tests/test_traps.py::test_T2_unreachable_injected`; `../docs/SPEC.md` §8.7, row T2

Out/Postcondition: "unhandled" and reported; no infinite loop.

***
## T-03 — Two Critical incidents, one responder

Original (A1): 3. Two Critical incidents with the same deadline and only one capable responder → both handled sequentially by that responder, no overlapping jobs, deterministic order (tie-break by incident id); the second counts as missed if it arrives after its deadline.

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

In/Precondition: Two Critical incidents with the same deadline and only one capable responder

Where/Section: `tests/test_traps.py::test_T3_sequential_same_deadline_injected`, `tests/test_traps.py::test_T3_sequential_same_deadline_pipeline`; `../docs/SPEC.md` §8.7, row T3

Out/Postcondition: both handled sequentially by that responder, no overlapping jobs, deterministic order (tie-break by incident id); the second counts as missed if it arrives after its deadline.

***
## T-04 — Busy responder at t = 0

Original (A1): 4. Busy responder (S1 R4: free after 10 s at N3) → if assigned, `time >= 10` and its path starts at N3.

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

In/Precondition: Busy responder (S1 R4: free after 10 s at N3)

Where/Section: `tests/test_traps.py::test_T4_busy_responder_s1`; `../docs/SPEC.md` §8.7, row T4

Out/Postcondition: if assigned, `time >= 10` and its path starts at N3.

***
## T-05 — Deadline that cannot be met

Original (A1): 5. Deadline that cannot be met even if all roads are Open → assigned late, counted as handled with a missed deadline (decision 4).

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

In/Precondition: Deadline that cannot be met even if all roads are Open

Where/Section: `tests/test_traps.py::test_T5_impossible_deadline_injected`, `tests/test_traps.py::test_T5_impossible_deadline_pipeline`; `../docs/SPEC.md` §8.7, row T5

Out/Postcondition: assigned late, counted as handled with a missed deadline (decision 4).

***
## T-06 — Direction-dependent reports

Original (A1): 6. A road with different reports in each direction (S1 N1→N2: P(Blocked) = 0.527 → removed; N2→N1: P(Congested) = 0.993 → kept, ×1.5 expected).

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

In/Precondition: A road with different reports in each direction

Where/Section: `tests/test_traps.py::test_T6_direction_dependent_reports`; `../docs/SPEC.md` §8.7, row T6

Out/Postcondition: S1 N1→N2: P(Blocked) = 0.527 → removed; N2→N1: P(Congested) = 0.993 → kept, ×1.5 expected

***
## T-07 — Empty lines in CSV files

Original (A1): 7. Empty lines in CSV files → ignored.

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

In/Precondition: Empty lines in CSV files

Where/Section: `tests/test_traps.py::test_T7_blank_lines_in_given_files`, `tests/test_traps.py::test_T7_trailing_and_whitespace_lines`; `../docs/SPEC.md` §8.7, row T7

Out/Postcondition: ignored.

***
## T-08 — Fractional seconds

Original (A1): 8. Fractional seconds → kept as floats, not truncated to int.

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

In/Precondition: Fractional seconds

Where/Section: `tests/test_traps.py::test_T8_fractional_seconds_injected`, `tests/test_traps.py::test_T8_fractional_seconds_pipeline`; `../docs/SPEC.md` §8.7, row T8

Out/Postcondition: kept as floats, not truncated to int.

***
## T-09 — New incident while a responder is driving

Original (A1): 9. An incident appears while a responder is driving → its current job is not interrupted; the new incident goes to another responder or waits until this one is free.

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

In/Precondition: An incident appears while a responder is driving

Where/Section: `tests/test_traps.py::test_T9_no_interruption_injected`, `tests/test_traps.py::test_T9_no_interruption_pipeline`; `../docs/SPEC.md` §8.7, row T9

Out/Postcondition: its current job is not interrupted; the new incident goes to another responder or waits until this one is free.

***
## T-10 — Node with all outgoing roads removed

Original (A1): 10. All outgoing roads of a node are removed → a responder at that node cannot be dispatched; incidents it could serve go to other responders or become "unhandled"; no crash.

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

In/Precondition: All outgoing roads of a node are removed

Where/Section: `tests/test_traps.py::test_T10_isolated_start_injected`, `tests/test_traps.py::test_T10_isolated_start_pipeline`; `../docs/SPEC.md` §8.7, row T10

Out/Postcondition: a responder at that node cannot be dispatched; incidents it could serve go to other responders or become "unhandled"; no crash.

***
## T-21 — Two-skill incident; both single coverers busy

Date: 2026-12-07

Who: Daniil Sukhovii

Context: A-21, A-22. Verifies that the team is actually used and that time is counted
  from the arrival of the last one.

In/Precondition: incident requiring Medical emergency AND Rescue; R5 and R10 are occupied until t = 2000; on duty
  are a paramedic from Medical emergency and a firefighter from Rescue, both with different response times.

Where/Section: <test after SPEC_A2>

Out/Postcondition: a pair is assigned; service begins upon the arrival of the later
  member; response time and deadline are counted from this moment; both
  are occupied until the end of service.

***
## T-22 — “Available,” but not in the shift at t = 0

Date: 2026-12-07

Who: Daniil Sukhovii

Context: A-23 c. Verifies that availability does not override the shift.

In/Precondition: responder Available, time_until_available = 0, the first shift begins
  at 3600; an incident that only this responder can handle, at t = 100.

Where/Section: <test after SPEC_A2>

Out/Postcondition: departure no earlier than 3600; the validator marks any departure before 3600 as an error.

***
## T-23 — Work that extends beyond the end of the shift

Date: 2026-12-09

Who: Daniil Sukhovii

Context: A-23, variants 1 and a.

In/Precondition: the shift ends at 7,200; incident at 6,990 (a tick of A-24); departure
  at 6,990; work continues until 7,990; the next shift begins at 10,800.

Where/Section: <test after SPEC_A2>

Out/Postcondition: work ends at 7,990; the responder then drives back to its
  start_location by the A* route and arrives at 7,990 + T (T = travel time);
  overtime = 790 + T seconds in the statistics; until 10,800 this responder is
  not assigned; at 10,800 it is at start_location.
  With the strict flag (A-23, option 2), this departure is not permitted.

***
## T-24 — An Incident Between the ticks

Date: 2026-12-07

Who: Daniil Sukhovii

Context: A-24. Checks `release_until` and the absence of prior knowledge.

In/Precondition: Δ = 15; incident with timestamp = 107.

Where/Section: <test after SPEC_A2>

Out/Postcondition: The incident is first observed at t = 120; no departure to it occurs before 120;
  in ablation mode (A-24, option 2), the decision is made at 107.

***
## T-25 — Queue at 43,200 s

Date: 2026-12-07

Who: Daniil Sukhovii

Context: A-25.

In/Precondition: At 43,200, there are two unassigned incidents in the queue; one task continues until 43,500.

Where/Section: <test after SPEC_A2>

Out/Postcondition: both incidents are "unhandled (end of day)"; the job completes
  at 43,500, then the responder drives back to its start_location; after 43,200
  there are no new dispatches; the simulation ends when every responder is back
  or has no route back; the program does not hang.

***
## T-26 — One responder on two teams

Date: 2026-12-07

Who: Daniil Sukhovii

Context: A-21, A-22. CSP Constraints.

In/Precondition: Two two-skill incidents occur simultaneously; each minimal pair for both
  contains the same responder X.

Where/Section: <test after SPEC_A2>

Out/Postcondition: X does not work simultaneously in two teams; the second incident is waiting for or
  receiving another team; the validator flags any overlap as an error.

***
## T-27 — Model after saving and loading

Date: 2026-12-07

Who: Daniil Sukhovii

Context: A-26, A-29. Reproducibility of a frozen evaluation.

In/Precondition: a trained model, saved along with its configuration and preprocessing;
  loaded in a new process; the same evaluation day.

Where/Section: <test after SPEC_A2>

Out/Postcondition: the predictions and plan.json are byte-for-byte identical before saving and after
  loading.

***
## T-28 — No recent incidents at the start of the day

Date: 2026-12-08

Who: Daniil Sukhovii

Context: A-26, A-34. The feature window is cut off for t < W; the first incident
  of the day comes at 0–674 s (R4).

In/Precondition: t = 0 … 600, no released incidents.

Where/Section: <test after SPEC_A2>

Out/Postcondition: for t < W the forecast equals m_z(h(t)) exactly; from t = W
  it is the MLP output; no division by zero, no NaN. Grid samples with t < W
  are in the training set and are not counted in the forecast evaluation.

***
## T-29 — Forecast window at the end of the day

Date: 2026-12-08

Who: Daniil Sukhovii

Context: A-33.

In/Precondition: a training day; prediction time t = 42 600.

Where/Section: <test after SPEC_A2>

Out/Postcondition: the target uses incidents with timestamp in [42 600, 43 200)
  only; if there are none, the sample is skipped and counted; no NaN.
***
## T-999 — <Short name>

<This is a template and should remain at the bottom of the file, but not be presented in tables.>

Date: <Last modified date.>

Who: <The name of the person or persons filling this out.>

Context: <What this Trap case is about: what it has to show, what it relies on, what it depends on.>

In/Precondition: <A description or direct record of the data that was passed to a component or system.>

Where/Section: <Optional.
Which component's behavior is being evaluated, which component is being passed input data.>

Out/Postcondition: <A description or direct record of the data to be received from the component.>

***
# Assumptions

| ID | Short name | Decision/status | A1 ID |
|---|---|---|---|
| A-01 | `time` in the plan | Departure time | [D 1] |
| A-02 | Responder location after a job | Default: stays at the incident location. | [D 2] |
| A-03 | Online policy | Rolling horizon | [D 3] |
| A-04 | Deadline that cannot be met | Assign late | [D 4] |
| A-05 | Blocked rule | Threshold τ = 0.5 | [D 5] |
| A-06 | Roads without reports | Prior via P(W) | [D 6] |
| A-07 | Traffic → travel time | Multiplier | [D 7] |
| A-08 | HMM over time | Filtering, static | [D 8] |
| A-09 | Response time | arrival time − incident timestamp | [D 9] |
| A-10 | % of deadlines met | Of all incidents | [D 10] |
| A-11 | Optimisation objective | Lexicographic | [D 11] |
| A-12 | One responder per incident | one responder per incident; superseded in A2 by A-21 | [D add.] |
| A-13 | Static road states | road states are static during the simulation (reports refer to t = 0) | [D add.] |
| A-14 | Local weather | weather is local to the reported road | [D add.] |
| A-15 | Direction-dependent reports | reports depend on the direction of the road (`from → to`) | [D add.] |
| A-16 | Fractional seconds | fractional seconds are allowed and must not be truncated | [D add.] |
| A-21 | Teams for multi-skill incidents | Teams of ≤ 2 responders, minimal covers only | — |
| A-22 | Service start, metrics and plan.json for a team | Service starts at last arrival; one plan entry per responder | — |
| A-23 | Responder state: free / busy / on duty / off duty | Dispatch only on duty, overtime allowed; strict rule as a flag | — |
| A-24 | Decision times and release_until | Events + tick every Δ = 15 s; A1 event timing as ablation | — |
| A-25 | End of the 12-hour day | No dispatch after 43 200 s; queue → "unhandled (end of day)" | — |
| A-26 | Learning component | DL: numpy MLP zone forecast → `--after-job forecast` | — |
| A-27 | Spatial zones | 9 zones by nearest station (travel time) | — |
| A-28 | Baseline | Adapted model, on-site and return; tag a2-baseline | — |
| A-29 | Evaluation protocol | 96/24 days (seed 42), 30 evaluation days (seed 73), scale 1.0 + 1.3 stress | — |
| A-30 | Forbidden inputs and the generator access point | One harness module; static AST test | — |
| A-31 | Waiting station with --after-job forecast | Own-type station with minimal expected travel time; zone weight = share of required skills held, last 60 min | — |
| A-32 | A1 kernels and the team kernels | A1 kernels unchanged; team kernels by default; `--a1-kernels`; A1 profile keeps A1 timing and output, no A-36 | — |
| A-33 | Forecast target and its window | Truncated window [t, min(t + 1800, 43 200)); grid 180 s | — |
| A-34 | Forecast at the start of the day | Hourly-mean fallback for t < W; t < W samples in training, not in evaluation | — |
| A-35 | Feature window W | W = 1800 s | — |
| A-36 | End of a shift | Drive back to start_location after the shift, also after 43 200 s; counted as overtime | — |

***
## Preamble (A1, frozen)

This preamble is copied verbatim from the Assignment 1 `ASSUMPTIONS.md`, "Assumptions and design decisions" (tag 1.00.0), and is not edited. Its §1 "Design decisions" table and the "Additionally" sentence became A-01 ... A-16 below; its §3 trap cases are in `TRAPCASES.md`.

Fields of A-01 ... A-11: Context = A1 column "Question"; Decision = A1 column "Decision"; Analysis = A1 column "Consequence / what to say in the defence".

All times are in seconds, distances in metres, speeds in m/s.

### 2. Formulas (for SPEC)

- Road status: `P(S | w, r_1..r_k) ∝ P(S|w) · Π_k P(r_k | S)`; without reports: `P(S) = Σ_w P(w)·P(S|w)`. CPT orientation: the outer key is the true status, the inner key is the reported status.
- Edge weight: `t = d / v · E[mult | not Blocked] · f_traffic`, where `E[mult] = (P(O)·1 + P(C)·1.5) / (P(O) + P(C))` and `f_traffic = Σ_level P(level)·mult(level)`.
- A*: `h(n) = euclidean(n, goal) / 30 m/s`. Admissible and consistent, because for every road the Euclidean distance between its endpoints is ≤ its `distance`, every speed is ≤ 30 m/s, and all multipliers are ≥ 1.

***
## A-01 — `time` in the plan

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: What is `time` in the plan?

Options: — (not recorded in A1)

Analysis: Matches the assignment's wording: "the simulation time at which the responder starts the assignment"

Decision: **Departure time**; `time >= max(incident timestamp, time the responder becomes free)`

***
## A-02 — Responder location after a job

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: Where is the responder after finishing a job?

Options:
1. `on-site` (A1 ASSUMPTIONS §1 table, Decision column; A1 DECISIONS D01, "LLM proposed")
2. `return` (A1 ASSUMPTIONS §1 table, Decision column; A1 DECISIONS D01, "LLM proposed"; A1 SPEC §5.16 `after_job = return`)

Analysis: A responder that is `Busy` at t = 0 becomes free at its `start_location` (in both modes). In `return` mode the validator must derive the responder's position and free time from the same rule

Decision: **Default: stays at the incident location.** CLI flag `--after-job on-site|return`; `return` = drive back to its `start_location` by the A* route, the responder stays occupied until it arrives there; the return trip is not written to `plan.json`

***
## A-03 — Online policy

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: Online policy

Options: — (not recorded in A1)

Analysis: Only incidents with `timestamp <= t` are known at time `t`

Decision: **Rolling horizon**: decisions only at events (an incident appears / a responder becomes free); only departures that start now are committed, everything else may be re-planned at the next event

***
## A-04 — Deadline that cannot be met

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: Deadline that cannot be met

Options: — (not recorded in A1)

Related: OQ-09 (its A1 default, which its answer accepts, refers to [D 4])

Analysis: Justify in the report

Decision: **Assign late** if a capable responder exists; the incident counts as handled with a missed deadline. If no capable responder can reach it at all → "unhandled"

***
## A-05 — Blocked rule

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: Blocked rule

Options:
1. τ = 0.5 (A1 ASSUMPTIONS §1 table, Decision column)
2. τ = 0.3 (A1 ASSUMPTIONS §1 table, Consequence column; A1 SPEC §5.16)
3. τ = 0.7 (A1 ASSUMPTIONS §1 table, Consequence column; A1 SPEC §5.16)
Options 2–3: (values of the A1 sensitivity analysis, SPEC §5.16; A1 does not record them as alternatives for the decision)

Analysis: Sensitivity analysis τ ∈ {0.3, 0.5, 0.7}

Decision: **Threshold τ = 0.5**: a road with `P(Blocked) >= τ` is removed from the graph

***
## A-06 — Roads without reports

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: Roads without reports

Options: — (not recorded in A1)

Analysis: Every road without reports has a 13.5% chance of being blocked; since 0.135 < τ it stays usable

Decision: **Prior via P(W)**: `P(S) = Σ_w P(w)·P(S|w)` = (Open 0.685, Congested 0.18, Blocked 0.135)

***
## A-07 — Traffic → travel time

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: Traffic → travel time

Options: — (not recorded in A1)

Analysis: Risk of double counting with Congested ×1.5; acknowledge in the report

Decision: **Multiplier** Low 1.0 / Medium 1.2 / High 1.5 (assumption, configurable)

***
## A-08 — HMM over time

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: HMM over time

Options:
1. Filtering, static (A1 ASSUMPTIONS §1 table, Decision column)
2. Forecasting ahead, "a possible improvement" (A1 ASSUMPTIONS §1 table, Consequence column)
Related recorded variants: first-step convention `pi_is_t1` / `pi_is_t0` (A1 SPEC §11 OQ-1, now OQ-01); unobserved roads `initial` / `neutral` / `stationary` (A1 SPEC §11 OQ-2, now OQ-02; A1 DECISIONS D05, now D-05)

Analysis: Forecasting ahead is a possible improvement (the stationary distribution 0.354/0.386/0.26 is "worse" than the initial 0.6/0.3/0.1)

Decision: **Filtering, static**: the distribution of the state after the last observation of each road

***
## A-09 — Response time

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: Response time

Options: — (not recorded in A1)

Analysis: Average over handled incidents only (incidents assigned late are handled and included)

Decision: **arrival time − incident timestamp**

***
## A-10 — % of deadlines met

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: % of deadlines met

Options: — (not recorded in A1)

Analysis: — (not recorded in A1)

Decision: **Of all incidents** (unhandled = missed), plus a separate figure for Critical

***
## A-11 — Optimisation objective

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: Optimisation objective

Options: — (not recorded in A1)

Analysis: Easy to explain and consistent with "satisfy constraints, minimise response time"

Decision: **Lexicographic**: number of missed Critical deadlines → missed High → missed Medium/Low → Σ response time

***
## A-12 — One responder per incident

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

Options: — (not recorded in A1)

Analysis: — (not recorded in A1)

Decision: one responder per incident

***
## A-13 — Static road states

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

Options: — (not recorded in A1)

Analysis: — (not recorded in A1)

Decision: road states are static during the simulation (reports refer to t = 0)

***
## A-14 — Local weather

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

Options: — (not recorded in A1)

Analysis: — (not recorded in A1)

Decision: weather is local to the reported road

***
## A-15 — Direction-dependent reports

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

Options: — (not recorded in A1)

Analysis: — (not recorded in A1)

Decision: reports depend on the direction of the road (`from → to`)

***
## A-16 — Fractional seconds

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: — (not recorded in A1)

Options: — (not recorded in A1)

Analysis: — (not recorded in A1)

Decision: fractional seconds are allowed and must not be truncated

***

## A-21 — Teams for an incident involving multiple skills

Date: 2026-12-07

Who: Daniil Sukhovii

Context: OQ-21, OQ-22. 40.1% of incidents require 2 skills; there are no incidents requiring 3 or more skills (R4).
  At the time of release, each incident can be handled by a single responder on shift, but for some
  combinations of such responders, only two are available: Medical emergency; Rescue — R5, R10;
  Security; First aid — R25, R30 (R3, R4).

Options:
1. Only one responder per incident (A-12, unchanged).
2. A team of up to two responders, with only minimal coverage: a pair is acceptable only if
   neither of the two can handle the incident on their own.
3. Any subset that covers the incident.

Analysis: Option 1 requires waiting for rare responders. Option 3 dramatically
  increases the CSP domain (R6: up to 209 covering pairs). In Option 2, the number of minimal pairs is ~56,
  and the number of live variables is ~5–17.

Decision: 2. Option 2 replaces A-12.

***
## A-22 — Service time, metrics, and plan.json for the team

Date: 2026-12-07

Who: Daniil Sukhovii

Context: OQ-23, OQ-24, OQ-25. Task: An incident is resolved only when all skills are in place.

Options:
1. Service begins when the last team member arrives. Those who arrive earlier
   wait on site and remain occupied until the end of the service.
2. Each team member provides service separately upon their arrival.

Metrics (for Option 1):
  a. Processed = everyone has arrived.
  b. Response time = last arrival − timestamp.
  c. Deadline met if last arrival ≤ deadline.
plan.json:
  i. A separate entry for each responder; an incident may recur.
  ii. New entry format.

Analysis: Option 1 follows directly from “all skills on scene”; metrics a–c are consistent with
  A-09/A-10; and i retains the A1 format.

Decision: 1 + a + b + c + i

***
## A-23 — Responder Status: Available / Busy / On Duty / Off Duty

Date: 2026-12-07

Who: Daniil Sukhovii

Context: OQ-26…OQ-29. Shifts are represented as [start, end). Each responder has 2–3 shifts,
  totaling 8 hours (R3). 13 responders are marked as “Available,” but are off duty at t = 0.
  1.8–3.7% of incidents occur at the end of a shift (R4).

Options:
1. Departure is permitted only during a shift; the responder completes any work that has already begun as overtime.
2. Departure is permitted only if the work is completed before the end of the shift.
Additionally:
  a. At the start of each shift, the responder is stationed at start_location.
  b. A responder who is off-shift can be scheduled for a later call with a departure time
     ≥ shift_start; the assignment is committed only at departure.
  c. Only those who are both on shift and available can be assigned; availability only says whether the responder is busy.

Analysis: Option 1 is realistic and simple—this is ERS,
so we can expect that some of the tasks assigned to a responder may completes result in overtime work.
Option 2 serves as an indicator for analyzing
(like --after-job in A1); gaps between shifts last hours, so a is justified; b is analogous to
busy responders in domain A1 (OQ-04a).

Decision: 1 + a + b + c; option 2 — as a flag

***
## A-24 — Decision points and release_until

Date: 2026-12-07

Who: Daniil Sukhovii

Context: OQ-30. A-03 makes a decision as soon as an incident occurs. simulate.py:101 takes
  the next event from the timestamps of incidents that have not yet been released, but release_until does not provide
  such timestamps (R6 #8). The median time buffer for a Critical incident is 420 s (R4).

Options:
1. Events: a responder becomes free, shift boundary, tick every Δ s; for each event,
   release_until(t) is called.
2. As in A1: event at the timestamp of the next incident.

Analysis: Option 1 matches the task interface, but Δ adds a delay to
  the response; Option 2 should be left as an ablation that measures this delay; Δ = 15 s.

Decision: 1, Option 2 as ablation

***
## A-25 — The end of a 12-hour day

Date: 2026-12-07

Who: Daniil Sukhovii

Context: OQ-31. After 43,200 seconds, no one is on shift (R3). 542 deadlines are later than 43,200 seconds (R4).

Options:
1. After 43,200 seconds, no new dispatches; ongoing tasks are completed; the remainder of the queue
   becomes “unhandled (end of day).”
2. The simulation continues as long as there are unresolved incidents.

Analysis: Option 2 requires working outside of one's shift, which contradicts A-23.

Decision: 1

***
## A-26 — Learning component

Date: 2026-12-07

Who: Daniil Sukhovii

Context: Assignment 2, Section 4 requires RL or DL. R5 data:
  - Skills are predicted by the clock itself (6-hour cycle, identical every day);
  - The deviations of hourly volume from the hourly mean do not persist into the next hour (lag-1 correlation −0.017);
  - the hotspot changes daily but lasts about an hour (similarity 0.69–0.80).
  The median route is 543 s, which is longer than the median Critical buffer (420 s).

Options:
1. DL: An MLP built on NumPy that predicts the distribution of incidents by zone for the next 30 minutes.
   The forecast determines where the responder goes after completing a call
   (--after-job forecast).
2. DL: The same forecast, but used as a secondary criterion in the CSP cost function.
3. RL: Tabular Q-learning that selects where to go after a call.

Analysis: The target variable is independent of policy, so supervised learning
  is clean. The quality of the prediction is evaluated separately from the dispatch: against the hourly
  average and against persistence. RL requires hundreds of full simulations. Start of the day: A-34

Decision: 1. Student Kernel: forward, backprop, SGD, softmax +
  cross-entropy.

***
## A-27 — Spatial Zones

Date: 2026-12-07

Who: Daniil Sukhovii

Context: OQ-32. Public data for districts is not specified; the generator division is hidden (R1).
  9 stations: H1–3, F1–3, P1–3 (R2).

Options:
1. 9 zones: each node belongs to the station with the shortest travel time.
2. A 3×3 grid based on coordinates.

Analysis: Option 1 is easy to explain, and it naturally provides positioning targets
  (stations); it is computed solely from the public graph.

Decision: 1. Direction from the station to the node.

***
## A-28 — Baseline

Date: 2026-12-07

Who: Daniil Sukhovii

Context: Assignment 2 requires a comparison with an adapted model without training.

Options:
1. Adapted model (A-21…A-25), --after-job on-site.
2. The same with --after-job return.
3. Both.

Analysis: A solution that changes the model from A-26 competes specifically with these two
  policies; without both, the comparison is incomplete.

Decision: 3; freeze with the a2-baseline tag until the first line of the training code

***
## A-29 — Evaluation Protocol

Date: 2026-12-07; amended 2026-12-11

Who: Daniil Sukhovii

Context: OQ-33. One day is calculated as < 1 s (R6). Load scale 1.0 — “the tested workload.”

Options:
1. 96 days of training, 24 days of validation (seed 42); 30 days of evaluation (seed 73); scale 1.0;
   stress test at scale 1.3.
2. As suggested in the README: 8 days of evaluation.
Metrics: A1 statistics + overtime + separate response for
  two-skill incidents + prediction accuracy (cross-entropy against two baselines).

Analysis: 8 days is not enough for a comparison; at 30 days, the confidence intervals are narrower; the model
  was frozen during the evaluation.

Decision: 1; changed by D-27 (runtime of the team CSP): days 0–9 simulated at scale 1.0 and
  days 0–4 at scale 1.3; ablations 1–6 on days 0–4, ablation 7 on days 0–9; the forecast
  cross-entropy still uses all 30 days of both scales.

***
## A-30 — Forbidden inputs and the generator access point

Date: 2026-12-08

Who: Daniil Sukhovii

Context: Assignment 2, Section 2.2; R1 (list of hidden parts); D-22. The harness
  needs seed, split, day and demand scale to create a generator; the planner and
  the learning component must never see them.

Options:
1. Two separate rules:
   a. Access: only src/erp/release.py imports incident_generator, and only to
      create IncidentGenerator(seed, split, day, demand_scale) and call
      release_until(t). No file in src/ or tests/ imports demand_process or uses
      generate_incidents, load_city, episode_seed, VERSION or the attributes
      _incidents, _index, _time.
   b. Inputs: seeds, split names, day indices, scenario folder names and
      splits.csv are never inputs of the planner or the learning component.
      splits.csv only selects which days are used for training, validation and
      evaluation.
2. No separate module; the restriction is only in CLAUDE.md.

Analysis: Option 1 separates who may call the generator from what may reach the
  model, so the harness can pass seeds without leaking them. Rule a gives a
  static AST test that can be shown failing (D-22); rule b is checked by the
  leakage test "no incident with timestamp > t used at t" and by a review of the
  feature list.

Decision: 1

***
## A-31 — Waiting station with --after-job forecast

Date: 2026-12-08

Who: Daniil Sukhovii

Context: A-26 (the forecast decides where a responder goes after a job),
  A-27 (9 zones, one per station). Each type has 3 stations: H1–H3, F1–F3,
  P1–P3 (R2). The forecast p̂_z(t) gives each zone's share of incidents in [t, t + 30 min).

Options:
1. Nearest station of its own type to the most likely zone:
   s* = argmin over s in S(type) of T(s, n_z*), z* = argmax_z p̂_z(t).
2. Station of its own type with the minimal expected travel time:
   s* = argmin over s in S(type) of Σ_z p̂_z(t) · T(s, n_z).
   S(Ambulance) = {H1..H3}, S(FireTruck) = {F1..F3}, S(PoliceUnit) = {P1..P3};
   n_z = station node of zone z; T = travel time on the current network (A*).
   Skill filter: a. none (type only); b. weight zone z by the share of incidents
   released in z in the last 60 min that the responder can serve.

Analysis: Check on the 96 training days (seed 42), zones of A-27 (travel time
  station → node), zone forecast = smoothed-persistence proxy of A-35 (not the
  MLP). Mean travel time from the chosen station to the incidents of
  [t, t + 30 min) the responder can serve, grid 180 s, t ≥ 3600: option 2a
  416–421 s; option 2b 375–395 s; best station in hindsight 339 s. 2b changes
  the station in 25–50 % of decisions. The per-zone servable share predicts the
  next 30 min 10–15 % better (squared error) than the hourly mean alone.
  "Can serve" as the share of required skills held: best or within 1 s of the
  best under every evaluation; "all" ignores teams (A-21), "any" counts half a
  team as a full one. W = 60 min beats 30 min by 3–8 s here, unlike A-35: the
  skill mix of a zone changes more slowly than the location of demand (R5),
  and 30 min hold about 2 incidents per zone. For 0/0, the hourly mean, zero and
  smoothing differ by 0.5–4 s without a stable sign; the hourly mean is the
  same rule as A-34 and needs no extra parameter.

Decision: 2, b, with:
  w_z(r, t) = Σ_i |req_i ∩ cap_r| / |req_i| / n_z over the n_z incidents
  released in zone z with t − 3600 ≤ timestamp < t; if n_z = 0,
  w_z(r, t) = m_r(h(t)), the same share over clock hour h on the training days
  (saved with the preprocessing, T-27). If Σ_z p̂_z(t) · w_z(r, t) = 0, option 2a.
  Ties: natural_key of the station id. The move follows the rules of
  --after-job return (D-01); only the destination differs. A responder whose
  job ends off duty drives back to its start_location (A-36).

***
## A-32 — A1 kernels and the team kernels

Date: 2026-12-09

Who: Daniil Sukhovii

Context: A-21. The A1 # STUDENT: kernels in src/erp/csp.py
  (select_unassigned_variable, forward_check, solve_allocation) take
  assignment: incident → one responder id; a team needs incident → tuple of ids.

Options:
1. Keep the A1 kernels byte-identical with their tests; write new student
   functions with new signatures for teams.
2. Change the A1 signatures.

Decision: 1. The new team kernels are the default. `--a1-kernels` runs the A1 kernels
  unchanged (values = single responders, A-12). "Both modes" means both kernel
  modes: on A2 days (with shifts.csv), shifts, releases and the end of the day
  (A-23 … A-25) and A-36 apply in both of them.
  A1 profile (data/Scenarios/Scenario1-3, no shifts.csv; OQ-36): every responder
  is on duty all day and there is no shift end, so A-36 does not apply (no drive
  back, no overtime); decisions follow the A1 event timing (A-24 option 2, from
  the CSV); statistics.txt has no A2 lines and Config.describe() is unchanged.
  Regression test: on data/Scenarios/Scenario1-3 both kernel modes reproduce
  results/ byte for byte.

***
## A-33 — Forecast target and its window

Date: 2026-12-08

Who: Daniil Sukhovii

Context: A-26 predicts the zone distribution of incidents in [t, t + 30 min).
  A day ends at 43 200 s; there are no dispatches after it (A-25), but
  after-job moves happen until then, so a forecast is needed up to 43 200 s.

Options:
1. Truncated window: target y_z(t) = n_z[t, t_end) / Σ_z n_z[t, t_end),
   t_end = min(t + 1800, 43 200). Samples with Σ_z n_z = 0 are skipped in
   training and in the cross-entropy evaluation, and their number is reported.
2. Train only on t ≤ 41 400; after that use the model anyway.
3. After 41 400 s: no forecast moves (fall back to on-site or return).
Training samples are taken at t = 0, 180, …, 43 020 of each day (grid 180 s).
  The grid applies to training and to the forecast evaluation only; in the
  simulation the forecast is computed at every after-job decision time.

Analysis: Option 1 keeps the target defined until the end of the day; the
  shorter window gives a noisier target in the last 30 min. Option 2 applies the
  model to clock values it never saw. Option 3 adds a second policy.
  Grid 180 s: 240 samples per day, 23 040 on the 96 training days and 5 760 on
  the 24 validation days, 12 times fewer than with the 15-s tick of A-24.
  Neighbouring samples share 90 % of their window, so they are not independent;
  days are kept whole in the training / validation split.

Decision: 1; grid 180 s

***
## A-34 — Forecast at the start of the day

Date: 2026-12-08

Who: Daniil Sukhovii

Context: A-26 builds the features from incidents released in the last W seconds
  (W = length of the feature window). For t < W this window is cut off by the
  start of the day, and the first incident comes at 0–674 s (R4). T-28.

Options:
a. Fallback: for t < W the forecast is the hourly mean m_z(h(t)), not the MLP.
   m_z(h) = share of zone z among the incidents of clock hour h on the training
   days; the same m_z(h) as the hourly-mean baseline of A-29; saved with the
   preprocessing (T-27).
b. No fallback: features of a cut-off window are normalised by its actual
   length; the MLP is used for every t.
c. The MLP learns a correction to the prior: p̂ = softmax(log m(h) + f(x)).
Samples with t < W, if a is chosen:
i.  left out of training and of the forecast evaluation;
ii. used in training, left out of the forecast evaluation.

Analysis: a is easy to explain: without recent incidents the best available
  forecast is the prior. Its cost is a jump in the forecast at t = W. c needs a
  change in my forward pass and backpropagation. With ii, the training set
  keeps all 240 grid points of a day (A-33). The forecast evaluation compares
  the MLP with the baselines on the same samples t ≥ W only; for t < W all three
  give the same forecast anyway. The fallback forecasts are still used by the
  simulation, so they are part of the dispatch metrics of A-29.

Decision: a + ii

***
## A-35 — Feature window W

Date: 2026-12-08

Who: Daniil Sukhovii

Context: A-26 builds features from incidents released in the last W seconds;
  A-34 uses W for the start-of-day fallback. R5: the hot zone persists for
  about an hour.

Options:
1. W = 1800 s.
2. W = 3240 s.
3. W = 3600 s.
4. Two feature blocks: [t − 1800, t) and [t − 2700, t − 1800).

Analysis: Check on the 96 training days (seed 42), 9 zones of A-27: forecast =
  zone shares of the incidents released in the last W, smoothed with the hourly
  mean m_z(h); target = zone shares in [t, t + 1800); grid 180 s, t ≥ 7200,
  19 080 samples. Cross-entropy: W = 900: 1.987; 1800: 1.960; 2700: 1.968;
  3240: 1.979; 3600: 1.985; 5400: 2.026; hourly mean only: 2.116.
  W = 1800 beats W = 3240 on 86 of 96 days (mean difference 0.018, sd 0.015).
  Option 4 gives 1.957, a negligible gain for a second feature block.
  This is a smoothed-persistence proxy, not the MLP.

Decision: W = 1800 s.

***
## A-36 — End of a shift

Date: 2026-12-09

Who: Daniil Sukhovii

Context: OQ-27, A-23 a. Every responder's start_location is a station of its own
  type (responders.csv); gaps between shifts are 7 200 s; median route 543 s (R4);
  17 of 70 shifts end at 43 200 s.

Options:
1. When its shift ends, or at the end of its overtime job (A-23, option 1), a
   responder that is not at its start_location drives back to it by the A*
   route, off duty, by the rules of --after-job return (D-01).
2. The same, but to the nearest station of its own type; the next shift starts
   there (replaces A-23 a).
3. No move; A-23 a places the responder at start_location at its next shift start.
Drive time after shift_end: a. counted as overtime; b. reported separately.

Analysis: Returning the vehicle and the equipment is part of the job, so the
  drive back is overtime (a), and it also happens after 43 200 s. Option 1 does
  not change dispatch: off-duty responders are not dispatched (A-23 c), and the
  next shift starts at start_location either way; it makes A-23 a physical, as
  the drive always ends within the 2-h gap. Option 2 changes A-23 a / b and the
  baseline, and the hot zone lasts about an hour (R5), so the end position says
  little about demand 2 h later.

Decision: 1 + a, in every --after-job mode and also after 43 200 s.
  A move in progress at shift_end (return, or a forecast move of A-31) is
  finished first; the drive to start_location starts from where it ends.
  No route back: the responder stays where it is (as OQ-07); A-23 a places it at
  start_location at the start of its next shift.
  Overtime of a shift = max(0, t_back − shift_end), where t_back is the arrival
  at start_location, or the end of the last job if there is no route back.

***
## A-999 — <Short name>

<This is a template and should remain at the bottom of the file, but not be presented in tables.>

Date: <Last modified date.>

Who: <The name of the person or persons filling this out.>

Context: <The context in which assumptions and choices occur.>

Options: <Description of possible solutions and assumptions.
Should be indexed for quick reference.>

Analysis: <Optional.
An explanation of why a particular option was chosen.
You can also describe an option that was not named here.>

Decision: <Quick confirmation: option index, or custom variant from Analysis.>

***







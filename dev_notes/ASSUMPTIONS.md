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
| A-12 | One responder per incident | one responder per incident | [D add.] |
| A-13 | Static road states | road states are static during the simulation (reports refer to t = 0) | [D add.] |
| A-14 | Local weather | weather is local to the reported road | [D add.] |
| A-15 | Direction-dependent reports | reports depend on the direction of the road (`from → to`) | [D add.] |
| A-16 | Fractional seconds | fractional seconds are allowed and must not be truncated | [D add.] |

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







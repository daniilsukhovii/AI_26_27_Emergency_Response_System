# Open questions
 
Source: A1 `SPEC.md` §11 (now `docs/SPEC.md` §11). All questions resolved by the student on 2026-11-08; answers are binding for the implementation.
 
| ID | Short name | Decision/status | A1 ID |
|---|---|---|---|
| OQ-01 | HMM first step | Accepted: default | OQ-1 |
| OQ-02 | Traffic factor for roads without observations | Accepted default `initial` | OQ-2 |
| OQ-03 | v_max = 30 m/s hard-coded in [F] vs CLAUDE.md "no hard-coded scenario values" | Accepted: default | OQ-3 |
| OQ-04 | CSP formulation inside the rolling horizon | Accepted: (a) default; (b) default; (c) default | OQ-4 |
| OQ-05 | Responder already at the incident location | Accepted: default | OQ-5 |
| OQ-06 | When an incident is declared "unhandled" | Accepted: default | OQ-6 |
| OQ-07 | Return mode without a route back | Accepted: default | OQ-7 |
| OQ-08 | Greedy baseline | Accepted: default | OQ-8 |
| OQ-09 | Deadline misses in the validator | Accepted: default | OQ-9 |
| OQ-21 | Several responders for one incident | Answered: A-21 | — |
| OQ-22 | One responder covering several skills of one incident | Answered: A-21 | — |
| OQ-23 | Service start when team members arrive at different times | Answered: A-22 | — |
| OQ-24 | Handled, deadline met and response time for a multi-skill incident | Answered: A-22 | — |
| OQ-25 | A team in plan.json | Answered: A-22 (E204 replacement in SPEC_A2 §7) | — |
| OQ-26 | `availability` columns versus shifts at t = 0 | Answered: A-23 | — |
| OQ-27 | Dispatch near the end of a shift | Answered: A-23, A-36 | — |
| OQ-28 | Responder whose shift ends during a job | Answered: A-23 | — |
| OQ-29 | Planning an off-duty responder for a later job | Answered: A-23 | — |
| OQ-30 | Decision times with `release_until` | Answered: A-24 | — |
| OQ-31 | End of the 12-hour day | Answered: A-25 | — |
| OQ-32 | Spatial unit for demand statistics | Answered: A-27 | — |
| OQ-33 | Workload and number of generated days | Answered: A-29 | — |
| OQ-34 | Validator codes that replace E204 for teams | Accepted: proposal (option 2) | — |
| OQ-35 | E501 when the end of the day leaves incidents unhandled | Accepted: proposal (option 1) | — |
| OQ-36 | A2 rules in the A1 profile and byte-identical `results/` | Accepted: proposal (a), (b); (c) changed; A-32 updated | — |
| OQ-37 | Departure and commitment of a team | Accepted: proposal (c) | — |
| OQ-38 | Planned destination of a forecast move that has not started | Accepted: proposal (option 1) | — |
| OQ-39 | A-24 option 2 ablation with the generator | Accepted: proposal (option 1) | — |
| OQ-40 | Duty edge cases | Accepted: (a), (c) as proposed; (b) changed | — |
| OQ-41 | Feature vector of the MLP | Accepted: proposal (d = 32) | — |
| OQ-42 | MLP architecture and training settings | Accepted: proposal | — |
| OQ-43 | Persistence forecast | Accepted: proposal | — |
| OQ-44 | Extra ablations and the statistical comparison | Accepted: statistics as proposed; ablations 1–6 run, 7 if time permits | — |
| OQ-45 | Greedy planner for teams | Accepted: proposal | — |
| OQ-46 | Cost for teams and overtime | Accepted: proposal (option 1) | — |
| OQ-47 | A1 calls of `simulate` under the A2 signature | Accepted: option 3 | — |
| OQ-48 | Overtime of a shift whose last job ends inside the next shift | Accepted: option 2| — |
| OQ-49 | Edge cases found by the A2 validator (03b) and T-BASEFREEZE | Accepted: proposals (a)–(d) | — |
| OQ-50 | W402 at service ends in forecast mode | Accepted: option 2 | — |

***
## OQ-01 — HMM first step

Date: 2026-11-08; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: ASSUMPTIONS.md gives no convention for whether `initial` is P(X_1) or P(X_0). Default `pi_is_t1` (α_1 = π·B(o_1)). S2 H2→N8 final state: t1-convention (0.010113, 0.282220, 0.707666) vs t0-convention (0.010050, 0.281349, 0.708602).

Question: Is the HMM `initial` distribution P(X_1) or P(X_0), i.e. which convention does the first filtering step use?

Answer: Accepted: default.

***
## OQ-02 — Traffic factor for roads without observations

Date: 2026-11-08; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: [D 8] only covers observed roads. S2 has observations on 3 of 28 usable roads, S3 on 10 of 58 — so this choice affects most edges. Options: `initial` (Σπ·mult; analogue of D6; default), `neutral` (1.0), `stationary` (π∞; ASSUMPTIONS D8 itself calls it "worse"). S1 is unaffected (all roads observed).

Question: Which traffic factor is used for roads that have no traffic observations?

Answer: Accepted default `initial`. `neutral` and `stationary` are evaluated in the sensitivity analysis (§5.16, T-SIM-7).

***
## OQ-03 — v_max = 30 m/s hard-coded in [F] vs CLAUDE.md "no hard-coded scenario values"

Date: 2026-11-08; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: Default: v_max = maximum road speed of the loaded graph (30 in every scenario, so all numbers are unchanged).

Question: Where does the speed bound v_max of the A* heuristic come from, if scenario values may not be hard-coded?

Answer: Accepted: default.

***
## OQ-04 — CSP formulation inside the rolling horizon

Date: 2026-11-08; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: ASSUMPTIONS.md fixes the objective and the techniques but not: (a) whether domains include busy responders (default: yes, departure at free_at, only free responders' first jobs are committed); (b) the service order of several incidents planned on one responder (default: fixed by order_key — this matches the tie-break of [T 3]; alternative: search over orders); (c) whether an incident may be deferred (no value / ⊥) — default: no; every incident with a non-empty domain gets a responder (with ⊥ and a "pessimistic" cost, an already-lost incident could be deferred forever = starvation); (d) consequence: hard constraints are mostly unary, so forward checking prunes only chained-reachability violations and values whose bound ≥ incumbent (cost-based FC). An alternative with an AllDifferent constraint (one new incident per responder per event) makes FC classical but requires (c) to be answered.

Question: How is the CSP formulated inside the rolling horizon: do domains include busy responders, how are several incidents planned on one responder ordered, may an incident be deferred, and what does forward checking prune?

Answer: Accepted: (a) default; (b) default; (c) default. (d) cost-based forward checking as described; the AllDifferent alternative is not used.

***
## OQ-05 — Responder already at the incident location

Date: 2026-11-08; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: Occurs in data: S2 I3 at N2 and R10 (Security) starts at N2. Assignment's path example always has ≥ 2 nodes. Default: path `[N2]`, travel 0 s, accepted by the validator (E302/E301 hold trivially). Related: [T 10] says a responder on a node without usable outgoing roads "cannot be dispatched" — default interpretation: cannot be dispatched to another node, but may serve an incident at its own node.

Question: What path and travel time does a responder get when it already stands at the incident location, and may a responder on a node without usable outgoing roads serve an incident at its own node?

Answer: Accepted: default.

***
## OQ-06 — When an incident is declared "unhandled"

Date: 2026-11-08; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: [D 4] "no capable responder can reach it at all" — reachability depends on responder positions, which change over time (directed graph). Default: the incident stays pending, is re-checked at every event, and is declared unhandled at the end of the simulation; E501 checks against final positions.

Question: When is an incident declared "unhandled", given that reachability changes as responders move?

Answer: Accepted: default.

***
## OQ-07 — Return mode without a route back

Date: 2026-11-08; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: [D 2] does not say what happens if no usable route from the incident location to `start_location` exists. Default: responder stays at the incident location and is free at finish; warning in the event log; validator mirrors the rule.

Question: What happens in `return` mode when no usable route leads from the incident location back to `start_location`?

Answer: Accepted: default.

***
## OQ-08 — Greedy baseline

Date: 2026-11-08; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: Not defined in the sources. Default (§5.10): priority/deadline order, earliest-arrival free responder, no reservations. Used only for comparison and as CSP incumbent.

Question: How is the greedy baseline planner defined?

Answer: Accepted: default. Two functions as in §5.10: `greedy_planner` (free-now
    responders, no reservations) is the comparison baseline;
    `greedy_assignment` (includes busy responders and their queues) is the
    CSP incumbent only.

***
## OQ-09 — Deadline misses in the validator

Date: 2026-11-08; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: Default: warnings (W401), not errors, because [D 4] allows late assignment while [A §5.1] requires a "valid" plan — confirm that "valid" does not include "all deadlines met".

Question: Are deadline misses errors or warnings in the validator, i.e. must a "valid" plan meet all deadlines?

Answer: Accepted: default. Reason: some deadlines cannot be met by any responder
    even on all-Open roads (e.g. S2 I4: best arrival 34.3 s with no slack for
    any Congested road), so hard deadlines would make the plan invalid or force
    leaving incidents unserved. Validity = feasibility (capability, roads,
    timing, no overlaps); deadlines are part of the objective [D 11] and are
    reported in statistics.

***
## OQ-21 — Several responders for one incident

Date: 2026-12-06; answer recorded 2026-12-08

Who: Claude Code (claude-opus-5-5), A2 recon (dev_notes/prompts/A2/01_recon.md); answer: Daniil Sukhovii.

Context: Assignment 2 §2.2: a multi-skill incident "can only be resolved if all skills are on scene". The package README: "Resolve an incident only when all required skills are on scene." Neither text says whether the skills may come from different responders. A-12 says one responder per incident. In 120 generated days (seed 42, 48,862 incidents), every incident can be covered by one responder that is on duty at its timestamp (report R4). For some combinations the single-responder choice is small: `Medical emergency;Rescue` has 1–2 single coverers on duty in every hour (R5, R10), but 18–40 two-responder teams. `Security;First aid` has 0–2 single coverers on duty, but 21–50 two-responder teams (report R6, item 11).

Question: May several responders together serve one incident, with the union of their skills covering the required skills? Or does A-12 (one responder per incident) stay in force?

Answer: Yes (A-21, decision 2). An incident is served by a team of at most two
    responders whose skills together cover all required skills; a pair is allowed only if
    neither member covers the incident alone (minimal covers). A-21 replaces A-12.

***
## OQ-22 — One responder covering several skills of one incident

Date: 2026-12-06; answer recorded 2026-12-08

Who: Claude Code (claude-opus-5-5), A2 recon (dev_notes/prompts/A2/01_recon.md); answer: Daniil Sukhovii.

Context: The responders have 2–4 skills each (report R2). All 19,612 two-skill incidents in the generated days have at least one responder in the roster who holds both skills (report R4). The sources do not say whether one responder on scene counts for every required skill it holds, or whether each required skill needs its own responder.

Question: Does one responder that holds several of an incident's required skills cover all of those skills at once? Or must each required skill be covered by a different responder?

Answer: Yes (A-21, decision 2). A responder that holds all required skills covers
    the incident alone; a second responder is added only when no single member covers it
    (minimal covers).

***
## OQ-23 — Service start when team members arrive at different times

Date: 2026-12-06; answer recorded 2026-12-08

Who: Claude Code (claude-opus-5-5), A2 recon (dev_notes/prompts/A2/01_recon.md); answer: Daniil Sukhovii.

Context: This applies only if OQ-21 allows teams. A-01 defines `time` as the departure time of one responder. The A1 rule says work lasts `time_required` seconds after arrival (A1 §3.2; README: "The work duration is `time_required` seconds after arrival"). With several responders, arrivals differ. The sources do not say when the work starts, or how long an early member is occupied.

Question: When does the `time_required` work start if the team members arrive at different times (first arrival, last arrival, or another rule)? When is each member free again?

Answer: A-22, option 1. Service (`time_required`) starts when the last team member
    arrives. Members who arrive earlier wait on site and stay occupied; every member is free
    again at the end of the service, after which the after-job rule applies (A-02, A-31).
    Trap case: T-21.

***
## OQ-24 — Handled, deadline met and response time for a multi-skill incident

Date: 2026-12-06; answer recorded 2026-12-08

Who: Claude Code (claude-opus-5-5), A2 recon (dev_notes/prompts/A2/01_recon.md); answer: Daniil Sukhovii.

Context: A-09 (response time = arrival − timestamp), A-10 (% of deadlines met over all incidents) and the A1 deadline rule ("latest time at which the responder must arrive") each assume one arrival per incident. 40.1 % of the generated incidents need two skills (report R4). Today `erp/stats.py` `compute_statistics` takes one timeline entry per incident (report R6).

Question: For an incident whose skills arrive with different responders or at different times: when is it "handled", when is its deadline "met", and which arrival defines its response time? Is an incident with only part of its skills on scene counted as handled?

Answer: A-22, metrics a–c. Handled = all team members have arrived (an incident
    with only part of its skills on scene is not handled). Response time = last arrival −
    timestamp. Deadline met if the last arrival ≤ deadline. Trap case: T-21.

***
## OQ-25 — A team in plan.json

Date: 2026-12-06; answer recorded 2026-12-08

Who: Claude Code (claude-opus-5-5), A2 recon (dev_notes/prompts/A2/01_recon.md); answer: Daniil Sukhovii.

Context: Assignment 2 §2.1: "Existing output formats … continue to apply unless changed below". §2.2 changes no output format. A1 `plan.json` entries carry one `responder_id` and one `incident_id`. The A1 validator rejects a second entry for the same incident (E204, `erp/validate.py` `reconstruct_timeline`). This applies only if OQ-21 allows teams.

Question: How does `plan.json` record several responders serving one incident? For example: one entry per responder with the same `incident_id`, or a changed format. Which validator rules replace E204?

Answer: A-22, plan.json i: one entry per responder in the A1 format; the same
    `incident_id` may occur once per team member. Which validator rules replace E204:
    E204 is replaced by validator codes defined in SPEC_A2 §7. Related trap case: T-26.

***
## OQ-26 — `availability` columns versus shifts at t = 0

Date: 2026-12-06; answer recorded 2026-12-08

Who: Claude Code (claude-opus-5-5), A2 recon (dev_notes/prompts/A2/01_recon.md); answer: Daniil Sukhovii.

Context: In `responders.csv` all 30 responders are `Available` with `time_until_available = 0`. In `shifts.csv`, 13 of them (R2, R3, R8, R9, R10, R12, R13, R18, R19, R22, R23, R28, R29) are not on duty at t = 0 (report R3). The README: "Check duty and availability separately." The A1 code treats `Available` as free at 0 (A-02 context, `Responder.free_at_start`). In the A1 run on training day 0, 16 dispatches happened before the responder's first shift (report R6).

Question: How do `availability` / `time_until_available` combine with the shift intervals? In particular, what does `Available` mean for a responder that is off duty at t = 0?

Answer: A-23 c. Duty and availability are checked separately: only a responder
    that is both on duty and available may be assigned; `availability` /
    `time_until_available` only say whether the responder is busy. A responder that is
    `Available` but off duty at t = 0 is not busy, but cannot depart before its
    `shift_start`; it may be planned with departure ≥ `shift_start` (A-23 b). Trap case: T-22.

***
## OQ-27 — Dispatch near the end of a shift

Date: 2026-12-06; answer recorded 2026-12-08

Who: Claude Code (claude-opus-5-5), A2 recon (dev_notes/prompts/A2/01_recon.md); answer: Daniil Sukhovii.

Context: A shift is `[shift_start, shift_end)` (Assignment 2 §2.2). Jobs last 360–2400 s plus travel (report R4). For 1,818 of 48,862 incidents (3.72 %), every single responder that covers the incident and is on duty at release ends its shift before `deadline + time_required`. In the A1 run on training day 0, 8 jobs finished after the responder's shift ended (report R6). The sources do not say whether a job may run past `shift_end`.

Question: May a responder be dispatched to a job that it cannot finish (or reach) before its `shift_end`? If yes, does it finish the job past the end of the shift? Does it then return to its base or stay where it is?

Answer: A-23, option 1: a departure is allowed at any time during a shift, and a job
    that runs past `shift_end` is finished as overtime. Option 2 (departure only if the job
    ends before `shift_end`) is a flag. After the job the responder drives back to its
    `start_location` by the A* route (A-36), in every `--after-job` mode and also after
    43 200 s; the drive is part of the overtime. If no route back exists, it stays where it
    is, and A-23 a places it at its `start_location` at the start of its next shift.
    Trap cases: T-23, T-25.

***
## OQ-28 — Responder whose shift ends during a job

Date: 2026-12-06; answer recorded 2026-12-08

Who: Claude Code (claude-opus-5-5), A2 recon (dev_notes/prompts/A2/01_recon.md); answer: Daniil Sukhovii.

Context: Assignment 2 §3: "distinguish being free from being on duty". The A1 code has only one state, `free_at` (`ResponderState`). All 30 responders have 2–3 shift intervals with off-duty gaps between them (report R3). A-02 (`on-site`) leaves a responder at the incident location after a job. The sources do not say where an off-duty responder is, or where it begins its next shift.

Question: What are the states of a responder in the middle of a job when its shift ends: on duty or off duty, free or busy? Where is a responder when its next shift starts: at its last position or at its `start_location`?

Answer: A-23, option 1: the responder finishes the job as overtime, i.e. it is off
    duty and busy until the job ends, then off duty and not busy until its next shift. At
    the start of its next shift it is at its `start_location` (A-23 a). Trap case: T-23.

***
## OQ-29 — Planning an off-duty responder for a later job

Date: 2026-12-06; answer recorded 2026-12-08

Who: Claude Code (claude-opus-5-5), A2 recon (dev_notes/prompts/A2/01_recon.md); answer: Daniil Sukhovii.

Context: OQ-04(a) put busy responders into the CSP domains, departing at their `free_at`. With shifts, a responder can also be off duty now and on duty later in the same day. The roster is public (Assignment 2 §2.2), so the start of the next shift is known in advance.

Question: May the planner put an off-duty responder into a domain, or reserve it for a pending incident, with departure at its next `shift_start`? Or are only on-duty responders candidates?

Answer: Yes (A-23 b). An off-duty responder may be planned for a later job with a
    departure time ≥ its next `shift_start`; the assignment is committed only at departure
    (as busy responders in OQ-04 a). Trap case: T-22.

***
## OQ-30 — Decision times with `release_until`

Date: 2026-12-06; answer recorded 2026-12-08

Who: Claude Code (claude-opus-5-5), A2 recon (dev_notes/prompts/A2/01_recon.md); answer: Daniil Sukhovii.

Context: A-03: decisions at events (an incident appears / a responder becomes free). `erp/simulate.py` finds the next event from the timestamps of incidents that have not yet been released (line 101). `release_until(t)` returns incidents with `timestamp <= t`; it does not tell when the next incident will come. The README example steps once per 60 s; it says "You can choose a timing resolution appropriate to your model". With 60-s steps, an incident waited up to 59 s before release on training day 0 (report R1).

Question: At which simulation times does the system call `release_until` and the planner? Fixed steps (which size), responder events plus fixed steps, or another rule? Is the next incident's timestamp an allowed input to the simulation clock?

Answer: A-24, option 1. `release_until(t)` and the planner run at events: a
    responder becomes free, a shift boundary, and a tick every Δ = 15 s. The next incident's
    timestamp is not an input to the clock. Option 2 (the A1 rule: an event at the next
    incident's timestamp) is kept only as an ablation that measures the delay. Trap case:
    T-24.

***
## OQ-31 — End of the 12-hour day

Date: 2026-12-06; answer recorded 2026-12-08

Who: Claude Code (claude-opus-5-5), A2 recon (dev_notes/prompts/A2/01_recon.md); answer: Daniil Sukhovii.

Context: Days are 12 h; the last timestamp is 43,198 s. 542 of 48,862 incidents have a deadline after 43,200 s (maximum 45,720 s). Every shift ends at or before 43,200 s, so after the end of the day nobody is on duty (report R3, R4).

Question: Does the simulation stop at 43,200 s or continue until all released incidents are served? Who can serve incidents that are still pending or in progress at 43,200 s? How are such incidents counted?

Answer: A-25, option 1. After 43 200 s there are no new dispatches; jobs already
    in progress are finished; incidents still in the queue are counted as "unhandled (end
    of day)". Trap case: T-25.

***
## OQ-32 — Spatial unit for demand statistics

Date: 2026-12-06; answer recorded 2026-12-08

Who: Claude Code (claude-opus-5-5), A2 recon (dev_notes/prompts/A2/01_recon.md); answer: Daniil Sukhovii.

Context: The README's DL example predicts "demand by district". Assignment 2 §2.2 speaks of "recurring but noisy patterns in location". The public files define no districts: nodes have only `id, name, x, y, type` (report R2). The generator's own spatial partition is inside `load_city` in `incident_generator.py`, which the planner must not use (report R1). In report R5, a 3 × 2 grid over the public bounding box (my reporting choice) shows a within-hour concentration of 56 % in one cell.

Question: Which spatial unit (nodes, a grid, regions around stations, or another unit) do the learning component and its statistics use, and how is it derived from public data?

Answer: A-27, option 1. 9 zones, one per station (H1–H3, F1–F3, P1–P3): each node
    belongs to the station with the shortest travel time, computed from the public graph
    only, not from the generator's districts (D-22). Used by A-26, A-31, A-33 … A-35.

***
## OQ-33 — Workload and number of generated days

Date: 2026-12-06; answer recorded 2026-12-08

Who: Claude Code (claude-opus-5-5), A2 recon (dev_notes/prompts/A2/01_recon.md); answer: Daniil Sukhovii.

Context: Assignment 2 §2.2 and the README give 96 training and 24 validation days as an example ("You may justify a different number"). The README suggests a separate evaluation seed, e.g. `--seed 73 --evaluation 8`. `--demand-scale` defaults to 1.0, "the tested workload"; scale 0.7 gave 298 / 275 / 287 incidents on training days 0–2, compared with 420 / 381 / 401 at 1.0 (report R1).

Question: Which seeds, numbers of training / validation / evaluation days and demand scale are used for training, model selection and the frozen evaluation?

Answer: A-29, option 1. Seed 42: 96 training and 24 validation days; seed 73: 30
    evaluation days; demand scale 1.0; stress test at scale 1.3. The model is frozen during
    the evaluation.

***
## OQ-34 — Validator codes that replace E204 for teams

Date: 2026-12-09; answer recorded 2026-12-09

Who: Claude Code (claude-opus-5-5), SPEC_A2 draft (dev_notes/prompts/A2/02_spec_a2.md); answer: Daniil Sukhovii.

Context: OQ-25 is answered by A-22 i (one entry per responder, the same `incident_id` once per
  team member), but "which validator rules replace E204" was left for SPEC_A2 §7. A1 E204 rejects
  any second entry for an incident (`src/erp/validate.py` `reconstruct_timeline`), and the A1 test
  `test_E204_duplicate_incident` appends an exact copy of an entry. A-21 allows teams of at most two
  members, and only minimal covers.
  Options: (1) new codes E205–E207 replace E204 completely, and the A1 test is changed to expect
  the new code; (2) E204 is kept, narrowed to an exact duplicate (the same responder and incident
  twice), and new codes are added for the team rules.
  Proposal (not a decision): option 2. E204 = the same (`responder_id`, `incident_id`) pair twice
  (the A1 test still holds); E205 = more than 2 entries for one incident; E206 = a 2-entry team
  whose union of capabilities does not cover the required skills; E207 = a 2-entry team that is not
  minimal (one member covers alone). E401 keeps its code for a 1-entry incident whose responder
  lacks a required skill.

Question: Which validator codes and meanings replace E204 for teams? Does E204 disappear, or does it stay
  with a narrower meaning?

Answer: Accepted: proposal (option 2). E204 stays, narrowed to the same (`responder_id`,
    `incident_id`) pair twice, so the A1 test still holds; E205 = more than 2 entries for one
    incident; E206 = a 2-entry team that does not cover the required skills; E207 = a 2-entry
    team that is not minimal. E401 keeps its code for a 1-entry incident (SPEC_A2 §7.2).

***
## OQ-35 — E501 when the end of the day leaves incidents unhandled

Date: 2026-12-09; answer recorded 2026-12-09

Who: Claude Code (claude-opus-5-5), SPEC_A2 draft (dev_notes/prompts/A2/02_spec_a2.md); answer: Daniil Sukhovii.

Context: A1 E501 is an error: an incident is absent from the plan although a capable responder
  could reach it from its final position (OQ-06). A-25 ends dispatch at 43 200 s and counts the
  queue as "unhandled (end of day)", so in the A2 profile a reachable incident can legally be absent.
  The A1 test `test_E501_reachable_incident_missing` runs on A1 Scenario1.
  Options: (1) E501 stays in the A1 profile; in the A2 profile an absent incident gets W501 (no
  covering team in the roster), W502 (none can reach from its start locations) or a new W503
  ("unhandled, end of day"); (2) a new error for an absent incident that some covering team could
  have served before 43 200 s while idle and on duty (harder to define and check); (3) E501 as in A1
  in both profiles.
  Proposal (not a decision): option 1.

Question: Which rule replaces E501 when the end of the day (A-25) leaves reachable incidents unhandled? Is
  it an error or a warning?

Answer: Accepted: proposal (option 1). A1 profile: E501 unchanged. A2 profile: no E501; an
    absent incident gets W501, W502 or the new W503 "unhandled (end of day)" (SPEC_A2 §7.2, §7.3).

***
## OQ-36 — A2 rules in the A1 profile and byte-identical `results/`

Date: 2026-12-09; answer recorded 2026-12-09

Who: Claude Code (claude-opus-5-5), SPEC_A2 draft (dev_notes/prompts/A2/02_spec_a2.md); answer: Daniil Sukhovii.

Context: A-32: "shifts, releases and the end of the day (A-23 … A-25) apply in both modes.
  Regression test: on data/Scenarios/Scenario1-3 both modes reproduce results/." Three A2 rules
  would change the A1 outputs:
  (a) A-24 releases an incident at the first 15-s tick at or after its timestamp. A1 timestamps that
  are not multiples of 15 s: S1 50; S2 10, 20, 40, 50; S3 2 750, 3 250, 4 600, 5 000. Their
  dispatches and response times would change.
  (b) New statistics lines (overtime, 1-/2-skill split, A-29) and new `Config` fields printed by
  `Config.describe()` would change `results/Scenario*/statistics.txt` and the "Baseline:" line of
  `results/sensitivity.md`.
  (c) A-36: at the end of the all-day shift (43 200 s) every responder that is not at its
  start_location drives back. E501 / W502 use the final positions (OQ-06), so these could change.
  Proposal (not a decision): in the A1 profile (no shifts.csv): (a) decision times follow the A1 rule
  (A-24 option 2, from the CSV); (b) no A2 lines in statistics.txt; `describe()` unchanged, A2
  settings in a separate `describe_a2()` line printed only in the A2 profile; (c) E501 / W502 use the
  positions at the end of the last job, before the A-36 drive. Everything else (A-23, A-25, A-36
  overtime) still applies; none of it changes A1 outputs.

Question: Which A2 rules are switched off or changed in the A1 profile, so that both kernel modes reproduce
  `results/` byte for byte? In particular: which decision times, which statistics.txt content, and
  which final positions for E501 / W502?

Answer: Accepted for (a) and (b); (c) changed. In the A1 profile (no shifts.csv):
    (a) decision times follow the A1 rule (A-24 option 2, from the CSV); (b) no A2 lines in
    statistics.txt, `describe()` unchanged, A2 settings only in `describe_a2()`, printed only in the
    A2 profile; (c) there is no shift end, so A-36 does not apply: no drive back and no overtime;
    E501 / W502 use the final positions as in A1. A-32 is updated: "both modes" means both kernel
    modes. Every other A2 rule applies unchanged (SPEC_A2 §0.2).

***
## OQ-37 — Departure and commitment of a team

Date: 2026-12-09; answer recorded 2026-12-09

Who: Claude Code (claude-opus-5-5), SPEC_A2 draft (dev_notes/prompts/A2/02_spec_a2.md); answer: Daniil Sukhovii.

Context: A-22 fixes the service start (last arrival) and A-23 b says an assignment is committed
  only at departure. OQ-04 a commits only the first job of a free responder. Neither says when the
  second member of a team departs if the first is free now and the second later, or what happens to
  the incident after the first member has departed. If the partner is never dispatched before
  43 200 s, the plan holds an incomplete team: the member's entry does not cover the incident alone
  (E401), and the member waits on scene.
  Options: (a) each member departs when it is free (per-member commit); the team is fixed at the
  first departure, and the incident stays a variable whose domain holds only teams with the
  committed member; (b) as (a), but the partner is reserved and cannot be re-planned; (c) the team
  departs together, at the earliest time at which all members are free and on duty, and is committed
  only then.
  Proposal (not a decision): (c). plan.json never holds an incomplete team; a free member stays
  re-plannable until its partner is ready; cost: the early member does not pre-position. New error
  E408: entries of one team with different `time`. The hand fixture T-TS3 gives the same cost under
  (a) and (c); only the partner's departure differs (0 vs 850).

Question: When does each member of a two-responder team depart, and when is the team committed? What
  happens if only one member has departed when the day ends?

Answer: Accepted: proposal (c). The team departs together, at the earliest time at which
    all members are free and on duty, and is committed only then; a free member stays
    re-plannable until its partner is ready. New error E408 (SPEC_A2 §5.2, §5.7, §7.2).

***
## OQ-38 — Planned destination of a forecast move that has not started

Date: 2026-12-09; answer recorded 2026-12-09

Who: Claude Code (claude-opus-5-5), SPEC_A2 draft (dev_notes/prompts/A2/02_spec_a2.md); answer: Daniil Sukhovii.

Context: A-31: in `--after-job forecast` the destination is chosen at the end of service, from the
  forecast at that time (A-33). The CSP plans busy responders with later departures (OQ-04 a), so
  its schedule needs the position and free time after each planned job. In return mode these are
  known (start_location). For a forecast move that starts in the future, the station is unknown at
  planning time.
  Options: (1) plan as if the responder will drive to s*(r, now), the station chosen with the
  forecast at the planning time; (2) plan as on-site (position = incident location, free at the
  service end); (3) plan as return (start_location).
  Proposal (not a decision): option 1. It keeps "only the destination differs from return" (A-31) and
  costs one station choice per responder and event. A move already in progress is planned with its
  real destination and arrival time.

Question: Which destination and free time does the planner assume for a responder whose forecast move
  after a planned job has not started yet?

Answer: Accepted: proposal (option 1). The planner assumes a move to s*(r, now), the station
    chosen with the forecast at planning time; a move in progress is planned with its real
    destination and arrival time (SPEC_A2 §5.2, §6.7).

***
## OQ-39 — A-24 option 2 ablation with the generator

Date: 2026-12-09; answer recorded 2026-12-09

Who: Claude Code (claude-opus-5-5), SPEC_A2 draft (dev_notes/prompts/A2/02_spec_a2.md); answer: Daniil Sukhovii.

Context: A-24 keeps option 2 (an event at the timestamp of the next incident, as in A1) as an
  ablation that measures the release delay of the 15-s tick. T-24 expects the decision at 107 in
  that mode. `IncidentGenerator` exposes only `release_until(t)`; the next timestamp is held in the
  private `_incidents`, which A-30 forbids. A CSV replay knows the next timestamp.
  Options: (1) the ablation runs only with CSV replay: the harness takes the next decision time from
  the CSV (a clock oracle) and never passes it to the planner or the forecaster; (2) emulate it with
  the generator by a 1-s tick (exact only because generated timestamps are integers, R1); (3) drop
  the ablation.
  Proposal (not a decision): option 1, `CsvReplaySource.next_timestamp_after` (SPEC_A2 §2.4), flag
  `--event-timing incident` accepted only with `--scenario`.

Question: How is the A-24 option 2 ablation run on generated days, given that the generator does not
  expose the next incident's timestamp and its private state is forbidden?

Answer: Accepted: proposal (option 1). The ablation runs only with CSV replay
    (`CsvReplaySource.next_timestamp_after`, a clock oracle never passed to the planner or the
    forecaster); `--event-timing incident` is accepted only with `--scenario` (SPEC_A2 §2.4, §2.5).

***
## OQ-40 — Duty edge cases

Date: 2026-12-09; answer recorded 2026-12-09

Who: Claude Code (claude-opus-5-5), SPEC_A2 draft (dev_notes/prompts/A2/02_spec_a2.md); answer: Daniil Sukhovii.

Context: A-23 and A-36 do not cover three cases: (a) a job that is still running when the
  responder's next shift starts (possible when a team member waits long for its partner; gaps between
  shifts are 7 200 s, R3), which conflicts with A-23 a "at the start of each shift the responder is
  stationed at start_location"; (b) the strict flag (A-23 option 2) allows a departure "only if the
  work is completed before the end of the shift", while A-36 calls the drive back part of the job;
  (c) two intervals of one responder that touch (end = next start; none in the city, R3).
  Proposal (not a decision): (a) the job is not interrupted (T-09); when it ends the responder is on
  duty, so the after-job rule of the mode applies instead of A-36; (b) "work completed" = end of
  service, the drive back not included; (c) touching intervals are merged into one, with warning
  I017.

Question: (a) What happens to a responder whose job is still running when its next shift starts? (b) Under
  the strict flag, must the A-36 drive back also end before shift_end? (c) Are touching shift
  intervals one shift or two?

Answer: (a) Accepted: the job is not interrupted (T-09); when it ends the responder is on
    duty, so the after-job rule of the mode applies instead of A-36. (b) Changed: "work completed"
    follows A-36, so it includes the drive back: under the strict flag a departure is allowed only if
    F + T(loc(i), start_location(m)) ≤ shift_end for every member m; the drive term is 0 if there is
    no route back, and in the A1 profile, where A-36 does not apply (OQ-36 c). (c) Accepted:
    touching intervals are merged into one, with warning I017 (SPEC_A2 §3.2, §3.3, E406).

***
## OQ-41 — Feature vector of the MLP

Date: 2026-12-09; answer recorded 2026-12-09

Who: Claude Code (claude-opus-5-5), SPEC_A2 draft (dev_notes/prompts/A2/02_spec_a2.md); answer: Daniil Sukhovii.

Context: A-26 fixes the target (zone distribution in the next 30 min) and the model (numpy MLP);
  A-35 fixes the window W = 1 800 s and A-34 the hourly-mean fallback. No entry lists the input
  features. They may use only released incidents and public information (Assignment 2 §2.2, A-30).
  R5: the hot zone persists for about an hour; skills follow the clock.
  Proposal (not a decision), d = 32: the zone shares of the incidents released in [t − W, t) (9); their
  number divided by its training mean (1); the hourly mean m_z(h(t)) (9); one-hot clock hour (12); a
  flag for the second half of the hour (1).

Question: Which input features does the MLP use, and how is each normalised?

Answer: Accepted: proposal (d = 32): zone shares of the incidents released in [t − W, t) (9);
    their number divided by its training mean (1); the hourly mean m_z(h(t)) (9); one-hot clock
    hour (12); second-half-of-the-hour flag (1) (SPEC_A2 §6.4).

***
## OQ-42 — MLP architecture and training settings

Date: 2026-12-09; answer recorded 2026-12-09

Who: Claude Code (claude-opus-5-5), SPEC_A2 draft (dev_notes/prompts/A2/02_spec_a2.md); answer: Daniil Sukhovii.

Context: A-26 fixes forward pass, backpropagation, SGD, softmax and cross-entropy, but no
  activation, number of hidden units, learning rate, batch size, number of epochs, initialisation,
  random seed or selection rule. The package README: "Use validation days to select settings". The
  hand fixture in SPEC_A2 §10.10 gives values for both tanh and ReLU.
  Proposal (not a decision): one hidden layer; tanh; n_h ∈ {16, 32, 64} × η ∈ {0.01, 0.03, 0.1} chosen
  by validation cross-entropy (t ≥ W); minibatch B = 64; at most 60 epochs with early stopping on the
  validation cross-entropy; W ~ N(0, 1/fan_in), b = 0; one numpy Generator(PCG64(0)) for
  initialisation and shuffling; no regularisation; no retraining on training + validation.

Question: Which activation, hidden size, learning rate, batch size, number of epochs, initialisation, seed
  and selection rule does the training use?

Answer: Accepted: proposal. One hidden layer, tanh; n_h ∈ {16, 32, 64} × η ∈ {0.01, 0.03,
    0.1} chosen by validation cross-entropy (t ≥ W); B = 64; at most 60 epochs with early stopping;
    W ~ N(0, 1/fan_in), b = 0; numpy Generator(PCG64(0)) for initialisation and shuffling; no
    regularisation; no retraining on training + validation (SPEC_A2 §6.5, §6.6).

***
## OQ-43 — Persistence forecast

Date: 2026-12-09; answer recorded 2026-12-09

Who: Claude Code (claude-opus-5-5), SPEC_A2 draft (dev_notes/prompts/A2/02_spec_a2.md); answer: Daniil Sukhovii.

Context: A-29 compares the forecast cross-entropy with "the hourly-mean and persistence forecasts".
  Raw persistence (zone shares of the last W) gives probability 0 to zones without recent incidents,
  so its cross-entropy is infinite whenever such a zone has incidents in the target window. A-35 used
  a "smoothed-persistence proxy" (shares smoothed with the hourly mean) but does not give the
  smoothing.
  Proposal (not a decision): q_z(t) = (c_z[t − W, t) + κ · m_z(h(t))) / (N[t − W, t) + κ), with κ chosen on
  the validation days from {0.5, 1, 2, 5, 10}.

Question: How is the persistence forecast defined, including its smoothing, so that its cross-entropy is
  finite?

Answer: Accepted: proposal. q_z(t) = (c_z[t − W, t) + κ · m_z(h(t))) / (N[t − W, t) + κ), κ
    chosen on the validation days from {0.5, 1, 2, 5, 10} (SPEC_A2 §6.10).

***
## OQ-44 — Extra ablations and the statistical comparison

Date: 2026-12-09; answer recorded 2026-12-09

Who: Claude Code (claude-opus-5-5), SPEC_A2 draft (dev_notes/prompts/A2/02_spec_a2.md); answer: Daniil Sukhovii.

Context: A-28 fixes the baselines and A-29 the days and metrics. The A-entries name these
  ablations: A-24 option 2, the A-23 strict flag, `--a1-kernels` (A-32), A-31 option 2 a. Assignment 2
  §8 grades "tradeoffs between performance measures" and "alternative explanations". No entry fixes
  the statistical comparison.
  Proposal (not a decision): paired per-day differences over the 30 evaluation days (mean, sd, 95 %
  t-interval, number of days better) and one table with all metrics side by side. Extra ablations:
  `--forecaster hourly` and `--forecaster persistence` in the after-job decision, and the team
  greedy planner.

Question: Which ablations beyond those named in the A-entries are run, and which statistical comparison
  and presentation of trade-offs is used?

Answer: Statistics: accepted as proposed (paired per-day differences over the 30
    evaluation days: mean, sd, 95 % t-interval, number of days better; one table per scale with all
    metrics side by side). Ablations, each on the 30 evaluation days at scale 1.0: run (1)
    `--event-timing incident` (A-24 option 2, CSV replay), (2) `--duty-rule strict` (A-23 option 2),
    (3) `--a1-kernels` (A-32), (4) `--forecast-skill-weight none` (A-31 option 2 a), (5)
    `--forecaster hourly` and (6) `--forecaster persistence` in the after-job decision. (7)
    `--planner greedy` (team greedy) only if time permits (SPEC_A2 §9.4, §9.5).

***
## OQ-45 — Greedy planner for teams

Date: 2026-12-09; answer recorded 2026-12-09

Who: Claude Code (claude-opus-5-5), SPEC_A2 draft (dev_notes/prompts/A2/02_spec_a2.md); answer: Daniil Sukhovii.

Context: OQ-08 defines two greedy functions for single responders: `greedy_assignment` (CSP
  incumbent, includes busy responders) and `greedy_planner` (comparison, free-now only, no
  reservations). A-21 adds teams; no entry says how the greedy functions choose between one-member
  and two-member teams.
  Proposal (not a decision): incumbent = in order_key order, the team with the earliest service start
  given the teams already chosen, ties (team size, natural ids); comparison = in order_key order, the
  team whose members are all on duty and idle now, earliest service start, a responder used at most
  once per event, no reservations.

Question: How do the two greedy functions choose teams?

Answer: Accepted: proposal. Incumbent: in order_key order, the team with the earliest service
    start given the teams already chosen, ties (team size, natural ids). Comparison baseline: in
    order_key order, the team whose members are all on duty and idle now, earliest service start,
    a responder used at most once per event, no reservations (SPEC_A2 §5.6).

***
## OQ-46 — Cost for teams and overtime

Date: 2026-12-09; answer recorded 2026-12-09

Who: Claude Code (claude-opus-5-5), SPEC_A2 draft (dev_notes/prompts/A2/02_spec_a2.md); answer: Daniil Sukhovii.

Context: A-11 fixes the lexicographic cost (missed Critical, missed High, missed Medium/Low,
  Σ response time). A-22 redefines arrival as the last arrival of the team. A-23 allows overtime and
  A-29 reports it, but no entry says whether the cost contains overtime, or whether a two-responder
  team should be avoided when a single responder gives the same cost.
  Options: (1) the 4 A1 components with arrival := service start, nothing else; (2) a fifth component:
  total overtime; (3) a fifth component: number of responders used.
  Proposal (not a decision): option 1; single responders win only on exact ties, through the value
  order (team size before natural ids).

Question: Does the CSP cost for teams contain anything beyond the 4 A1 components with arrival := service
  start, e.g. overtime or team size?

Answer: Accepted: proposal (option 1). The 4 A1 components with arrival := service start;
    overtime is reported, not optimised; single responders win only on exact ties, through the
    value order (SPEC_A2 §5.3).

***
## OQ-47 — A1 calls of `simulate` under the A2 signature

Date: 2026-12-09; answer recorded 2026-12-09

Who: Claude (claude.ai chat, Claude Opus 5.5), consistency check of SPEC_A2 (D-23); answer: Daniil Sukhovii.

Context: SPEC_A2 §1.3, §10 and §10.14 require that no A1 test is changed. Five A1 test calls use
  the A1 signature `simulate(s, net, cfg, planner, router)` with an A1 planner (incident →
  responder id): `tests/test_simulate.py` lines 49, 59, 68, 147 and `tests/test_traps.py` line 34.
  SPEC_A2 §4 adds two required parameters (`source`, `after_job`), L-AST3 forbids `simulate.py` to
  read `.incidents` of the scenario, and §1.4 forbids `simulate` to import `release`, where
  `CsvReplaySource` lives (§2.4). Under these three rules the A1 calls fail unless the tests change.
  Options:
  (1) `source` and `after_job` become optional (default None). `IncidentSource` and
  `CsvReplaySource` move from `release.py` to a new module `src/erp/replay.py`, which `simulate` may
  import; `release.py` keeps only `GeneratorSource` and stays the only module that imports
  `incident_generator`. With `source=None`, `simulate` builds `CsvReplaySource(s.incidents)`; this
  is the only read of `s.incidents` in `simulate.py`, and L-AST3 allows exactly this one. With
  `after_job=None` the policy follows `cfg.after_job`. A planner value that is a responder id is
  wrapped as `(r,)`.
  (2) Keep §4 and L-AST3 as they are and change the five A1 test calls so that they pass a source
  and a policy (an exception to "no A1 test is changed", recorded as a D-entry).
  (3) As (1), but the A2 loop gets its own name `simulate_day(...)` with `source` and `after_job`
  required; `simulate(...)` keeps the A1 signature and only builds the defaults and calls it.
  `run.py`, `evaluate.py` and the A2 tests call `simulate_day`; L-AST3 checks `simulate_day`.
  Proposal (not a decision): option 3. The A1 tests stay byte-identical, the A2 code path never
  reads `s.incidents`, and CSV replay applies the same release rule as the generator (§2.4).

Question: How do the five A1 test calls of `simulate` with the A1 signature keep working, without
  breaking "no A1 test is changed" (§1.3), L-AST3 or the dependency rule of §1.4?

Answer: Accepted; Option (3) has been selected: as in (1), the A2 loop gets its own name `simulate_day(...)`.

***
## OQ-48 — Overtime of a shift whose last job ends inside the next shift

Date: 2026-12-09

Who: Claude Code (claude-opus-5-5), M1 build (`dev_notes/prompts/A2/03_m1_build.md`); answer: Daniil Sukhovii

Context: SPEC_A2 §3.5 defines `overtime(r, j) = max(0, t_back(r, j) − e_j)`, with t_back = the
  arrival at start_location of the drive that follows e_j, or e_j if the responder is idle at its
  start_location at e_j, or the end of its last job if there is no route back. OQ-40 (a) decides
  that a job still running at the next shift start s_{j+1} is not interrupted and that, when it
  ends, the after-job rule of the mode applies (not A-36), because the responder is on duty again.
  In that case there is no drive back after e_j, so none of the three cases of §3.5 gives t_back
  for shift j. The city cannot produce the case today (gaps of 7 200 s between the shifts of one
  responder, R3; time_required ≤ 2 400 s in the 180 generated days), but a fixture or another
  roster can. `simulate_day` raises `NotImplementedError("OQ-48")` on this path.
  Options: (1) t_back(r, j) = the end F of that job, so overtime = F − e_j (the work after e_j is
  counted, the after-job move in the next shift is not); (2) t_back(r, j) = s_{j+1}, so overtime =
  s_{j+1} − e_j (the gap is counted as overtime, the rest is work in shift j + 1); (3) the job is
  counted in both shifts and t_back as in option 1, with the next shift's own overtime computed as
  usual.
  Proposal (not a decision): option 2, because duty in shift j + 1 is not overtime (A-23).

Question: Which t_back, and therefore which overtime, does shift j get when the job of shift j
  ends after the next shift start s_{j+1} of the same responder?

Answer: Accepted: option 2.
  Addition (2026-12-09, after 03c): (a) a job that runs through one or more whole later shifts
  closes each of them the same way: t_back(r, k) = s_{k+1} for every shift k it crosses;
  (b) a drive back or after-job move that is still running at s_{j+1} is capped the same way:
  t_back(r, j) = min(end of the move, s_{j+1}). Neither case occurs with the city roster.

***
## OQ-49 — Edge cases found by the A2 validator (03b) and T-BASEFREEZE

Date: 2026-12-10; answer recorded 2026-12-10

Who: Claude Code (claude-opus-5-5), A2 validator session (`03b_validator_a2_answer.md`, conflicts 2
  and 3, W402); Claude (claude.ai chat, Claude Opus 5.5), T-BASEFREEZE (D-27); answer: Daniil Sukhovii

Context: (a) SPEC_A2 §3.2 places a responder at its start_location at a shift start (A-23 a), but
  OQ-40 (a) lets a job of an earlier shift run on, after which the after-job rule of the mode
  applies; the validator followed §3.2 literally for the next departure. (b) SPEC_A2 does not
  redefine W402; the A1 formula would warn on almost every departure delayed to the next tick, so
  the validator warns only when a team leaves later than the first decision time after it could
  first leave together on duty (strict rule included). (c) §3.5 gives t_back = "end of its last
  job" if there is no route back; after a forecast move (M2) the responder is at the move's end.
  (d) T-BASEFREEZE (§10.13) re-runs B-onsite and B-return on evaluation days 0 and 1: four day
  runs of about 30–50 min each (D-27), and `results/a2_baseline/` exists only after step 2 of §9.6.
  Cases (a) and (c) cannot occur with the city roster (gaps of 7 200 s).

Question: (a) Where does a responder start its next departure after a job that ran into its next
  shift? (b) Which W402 rule holds in the A2 profile? (c) Which t_back holds after a forecast move
  when there is no route back? (d) How does T-BASEFREEZE run?

Answer: Accepted: the proposals.
  (a) OQ-40 (a) holds: the responder is where the job (and the after-job rule of the mode) left
      it; A-23 a places a responder at start_location only at the start of a shift in which it is
      idle.
  (b) The validator's rule is accepted as the A2 W402 (informational).
  (c) t_back = the end of the move, capped at s_{j+1} (as OQ-48 addition (b)).
  (d) T-BASEFREEZE is opt-in (environment variable ERP_BASEFREEZE=1) and is skipped with a reason
      while `results/a2_baseline/` is missing; the student runs it once after M2.

***
## OQ-50 — W402 at service ends in forecast mode

Date: 2026-12-10; answer recorded 2026-12-11

Who: Claude Code (claude-opus-5-5), M2 build (`dev_notes/prompts/A2/04_m2_build_answer.md`);
  answer: Daniil Sukhovii

Context: SPEC_A2 §4 (iv) makes a service end in forecast mode a decision time only for the
  after-job move; an incident released there waits for the next tick. The A2 W402 rule (OQ-49 b)
  counts service ends as decision times, so it warns when a team could have left at a service end.
  In the forecast smoke run of M2 (check 6b) this gave one W402 (I207: could depart 24 040.72 s,
  departed 24 045 s).
  Options:
  1. Plan at every service end in forecast mode (changes §4 and the planner after the tag
     a2-baseline).
  2. Keep §4 (iv); a W402 at a service end in forecast mode is expected and informational.

Question: Does the planner plan at service ends in forecast mode?

Answer: Accepted: option 2. The planner is unchanged; such W402 warnings are expected.

***
## OQ-999 — <Short name>

<This is a template and should remain at the bottom of the file, but not be presented in tables.>

Date: <Last modified date.>

Who: <The name of the person or persons filling this out.>

Context: <Optional.
The context in which the question is asked.
Can describe a problem, ambiguity, or description of a situation.>

Question: <Full description of the question.
Should only contain questions, not a description of the situation.>

Answer: <Full answer to the question.>
***
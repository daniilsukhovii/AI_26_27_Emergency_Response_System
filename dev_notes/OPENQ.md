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

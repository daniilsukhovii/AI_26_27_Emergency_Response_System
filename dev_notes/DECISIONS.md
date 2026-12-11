# Design decisions

| ID | Short name | Decision/status | A1 ID |
|---|---|---|---|
| D-01 | Under-specified "return to base" mode (decision #2) | accepted | D01 |
| D-02 | Machine translation silently changed the meaning of ASSUMPTIONS.md | accepted | D02 |
| D-03 | Interface code in SPEC.md is a contract, not verified code | accepted | D03 |
| D-04 | Inconsistent statistics.txt example in SPEC.md §2.2 | modified | D04 |
| D-05 | Traffic factor for roads without observations (SPEC OQ-2) | accepted | D05 |
| D-06 | Prompt 2 rewritten to match SPEC.md; ablation flags deferred | (1) accepted; (2) accepted, deferred | D06 |
| D-07 | A* ran without its heuristic in production | accepted | D07 |
| D-08 | CSP kernel deviations from SPEC §5.9 | accepted | D08 |
| D-09 | Ablation runs evaluated themselves with their own simplified model | accepted | D09 |
| D-10 | Independent audit session (Prompt 4) and fixes (Prompt 5) | accepted, AUD-2 not modified | D10 |
| D-21 | Migration to the WDD template | accepted | — |
| D-22 | The recon was reading the generator's hidden code | accepted | — |
| D-23 | Consistency checks in Claude chat sessions | accepted | — |
| D-24 | Docstring format for A2 code | accepted | — |
| D-25 | Runtime of the CSP planner on 12-hour A2 days | accepted: Options (1), (2), and (3) have been selected. | — |
| D-26 | The --jobs test compared two different --out paths | accepted: option 3 | — |
| D-27 | Evaluation scope and CSP node limit for the A2 runs | accepted | — |
| D-28 | Migration leftovers AQ-21 … AQ-24 closed | accepted: option 1 for each | — |

***
## D-01 — Under-specified "return to base" mode (decision #2)

Phase: pre-SPEC review of ASSUMPTIONS.md

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Context: my own extension of the plan: CLI flag to choose whether a responder
stays on site or returns after a job.

LLM review found: the mode was not defined — return destination, whether the
responder is occupied while driving back, and how the validator reconstructs the
responder's position (the return trip is not an assignment in plan.json).

LLM proposed: --after-job on-site|return; return = A* route to start_location;
occupied until arrival; return trip not written to plan.json; validator derives
position and free time with the same rule.

How found: — (not recorded in A1)

Analysis: — (not recorded in A1)

Change: — (not recorded in A1)

Decision: accepted  — allows you to answer the relevant question during the project defense by running the CLI; the definition is precise enough for testing.

Cost/risk: extra logic in simulate.py and validate.py; first candidate to move
to "future work" if time runs short.

***
## D-02 — Machine translation silently changed the meaning of ASSUMPTIONS.md

Phase: pre-SPEC review of ASSUMPTIONS.md

Date: 2026-11-07; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Tool: DeepL Translator (deepl.com), Ukrainian -> English; text was pasted in
separate chunks, so the translator had no context of the whole document.

LLM review found (semantic errors, would change system behaviour):
  - decision #6: "road without reports" -> "unpaved road";
  - trap 1: "no capable responder" -> "no available responder" (a temporarily
    busy responder would make an incident "unhandled" instead of waiting);
  - trap 5: "missed deadline" -> "skipped" (contradicts decision #4: assign late);
  - decision #1: "responder becomes free" -> "transponder release";
  - decision #11: "missed Critical deadlines" -> "omitted Critical". 
  - Wording errors (meaning unclear, not wrong): garbled consequence of #1,
  "processed data" (#9), "dispatches are recorded now" (#3), "for all paths"
  instead of "for every road", "route" instead of "road" (trap 6), "=<". 
  - Also found: traps 3 and 10 were not testable as written (my original
  phrasing, not a translation error).

How found: review of the file against the Ukrainian plan before writing SPEC.md;
  the errors were not visible when reading the English text on its own.

Change: replaced ASSUMPTIONS.md with the corrected version; I checked every line
  against the original Ukrainian decisions.

Context: — (not recorded in A1)

Analysis: — (not recorded in A1)

Decision: accepted

Lesson: ASSUMPTIONS.md is executed "exactly" by the coding agent, so a
  plausible-sounding mistranslation becomes a wrong requirement. From now on:
  documents that drive generation are written directly in English or
  translated as a whole and checked against a glossary of key terms (capable vs
  available, missed vs unhandled, road vs route, departure vs arrival).

***
## D-03 — Interface code in SPEC.md is a contract, not verified code

Phase: review of SPEC.md (Prompt 1 output), before Prompt 2

Date: 2026-11-08; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Observation: SPEC.md contains Python-like blocks (dataclasses, function
  signatures, docstrings, pseudocode of the simulation loop). I first suspected
  the agent had ignored "Do not write code yet".

Analysis: done_when 1 of Prompt 1 explicitly asked for function signatures and
  data structures, so the blocks are the requested interface contract. No
  "# STUDENT:" function has a body in SPEC.md; pseudocode exists only for
  infrastructure (simulate loop, §5.11).

LLM review found: the blocks were never executed and are not valid as written.
  Example: Config (§5.1) declares a dict default in a frozen dataclass, which
  raises "ValueError: mutable default class 'dict' ... use default_factory"
  when run.

Change: none in SPEC.md; the snippets are treated as a contract for names,
  types and units.

How found: — (not recorded in A1)

Context: — (not recorded in A1)

Decision: accepted — the Python-like contract is acceptable.

Lesson: generated specification code looks authoritative but is unverified;
  only code that has been run counts as checked.

***
## D-04 — Inconsistent statistics.txt example in SPEC.md §2.2

Phase: review of SPEC.md (Prompt 1 output), before Prompt 2

Date: 2026-11-08; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

LLM generated: the header block of the example was copied verbatim from the
  assignment (5 handled, 2 responders, 65.7 s, Deadlines met 100.0%), while the
  "Details" block describes a different, invented run (7 incidents, 4 met ->
  57.1%, Critical 50.0%).

Problem: by [D 10] the header line "Deadlines met" and "Deadlines met (all
  incidents)" are the same value, so the example contradicted my own decision.
  The agent could implement the header as a separate metric, or fit test T-ST5
  to the copied numbers. A second inconsistency was found during the follow-up
  check: "1 late" but "W401 x2" (W401 = missed deadline of a handled incident;
  the two unhandled incidents produce W501 and W502, not W401).

How found: my own review of SPEC.md (header 100.0% vs details 57.1%); the
  W401 count was found by the LLM when checking my finding.

Change: replaced the example in §2.2 with one consistent run (header 57.1%,
  no value copied from the assignment example), added an explicit line that the
  header value equals "Deadlines met (all incidents)", and corrected the
  validation line to "3 warnings (W401 x1, W501 x1, W502 x1)".

Context: — (not recorded in A1)

Analysis: — (not recorded in A1)

Decision: modified — saved with corrections.

Lesson: illustrative examples in a spec act as requirements for the coding
  agent; every number in an example must follow the spec's own formulas.

***
## D-05 — Traffic factor for roads without observations (SPEC OQ-2)

Phase: review of SPEC.md (Prompt 1 output), before Prompt 2

Date: 2026-11-08; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

LLM generated: SPEC flagged that ASSUMPTIONS.md [D 8] covers only roads with
  traffic observations, offered three options (initial / neutral /
  stationary) and proposed `initial` as default.

Why it matters: observations exist on 3 of 28 usable roads in S2 and 10 of 58
  in S3, so this choice sets the traffic factor of most edges there (S1 is
  unaffected: every road is observed).

Options: initial = Σ π(L)·mult(L) (S1/S3 1.110, S2 1.145), consistent with
  [D 6] (no evidence -> prior); neutral = 1.0 (ignore traffic where unknown);
  stationary = long-run distribution (S1/S3 1.2071, S2 1.2288; more pessimistic).

LLM review suggested: evaluate `neutral` in the sensitivity analysis.

Change: accepted `initial` as default; SPEC §5.16 changed from a full grid to
  one-factor-at-a-time variations from a baseline, with unobserved_traffic ∈
  {neutral, stationary} added; new test T-SIM-7 (S1 must be unchanged).

How found: — (not recorded in A1)

Context: — (not recorded in A1)

Analysis: — (not recorded in A1)

Decision: accepted — saved with improvements, due to an optimal choice and the addition of a new test coating.

Report: limitation + sensitivity row; if results in S2/S3 change noticeably,
  the conclusions depend on an unobserved quantity, and the report must say so.

***
## D-06 — Prompt 2 rewritten to match SPEC.md; ablation flags deferred

Phase: before Prompt 2

Date: 2026-11-09; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Problem: Prompt 2 was drafted in the plan before SPEC.md existed. It named
  kernel functions that SPEC defines differently (e.g. hmm.forward vs
  forward_filter, csp.solve vs three functions), cited wrong SPEC sections
  (§3 for signatures, §6 for tests), listed CLI flags that conflict with SPEC
  §5.15 (--allocator vs --planner, --seed), and said "do not write the
  validator" although SPEC derives statistics from the validator timeline and
  uses the validator's Dijkstra in tests.

How found: LLM review of Prompt 2 against SPEC.md.

LLM proposed: (1) rewrite Prompt 2 to reference SPEC.md instead of repeating
  its lists; (2) add use_bayes/use_hmm (--no-bayes, --no-hmm) and test T-W8 to
  SPEC.md, because the ablation in the experiments needs them and the existing
  flags cannot express "no Bayes".

Change: (1) applied: Prompt 2 now refers to SPEC.md, SPEC wins on conflicts,
  reference implementations for tests go to tests/reference.py, validate.py is
  created as a stub for a later independent session.
  (2) deferred: SPEC.md was not changed before Prompt 2, so the scaffold has no
  --no-bayes/--no-hmm (confirmed in the repository after Prompt 2). The SPEC
  change and its implementation are scheduled right before Prompt 3 (implemented in commit c9b6d0ac). 

Context: — (not recorded in A1)

Analysis: — (not recorded in A1)

Decision: (1) accepted; (2) accepted, deferred — the deviation from the original scenario in Prompt 2 was already a significant change, so it was decided to break it down into several steps.

Lesson: a prompt drafted before the spec must be re-checked against it; a prompt
  should reference the spec rather than restate it.

***
## D-07 — A* ran without its heuristic in production

Phase: review after the student kernels (before Prompt 3)

Date: 2026-11-09; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Problem: astar treats h=None as h=0; RouteCache (production path) calls
  astar(net, u, v) without h, so every route was computed by uniform-cost
  search. euclidean_heuristic was only called by tests. All tests passed,
  because A* with h=0 is still optimal (T-A7 compares costs only).

How found: LLM code review: euclidean_heuristic has no caller in erp/.
  Measured on S3 all pairs: 8450 node expansions with h=0 vs 7795 with h.

Change: astar defaults to euclidean_heuristic(net, goal) when h is None

Context: — (not recorded in A1)

Analysis: — (not recorded in A1)

Decision: accepted — a “lambda _: 0.0” from the IDE's autocomplete passed the tests, which is, of course, an unintentional mistake by the student.

***
## D-08 — CSP kernel deviations from SPEC §5.9

Phase: review after the student kernels (before Prompt 3)

Date: 2026-11-11; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Found: (1) select_unassigned_variable orders by priority first, domain size
  second, i.e. not MRV as specified (T-C3 passed only because its fixture has
  equal priorities); (2) values are ordered by partial schedule cost instead of
  domain order; (3) the incumbent was accepted if any (not all) of its values
  were in the domains; (4) docstrings/comments contradicted the code (two
  docstrings in select_unassigned_variable, "natural order" vs string order;
  "=" instead of "∝" in bayes.py).

How found: LLM code review against SPEC §5.9 and the docstrings.

Change: (1) MRV restored: (domain size, order_key);
  (2) kept: values ordered by partial schedule cost.
Cheaper values first find a good incumbent earlier, so B&B prunes more.
The sorted order also allows a break instead of continue, which by itself changes nothing.
  (3) fixed; (4) texts corrected.

Context: — (not recorded in A1)

Analysis: — (not recorded in A1)

Decision: accepted

***
## D-09 — Ablation runs evaluated themselves with their own simplified model

Phase: review after Prompt 3 (validator)

Date: 2026-11-09; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Problem: experiments judged every plan with the network it was planned on.
  Plans made without Bayes looked best (S1 --no-bayes: 100% deadlines met) —
  because that network assumes every road is Open.

How found: LLM review: re-validated the ablation plans with the baseline network
  (Bayes + HMM): S1/S3 --no-bayes 4 x E304 (routes over roads with
  P(Blocked) >= tau) plus E404; S2/S3 --no-hmm 2-5 x E404 (travel times
  underestimated, jobs overlap). Baseline plans: 0 errors in both views. The
  agent's own limitation list pointed at the cause: the validator cannot tell
  which network a plan was made with.

Change: sensitivity.py reports self-evaluated and baseline-evaluated columns
  (commit dc223aef); SPEC §5.16 updated.

Context: — (not recorded in A1)

Analysis: — (not recorded in A1)

Decision: accepted.

Report: ablation shows that both components change the decisions; the
  baseline-evaluated view is still an expectation, not ground truth (L1); Monte
  Carlo evaluation (plan D1) is the next step.

***
## D-10 — Independent audit session (Prompt 4) and fixes (Prompt 5)

Phase: after experiments, before the report

Date: 2026-11-11; migrated 2026-12-06

Who: Daniil Sukhovii (A1); migrated by Claude Code (claude-opus-5-5)

Found: 8 code/test defects (each with a failing test) + 9 doc/test-quality
  defects (04_audit_answer.md). Most important: AUD-1 — the D09 fix was
  incomplete: plans with E404 under the baseline model still got baseline
  averages, so ablated plans could look better because their jobs overlapped;
  AUD-2 — D08 claimed a change that git showed was never made; AUD-5/6 — the
  D07 and D08 bugs would still pass the whole suite (no regression tests).

How found: fresh Claude Code session without history (Prompt 4); claims checked
  against git history and by running mutants.

Change: AUD-7 and DOC-a fixed by me, D08 corrected (95f7a1e). Accepted and fixed
  by Prompt 5: AUD-1 (acbe882), AUD-3 (33202b9), AUD-4 (4b32904), AUD-5/6
  (18592ec), AUD-7 test kept (6caced1), AUD-8 (88e19d6), DOC-b..d (c312ae2),
  TST-a (4c3750c), TST-b/c (772465f), TST-d (fda1885), OQ-1 pi·A for
  pi_is_t0 (b66c69f); results/ snapshot (82d7e34). AUD-2 not modified; SPEC §5.9 corrected instead
  (b47bd4b). Default S1-S3 statistics unchanged; in the sensitivity table every
  plan that is invalid under the baseline model now shows "n/a (infeasible)".

Context: — (not recorded in A1)

Analysis: — (not recorded in A1)

Decision: accepted, AUD-2 not modified — When the cheapest values are tried first, the first complete solution found is more likely to be close to the optimal one.
In this case, `best_cost` becomes small early on, and more branches are pruned from the tree—both in the loop and in `forward_check`, which also uses `best_cost`.
With `domain order`, good solutions may be found later, the bound remains weak for longer, and the search explores more nodes.

Lesson: a fix is only finished when a test would catch the original bug; an
  entry in the decision log is not evidence that the code changed.

***
## D-21 — Migration to the WDD template

Phase: A2-0 migration

Date: 2026-12-06

Who: drafted by Claude Code (claude-opus-5-5); decision: Daniil Sukhovii

How found: Migration prompt `dev_notes/prompts/A2/00_migration.md` and the answers in
  `dev_notes/prompts/A2/00a_migration_answers.md`, before any Assignment 2 work.

Context: Assignment 2 continues in this repository. The WDD template (`README.md`, `data/`,
  `src/`, `tests/`, `docs/SPEC.md`, `dev_notes/`) is deliberately general, so the A1 layout
  and notes had to be adapted to it without changing what the system does (tag 1.00.0).
  Base: tag 1.00.0 + 3 commits on main: cf36b7c (prompt records moved to `prompts/A1/`, plus
  `prompts/A2/00_migration.md`); 90fe24a (`Assignment2.pdf` committed in the root by the student,
  unlike what 00a says; the same commit adds the first version of `00a_migration_answers.md` and
  `00b_migration_verify.md`); 5f2db17 (`00a_migration_answers.md`, final version). The branch then
  has 6 migration commits (0/5 ... 5/5) plus 86cfbe9 (the student's Decision line).

Analysis: Behaviour is unchanged: code changed only in paths and imports (Migration 2/5);
  415 tests pass; `src/run.py` for Scenario1-3 and `src/experiments/sensitivity.py` reproduce
  `results/` byte for byte; every `# STUDENT:` function is byte-identical to 1.00.0.

Change: the template was extended as follows (each item: extension — reason).
  1. `results/` at the repository root — tracked A1 reference outputs; the README regenerate
     commands and the migration check compare against it; the template has no results folder.
  2. `outputs/` at the root, git-ignored — default output folder of `src/run.py` (relative to
     the working directory) and of the sensitivity script; moving it would change behaviour.
  3. `docs/assignments/` — holds `Assignment1.pdf` and `Assignment2.pdf` (the latter was
     committed in the root on main by the student first (90fe24a) and moved here in Migration 1/5
     at the student's request (given in the chat of the migration session, not recorded in
     00/00a; confirmed by the student in 00c)).
  4. `dev_notes/prompts/A1/` and `dev_notes/prompts/A2/` — verbatim records of prompts and
     answers, byte-identical to their last committed versions (A1: 1.00.0; A2: the branch base);
     `04_audit_answer.md` was first restored to its 1.00.0 text (Migration 0/5).
  5. `src/erp/`, `src/run.py`, `src/experiments/` — `src/` subfolders as the template allows;
     `run.py` stays outside the package so that `python src/run.py` and `import run` keep working.
  6. `pytest.ini` `pythonpath = src .` — tests import `erp` and `run` as top-level modules (from
     `src/`) and `tests.fixtures` (from the root); no extra conftest or packaging was added.
  7. Path constants: `tests/fixtures.py` gets `SRC = REPO / "src"` and
     `SCENARIOS = REPO / "data" / "Scenarios"`; the subprocess tests put `SRC` on `PYTHONPATH`;
     `tests/test_integration.py` reads `SRC / "erp"`; `src/experiments/sensitivity.py` uses
     `REPO = parents[2]` and puts `src/` on `sys.path`.
  8. Extra fields in D-entries — A1 fields that the template does not have (Tool, LLM review
     found, LLM proposed, Cost/risk, Lesson, Observation, LLM generated, Problem, Why it matters,
     Options, LLM review suggested, Report, Found) are kept verbatim in their A1 order; Date and
     Who follow Phase; missing template fields are inserted before Decision as
     "— (not recorded in A1)".
  9. Index tables (ID | short name | decision/status | A1 ID) at the top of ASSUMPTIONS,
     DECISIONS, OPENQ, TRAPCASES and ACTIVEQUEUE; the -999 template entry is not listed.
  10. ASSUMPTIONS preamble "Preamble (A1, frozen)" — the A1 units line and §2 Formulas have no
     entry form, so they are kept verbatim above the entries and not edited.
  11. A1 entries in TRAPCASES start with an "Original (A1):" line; TRAPCASES and OPENQ have a
     one-line source note above the index; A-entry Options name their A1 source.
  12. Date of migrated entries = date of the last A1 commit that changed the entry's text,
     followed by "; migrated 2026-12-06"; Who = A1 author and migrating agent.
  13. ID policy — A1 entries keep their A1 numbers (A-01..A-16, D-01..D-10, OQ-01..OQ-09,
     T-01..T-10); IDs 12-20 are used only for A-12..A-16; IDs from 21 on are for Assignment 2.
     Older references ([D n], [T n], Dnn, OQ-n) in code, tests, SPEC and prompts are not
     rewritten; the mapping is in the note at the top of `docs/SPEC.md` and in `README.md`.
  14. `docs/SPEC.md` — one blockquote at the top (frozen A1 spec, `src/` and `data/` paths,
     ID mapping); the rest is byte-identical to 1.00.0.
  15. `.gitignore` = the template's file plus the project lines (`outputs/`, `.idea/`, `.venv/`).
  16. `data/`, `src/`, `tests/` READMEs = template text plus a short "In this project" list.
  17. `CLAUDE.md` — four new rules (folders; -999 formats and IDs from 21; PENDING — student;
     prompts are never edited); the existing rules are unchanged.
  18. `TRAPCASES.md` index column "Test coverage" in place of "Decision/status" — A1 trap cases
     have no status; the column gives the number of test functions in `tests/test_traps.py` that
     cover each trap case, which A1 does not record.

Audit: findings of the independent check (`dev_notes/prompts/A2/00b_migration_verify_answer.md`),
  decided by the student in `dev_notes/prompts/A2/00c_migration_fixes.md`; id — decision — fix commit.
  - MIG-1 — accepted — 7e89379
  - MIG-2 — modified — 2fddebd
  - MIG-3 — accepted — 90c5f7a
  - MIG-4 — accepted — a9f2481
  - MIG-5 — accepted — a9f2481
  - MIG-6 — accepted — a9f2481
  - MIG-7 — accepted — 2daf7bb
  - MIG-8 — accepted — 2fe6aef
  - MIG-9 — modified — 24baa29
  - MIG-10 — modified — 2ee2cf2
  - MIG-11 — rejected — no change
  - MIG-12 — accepted — 3740677
  - MIG-13 — accepted — 87b5896

Decision: accepted

***

## D-22 — The recon was reading the generator's hidden code

Phase: A2-1 recon

Date: 2026-12-06

Who: Daniil Sukhovii

How found: the agent's report (`dev_notes/prompts/A2/01_recon_answer.md`, the “Hidden code” section
  and R1) and its chat messages.

Context: For R1, the agent read `incident_generator.py` and `demand_process.py`. The goal is to
  check how `release_until` works. Assignment 2 §2.2 prohibits the use of
  hidden demand rules, seeds, and future strings as model inputs. Reading the code
  is not prohibited, but this constitutes the use of an LLM, which must be disclosed.

Analysis:
  - The report does not include any numerical generator parameters: intensities, patterns, weights,
    or schedules.
  - The R4/R5 figures were calculated solely from the generated CSV files and the public files in the `city/` directory.
  - The following items were included in the report from the code:
    - names of hidden functions;
    - a qualitative description of `--demand-scale`: it scales the main flow, while a small separate
      group of incidents is not scaled (`demand_process.py:90-112`);
    - the very fact that the generator has its own division of the city into districts (`load_city`).
  - None of this serves as input to the model. The training zones (OQ-32) are defined
    from the public graph, not from the generator’s districts.
  - Risk: if a decision is later based on these qualitative facts,
    it would constitute knowledge of hidden rules.

Change:
  1. `CLAUDE.md`: Prohibit the import and execution of hidden modules and functions from
     the R1 list. Only `IncidentGenerator(...)` and `release_until(t)`
     are allowed in the simulation harness.
  2. `../docs/SPEC_A2.md`: leak test — `src/` does not import hidden modules.
  3. Report, LLM page: mention this case and what from it made it into the report.

Decision: accepted
***
## D-23 — Consistency checks in Claude chat sessions

Phase: A2-2 SPEC_A2, between the Claude Code prompts

Date: 2026-12-09

Who: drafted by Claude (claude.ai chat, Claude Opus 5.5); decision: Daniil Sukhovii

Context: Besides the Claude Code sessions recorded in `dev_notes/prompts/`, the student uses Claude
  chat sessions in the claude.ai to check that the repository stays consistent: the
  A-, D-, OQ- and T-entries, `CLAUDE.md`, the prompts and `docs/SPEC_A2.md`, against each other and
  against `Assignment2.pdf`. These sessions are not recorded verbatim; this entry records their role.

Change:
  1. Chat (2026-12-08 … 2026-12-09): checked that the repository was ready
     for prompt 2 and updated `prompts/A2/02_spec_a2.md` before it was run (1ebb288); pointed out
     contradictions (e.g. A-30 vs the harness arguments, T-28 vs A-26, A-31 vs A-36, the overtime
     of T-23).
  2. Chat on the next step (2026-12-09): SPEC_A2 §1.3, §10 and §10.14 no longer allow A1 test
     changes "apart from OQ-34 / OQ-35" (neither answer changes an A1 test); §0.2 and §5.5 state
     that "both modes" means both kernel modes, not both profiles; the conflict between the A1
     calls of `simulate` and SPEC_A2 §4, L-AST3 and §1.4 is opened as OQ-47; AQ-25 is removed from
     `ACTIVEQUEUE.md`, because the migration was merged in 8c428f4 and is on origin/main.

Decision: accepted
***
## D-24 — Docstring format for A2 code

Phase: A2-2 SPEC_A2, before M1

Date: 2026-12-09

Who: drafted by Claude (claude.ai chat, Claude Opus 5.5); decision: Daniil Sukhovii

Context: A1 docstrings are short prose. In another course project the student used docstrings
  with the fields Contract, Invariants and Pseudocode; they made the expected behaviour easy to
  check, but the Pseudocode in the middle made them long to scroll through.

Analysis: Contract and Invariants state what a function must do and give examples that tests can
  check. Pseudocode written by an LLM for the student kernels would move the line between the
  LLM's work and the student's work (Assignment2.pdf §7); in other code it repeats the code and
  drifts from it. A1 code is frozen: the A1 `# STUDENT:` files stay byte-identical (A-32).

Change:
  1. `CLAUDE.md`: docstring template (summary, Contract, Invariants, Hints, Complexity, References);
     no Pseudocode field.
  2. Scope: new `# STUDENT:` functions need Contract, Invariants and Hints; other new public
     functions, and existing ones whose docstring is changed, need Contract, Invariants and
     References. Unchanged A1 code keeps its docstrings.
  3. `docs/SPEC_A2.md` §0.1, §5.4, §6.9: the docstring text there is the content; the form follows
     `CLAUDE.md`.
  4. `tests/test_docstrings.py` checks the fields and their order (prompt 02b).
  5. Prompt 3 creates the kernel stubs in this form.

Decision: accepted
***
## D-25 — Runtime of the CSP planner on 12-hour A2 days

Phase: A2-3 M1 build, before the baseline evaluation (§9.6 step 2)

Date: 2026-12-09

Who: drafted by Claude Code (claude-opus-5-5), M1 build (`dev_notes/prompts/A2/03_m1_build.md`); decision: Daniil Sukhovii

How found: `src/experiments/timing.py` (portion 8), report in `outputs/a2_timing.md`
  (git-ignored). Evaluation days 0 and 1 (seed 73), scales 1.0 and 1.3, `--after-job on-site`,
  default limits (Δ = 15 s, `csp_node_limit` = 200 000), 8 runs in parallel, 30 min limit each.

Context: SPEC_A2 §4 plans at every decision time at which an incident is pending and a responder
  is on duty and idle; with ticks of 15 s that is about 2 300 – 3 000 planner calls per day. The
  default planner (team CSP) cannot be measured yet (STUDENT kernels); `--a1-kernels` is the
  closest proxy, `--planner greedy` the floor.

Analysis:
  1. `--a1-kernels`: none of the 4 runs finished in 30 min; simulated time reached 1 755 – 4 875 s of
     43 200 s (102 – 284 planner calls). Slowest single call 3.1 min (scale 1.0) and 5.9 – 6.2 min
     (scale 1.3); 0 – 7 calls per run hit the node limit. Linear extrapolation gives at least
     6.4 h per day at scale 1.0 and 8.6 h at 1.3, i.e. at least 900 h for the baseline (120
     day-runs), 1 350 h for the forecast evaluation (180) and 1 160 h for ablations 1 – 6 (180).
     The real values are higher: the backlog grows later in the day.
  2. `--planner greedy`: 2.7 – 7.6 s per day (pending incidents per call up to 77 at scale 1.3).
  3. The team CSP has larger domains (up to 84 teams per incident, against at most 14 single
     responders), so it is expected to be slower than the A1 kernels, not faster.
  4. Profile (cProfile, A1 kernels): more than 90 % of the time is spent in schedule evaluations
     from scratch (`allocation._schedule`, called by `schedule_cost` / `simulate_schedule` from the
     kernels' forward checking): about 1.3 million evaluations per minute of wall time.

  The deadline does not allow these runs. No limit was changed in M1.
  Options:
  (1) Run days in parallel processes in `evaluate.py` (`--jobs N`). No change of results; at most
      ~16× faster on this machine, so not enough alone.
  (2) Memoise `team_schedule_cost` per AllocationProblem (key = the assignment). No change of
      results (ENG); the kernels evaluate the same partial assignments in forward checking and in
      the value order, so a factor of about 2 is expected; not enough alone.
  (3) A smaller `csp_node_limit` for A2 runs (e.g. 2 000 – 5 000, set by `--csp-node-limit` in
      the §9 commands); results remain anytime B&B with the greedy incumbent and
      `csp_all_optimal` / limit hits are reported. The A1 regression keeps the default
      (S1 – S3 need far fewer nodes; to be checked).
  (4) Plan only when the inputs change (a new release, a responder becomes idle, a shift
      boundary), not at every tick with pending incidents. Changes A-24 decision times for
      planning (needs an A-entry update) and cuts the number of calls.
  (5) Limit the number of CSP variables per call (e.g. the k first incidents in order_key order;
      the others wait for a later call). Changes the model of SPEC_A2 §5.1.
  (6) A wall-clock budget per call. Not deterministic (SPEC_A2 §0.3), so not proposed.

Change: (1) `evaluate.py --jobs N` runs each day in its own spawn process; rows are collected in system/day order, so per_day.csv, summary.md (which leaves `--jobs` out of the recorded command) and the run folders do not depend on N. (2) `allocation.py` memoises schedule evaluation per AllocationProblem: independent responder components are simulated once by the statements of `_schedule`, and new assignments are derived from evaluated ones; the cost sum stays sequential in natural incident id order. Results are unchanged bit for bit (property tests; full eval day 0 gives an identical SimulationResult at node limits 50 and 200). Speed-up 4.3× at limit 50 and 4.4× at limit 200 (A1 kernels); peak memory ≤ 271 MB per process; the uncached path remains as `reference_evaluation()`. (3) `timing.py --csp-node-limit` measures several limits; with the A1 kernels the §9 runs (360 day-runs) need 12 / 42 / ≥ 202 / ≥ 501 core-hours at limits 50 / 200 / 1 000 / 5 000. The A2 value is chosen from the team-kernel measurement. The default `csp_node_limit` is unchanged.

Decision: Proposal accepted: Options (1), (2), and (3) have been selected.
***
## D-26 — The --jobs test compared two different --out paths

Phase: A2-3 M1 build, after the A2 validator (03b)

Date: 2026-12-10

Who: found by Claude Code (claude-opus-5-5), validator session (`dev_notes/prompts/A2/03b_validator_a2.md`);
  confirmed and fix drafted by Claude (claude.ai chat, Claude Opus 5.5); decision: Daniil Sukhovii

How found: the first run of `tests/test_evaluate_jobs.py::test_per_day_csv_same_for_jobs_1_and_3`
  after the validator existed; until 03b it stopped on the validator stub.

Context: The test runs `evaluate.py` with `--jobs 1 --out <tmp>/j1` and `--jobs 3 --out <tmp>/j3` and
  requires `per_day.csv` and `summary.md` to be byte-identical. `summary.md` records the command
  line, including `--out`, so its `Command:` line always differs. `per_day.csv` was byte-identical
  (rechecked on 2 days with `--jobs 1` and `--jobs 2`).

Analysis: The defect is in the test, not in `evaluate.py` or the validator. Options: (1) leave
  `--out` out of the `Command:` line; (2) compare `summary.md` without the `Command:` line; (3) run
  both with the same relative `--out` from two working directories. (1) makes the recorded
  command incomplete, (2) weakens the comparison, (3) keeps both files compared byte for byte.

Change: the test runs both evaluations with `--out out` from `<tmp>/j1` and `<tmp>/j3`
  (`monkeypatch.chdir`) and compares both files byte for byte. No other test and no code in `src/`
  is changed.

Decision: accepted: option 3
***
## D-27 — Evaluation scope and CSP node limit for the A2 runs

Phase: A2-3 M1, after the tag a2-baseline, before the baseline evaluation (SPEC_A2 §9.6 step 2)

Date: 2026-12-10

Who: drafted by Claude (claude.ai chat, Claude Opus 5.5); decision: Daniil Sukhovii

How found: `src/experiments/timing.py --modes team --days 0 --scales 1.0 1.3 --csp-node-limit 50 200
  --limit 1200 --jobs 4` with the team kernels (ASUS TUF F15, 2026-12-10), report
  `outputs/a2_speed/team.md`; the six validator runs of 03b (`03b_validator_a2_answer.md`).

Context: D-25 (3) left the node limit of the A2 runs to this measurement. No run finished within
  20 min; day lengths extrapolated from the simulation time reached (lower bounds):
    limit  50, scale 1.0: ≈ 36 min per day, 53 % of the calls hit the limit, p99 call 3.8 s
    limit  50, scale 1.3: ≥ 65 min per day, 82 % hit the limit, p99 call 4.7 s
    limit 200, scale 1.0: ≈ 68 min per day, 43 % hit the limit, p99 call 20.8 s
    limit 200, scale 1.3: ≥ 90 min per day, 70 % hit the limit, p99 call 14.5 s
  03b, evaluation day 0, limit 50: on-site ≈ 29 min, return ≈ 45 min, strict ≈ 47 min. The plan
  of SPEC_A2 §9 (30 days, both scales, forecast mode, ablations 1–6) needs ≈ 150 core-hours at
  limit 50; about 34 h remain before the deadline, and M2 is not built yet.

Analysis: Limit 200 doubles the time and still hits the limit in 43–70 % of the calls; limit 50 is
  the largest that fits. Fewer days widen the confidence intervals (t = 2.262 for 10 days instead
  of 2.045 for 30) but keep the paired design. Step 4 re-ran on-site and return although the M1
  code is frozen; T-BASEFREEZE (days 0 and 1) already checks that the baseline is unchanged.
  Ablation 7 costs minutes and shows what the search adds when most calls stop at the limit.

Change:
  1. `--csp-node-limit 50` in every A2 evaluation run, ablations included; the default 200 000
     stays (A1).
  2. Scale 1.0: evaluation days 0–9; scale 1.3: days 0–4 (stress check); ablations 1–6 at
     scale 1.0 on days 0–4; ablation 7 on days 0–9. The forecast cross-entropy (offline) still
     uses all 30 days of both scales. Changes A-29 (30 days).
  3. Step 4 runs only `--after-job forecast`; its summary pairs it with the baseline rows of
     step 2 (`--baseline`, added in M2). T-BASEFREEZE replaces the full re-run.
  4. Ablation 7 (`--planner greedy`) is required.
  5. The baseline runs from the tag a2-baseline in parallel: scale 1.0 on the ASUS TUF
     (`--jobs 5`), scale 1.3 on the ASUS Vivobook (`--jobs 3`).
  6. SPEC_A2 header, §2.5, §9.1, §9.2, §9.4, §9.5, §9.6 and §11 updated.

Decision: accepted
***
## D-28 — Migration leftovers AQ-21 … AQ-24 closed

Phase: A2-4, before submission

Date: 2026-12-11

Who: drafted by Claude (claude.ai chat, Claude Opus 5.5); decision: Daniil Sukhovii

Context: `ACTIVEQUEUE.md` held four items from the A2-0 migration (D-21), each with option 1 in
  place since 2026-12-06: AQ-21 old-style ID references in code, tests, `docs/SPEC.md` and the
  prompts; AQ-22 A1 paths in texts that may not change; AQ-23 template fields filled with
  "— (not recorded in A1)"; AQ-24 "T-" used both for trap cases and for SPEC test IDs.

Analysis: None of them affects code, tests or results. The ID mapping and the A1 paths are
  explained in the note at the top of `docs/SPEC.md` and in `README.md`. Changing them would touch
  frozen A1 texts, test assertions or verbatim prompt records shortly before the deadline.

Change: AQ-21 … AQ-24 are closed with option 1 (kept as they are) and removed from
  `ACTIVEQUEUE.md`; their full text stays in the git history.

Decision: accepted: option 1 for AQ-21, AQ-22, AQ-23 and AQ-24

***
## D-999 — <Short name>

<This is a template and should remain at the bottom of the file, but not be presented in tables.>

Phase: <Phase number, phase description, something that allows for the identification of a product manufacturing phase.>

Date: <Last modified date.>

Who: <The name of the person or persons filling this out.>

How found: <Optional.
How the problem was discovered, or how an opportunity for improvement was identified.>

Context: <Optional.
The context of the problem or observation.>

Analysis: <Optional.
An explanation from which a decision or changes might follow.
This may include the logic and mathematics underlying the problem or the changes.>

Change: <A description of the actions taken and changes made to fix or improve the project.>

Decision: <Brief confirmation: accepted, modified, rejected.>
***

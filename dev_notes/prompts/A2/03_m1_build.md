<task>
Build milestone M1 of docs/SPEC_A2.md (§1.3 step 1): the adapted model without
learning, except the A2 validator. Write the infrastructure, the stubs for my
team CSP kernels and the M1 tests, generate the days, and measure the runtime.
Make the changes; do not only describe them.
</task>

<context>
AI practicum, Assignment 2. The deadline is Friday 11 December 23:59, and this
session is on the critical path. docs/SPEC_A2.md is binding, and every open
question OQ-34 … OQ-47 has been answered. If this prompt and SPEC_A2 disagree,
follow SPEC_A2 (precedence §0.1) and report the conflict.
I write the three team kernels of SPEC_A2 §5.4 myself
(select_unassigned_incident, forward_check_teams, solve_team_allocation).
Create each one with the exact signature and type hints, and with a docstring
in the CLAUDE.md form (D-24: Contract, Invariants, Hints) whose content comes
only from SPEC_A2 §5.4 and the sections it cites. The body is
`raise NotImplementedError`. Add no pseudocode and no partial implementation. I start on them as soon as the allocation layer (portion 3
below) is committed, so build that layer early and print the line
READY FOR KERNELS: <commit hash>.
The A2 validator will be written later, in a separate session that does not see
the planner code, so that it stays an independent check (the same set-up as in
A1). In src/erp/validate.py, add only the signatures of
reconstruct_timeline_a2 and validate_plan_a2 (SPEC_A2 §7.1 item 5), each
raising NotImplementedError("validator: separate session"). Leave the A1
functions in validate.py unchanged, and do not write tests/test_validate_a2.py.
SPEC_A2 does not say which validator entry point run.py uses in each profile,
so I decide it here (it follows §0.2 and §7.1 item 5): in the A1 profile,
run.py uses the unchanged A1 functions; in the A2 profile, it uses the _a2
entry points.
stats.py and output.py work on the data structures of SPEC_A2 §2.7
(TimelineEntry, IncidentOutcome, overtime) and are tested on hand-made outcomes.
</context>

<sources>
- docs/SPEC_A2.md (binding), docs/SPEC.md, docs/assignments/Assignment2.pdf
  (has priority), CLAUDE.md, dev_notes/{ASSUMPTIONS, DECISIONS, OPENQ,
  TRAPCASES}.md, dev_notes/prompts/A2/01_recon_answer.md (R1 … R7),
  data/a2_package/README.md, the public files in data/a2_package/city/,
  and src/ and tests/.
- Do not open data/a2_package/incident_generator.py or demand_process.py
  (D-22, CLAUDE.md). You may run the generator's CLI.
</sources>

<constraints>
- Follow CLAUDE.md. Work on a new branch a2/m1 from the current HEAD. Commit
  after each portion below with a descriptive message. Do not merge, push or
  tag.
- Do not change, remove, skip or weaken any existing test (SPEC_A2 §1.3). The
  A1 `# STUDENT:` files src/erp/{bayes, hmm, search, csp}.py stay
  byte-identical. The five A1 calls of `simulate` keep working through the A1
  wrapper (OQ-47; SPEC_A2 §4).
- Do not edit docs/, ASSUMPTIONS, DECISIONS, OPENQ or the prompts. Exception:
  in TRAPCASES.md you may update only the "Test coverage" column of
  T-21 … T-26. If SPEC_A2 is silent, ambiguous or contradicts itself on a point
  you need, do not decide it. Add an OQ-entry from OQ-48 on with
  "Answer: PENDING — student". Leave that code path raising
  NotImplementedError("OQ-xx"), and continue with the rest.
- Hidden generator code: only src/erp/release.py imports incident_generator
  (SPEC_A2 §2.6). Tests reach the generator only through GeneratorSource.
- No M2 code: no zones, features, mlp, forecast or training modules, no
  forecast choice in --after-job, no M2 config fields, no validator hook.
- Reference implementations that the tests need (for example, an exhaustive
  enumeration of team assignments to check the kernels on small fixtures) go to
  tests/reference.py, never into src/.
- Every new public function or method, and every existing one whose docstring
  you change, follows the docstring rule of CLAUDE.md (D-24);
  tests/test_docstrings.py checks it.
- Python >= 3.11, stdlib + numpy + pytest only. Results must be deterministic
  (SPEC_A2 §0.3).
</constraints>

<portions>
0. Add data/generated/ to .gitignore. Generate the days with the three
   commands of SPEC_A2 §9.6 step 1 (do not commit them). Leave outputs/a2_days
   untouched.
1. model.py, config.py (M1 fields and describe_a2), io_load.py (shifts.csv,
   multi-skill fields, I014 … I027, load_static_inputs, parse_released_row);
   tests §10.1.
2. shifts.py; tests §10.2.
3. allocation.py (compute_team_domains, simulate_team_schedule,
   team_schedule_cost, the duty-aware one-member case of §5.5), and
   csp_team.py (kernel stubs and TeamCSPPlanner with the greedy fallback);
   tests §10.3 (hand-computed) and §10.4. Then print READY FOR KERNELS.
4. greedy.py team versions (§5.6, OQ-45); tests §10.5.
5. replay.py, release.py, afterjob.py, and simulate.py (simulate_day and the A1
   wrapper simulate, §4); tests §10.6; the planner-side assertions of
   T-21 … T-26 in tests/test_traps_a2.py (the validator-side assertions,
   E-codes and W-codes, come in the validator session); leakage tests
   L-AST1 … L-AST3, and L-DYN1 / L-DYN2 in on-site mode (§10.12).
6. stats.py and output.py (A2 block of statistics.txt only in the A2
   profile; metrics.json, §8.2 and §8.3); the validate.py stubs; tests §10.8.
7. run.py (§8.4 without the M2 flags), experiments/evaluate.py (on-site and
   return; --source generator|csv; per_day.csv and summary.md as in §9.4 and
   §9.6), the first item of §10.13, and tests/test_a1_regression.py (§10.14).
   Add the A2 commands to README.md.
8. Runtime measurement. Write src/experiments/timing.py (harness only; it
   calls simulate_day directly, because the A2 validator does not exist yet).
   Run it on evaluation days 0 and 1 (seed 73), at demand scale 1.0 and 1.3,
   with --after-job on-site, once with --a1-kernels and once with
   --planner greedy: 8 runs. Stop any run after 30 minutes of wall time and
   report the simulation time it reached.
   Per run, report: wall time; number of planner calls; maximum and mean
   number of pending incidents per call; number of CSP calls that hit
   csp_node_limit; largest team domain.
   Then extrapolate to the runs of SPEC_A2 §9: the baseline, the forecast
   mode and ablations 1–6, on 30 days each.
   Write the results to outputs/a2_timing.md. If a day takes longer than about
   2 minutes, do not change any limit. Draft a D-entry with a proposal and
   "Decision: PENDING — student" instead.
</portions>

<done_when>
1) pytest:
   - every existing test passes, tests/test_docstrings.py included;
   - every new test that calls neither a STUDENT kernel nor the validator stub
     passes;
   - every other new test fails only with NotImplementedError.
   Report the three counts, and list the failing tests by cause (student kernel
   or validator).
2) `git diff --diff-filter=MD <HEAD at session start> -- tests/` is empty, and
   `git diff a2-migrated -- src/erp/bayes.py src/erp/hmm.py src/erp/search.py
   src/erp/csp.py` is empty.
3) SPEC_A2 §9.6 step 6: the runs with --a1-kernels and
   src/experiments/sensitivity.py reproduce results/ byte for byte. The runs
   with the default team kernels fail only with NotImplementedError.
4) data/generated/s42 (120 days + splits.csv), s73_eval_x1.0 and s73_eval_x1.3
   (30 days each) exist and are not tracked by git.
5) T-REL-EQ passes, using the parts that do not need the A2 validator.
6) outputs/a2_timing.md is written.
7) There is one commit per portion on a2/m1. Nothing is tagged, pushed or
   merged.
</done_when>

<output_format>
Conclusion first, then:
- the READY FOR KERNELS commit;
- per portion: the commit hash and the files created or changed;
- the pytest summary (passed / NotImplementedError by cause / other failures);
- the A1 regression result;
- the timing table and its extrapolation;
- new OQ-entries and the draft D-entry, if any;
- conflicts or ambiguities in SPEC_A2;
- what was not done.
</output_format>

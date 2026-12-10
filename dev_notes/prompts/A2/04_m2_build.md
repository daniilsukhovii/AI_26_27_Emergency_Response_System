<task>
Build milestone M2 of docs/SPEC_A2.md (§1.3 step 3): the learned zone forecast
and the forecast after-job mode. Write the infrastructure, the stubs for my five
MLP kernels, the M2 tests and the evaluation support of D-27. Work on the branch
a2/m2. Make the changes; do not only describe them.
</task>

<context>
AI practicum, Assignment 2. The deadline is Friday 11 December 23:59, and this
session is on the critical path.
- M1 is finished and frozen at the tag a2-baseline. a2/m2 starts there and
  holds D-27 and OQ-49.
- docs/SPEC_A2.md is binding. Every open question up to OQ-49 is answered.
  Precedence: SPEC_A2 §0.1.
- The baseline evaluation is running right now, in a separate worktree
  (../erp_baseline) on this machine and on a second machine.
I write the five kernels of SPEC_A2 §6.9 myself: softmax, cross_entropy,
forward, backward and sgd_step. Create each one with:
- the exact signature and type hints;
- a docstring in the CLAUDE.md form (D-24: Contract, Invariants, Hints, no
  Pseudocode), with content only from SPEC_A2 §6.5 and §6.9;
- the body `raise NotImplementedError`.
Add no pseudocode and no partial implementation. I start on them as soon as
portion 1 is committed, so print the line READY FOR KERNELS: <commit hash>.
Training (§9.6 step 3) needs my kernels, so you do not train the real model.
Tests that need a kernel fail with NotImplementedError until I write them.
</context>

<sources>
- docs/SPEC_A2.md: §3.2–§3.5, §4, §6, §7.1 item 3, §8, §9 (as changed by
  D-27), §10.9–§10.13, §12.
- docs/SPEC.md; CLAUDE.md.
- dev_notes/ASSUMPTIONS.md: A-26, A-27, A-31, A-33 … A-35.
- dev_notes/OPENQ.md: OQ-38, OQ-41 … OQ-43, OQ-48, OQ-49.
- dev_notes/DECISIONS.md: D-24, D-25, D-27.
- dev_notes/prompts/A2/03b_validator_a2_answer.md (notes on the validator
  hook and on Config).
- data/a2_package/README.md and the public city files; src/ and tests/.
- Do not open data/a2_package/incident_generator.py or demand_process.py.
</sources>

<constraints>
- Follow CLAUDE.md, including the docstring rule (D-24). Commit after each
  portion. Do not merge, push or tag.
- M2 does not change M1 behaviour (A-28): the on-site and return modes give
  byte-identical outputs. The only change in an M1 code path is the t_back cap
  of OQ-48 (b) and OQ-49 (c) in simulate.py. It changes no plan and no
  statistics line, because the statistics come from the validator.
- Do not change:
  - src/erp/validate.py, src/erp/csp_team.py or the A1 kernel files;
  - docs/ or dev_notes/. Exception: the "Test coverage" column of
    T-27 … T-29 in TRAPCASES.md;
  - any existing test.
  The validator hook is the existing parameter after_job_policy of
  validate_plan_a2 / reconstruct_timeline_a2. run.py builds the policy and
  passes it in. For the validator's station travel times it uses the
  validator's own Dijkstra (SPEC_A2 §6.7).
- If SPEC_A2 is silent, ambiguous or contradicts itself on a point you need,
  do not decide it. Add an OQ-entry from OQ-50 on with
  "Answer: PENDING — student". Leave that code path raising
  NotImplementedError("OQ-xx"), and continue with the rest.
- Hidden generator code and leakage: SPEC_A2 §2.6, §6.4 and §10.12.
  - zones, features, mlp and forecast fall under L-AST3.
  - provenance.json is never read by the loader.
  - No seed, split, day index or folder name reaches a feature, a target or
    the model.
- Resources: this machine has about 7.5 GB RAM and is also running the
  baseline (3 processes).
  - Do not touch ../erp_baseline or outputs/a2_eval/.
  - Run every command that simulates or trains under
    `bash -c 'ulimit -v 2000000; timeout …'`.
  - Run at most one such command at a time.
  - Never run a full day with the team CSP. Full days only with
    --planner greedy.
- Results must be deterministic (SPEC_A2 §0.3, §6.6, §6.8).
- Python >= 3.11, stdlib + numpy + pytest only.
</constraints>

<portions>
1. mlp.py: MLPParams, ForwardCache, Gradients; the five kernel stubs; the
   infrastructure of §6.9 (init_params, train with early stopping on the
   validation cross-entropy, predict_proba, save_model and load_model with
   I027 and the format of §6.8).
   Tests:
   - §10.10: the hand-computed tables, the batch of 2, the softmax and
     cross-entropy cases, finite differences, sgd_step leaving its input
     unchanged, and 200 steps lowering the loss;
   - save / load round trip.
   Then print READY FOR KERNELS.
2. zones.py and features.py: zone map, target, feature_vector (d = 32, the
   order of §6.4), build_dataset, hourly mean, persistence with κ.
   Tests:
   - §10.11 zones, features and CE;
   - T-28, dataset part;
   - T-29;
   - L-DYN3.
3. Forecast mode:
   - forecast.py: Forecaster with mlp, hourly and persistence; the t < W
     fallback; FutureKnowledgeError; station choice of A-31 with skill
     weights and m_r(h); station_travel_times; the planning model of OQ-38;
   - the StationPolicy wiring in afterjob.py and the forecast mode in
     simulate.py, with the t_back cap of OQ-48 (b) and OQ-49 (c);
   - the value forecast and the M2 fields in config.py;
   - the M2 flags of §8.4 in run.py, and the validator policy.
   Tests:
   - §10.11 station choice and skill weight;
   - T-28, forecaster part;
   - L-DYN1 and L-DYN2 in forecast mode, with the greedy fixture planner;
     use hourly or persistence where no MLP is needed.
4. experiments/train_forecast.py (§6.6: OQ-42 grid, κ on the validation days,
   training log, provenance.json) and experiments/forecast_eval.py (§9.3
   item 5, also per clock hour).
   Tests:
   - §10.13: train twice, byte-identical files;
   - T-27 (load in a subprocess).
5. experiments/evaluate.py:
   - the forecast mode, with --model, --forecaster and
     --forecast-skill-weight, and the SHA-256 of the 6 model files;
   - --baseline DIR (D-27). It reads the baseline per_day.csv, checks that
     the days, scale, source and csp_node_limit match, and writes the
     summary of §9.4 that pairs L-forecast with B-onsite and B-return by day.
   Tests:
   - --baseline with hand-written per_day.csv files, including a
     mismatch that must be rejected;
   - T-BASEFREEZE, opt-in as decided in OQ-49 (d).
   Add the M2 commands to README.md and the new test files to tests/README.md.
6. Checks.
   a. M1 equivalence. In a temporary git worktree at a2-baseline and on HEAD,
      run eval day 0 (seed 73, scale 1.0) with --planner greedy, once with
      --after-job on-site and once with --after-job return. plan.json,
      statistics.txt and metrics.json must be identical. Remove the
      worktree afterwards.
   b. Smoke run: run.py on eval day 0 with --after-job forecast
      --forecaster hourly --planner greedy. It must exit with code 0, and
      the validator must report 0 errors.
</portions>

<done_when>
1) pytest:
   - every existing test passes;
   - every new test passes, except T-BASEFREEZE (skipped with its reason)
     and the tests that need a STUDENT MLP kernel;
   - those kernel tests fail only with NotImplementedError. List them.
2) These diffs are empty, against the start of the session:
   - `git diff -- src/erp/validate.py src/erp/csp_team.py
     src/erp/bayes.py src/erp/hmm.py src/erp/search.py src/erp/csp.py docs`;
   - `git diff -- dev_notes`, apart from the TRAPCASES coverage column;
   - `git diff --diff-filter=MD -- tests/`.
3) Check 6a gives identical files for both modes.
4) Check 6b exits with code 0 and 0 validator errors.
5) There is one commit per portion on a2/m2. Nothing is tagged, pushed or
   merged.
</done_when>

<output_format>
Conclusion first, then:
- the READY FOR KERNELS commit;
- per portion: the commit hash and the files;
- the pytest summary, with the kernel tests that fail with NotImplementedError;
- the results of checks 6a and 6b: warnings, and the share of after-job moves
  to a station other than the responder's own base;
- the exact commands I run after writing the kernels, in order:
  - training (§9.6 step 3);
  - forecast_eval;
  - step 4 with --baseline;
  - ablations 1–7 as in D-27;
  - T-BASEFREEZE.
  For each command, give an expected runtime.
- new OQ-entries;
- anything in SPEC_A2 that was unclear.
</output_format>

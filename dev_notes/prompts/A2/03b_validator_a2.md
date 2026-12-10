<task>
Implement the A2 validator: reconstruct_timeline_a2 and validate_plan_a2 in
src/erp/validate.py (SPEC_A2 §7), and its tests in tests/test_validate_a2.py
(SPEC_A2 §10.7). The validator is the independent check of the planner. Work on
the branch a2/validator. Make the changes; do not only describe them.
</task>

<context>
AI practicum, Assignment 2; the deadline is Friday 11 December 23:59. This is a
fresh session on purpose: the validator must not share reasoning or code with
the planner, as in A1 (dev_notes/prompts/A1/03_validator.md).
The rest of M1 is built, including my team kernels (src/erp/csp_team.py). The
only failing tests are four that stop on
NotImplementedError("validator: separate session"):
- test_evaluate.py::test_T_REL_EQ_per_day_csv_generator_equals_csv
- test_evaluate_jobs.py::test_per_day_csv_same_for_jobs_1_and_3
- test_repro.py::test_same_arguments_byte_identical_outputs[generator]
- test_repro.py::test_same_arguments_byte_identical_outputs[csv]
They are acceptance tests of this task and must pass without being modified.
run.py calls validate_plan_a2 in the A2 profile and reconstruct_timeline_a2
with --no-validate, so reconstruct_timeline_a2 must work on its own. The
statistics (stats.py) are computed from what these functions return.
</context>

<sources>
- Binding: docs/SPEC_A2.md §2.7, §3 (duty, position, end of shift, overtime
  §3.5), §7, §10.7; docs/SPEC.md §7 (the A1 rules that §7 extends);
  dev_notes/ASSUMPTIONS.md (A-21 … A-25, A-31, A-36);
  dev_notes/OPENQ.md (OQ-34, OQ-35, OQ-37, OQ-40, OQ-48 with its addition);
  CLAUDE.md; docs/assignments/Assignment2.pdf; tests/.
- You may read and import src/erp/model.py, config.py, io_load.py and
  roadnet.py, and the A1 part of validate.py. Use stats.py, output.py,
  run.py, experiments/evaluate.py and the test fixtures only as black boxes.
- Do not open or import the planner side: src/erp/{allocation, simulate,
  shifts, greedy, csp, csp_team, search, routing, release, replay,
  afterjob}.py or src/experiments/timing.py. Do not open
  data/a2_package/incident_generator.py or demand_process.py.
</sources>

<constraints>
- Follow CLAUDE.md, including the docstring rule (D-24). Create the branch
  a2/validator from the current HEAD of a2/m1. Do not merge, push or tag.
- Change only src/erp/validate.py (its A2 part) and add new test files. The
  A1 functions of validate.py keep their code and A1-profile results. Change
  no existing test and no other module.
- Rebuild each responder's timeline only from the plan, the scenario and the
  network, with your own dijkstra_all, by the rules of SPEC_A2 §7.1. Use your
  own duty-interval logic (§3).
- Overtime follows SPEC_A2 §3.5 with OQ-48: option 2, plus its addition:
  - a job that runs through whole later shifts closes each of them at the
    next shift start;
  - a drive or after-job move still running at s_{j+1} gives
    t_back = min(end of the move, s_{j+1}).
- Forecast mode is M2. Give both A2 functions an optional keyword parameter
  after_job_policy, the injected policy of §7.1 item 3. With
  --after-job forecast and no policy, raise ValueError. Test the parameter
  with a stub policy. Write no forecaster.
- Implement every code of SPEC_A2 §7.2 and §7.3. Write the mutations of
  §10.7, one test per code, each starting from a valid pipeline plan.
  - Each test asserts the expected code and no unrelated error codes.
  - Valid plans give zero errors.
  - Add the validator-side assertions (E- and W-codes) of the trap cases
    T-21 … T-26 (dev_notes/TRAPCASES.md) in a new file.
  - To get a valid plan, call the pipeline with validation off (for example
    run.run_scenario with Config(validate=False), or tests/fixtures_a2.py) as
    a black box.
- If a plan produced by the planner, or an existing test, looks wrong,
  do not change the planner or the test. Report the plan entry or test, the
  check, and why.
- Memory and time: run every command that simulates a day under
  `bash -c 'ulimit -v 3000000; timeout …'`, with at most 2 Python processes
  at a time. Full A2 days run with --csp-node-limit 50 (the default 200 000
  takes hours).
- Python >= 3.11, stdlib + numpy + pytest only.
</constraints>

<done_when>
1) The full pytest suite passes, including the four acceptance tests above.
   Report the counts.
2) The A1 regression (SPEC_A2 §9.6 step 6) is still byte-identical to
   results/.
3) On evaluation day 0 (seed 73), these runs exit with code 0 and write
   plan.json and statistics.txt:
   - run.py with the generator source and with the CSV folder
     data/generated/s73_eval_x1.0;
   - each of them with --after-job on-site, --after-job return, and
     --duty-rule strict;
   - all with --csp-node-limit 50.
   Any run with exit code 1 is reported with its exact errors, not fixed in
   the planner.
4) Every mutation of §10.7 is reported with its code.
5) There is a list of what the A2 validator does not check: SPEC_A2 §7.4 plus
   anything you found.
6) There is one commit for the validator and one for its tests.
</done_when>

<output_format>
Conclusion first; files; pytest summary; the A2 block of statistics.txt for
eval day 0 (generator source, on-site) verbatim; errors and warnings per run
of item 3; validator limitations; conflicts with SPEC_A2, OPENQ or the
existing tests.
</output_format>

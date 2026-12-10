<task>
Make the A2 planner fast enough for the evaluation, without changing any
result. Implement D-25 options (1) and (2), prepare option (3) as a parameter,
implement the answer to OQ-48, and measure the result. Work on the branch
a2/speed. Make the changes; do not only describe them.
</task>

<context>
AI practicum, Assignment 2; the deadline is Friday 11 December 23:59.
The M1 build (dev_notes/prompts/A2/03_m1_build_answer.md) measured that a
12-hour day with the A1 kernels takes hours. A later profile (eval day 0, scale
1.0, on-site, --a1-kernels) shows why: more than 90 % of the time is spent in
allocation._schedule. Forward checking re-simulates the whole partial
assignment for every value of every unassigned incident, at about 2 ms per
search node. Lowering the node limit alone does not help enough: at
csp_node_limit 50 the day still takes about 5 minutes (3 139 planner calls,
median 51 ms per call). The team kernels have domains of up to 84 teams instead
of 14 responders, so they will be slower still.
Decisions:
- D-25 accepts options (1) days in parallel, (2) memoised schedule
  evaluation with no change of results, and (3) a smaller csp_node_limit for
  the A2 runs. The value of (3) is chosen later, from a measurement of my team
  kernels. Do not change the default node limit.
- OQ-48 is answered with option 2: t_back(r, j) = s_{j+1}, so
  overtime = s_{j+1} − e_j.
In parallel with this session:
- I write the team kernels in src/erp/csp_team.py on a2/m1;
- a separate session writes the A2 validator (src/erp/validate.py and its
  tests).
Do not touch those files, so that the three branches merge without conflicts.
</context>

<sources>
CLAUDE.md, docs/SPEC_A2.md (binding; §0.3 determinism, §4, §5.1–§5.4, §9),
docs/SPEC.md, dev_notes/{DECISIONS (D-25), OPENQ (OQ-48), ASSUMPTIONS}.md,
dev_notes/prompts/A2/03_m1_build_answer.md, src/ and tests/.
Do not open data/a2_package/incident_generator.py or demand_process.py.
</sources>

<constraints>
- Follow CLAUDE.md, including the docstring rule (D-24). Create the branch
  a2/speed from the current HEAD of a2/m1. Commit after each portion. Do not
  merge, push or tag.
- Do not change src/erp/csp_team.py, src/erp/validate.py, the A1 kernel files
  (src/erp/{bayes, hmm, search, csp}.py), docs/ or dev_notes/. Change no
  existing test.
- Results must not change: for every problem, every schedule, cost and
  feasibility answer is the same as before, bit for bit. That includes the
  float sum of the last cost component, which stays in natural incident id
  order (SPEC_A2 §5.3), and the None answers. The search order and the node
  counts of the kernels therefore stay the same.
- Keep the current, uncached evaluation reachable as a reference path (for
  example an internal flag or function used only by tests and timing.py).
- Every cache lives at most as long as one AllocationProblem (no global state
  that survives between problems), and its memory is bounded.
- Parallel runs: workers share no state, and the output files do not depend on
  the number of jobs. Seeds, split names and day indices stay outside the
  planner (CLAUDE.md, hidden generator rules).
- Python >= 3.11, stdlib + numpy + pytest only.
</constraints>

<portions>
1. OQ-48. Replace NotImplementedError("OQ-48") in src/erp/simulate.py with
   the answer: t_back(r, j) = s_{j+1}. Add a fixture test: a roster whose
   gap is shorter than a job.
2. Memoised schedule evaluation in src/erp/allocation.py (D-25 (2)). One way
   is to reuse sub-schedules: the schedule of a group of responders that share
   no incident with the rest of the assignment does not depend on the rest.
   Choose the design yourself, within the constraints. Tests:
   - property tests: on random small problems (one-member and team domains,
     duty intervals, both duty rules, all after-job modes) and on problems
     recorded from a generated day, the cached path gives exactly (==) the
     results of the reference path;
   - the kernels give the same assignment, cost and nodes_expanded with the
     cache on and off.
3. src/experiments/evaluate.py: --jobs N (default 1) runs days in separate
   processes (D-25 (1)). Tests:
   - a unit test of the parallel runner with a stub worker (results in day
     order);
   - a test that per_day.csv is the same for --jobs 1 and --jobs 3 on three
     days. This test fails only with the validator's NotImplementedError until
     the validator exists.
   Add --jobs to README.md.
4. src/experiments/timing.py:
   - --csp-node-limit with one or more values (D-25 (3));
   - --reference (uncached path);
   - per-call wall times (p50, p99, max), the share of calls that hit the node
     limit, and the total CSP nodes.
   It must also run with --modes team once my kernels exist; until then, team
   runs report NotImplementedError.
5. Measurement. Write the results to outputs/a2_timing_speed.md.
   a. Equivalence on a full day: eval day 0, scale 1.0, on-site,
      --a1-kernels, node limit 50. Run it with the cache and with --reference.
      The SimulationResult must be identical (assignments, unhandled, nodes).
      Report both wall times.
   b. Grid with the cache: --a1-kernels, node limits 50, 200, 1 000 and
      5 000, eval days 0 and 1, scales 1.0 and 1.3, on-site, plus
      --planner greedy as the floor. Stop each run after 15 minutes and report
      the simulation time it reached.
   c. Per node limit: the mean wall time per day, and the core-hours for the
      runs of SPEC_A2 §9 (baseline, forecast mode, ablations 1–6; about 360
      day-runs) as a table for 1, 6 and 12 parallel jobs.
   d. The exact command I run for my team kernels later.
</portions>

<done_when>
1) The full pytest suite gives the same set of passing tests as on a2/m1,
   plus the new tests. Every other failure is a NotImplementedError from a
   STUDENT kernel or the validator stub. Report the counts.
2) The A1 regression with --a1-kernels is byte-identical to results/.
3) Portion 5a gives identical results with and without the cache.
4) `git diff a2/m1 -- src/erp/csp_team.py src/erp/validate.py
   src/erp/bayes.py src/erp/hmm.py src/erp/search.py src/erp/csp.py docs
   dev_notes` is empty, and
   `git diff --diff-filter=MD a2/m1 -- tests/` is empty.
5) outputs/a2_timing_speed.md is written, and there is one commit per
   portion on a2/speed.
</done_when>

<output_format>
Conclusion first: the speed-up factor at node limit 50 and 200, and whether the
§9 runs fit in one night with 6 parallel jobs. Then:
- per portion: commit and files;
- the pytest summary;
- the A1 regression result;
- the equivalence result;
- the timing table and the core-hours table;
- the command for the team-kernel measurement;
- a draft text for the Change field of D-25 (do not edit DECISIONS.md);
- anything in SPEC_A2 that was unclear.
</output_format>

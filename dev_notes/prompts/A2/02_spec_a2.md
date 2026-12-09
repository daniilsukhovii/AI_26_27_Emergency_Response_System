<task>
Write docs/SPEC_A2.md: the Assignment 2 delta to the frozen A1 specification
docs/SPEC.md. It must be precise enough that a coding agent can build the
infrastructure and I can implement the AI kernels myself from it. Do not write
code yet.
</task>

<context>
AI practicum. The report and an oral defence without materials are graded,
so every requirement must be something I can explain.
I will personally implement:
- the CSP allocation for incidents that need several skills (variables,
  domains, MRV, forward checking, branch-and-bound);
- the kernel of the learning component (A-26): forward pass, backpropagation
  and SGD update of a numpy MLP with a softmax output and cross-entropy loss.
Everything else will be generated: I/O, shift and release handling, validator,
statistics, data pipeline, training loop, persistence and evaluation scripts.
My decisions are fixed in dev_notes/ASSUMPTIONS.md (A-21 and up),
dev_notes/OPENQ.md (answered OQ-21 … OQ-33; the PENDING part of OQ-25
stays open) and dev_notes/DECISIONS.md (D-22); follow them exactly.
The adapted model without learning is the baseline for evaluating the learning
component (A-28), so it must be complete, tested and frozen under the tag
a2-baseline before any learning code exists.
</context>

<sources>
- Only these: docs/assignments/Assignment2.pdf (it has priority),
  docs/assignments/Assignment1.pdf, docs/SPEC.md,
  dev_notes/{ASSUMPTIONS, DECISIONS, OPENQ, TRAPCASES}.md,
  dev_notes/prompts/A2/01_recon_answer.md, data/a2_package/README.md,
  the public files in data/a2_package/city/, CLAUDE.md,
  and the code in src/ and tests/ (to see what exists).
- Do not open data/a2_package/incident_generator.py or demand_process.py
  (D-22). Their public interface is in the package README and in R1 of the
  recon.
- If something is not stated there, say so. Do not invent rules.
- Where my entries are silent or contradict Assignment2.pdf, add a new
  OQ-entry with "Answer: PENDING — student" instead of deciding. This also
  holds for text in <...> inside my entries: it is a proposal, not a decision.
</sources>

<done_when>
1) §0 states precedence: SPEC_A2.md overrides SPEC.md only where it says so,
   and SPEC.md stays valid everywhere else. It also says what happens to the
   A1 inputs data/Scenarios/Scenario1-3 (no shifts.csv, one skill per
   incident): how they still run and reproduce results/ byte for byte, as
   decided in A-32.
2) A component table for every module in src/ (including run.py and
   experiments/) and every new module: A1 role | unchanged / changed /
   new | what changes in inputs, constraints and interactions | which A-2x
   entry requires it. This becomes part 1 of my report, so it must be complete.
3) Data:
   - shifts.csv, multi-skill fields, generated days, splits.csv and
     release_until;
   - parsing rules;
   - new input checks, continuing the I-codes after I013;
   - an explicit rule that names the hidden package modules, functions,
     attributes and arguments from R1 of the recon that no module in src/ may
     import, call or read, and names the single harness module (A-30) that
     may import IncidentGenerator and call release_until;
   - how training, validation and evaluation days reach the simulator
     (IncidentGenerator or CSV replay under the same release rule).
4) Responder model: the states and transitions free / busy / on duty /
   off duty, as decided in my A-entries, with the event types that change them,
   including the drive back at the end of a shift (A-36).
5) The allocation problem for teams:
   - variables, domains, constraints and the cost (it extends A1's
     lexicographic cost);
   - when service starts if team members arrive at different times;
   - the signatures and docstrings of my new team-aware CSP kernels, with no
     bodies. The A1 `# STUDENT:` functions in src/erp/csp.py and their tests
     stay unchanged; the new kernels are the default, and `--a1-kernels` runs the
     A1 kernels, as decided in my A-entries;
   - the greedy baseline adapted to teams.
6) Learning component:
   - the learning problem: the distribution of incidents over the 9 zones of
     A-27 in the next 30 minutes, and the decision it influences (where a
     responder goes after a job, `--after-job forecast`: a station of its own
     type, chosen from the forecast as decided in my A-entries);
   - inputs and features, built from released and public data only, each with
     the time at which it is known;
   - outputs and the training procedure;
   - what is frozen during evaluation, and save/load formats for the model,
     configuration and preprocessing;
   - signatures of my kernels, with no bodies;
   - the formulas I must implement (softmax, cross-entropy loss and its
     gradient, backpropagation through the hidden layer, SGD update),
     with symbols and units.
7) Validator: new error and warning codes (skill coverage, duty intervals,
   release / future-knowledge guard), continuing the A1 numbering, and which
   rules replace E204 for teams (OQ-25).
8) Evaluation protocol:
   - the baseline is the adapted model without learning, with
     `--after-job on-site` and with `--after-job return` (A-28);
   - the splits and the number of days;
   - seeds and workload settings;
   - the metrics (A1 statistics plus overtime as defined in A-36, response
     time of two-skill incidents separately, and forecast cross-entropy
     against the hourly-mean and persistence forecasts) and how trade-offs
     between them are shown;
   - ablations;
   - the exact commands to reproduce generation, training and frozen
     evaluation.
9) Tests with numeric expected values:
   - hand-computed small fixtures for the team schedule and for the learning
     kernel;
   - every trap case T-21+ with its expected behaviour;
   - leakage tests: only the A-30 harness module imports incident_generator,
     no module imports demand_process or uses any other R1 name, and no
     incident with timestamp > t is used at t;
   - reproducibility tests: the same seed gives byte-identical outputs, and a
     loaded model gives identical evaluation numbers.
10) Traceability: A-21+ → sections of SPEC_A2.md.
11) Open questions are listed separately and mirrored as OQ-entries with
    PENDING answers.
</done_when>

<output_format>
- Write docs/SPEC_A2.md (English, one markdown document) and add the OQ-entries
  to dev_notes/OPENQ.md. Change nothing else. Do not commit yet.
- In your reply: open questions first, then the component table, then a short
  summary of SPEC_A2.md.
</output_format>

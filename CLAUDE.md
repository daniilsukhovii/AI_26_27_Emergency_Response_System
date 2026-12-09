Functions marked "# STUDENT:" are implemented by the student. Never write or
complete their bodies, even if tests fail. You may write tests, docstrings and
type hints for them. Do not weaken tests to make them pass.
Python >= 3.11 (developed on 3.14), stdlib + numpy + pytest only. No hard-coded scenario values.
Never use incidents whose timestamp is later than the current simulation time.
Commit after each completed portion with a descriptive message.
Code lives in src/, data in data/, tests in tests/.
dev_notes entries follow the formats of the -999 template entries; the -999 template entry stays at the bottom of its file; new IDs start at 21.
Claude Code may draft dev_notes entries, but writes "Decision: PENDING — student" or "Answer: PENDING — student" and never decides them.
Files in dev_notes/prompts/ are verbatim records and are never edited.

Docstrings (D-24):
- Apply to every new public function or method in src/, and to an existing one
  whose docstring is changed. Unchanged A1 code keeps its docstrings.
- Template, fields in this order:
      """One-line summary.

      Contract
          <arguments, return value, exceptions>
      Invariants
          <properties, edge cases, examples with numbers>
      Hints
          <pitfalls, numerical and speed notes>
      Complexity: <time, memory>
      References: SPEC_A2 §…; A-…, OQ-…, D-…
      """
- New # STUDENT: functions: Contract, Invariants and Hints are required.
  Other functions: Contract, Invariants and References are required.
  The remaining fields are optional.
- There is no Pseudocode field. A # STUDENT: docstring never describes the
  algorithm step by step, in Hints or anywhere else.
- Content comes only from SPEC.md, SPEC_A2.md and the dev_notes entries;
  a docstring adds no new rule. tests/test_docstrings.py checks the form.

Hidden generator code (D-22, A-30):
- Only src/erp/release.py imports incident_generator, and only to create
  IncidentGenerator(seed, split, day, demand_scale) and call release_until(t).
  Running the generator's CLI to write day folders is allowed.
- No file in src/ or tests/ imports demand_process, or calls or reads
  generate_incidents, load_city, episode_seed, VERSION or the private
  attributes of IncidentGenerator (_incidents, _index, _time).
- Seeds, split names, day indices, scenario folder names and splits.csv never
  reach the planner or the learning component as inputs. splits.csv only
  selects which days are used for training, validation and evaluation.
- Do not open incident_generator.py or demand_process.py; their interface is
  in data/a2_package/README.md.
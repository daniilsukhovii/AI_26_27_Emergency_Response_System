<task>
Write tests/test_docstrings.py: an automatic check of the docstring rule in
CLAUDE.md (D-24). Write only this check and the files it needs. Make the
changes; do not only describe them.
</task>

<context>
AI practicum, Assignment 2. D-24 introduces a docstring form for A2 code:
Contract, Invariants, Hints, Complexity, References, with no Pseudocode field.
The M1 build (prompt 3) comes next, and from then on this test must keep every
session to the form. Today src/ is unchanged since the tag a2-migrated, so the
check must pass on the current tree and fail on bad docstrings.
</context>

<sources>
CLAUDE.md (the rule and the template), dev_notes/DECISIONS.md (D-24),
docs/SPEC_A2.md §0.1, the code in src/ and tests/, and the git tag a2-migrated.
Do not open data/a2_package/incident_generator.py or demand_process.py.
</sources>

<constraints>
- Follow CLAUDE.md. Change nothing in src/, docs/ or dev_notes/, and change no
  existing test. New files: tests/test_docstrings.py,
  tests/data/a1_docstrings.json and, if useful, a helper module in tests/.
- Read the sources with ast only; never import modules from src/.
- Scan every .py file under src/. In scope are the public functions and methods
  (names that do not start with "_"; nested functions are not in scope) that
  either:
  (a) do not appear in the A1 snapshot, or
  (b) have a docstring that differs from the snapshot.
- The A1 snapshot is tests/data/a1_docstrings.json. It maps
  "<path relative to the repository root>::<qualname>" to the SHA-256 of
  ast.get_docstring(node, clean=True), or of "" if there is no docstring. Build
  it once from the files at tag a2-migrated (git show), commit it, and record
  the command you used in the module docstring of the test.
- A function is a STUDENT function if the line `# STUDENT:` stands directly
  above its `def` (or above its first decorator).
- Rules for a docstring in scope:
  1. The docstring exists, and its first line is a non-empty summary that is
     not a heading.
  2. Headings are lines whose stripped text is exactly "Contract",
     "Invariants", "Hints" or "Pseudocode", or that start with "Complexity:"
     or "References:". Each heading appears at most once. Headings appear in
     the order Contract, Invariants, Hints, Complexity, References.
  3. "Contract", "Invariants" and "Hints" each have at least one non-empty
     line after them, before the next heading. "Complexity:" and
     "References:" have text after the colon.
  4. A STUDENT function needs Contract, Invariants and Hints. Every other
     function needs Contract, Invariants and References.
  5. A "Pseudocode" heading is always an error.
- Test structure:
  - one test collects every violation in src/ and fails with a list of
    "<path>::<qualname>: <rule>";
  - meta-tests run the checker on source strings in temporary files, so the
    check can be seen to fail (as L-AST2 in SPEC_A2 §10.12). Each of the
    following cases is reported: a missing docstring; a missing Invariants
    section; a wrong order; a Pseudocode heading; a STUDENT function without
    Hints; a non-STUDENT function without References; an A1 function whose
    docstring was changed into prose. Each of these passes: a valid STUDENT
    docstring; a valid non-STUDENT docstring; an unchanged A1 function;
    private and nested functions.
- stdlib + pytest only.
</constraints>

<done_when>
1) The full pytest suite passes, with the A1 suite unchanged (report counts).
2) Every meta-test passes. Every bad case is reported with the expected rule,
   and every valid case gives no report.
3) tests/data/a1_docstrings.json covers every public function and method under
   src/ at a2-migrated (report the number of entries).
4) There is one commit.
</done_when>

<output_format>
Conclusion first; files created; the snapshot command; the number of snapshot
entries; the pytest summary; any part of the rule in CLAUDE.md that was
ambiguous to implement, and how you read it.
</output_format>

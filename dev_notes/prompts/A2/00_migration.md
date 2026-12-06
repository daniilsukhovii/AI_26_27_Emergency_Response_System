<task>
Migrate this repository (Assignment 1, tag 1.00.0) to the WDD documentation
template in ../WDD-A1 without changing what the system does. This is a
refactoring step before Assignment 2. Do not implement anything from
Assignment2.pdf. Make the changes; do not only describe them.
</task>

<context>
AI practicum, graded mainly on whether I can explain and defend the system.
Assignment 2 continues in this repository, so its layout and development notes
must be in order before new work starts.
The template is deliberately general: README.md, data/, src/, tests/,
docs/SPEC.md and dev_notes/ with ASSUMPTIONS.md (A-entries), DECISIONS.md
(D-entries), OPENQ.md (OQ-entries), TRAPCASES.md (T-entries), ACTIVEQUEUE.md
(AQ-entries) and PLAN.md. Each notes file ends with a "-999" template entry.
You are expected to adapt and extend the template where this project needs it,
but every extension must be listed in the D-21 entry (step 5). Do not make
extensions silently.
An independent session will check this migration against tag 1.00.0 afterwards.
It will look at behaviour, tests and documentation content, so keep every change
small, traceable and in the commit where it belongs.
</context>

<sources>
- This repository at tag 1.00.0 (HEAD should be equal to it).
- ../WDD-A1: the template. Read only. Do not copy its .git, its .idea or the
  text of its README.md.
- CLAUDE.md: its rules still apply. Never write or change the body of a
  "# STUDENT:" function.
- Assignment2.pdf (untracked, in the repository root): read it only to see
  where the project is going. Do not move, add or commit it; I add it to
  docs/assignments/ myself after the migration.
</sources>

<constraints>
1. Behaviour. Code may change only in how paths and imports work. Logic,
   formulas, defaults, CLI flags, exit codes, output formats, test assertions
   and the number of tests (415 passed at 1.00.0) stay the same. Every
   "# STUDENT:" function stays byte-identical.
2. Text that moves unchanged: SPEC.md (exception: one note at the top, see
   step 4), prompts/*.md, results/*, Scenarios/*, Assignment1.pdf.
3. Text that is restructured: ASSUMPTIONS.md, DECISIONS.md, SPEC.md §11 and the
   trap cases become template entries. Every sentence of the original text must
   appear verbatim in the new entries. You may split text into fields and add
   field labels, Date, Who, index tables and short questions in OQ entries.
   Do not invent content. If a template field has no source text, write
   "— (not recorded in A1)". This applies especially to "Options": do not list
   options that were never recorded.
4. IDs keep their A1 numbers, so the old references in code, tests, SPEC.md
   and prompts stay valid:
   - assumption [D n] becomes A-0n (A-01 ... A-11);
   - decision Dnn becomes D-nn (D-01 ... D-10);
   - open question OQ-n becomes OQ-0n (OQ-01 ... OQ-09);
   - trap case n becomes T-0n or T-10 (T-01 ... T-10).
   Do not rewrite references inside code, tests, SPEC.md or prompts.
   IDs 21 and above are reserved for Assignment 2. The IDs 12–20 are used only
   for the A1 items named in step 4.
5. Git. Use git mv for every move, so that git log --follow keeps working.
   Work on a new branch a2/migration created from 1.00.0. Make the commits
   listed in <steps> and nothing else. Do not push, merge or tag.
6. Language: English. Do not create files that the steps do not name.
</constraints>

<target_layout>
| A1 path (tag 1.00.0)             | new path                              |
|----------------------------------|---------------------------------------|
| erp/*.py                         | src/erp/*.py                          |
| run.py                           | src/run.py                            |
| experiments/sensitivity.py       | src/experiments/sensitivity.py        |
| tests/*                          | tests/* (unchanged names)             |
| Scenarios/**                     | data/Scenarios/**                     |
| results/**                       | results/** (stays; template extension)|
| SPEC.md                          | docs/SPEC.md                          |
| Assignment1.pdf                  | docs/assignments/Assignment1.pdf      |
| prompts/*.md                     | dev_notes/prompts/A1/*.md             |
| ASSUMPTIONS.md                   | dev_notes/ASSUMPTIONS.md (+ TRAPCASES)|
| DECISIONS.md                     | dev_notes/DECISIONS.md                |
| README.md, CLAUDE.md, pytest.ini, requirements.txt, .gitignore | stay in the root |
New commands after the migration (run from the repository root):
  python src/run.py --scenario data/Scenarios/Scenario1
  python src/experiments/sensitivity.py
  python -m pytest
outputs/ stays at the repository root and stays git-ignored.
</target_layout>

<steps>
0. Check first. Run git status (the only allowed untracked file is
   Assignment2.pdf), check that HEAD == 1.00.0 and that
   python -m pytest reports 415 passed. If any of this is different, stop and
   report it.
1. Commit "Migration 1/5: move files (pure renames)". Only git mv as in
   <target_layout>, with no content change. Tests may fail at this commit; say
   so in the message.
2. Commit "Migration 2/5: path and import fixes". Make the smallest changes that
   restore 415 passed: pytest.ini pythonpath, the REPO/SCENARIOS paths in
   tests/fixtures.py and src/experiments/sensitivity.py, PYTHONPATH in the
   subprocess tests (test_allocation.py, suite_kills_mutant), and usage strings
   and docstrings that show paths. The mutant tests must still kill their
   mutants for the original reason, with exit code 1. Show this by running
   them, not by reading them.
3. Commit "Migration 3/5: template skeleton".
   - Merge .gitignore: take the template's file and add the project's own
     lines (outputs/, .idea/, .venv/). Then check that no file that was
     tracked at 1.00.0 is now ignored (git ls-files -ci --exclude-standard).
   - Add data/README.md, src/README.md and tests/README.md. Keep the template
     text and add 2–5 lines on what this project keeps in each folder.
   - Add dev_notes/OPENQ.md, TRAPCASES.md, ACTIVEQUEUE.md and PLAN.md from the
     template, still empty apart from the template text and entry.
4. Commit "Migration 4/5: development notes in template format".
   - dev_notes/ASSUMPTIONS.md:
     - a preamble with the A1 units line and §2 "Formulas" verbatim, marked as
       A1 and frozen;
     - A-01 ... A-11 from the §1 table. Field mapping: Context = the
       "Question" column; Decision = the "Decision" column; Analysis = the
       "Consequence" column; Options = only options recorded in the A1 sources
       (the table, SPEC §5.16, SPEC §11, DECISIONS), each with its source;
     - A-12 ... A-16 from the "Additionally" sentence, one assumption each
       (one responder per incident; static road states; local weather;
       direction-dependent reports; fractional seconds).
   - dev_notes/TRAPCASES.md: T-01 ... T-10 from ASSUMPTIONS §3. Each entry
     starts with the line "Original (A1):" followed by the trap sentence
     verbatim, then the template fields. Where/Section = the test functions
     in tests/test_traps.py and the matching row of SPEC §8.7.
   - dev_notes/DECISIONS.md: D-01 ... D-10. Keep every original field and its
     text verbatim. A1 fields that the template does not have (Tool, LLM
     review found, LLM proposed, Cost/risk, Lesson, Report, Options, ...) stay
     as extra fields.
   - dev_notes/OPENQ.md: OQ-01 ... OQ-09 from SPEC §11.
     - Context = the original text up to the student's answer.
     - Question = one sentence in question form, newly written. List every
       such sentence in your reply.
     - Answer = the "Accepted: ..." text verbatim.
   - Rules for all four files:
     - Date = date of the last A1 commit that changed the entry (use git log -S
       on a distinctive line), followed by "; migrated <today>".
     - Who = "Daniil Sukhovii (A1); migrated by Claude Code (<your model id>)".
     - Separate entries with ***.
     - Put an index table at the top: ID | short name | decision/status |
       A1 ID. The -999 template entry stays last and is not in the table.
   - docs/SPEC.md: add one blockquote at the top and change nothing else. It
     says that this is the frozen Assignment 1 specification, that code paths
     are now relative to src/ and scenario paths to data/, and that the A1 IDs
     map to the dev_notes IDs as in constraint 4.
5. Commit "Migration 5/5: README, CLAUDE.md, D-21".
   - README.md: the A1 README with updated commands and paths, plus two new
     sections. "Repository layout" describes the template folders and every
     extension. "Development notes" describes the dev_notes files, the entry
     formats and the ID convention (A1 < 21 <= A2).
   - CLAUDE.md: keep every existing rule verbatim and add these rules:
     - code lives in src/, data in data/, tests in tests/;
     - dev_notes entries follow the -999 formats; the template entry stays at
       the bottom; new IDs start at 21;
     - Claude Code may draft entries, but writes "Decision: PENDING — student"
       or "Answer: PENDING — student" and never decides them;
     - files in dev_notes/prompts/ are verbatim records and are never edited.
   - dev_notes/DECISIONS.md: add D-21 "Migration to the WDD template".
     - Phase: "A2-0 migration".
     - Change = every extension of the template and its reason. At least:
       results/ at the root, docs/assignments/, dev_notes/prompts/A1/,
       pytest.ini pythonpath, the extra fields in D-entries, the index tables,
       the ASSUMPTIONS preamble and the ID policy.
     - Decision: PENDING — student.
   - dev_notes/ACTIVEQUEUE.md: one AQ-entry for every problem you could not
     solve within these constraints. Start at AQ-21. Example: old-style
     references "[D n]" left in code comments.
6. Check without committing. Run python -m pytest. Then run
   python src/run.py for Scenario1–3 and python src/experiments/sensitivity.py,
   and diff the outputs against results/ (statistics.txt, sensitivity.md).
   They must be identical. If they are not, stop and report; do not change
   results/.
</steps>

<done_when>
1) on branch a2/migration there are exactly the 5 commits above on top of
   1.00.0, and the working tree is clean (apart from the untracked
   Assignment2.pdf);
2) python -m pytest reports 415 passed;
3) the outputs are identical to results/;
4) git diff -M --summary 1.00.0 HEAD shows a rename (or one of the conversions
   in steps 4–5) for every file that was tracked at 1.00.0;
5) the bodies of all "# STUDENT:" functions are byte-identical to 1.00.0.
</done_when>

<output_format>
Reply in this order:
(1) a status line for each item in done_when;
(2) the list of commits with their hashes;
(3) every deviation from this prompt and its reason;
(4) every newly written sentence in dev_notes, i.e. every sentence that is not
    verbatim A1 text (field labels excluded);
(5) the AQ-entries you created;
(6) manual steps left for me (for example, PyCharm: mark src/ as Sources
    Root).
</output_format>

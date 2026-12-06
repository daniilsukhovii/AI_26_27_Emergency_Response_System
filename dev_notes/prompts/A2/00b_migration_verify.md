<task>
Independently verify the migration on branch a2/migration against tag 1.00.0
(Assignment 1). Find every place where the migration lost, changed or invented
something. Do not fix anything.
</task>

<context>
AI practicum, graded mainly on whether I can explain and defend the system.
This is a fresh session on purpose. Another session did the migration with
dev_notes/prompts/A2/00_migration.md as its instructions, amended by
dev_notes/prompts/A2/00a_migration_answers.md (00a wins where they differ). It
may have made mistakes it did not notice. These two files are the
specification of the migration: read them first.
History: main had two commits after 1.00.0 before the migration (cf36b7c and
the 00a commit). Both touch only prompts/. The migration branch adds 6 commits
(0/5 ... 5/5).
A green test suite is not evidence. In Assignment 1 every test passed while A*
ran without its heuristic in production (D-07). A test can also "pass" here
because a subprocess now fails for a different reason, for example a broken
PYTHONPATH.
</context>

<sources>
- The repository on branch a2/migration.
- Tag 1.00.0 as the baseline. Check it out separately with
  git worktree add /tmp/a1 1.00.0.
- dev_notes/prompts/A2/00_migration.md + 00a_migration_answers.md: the
  specification of the migration.
- Do not rely on the commit messages or on what the files claim about
  themselves.
</sources>

<constraints>
- Read-only for the repository. The one file you may write is the report in
  <output_format>; do not commit.
- Put helper scripts in /tmp/migcheck, outside the repository. Show the command
  and the relevant output for every check, not only a verdict.
- If a check cannot be done, report it as NOT CHECKED with the reason. Do not
  replace it with reading the code.
</constraints>

<checks>
C1 Inventory.
   - Map every file tracked at 1.00.0 to its place on HEAD (git diff -M
     --summary 1.00.0 HEAD). Report any file that is missing or duplicated.
   - Report any new file that the specification does not name.
   - Commit 1/5 must contain only renames with 100% similarity.
   - Check that the commits between 1.00.0 and the branch point touch only
     prompts/.
   - Every file in dev_notes/prompts/A1/ must be byte-identical to its 1.00.0
     version, and every file in dev_notes/prompts/A2/ to its last version on
     main. In A1, PyCharm once rewrote paths inside a prompt record; look for
     this explicitly.
C2 Code equivalence.
   - For each .py file: parse the 1.00.0 version and the HEAD version with
     ast, strip docstrings, and compare ast.dump.
   - List every difference. Only path and import mechanics are allowed;
     classify each difference as allowed or not.
   - Check separately that every "# STUDENT:" function is byte-identical.
C3 Tests.
   - Use the repository's .venv interpreter (Python 3.14) for both; if it is
     missing, create it from requirements.txt outside the repository.
   - Run python -m pytest --collect-only -q in /tmp/a1 and on HEAD. The test
     IDs must be the same (only path prefixes may differ). Both suites must
     give 415 passed.
   - Run the two mutant tests (test_search, test_csp) and show that inside the
     nested run the mutant was imported and applied, and that the nested run
     failed because of the mutant (exit code 1, the failing test named), not
     because of an import or collection error.
C4 Behaviour.
   - Run 1.00.0 and HEAD on Scenario1–3 with: default; --planner greedy;
     --after-job return; --tau 0.3; --tau 0.7; --no-bayes; --no-hmm;
     --unobserved-traffic neutral; --hmm-init pi_is_t0.
   - Compare plan.json, statistics.txt and the exit code byte-wise.
   - Also compare sensitivity.md from both versions and with the committed
     results/.
C5 Documentation content.
   - For ASSUMPTIONS, DECISIONS, SPEC §11 (as OQ-entries) and the trap cases,
     split the 1.00.0 text into sentences (normalise whitespace and markdown)
     and check that each sentence appears in the new dev_notes files.
   - List sentences that are missing or changed.
   - List every sentence that is new. For each, say whether it only restates
     the source or adds a claim, an option or a reason that A1 never recorded.
     Pay special attention to "Options", "Analysis" and "Question" fields.
   - SPEC.md, prompts and results must be unchanged, except the one top note
     in SPEC.md.
C6 IDs and references.
   - The ID mapping must follow constraint 4 of the specification.
   - Check every A1 reference in code, tests, SPEC.md and README ([D n], Dnn,
     OQ-n, [T n], T-xx test IDs) and say whether it still resolves to the
     right entry.
   - Find stale paths: Scenarios/ without data/, run.py or experiments/ in the
     root, erp/ in commands. Report both broken links in markdown and links
     that point to a different file than before.
C7 Template conformance.
   - Every notes file ends with its -999 template entry, which is not in the
     index table.
   - Required fields are present in every entry; entries are separated by ***.
   - Dates are derived from git (spot-check 5 entries with git log -S).
   - Every template extension is listed in D-21.
C8 Clean clone.
   - git clone the branch into /tmp/clone, create a new venv, run pip install
     -r requirements.txt, and run the README commands literally.
   - Report any command that fails or produces something different from what
     the README says.
C9 Git and ignore rules.
   - Run git ls-files -ci --exclude-standard: nothing may be tracked-but-ignored.
   - git log --follow must work for src/erp/csp.py, tests/test_traps.py and
     dev_notes/DECISIONS.md.
   - No file under outputs/ is tracked.
</checks>

<output_format>
Write the report to dev_notes/prompts/A2/00b_migration_verify_answer.md and
give the same content in your reply.
1) A table with one row per check C1–C9:
   PASS / FAIL / NOT CHECKED | evidence (command + key output).
2) Findings. Number them MIG-1, MIG-2, ...; for each give:
   - severity:
     - "behaviour" = output or tests differ;
     - "content" = text lost, changed or invented;
     - "traceability" = IDs, links, history;
     - "cosmetic";
   - the exact location;
   - what differs, with the 1.00.0 text and the HEAD text;
   - a minimal fix (described only).
3) The things you could not check, with the reason.
Do not rank findings by your own guess of importance beyond the severity
classes. Do not give an overall verdict on whether the migration is "good".
</output_format>

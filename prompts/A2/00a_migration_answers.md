Answers to your step-0 questions. They amend 00_migration.md; where they
differ, these answers win. Repeat step 0 with them, then continue.

1. Commit cf36b7c stays. It is already pushed, and I do not rewrite pushed
   history. HEAD now also has a second commit that only adds this file,
   prompts/A2/00a_migration_answers.md.
   - Create a2/migration from the current HEAD, not from 1.00.0.
   - The baseline for code, tests, outputs and A1 documents stays tag 1.00.0.
     Check that git diff --stat 1.00.0 HEAD touches only prompts/.
   - Add one commit before your commit 1: "Migration 0/5: restore
     prompts/A1/04_audit_answer.md to its 1.00.0 text". Its content must be
     exactly git show 1.00.0:prompts/04_audit_answer.md. The three edits were
     made by PyCharm's "update references on move", not by me on purpose.
   - The branch then has 6 commits (0/5 ... 5/5).
   - Layout change: prompts/ now has prompts/A1/*.md and prompts/A2/*.md.
     Move them to dev_notes/prompts/A1/ and dev_notes/prompts/A2/. Every file
     in dev_notes/prompts/ must stay byte-identical to its last committed
     version: the version at 1.00.0 for A1, the version at HEAD for A2.
2. Template: I moved it out of the repository. It is now at ../WDD-A1. I also
   moved WDD-A1.zip out. Read the template only from ../WDD-A1.
3. Assignment2.pdf is now untracked in the repository root, as 00_migration.md
   expects.
4. Python: create .venv in the repository root with the system Python 3.14 and
   run pip install -r requirements.txt. Use only that interpreter for every
   check. .venv/ is already ignored. Do not change requirements.txt. If any
   package cannot be installed on 3.14, stop and report it.

Expected step-0 state: git status shows only Assignment2.pdf as untracked;
HEAD = 1.00.0 + 2 commits that touch only prompts/; pytest with the .venv
interpreter gives 415 passed. If anything differs, stop and report again.

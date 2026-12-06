# Active queue

| ID | Short name | Decision/status | A1 ID |
|---|---|---|---|
| AQ-21 | Old-style references left in code, tests, SPEC and prompts | open | — |
| AQ-22 | A1 paths in texts that may not be changed | open | — |
| AQ-23 | Template fields without A1 source text | open | — |
| AQ-24 | Trap-case IDs look like SPEC test IDs | open | — |
| AQ-25 | main still has the pre-migration state | open | — |

***
## AQ-21 — Old-style references left in code, tests, SPEC and prompts

Date: 2026-12-06

Who: Claude Code (claude-opus-5-5), during the A2-0 migration (D-21)

Context: The A1 IDs were renamed in `dev_notes/` ([D n] → A-0n, Dnn → D-nn, OQ-n → OQ-0n,
[T n] / Tn → T-0n), but the migration rules forbid rewriting references inside code, tests,
`docs/SPEC.md` and the prompts.

Problem: The old forms remain. Lines with references, counted on HEAD after the MIG-n fixes
(commit 87b5896) with the audit's command `git grep -hE "<pattern>" HEAD -- <path> | wc -l`
(patterns `\[D ([0-9]+|add\.)\]`, `\[T [0-9]+\]`, `\bD[0-9]{2}\b`, `\bOQ-[0-9]\b`):
`[D n]` / `[D add.]`: `src/` 16, `tests/` 1, `docs/SPEC.md` 45, `README.md` 4 (flag table and the
ID mapping), `dev_notes/prompts/` 4; `[T n]`: `src/` 2, `tests/` 3, `docs/SPEC.md` 16;
`Dnn`: `src/` 5, `tests/` 8, `docs/SPEC.md` 4 (2 of them are §9 `D10`, `D11`, i.e. bare `Dn`),
`dev_notes/prompts/` 17, `README.md` 2; bare `Dn` (= A1 assumption n = A-0n, not D-0n;
`git grep -nE '\bD([1-9]|1[01])\b'`): `docs/SPEC.md` 12 (§9 `D1` ... `D11`, OQ-2 `D6`, `D8`),
`dev_notes/OPENQ.md` 1 (OQ-02); `OQ-n`: `src/` 16, `tests/` 2, `docs/SPEC.md` 28,
`dev_notes/prompts/` 7, `README.md` 2. A reader has to know the mapping to find the entry.

Options:
1. Keep the old forms; the mapping is in the note at the top of `docs/SPEC.md` and in `README.md`.
2. Rewrite the references in code comments, docstrings and test docstrings only (never in
   `# STUDENT:` bodies, `docs/SPEC.md` or the prompts), in a separate reviewed commit.

Current state: option 1 is in place; nothing rewritten.

***
## AQ-22 — A1 paths in texts that may not be changed

Date: 2026-12-06

Who: Claude Code (claude-opus-5-5), during the A2-0 migration (D-21)

Context: After the move, code is in `src/` and scenarios in `data/Scenarios/`. Only usage strings
and docstrings that show commands were updated (`src/run.py`, `src/experiments/sensitivity.py`).

Problem: Some texts still show A1 paths, and changing them would change output, test assertions
or verbatim records:
- `src/erp/config.py:89` `prog="run.py"` — shown in `--help`, usage and argparse error messages
  (output format, so unchanged).
- `tests/test_config.py:54-62` and `tests/test_ablation.py:144` pass `"Scenarios/Scenario1"` and
  `"Scenarios/Scenario2"` to the argument parser; no file is read, and line 55 asserts on the
  value (test assertion, so unchanged).
- `dev_notes/prompts/A1/04_audit_answer.md:43` cites `.gitignore:12` for `outputs/`; in the merged
  `.gitignore` the `outputs/` line is 227. The prompts also cite `erp/`, `run.py` and
  `Scenarios/` (verbatim records, so unchanged).
- `docs/SPEC.md` §3.1 and §5.15 show A1 paths (covered by the note at the top).

Options:
1. Keep them; they are documented here and in the `docs/SPEC.md` note.
2. Change `prog` to `src/run.py` as a deliberate output change with its own D-entry.

Current state: nothing changed (option 1).

***
## AQ-23 — Template fields without A1 source text

Date: 2026-12-06

Who: Claude Code (claude-opus-5-5), during the A2-0 migration (D-21)

Context: The migration did not invent content: a template field without A1 source text was filled
with "— (not recorded in A1)".

Problem: 23 such fields in `ASSUMPTIONS.md` (e.g. Options of A-01, A-03, A-06, A-07, A-09, A-10,
A-11; Context, Options and Analysis of A-12 ... A-16; Analysis of A-10), 23 in `DECISIONS.md`
(How found, Context, Analysis or Change of D-01 ... D-10) and the Context of all 10 T-entries.
The A-entry Decision fields hold the A1 decision text, not an option index as the template asks.

Options:
1. Leave them; the A1 record stays as it was.
2. The student fills selected fields in A2 entries that refer to the A1 ones.

Current state: open; nothing filled.

***
## AQ-24 — Trap-case IDs look like SPEC test IDs

Date: 2026-12-06

Who: Claude Code (claude-opus-5-5), during the A2-0 migration (D-21)

Context: Trap cases are now T-01 ... T-10. `docs/SPEC.md` §8 names tests T-B1, T-H1, T-A7, T-C3,
T-SIM-7, T-ST1, T-W8 and others, and SPEC §8.7 calls the trap cases T1 ... T10.

Problem: "T-" is used for two different things; a reference like "T-1" vs "T-01" vs "T1" is easy
to misread.

Options:
1. Keep both; the note at the top of `docs/SPEC.md` states that the §8 test IDs are not trap cases.
2. Use a different prefix for new SPEC test IDs in A2.

Current state: option 1 is in place.

***
## AQ-25 — main still has the pre-migration state

Date: 2026-12-06

Who: Claude Code (claude-opus-5-5), during the A2-0 migration (D-21)

Context: The migration lives on branch `a2/migration` (7 commits on top of `5f2db17`: the 6
migration commits 0/5 ... 5/5 and the student's Decision commit `86cfbe9`; then the audit record
and its MIG-n fixes). The rules of the migration forbid pushing, merging and tagging.

Problem: Until the branch is merged, `main` (and `origin/main`) still has
`prompts/A1/04_audit_answer.md` with the three PyCharm edits and `Assignment2.pdf` in the root;
`main` is also 1 commit ahead of `origin/main` (`5f2db17`, not pushed). PyCharm run
configurations in `.idea/` (git-ignored) may still point to `run.py` and `Scenarios/`.

Options:
1. The student reviews `a2/migration`, then merges and pushes it.

Current state: open; waiting for the independent check and the student.

***
## AQ-999 — <Short name>

<This is a template and should remain at the bottom of the file, but not be presented in tables.>

Date: <Last modified date.>

Who: <The name of the person or persons filling this out.>

Context: <What the problem or ambiguity is about.>

Problem: <Optional.
What exactly is unclear or broken.>

Options: <Optional.
Possible solutions, indexed for quick reference.>

Current state: <What has been done so far, including any provisional choice.>
***

# Migration verification: a2/migration (86cfbe9) against tag 1.00.0

Baseline: `git worktree add /tmp/a1 1.00.0` (109055c). Interpreter: the repository's `.venv/bin/python`
(Python 3.14.10, numpy 2.5.5, pytest 9.2.0) for both versions. Helper scripts are in `/tmp/migcheck/`
(`astcmp.py`, `student.py`, `mutants.py`, `c4.sh`, `sentences.py`, `template.py`, `links.py`,
`dates.py`, `dates2.py`). The repository was not modified apart from this file; `git status` was clean
after every run (tests ran with `PYTHONDONTWRITEBYTECODE=1 -p no:cacheprovider`).

Two facts differ from the task context:
- main has **3** commits after 1.00.0, not 2: cf36b7c, 90fe24a, 5f2db17 (`git log --oneline 1.00.0..main`).
- The branch has **7** commits on top of main, not 6: 0/5 … 5/5 plus 86cfbe9 "A2-0 migration Decisions"
  (student, changes only the D-21 `Decision:` line).

## 1) Checks

| Check | Result | Evidence (command → key output) |
|---|---|---|
| C1 Inventory | **FAIL** | `git diff -M --summary 1.00.0 HEAD`: all 80 files at 1.00.0 have a target. 75 are pure renames (R100). `ASSUMPTIONS.md` is deleted and converted (step 4). DECISIONS R058, SPEC R098, run.py R096 and sensitivity.py R096 are renames with edits. `.gitignore`, CLAUDE.md, README.md, pytest.ini, tests/fixtures.py, test_allocation.py and test_integration.py are modified in place. Missing: none. Duplicated: none. HEAD has 91 files (80 − 1 + 12 new). New files: data/README.md, src/README.md, tests/README.md, dev_notes/{ASSUMPTIONS,OPENQ,TRAPCASES,ACTIVEQUEUE,PLAN}.md and dev_notes/prompts/A2/* are all named by the spec. **docs/assignments/Assignment2.pdf is not named; it is forbidden by 00 (MIG-2).** Commit 1/5: `git show -M --name-status 2f687b2 \| grep -v ^R100` → empty (56 entries, all R100). Commits 1.00.0..5f2db17: `90fe24a A Assignment2.pdf` → **touches more than prompts/ (MIG-1)**. Prompts: every blob in dev_notes/prompts/A1 equals `1.00.0:prompts/<f>` (8/8 IDENT). Every blob in dev_notes/prompts/A2 equals `main:prompts/A2/<f>` (3/3 IDENT). PyCharm rewrite: `git diff 1.00.0:prompts/04_audit_answer.md main:prompts/A1/04_audit_answer.md` shows the 3 edits (`erp/`→`../../erp` twice, `prompts/04_audit.md`→`04_audit.md`). They are absent on HEAD (blob identical to 1.00.0). `grep -n '\.\./' dev_notes/prompts/A1/*.md` → no hits. |
| C2 Code equivalence | PASS | `astcmp.py`: 16/16 `erp/*.py` and `run.py` are AST-EQUAL (docstrings stripped). Four files show AST-DIFF, all path mechanics, all allowed: sensitivity.py (`REPO = parents[2]`, `SRC = REPO/"src"` on sys.path, default `REPO/"data"/"Scenarios"`); fixtures.py (`SRC`, `SCENARIOS = REPO/"data"/"Scenarios"`, `SRC` added to the mutant PYTHONPATH); test_allocation.py (import SRC, `PYTHONPATH=str(SRC)`); test_integration.py (`REPO/"erp"` → `SRC/"erp"`, twice). Text-only diffs: run.py and sensitivity.py usage docstrings (paths). `pytest.ini`: `pythonpath = .` → `src .`. No logic, default, flag, assertion or test count changed. `student.py`: 8 `# STUDENT:` functions (bayes ×2, csp ×3, hmm ×1, search ×2) are BYTE-IDENTICAL. Their files are R100 renames as well. |
| C3 Tests | PASS | `pytest --collect-only -q` in /tmp/a1 and on HEAD → `diff` differs only in the timing line, "415 tests collected" both. Full runs: `415 passed in 4.96s` (1.00.0), `415 passed in 4.29s` (HEAD). `mutants.py` re-runs the repo's own `suite_kills_mutant` with stdout captured and a logging line appended to each plugin. HEAD AUD-5: plugin loaded, `erp from …/src/erp/__init__.py`, `erp.search.astar is mutant: True`, exit 1, `FAILED tests/test_search.py::test_production_path_uses_euclidean_heuristic`, `1 failed, 280 passed, 1 skipped`. HEAD AUD-6: `erp.csp.select_unassigned_variable is mutant: True`, exit 1, `FAILED tests/test_csp.py::test_T_C3_mrv_before_priority`. Control (empty plugin): exit 0, `413 passed, 2 skipped`. 1.00.0 gives the same failing tests. No import or collection errors. Third subprocess test (`test_AUD8`, PYTHONPATH changed to SRC): same subprocess with a probe → `erp from …/src/erp/allocation.py`, `-O active: 1`, `ValueError: future knowledge…`, exit 0. A broken PYTHONPATH there would give exit 1 and fail the test, so it cannot pass falsely. |
| C4 Behaviour | PASS | `c4.sh`: 3 scenarios × 9 configs = 27 runs per version. plan.json and statistics.txt are byte-identical in 27/27, exit codes are equal (all 0), stderr is identical. stdout differs only by the `--out` path passed in (0 residual diffs after normalisation). Sensitivity: `cmp` a1 vs HEAD sensitivity.md → equal. HEAD vs `results/sensitivity.md` → equal. `results/` vs 1.00.0 → equal. `diff -r` of `outputs/sensitivity/` subtrees: 108 files identical. Default statistics.txt S1–S3 == `results/Scenario*/statistics.txt`. |
| C5 Documentation content | **FAIL** | `sentences.py old`: DECISIONS 90/90 units are verbatim in dev_notes. SPEC §11 is 40/40 verbatim (7 splitter artefacts were confirmed one by one with `grep -cF` → 1 each; `Accepted: default.` appears 7× in both). ASSUMPTIONS has 71 units, 5 not verbatim: the table headers `Question` and `Consequence / what to say in the defence` (MIG-8), two cells with markdown-escaped `\|` (now an unescaped `\|`, MIG-11), and the "Additionally" sentence, split into 5 fragments (MIG-11). `sentences.py new`: the new sentences are labels, IDs, short names, Date/Who, the source lines, the Where/Section values, the OQ Questions, the A-entry Options with sources, the TRAPCASES status column, and D-21 / AQ text. Classification is in §2 and below. SPEC.md: `git diff 1.00.0:SPEC.md HEAD:docs/SPEC.md` → only the 9-line blockquote at the top. Prompts and results: blob-identical (C1, C4). |
| C6 IDs and references | **FAIL** | Mapping: A-01…A-11 = table rows 1…11, A-12…A-16 = "Additionally" clauses, D-01…D-10 = D01…D10 (titles identical), OQ-01…09 = OQ-1…9, T-01…T-10 = traps 1…10 ("Original (A1): n." lines). This follows constraint 4. Every `[D n]`, `[T n]`, `D0n`, `OQ-n` reference in src/tests/README was resolved via `git grep -nE` and matches its mapped entry in topic. Exceptions are MIG-4 (bare `D1`…`D11` in SPEC §9 and OQ-2 point to the assumptions, but the documented mapping sends them to D-nn), MIG-5 ("decision #n", "decision n", "trap n" forms) and MIG-6 (`[D add.]` → a range). Stale paths outside the frozen texts are folder-relative prose (`src/README.md`, docstrings) or already in AQ-22 (`prog="run.py"`, `"Scenarios/Scenario1"` test arguments). `links.py`: no relative markdown links at 1.00.0 or HEAD. The one regex hit, `(e)` in SPEC, is code text present in both. No link is broken by the migration or points to a different file. |
| C7 Template conformance | PASS | `template.py`: in all 5 notes files the last entry is -999, -999 is not in the index, the index equals the entry list, every entry has all template fields and is preceded by `***`. D-01…D-10 hold the template fields in a different order (Context/How found/Analysis/Change inserted before Decision). This is declared in D-21 item 8. -999 entries vs ../WDD-A1: DECISIONS and ACTIVEQUEUE byte-identical. ASSUMPTIONS, OPENQ and TRAPCASES differ only in trailing blank lines / final newline (MIG-13). PLAN.md is identical. Dates: `dates.py`/`dates2.py` recomputed all 45 migrated entries (not just 5) with `git log 1.00.0 -S<line>` on every line of the A1 entry → 45/45 match. One raw mismatch (D-02 → 0c425ad) was a false positive from the shared line `Decision: accepted`; excluding shared lines gives 2026-11-07 = HEAD. Extensions observed vs D-21 items 1–17: results/, outputs/, docs/assignments/, prompts A1/A2, src/ subfolders, pytest.ini, path constants, extra D-fields and their order, index tables, preamble, "Original (A1):" and source lines, Date/Who format, ID policy, SPEC note, .gitignore, READMEs, CLAUDE.md → all listed. |
| C8 Clean clone | PASS | `git clone --branch a2/migration … /tmp/clone`. The README commands were run literally in bash: `python -m venv .venv` → 0 (pyvenv.cfg `home = /usr/bin`). `pip install -r requirements.txt` → 0. `python src/run.py --scenario data/Scenarios/Scenario1` → 0, writes `outputs/Scenario1/{plan.json,statistics.txt}` as the README says. `python src/experiments/sensitivity.py` → 0, `wrote /tmp/clone/outputs/sensitivity.md`. The "Results" block (regenerate + copy into results/) → all 0, then `git status --porcelain` is empty: results/ is reproduced byte for byte and outputs/ is ignored. `python -m pytest` → `415 passed`. `python -m pytest tests/test_stats.py -q` → `11 passed`. |
| C9 Git and ignore rules | PASS | `git ls-files -ci --exclude-standard` → empty. `git ls-files outputs \| wc -l` → 0. Every A1 ignore pattern is still ignored (`git check-ignore -v --no-index` for venv/, .venv/, `__pycache__`/, *.pyc, .pytest_cache/, outputs/, .idea/). `git log --follow`: src/erp/csp.py → 8 commits, back to 0200d94 (rename R100 at 2f687b2; e1ce337 is an A1-internal `--follow` similarity hit). tests/test_traps.py → 2 commits (85fc3cd, fda1885; never moved). dev_notes/DECISIONS.md → 13 commits, back to 713c783 (R100 at 2f687b2). dev_notes/TRAPCASES.md and OPENQ.md have no history before 3/5; their A1 origin is named only in their "Source:" lines. |

## 2) Findings

**MIG-1** — traceability
- Location: history between 1.00.0 and the branch point (commit 90fe24a).
- What differs: 00a §1 requires "git diff --stat 1.00.0 HEAD touches only prompts/". 1.00.0..5f2db17 also adds `Assignment2.pdf` in the root (`90fe24a  A  Assignment2.pdf`). The task context also says "two commits" after 1.00.0; there are three (cf36b7c, 90fe24a, 5f2db17).
- Minimal fix: record in D-21 (or an AQ entry) that the base was 1.00.0 + 3 commits, one of which added Assignment2.pdf. No code change.

**MIG-2** — traceability
- Location: commit 2f687b2 (1/5), `Assignment2.pdf → docs/assignments/Assignment2.pdf`. Also dev_notes/DECISIONS.md D-21 item 3 and README.md "Repository layout" table.
- What differs:
  - 00_migration.md says: "Assignment2.pdf … Do not move, add or commit it; I add it to docs/assignments/ myself after the migration." It is not in `<target_layout>`.
  - 00a §3 says only "Assignment2.pdf in the repository root."
  - HEAD: the file was moved by the migration. D-21 item 3 says "moved here in Migration 1/5 at the student's request". No such request appears in 00 or 00a; see §3.
- Minimal fix: if the move was requested outside the prompt files, cite where in D-21. If not, move it back to the root and drop the D-21/README mentions.

**MIG-3** — traceability
- Location: dev_notes/DECISIONS.md line 15 (index row) and line 376 (D-21 Who).
- What differs: after 86cfbe9 the D-21 entry says `Decision: accepted`. The index row still says `| D-21 | Migration to the WDD template | PENDING — student | — |`, and Who still says `decision: Daniil Sukhovii (pending)`. dev_notes/ACTIVEQUEUE.md AQ-25 says "6 commits on top of 5f2db17"; there are now 7.
- Minimal fix: set the index status to "accepted" and drop "(pending)" from Who. Optionally update AQ-25's commit count.

**MIG-4** — traceability
- Location:
  - docs/SPEC.md lines 920–930 (§9 traceability table: `D1 departure time` … `D11 lexicographic objective`).
  - docs/SPEC.md line 954 and dev_notes/OPENQ.md line 37 (OQ-02 Context: "analogue of D6", "ASSUMPTIONS D8 itself calls it 'worse'").
  - The mapping in the docs/SPEC.md note (lines 5–8) and README.md line 137.
- What differs: in A1 these bare `Dn` tokens mean ASSUMPTIONS decision n (= A-0n). The new mapping says "decision `Dnn` = D-nn". Under that mapping `D10 % deadlines met` resolves to D-10 (independent audit session), not A-10. `D1`…`D9` and `D6`/`D8` match no stated form, or resolve to D-0n (e.g. D6 → D-06, "Prompt 2 rewritten"). AQ-21 does not list this form.
- Minimal fix: add to the SPEC note and README: "bare `Dn` in SPEC §9 and in OQ-2 = assumption n = A-0n". Add the form to AQ-21.

**MIG-5** — traceability
- Location:
  - dev_notes/DECISIONS.md D-01 title "(decision #2)".
  - D-02 body: "decision #6", "#1", "#11", "#4", "trap 1", "trap 5", "trap 6", "traps 3 and 10".
  - dev_notes/TRAPCASES.md T-05 "(decision 4)" (Original and Out/Postcondition).
- What differs: in A1 these meant ASSUMPTIONS decision n / trap n. In the new DECISIONS.md, "decision #2" now sits next to an entry called D-02 (machine translation). The SPEC/README mapping does not cover the forms "decision #n", "decision n" or "trap n".
- Minimal fix: add these forms to the mapping note (decision #n / decision n → A-0n; trap n → T-0n).

**MIG-6** — traceability
- Location: docs/SPEC.md (6×), src/erp/routing.py:1, README.md flag table, and the SPEC note / README mapping "`[D add.]` = A-12 ... A-16".
- What differs: A1 `[D add.]` pointed to one sentence. It now points to five entries, and no rule says which one. Example: routing.py "Road states are static [D add.]" means A-13 only.
- Minimal fix: in the mapping, list clause → entry (one responder → A-12, static road states → A-13, local weather → A-14, direction-dependent reports → A-15, fractional seconds → A-16).

**MIG-7** — content
- Location: dev_notes/ASSUMPTIONS.md A-04, Options item 2.
- What differs:
  - A1 row 4 records no alternative. Consequence: "Justify in the report".
  - HEAD adds `2. Hard deadlines: "hard deadlines would make the plan invalid or force leaving incidents unserved" (A1 SPEC §11 OQ-9, answer)`.
  - The quoted sentence is verbatim, but in A1 it is the reason for OQ-9, which asks whether the validator treats deadline misses as errors or warnings. Recording it as an option of the assign-late decision is a new link between two entries that A1 never made.
- Minimal fix: remove option 2 (Options → "— (not recorded in A1)"), or keep it only as a cross-reference "see OQ-09" outside Options.

**MIG-8** — content
- Location: dev_notes/ASSUMPTIONS.md A-01…A-11, field "Analysis".
- What differs: the A1 column header `Consequence / what to say in the defence` (and `Question`) appears nowhere on HEAD. Its text became the field label "Analysis". The template defines Analysis as "why a particular option was chosen", which the header did not say. The mapping itself is the one step 4 prescribes; only the header text is lost.
- Minimal fix: name the source column once in the preamble or in the source line, e.g. "Analysis = A1 column 'Consequence / what to say in the defence'".

**MIG-9** — content
- Location: dev_notes/ASSUMPTIONS.md A-05, Options 2–3 (τ = 0.3, τ = 0.7).
- What differs: A1 records 0.3 and 0.7 only as sensitivity-analysis values (Consequence "Sensitivity analysis τ ∈ {0.3, 0.5, 0.7}"; SPEC §5.16 "tau ∈ {0.3, 0.7} [D 5]"). HEAD lists them as alternative options to the decision. Step 4 allows SPEC §5.16 as a source of options, so this is within the spec's wording. A1 never says these values were candidates for the decision itself.
- Minimal fix: none required by the spec. If wanted, label them "(sensitivity values)".

**MIG-10** — content
- Location: dev_notes/TRAPCASES.md index, column "Decision/status" (`tested (2 test functions)` etc.).
- What differs: A1 trap cases have no status. This column adds a claim. It is accurate on HEAD: tests/test_traps.py has 18 `test_T*` functions, distributed 2,2,2,1,2,1,2,2,2,2 as stated, and all named functions exist.
- Minimal fix: none needed for accuracy. If no new claims are wanted, use "— (not recorded in A1)" or mention this column in D-21.

**MIG-11** — cosmetic
- Location: dev_notes/ASSUMPTIONS.md A-02 Decision, A-06 Decision, A-12…A-16, TRAPCASES T-06 Out/Postcondition.
- What differs:
  - The A1 table cells `on-site\|return` and `P(S\|w)` (markdown escape inside a table) are now `on-site|return` and `P(S|w)`.
  - The sentence "**Additionally:** one responder per incident; … must not be truncated." is split into 5 lowercase fragments without the "Additionally:" label, as step 4 requires.
  - T-06 Out drops the surrounding parentheses and the final period. The Original line keeps them verbatim.
- Minimal fix: none required.

**MIG-12** — traceability
- Location: dev_notes/ACTIVEQUEUE.md AQ-21.
- What differs: recount with `git grep -hE … | wc -l`: docs/SPEC.md `Dnn` lines = 4 (AQ-21: 3); README.md `[D n]` lines = 4 (AQ-21: 3; the 4th is README line 137, added in the same commit). All other counts match.
- Minimal fix: correct the two numbers or say "at commit 4/5".

**MIG-13** — cosmetic
- Location: the end of dev_notes/ASSUMPTIONS.md, OPENQ.md and TRAPCASES.md.
- What differs: the -999 entries differ from ../WDD-A1 in trailing whitespace only. The template ASSUMPTIONS.md has 6 trailing blank lines; OPENQ/TRAPCASES have no final newline in the template.
- Minimal fix: none needed, or copy the template bytes exactly.

New sentences that only restate the source:
- the preamble/source lines;
- all OQ Questions (OQ-03 names "the A* heuristic", which is the `[F]` formula in ASSUMPTIONS §2);
- A-02 Options (on-site / return = the `--after-job` values recorded in the table and D01);
- A-08 Options and the "Related recorded variants" line;
- the short names, including "Busy responder at t = 0" (A1 row 2 says "Busy at t = 0");
- Where/Section;
- D-21 and AQ-21…AQ-25.

D-21/AQ factual claims that I checked are true:
- 415 passed and results/ is reproduced;
- `import run` is used in 6 test files and in sensitivity.py;
- outputs/ is relative to the cwd (`config.py:134`);
- the `.gitignore` outputs line is 227;
- `prog="run.py"` is at `config.py:89`;
- main is 1 ahead of origin/main and still has the PyCharm-edited prompt.

## 3) Not checked

- Whether the student asked for the Assignment2.pdf move (D-21 item 3, "at the student's request"). NOT CHECKED: no such request is in 00/00a or in any committed file. A request made in the other session's chat is not visible to me.
- Whether tests really fail at commit 1/5, as its message says. NOT CHECKED: the task does not require it, and it does not affect HEAD.
- C3 "both suites must give 415 passed" used the existing `.venv`, as instructed. The fresh clone venv (C8) also gave 415 passed. I did not check whether a different Python (e.g. 3.11) gives the same results.

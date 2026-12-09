The docstring check is written and committed as one commit (`12835e2`). It passes on the current tree, and every bad case I tried makes it fail with the expected rule.

**Files created**
- `tests/docstring_check.py`: the checker. It reads files with `ast` only and imports nothing from `src/`. Running it from the command line builds the snapshot.
- `tests/test_docstrings.py`: one test over all of `src/`, one test that the snapshot file is well formed, and the meta-tests.
- `tests/data/a1_docstrings.json`: the A1 snapshot.

Each problem is reported as `<path>::<qualname>: <rule> <detail>`. The rules are numbered as in your list:
- **R1:** no docstring, or the first line is empty or a heading.
- **R2:** a heading appears twice, or the headings are out of order.
- **R3:** a section is empty.
- **R4:** a required section is missing.
- **R5:** a Pseudocode heading.

**Snapshot command** (also in the test's module docstring):
```
python -m tests.docstring_check snapshot a2-migrated > tests/data/a1_docstrings.json
```
It reads the files at the tag with `git ls-tree` and `git show`.

**Snapshot entries:** 69. A separate count of public, non-nested functions under `src/` also gives 69. Four nested public functions are correctly left out.

**Pytest**
- Full suite: 434 passed (415 A1 + 19 new). With the new file ignored, 415 passed. No existing test was changed.
- All meta-tests pass. The seven bad cases are reported:
  - missing docstring: R1
  - missing Invariants: R4
  - wrong order: R2
  - Pseudocode heading: R5
  - STUDENT function without Hints: R4
  - non-STUDENT function without References: R4
  - A1 function changed into prose: R4 for Contract, Invariants and References
- The valid cases give no report: a valid STUDENT docstring, a valid non-STUDENT docstring, an unchanged A1 function, private and nested functions, and a `# STUDENT:` line above a decorator.
- There are also extra cases for an empty summary, a heading on the first line, an empty section, nothing after `References:`, and a duplicate heading.
- Check that the test can fail on the real tree: with an empty snapshot, `src/` gives 171 problems. Changing one snapshot hash makes `road_status_prior` report three R4 errors as a STUDENT function.

**How I read the ambiguous parts**
1. **"Public":** only the function's own name counts. A public method of a private class (`_Foo.run`) is therefore checked. At `a2-migrated` none exist: `_Distances` has only dunder methods.
2. **STUDENT marker:** the line directly above the `def` or its first decorator must start with `# STUDENT:` after stripping, so text after the marker is allowed. A blank line in between means it is not a STUDENT function.
3. **"Nested":** anything defined inside a function body, including methods of classes defined there. Functions inside `if`/`try`/`with` blocks at module or class level are still checked.
4. **Exact headings:** `Contract:` with a colon is not a heading, so that docstring is reported as missing Contract. "Complexity:" and "References:" need text on the same line; more lines may follow.
5. **Order with Pseudocode or duplicates:** Pseudocode is only reported under R5 and is not part of the order check. The order check uses each heading's first appearance; duplicates are reported separately under R2.
6. **Changed A1 STUDENT function:** if its docstring changes, it is held to the STUDENT template (Hints, not References). A-32 freezes those files anyway.
7. **Duplicate names:** if two definitions share a qualname (for example a property setter), building the snapshot stops with an error. The check itself handles each definition separately. This does not happen at the tag.

`tests/README.md` lists the test files and does not mention the new ones. I left it unchanged because the task allowed only new files.
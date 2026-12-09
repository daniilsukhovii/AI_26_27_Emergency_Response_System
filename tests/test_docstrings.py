"""Docstring form of CLAUDE.md (D-24): Contract, Invariants, Hints, Complexity, References.

In scope: every public function and method under src/ (nested functions excluded) that is not in
the A1 snapshot, or whose docstring differs from it. The checker is tests/docstring_check.py; it
reads the sources with ast only and imports nothing from src/.

The A1 snapshot tests/data/a1_docstrings.json was built once from the files at tag a2-migrated
(git ls-tree + git show) with this command, run from the repository root:

    python -m tests.docstring_check snapshot a2-migrated > tests/data/a1_docstrings.json

The meta-tests run the checker on source strings in temporary files, so the check can be seen to
fail (as L-AST2 in SPEC_A2 §10.12).
"""
from __future__ import annotations

import re
import textwrap
from pathlib import Path

import pytest

from tests.docstring_check import (
    REPO_ROOT, check_tree, collect_functions, docstring_hash, load_snapshot,
)


# ---------------------------------------------------------------------------- the real tree

def test_src_docstrings_follow_d24():
    violations = check_tree(REPO_ROOT / "src", REPO_ROOT, load_snapshot())
    assert not violations, "docstrings not in the D-24 form:\n" + "\n".join(violations)


def test_snapshot_is_well_formed():
    snapshot = load_snapshot()
    assert snapshot
    for key, value in snapshot.items():
        path, sep, qualname = key.partition("::")
        assert sep and path.startswith("src/") and path.endswith(".py") and qualname, key
        assert re.fullmatch(r"[0-9a-f]{64}", value), key


# ---------------------------------------------------------------------------- meta-tests

def run_checker(tmp_path: Path, source: str, snapshot: dict[str, str] | None = None) -> list[str]:
    """Write source to <tmp>/src/mod.py and check it; keys are 'src/mod.py::<qualname>'."""
    src = tmp_path / "src"
    src.mkdir(exist_ok=True)
    (src / "mod.py").write_text(textwrap.dedent(source), encoding="utf-8")
    return check_tree(src, tmp_path, snapshot or {})


def assert_reported(violations: list[str], qualname: str, rule: str, text: str) -> None:
    prefix = f"src/mod.py::{qualname}: {rule} "
    hits = [v for v in violations if v.startswith(prefix) and text in v]
    assert hits, f"expected {prefix}…{text}… in {violations}"


VALID_STUDENT = '''
    # STUDENT:
    def kernel(xs: list[float]) -> float:
        """Return the largest value.

        Contract
            xs: non-empty list of floats. Returns max(xs). ValueError if xs is empty.
        Invariants
            kernel([1.0, 3.0, 2.0]) == 3.0
        Hints
            Mind ties and negative values.
        Complexity: O(n) time, O(1) memory
        """
        raise NotImplementedError
'''

VALID_OTHER = '''
    def helper(xs: list[float]) -> float:
        """Return the sum of xs.

        Contract
            xs: list of floats. Returns their sum; 0.0 for an empty list.
        Invariants
            helper([1.0, 2.0]) == 3.0
        Complexity: O(n)
        References: SPEC_A2 §0.1; D-24
        """
        return sum(xs, 0.0)


    class Box:
        def size(self) -> int:
            """Number of items.

            Contract
                Returns an int >= 0.
            Invariants
                An empty box has size 0.
            References: D-24
            """
            return 0
'''


def test_valid_student_docstring_passes(tmp_path):
    assert run_checker(tmp_path, VALID_STUDENT) == []


def test_valid_non_student_docstring_passes(tmp_path):
    assert run_checker(tmp_path, VALID_OTHER) == []


def test_student_mark_above_decorator_is_recognised(tmp_path):
    source = VALID_STUDENT.replace("    def kernel", "    @staticmethod\n    def kernel")
    assert "@staticmethod\n    def kernel" in source
    assert run_checker(tmp_path, source) == []
    (fn,) = collect_functions(textwrap.dedent(source))
    assert fn.is_student


def test_unchanged_a1_function_passes(tmp_path):
    source = '''
        def old(x):
            """Short A1 prose docstring (§6.2)."""
            return x

        class Old:
            def method(self):
                return 1
    '''
    snapshot = {
        "src/mod.py::old": docstring_hash("Short A1 prose docstring (§6.2)."),
        "src/mod.py::Old.method": docstring_hash(None),
    }
    assert run_checker(tmp_path, source, snapshot) == []


def test_private_and_nested_functions_pass(tmp_path):
    source = '''
        def _private(x):
            return x

        class Thing:
            def __init__(self):
                pass

            def _helper(self):
                """prose"""

        def outer():
            """Outer function.

            Contract
                Returns 1.
            Invariants
                outer() == 1
            References: D-24
            """
            def inner():
                return 1

            class Local:
                def method(self):
                    return 1
            return inner()
    '''
    assert run_checker(tmp_path, source) == []


def test_missing_docstring_is_reported(tmp_path):
    violations = run_checker(tmp_path, "def f(x):\n    return x\n")
    assert_reported(violations, "f", "R1", "missing docstring")


def test_missing_invariants_is_reported(tmp_path):
    source = VALID_OTHER.replace(
        "        Invariants\n            helper([1.0, 2.0]) == 3.0\n", "")
    assert "helper([1.0" not in source
    violations = run_checker(tmp_path, source)
    assert_reported(violations, "helper", "R4", "'Invariants'")
    assert not [v for v in violations if "Box.size" in v]


def test_wrong_order_is_reported(tmp_path):
    source = '''
        def f():
            """Summary.

            Invariants
                f() is None
            Contract
                Returns None.
            References: D-24
            """
    '''
    assert_reported(run_checker(tmp_path, source), "f", "R2", "out of order")


def test_pseudocode_heading_is_reported(tmp_path):
    source = VALID_STUDENT.replace(
        "        Hints\n", "        Pseudocode\n            for x in xs: ...\n        Hints\n")
    assert "Pseudocode" in source
    assert_reported(run_checker(tmp_path, source), "kernel", "R5", "Pseudocode")


def test_student_function_without_hints_is_reported(tmp_path):
    source = VALID_STUDENT.replace(
        "        Hints\n            Mind ties and negative values.\n", "")
    assert "Hints" not in source
    violations = run_checker(tmp_path, source)
    assert_reported(violations, "kernel", "R4", "'Hints' (STUDENT")
    assert not [v for v in violations if "'References'" in v]


def test_non_student_function_without_references_is_reported(tmp_path):
    source = VALID_OTHER.replace("        References: SPEC_A2 §0.1; D-24\n", "")
    assert "SPEC_A2 §0.1" not in source
    violations = run_checker(tmp_path, source)
    assert_reported(violations, "helper", "R4", "'References' (non-STUDENT")
    assert not [v for v in violations if "'Hints'" in v]


def test_a1_function_changed_into_prose_is_reported(tmp_path):
    snapshot = {"src/mod.py::old": docstring_hash("Short A1 prose docstring (§6.2).")}
    source = '''
        def old(x):
            """Short A1 prose docstring (§6.2), now with one more sentence."""
            return x
    '''
    violations = run_checker(tmp_path, source, snapshot)
    for section in ("Contract", "Invariants", "References"):
        assert_reported(violations, "old", "R4", f"'{section}'")


@pytest.mark.parametrize("docstring, rule, text", [
    ('""""""', "R1", "empty summary"),
    ('"""Contract\n    Returns 1.\n    Invariants\n    x\n    References: D-24\n    """',
     "R1", "heading"),
    ('"""S.\n\n    Contract\n    Invariants\n    x\n    References: D-24\n    """',
     "R3", "'Contract'"),
    ('"""S.\n\n    Contract\n    a\n    Invariants\n    x\n    References:\n    """',
     "R3", "'References:'"),
    ('"""S.\n\n    Contract\n    a\n    Contract\n    b\n    Invariants\n    x\n'
     '    References: D-24\n    """', "R2", "duplicate heading 'Contract'"),
])
def test_other_form_errors_are_reported(tmp_path, docstring, rule, text):
    source = f"def f():\n    {docstring}\n"
    assert_reported(run_checker(tmp_path, source), "f", rule, text)

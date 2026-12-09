"""AST checker for the docstring form of CLAUDE.md (D-24), used by tests/test_docstrings.py.

The sources are read with ``ast`` only; no module from ``src/`` is imported.

Scope: public functions and methods (the function's own name does not start with "_") at module
level or in a class body (also inside if / try / with blocks there). Functions defined inside a
function, and everything inside them, are not in scope. A function is checked if its key
"<path>::<qualname>" is not in the A1 snapshot, or if the SHA-256 of its cleaned docstring differs
from the snapshot value.

Every violation is a string "<path>::<qualname>: <rule> <detail>", where <rule> is one of:
    R1  docstring missing, or its first line is empty or a heading
    R2  a heading appears twice, or headings are out of order
    R3  a section heading has no content
    R4  a required section is missing (STUDENT: Contract, Invariants, Hints;
        other: Contract, Invariants, References)
    R5  a Pseudocode heading

Command line (used once to build tests/data/a1_docstrings.json):
    python -m tests.docstring_check snapshot <git-ref> > tests/data/a1_docstrings.json
"""
from __future__ import annotations

import ast
import hashlib
import json
import subprocess
import sys
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_PATH = REPO_ROOT / "tests" / "data" / "a1_docstrings.json"

STUDENT_MARK = "# STUDENT:"
ORDER = ("Contract", "Invariants", "Hints", "Complexity", "References")
BLOCK_HEADINGS = ("Contract", "Invariants", "Hints")        # content on the following lines
INLINE_HEADINGS = ("Complexity", "References")              # content after the colon
REQUIRED_STUDENT = ("Contract", "Invariants", "Hints")
REQUIRED_OTHER = ("Contract", "Invariants", "References")

_FuncNode = ast.FunctionDef | ast.AsyncFunctionDef


@dataclass(frozen=True)
class FunctionInfo:
    """One public function or method found in a source file."""
    qualname: str
    docstring: str | None
    is_student: bool


def docstring_hash(docstring: str | None) -> str:
    """SHA-256 (hex) of the cleaned docstring, or of "" if there is none."""
    return hashlib.sha256((docstring or "").encode("utf-8")).hexdigest()


def _is_student(node: _FuncNode, lines: list[str]) -> bool:
    """True if the line directly above the def (or its first decorator) is `# STUDENT:`."""
    first = min([node.lineno] + [d.lineno for d in node.decorator_list])
    if first < 2:
        return False
    return lines[first - 2].strip().startswith(STUDENT_MARK)


def _walk(body: list[ast.stmt], prefix: str, lines: list[str]) -> Iterator[FunctionInfo]:
    """Yield the in-scope functions of a module or class body (not of function bodies)."""
    for stmt in body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not stmt.name.startswith("_"):
                yield FunctionInfo(prefix + stmt.name, ast.get_docstring(stmt, clean=True),
                                   _is_student(stmt, lines))
            # nested functions are out of scope: do not descend
        elif isinstance(stmt, ast.ClassDef):
            yield from _walk(stmt.body, prefix + stmt.name + ".", lines)
        else:
            # compound statements at module / class level (if, try, with, for, while, match)
            for field in ("body", "orelse", "finalbody"):
                sub = getattr(stmt, field, None)
                if isinstance(sub, list):
                    yield from _walk(sub, prefix, lines)
            for handler in getattr(stmt, "handlers", []) or []:
                yield from _walk(handler.body, prefix, lines)
            for case in getattr(stmt, "cases", []) or []:
                yield from _walk(case.body, prefix, lines)


def collect_functions(source: str) -> list[FunctionInfo]:
    """Parse source text and return its public, non-nested functions and methods."""
    tree = ast.parse(source)
    return list(_walk(tree.body, "", source.splitlines()))


def check_docstring(docstring: str | None, is_student: bool) -> list[str]:
    """Return the rule violations of one docstring (empty list if it has the D-24 form)."""
    if docstring is None:
        return ["R1 missing docstring"]
    lines = docstring.splitlines()
    problems: list[str] = []

    def heading_of(line: str) -> str | None:
        s = line.strip()
        if s in BLOCK_HEADINGS or s == "Pseudocode":
            return s
        for name in INLINE_HEADINGS:
            if s.startswith(name + ":"):
                return name
        return None

    if not lines or not lines[0].strip():
        problems.append("R1 empty summary line")
    elif heading_of(lines[0]) is not None:
        problems.append("R1 first line is a heading, not a summary")

    # (heading, line index)
    found = [(h, i) for i, line in enumerate(lines) if (h := heading_of(line)) is not None]
    names = [h for h, _ in found]

    if "Pseudocode" in names:
        problems.append("R5 Pseudocode heading is not allowed")

    for name in dict.fromkeys(names):
        if names.count(name) > 1:
            problems.append(f"R2 duplicate heading '{name}'")

    ordered = [h for h in dict.fromkeys(names) if h in ORDER]
    if ordered != sorted(ordered, key=ORDER.index):
        problems.append("R2 headings out of order: " + ", ".join(ordered)
                        + " (expected order " + ", ".join(ORDER) + ")")

    for k, (name, i) in enumerate(found):
        if name in BLOCK_HEADINGS:
            end = found[k + 1][1] if k + 1 < len(found) else len(lines)
            if not any(line.strip() for line in lines[i + 1:end]):
                problems.append(f"R3 empty section '{name}'")
        elif name in INLINE_HEADINGS:
            if not lines[i].strip()[len(name) + 1:].strip():
                problems.append(f"R3 no text after '{name}:'")

    required = REQUIRED_STUDENT if is_student else REQUIRED_OTHER
    kind = "STUDENT" if is_student else "non-STUDENT"
    for name in required:
        if name not in names:
            problems.append(f"R4 missing section '{name}' ({kind} function)")
    return problems


def check_source(source: str, rel_path: str, snapshot: Mapping[str, str]) -> list[str]:
    """Check every in-scope function of one source text; rel_path is relative to the repo root."""
    out: list[str] = []
    for fn in collect_functions(source):
        key = f"{rel_path}::{fn.qualname}"
        if snapshot.get(key) == docstring_hash(fn.docstring):
            continue                                     # unchanged A1 function
        out.extend(f"{key}: {p}" for p in check_docstring(fn.docstring, fn.is_student))
    return out


def check_tree(src_dir: Path, root: Path, snapshot: Mapping[str, str]) -> list[str]:
    """Check every .py file under src_dir; paths in the report are relative to root."""
    out: list[str] = []
    for path in sorted(src_dir.rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        out.extend(check_source(path.read_text(encoding="utf-8"), rel, snapshot))
    return out


def load_snapshot(path: Path = SNAPSHOT_PATH) -> dict[str, str]:
    """Read the A1 snapshot: "<path>::<qualname>" -> SHA-256 of the docstring."""
    return json.loads(path.read_text(encoding="utf-8"))


def build_snapshot(ref: str, root: Path = REPO_ROOT) -> dict[str, str]:
    """Snapshot of every public function and method under src/ at a git ref (via git show)."""
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True,
                              text=True, encoding="utf-8").stdout

    snapshot: dict[str, str] = {}
    for rel in sorted(git("ls-tree", "-r", "--name-only", ref, "--", "src").splitlines()):
        if not rel.endswith(".py"):
            continue
        for fn in collect_functions(git("show", f"{ref}:{rel}")):
            key = f"{rel}::{fn.qualname}"
            if key in snapshot:
                raise ValueError(f"duplicate key in snapshot: {key}")
            snapshot[key] = docstring_hash(fn.docstring)
    return snapshot


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] != "snapshot":
        print("usage: python -m tests.docstring_check snapshot <git-ref>", file=sys.stderr)
        return 2
    json.dump(build_snapshot(argv[1]), sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

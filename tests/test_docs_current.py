"""Enforcement floor for kage's release ritual (.claude/skills/release-ritual).

The skill supplies the judgment (what a CHANGELOG entry should say, which cycles
earn a surface bullet); these tests supply the floor -- they fail the build when a
release leaves README.md or CLAUDE.md behind, regardless of who caused the drift.
Written because Cycles 56, 57 and 58 each shipped with the version header and test
counts left stale, which is invisible until someone reads the docs and is misled.

ponytail: test totals are counted by AST (`def test_*`), which equals pytest's own
collected count only while the suite has zero `@pytest.mark.parametrize` -- NOT
true today (found during Cycle 63: `tests/test_screen.py` has a 4-case
parametrize on one `def`, so AST counts 1498 while pytest collects 1501 -- a
stable +3 gap, unrelated to Cycle 63 itself). The docs deliberately track the
AST count, not pytest's, so this gap is expected and does not need closing on
its own; it is recorded here only because the stale "no parametrize anywhere"
claim was itself confusing during that cycle's planning. Upgrade path if the
AST count ever needs to match pytest's collected count exactly: shell out to
`pytest --collect-only -q` and parse its count instead, at the cost of a
subprocess per run.
"""
import ast
import re
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
README = REPO / "README.md"
CLAUDE_MD = REPO / "CLAUDE.md"


def _declared_version() -> str:
    with (REPO / "pyproject.toml").open("rb") as f:
        return tomllib.load(f)["project"]["version"]


def _test_totals() -> tuple[int, int]:
    files = sorted((REPO / "tests").glob("test_*.py"))
    total = 0
    for path in files:
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                total += 1
    return total, len(files)


def test_version_files_agree():
    init_text = (REPO / "src" / "kage" / "__init__.py").read_text()
    match = re.search(r'__version__\s*=\s*"([^"]+)"', init_text)
    assert match, "no __version__ found in src/kage/__init__.py"
    assert match.group(1) == _declared_version(), (
        "src/kage/__init__.py and pyproject.toml disagree on the version -- "
        "a half-finished bump; see .claude/skills/release-ritual step 1"
    )


def test_readme_states_current_version():
    match = re.search(r"^## Current state — v(\S+)", README.read_text(), re.MULTILINE)
    assert match, "README.md has no '## Current state — vX.Y.Z' header"
    assert match.group(1) == _declared_version(), (
        f"README.md says v{match.group(1)} but pyproject.toml says "
        f"v{_declared_version()} -- see .claude/skills/release-ritual step 3a"
    )


def test_claude_md_header_states_current_version():
    header = "\n".join(CLAUDE_MD.read_text().splitlines()[:10])
    match = re.search(r"Last updated:\s*\S+\s*\(through Cycle [^—]+—\s*v(\S+)", header)
    assert match, "CLAUDE.md's '*Last updated:*' header has no '(through Cycle N — vX.Y.Z' clause"
    assert match.group(1) == _declared_version(), (
        f"CLAUDE.md's '*Last updated:*' header says v{match.group(1)} but pyproject.toml "
        f"says v{_declared_version()} -- it is the first thing a fresh session reads, so a "
        "stale version there actively misleads; see .claude/skills/release-ritual step 4"
    )


def test_claude_md_implemented_surface_states_current_version():
    match = re.search(r"Current implemented surface \(through Cycle [^,]+, v(\S+?)\)", CLAUDE_MD.read_text())
    assert match, "CLAUDE.md has no 'Current implemented surface (through Cycle N, vX.Y.Z)' line"
    assert match.group(1) == _declared_version(), (
        f"CLAUDE.md's implemented-surface line says v{match.group(1)} but pyproject.toml "
        f"says v{_declared_version()} -- see .claude/skills/release-ritual step 4"
    )


def test_readme_test_totals_match_reality():
    total, files = _test_totals()
    match = re.search(r"\((\d+) tests total across (\d+) test files\)", README.read_text())
    assert match, "README.md has no '(N tests total across M test files)' line"
    assert (int(match.group(1)), int(match.group(2))) == (total, files), (
        f"README.md claims {match.group(1)} tests across {match.group(2)} files; "
        f"reality is {total} across {files} -- see .claude/skills/release-ritual step 3d"
    )


def test_claude_md_test_totals_match_reality():
    total, files = _test_totals()
    match = re.search(r"(\d+) tests across (\d+) test files", CLAUDE_MD.read_text())
    assert match, "CLAUDE.md has no 'N tests across M test files' line"
    assert (int(match.group(1)), int(match.group(2))) == (total, files), (
        f"CLAUDE.md claims {match.group(1)} tests across {match.group(2)} files; "
        f"reality is {total} across {files} -- see .claude/skills/release-ritual step 4"
    )


def test_every_test_file_appears_in_readme():
    readme_text = README.read_text()
    missing = [p.name for p in sorted((REPO / "tests").glob("test_*.py")) if p.name not in readme_text]
    assert not missing, (
        f"test files exist but are absent from README.md's repo tree: {missing} -- "
        "see .claude/skills/release-ritual step 3e"
    )

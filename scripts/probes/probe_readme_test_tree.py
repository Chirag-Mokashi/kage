#!/usr/bin/env python3
"""Does README.md's per-file test tree still match reality?

WHICH METRIC, AND WHY IT MATTERS
--------------------------------
README.md deliberately uses TWO different counts, and conflating them is the trap this
probe exists to stop:

  * the TOTAL line ("N tests total across M test files") is a static AST count of
    `def test_*`.  tests/test_docs_current.py enforces that one, deliberately, because
    counting by AST is cheap and does not require running pytest.
  * the PER-FILE TREE ("|-- test_x.py   N tests") is pytest's COLLECTED count, which is
    parametrize-expanded and therefore larger for any parametrized file.

Measured 2026-11-17: 15 of 59 files have ast != collected (test_franky_seal.py is 23 vs
55).  So a checker that asserts the tree against AST counts reports 15 false failures.
docs/backlog.md proposed exactly that fix; it is wrong, and this probe is the correction.

WHY THIS IS A PROBE AND NOT A TEST
----------------------------------
Getting collected counts means running `pytest --collect-only`, i.e. running pytest from
inside pytest.  That is why the per-file numbers were never enforced and quietly rotted.
This runs from the release ritual instead, where paying a few seconds is fine.

USAGE
    uv run python scripts/probes/probe_readme_test_tree.py            # human table
    uv run python scripts/probes/probe_readme_test_tree.py --json     # structured
Exit code 0 = tree matches, 1 = drift found, 2 = the probe itself could not run.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
# matches a tree line such as:  |-- test_scout.py   101 tests - fetch layer, ...
CLAIM_RE = re.compile(r"(test_\w+\.py)\s+(\d+)\s+tests?")


def claimed_counts() -> dict[str, int]:
    """ARRANGE: what README says."""
    text = README.read_text()
    out: dict[str, int] = {}
    for m in CLAIM_RE.finditer(text):
        name, n = m.group(1), int(m.group(2))
        if name in out and out[name] != n:
            raise SystemExit(f"README names {name} twice with different counts: {out[name]} and {n}")
        out[name] = n
    return out


def collected_counts() -> dict[str, int]:
    """ARRANGE: what pytest actually collects. Ground truth."""
    proc = subprocess.run(
        ["uv", "run", "pytest", "--collect-only", "-q"],
        cwd=ROOT, capture_output=True, text=True, timeout=900,
    )
    out: dict[str, int] = {}
    for line in proc.stdout.splitlines():
        if "::" not in line:
            continue
        path = line.split("::", 1)[0].strip()
        if not path.startswith("tests/"):
            continue
        out[path[len("tests/"):]] = out.get(path[len("tests/"):], 0) + 1
    if not out:
        raise SystemExit(
            "probe could not collect any tests -- the instrument is broken, not the tree.\n"
            f"pytest rc={proc.returncode}\n{proc.stdout[-600:]}\n{proc.stderr[-600:]}"
        )
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    try:
        claimed = claimed_counts()
        collected = collected_counts()
    except SystemExit as exc:                      # instrument failure, NOT a tree failure
        print(json.dumps({"error": str(exc)}) if args.json else f"ERROR: {exc}", file=sys.stderr)
        return 2

    on_disk = {p.name for p in (ROOT / "tests").glob("test_*.py")}

    # ACT
    mismatched = sorted(
        (f, claimed[f], collected.get(f))
        for f in claimed if collected.get(f) != claimed[f]
    )
    missing_from_readme = sorted(on_disk - set(claimed))
    absent_on_disk = sorted(set(claimed) - on_disk)

    result = {
        "files_claimed": len(claimed),
        "files_collected": len(collected),
        "mismatched": [{"file": f, "readme": c, "collected": r} for f, c, r in mismatched],
        "missing_from_readme": missing_from_readme,
        "in_readme_but_not_on_disk": absent_on_disk,
        "readme_sum": sum(claimed.values()),
        "collected_sum": sum(collected.values()),
        "metric": "per-file tree = pytest COLLECTED counts (the total line is AST -- different metric)",
    }

    # ASSERT
    ok = not (mismatched or missing_from_readme or absent_on_disk)
    if args.json:
        print(json.dumps({**result, "ok": ok}, indent=2))
    else:
        print(f"README per-file tree: {len(claimed)} files claimed, "
              f"{len(collected)} collected, {len(mismatched)} mismatched")
        for f, c, r in mismatched:
            print(f"  DRIFT  {f:<34} README={c:<5} collected={r}")
        for f in missing_from_readme:
            print(f"  ABSENT {f:<34} on disk but not named in README's tree")
        for f in absent_on_disk:
            print(f"  STALE  {f:<34} named in README but no such test file")
        print("  sums: README=%d collected=%d" % (result["readme_sum"], result["collected_sum"]))
        print("  OK" if ok else "  DRIFT FOUND -- update README's tree to the collected counts")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

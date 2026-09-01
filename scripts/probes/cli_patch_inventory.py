#!/usr/bin/env python3
"""Cycle 38 Phase 0 (B7.3 step 4): a fresh, computed per-symbol test-patch
inventory for the cli.py split -- never a hand-typed count copy/pasted from a
prior doc revision.

docs/cycle-38-codebase-refactor.md's own history is the reason this exists:
its `cli._search` monkeypatch count was wrong THREE times in a row (v2 said
28, v3.1 corrected to 99, v4 corrected again to 104) because each correction
was still a manual grep read by a human/model rather than a script anyone can
just re-run. Re-run this before executing ANY B7.4 step -- it regenerates the
table from the actual tree, not from whatever number this doc last happened
to state.

Usage: uv run python scripts/probes/cli_patch_inventory.py [symbol ...]
  no args     -> full report: total cli.X refs + monkeypatch(cli, "X"/'X')
                 counts, per test file, for every symbol B7.4 plans to move
  symbol(s)   -> report restricted to just those symbols (fast, targeted)
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TESTS_DIR = REPO / "tests"

# The symbols B7.4's step table plans to move or has already reclassified as
# a shim. Kept here as the default report scope; pass symbols on argv to
# check something not on this list.
DEFAULT_SYMBOLS = [
    "app", "KAGE_HOME", "CONFIG_PATH", "_connect", "_config", "_post_json",
    "_read_body", "_read_section", "_new_id", "_rrf_fuse", "_allowed_note_ids",
    "_search_fts", "_search_vec", "_search", "_embed", "_call_cloud_chat",
    "_ollama_chat_payload", "_answer", "_triage_simple",
    "_migrate_identity_axis", "_repair_identity_tags", "_reindex_force",
    "_reindex_pending", "_reindex_run", "_save",
]

_REF_RE_TMPL = r"cli\.{sym}\b"
_MP_DQ_RE_TMPL = r"""monkeypatch\.setattr\(cli,\s*"{sym}\""""
_MP_SQ_RE_TMPL = r"""monkeypatch\.setattr\(cli,\s*'{sym}'"""


def _count_in_file(pattern: re.Pattern, path: Path) -> int:
    return len(pattern.findall(path.read_text(errors="ignore")))


def report(symbols: list[str]) -> None:
    test_files = sorted(TESTS_DIR.glob("test_*.py")) + sorted(TESTS_DIR.glob("eval_*.py"))
    for sym in symbols:
        ref_re = re.compile(_REF_RE_TMPL.format(sym=re.escape(sym)))
        mp_dq_re = re.compile(_MP_DQ_RE_TMPL.format(sym=re.escape(sym)))
        mp_sq_re = re.compile(_MP_SQ_RE_TMPL.format(sym=re.escape(sym)))

        total_refs = 0
        total_mp = 0
        per_file: list[tuple[str, int, int]] = []
        for f in test_files:
            refs = _count_in_file(ref_re, f)
            mp = _count_in_file(mp_dq_re, f) + _count_in_file(mp_sq_re, f)
            if refs or mp:
                per_file.append((f.name, refs, mp))
                total_refs += refs
                total_mp += mp

        print(f"cli.{sym}: {total_refs} total references, {total_mp} monkeypatch.setattr sites")
        for name, refs, mp in sorted(per_file, key=lambda x: -x[1]):
            print(f"    {name:32s} refs={refs:4d}  monkeypatch={mp:4d}")
        print()


if __name__ == "__main__":
    symbols = sys.argv[1:] or DEFAULT_SYMBOLS
    report(symbols)

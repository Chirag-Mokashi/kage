#!/usr/bin/env python3
"""backlog.md A3: `kage import` has no dedup on `source` (cli.py:744 as of
2026-08-04, flagged as needing re-verification -- stats were already stale
when the triage doc was written).

ponytail: throwaway diagnostic, zero LLM cost -- pure grep. This probe only
locates the function and any nearby dedup-related code; it cannot judge
whether the dedup logic is adequate -- that needs a human read.
"""
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent

if __name__ == "__main__":
    text = (REPO / "src/kage/cli.py").read_text()
    lines = text.splitlines()
    import_fn_line = next((i + 1 for i, l in enumerate(lines) if re.match(r"def import_\b", l)), None)
    dedup_mentions = [i + 1 for i, l in enumerate(lines) if "dedup" in l.lower()]
    print(json.dumps(
        {"import_fn_line": import_fn_line, "dedup_mentions_anywhere_in_file": dedup_mentions},
        indent=2,
    ))

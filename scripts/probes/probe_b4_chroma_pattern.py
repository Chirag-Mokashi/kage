#!/usr/bin/env python3
"""backlog.md B4: kage serve's 502s -- ChromaDB's SharedSystemClient caches
its System per-directory at process level, never re-reads disk after an
out-of-process write.

ponytail: grep only, NOT a live-server repro -- confirms whether any
mitigation code has been added since the diagnosis (2026-08-05), doesn't
by itself confirm the bug still reproduces. A real repro needs a running
`kage serve` plus an out-of-process write (remember/forget/reindex).
"""
import json
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent

if __name__ == "__main__":
    store_path = REPO / "src/kage/store.py"
    text = store_path.read_text() if store_path.exists() else ""
    hits = [i + 1 for i, l in enumerate(text.splitlines()) if "SharedSystemClient" in l or "clear_system_cache" in l]
    print(json.dumps(
        {"note": "grep only, not a live-server repro", "shared_system_client_refs": hits},
        indent=2,
    ))

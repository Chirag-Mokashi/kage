# scripts/probes/

Zero-LLM-cost diagnostic probes for re-verifying stale items in `docs/backlog.md`.
Deliberately **not** under `tests/` — `tests/test_docs_current.py` enforces that every
`tests/test_*.py` file appears in README.md's tree, which is the right rule for shipped
regression tests but wrong friction for throwaway diagnostic scripts.

**One file per backlog item**, each standalone and independently runnable — so a
specific one can be targeted and run on its own, without touching the others.

| File | Backlog item |
|---|---|
| `probe_reply_keyword.py` | `'reply'` gmail arm-trigger keyword collision |
| `probe_limit_zero_crash.py` | `kage ask --limit 0` unhandled TypeError |
| `probe_a3_dedup.py` | A3 — `kage import` dedup-on-`source` |
| `probe_websearch_status.py` | `kage websearch status` false-positive `reachable: yes` |
| `probe_fence_bug.py` | renderMarkdown language-tagged fence (` ```js `) swallowing content |
| `probe_b4_chroma_pattern.py` | B4 — ChromaDB `SharedSystemClient` staleness (grep-only, not a live repro) |

Each is deterministic (grep / subprocess / node) — no model call, no token cost, safe to
run as often as you want. A backlog item that genuinely needs model judgment to
re-verify (not just "does this code pattern still exist") is out of scope for this
folder by design — route those through local Qwen3 or a non-Claude cloud provider instead.

## Run one

```bash
uv run python scripts/probes/probe_<name>.py
```

Prints JSON to stdout. A result of `{"error": ...}` means the probe itself broke (wrong
line number, missing binary), not that the bug is fixed — read the error before trusting
a clean result next to it.

## Convention

Target one at a time from cockpit's Agent mode (or any future session) with, e.g.:

> Run `uv run python scripts/probes/probe_fence_bug.py` and report the result.

New backlog item needing a repeatable re-check → one new `probe_<name>.py` file here,
following the same shape (docstring naming the backlog item + why the check can't fully
settle it, a `REPO` path, one `if __name__ == "__main__":` block printing JSON).

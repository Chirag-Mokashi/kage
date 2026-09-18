#!/usr/bin/env python3
"""
Markdown construct frequency across kage's REAL assistant-answer corpus.

Purpose: Cycle 55's pitch justified skipping tables and checkboxes with the
claim "0 of 81 sampled real answers used either." Live testing on 2026-08-11
immediately produced a table (a user asked for one and got a wall of raw
pipes), which contradicts that claim's implied conclusion. Per kage's
`skeptical` operating value, a claim that contradicts new real evidence gets
re-measured rather than re-asserted -- and a scope decision resting on it
should rest on current numbers.

This measures, over every real assistant turn kage has stored:
  - which markdown constructs actually appear, and how often
  - specifically: language-tagged vs bare fences, tables, blockquotes,
    horizontal rules, checkboxes, nested lists, strikethrough
  - what fraction of answers contain at least one construct the CURRENT
    renderer handles incorrectly

Corpus: session_turns (role='assistant') + Scout digests on disk, which are
model-written markdown rendered elsewhere in the cockpit.

Usage: uv run python scripts/markdown_corpus_frequency.py
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

KAGE_HOME = Path.home() / ".kage"
DB = KAGE_HOME / "indexes" / "kage.db"

# Constructs, and whether the CURRENT shipped renderer handles them correctly.
# "broken" reflects behaviour confirmed by live test runs on 2026-08-11, not a guess.
CONSTRUCTS = {
    "fence_tagged": (re.compile(r"^```[a-zA-Z0-9_+-]+\s*$", re.MULTILINE), True, "language-tagged fence (```python)"),
    "fence_bare": (re.compile(r"^```\s*$", re.MULTILINE), False, "bare fence (```)"),
    "table_row": (re.compile(r"^\s*\|.+\|.*$", re.MULTILINE), True, "table row (| a | b |)"),
    "blockquote": (re.compile(r"^\s*> ", re.MULTILINE), True, "blockquote (>)"),
    "hr": (re.compile(r"^\s*(---|\*\*\*|___)\s*$", re.MULTILINE), True, "horizontal rule (---)"),
    "checkbox": (re.compile(r"^\s*[-*+] \[[ xX]\]", re.MULTILINE), True, "task list checkbox (- [ ])"),
    "nested_list": (re.compile(r"^(?:\s{2,}|\t)[-*+] ", re.MULTILINE), True, "indented / nested list item"),
    "strikethrough": (re.compile(r"~~[^~]+~~"), True, "strikethrough (~~x~~)"),
    "heading": (re.compile(r"^#{1,6} ", re.MULTILINE), False, "heading (#)"),
    "bold": (re.compile(r"\*\*[^*\n]+\*\*"), False, "bold (**)"),
    "inline_code_underscore": (re.compile(r"`[^`\n]*_[^`\n]*`"), True, "inline code containing _ (snake_case)"),
    "prose_snake_case": (re.compile(r"(?<![`\w])[a-z]+_[a-z_]+(?![`\w])"), True, "bare snake_case in prose"),
    "link": (re.compile(r"\[[^\]]+\]\(https?://[^)]+\)"), False, "markdown link"),
    "setext_heading": (re.compile(r"^[^\n]+\n(=|-){3,}\s*$", re.MULTILINE), True, "setext heading (underline style)"),
}


def collect_answers() -> list[tuple[str, str]]:
    """Return (source, text) for every real model-written markdown answer."""
    out: list[tuple[str, str]] = []

    if DB.exists():
        conn = sqlite3.connect(str(DB))
        try:
            rows = conn.execute(
                "SELECT content FROM session_turns WHERE role='assistant' AND deleted=0"
            ).fetchall()
            out.extend(("session_turn", r[0]) for r in rows if r[0])
        finally:
            conn.close()

    # Scout digests: model-written markdown, surfaced in the cockpit's Scout drawer.
    scout_dir = KAGE_HOME / "scout"
    if scout_dir.exists():
        for f in sorted(scout_dir.glob("*.md")):
            try:
                out.append(("scout_digest", f.read_text()))
            except Exception:
                pass

    # Monitor digests: same -- model-written markdown shown in the cockpit.
    monitor_dir = KAGE_HOME / "monitor"
    if monitor_dir.exists():
        for f in sorted(monitor_dir.glob("*.md")):
            try:
                out.append(("monitor_digest", f.read_text()))
            except Exception:
                pass

    return out


def main() -> None:
    answers = collect_answers()
    by_source: dict[str, int] = {}
    for src, _ in answers:
        by_source[src] = by_source.get(src, 0) + 1

    print(f"corpus: {len(answers)} model-written markdown documents")
    for src, n in sorted(by_source.items()):
        print(f"  {src}: {n}")
    print()

    counts = {k: 0 for k in CONSTRUCTS}
    for _, text in answers:
        for key, (pat, _broken, _label) in CONSTRUCTS.items():
            if pat.search(text):
                counts[key] += 1

    total = len(answers) or 1
    print(f"{'construct':<40} {'docs':>6} {'%':>7}  renderer")
    print("-" * 72)
    for key, (_pat, broken, label) in sorted(CONSTRUCTS.items(), key=lambda kv: -counts[kv[0]]):
        n = counts[key]
        status = "BROKEN" if broken else "ok"
        print(f"{label:<40} {n:>6} {100*n/total:>6.1f}%  {status}")

    # How many answers contain at least one construct the current renderer breaks?
    broken_keys = [k for k, (_p, b, _l) in CONSTRUCTS.items() if b]
    affected = 0
    for _, text in answers:
        if any(CONSTRUCTS[k][0].search(text) for k in broken_keys):
            affected += 1
    print()
    print(f"answers containing >=1 construct the CURRENT renderer gets wrong: "
          f"{affected}/{len(answers)} ({100*affected/total:.1f}%)")

    # Fence-tag breakdown -- the single dominant bug.
    tagged = sum(1 for _, t in answers if CONSTRUCTS["fence_tagged"][0].search(t))
    bare = sum(1 for _, t in answers if CONSTRUCTS["fence_bare"][0].search(t))
    any_fence = sum(
        1 for _, t in answers
        if CONSTRUCTS["fence_tagged"][0].search(t) or CONSTRUCTS["fence_bare"][0].search(t)
    )
    print()
    print("fence breakdown (the dominant bug):")
    print(f"  answers with any fence:            {any_fence}")
    print(f"  answers with a LANGUAGE-TAGGED fence: {tagged}  <- currently broken")
    print(f"  answers with a bare fence:            {bare}")
    if any_fence:
        print(f"  => {100*tagged/any_fence:.0f}% of fenced answers hit the bug")


if __name__ == "__main__":
    main()

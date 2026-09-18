#!/usr/bin/env python3
"""
kage cockpit renderMarkdown live-test battery v3 (2026-08-11).

v1 found the construct-level bugs (node-extracted renderer). v2 confirmed them
in a real browser across chat / multi-turn / agent-mode plus live adversarial
input. v3 covers the angles neither reached, chosen because each can CHANGE a
pitch decision rather than just add another failing case:

A. VISUAL / CSS -- every prior check compared HTML strings. A string can be
   perfectly correct and still render badly (unstyled element, code block
   overflowing its column, heading indistinguishable from body text). This
   renders real markdown into the real `.answer` container in the real page
   and screenshots it, and separately measures whether any element overflows
   its container horizontally. Directly decides whether the pitch needs a CSS
   slice alongside the renderer slice.

B. EDGE CONSTRUCTS -- deliberately nasty inputs a model can plausibly emit:
   4-backtick fences, a fence containing backticks, ``` with trailing spaces,
   ***bold-italic***, underscores inside URLs, CJK/emoji/RTL text, links with
   nested brackets, an HTML-looking string inside inline code. Establishes
   where the fix boundary should sit.

C. PERFORMANCE -- renderMarkdown is regex-heavy and runs per segment. A long
   answer (the Scout digests are ~23K chars) should not jank the UI. Measures
   real in-browser render time so the pitch can state a bound instead of
   hoping.

D. OTHER COCKPIT SURFACES -- chat and agent-mode call renderMarkdown, but
   Scout digests and Monitor digests are ALSO model-written markdown shown in
   the cockpit. If those surfaces use textContent/escapeHtml, they have the
   same class of problem and belong in the scope discussion (or in an
   explicit out-of-scope note).

Usage:  uv run python scripts/cockpit_markdown_live_test_v3.py
Output: docs/cockpit-markdown-test-results-v3-<timestamp>.md
        docs/cockpit-markdown-visual-<timestamp>.png
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

KAGE_HOME = Path.home() / ".kage"
BASE = "http://localhost:11435"
REPO = Path(__file__).resolve().parent.parent
STAMP = datetime.now().strftime("%Y%m%d-%H%M%S")
RESULTS = REPO / "docs" / f"cockpit-markdown-test-results-v3-{STAMP}.md"
SHOT = REPO / "docs" / f"cockpit-markdown-visual-{STAMP}.png"

# A rich but entirely realistic answer -- every construct here was observed in
# the real corpus measurement (scripts/markdown_corpus_frequency.py).
VISUAL_SAMPLE = """## Architecture Overview

kage routes through **three layers**, each with a distinct job.

1. **Broker layer** handles routing and the privacy gate.
   - Masks PII before any cloud dispatch.
   - Records every decision in `~/.kage/audit.jsonl`.
2. **Arm layer** talks to the outside world.

Here is the masking helper:

```python
def mask_pii(text, patterns):
    \"\"\"Replace PII with typed placeholders.\"\"\"
    for name, pat in patterns.items():
        text = re.sub(pat, f"[{name}]", text)
    return text
```

---

> Note: the gate is structural, not optional.

| Aspect | Local | Cloud |
|---|---|---|
| Latency | fast | slower |
| Privacy | full | masked |

See the [kage repo](https://github.com/Chirag-Mokashi/kage) for details.
"""

EDGE_CASES = [
    ("4-backtick fence", "````\ncode with ``` inside\n````"),
    ("fence with trailing spaces", "```   \ncode here\n```   "),
    ("fence tagged with trailing space", "```python \nx = 1\n```"),
    ("triple-asterisk bold-italic", "this is ***both bold and italic*** here"),
    ("underscores inside a URL", "see [docs](https://ex.com/a_b_c/d_e) now"),
    ("inline code containing HTML", "use `<script>alert(1)</script>` carefully"),
    ("CJK + emoji + RTL", "**日本語** and *العربية* and 🎉 emoji **bold**"),
    ("link with nested brackets in text", "[the [inner] link](https://ex.com/x)"),
    ("bold spanning a line break", "**bold start\nbold end** rest"),
    ("empty fence", "```\n```"),
    ("heading with trailing hashes", "## Heading ##"),
    ("list item with only bold", "- **just bold**"),
    ("consecutive underscores (dunder)", "the `__init__.py` and __main__ files"),
    ("asterisk used as multiplication", "compute a * b * c here"),
]

LEAK_PATTERNS = {
    "unconverted bold (**)": re.compile(r"\*\*[^*]+\*\*"),
    "unconverted fence (```)": re.compile(r"```"),
    "mid-identifier italic corruption": re.compile(r"\w<em>\w"),
    "raw script tag (XSS)": re.compile(r"<script", re.IGNORECASE),
}


def main() -> None:
    out = [f"# Cockpit markdown live-test results v3 — {STAMP}\n"]
    out.append(
        "Angles v1/v2 did not reach: real visual/CSS rendering, deliberately nasty edge "
        "constructs, render performance, and whether other cockpit surfaces share the "
        "problem. Everything runs against the real, served cockpit page in real Chromium.\n"
    )

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(BASE + "/")
        page.wait_for_timeout(1200)

        # ---------- A. VISUAL / CSS ----------
        out.append("\n## A. Visual / CSS rendering\n")

        overflow = page.evaluate(
            """
            (md) => {
              const thread = document.getElementById('thread');
              const msg = document.createElement('div');
              msg.className = 'msg kage';
              const ans = document.createElement('div');
              ans.className = 'answer';
              ans.innerHTML = renderMarkdown(md);
              msg.appendChild(ans);
              thread.appendChild(msg);
              msg.scrollIntoView();

              // Which tags did the renderer actually emit, and is any of them unstyled?
              const emitted = {};
              ans.querySelectorAll('*').forEach(el => {
                emitted[el.tagName.toLowerCase()] = (emitted[el.tagName.toLowerCase()] || 0) + 1;
              });

              // Horizontal overflow: any descendant wider than the answer column.
              const answerWidth = ans.clientWidth;
              const overflowing = [];
              ans.querySelectorAll('*').forEach(el => {
                if (el.scrollWidth > answerWidth + 2 && getComputedStyle(el).overflowX !== 'auto') {
                  overflowing.push(el.tagName.toLowerCase() + ' (' + el.scrollWidth + 'px vs ' + answerWidth + 'px)');
                }
              });

              // Does the page body scroll sideways now? (never acceptable)
              const bodyOverflows = document.documentElement.scrollWidth > document.documentElement.clientWidth;

              // Font-size of each block tag, to spot 'renders but looks like body text'.
              const sizes = {};
              ['h3','h4','p','li','code','pre','strong','em'].forEach(t => {
                const el = ans.querySelector(t);
                if (el) sizes[t] = getComputedStyle(el).fontSize + ' / weight ' + getComputedStyle(el).fontWeight;
              });

              return { emitted, overflowing, bodyOverflows, sizes, answerWidth };
            }
            """,
            VISUAL_SAMPLE,
        )

        out.append(f"- answer column width: **{overflow['answerWidth']}px**\n")
        out.append(f"- tags emitted: `{json.dumps(overflow['emitted'])}`\n")
        out.append(f"- page body scrolls horizontally: **{overflow['bodyOverflows']}** (must be False)\n")
        if overflow["overflowing"]:
            out.append(f"- **OVERFLOWING elements (no overflow-x:auto):** {', '.join(overflow['overflowing'])}\n")
        else:
            out.append("- no element overflows its column without a scroll container\n")
        out.append(f"- computed styles: `{json.dumps(overflow['sizes'])}`\n")

        # Which constructs from the sample produced NO corresponding element?
        missing = []
        for tag, why in [
            ("table", "markdown table"),
            ("blockquote", "blockquote"),
            ("hr", "horizontal rule"),
        ]:
            if tag not in overflow["emitted"]:
                missing.append(f"`<{tag}>` ({why})")
        if missing:
            out.append(f"- constructs present in the input that produced **no element at all**: {', '.join(missing)}\n")

        page.screenshot(path=str(SHOT), full_page=False)
        out.append(f"\nScreenshot: `{SHOT.name}`\n")

        # ---------- B. EDGE CONSTRUCTS ----------
        out.append("\n## B. Edge constructs\n")
        edge_results = {}
        for label, raw in EDGE_CASES:
            html = page.evaluate("(raw) => renderMarkdown(raw)", raw)
            leaks = [n for n, pat in LEAK_PATTERNS.items() if pat.search(html)]
            # A live <script> element would be a genuine security failure.
            live_script = page.evaluate(
                "(h) => { const d = document.createElement('div'); d.innerHTML = h; return !!d.querySelector('script'); }",
                html,
            )
            if live_script:
                leaks.append("LIVE <script> ELEMENT")
            edge_results[label] = not leaks
            verdict = "FAIL" if leaks else "ok"
            out.append(f"### {verdict} — {label}\n")
            out.append(f"**input:** `{raw!r}`\n")
            out.append(f"**output:** `{html!r}`\n")
            if leaks:
                out.append(f"**leaked:** {', '.join(leaks)}\n")

        # ---------- C. PERFORMANCE ----------
        out.append("\n## C. Performance\n")
        big = (VISUAL_SAMPLE * 40)  # ~ Scout-digest scale
        perf = page.evaluate(
            """
            (md) => {
              const t0 = performance.now();
              const html = renderMarkdown(md);
              const t1 = performance.now();
              return { ms: t1 - t0, inChars: md.length, outChars: html.length };
            }
            """,
            big,
        )
        out.append(
            f"- rendered **{perf['inChars']:,} chars** (Scout-digest scale) in "
            f"**{perf['ms']:.1f} ms** → {perf['outChars']:,} chars of HTML\n"
        )
        out.append(
            f"- verdict: {'fine, no perf slice needed' if perf['ms'] < 100 else 'SLOW — needs attention'}\n"
        )

        # ---------- D. OTHER COCKPIT SURFACES ----------
        out.append("\n## D. Other cockpit surfaces showing model-written markdown\n")
        cockpit_src = (REPO / "src" / "kage" / "static" / "cockpit.html").read_text()
        surfaces = {
            "chat answer (replaceThinking)": "renderMarkdown(answerText)",
            "agent-mode answer": "renderMarkdown(data.answer",
        }
        for label, needle in surfaces.items():
            out.append(f"- **{label}**: {'uses renderMarkdown' if needle in cockpit_src else 'NOT using renderMarkdown'}\n")

        # Scout / Monitor drawers: do they render markdown or escape it?
        scout_uses = "renderMarkdown" in cockpit_src.split("scoutDrawer")[-1][:3000] if "scoutDrawer" in cockpit_src else None
        for name in ["scout", "monitor", "digest"]:
            hits = [
                m.start() for m in re.finditer(rf"{name}", cockpit_src, re.IGNORECASE)
            ]
            out.append(f"- `{name}` mentioned {len(hits)} times in cockpit.html\n")
        out.append(
            "\nScout and Monitor digests are model-written markdown (confirmed by the corpus "
            "measurement: 8 Scout + 9 Monitor documents). Whether their cockpit drawers render "
            "markdown or escape it determines if they inherit the same defects — see the pitch "
            "for the scope call.\n"
        )

        browser.close()

    edge_pass = sum(1 for v in edge_results.values() if v)
    out.append(f"\n## Summary\n\n- edge constructs: {edge_pass}/{len(edge_results)} clean\n")
    for label, ok in edge_results.items():
        out.append(f"  - {'ok  ' if ok else 'FAIL'} — {label}\n")

    RESULTS.write_text("\n".join(out))
    print(f"Wrote {RESULTS}")
    print(f"Screenshot {SHOT}")
    print(f"edge constructs: {edge_pass}/{len(edge_results)} clean")
    for label, ok in edge_results.items():
        print(f"  {'ok  ' if ok else 'FAIL'} — {label}")


if __name__ == "__main__":
    main()

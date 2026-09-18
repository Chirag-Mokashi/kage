#!/usr/bin/env python3
"""
kage cockpit renderMarkdown live-test battery (2026-08-11).

Triggered by a real user hitting a real bug: asking the cockpit for a mixed,
richly-formatted answer produced a message where the back half rendered as
totally raw markdown (literal ###, **, |, ```python). Root cause found by
reading src/kage/static/cockpit.html directly: the fence detector only
matches a bare ``` line (`line === '\\`\\`\\`'`), not a language-tagged one
like ```python -- extremely common in real LLM output and never covered by
Cycle 55's ~20 hand-written adversarial cases.

This script has two halves:

1. SYNTHETIC -- deterministic markdown constructs (language-tagged fences,
   blockquotes, tables, horizontal rules, mixed-in-one-message combos) piped
   straight through the real, shipped renderMarkdown via node. Exact and
   reproducible, no model variance.

2. LIVE -- a handful of open-ended prompts sent to the real, running
   `kage serve` (real Qwen3 answering for real), because synthetic cases only
   cover constructs someone thought to write down -- the language-tagged
   fence bug was found from real model output, not from imagining a case.
   Raw answers are captured and run through the same real renderMarkdown,
   then heuristically scanned for markdown syntax that leaked through
   unconverted (a stray ```, **, line-leading #, line-leading >, or | table
   row surviving into the rendered HTML is never expected).

Usage:  uv run python scripts/cockpit_markdown_live_test.py
Output: docs/cockpit-markdown-test-results-<timestamp>.md
"""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

KAGE_HOME = Path.home() / ".kage"
BASE = "http://localhost:11435"
REPO = Path(__file__).resolve().parent.parent
COCKPIT = REPO / "src" / "kage" / "static" / "cockpit.html"
STAMP = datetime.now().strftime("%Y%m%d-%H%M%S")
RESULTS = REPO / "docs" / f"cockpit-markdown-test-results-{STAMP}.md"

TOKEN = json.load(open(KAGE_HOME / "config.json"))["serve_token"]


# ---------------------------------------------------------------- transport --

def chat(text: str, timeout: int = 180) -> str:
    body = {"model": "ollama", "messages": [{"role": "user", "content": text}]}
    req = urllib.request.Request(
        BASE + "/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read())
            return data["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        return f"__HTTP_ERROR_{e.code}__: {e.read().decode(errors='replace')}"
    except Exception as e:
        return f"__ERROR__: {type(e).__name__}: {e}"


# ------------------------------------------------------------- extract JS ---

def extract_renderer() -> tuple[str, str]:
    content = COCKPIT.read_text()
    escape_html = re.search(r"function escapeHtml\(s\) \{.*?\n  \}", content, re.DOTALL)
    render_md = re.search(r"// CYCLE55-RENDERER-START\n(.*?)// CYCLE55-RENDERER-END", content, re.DOTALL)
    assert escape_html and render_md, "could not extract renderer from cockpit.html"
    return escape_html.group(0), render_md.group(1)


def render(raw: str, escape_html_js: str, render_md_js: str) -> str:
    """Run the real, shipped renderMarkdown on `raw` via node, return the HTML."""
    script = (
        escape_html_js + "\n" + render_md_js + "\n"
        + "process.stdout.write(renderMarkdown(" + json.dumps(raw) + "));"
    )
    with tempfile.NamedTemporaryFile(mode="w", suffix=".mjs", delete=False) as f:
        f.write(script)
        path = f.name
    try:
        result = subprocess.run(["node", path], capture_output=True, text=True, timeout=30)
    finally:
        Path(path).unlink(missing_ok=True)
    if result.returncode != 0:
        return f"__NODE_ERROR__: {result.stderr}"
    return result.stdout


# ------------------------------------------------------------ leak heuristics --

LEAK_PATTERNS = {
    "unconverted bold (**)": re.compile(r"\*\*[^*]+\*\*"),
    "unconverted italic (*)": re.compile(r"(?<!\*)\*[^*\s][^*]*\*(?!\*)"),
    "unconverted heading (#)": re.compile(r"(^|>)#{1,6} ", re.MULTILINE),
    "unconverted fence (```)": re.compile(r"```"),
    "unconverted blockquote (>)": re.compile(r"(^|>)&gt; ", re.MULTILINE),
    "unconverted table row (|)": re.compile(r"\|.+\|.+\|"),
    "unconverted hr (---)": re.compile(r"(^|>)---(<|$)", re.MULTILINE),
}


def scan_leaks(html: str) -> list[str]:
    return [name for name, pat in LEAK_PATTERNS.items() if pat.search(html)]


# ------------------------------------------------------------------ cases ---

SYNTHETIC = [
    (
        "language-tagged fence (the confirmed bug)",
        "before\n```python\ndef f(x):\n    return x + 1\n```\nafter",
    ),
    (
        "language-tagged fence, js",
        "```js\nconst x = 1;\nconsole.log(x);\n```",
    ),
    (
        "bare fence still works (regression guard)",
        "```\nplain code\n```",
    ),
    (
        "blockquote lines",
        "> line one\n> line two",
    ),
    (
        "markdown table",
        "| a | b |\n|---|---|\n| 1 | 2 |",
    ),
    (
        "horizontal rule",
        "above\n\n---\n\nbelow",
    ),
    (
        "mixed message: heading, fenced python, list, table, blockquote in one",
        "## Section\n\nSome *italic* and **bold** text.\n\n```python\nprint('hi')\n```\n\n- one\n- two\n\n> a quote\n\n| x | y |\n|---|---|\n| 1 | 2 |\n\nFinal line.",
    ),
]


# ---------------------------------------------------------------- runner ----

def main() -> None:
    escape_html_js, render_md_js = extract_renderer()

    out = [f"# Cockpit markdown live-test results — {STAMP}\n"]
    out.append(
        "Two halves: SYNTHETIC (deterministic constructs run through the real, shipped "
        "`renderMarkdown`) and LIVE (real prompts sent to the real running `kage serve` / "
        "Qwen3, raw answers run through the same real `renderMarkdown`). A finding needs a "
        "leak heuristic to actually match the rendered HTML -- not a guess.\n"
    )

    out.append("\n## SYNTHETIC\n")
    synthetic_fail_count = 0
    for label, raw in SYNTHETIC:
        html = render(raw, escape_html_js, render_md_js)
        leaks = scan_leaks(html)
        verdict = "FAIL" if leaks else "PASS"
        if leaks:
            synthetic_fail_count += 1
        out.append(f"### {verdict} — {label}\n")
        out.append(f"**input:**\n```\n{raw}\n```\n")
        out.append(f"**rendered html:**\n```html\n{html}\n```\n")
        if leaks:
            out.append(f"**leaked:** {', '.join(leaks)}\n")

    LIVE_PROMPTS = [
        "Give a mixed, detailed response showing off different formatting styles — "
        "bold, italic, headings, lists, and a short Python code example.",
        "Explain how kage's privacy gate works, and include a short code snippet "
        "demonstrating a masking function in Python.",
        "Give me a comparison of local vs cloud model routing as a markdown table.",
    ]

    out.append("\n## LIVE (real Qwen3 answers)\n")
    live_fail_count = 0
    for i, prompt in enumerate(LIVE_PROMPTS, 1):
        print(f"[live {i}/{len(LIVE_PROMPTS)}] asking kage serve...")
        raw = chat(prompt)
        if raw.startswith("__HTTP_ERROR__") or raw.startswith("__ERROR__"):
            out.append(f"### ERROR — live prompt {i}\n**prompt:** {prompt}\n**error:** {raw}\n")
            continue
        html = render(raw, escape_html_js, render_md_js)
        leaks = scan_leaks(html)
        verdict = "FAIL" if leaks else "PASS"
        if leaks:
            live_fail_count += 1
        out.append(f"### {verdict} — live prompt {i}\n")
        out.append(f"**prompt:** {prompt}\n")
        out.append(f"**raw model answer:**\n```\n{raw}\n```\n")
        out.append(f"**rendered html:**\n```html\n{html}\n```\n")
        if leaks:
            out.append(f"**leaked:** {', '.join(leaks)}\n")

    out.append(f"\n## Summary\n\nsynthetic: {len(SYNTHETIC) - synthetic_fail_count}/{len(SYNTHETIC)} passed\n")
    out.append(f"live: {len(LIVE_PROMPTS) - live_fail_count}/{len(LIVE_PROMPTS)} passed\n")

    RESULTS.write_text("\n".join(out))
    print(f"\nWrote {RESULTS}")
    print(f"synthetic: {len(SYNTHETIC) - synthetic_fail_count}/{len(SYNTHETIC)} passed")
    print(f"live: {len(LIVE_PROMPTS) - live_fail_count}/{len(LIVE_PROMPTS)} passed")


if __name__ == "__main__":
    main()

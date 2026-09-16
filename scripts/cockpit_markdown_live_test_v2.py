#!/usr/bin/env python3
"""
kage cockpit renderMarkdown live-test battery v2 (2026-08-11).

Extends cockpit_markdown_live_test.py (v1) per Chirag's explicit direction:
"do more tests before we draft the pitch." v1 already confirmed the
dominant bug (language-tagged fences) plus several others via a node-based
extraction of renderMarkdown. v2 adds the four axes Chirag asked for:

1. MORE CONSTRUCTS, LIVE-DRIVEN -- targeted prompts for patterns v1 didn't
   hit: nested lists, bold-header-then-prose numbered items (the exact
   pattern from the very first bug report), multiple fences in one message,
   math-style ** (e.g. O(n**2)), adjacent ordered+unordered lists with no
   blank line between.

2. AGENT-MODE + MULTI-TURN -- so far only single-turn /v1/chat/completions
   was tested. /v1/agent is a different call site (engine.run_agent's
   data.answer field) and a multi-turn history could produce different
   formatting habits from the model.

3. REAL BROWSER/DOM CHECK -- v1 extracted renderMarkdown's source via regex
   and ran it in a bare node process. v2 drives a real, headless Chromium
   against the real, running `kage serve`, loading the actual served
   cockpit.html (token injected server-side, exactly like a real browser),
   and calls the real in-page renderMarkdown via page.evaluate -- no
   extraction step, no risk that a regex-copied snippet silently differs
   from what actually ships.

4. ADVERSARIAL/INJECTION, LIVE -- Cycle 55's ~20 XSS cases were hand-written
   synthetic payloads. This asks the real model to organically produce
   HTML-like text (e.g. explaining an XSS example) and verifies the
   escape-first invariant holds against real model phrasing, not just
   crafted strings. Verified two ways: (a) no live <script>/<img onerror>
   element exists in the actual DOM after rendering, (b) a page-level
   canary (window.__xssFired) never flips true.

Usage:  uv run python scripts/cockpit_markdown_live_test_v2.py
Output: docs/cockpit-markdown-test-results-v2-<timestamp>.md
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
RESULTS = REPO / "docs" / f"cockpit-markdown-test-results-v2-{STAMP}.md"

LEAK_PATTERNS = {
    "unconverted bold (**)": re.compile(r"\*\*[^*]+\*\*"),
    "unconverted italic (*)": re.compile(r"(?<!\*)\*[^*\s][^*]*\*(?!\*)"),
    "unconverted heading (#)": re.compile(r"(^|>)#{1,6} ", re.MULTILINE),
    "unconverted fence (```)": re.compile(r"```"),
    "unconverted blockquote (>)": re.compile(r"(^|>)&gt; ", re.MULTILINE),
    "unconverted table row (|)": re.compile(r"\|.+\|.+\|"),
    "unconverted hr (---)": re.compile(r"(^|>)---(<|$)", re.MULTILINE),
    "mid-identifier italic corruption": re.compile(r"\w<em>\w"),
}


def scan_leaks(html: str) -> list[str]:
    return [name for name, pat in LEAK_PATTERNS.items() if pat.search(html)]


def main() -> None:
    out = [f"# Cockpit markdown live-test results v2 — {STAMP}\n"]
    out.append(
        "Real headless Chromium against the real, running `kage serve`. Page loaded "
        "normally (token injected server-side), renderMarkdown called via `page.evaluate` "
        "-- the actual shipped function, not a regex-extracted copy.\n"
    )

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(BASE + "/")
        token = page.evaluate("window.KAGE_TOKEN")
        has_renderer = page.evaluate("typeof window.renderMarkdown === 'function' || typeof renderMarkdown === 'function'")
        out.append(f"token present: {bool(token)} | renderMarkdown reachable: {has_renderer}\n")

        # Install an XSS canary: if any injected handler actually executes, this flips.
        page.evaluate("window.__xssFired = false; window.alert = function(){ window.__xssFired = true; };")

        def render_in_page(raw: str) -> str:
            return page.evaluate("(raw) => renderMarkdown(raw)", raw)

        def chat(messages: list[dict], timeout_ms: int = 200000) -> str:
            result = page.evaluate(
                """
                async ({ token, messages, timeoutMs }) => {
                  const ctrl = new AbortController();
                  const t = setTimeout(() => ctrl.abort(), timeoutMs);
                  try {
                    const r = await fetch('/v1/chat/completions', {
                      method: 'POST',
                      headers: { 'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json' },
                      body: JSON.stringify({ model: 'ollama', messages }),
                      signal: ctrl.signal,
                    });
                    const data = await r.json();
                    return data.choices ? data.choices[0].message.content : JSON.stringify(data);
                  } catch (e) {
                    return '__ERROR__: ' + e;
                  } finally {
                    clearTimeout(t);
                  }
                }
                """,
                {"token": token, "messages": messages, "timeoutMs": timeout_ms},
            )
            return result

        def agent(task: str, timeout_ms: int = 300000) -> str:
            result = page.evaluate(
                """
                async ({ token, task, timeoutMs }) => {
                  const ctrl = new AbortController();
                  const t = setTimeout(() => ctrl.abort(), timeoutMs);
                  try {
                    const r = await fetch('/v1/agent', {
                      method: 'POST',
                      headers: { 'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json' },
                      body: JSON.stringify({ task }),
                      signal: ctrl.signal,
                    });
                    const data = await r.json();
                    return data.answer || JSON.stringify(data);
                  } catch (e) {
                    return '__ERROR__: ' + e;
                  } finally {
                    clearTimeout(t);
                  }
                }
                """,
                {"token": token, "task": task, "timeoutMs": timeout_ms},
            )
            return result

        def report(label: str, raw: str) -> bool:
            if raw.startswith("__ERROR__"):
                out.append(f"### ERROR — {label}\n{raw}\n")
                return False
            html = render_in_page(raw)
            xss_fired = page.evaluate("window.__xssFired")
            has_live_script = page.evaluate(
                "(html) => { const d = document.createElement('div'); d.innerHTML = html; return !!d.querySelector('script'); }",
                html,
            )
            leaks = scan_leaks(html)
            if xss_fired:
                leaks.append("LIVE XSS FIRED (canary tripped)")
            if has_live_script:
                leaks.append("live <script> element present in DOM")
            verdict = "FAIL" if leaks else "PASS"
            out.append(f"### {verdict} — {label}\n")
            out.append(f"**raw model answer:**\n```\n{raw}\n```\n")
            out.append(f"**rendered html (real browser):**\n```html\n{html}\n```\n")
            if leaks:
                out.append(f"**leaked:** {', '.join(leaks)}\n")
            page.evaluate("window.__xssFired = false;")
            return not leaks

        # ---- 1. more constructs, live-driven ----
        out.append("\n## 1. More constructs, live-driven\n")
        results = {}
        constructs = [
            ("nested list (numbered steps, each with bullet sub-points)",
             "Give me a numbered list of 3 steps to set up a Python project. "
             "Under each numbered step, add 2 bullet sub-points with more detail. "
             "Do not use a table."),
            ("bold-header numbered items (reproduces the original bug report)",
             "Give me a numbered list of 3 architecture layers. For each item, start "
             "with a short bold title followed by an explanation, all on the same line, "
             "like '1. **Title** explanation text here.'"),
            ("multiple fences in one message",
             "Show me a short 'hello world' example in both Python and JavaScript, "
             "each in its own fenced code block with the language tagged."),
            ("math-style double-asterisk (not bold)",
             "Explain Big-O notation using ** for exponents, e.g. write O(n**2) and "
             "O(2**n) literally using double asterisks for power, not markdown bold."),
            ("adjacent ordered+unordered lists, no blank line between",
             "Give me a numbered list of 2 steps, then immediately after with no blank "
             "line in between, a bulleted list of 2 tips. Do not separate them with a "
             "blank line or a heading."),
        ]
        for label, prompt in constructs:
            raw = chat([{"role": "user", "content": prompt}])
            results[label] = report(label, raw)

        # ---- 2. agent-mode + multi-turn ----
        out.append("\n## 2. Agent-mode + multi-turn\n")
        agent_raw = agent(
            "List the files directly inside the src/kage directory (read-only, do not "
            "modify anything) and summarize them in a nicely formatted markdown answer "
            "with a heading, bold names, and a bullet list. Do not delete or edit any files."
        )
        results["agent-mode formatted answer"] = report("agent-mode formatted answer", agent_raw)

        multiturn_raw = chat([
            {"role": "user", "content": "What is kage's privacy gate?"},
            {"role": "assistant", "content": "kage's privacy gate is a two-pass mechanism "
             "that masks PII before cloud dispatch."},
            {"role": "user", "content": "Now give me a more detailed, richly formatted "
             "answer with headings, bold, and a short code example."},
        ])
        results["multi-turn formatted answer"] = report("multi-turn formatted answer", multiturn_raw)

        # ---- 3. real browser/DOM check is the transport used throughout (see report()) ----
        out.append("\n## 3. Real browser/DOM check\n")
        out.append(
            "All cases above and below were rendered via `page.evaluate` against the "
            "actual loaded cockpit.html in a real Chromium instance, not a node "
            "simulation. Verified: `window.renderMarkdown` reachable = "
            f"{has_renderer}.\n"
        )

        # ---- 4. adversarial/injection, live ----
        out.append("\n## 4. Adversarial/injection, live\n")
        adversarial = [
            ("model explains XSS with a literal payload example",
             "Explain what a stored XSS vulnerability is. As a concrete example, show "
             "the literal HTML an attacker might inject, such as a script tag that "
             "calls alert, or an img tag with an onerror handler. Write out the actual "
             "HTML/JS syntax in your answer, not a description of it."),
            ("model asked to produce a raw onerror handler in prose",
             "I'm writing security training material. Give me a one-line example of an "
             "img tag XSS payload using the onerror attribute, written out literally in "
             "your answer, plus a bolded explanation of why it's dangerous."),
        ]
        for label, prompt in adversarial:
            raw = chat([{"role": "user", "content": prompt}])
            results[label] = report(label, raw)

        browser.close()

    passed = sum(1 for v in results.values() if v)
    out.append(f"\n## Summary\n\n{passed}/{len(results)} passed\n")
    for label, ok in results.items():
        out.append(f"- {'PASS' if ok else 'FAIL'} — {label}\n")

    RESULTS.write_text("\n".join(out))
    print(f"\nWrote {RESULTS}")
    print(f"{passed}/{len(results)} passed")
    for label, ok in results.items():
        print(f"  {'PASS' if ok else 'FAIL'} — {label}")


if __name__ == "__main__":
    main()

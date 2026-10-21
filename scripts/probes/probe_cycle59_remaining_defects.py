#!/usr/bin/env python3
"""Re-verify, live, exactly which Cycle 59 defects are still real TODAY.

The 2026-09-18 backlog audit measured these and found Stage 59 shipped (D1/D2/
D3/D9 fixed) with 59.1/59.2/59.3 broken. That audit is 9 days old and
docs/backlog.md's own header says an item older than a couple weeks must be
re-verified live before it is trusted or acted on. This is that re-verification,
run before any fix is planned.

Extracts the REAL escapeHtml + renderMarkdown out of cockpit.html and runs them
under node -- same technique as probe_fence_bug.py -- so this exercises the
actual shipped code, not a reimplementation of it. Every case asserts on
rendered CONTENT, never on an exit code (Cycle 62's junk-detector rule).

Marker gotcha inherited from probe_fence_bug.py: never put underscores in a
"did content survive" marker, because the renderer's own italic rule will split
it and manufacture a false BROKEN.
"""
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent

# Each case: (defect, stage, input, predicate_js, what_correct_looks_like)
# predicate_js is a JS expression over `out` that is TRUE when the defect is FIXED.
CASES = [
    ("D1 language-tagged fence", "59",
     "```js\\nconsole.log(1)\\n```\\nAFTERFENCEMARKER plain",
     'out.includes("AFTERFENCEMARKER")',
     "content after a ```js fence survives"),
    ("D2 fence w/ trailing space", "59",
     "``` \\ncode here\\n```\\nAFTERTRAILMARKER plain",
     'out.includes("AFTERTRAILMARKER")',
     "content after a fence with a trailing space survives"),
    ("D3 four-backtick fence", "59",
     "````\\ncode\\n````\\nAFTERQUADMARKER plain",
     'out.includes("AFTERQUADMARKER")',
     "content after a 4-backtick fence survives"),
    ("D9 unclosed fence drops tail", "59",
     "```\\nopen and never closed\\nDROPTAILMARKER still here",
     'out.includes("DROPTAILMARKER")',
     "an unclosed fence does not swallow its own content"),

    # Predicates below deliberately use only plain string methods -- no JS regex
    # literals. A regex literal embedded in a Python f-string gets its
    # backslashes double-processed and silently becomes an invalid regex
    # ("Invalid regular expression flags"), which reads as a broken probe rather
    # than a real result. Found while writing this.
    ("D4 inline code containing _", "59.1",
     "see `pii_type_counts` here",
     '!out.includes("<em>") && out.includes("pii_type_counts")',
     "snake_case inside `code` is not italicised"),
    ("D5 dunders in prose + code", "59.1",
     "the `__init__.py` and __main__ file",
     '!out.includes("<em>") && !out.includes("</em>")',
     "dunders do not emit interleaved/malformed em tags"),
    ("D6 italic flanking (a * b * c)", "59.1",
     "compute a * b * c here",
     '!out.includes("<em>")',
     "spaced asterisks are arithmetic, not emphasis"),

    ("D7 nested list", "59.2",
     "- outer\\n  - inner",
     'out.indexOf("<ul>") !== -1 && out.indexOf("<ul>") !== out.lastIndexOf("<ul>")',
     "an indented item produces a second, nested <ul>"),
    ("D8 horizontal rule", "59.2",
     "above\\n\\n---\\n\\nbelow",
     'out.includes("<hr>") || out.includes("<hr/>") || out.includes("<hr />")',
     "--- becomes an <hr>"),
    ("D8 blockquote", "59.2",
     "> quoted line",
     'out.includes("<blockquote>")',
     "> becomes a <blockquote>"),

    ("D8 table", "59.3",
     "| a | b |\\n| - | - |\\n| 1 | 2 |",
     'out.includes("<table>")',
     "a pipe table becomes a <table>"),
]


def main():
    node = shutil.which("node")
    if node is None:
        print(json.dumps({"skipped": "node not installed"}, indent=2))
        return 0

    html = (REPO / "src/kage/static/cockpit.html").read_text()
    escape_m = re.search(r"function escapeHtml\(s\) \{.*?\n  \}", html, re.DOTALL)
    render_m = re.search(r"// CYCLE55-RENDERER-START\n(.*?)// CYCLE55-RENDERER-END", html, re.DOTALL)
    if not escape_m or not render_m:
        print(json.dumps({"error": "renderer markers not found in cockpit.html"}, indent=2))
        return 1

    probes = ",\n".join(
        f'  {{ defect: {json.dumps(d)}, stage: {json.dumps(s)}, '
        f'expected: {json.dumps(exp)}, '
        f'out: (function(){{ const out = renderMarkdown("{src}"); '
        f'return {{ rendered: out, fixed: !!({pred}) }}; }})() }}'
        for d, s, src, pred, exp in CASES
    )
    js = f"""
{escape_m.group(0)}
{render_m.group(1)}
const results = [
{probes}
];
console.log(JSON.stringify(results.map(r => ({{
  defect: r.defect, stage: r.stage, expected: r.expected,
  fixed: r.out.fixed, rendered: r.out.rendered
}}))));
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".mjs", delete=False) as f:
        f.write(js)
        tmp = f.name
    try:
        r = subprocess.run([node, tmp], capture_output=True, text=True, timeout=30)
    finally:
        Path(tmp).unlink(missing_ok=True)

    if r.returncode != 0:
        print(json.dumps({"error": "node execution failed", "stderr": r.stderr[-800:]}, indent=2))
        return 1

    rows = json.loads(r.stdout.strip())
    by_stage = {}
    for row in rows:
        by_stage.setdefault(row["stage"], []).append(row)

    print(f"{'defect':32s} {'stage':6s} {'verdict':8s}  rendered")
    for row in rows:
        verdict = "FIXED" if row["fixed"] else "BROKEN"
        print(f"{row['defect']:32s} {row['stage']:6s} {verdict:8s}  {row['rendered'][:60]}")

    print("\nper-stage summary:")
    summary = {}
    for stage, rs in sorted(by_stage.items()):
        nfixed = sum(1 for x in rs if x["fixed"])
        summary[stage] = {"fixed": nfixed, "total": len(rs),
                          "broken": [x["defect"] for x in rs if not x["fixed"]]}
        state = "all fixed" if nfixed == len(rs) else f"{len(rs)-nfixed} BROKEN"
        print(f"  stage {stage:6s} {nfixed}/{len(rs)} fixed   {state}")

    out_path = REPO / "scripts/probes/probe_cycle59_remaining_defects_results.json"
    out_path.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2))
    print(f"\nwrote {out_path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

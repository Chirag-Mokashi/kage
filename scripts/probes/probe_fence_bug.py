#!/usr/bin/env python3
"""backlog.md: renderMarkdown never recognizes a language-tagged fence
(```js etc.) -- the real closing fence then gets misread as a fresh opener,
silently swallowing all subsequent content.

ponytail: throwaway diagnostic, zero LLM cost -- extracts the real
renderMarkdown/escapeHtml functions out of cockpit.html and runs them
under node, so this tests the actual shipped code, not a reimplementation.

Marker gotcha (found running this once already): don't use underscores in
the "did content survive" marker string -- the renderer's own italic rule
(`_x_` -> `<em>x</em>`) will split it and produce a false "still broken".
"""
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent

if __name__ == "__main__":
    node_path = shutil.which("node")
    if node_path is None:
        print(json.dumps({"skipped": "node not installed"}, indent=2))
        raise SystemExit(0)

    html = (REPO / "src/kage/static/cockpit.html").read_text()
    escape_m = re.search(r"function escapeHtml\(s\) \{.*?\n  \}", html, re.DOTALL)
    render_m = re.search(r"// CYCLE55-RENDERER-START\n(.*?)// CYCLE55-RENDERER-END", html, re.DOTALL)
    if not escape_m or not render_m:
        print(json.dumps({"error": "markers not found in cockpit.html"}, indent=2))
        raise SystemExit(1)

    js = f"""
{escape_m.group(0)}
{render_m.group(1)}
const out = renderMarkdown("```js\\nconsole.log(1)\\n```\\nAFTERFENCEMARKER plain text");
console.log(JSON.stringify({{ out, sawAfterFence: out.includes("AFTERFENCEMARKER") }}));
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".mjs", delete=False) as f:
        f.write(js)
        tmp = f.name
    try:
        r = subprocess.run([node_path, tmp], capture_output=True, text=True, timeout=15)
    finally:
        Path(tmp).unlink(missing_ok=True)

    if r.returncode != 0:
        print(json.dumps({"error": "node execution failed", "stderr": r.stderr[-500:]}, indent=2))
        raise SystemExit(1)

    parsed = json.loads(r.stdout.strip())
    print(json.dumps(
        {"still_broken": not parsed["sawAfterFence"], "rendered_output": parsed["out"]}, indent=2,
    ))

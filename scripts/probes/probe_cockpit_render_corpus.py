"""Old-vs-new corpus differ for cockpit.html's renderMarkdown.

Backlog item: Cycle 59's Definition-of-done criterion 4 — "render the corpus through
both the old and new renderer and assert no document renders worse." Stage 59.2 ran
this gate from a throwaway Node harness that no longer exists, so the only check that
catches a runtime throw was not reproducible at any commit. Stage 59.3's cold review
(#6, docs/cycle-59-cockpit-markdown-correctness.md §9.11) made promoting it a
precondition rather than a follow-up. This is that promotion.

What it CANNOT settle, stated per this folder's convention:
  - XSS / escape-invariant behaviour. No repo document contains an adversarial
    payload, so a clean run here says nothing about injection. That check lives in
    tests/test_cockpit_render.py's §4.3 cases.
  - Whether a *changed* document changed for the better. It reports the diff and the
    structural assertions; a human reads the diff. "0 exceptions" is not "correct".
  - Anything about model output. The corpus is hand-written repo markdown, which is a
    different population from what the cockpit actually renders (§9.11 D5). Frequency
    figures from this probe describe repo prose, not cockpit input.

Counts are deliberately NOT pinned to literals here. The corpus is `git ls-files
'*.md'`, which includes the Cycle 59 pitch itself, so editing that doc changes the
numbers this probe reports — a trap that already produced two wrong DoD assertions.
Re-derive at the commit under test; compare old-vs-new, never against a remembered
number.

Usage:
    uv run python scripts/probes/probe_cockpit_render_corpus.py
    uv run python scripts/probes/probe_cockpit_render_corpus.py --base db15f52
    uv run python scripts/probes/probe_cockpit_render_corpus.py --show-changed
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
COCKPIT = "src/kage/static/cockpit.html"
START = "  function escapeHtml(s) {"
END = "  // CYCLE55-RENDERER-END"

DRIVER = r"""
import { readFileSync } from 'fs';
import { pathToFileURL } from 'url';
const [, , oldPath, newPath, listPath, root] = process.argv;
// pathToFileURL, not the bare path: dynamic import() of an absolute filesystem path
// is not portable and throws ERR_UNSUPPORTED_ESM_URL_SCHEME on some platforms.
const Old = await import(pathToFileURL(oldPath).href);
const New = await import(pathToFileURL(newPath).href);
const files = JSON.parse(readFileSync(listPath, 'utf8'));

// A cell's own text, with any nested <code> span removed -- preserving a backslash
// inside code is required behaviour, not a splitter leak (cycle-59 §8 criterion 4).
function cellsWithRawEscapedPipe(html) {
  let n = 0;
  for (const m of html.matchAll(/<(td|th)>([\s\S]*?)<\/\1>/g)) {
    if (m[2].replace(/<code>[\s\S]*?<\/code>/g, '').includes('\\|')) n++;
  }
  return n;
}

const out = {
  files: files.length, old_throws: [], new_throws: [],
  changed: [], identical: 0,
  bad_nesting: [], tables: 0, non_rectangular: [], unwrapped_tables: 0,
  cells_with_escaped_pipe: [],
};

for (const f of files) {
  let txt;
  try { txt = readFileSync(root + '/' + f, 'utf8'); } catch { continue; }
  let a, b;
  try { b = Old.renderMarkdown(txt); } catch (e) { out.old_throws.push([f, String(e.message)]); }
  try { a = New.renderMarkdown(txt); } catch (e) { out.new_throws.push([f, String(e.message)]); }
  if (a === undefined) continue;
  if (b !== undefined) { if (a === b) out.identical++; else out.changed.push(f); }

  // Cycle 59.2: a sub-list emitted as a SIBLING of its <li> instead of a child.
  if (a.includes('</li><ul>') || a.includes('</li><ol>')) out.bad_nesting.push(f);

  // Cycle 59.3 structural assertions.
  const t = (a.match(/<table>/g) || []).length;
  out.tables += t;
  const wraps = (a.match(/<div class="tablewrap">/g) || []).length;
  if (wraps !== t) out.unwrapped_tables += (t - wraps);
  for (const m of a.matchAll(/<table><thead><tr>([\s\S]*?)<\/tr><\/thead><tbody>([\s\S]*?)<\/tbody><\/table>/g)) {
    const th = (m[1].match(/<th>/g) || []).length;
    const tr = (m[2].match(/<tr>/g) || []).length;
    const td = (m[2].match(/<td>/g) || []).length;
    if (td !== th * tr) out.non_rectangular.push(`${f} th=${th} tr=${tr} td=${td}`);
  }
  const leaks = cellsWithRawEscapedPipe(a);
  if (leaks) out.cells_with_escaped_pipe.push(`${f} x${leaks}`);
}
console.log(JSON.stringify(out));
"""


def _region(text: str) -> str:
    s, e = text.find(START), text.find(END)
    if s < 0 or e < 0 or e <= s:
        raise ValueError("renderer markers not found or out of order")
    return text[s:e] + "\n  export { renderMarkdown };\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="HEAD", help="revision to diff against (default HEAD)")
    ap.add_argument("--show-changed", action="store_true", help="list every changed document")
    args = ap.parse_args()

    if shutil.which("node") is None:
        print(json.dumps({"error": "node not on PATH"}))
        return 1

    try:
        new_html = (REPO / COCKPIT).read_text()
        old_html = subprocess.run(
            ["git", "show", f"{args.base}:{COCKPIT}"],
            cwd=REPO, capture_output=True, text=True, check=True,
        ).stdout
        files = subprocess.run(
            ["git", "ls-files", "*.md"],
            cwd=REPO, capture_output=True, text=True, check=True,
        ).stdout.split()
        old_src, new_src = _region(old_html), _region(new_html)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(json.dumps({"error": f"{type(exc).__name__}: {exc}"}))
        return 1

    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "old.mjs").write_text(old_src)
        (d / "new.mjs").write_text(new_src)
        (d / "files.json").write_text(json.dumps(files))
        (d / "driver.mjs").write_text(DRIVER)
        proc = subprocess.run(
            ["node", str(d / "driver.mjs"), str(d / "old.mjs"), str(d / "new.mjs"),
             str(d / "files.json"), str(REPO)],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            print(json.dumps({"error": "driver failed", "stderr": proc.stderr[-2000:]}))
            return 1
        try:
            r = json.loads(proc.stdout)
        except json.JSONDecodeError:
            print(json.dumps({"error": "driver output not JSON", "stdout": proc.stdout[-2000:]}))
            return 1

    # The renderer is identical old-vs-new when nothing is staged; that is a valid,
    # informative result (a zero-behaviour-change intermediate), not a failure.
    verdict = {
        "base": args.base,
        "files": r["files"],
        "new_exceptions": len(r["new_throws"]),
        "old_exceptions": len(r["old_throws"]),
        "changed": len(r["changed"]),
        "identical": r["identical"],
        "bad_nesting_docs": len(r["bad_nesting"]),
        "tables": r["tables"],
        "non_rectangular_tables": len(r["non_rectangular"]),
        "unwrapped_tables": r["unwrapped_tables"],
        "docs_with_escaped_pipe_in_cell": len(r["cells_with_escaped_pipe"]),
        "PASS": (
            not r["new_throws"]
            and not r["bad_nesting"]
            and not r["non_rectangular"]
            and r["unwrapped_tables"] == 0
            and not r["cells_with_escaped_pipe"]
        ),
    }
    if r["new_throws"]:
        verdict["new_throws"] = r["new_throws"][:10]
    if r["bad_nesting"]:
        verdict["bad_nesting"] = r["bad_nesting"][:10]
    if r["non_rectangular"]:
        verdict["non_rectangular"] = r["non_rectangular"][:10]
    if r["cells_with_escaped_pipe"]:
        verdict["escaped_pipe_cells"] = r["cells_with_escaped_pipe"][:10]
    if args.show_changed:
        verdict["changed_docs"] = r["changed"]

    print(json.dumps(verdict, indent=2))
    return 0 if verdict["PASS"] else 1


if __name__ == "__main__":
    sys.exit(main())

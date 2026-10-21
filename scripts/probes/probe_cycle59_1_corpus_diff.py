#!/usr/bin/env python3
"""Cycle 59 sec.4.4: run every real corpus document through the OLD (pre-Stage-59.1)
and NEW (current) renderMarkdown, diff the two, and flag anything that looks WORSE.

This is the one DoD criterion (of 7) for Stage 59.1 that had not actually been run --
everything else (test cases, node --check, full suite, security review) was checked
directly; this specific check needs the real corpus, which only exists on disk/in the
DB, so it could not be part of the committed test suite. Per the pitch's own sec.4.5,
"the corpus diff is read by a human rather than reduced to a pass/fail count" -- this
script produces the diff data and a mechanical worse-heuristic; a human still reads
any row it flags before trusting the release.

"Worse" heuristic (mechanical, not a substitute for reading flagged rows): a document
whose new output has FEWER <em>/<strong>/<code>/<a> tags than the old output potentially
lost formatting; a document whose new output is shorter by >5% potentially dropped
content; any document containing an unbalanced tag count (opens != closes for em/strong/
code/a) is flagged regardless, since that is a structural break, not a judgment call.

Corpus source: same as scripts/markdown_corpus_frequency.py -- session_turns (role=
'assistant') content plus Scout digest .md files on disk.
"""
import json
import re
import shutil
import sqlite3
import subprocess
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
KAGE_HOME = Path.home() / ".kage"
DB = KAGE_HOME / "indexes" / "kage.db"

OLD_COMMIT = "09bf456261e4e1f1d07d8124c1a7874aac959611"  # parent of 03f1205, pre-fix


def _extract_renderer(html: str):
    escape_m = re.search(r"function escapeHtml\(s\) \{.*?\n  \}", html, re.DOTALL)
    render_m = re.search(r"// CYCLE55-RENDERER-START\n(.*?)// CYCLE55-RENDERER-END", html, re.DOTALL)
    assert escape_m and render_m, "renderer markers not found"
    return escape_m.group(0), render_m.group(1)


def _load_corpus():
    docs = []
    if DB.exists():
        conn = sqlite3.connect(str(DB))
        rows = conn.execute(
            "SELECT session_id, idx, content FROM session_turns "
            "WHERE role='assistant' AND content IS NOT NULL AND deleted=0"
        ).fetchall()
        conn.close()
        for session_id, idx, content in rows:
            if content and content.strip():
                docs.append((f"turn:{session_id}:{idx}", content))
    scout_dir = KAGE_HOME / "scout"
    if scout_dir.exists():
        for f in sorted(scout_dir.glob("*.md")):
            text = f.read_text(errors="replace")
            if text.strip():
                docs.append((f"scout:{f.name}", text))
    return docs


def _render_batch(render_js_pair, docs):
    escape_js, render_js = render_js_pair
    calls = ",\n".join(
        f'  {{ id: {json.dumps(doc_id)}, out: renderMarkdown({json.dumps(text)}) }}'
        for doc_id, text in docs
    )
    script = f"""
{escape_js}
{render_js}
const results = [
{calls}
];
console.log(JSON.stringify(results));
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".mjs", delete=False) as f:
        f.write(script)
        tmp = f.name
    try:
        r = subprocess.run([shutil.which("node"), tmp], capture_output=True, text=True, timeout=60)
    finally:
        Path(tmp).unlink(missing_ok=True)
    if r.returncode != 0:
        raise RuntimeError(f"node failed: {r.stderr[-1000:]}")
    return {row["id"]: row["out"] for row in json.loads(r.stdout.strip())}


TAG_RE = {
    "em": (re.compile(r"<em>"), re.compile(r"</em>")),
    "strong": (re.compile(r"<strong>"), re.compile(r"</strong>")),
    "code": (re.compile(r"<code>"), re.compile(r"</code>")),
    "a": (re.compile(r"<a "), re.compile(r"</a>")),
}


def _tag_counts(html):
    return {name: len(open_re.findall(html)) for name, (open_re, _) in TAG_RE.items()}


def _unbalanced(html):
    problems = []
    for name, (open_re, close_re) in TAG_RE.items():
        o, c = len(open_re.findall(html)), len(close_re.findall(html))
        if o != c:
            problems.append(f"{name}: {o} open vs {c} close")
    return problems


def main():
    if shutil.which("node") is None:
        print(json.dumps({"skipped": "node not installed"}, indent=2))
        return 0

    docs = _load_corpus()
    print(f"corpus size: {len(docs)} documents", flush=True)
    if not docs:
        print(json.dumps({"error": "empty corpus, nothing to diff"}, indent=2))
        return 1

    old_html = subprocess.run(
        ["git", "show", f"{OLD_COMMIT}:src/kage/static/cockpit.html"],
        cwd=REPO, capture_output=True, text=True, check=True,
    ).stdout
    new_html = (REPO / "src/kage/static/cockpit.html").read_text()

    old_out = _render_batch(_extract_renderer(old_html), docs)
    new_out = _render_batch(_extract_renderer(new_html), docs)

    flagged = []
    identical = 0
    changed_ok = 0
    for doc_id, _ in docs:
        old_r, new_r = old_out[doc_id], new_out[doc_id]
        if old_r == new_r:
            identical += 1
            continue
        old_tags, new_tags = _tag_counts(old_r), _tag_counts(new_r)
        old_unbal, new_unbal = _unbalanced(old_r), _unbalanced(new_r)
        len_ratio = len(new_r) / max(1, len(old_r))
        fewer_tags = {k: (old_tags[k], new_tags[k]) for k in old_tags if new_tags[k] < old_tags[k]}
        reasons = []
        if new_unbal:
            reasons.append(f"NEW output has unbalanced tags: {new_unbal}")
        if fewer_tags:
            reasons.append(f"fewer tags in new output: {fewer_tags}")
        if len_ratio < 0.95:
            reasons.append(f"new output {len_ratio:.1%} the length of old")
        if reasons:
            flagged.append({"id": doc_id, "reasons": reasons,
                            "old_len": len(old_r), "new_len": len(new_r),
                            "old_tags": old_tags, "new_tags": new_tags})
        else:
            changed_ok += 1

    print(f"identical (no change):     {identical}")
    print(f"changed, no worse-signal:  {changed_ok}  (expected -- these are the D4/D5/D6 fixes)")
    print(f"FLAGGED for human review:  {len(flagged)}")
    for row in flagged:
        print(f"\n  {row['id']}")
        for reason in row["reasons"]:
            print(f"    - {reason}")

    out_path = REPO / "scripts/probes/probe_cycle59_1_corpus_diff_results.json"
    out_path.write_text(json.dumps({
        "corpus_size": len(docs), "identical": identical, "changed_ok": changed_ok,
        "flagged": flagged,
    }, indent=2))
    print(f"\nwrote {out_path.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

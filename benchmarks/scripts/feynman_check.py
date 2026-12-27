"""Feynman check: would a spoken kage answer make sense to someone who never read the code?

Pass rule per answer: (1) no term from the jargon blocklist, matched case-insensitively as a
whole word or phrase (plural 's' allowed), and (2) 1-3 sentences.

The blocklist is kage's own recurring internal vocabulary: candidate terms are counted across
the kage repo (docs/, src/, README.md, CHEATSHEET.md) and a term is kept if it appears at least
MIN_COUNT times there. Everyday words that kage also uses as names (gate, monitor, scout,
librarian, cycle, widget, quota, mask, redact) are deliberately NOT on the list.

Input: a .jsonl of {"q": ..., "a": ...}. data/feynman_answers.jsonl holds 20 answers written
by Claude, so its pass rate describes those samples, not kage's model. To score kage's real
answers, run mac_latency.py, which saves them to results/kage_answers.jsonl, then point this
script at that file.

Run: python feynman_check.py <kage_repo_root> <answers.jsonl> <results_dir>
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

MIN_COUNT = 9
CANDIDATES = [
    "chroma", "chromadb", "fts5", "egress", "two-pass", "two-pass gate", "warm context", "warm-context",
    "provenance", "arm", "rrf", "reciprocal rank", "embedding", "embed", "vector", "placeholder",
    "allowlist", "mcp", "layer 3e", "3e", "seam", "ollama", "dispatch", "endpoint", "schema", "regex",
    "pii", "adk", "hitl", "sse", "daemon", "triage", "fm", "foundationmodels", "tier", "fail-closed",
    "fail-open", "substrate", "rerank", "reranker", "chunk", "num_ctx", "bm25", "sentinel", "ponytail",
    "jugaad", "cold review", "7-step", "qwen", "token", "seat", "orbit", "odysseus", "cosmos",
    "context window", "partition wall", "identity axis",
]


def term_re(t: str) -> re.Pattern:
    return re.compile(r"(?<![\w-])" + re.escape(t) + r"s?(?![\w-])", re.I)


def build_blocklist(repo: Path) -> dict[str, int]:
    files = list((repo / "docs").rglob("*.md")) + list((repo / "src").rglob("*.py")) + \
        [repo / "README.md", repo / "CHEATSHEET.md"]
    text = "\n".join(f.read_text(errors="ignore") for f in files if f.exists())
    counts = {t: len(term_re(t).findall(text)) for t in CANDIDATES}
    return {t: c for t, c in sorted(counts.items(), key=lambda x: -x[1]) if c >= MIN_COUNT}


def sentences(a: str) -> int:
    return len([s for s in re.split(r"(?<=[.!?])\s+", a.strip()) if s])


def main():
    repo, answers, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    block = build_blocklist(repo)
    pats = {t: term_re(t) for t in block}
    rows = [json.loads(line) for line in open(answers) if line.strip()]
    results, passed = [], 0
    for r in rows:
        hits = sorted({t for t, p in pats.items() if p.search(r["a"])})
        n_sent = sentences(r["a"])
        ok = not hits and 1 <= n_sent <= 3
        passed += ok
        results.append({"q": r["q"], "a": r["a"], "jargon": hits, "sentences": n_sent, "pass": ok})
    summary = {"answers_file": answers.name, "n": len(rows), "passed": passed,
               "pass_rate": passed / len(rows), "blocklist_size": len(block), "blocklist": block,
               "results": results}
    out.mkdir(parents=True, exist_ok=True)
    (out / f"feynman_{answers.stem}.json").write_text(json.dumps(summary, indent=1))
    print(f"{answers.name}: {passed}/{len(rows)} pass ({passed / len(rows):.0%}); blocklist {len(block)} terms")
    for x in results:
        if not x["pass"]:
            print(f"  FAIL {x['jargon']} sentences={x['sentences']} :: {x['a'][:90]}")


if __name__ == "__main__":
    main()

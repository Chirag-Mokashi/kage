"""Memory-search benchmark: kage's own retrieval path vs a plain BM25 baseline.

Two corpora:
  fixtures : kage's own tests/fixtures/eval_corpus (18 notes) + the 20 cases Chirag
             authored in tests/eval_retrieval.py (parsed with ast, not imported).
  docs     : every docs/*.md in the kage repo (one note per doc) + data/docs_queries.jsonl
             (58 questions, one or more gold docs each, written by Claude from doc titles/intros).

Systems (every note saved with kage's own notes._save, so chunking, the sqlite FTS5 index,
the identity wall and the Chroma collection are kage's):
  kage_fts      : retrieval._search with config embeddings=false. This is exactly kage's
                  path when embeddings are off (and the path it falls back to when Ollama is down).
  kage_hybrid   : retrieval._search with embeddings on, i.e. FTS5 + Chroma vectors fused by
                  kage's RRF -- BUT the embedder is a SUBSTITUTE (see --embedder), not
                  nomic-embed-text, which needs Ollama.
  dense_only    : retrieval._search_vec alone with the same substitute embedder (reference).
  bm25          : rank_bm25.BM25Okapi over whole notes, lowercase \\w+ tokens, no stemming,
                  no stopwords; project filter applied the same way kage's wall does.

--embedder spacy  : mean of spaCy en_core_web_lg word vectors (300-d). Runs anywhere; much
                    weaker than nomic-embed-text. Used in the cloud run because HuggingFace
                    and Ollama's registry were not reachable there.
--embedder ollama : kage's real Embedder (Ollama /api/embed, nomic-embed-text). Use on the Mac.

Metrics per query: rank of the best gold note in the top `limit` (10). Recall@k = share of
queries with a gold note in the top k. MRR = mean of 1/rank (0 when absent).

Run: python eval_retrieval.py <kage_repo_root> <data_dir> <results_dir> [--embedder spacy|ollama]
"""
from __future__ import annotations

import ast
import json
import re
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import kage_env  # noqa: E402

LIMIT = 10
TOK = re.compile(r"\w+")


class SpacyMeanEmbedder:
    """Substitute for kage.embed.Embedder: same .embed(text, cfg) signature."""

    def __init__(self):
        import spacy
        self.nlp = spacy.load("en_core_web_lg", exclude=["tagger", "parser", "ner", "lemmatizer", "attribute_ruler", "senter"])

    def embed(self, text, cfg):
        import numpy as np
        doc = self.nlp.make_doc(text[:6000])  # same 6000-char clip kage applies
        vecs = [t.vector for t in doc if t.has_vector and not t.is_punct and not t.is_space]
        v = np.mean(vecs, axis=0) if vecs else np.zeros(300, dtype="float32")
        n = float(np.linalg.norm(v)) or 1.0
        return (v / n).tolist()

    def status(self, cfg, model):
        return True, "substitute"


def load_fixture_cases(repo: Path):
    tree = ast.parse((repo / "tests" / "eval_retrieval.py").read_text())
    projects, cases = None, []
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "FIXTURE_PROJECTS":
            projects = ast.literal_eval(node.value)
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "EVAL_CASES":
            for call in node.value.elts:
                q, exp, proj, cat = (ast.literal_eval(a) for a in call.args)
                cases.append({"q": q, "gold": exp, "project": proj, "category": cat})
    corpus = {p.stem: (p.read_text(), projects[p.stem]) for p in sorted((repo / "tests/fixtures/eval_corpus").glob("*.md"))}
    return corpus, cases


def load_docs(repo: Path, data: Path):
    corpus = {p.stem: (p.read_text(), "kagedocs") for p in sorted((repo / "docs").glob("*.md"))}
    cases = [dict(json.loads(line), project=None, category="docs") for line in open(data / "docs_queries.jsonl")]
    return corpus, cases


def run_corpus(name, repo, corpus, cases, embedder_kind):
    out = {}
    # ---- kage paths: one fresh KAGE_HOME per mode
    for mode in ("kage_fts", "kage_hybrid"):
        home = Path(tempfile.mkdtemp(prefix=f"kage_{name}_{mode}_"))
        kage_env.setup(repo / "src", home, {"embeddings": mode == "kage_hybrid"})
        from kage import notes, retrieval, runtime
        if mode == "kage_hybrid" and embedder_kind == "spacy":
            runtime.embed = SpacyMeanEmbedder()
        t0 = time.perf_counter()
        slug_to_id = {slug: notes._save(text, proj, embed=(mode == "kage_hybrid")) for slug, (text, proj) in corpus.items()}
        index_s = time.perf_counter() - t0
        id_to_slug = {v: k for k, v in slug_to_id.items()}
        modes = {mode: lambda q, p: retrieval._search(q, p, LIMIT, any_terms=True)}
        if mode == "kage_hybrid":
            from kage import cli as _cli
            modes["dense_only"] = lambda q, p: retrieval._search_vec(_cli._embed(q), p, LIMIT * 2)[:LIMIT]
        for m, fn in modes.items():
            ranks, lat = [], []
            for c in cases:
                t1 = time.perf_counter()
                rows = fn(c["q"], c["project"])
                lat.append(time.perf_counter() - t1)
                got = [id_to_slug.get(r[0]) for r in rows]
                ranks.append(next((i + 1 for i, s in enumerate(got) if s in c["gold"]), None))
            out[m] = summarize(ranks, cases, lat, index_s)
        # drop cached kage modules so the next mode re-reads a fresh runtime/home
        for mod in [k for k in sys.modules if k == "kage" or k.startswith("kage.")]:
            del sys.modules[mod]
        sys.path.remove(str(repo / "src"))
    # ---- BM25 baseline (skipped if rank_bm25 is not installed, e.g. in kage's own venv)
    try:
        from rank_bm25 import BM25Okapi
    except ImportError:
        print("  (rank_bm25 not installed: BM25 baseline skipped)")
        return out
    slugs = list(corpus)
    t0 = time.perf_counter()
    bm = BM25Okapi([TOK.findall(corpus[s][0].lower()) for s in slugs])
    index_s = time.perf_counter() - t0
    ranks, lat = [], []
    for c in cases:
        t1 = time.perf_counter()
        scores = bm.get_scores(TOK.findall(c["q"].lower()))
        order = [slugs[i] for i in sorted(range(len(slugs)), key=lambda i: -scores[i])
                 if c["project"] is None or corpus[slugs[i]][1] == c["project"]][:LIMIT]
        lat.append(time.perf_counter() - t1)
        ranks.append(next((i + 1 for i, s in enumerate(order) if s in c["gold"]), None))
    out["bm25"] = summarize(ranks, cases, lat, index_s)
    return out


def summarize(ranks, cases, lat, index_s):
    n = len(ranks)
    r = {f"recall@{k}": sum(1 for x in ranks if x and x <= k) / n for k in (1, 3, 5, 10)}
    r["mrr@10"] = sum(1 / x for x in ranks if x) / n
    r["n"] = n
    r["index_seconds"] = round(index_s, 2)
    r["query_ms_median"] = round(1000 * sorted(lat)[n // 2], 2)
    cats = {}
    for c, x in zip(cases, ranks):
        cats.setdefault(c["category"], []).append(x)
    r["recall@5_by_category"] = {k: f"{sum(1 for x in v if x and x <= 5)}/{len(v)}" for k, v in cats.items()}
    r["per_query"] = [{"q": c["q"], "gold": c["gold"], "rank": x} for c, x in zip(cases, ranks)]
    return r


def main():
    repo, data, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    emb = sys.argv[sys.argv.index("--embedder") + 1] if "--embedder" in sys.argv else "spacy"
    results = {"embedder": emb}
    for name, loader in (("fixtures", lambda: load_fixture_cases(repo)), ("docs", lambda: load_docs(repo, data))):
        corpus, cases = loader()
        results[name] = run_corpus(name, repo, corpus, cases, emb)
        print(f"\n== {name}: {len(corpus)} notes, {len(cases)} queries, embedder={emb} ==")
        for sysname, r in results[name].items():
            print(f"  {sysname:12s} R@1={r['recall@1']:.3f} R@3={r['recall@3']:.3f} R@5={r['recall@5']:.3f} "
                  f"R@10={r['recall@10']:.3f} MRR={r['mrr@10']:.3f}  q_med={r['query_ms_median']}ms  {r['recall@5_by_category']}")
    out.mkdir(parents=True, exist_ok=True)
    (out / f"retrieval_results_{emb}.json").write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()

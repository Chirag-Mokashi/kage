"""Run on your Mac (where Ollama, nomic-embed-text, your local model and Apple `fm` live).

Never touches ~/.kage: every step uses a throwaway KAGE_HOME under /tmp, seeded only with
kage's own synthetic test notes (tests/fixtures/eval_corpus) and the synthetic gate set.
It reads ~/.kage/config.json once, only to copy the local-model settings listed in
COPY_KEYS, so `kage ask` uses the same local model you normally use. Nothing goes to the
cloud: `kage ask` is called without --cloud/--auto, so it answers with the local model.

What it measures
  1. Gate latency per sentence (p50/p95) over the 390-sentence gate set, name stage off and,
     if `fm` is on PATH, on. With fm it also re-scores leak rate incl. PERSON (the number the
     cloud run could not measure).
  2. Memory-search latency (p50/p95) of retrieval._search in hybrid mode with the REAL
     nomic-embed-text via Ollama, plus Recall@k / MRR on both corpora with the real embedder
     (BM25 baseline included only if rank_bm25 is installed).
  3. End-to-end `kage ask` wall clock (p50/p95), one CLI process per question, local model,
     over the 20 fixture questions after 2 warm-up calls. Answers are saved and scored by
     the Feynman check.

Run from your kage checkout (so kage's own venv is used):
  cd ~/path/to/kage
  uv run python benchmarks/scripts/mac_latency.py --repo .
Optional: add `--with rank_bm25` after `uv run` to include the BM25 baseline (uv adds it to a
temporary environment; your project files are not changed). `--skip-ask` skips step 3.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

COPY_KEYS = ["ollama_url", "ollama_model", "local_model", "ollama_num_ctx", "ollama_think",
             "embed_model", "model", "gate_name_budget"]


def pct(xs, p):
    xs = sorted(xs)
    k = (len(xs) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def stats_ms(xs):
    return {"n": len(xs), "p50_ms": round(1000 * pct(xs, 50), 2), "p95_ms": round(1000 * pct(xs, 95), 2),
            "mean_ms": round(1000 * statistics.mean(xs), 2)}


def user_cfg():
    p = Path.home() / ".kage" / "config.json"
    try:
        cfg = json.loads(p.read_text())
    except (OSError, ValueError):
        return {}
    return {k: cfg[k] for k in COPY_KEYS if k in cfg}


def purge_kage(repo):
    for mod in [k for k in sys.modules if k == "kage" or k.startswith("kage.")]:
        del sys.modules[mod]
    if str(repo / "src") in sys.path:
        sys.path.remove(str(repo / "src"))


def gate_step(repo, bench, out):
    import eval_gate
    import kage_env
    recs = [json.loads(line) for line in open(bench / "data" / "gate_set.jsonl")]
    res = {}
    modes = [False] + ([True] if shutil.which("fm") else [])
    for names in modes:
        purge_kage(repo)
        home = Path(tempfile.mkdtemp(prefix="kage_mac_gate_"))
        kage_env.setup(repo / "src", home, {**user_cfg(), "gate_name_detection": names})
        from kage import gate
        lat = []
        for r in recs:
            t = time.perf_counter()
            gate.two_pass_gate(r["text"], source="bench")
            lat.append(time.perf_counter() - t)
        key = "names_on_fm" if names else "names_off"
        res[key] = {"latency": stats_ms(lat)}
        purge_kage(repo)
        det = eval_gate.kage_detector(str(repo / "src"), names)
        sc = eval_gate.score(recs, det)
        res[key]["leak"] = {k: sc[k] for k in ("per_type", "overall", "overall_excl_person", "precision", "false_alarm")}
        print(f"gate {key}: p50 {res[key]['latency']['p50_ms']} ms, p95 {res[key]['latency']['p95_ms']} ms, "
              f"overall leak {sc['overall']['leak_rate']:.3f}, PERSON recall {sc['per_type']['PERSON']['recall']:.3f}")
    if not shutil.which("fm"):
        res["names_on_fm"] = "skipped: `fm` not on PATH"
    return res


def retrieval_step(repo, bench, out):
    import eval_retrieval
    import kage_env
    res = {}
    for name, loader in (("fixtures", lambda: eval_retrieval.load_fixture_cases(repo)),
                         ("docs", lambda: eval_retrieval.load_docs(repo, bench / "data"))):
        purge_kage(repo)
        corpus, cases = loader()
        r = eval_retrieval.run_corpus(name, repo, corpus, cases, "ollama")
        res[name] = {k: {m: v for m, v in d.items() if m != "per_query"} for k, d in r.items()}
        for k, d in r.items():
            print(f"retrieval {name} {k}: R@5 {d['recall@5']:.3f} R@10 {d['recall@10']:.3f} MRR {d['mrr@10']:.3f}")
    # latency of hybrid search with the real embedder, 3 passes over the fixture questions
    purge_kage(repo)
    home = Path(tempfile.mkdtemp(prefix="kage_mac_lat_"))
    kage_env.setup(repo / "src", home, {**user_cfg(), "embeddings": True})
    from kage import notes, retrieval
    corpus, cases = eval_retrieval.load_fixture_cases(repo)
    for slug, (text, proj) in corpus.items():
        notes._save(text, proj, embed=True)
    retrieval._search("warm up", None, 10, any_terms=True)
    lat = []
    for _ in range(3):
        for c in cases:
            t = time.perf_counter()
            retrieval._search(c["q"], c["project"], 10, any_terms=True)
            lat.append(time.perf_counter() - t)
    res["hybrid_search_latency"] = stats_ms(lat)
    print(f"hybrid search: p50 {res['hybrid_search_latency']['p50_ms']} ms, p95 {res['hybrid_search_latency']['p95_ms']} ms")
    return res, home


def ask_step(repo, bench, out, home):
    import eval_retrieval
    _, cases = eval_retrieval.load_fixture_cases(repo)
    env = dict(os.environ, KAGE_HOME=str(home))
    cfg_path = home / "config.json"
    cfg = json.loads(cfg_path.read_text())
    cfg.update(user_cfg())
    cfg_path.write_text(json.dumps(cfg, indent=2))
    cmd = [sys.executable, "-m", "kage.cli", "ask"]

    def run(q):
        t = time.perf_counter()
        p = subprocess.run(cmd + [q, "--no-sources"], env=env, capture_output=True, text=True, timeout=300, cwd=repo)
        return time.perf_counter() - t, p

    for q in ("what laptop do I use?", "how do I take my coffee?"):
        run(q)  # warm-up: loads the local model into memory
    lat, answers, errors = [], [], 0
    for c in cases:
        dt, p = run(c["q"])
        if p.returncode != 0:
            errors += 1
            print(f"  ask failed ({p.returncode}): {p.stderr.strip()[:200]}")
            continue
        lat.append(dt)
        text = "\n".join(line for line in p.stdout.splitlines() if not line.startswith("[kage]")).strip()
        answers.append({"q": c["q"], "a": text})
    with open(out / "kage_answers.jsonl", "w") as f:
        for a in answers:
            f.write(json.dumps(a) + "\n")
    res = {"end_to_end": stats_ms(lat) if lat else None, "errors": errors}
    if lat:
        print(f"kage ask end-to-end: p50 {res['end_to_end']['p50_ms'] / 1000:.2f} s, p95 {res['end_to_end']['p95_ms'] / 1000:.2f} s, n={len(lat)}")
        subprocess.run([sys.executable, str(HERE / "feynman_check.py"), str(repo), str(out / "kage_answers.jsonl"), str(out)])
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--bench", default=str(HERE.parent))
    ap.add_argument("--skip-ask", action="store_true")
    a = ap.parse_args()
    repo, bench = Path(a.repo).resolve(), Path(a.bench).resolve()
    out = bench / "results" / "mac"
    out.mkdir(parents=True, exist_ok=True)
    import platform
    results = {"machine": platform.platform(), "python": sys.version.split()[0],
               "copied_config_keys": sorted(user_cfg())}
    results["gate"] = gate_step(repo, bench, out)
    results["retrieval"], home = retrieval_step(repo, bench, out)
    if not a.skip_ask:
        results["ask"] = ask_step(repo, bench, out, home)
    (out / "mac_results.json").write_text(json.dumps(results, indent=1))
    print(f"\nSaved {out / 'mac_results.json'}")


if __name__ == "__main__":
    main()

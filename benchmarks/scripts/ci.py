"""95% intervals for the headline numbers: Wilson for proportions, paired bootstrap for MRR deltas."""
import json, math, random, sys
from pathlib import Path

def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(max(0, c - h), 3), round(min(1, c + h), 3)

def boot_delta(a, b, reps=10000, seed=7):
    rng = random.Random(seed); n = len(a); ds = []
    for _ in range(reps):
        idx = [rng.randrange(n) for _ in range(n)]
        ds.append(sum(a[i] - b[i] for i in idx) / n)
    ds.sort(); return round(ds[int(.025 * reps)], 3), round(ds[int(.975 * reps)], 3)

res = Path(sys.argv[1])
g = json.loads((res / "gate_results.json").read_text())
out = {"gate": {}}
for sysname, r in g.items():
    out["gate"][sysname] = {t: {"recall": round(p["recall"], 3), "ci95": wilson(p["caught"], p["n"]), "n": p["n"]} for t, p in r["per_type"].items()}
    o = r["overall_excl_person"]; out["gate"][sysname]["ALL_EXCL_PERSON"] = {"recall": round(o["recall"], 3), "ci95": wilson(o["caught"], o["n"]), "n": o["n"]}
rr = json.loads((res / "retrieval_results_spacy.json").read_text())
out["retrieval"] = {}
for corpus in ("fixtures", "docs"):
    rec = rr[corpus]; rr_ = {s: [1 / q["rank"] if q["rank"] else 0 for q in rec[s]["per_query"]] for s in rec}
    out["retrieval"][corpus] = {f"{s}-bm25 MRR": boot_delta(rr_[s], rr_["bm25"]) for s in rec if s != "bm25"}
    for s in rec:
        k = sum(1 for q in rec[s]["per_query"] if q["rank"] and q["rank"] <= 5); n = len(rec[s]["per_query"])
        out["retrieval"][corpus][f"{s} R@5 ci95"] = wilson(k, n)
(res / "ci.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))

#!/usr/bin/env python3
"""Head-to-head: does ANSWER perplexity beat VERBALIZED difficulty as kage's
escalation signal? Same 90 questions, same machine, two signals.

WHY THIS EXISTS -- the framing changed. Everything measured before this asked
"can the model predict, before answering, how hard a question is?" That is
pre-generation routing, and the signal it uses -- asking the model to emit a
difficulty digit -- is what the routing literature calls VERBALIZATION.
A 2026 survey of dynamic routing/cascading reports that "probe-based methods
(trained classifiers) and perplexity-based methods significantly outperform
verbalization approaches (self-reported confidence)" and that "both
verbalization techniques consistently exhibit low alignment between reported
uncertainty and prediction correctness."

kage's `_triage_simple` is verbalization. Logprob-instrumenting that rating
token -- the fix proposed earlier in this investigation -- is still
verbalization, just better measured. The alternative family is CASCADING:
answer with the cheap model, measure the uncertainty of the ANSWER, escalate
only if it is high. kage is unusually well suited to this because its cheap
tier is a LOCAL model with zero marginal cost -- the entire economic reason to
pre-route (avoid paying for a wasted cheap call) does not apply here. The real
cost is latency, which the survey names as cascading's main drawback.

SIGNALS COMPARED, both on the identical 90-question stratified sample:
  A. verbalized  -- P(local) from the rating token's logprobs. Read from
     experiment_triage_eligible_distribution_results.json, not recomputed.
  B. perplexity  -- mean token logprob of the model's ACTUAL answer, plus
     frac_uncertain (share of answer tokens with logprob < -0.5).

METRIC: AUC (Mann-Whitney) for separating the `simple` stratum from the `hard`
stratum. 0.5 = no discrimination, 1.0 = perfect. AUC is used because it needs
no threshold and is invariant to each signal's arbitrary scale, so the two
families can be compared on equal terms.

WHAT THIS STILL CANNOT SHOW: whether an answer was CORRECT. Perplexity measures
how hard the answer was to GENERATE, not whether it is right, and a model can
be fluently confident and wrong -- the survey flags exactly this for
open-ended generation. The simple/hard strata are also still author-labelled.
So this compares the two signals' discriminative power against a proxy, and
that proxy's limits are inherited by the result.
"""
import json
import os
import statistics
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from experiment_triage_eligible_distribution import STRATA  # noqa: E402

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen3:14b"
NUM_PREDICT = 120          # bounds runtime; perplexity over the opening is plenty
UNCERTAIN_THRESHOLD = -0.5  # from the pilot, where simple/hard visibly diverged
HERE = os.path.dirname(__file__)


def answer_signals(question):
    body = {
        "model": OLLAMA_MODEL, "prompt": question, "stream": False, "think": False,
        "options": {"temperature": 0, "num_predict": NUM_PREDICT},
        "logprobs": True, "top_logprobs": 1,
    }
    req = urllib.request.Request(OLLAMA_URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    data = json.load(urllib.request.urlopen(req, timeout=300))
    lps = [t["logprob"] for t in data.get("logprobs") or []]
    if not lps:
        return None
    return {
        "n_tokens": len(lps),
        "mean_logprob": statistics.mean(lps),
        "frac_uncertain": sum(1 for x in lps if x < UNCERTAIN_THRESHOLD) / len(lps),
        "min_logprob": min(lps),
        "answer_head": data.get("response", "")[:120],
    }


def auc(pos, neg):
    """P(a random pos scores above a random neg). Mann-Whitney, ties count half."""
    if not pos or not neg:
        return None
    wins = sum((1.0 if p > n else 0.5 if p == n else 0.0) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def load_verbalized():
    path = os.path.join(HERE, "experiment_triage_eligible_distribution_results.json")
    rows = json.load(open(path))["results"]
    return {r["question"]: r for r in rows}


def main():
    verbalized = load_verbalized()
    results = []
    print("=== generating answers (this is the slow part) ===", flush=True)
    for stratum, questions in STRATA.items():
        for q in questions:
            sig = answer_signals(q)
            if sig is None:
                print(f"  WARN no logprobs: {q[:50]}", flush=True)
                continue
            v = verbalized.get(q)
            results.append({
                "question": q, "stratum": stratum,
                "difficulty": stratum.split("_")[1],
                "task_class": (v or {}).get("task_class"),
                "verbalized_p_local": (v or {}).get("p_local", {}).get("2"),
                "verbalized_band": (v or {}).get("band"),
                **sig,
            })
        print(f"  {stratum}: done ({len(questions)})", flush=True)

    simple = [r for r in results if r["difficulty"] == "simple"]
    hard = [r for r in results if r["difficulty"] == "hard"]
    medium = [r for r in results if r["difficulty"] == "medium"]

    print("\n=== per-stratum means ===")
    print(f"{'stratum':20s} {'n':>3s} {'mean_logprob':>13s} {'frac_uncert':>12s} {'P(local)':>9s}")
    for stratum in STRATA:
        rs = [r for r in results if r["stratum"] == stratum]
        if not rs:
            continue
        pl = [r["verbalized_p_local"] for r in rs if r["verbalized_p_local"] is not None]
        print(f"{stratum:20s} {len(rs):3d} {statistics.mean(r['mean_logprob'] for r in rs):13.4f} "
              f"{statistics.mean(r['frac_uncertain'] for r in rs):12.4f} "
              f"{(statistics.mean(pl) if pl else float('nan')):9.4f}")

    # AUC: separating hard from simple. Signals are oriented so higher = harder.
    print("\n=== AUC: discriminating HARD from SIMPLE (0.5 = useless, 1.0 = perfect) ===")
    comparisons = {
        "B. answer frac_uncertain": (
            [r["frac_uncertain"] for r in hard], [r["frac_uncertain"] for r in simple]),
        "B. answer -mean_logprob": (
            [-r["mean_logprob"] for r in hard], [-r["mean_logprob"] for r in simple]),
        "A. verbalized -P(local)": (
            [-r["verbalized_p_local"] for r in hard if r["verbalized_p_local"] is not None],
            [-r["verbalized_p_local"] for r in simple if r["verbalized_p_local"] is not None]),
        "A. verbalized band": (
            [r["verbalized_band"] for r in hard if r["verbalized_band"] is not None],
            [r["verbalized_band"] for r in simple if r["verbalized_band"] is not None]),
    }
    for name, (pos, neg) in comparisons.items():
        a = auc(pos, neg)
        print(f"  {name:28s} AUC={a:.4f}   (n_hard={len(pos)}, n_simple={len(neg)})")

    # The harder, more useful discrimination: medium vs simple. This is the
    # region the routing threshold actually lives in; hard-vs-simple is easy.
    print("\n=== AUC: discriminating MEDIUM from SIMPLE (the real boundary) ===")
    for name, (pos_key, sign) in {
        "B. answer frac_uncertain": ("frac_uncertain", 1),
        "B. answer -mean_logprob": ("mean_logprob", -1),
        "A. verbalized -P(local)": ("verbalized_p_local", -1),
    }.items():
        pos = [sign * r[pos_key] for r in medium if r[pos_key] is not None]
        neg = [sign * r[pos_key] for r in simple if r[pos_key] is not None]
        a = auc(pos, neg)
        print(f"  {name:28s} AUC={a:.4f}   (n_medium={len(pos)}, n_simple={len(neg)})")

    with open(os.path.join(HERE, "experiment_answer_perplexity_vs_verbalization_results.json"), "w") as f:
        json.dump({"num_predict": NUM_PREDICT, "uncertain_threshold": UNCERTAIN_THRESHOLD,
                   "results": results}, f, indent=2)
    print("\nwrote experiment_answer_perplexity_vs_verbalization_results.json")


if __name__ == "__main__":
    main()

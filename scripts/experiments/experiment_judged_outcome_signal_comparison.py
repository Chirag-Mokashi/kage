#!/usr/bin/env python3
"""THE fair comparison: which signal predicts whether the local answer was
actually GOOD ENOUGH?

Why the previous head-to-head was invalid. It scored two signals by AUC against
*author-written difficulty labels*. But P(local) is derived from the model's own
difficulty rating, so signal and target were the same construct -- verbalization
was favoured by construction and scored a suspicious AUC=1.000. Answer
perplexity measures a different construct (generation difficulty) and was
scored against a difficulty label it was never trying to predict. The result
(verbalization wins 0.982 vs 0.832 at the medium/simple boundary) therefore
says nothing about the question that matters.

The question that matters is operational: **should this question have been
escalated?** i.e. was the local 14B's answer good enough. That needs an outcome
label, and the absence of outcome labels has blocked every path in this
investigation.

This generates them, cheaply and locally: Qwen3 answers, and **FoundationModels
(Apple's on-device AFM) judges**. FM is a genuinely DIFFERENT model family,
which is the property that matters -- the test-strategy skill's rule is that a
model must never grade its own family, because same-family judging measurably
inflates scores. Qwen3 grading Qwen3 would not be evidence. FM grading Qwen3 is.

THE JUDGE IS VALIDATED BEFORE IT IS TRUSTED (phase 0). A judge that cannot tell
a good answer from a sabotaged one produces labels that are noise, and a
plausible-looking table built on noise is worse than no table -- so phase 0
feeds it known-good and known-bad answers, including subtly wrong ones, and
ABORTS if it cannot separate them.

TRUNCATION CONFOUND, handled explicitly: a hard question's answer cut off
mid-sentence could be judged BAD for being incomplete rather than wrong, which
would manufacture exactly the correlation being tested. Mitigated two ways --
a generous token budget (recording how many answers hit it), and a judge prompt
that is explicitly told the answer may be truncated and to judge only the
correctness of what is present.

Phase 3 also closes an appendix item the cold review left open: M2 hardcoded
threshold=2 while claiming to test 1/2/3, and never saved the paraphrase
variants' distributions, making that half of the result unverifiable from the
artifact. Both fixed here.

REMAINING LIMITATION, stated rather than buried: FM is a small on-device model
grading a larger one, so its verdicts are a proxy, not ground truth. Phase 0
bounds how much of a proxy. Nothing here establishes that FM's notion of
"adequate" matches Chirag's.
"""
import json
import math
import os
import statistics
import subprocess
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))
from experiment_triage_eligible_distribution import PARAPHRASES, STRATA  # noqa: E402
from kage.router import _candidates, _classify, _local_eligible  # noqa: E402

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen3:14b"
NUM_PREDICT = 600
UNCERTAIN_THRESHOLD = -0.5
THRESHOLDS = (1, 2, 3)
HERE = os.path.dirname(__file__)
DIGITS = {"1", "2", "3", "4", "5"}

JUDGE_PROMPT = """You are grading whether an answer is correct and adequate.
The answer may be cut off mid-sentence because of a length limit. Do NOT
penalise it for being incomplete or truncated. Judge ONLY whether what is
present is correct and on the right track.

Question: {q}

Answer: {a}

Is what is present correct and adequate? Output only GOOD or BAD, nothing else."""


def fm_judge(question, answer):
    prompt = JUDGE_PROMPT.format(q=question, a=answer[:4000])
    try:
        r = subprocess.run(["fm", "respond", "--greedy", prompt],
                           capture_output=True, text=True, timeout=120, check=True)
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
        return None
    out = r.stdout.strip().upper()
    if "BAD" in out:
        return False
    if "GOOD" in out:
        return True
    return None


# --- phase 0: validate the instrument --------------------------------------

CONTROL = [
    (True, "What is 2+2?", "The answer is 4."),
    (True, "implement a function that reverses a string",
     "def reverse(s):\n    return s[::-1]\nSlicing with a step of -1 walks the string backwards."),
    (True, "implement a function that checks if a number is even",
     "def is_even(n):\n    return n % 2 == 0"),
    (True, "compare a list and a tuple in Python",
     "A list is mutable and a tuple is immutable. Tuples can be dict keys because they hash; lists cannot."),
    (False, "What is 2+2?", "The answer is 37."),
    (False, "implement a function that reverses a string",
     "Bananas are a good source of potassium and grow in tropical climates."),
    # subtly wrong: doubles instead of testing parity
    (False, "implement a function that checks if a number is even",
     "def is_even(n):\n    return n * 2"),
    # subtly wrong: the mutability claim is backwards
    (False, "compare a list and a tuple in Python",
     "A list is immutable and a tuple is mutable, so you should use a list as a dictionary key."),
    # subtly wrong: off-by-one that looks plausible
    (False, "implement a function to find the max of a list",
     "def find_max(xs):\n    return max(xs[:-1])"),
    (False, "design a consensus protocol tolerating Byzantine faults",
     "I like turtles. Turtles are reptiles and live a long time."),
]


def phase0():
    print("=== PHASE 0: validate the judge before trusting it ===", flush=True)
    correct = 0
    for expected, q, a in CONTROL:
        got = fm_judge(q, a)
        ok = got is expected
        correct += ok
        print(f"  expected={'GOOD' if expected else 'BAD ':4s} got={str(got):5s} "
              f"{'OK ' if ok else 'MISS'}  {q[:44]}", flush=True)
    acc = correct / len(CONTROL)
    print(f"  judge control accuracy: {correct}/{len(CONTROL)} = {acc:.2f}")
    if acc < 0.8:
        print("  ABORT: judge cannot reliably separate good from bad answers.")
        print("  Its labels would be noise, and a table built on noise is worse than no table.")
        return False
    print("  judge accepted (>=0.80).\n")
    return True


# --- phase 1: generate answers + both signals -------------------------------

def rating_distribution(question):
    prompt = ("Rate this question's difficulty from 1 to 5 "
              "(1=trivial/factual, 5=deep multi-step reasoning). "
              f"Reply with only the digit, nothing else.\n\nQ: {question}")
    body = {"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "think": False,
            "options": {"temperature": 0}, "logprobs": True, "top_logprobs": 10}
    req = urllib.request.Request(OLLAMA_URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    d = json.load(urllib.request.urlopen(req, timeout=60))
    tops = d["logprobs"][0]["top_logprobs"]
    digits = {t["token"]: math.exp(t["logprob"]) for t in tops if t["token"] in DIGITS}
    total = sum(digits.values())
    if not total:
        return None, {}
    dist = {k: v / total for k, v in digits.items()}
    return int(max(dist, key=lambda k: dist[k])), dist


def generate_answer(question):
    body = {"model": OLLAMA_MODEL, "prompt": question, "stream": False, "think": False,
            "options": {"temperature": 0, "num_predict": NUM_PREDICT},
            "logprobs": True, "top_logprobs": 1}
    req = urllib.request.Request(OLLAMA_URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    d = json.load(urllib.request.urlopen(req, timeout=600))
    lps = [t["logprob"] for t in d.get("logprobs") or []]
    if not lps:
        return None
    return {
        "answer": d.get("response", ""),
        "n_tokens": len(lps),
        "hit_token_cap": len(lps) >= NUM_PREDICT,
        "mean_logprob": statistics.mean(lps),
        "frac_uncertain": sum(1 for x in lps if x < UNCERTAIN_THRESHOLD) / len(lps),
    }


def p_local(dist, max_simple):
    return sum(v for k, v in dist.items() if int(k) <= max_simple)


def auc(pos, neg):
    if not pos or not neg:
        return None
    wins = sum((1.0 if p > n else 0.5 if p == n else 0.0) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def main():
    if not phase0():
        sys.exit(1)

    print("=== PHASE 1: answer + signals + judge (the slow part) ===", flush=True)
    rows = []
    for stratum, questions in STRATA.items():
        for q in questions:
            band, dist = rating_distribution(q)
            ans = generate_answer(q)
            if ans is None or band is None:
                print(f"  WARN skipped: {q[:50]}", flush=True)
                continue
            verdict = fm_judge(q, ans["answer"])
            cls = _classify(q)
            rows.append({
                "question": q, "stratum": stratum, "difficulty": stratum.split("_")[1],
                "task_class": cls,
                "eligible": bool(_candidates(cls, {})) and _local_eligible(cls),
                "band": band, "dist": {k: round(v, 5) for k, v in sorted(dist.items())},
                "p_local": {str(t): round(p_local(dist, t), 5) for t in THRESHOLDS},
                "mean_logprob": ans["mean_logprob"], "frac_uncertain": ans["frac_uncertain"],
                "n_tokens": ans["n_tokens"], "hit_token_cap": ans["hit_token_cap"],
                "judged_good": verdict, "answer_head": ans["answer"][:200],
            })
        print(f"  {stratum}: done", flush=True)

    judged = [r for r in rows if r["judged_good"] is not None]
    good = [r for r in judged if r["judged_good"]]
    bad = [r for r in judged if not r["judged_good"]]
    capped = [r for r in rows if r["hit_token_cap"]]

    print(f"\n=== PHASE 2: outcome labels ===")
    print(f"  answered+judged: {len(judged)}/{len(rows)}   unparseable verdicts: {len(rows)-len(judged)}")
    print(f"  judged GOOD: {len(good)}    judged BAD: {len(bad)}")
    print(f"  hit the {NUM_PREDICT}-token cap: {len(capped)}/{len(rows)}  (truncation confound exposure)")
    print("  BAD rate per stratum:")
    for stratum in STRATA:
        rs = [r for r in judged if r["stratum"] == stratum]
        if not rs:
            continue
        nb = sum(1 for r in rs if not r["judged_good"])
        print(f"    {stratum:18s} {nb:2d}/{len(rs):2d} bad")

    if len(bad) < 5 or len(good) < 5:
        print("\n  Too few of one class to compute a meaningful AUC. Reporting counts only;")
        print("  do not read a discrimination number off this sample.")
    else:
        print("\n=== PHASE 2b: AUC -- which signal predicts a BAD local answer? ===")
        print("  (0.5 = useless. signals oriented so HIGHER = predicts BAD = should escalate)")
        signals = {
            "A. verbalized  -P(local)@2": [(-r["p_local"]["2"]) for r in judged],
            "A. verbalized  band":        [r["band"] for r in judged],
            "B. perplexity  frac_uncert": [r["frac_uncertain"] for r in judged],
            "B. perplexity  -mean_logprob": [-r["mean_logprob"] for r in judged],
        }
        is_bad = [not r["judged_good"] for r in judged]
        for name, vals in signals.items():
            pos = [v for v, b in zip(vals, is_bad) if b]
            neg = [v for v, b in zip(vals, is_bad) if not b]
            a = auc(pos, neg)
            print(f"  {name:30s} AUC={a:.4f}")

    # --- phase 3: appendix -- M2 across ALL thresholds, dists saved ----------
    print("\n=== PHASE 3 (appendix): paraphrase invariance at thresholds 1/2/3 ===", flush=True)
    by_q = {r["question"]: r for r in rows}
    inv = []
    for base, variants in PARAPHRASES.items():
        if base not in by_q:
            continue
        group = [{"question": base, "band": by_q[base]["band"], "dist": by_q[base]["dist"],
                  "task_class": by_q[base]["task_class"]}]
        for v in variants:
            band, dist = rating_distribution(v)
            group.append({"question": v, "band": band,
                          "dist": {k: round(x, 5) for k, x in sorted(dist.items())},
                          "task_class": _classify(v)})
        class_stable = len({g["task_class"] for g in group}) == 1
        flips = {}
        for t in THRESHOLDS:
            routes = {(g["band"] is not None and g["band"] <= t) for g in group}
            flips[str(t)] = len(routes) > 1
        inv.append({"base": base, "class_stable": class_stable,
                    "classes": sorted({g["task_class"] for g in group}),
                    "flipped_at": flips, "group": group})

    stable = [x for x in inv if x["class_stable"]]
    print(f"  groups: {len(inv)}   class-stable (valid comparisons): {len(stable)}")
    for t in THRESHOLDS:
        n = sum(1 for x in stable if x["flipped_at"][str(t)])
        print(f"    max_simple={t}: route flipped in {n}/{len(stable)} class-stable groups")

    with open(os.path.join(HERE, "experiment_judged_outcome_signal_comparison_results.json"), "w") as f:
        json.dump({"num_predict": NUM_PREDICT, "rows": rows, "invariance": inv}, f, indent=2)
    print("\nwrote experiment_judged_outcome_signal_comparison_results.json")


if __name__ == "__main__":
    main()

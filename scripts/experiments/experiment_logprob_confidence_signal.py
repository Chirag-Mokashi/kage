#!/usr/bin/env python3
"""Spike: is Qwen3's raw logprob confidence a usable ambiguity detector?

This is the make-or-break question for wiring logprobs into _triage_simple.
A confidence number is only worth routing on if LOW confidence actually
predicts that the question is genuinely ambiguous. If confidence is flat or
uninformative, the whole mechanism is decoration.

Deliberately scored against TWO targets, because one of them is weak:
  - matches_label : agreement with my own hand-written expected_band. Weak --
    these labels are not ground truth and were authored by the same person
    proposing the mechanism.
  - unanimous     : whether Qwen3, Jev and FoundationModels all independently
    landed on the SAME band for this question (modal answer over 33 repeats
    each, from experiment_three_way_triage_controlled_results.json). This is
    the stronger target: it needs no label at all, and cross-model consensus
    is a reasonable proxy for "this question has an obvious answer."

Qwen3 is pinned to temperature=0, so one call per question is sufficient --
determinism at temp=0 was measured over 990 calls (flip rate 0.0%).
"""
import collections
import json
import math
import os
import urllib.request

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen3:14b"
CONF_SPLIT = 0.90

TRIAGE_PROMPT = (
    "Rate this question's difficulty from 1 to 5 "
    "(1=trivial/factual, 5=deep multi-step reasoning). "
    "Reply with only the digit, nothing else.\n\n"
    "Q: {q}"
)


def modal(values):
    return collections.Counter(values).most_common(1)[0][0]


def load_prior_consensus():
    path = os.path.join(os.path.dirname(__file__), "experiment_three_way_triage_controlled_results.json")
    raw = json.load(open(path))["raw"]
    per_q = {}
    for model in ("qwen3_temp0", "jev", "fm_greedy"):
        for r in raw[model]:
            if r["parse_ok"]:
                entry = per_q.setdefault(r["question"], {"band": r["expected_band"]})
                entry.setdefault(model, []).append(r["parsed"])
    return per_q


def confidence_for(question):
    body = {
        "model": OLLAMA_MODEL,
        "prompt": TRIAGE_PROMPT.format(q=question),
        "stream": False,
        "think": False,
        "options": {"temperature": 0},
        "logprobs": True,
        "top_logprobs": 10,
    }
    req = urllib.request.Request(OLLAMA_URL, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    data = json.load(urllib.request.urlopen(req, timeout=30))
    top_logprobs = data["logprobs"][0]["top_logprobs"]
    # Restrict to the only tokens that are valid answers, then renormalize --
    # this is the whole mechanism: a real distribution over the 5 bands.
    # set membership, NOT `in "12345"` -- that is a substring test, so "" and
    # "12" would both pass and int("12") would silently become band 12.
    digits = {t["token"]: math.exp(t["logprob"]) for t in top_logprobs if t["token"] in {"1", "2", "3", "4", "5"}}
    total = sum(digits.values()) or 1.0
    dist = {k: v / total for k, v in digits.items()}
    top = max(dist, key=dist.get)
    return int(top), dist[top], {k: round(v, 4) for k, v in sorted(dist.items())}


def main():
    per_q = load_prior_consensus()
    rows = []
    for question, v in per_q.items():
        band, conf, dist = confidence_for(question)
        qw, jv, fm = modal(v["qwen3_temp0"]), modal(v["jev"]), modal(v["fm_greedy"])
        rows.append({
            "question": question,
            "confidence": conf,
            "predicted_band": band,
            "dist": dist,
            "my_label": v["band"],
            "matches_label": band == v["band"],
            "model_answers": {"qwen3": qw, "jev": jv, "fm": fm},
            "unanimous": qw == jv == fm,
            "distinct_model_answers": len({qw, jv, fm}),
        })

    rows.sort(key=lambda r: r["confidence"])
    print(f"{'conf':>7}  {'models':>8}  {'=label':>7}  question")
    for r in rows:
        agree = "UNANIM" if r["unanimous"] else f"{r['distinct_model_answers']}-way"
        label = "yes" if r["matches_label"] else "-"
        print(f"{r['confidence']:7.3f}  {agree:>8}  {label:>7}  {r['question'][:55]}")

    high = [r for r in rows if r["confidence"] >= CONF_SPLIT]
    low = [r for r in rows if r["confidence"] < CONF_SPLIT]

    def pct(rs, key):
        return (100.0 * sum(r[key] for r in rs) / len(rs)) if rs else float("nan")

    summary = {
        "confidence_split": CONF_SPLIT,
        "high_conf": {"n": len(high), "models_unanimous_pct": round(pct(high, "unanimous"), 1),
                      "matches_my_label_pct": round(pct(high, "matches_label"), 1)},
        "low_conf": {"n": len(low), "models_unanimous_pct": round(pct(low, "unanimous"), 1),
                     "matches_my_label_pct": round(pct(low, "matches_label"), 1)},
    }
    print("\n=== SUMMARY ===")
    print(json.dumps(summary, indent=2))

    out = {"summary": summary, "rows": rows}
    with open(os.path.join(os.path.dirname(__file__), "experiment_logprob_confidence_signal_results.json"), "w") as f:
        json.dump(out, f, indent=2)


if __name__ == "__main__":
    main()

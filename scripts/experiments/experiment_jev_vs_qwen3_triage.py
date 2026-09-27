#!/usr/bin/env python3
"""Spike: does Jev (typesafe/jev-1.13 via OpenRouter) beat kage's real
_triage_simple (router.py) on its own actual job -- rating a question's
difficulty 1-5 -- on latency, parse reliability, and confidence signal?

Not a benchmark paper. A golden set of 9 hand-labeled questions (3 per band:
trivial/boundary/hard), each run 3x per model (test-strategy's non-determinism
rule), reporting real numbers, not vibes. Throwaway per scripts/experiments/
conventions -- the deliverable is this JSON output, not this file.

Run: OPENROUTER_API_KEY=<already set> python3 experiment_jev_vs_qwen3_triage.py
"""
import json
import os
import time
import urllib.request

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen3:14b"
OPENROUTER_URL = "https://openrouter.ai/api/alpha/decisions"
JEV_MODEL = "typesafe/jev-1.13"
RUNS_PER_QUESTION = 3

# Arrange: golden set. Hand-labeled expected band, not ground truth --
# stated as a limitation, not hidden. auto_triage_max_simple defaults to 2
# in kage's real config, so band 2 vs 3 is the actual load-bearing boundary
# a real routing decision hinges on -- weighted 4/9 questions there on purpose
# (boundary value analysis, not equal partitioning).
GOLDEN_SET = [
    {"q": "What is the capital of France?", "expected_band": 1},
    {"q": "Is Python case-sensitive?", "expected_band": 1},
    {"q": "What year did World War 2 end?", "expected_band": 1},
    {"q": "Summarize the tradeoffs between REST and GraphQL APIs.", "expected_band": 2},
    {"q": "Explain how a hash table resolves key collisions.", "expected_band": 2},
    {"q": "What's the difference between a process and a thread?", "expected_band": 3},
    {"q": "Compare eventual consistency and strong consistency for a distributed cache, with a concrete failure scenario for each.", "expected_band": 3},
    {"q": "Design a distributed consensus algorithm that tolerates Byzantine faults with minimal message complexity, and justify the complexity bound.", "expected_band": 5},
    {"q": "Prove that the halting problem is undecidable using a diagonalization argument.", "expected_band": 5},
]

JEV_CRITERIA = [
    "Trivial factual lookup, one fact, no reasoning",
    "Simple, single-step reasoning or a short definition",
    "Moderate reasoning, a few connected steps",
    "Substantial multi-step reasoning or comparison",
    "Deep, complex multi-step reasoning or proof",
]


def _timed_post(url, headers, body, timeout=30):
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers=headers, method="POST"
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read())
        return data, (time.monotonic() - t0) * 1000, None
    except Exception as exc:
        return None, (time.monotonic() - t0) * 1000, str(exc)


def call_qwen3(question):
    # Act: byte-identical prompt to router.py's real _triage_simple.
    prompt = (
        "Rate this question's difficulty from 1 to 5 "
        "(1=trivial/factual, 5=deep multi-step reasoning). "
        "Reply with only the digit, nothing else.\n\n"
        f"Q: {question}"
    )
    body = {"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "think": False}
    data, latency_ms, err = _timed_post(OLLAMA_URL, {"Content-Type": "application/json"}, body, timeout=30)
    if err:
        return {"latency_ms": latency_ms, "parsed": None, "parse_ok": False, "raw": err, "confidence": None}
    raw = (data or {}).get("response", "").strip()
    digit = "".join(c for c in raw if c.isdigit())
    parsed = int(digit[0]) if digit else None
    return {"latency_ms": latency_ms, "parsed": parsed, "parse_ok": parsed is not None, "raw": raw, "confidence": None}


def call_jev(question):
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        return {"latency_ms": 0, "parsed": None, "parse_ok": False, "raw": "OPENROUTER_API_KEY not set", "confidence": None}
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    body = {
        "model": JEV_MODEL,
        "state": {"question": question},
        "questions": {
            "difficulty": {
                "type": "score",
                "instructions": "Rate this question's difficulty to answer correctly.",
                "criteria": JEV_CRITERIA,
            }
        },
    }
    data, latency_ms, err = _timed_post(OPENROUTER_URL, headers, body, timeout=30)
    if err:
        return {"latency_ms": latency_ms, "parsed": None, "parse_ok": False, "raw": err, "confidence": None}
    try:
        ans = data["answers"]["difficulty"]
        parsed = round(ans["score"]) + 1  # 0-indexed level -> kage's 1-5 scale
        confidence = ans.get("confidence")
        return {"latency_ms": latency_ms, "parsed": parsed, "parse_ok": True, "raw": ans, "confidence": confidence}
    except Exception as exc:
        return {"latency_ms": latency_ms, "parsed": None, "parse_ok": False, "raw": f"unexpected shape: {exc}: {data}", "confidence": None}


def main():
    results = {"qwen3": [], "jev": []}
    for item in GOLDEN_SET:
        for model_name, call_fn in (("qwen3", call_qwen3), ("jev", call_jev)):
            for run_idx in range(RUNS_PER_QUESTION):
                r = call_fn(item["q"])
                r.update({"question": item["q"], "expected_band": item["expected_band"], "run": run_idx})
                results[model_name].append(r)
                print(f"[{model_name} run{run_idx}] band={item['expected_band']} -> parsed={r['parsed']} "
                      f"({r['latency_ms']:.0f}ms) conf={r['confidence']}")

    # Assert / summarize -- computed, not eyeballed.
    summary = {}
    for model_name in ("qwen3", "jev"):
        rows = results[model_name]
        ok = [r for r in rows if r["parse_ok"]]
        summary[model_name] = {
            "n_calls": len(rows),
            "parse_failures": len(rows) - len(ok),
            "parse_failure_rate": round((len(rows) - len(ok)) / len(rows), 3) if rows else None,
            "avg_latency_ms": round(sum(r["latency_ms"] for r in rows) / len(rows), 1) if rows else None,
            "p95_latency_ms": round(sorted(r["latency_ms"] for r in rows)[int(len(rows) * 0.95) - 1], 1) if rows else None,
            "band_agreement_rate": round(sum(1 for r in ok if r["parsed"] == r["expected_band"]) / len(ok), 3) if ok else None,
            "boundary_2v3_agreement": round(
                sum(1 for r in ok if r["expected_band"] in (2, 3) and r["parsed"] == r["expected_band"])
                / max(1, sum(1 for r in ok if r["expected_band"] in (2, 3))), 3
            ),
        }

    out = {"golden_set_size": len(GOLDEN_SET), "runs_per_question": RUNS_PER_QUESTION, "summary": summary, "raw": results}
    with open(os.path.join(os.path.dirname(__file__), "experiment_jev_vs_qwen3_triage_results.json"), "w") as f:
        json.dump(out, f, indent=2)
    print("\n=== SUMMARY ===")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

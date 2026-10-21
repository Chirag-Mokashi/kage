#!/usr/bin/env python3
"""Spike, bulk pass: ~2000-call volume test of Jev vs kage's real _triage_simple
prompt, on this exact machine. Extends experiment_jev_vs_qwen3_triage.py's
9-question pilot to 30 questions x ~33 repeats/model (~1980 calls total).

The repeats aren't padding for a round number -- they measure something the
pilot couldn't: does either model's rating on the SAME question drift across
many calls (consistency), does latency degrade under sustained sequential
load, does Jev's beta endpoint ever rate-limit. FoundationModels excluded --
`fm license --status` reports "Not agreed" on this machine; add it in a
follow-up pass once that's resolved (needs sudo + a human reviewing terms,
not something this script can do).

Runs in the background: python3 -u experiment_jev_vs_qwen3_triage_bulk.py > bulk_run.log 2>&1 &
Progress: tail -f bulk_run.log | grep SUMMARY -A 20, or just tail -f bulk_run.log
"""
import json
import os
import time
import urllib.request

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen3:14b"
OPENROUTER_URL = "https://openrouter.ai/api/alpha/decisions"
JEV_MODEL = "typesafe/jev-1.13"
REPEATS_PER_QUESTION = 33  # 30 questions x 33 x 2 models ~= 1980 calls

# Arrange: 30 unique, hand-authored, generic (non-personal) questions --
# never real kage history, since Jev calls leave the machine and kage's own
# two-pass privacy gate exists specifically to prevent raw personal content
# reaching cloud dispatch ungated. Weighted toward the 2-vs-3 boundary
# (auto_triage_max_simple defaults to 2 in real kage config) since that's
# the actual load-bearing routing decision, not equal partitioning.
GOLDEN_SET = [
    # band 1 -- trivial factual (4)
    {"q": "What is the capital of France?", "expected_band": 1},
    {"q": "Is Python case-sensitive?", "expected_band": 1},
    {"q": "What year did World War 2 end?", "expected_band": 1},
    {"q": "How many continents are there?", "expected_band": 1},
    # band 2 -- simple single-step (8, boundary-weighted)
    {"q": "Summarize the tradeoffs between REST and GraphQL APIs.", "expected_band": 2},
    {"q": "Explain how a hash table resolves key collisions.", "expected_band": 2},
    {"q": "What does the acronym CIDR stand for and what does it do?", "expected_band": 2},
    {"q": "Explain the difference between TCP and UDP in one paragraph.", "expected_band": 2},
    {"q": "What is a race condition in concurrent programming?", "expected_band": 2},
    {"q": "Describe what a Bloom filter is used for.", "expected_band": 2},
    {"q": "What's the difference between == and === in JavaScript?", "expected_band": 2},
    {"q": "Explain what idempotency means for an HTTP endpoint.", "expected_band": 2},
    # band 3 -- moderate multi-step (8, boundary-weighted)
    {"q": "What's the difference between a process and a thread, and when would you pick one over the other?", "expected_band": 3},
    {"q": "Compare eventual consistency and strong consistency for a distributed cache, with a concrete failure scenario for each.", "expected_band": 3},
    {"q": "Explain how a B-tree index speeds up range queries versus a hash index, with a concrete example.", "expected_band": 3},
    {"q": "Walk through how TLS 1.3's handshake reduces round trips compared to TLS 1.2.", "expected_band": 3},
    {"q": "Explain the CAP theorem and give a real system that chooses each side of the tradeoff.", "expected_band": 3},
    {"q": "Compare optimistic and pessimistic locking for a database, with a scenario where each fails.", "expected_band": 3},
    {"q": "Explain how garbage collection generational hypothesis works and why it speeds up collection.", "expected_band": 3},
    {"q": "Design a rate limiter for an API and explain the tradeoffs of token bucket vs sliding window.", "expected_band": 3},
    # band 4 -- substantial multi-step (4)
    {"q": "Design a schema and indexing strategy for a system that must answer 'nearest 10 restaurants' queries at 100k QPS with sub-50ms latency.", "expected_band": 4},
    {"q": "Explain how a Paxos-based system reaches consensus despite a minority of nodes failing, including the two phases.", "expected_band": 4},
    {"q": "Design a deduplication system for a stream processor that must handle at-least-once delivery with exactly-once semantics.", "expected_band": 4},
    {"q": "Explain how a JIT compiler's inline caching optimizes polymorphic method dispatch, with the deoptimization path.", "expected_band": 4},
    # band 5 -- deep/proof-shaped (6)
    {"q": "Design a distributed consensus algorithm that tolerates Byzantine faults with minimal message complexity, and justify the complexity bound.", "expected_band": 5},
    {"q": "Prove that the halting problem is undecidable using a diagonalization argument.", "expected_band": 5},
    {"q": "Prove that P is closed under union, intersection, and complement, from first principles.", "expected_band": 5},
    {"q": "Derive the time complexity of the Ford-Fulkerson max-flow algorithm and explain why it can be exponential with irrational capacities.", "expected_band": 5},
    {"q": "Design and prove correctness of a lock-free concurrent queue using compare-and-swap, including the ABA problem's resolution.", "expected_band": 5},
    {"q": "Prove that no comparison-based sorting algorithm can beat O(n log n) worst-case time.", "expected_band": 5},
]

JEV_CRITERIA = [
    "Trivial factual lookup, one fact, no reasoning",
    "Simple, single-step reasoning or a short definition",
    "Moderate reasoning, a few connected steps",
    "Substantial multi-step reasoning or comparison",
    "Deep, complex multi-step reasoning or proof",
]


def _timed_post(url, headers, body, timeout=30):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read())
        return data, (time.monotonic() - t0) * 1000, None
    except Exception as exc:
        return None, (time.monotonic() - t0) * 1000, str(exc)


def call_qwen3(question):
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
        parsed = round(ans["score"]) + 1
        confidence = ans.get("confidence")
        return {"latency_ms": latency_ms, "parsed": parsed, "parse_ok": True, "raw": ans, "confidence": confidence}
    except Exception as exc:
        return {"latency_ms": latency_ms, "parsed": None, "parse_ok": False, "raw": f"unexpected shape: {exc}: {data}", "confidence": None}


def main():
    results = {"qwen3": [], "jev": []}
    n_questions = len(GOLDEN_SET)
    total_per_model = n_questions * REPEATS_PER_QUESTION
    t_start = time.monotonic()
    call_count = 0
    for item in GOLDEN_SET:
        for model_name, call_fn in (("qwen3", call_qwen3), ("jev", call_jev)):
            distinct_values = []
            for run_idx in range(REPEATS_PER_QUESTION):
                r = call_fn(item["q"])
                r.update({"question": item["q"], "expected_band": item["expected_band"], "run": run_idx})
                results[model_name].append(r)
                distinct_values.append(r["parsed"])
                call_count += 1
                if call_count % 100 == 0:
                    elapsed = time.monotonic() - t_start
                    print(f"[progress] {call_count} calls in {elapsed:.0f}s ({call_count/elapsed:.2f} calls/s)", flush=True)
            print(f"[{model_name}] q='{item['q'][:50]}...' band={item['expected_band']} "
                  f"distinct_ratings_seen={sorted(set(v for v in distinct_values if v is not None))}", flush=True)

    summary = {}
    consistency = {}
    for model_name in ("qwen3", "jev"):
        rows = results[model_name]
        ok = [r for r in rows if r["parse_ok"]]
        summary[model_name] = {
            "n_calls": len(rows),
            "parse_failures": len(rows) - len(ok),
            "parse_failure_rate": round((len(rows) - len(ok)) / len(rows), 4) if rows else None,
            "avg_latency_ms": round(sum(r["latency_ms"] for r in rows) / len(rows), 1) if rows else None,
            "p50_latency_ms": round(sorted(r["latency_ms"] for r in rows)[len(rows) // 2], 1) if rows else None,
            "p95_latency_ms": round(sorted(r["latency_ms"] for r in rows)[int(len(rows) * 0.95) - 1], 1) if rows else None,
            "p99_latency_ms": round(sorted(r["latency_ms"] for r in rows)[int(len(rows) * 0.99) - 1], 1) if rows else None,
            "band_agreement_rate": round(sum(1 for r in ok if r["parsed"] == r["expected_band"]) / len(ok), 4) if ok else None,
            "boundary_2v3_agreement": round(
                sum(1 for r in ok if r["expected_band"] in (2, 3) and r["parsed"] == r["expected_band"])
                / max(1, sum(1 for r in ok if r["expected_band"] in (2, 3))), 4
            ),
        }
        # Consistency: for each question, does the model give the SAME rating every repeat?
        per_q = {}
        for r in ok:
            per_q.setdefault(r["question"], []).append(r["parsed"])
        flip_count = sum(1 for vals in per_q.values() if len(set(vals)) > 1)
        consistency[model_name] = {
            "questions_with_any_flip": flip_count,
            "questions_total": len(per_q),
            "flip_rate": round(flip_count / len(per_q), 4) if per_q else None,
        }

    out = {
        "golden_set_size": n_questions,
        "repeats_per_question": REPEATS_PER_QUESTION,
        "total_calls_per_model": total_per_model,
        "wall_clock_seconds": round(time.monotonic() - t_start, 1),
        "summary": summary,
        "consistency": consistency,
        "raw": results,
    }
    with open(os.path.join(os.path.dirname(__file__), "experiment_jev_vs_qwen3_triage_bulk_results.json"), "w") as f:
        json.dump(out, f, indent=2)
    print("\n=== SUMMARY ===", flush=True)
    print(json.dumps({"summary": summary, "consistency": consistency}, indent=2), flush=True)


if __name__ == "__main__":
    main()

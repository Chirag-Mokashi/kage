#!/usr/bin/env python3
"""Two fixes to the prior spikes, run for real:

Experiment C -- TEMPERATURE CONFOUND: every prior Qwen3 call used Ollama's
default temperature, uncontrolled. Re-runs the consistency check (same
question, many repeats) with temperature explicitly pinned to 0, to isolate
how much of the earlier 26.7% flip rate was sampling noise vs real model
uncertainty. Smaller than the full 1980-call bulk run (20 repeats x 10
questions, not 33 x 30) -- this only needs to isolate the temperature
effect, not re-derive the whole accuracy picture.

Experiment D -- REAL BURST SIZE: prior concurrency test only went to 20
simultaneous, with 2 reps -- too small to see a real ceiling or trust the
number. Fires genuine 100 and 150-simultaneous bursts (2 reps each) at both
backends via ThreadPoolExecutor, reporting real failures/timeouts/rate-limit
responses as data, not assuming success. Local leg will make this Mac's
Ollama server (and anything else pointed at it, e.g. the cockpit) sluggish
for the duration -- expected and disclosed, not a bug.
"""
import concurrent.futures
import json
import os
import time
import urllib.request

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen3:14b"
OPENROUTER_URL = "https://openrouter.ai/api/alpha/decisions"
JEV_MODEL = "typesafe/jev-1.13"
JEV_HEADERS = {"Authorization": f"Bearer {os.environ.get('OPENROUTER_API_KEY', '')}", "Content-Type": "application/json"}


def _timed_post(url, headers, body, timeout=60):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read())
        return data, (time.monotonic() - t0) * 1000, None, resp.status if False else 200
    except urllib.error.HTTPError as e:
        body_txt = e.read().decode(errors="replace")
        return None, (time.monotonic() - t0) * 1000, f"HTTP {e.code}: {body_txt[:200]}", e.code
    except Exception as exc:
        return None, (time.monotonic() - t0) * 1000, str(exc), None


import urllib.error  # noqa: E402  (needed by _timed_post above)


# --- Experiment C: temperature-controlled consistency -----------------------

TEMP_TEST_QUESTIONS = [
    "What's the difference between a process and a thread, and when would you pick one over the other?",
    "Compare eventual consistency and strong consistency for a distributed cache, with a concrete failure scenario for each.",
    "Explain how a B-tree index speeds up range queries versus a hash index, with a concrete example.",
    "Explain the CAP theorem and give a real system that chooses each side of the tradeoff.",
    "Compare optimistic and pessimistic locking for a database, with a scenario where each fails.",
    "Explain how garbage collection generational hypothesis works and why it speeds up collection.",
    "Design a rate limiter for an API and explain the tradeoffs of token bucket vs sliding window.",
    "Summarize the tradeoffs between REST and GraphQL APIs.",
    "Explain how a hash table resolves key collisions.",
    "Design a schema and indexing strategy for a system that must answer 'nearest 10 restaurants' queries at 100k QPS with sub-50ms latency.",
]
TEMP_REPEATS = 20


def call_qwen3_temp(question, temperature):
    prompt = (
        "Rate this question's difficulty from 1 to 5 "
        "(1=trivial/factual, 5=deep multi-step reasoning). "
        "Reply with only the digit, nothing else.\n\n"
        f"Q: {question}"
    )
    body = {"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "think": False, "options": {"temperature": temperature}}
    data, latency_ms, err, status = _timed_post(OLLAMA_URL, {"Content-Type": "application/json"}, body, timeout=30)
    if err:
        return {"latency_ms": latency_ms, "parsed": None}
    raw = (data or {}).get("response", "").strip()
    digit = "".join(c for c in raw if c.isdigit())
    return {"latency_ms": latency_ms, "parsed": int(digit[0]) if digit else None}


def call_qwen3_no_options(question):
    prompt = (
        "Rate this question's difficulty from 1 to 5 "
        "(1=trivial/factual, 5=deep multi-step reasoning). "
        "Reply with only the digit, nothing else.\n\n"
        f"Q: {question}"
    )
    body = {"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "think": False}  # no options -> Ollama's real default
    data, latency_ms, err, status = _timed_post(OLLAMA_URL, {"Content-Type": "application/json"}, body, timeout=30)
    if err:
        return {"latency_ms": latency_ms, "parsed": None}
    raw = (data or {}).get("response", "").strip()
    digit = "".join(c for c in raw if c.isdigit())
    return {"latency_ms": latency_ms, "parsed": int(digit[0]) if digit else None}


def run_experiment_c():
    print("\n=== EXPERIMENT C: temperature-controlled consistency ===", flush=True)
    results = {"temp_0": {}, "temp_default": {}}

    for q in TEMP_TEST_QUESTIONS:
        vals = [call_qwen3_temp(q, 0)["parsed"] for _ in range(TEMP_REPEATS)]
        results["temp_0"][q] = vals
    print("  temp_0 done", flush=True)

    for q in TEMP_TEST_QUESTIONS:
        vals = []
        for _ in range(TEMP_REPEATS):
            prompt = (
                "Rate this question's difficulty from 1 to 5 "
                "(1=trivial/factual, 5=deep multi-step reasoning). "
                "Reply with only the digit, nothing else.\n\n"
                f"Q: {q}"
            )
            body = {"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "think": False}
            data, latency_ms, err, status = _timed_post(OLLAMA_URL, {"Content-Type": "application/json"}, body, timeout=30)
            raw = (data or {}).get("response", "").strip() if not err else ""
            digit = "".join(c for c in raw if c.isdigit())
            vals.append(int(digit[0]) if digit else None)
        results["temp_default"][q] = vals

    summary = {}
    for label in ("temp_0", "temp_default"):
        per_q = results[label]
        flips = sum(1 for vals in per_q.values() if len(set(v for v in vals if v is not None)) > 1)
        summary[label] = {"questions_with_any_flip": flips, "questions_total": len(per_q), "flip_rate": round(flips / len(per_q), 4)}
    return {"summary": summary, "raw": results}


# --- Experiment D: real burst sizes ------------------------------------------

FIXED_QUESTION = "Explain how a hash table resolves key collisions."
BIG_LEVELS = [100, 150]
BIG_REPEATS = 2


def qwen3_burst_call(_=None):
    body = {"model": OLLAMA_MODEL, "prompt": f"Rate this question's difficulty from 1 to 5. Reply with only the digit.\n\nQ: {FIXED_QUESTION}", "stream": False, "think": False, "options": {"temperature": 0}}
    data, latency_ms, err, status = _timed_post(OLLAMA_URL, {"Content-Type": "application/json"}, body, timeout=120)
    return {"latency_ms": latency_ms, "ok": err is None, "error": err}


def jev_burst_call(_=None):
    body = {"model": JEV_MODEL, "state": {"question": FIXED_QUESTION}, "questions": {
        "difficulty": {"type": "score", "instructions": "Rate this question's difficulty.",
                       "criteria": ["Trivial", "Simple", "Moderate", "Substantial", "Deep"]}}}
    data, latency_ms, err, status = _timed_post(OPENROUTER_URL, JEV_HEADERS, body, timeout=120)
    return {"latency_ms": latency_ms, "ok": err is None, "error": err, "http_status": status}


def run_big_burst(call_fn, n_concurrent):
    t0 = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=n_concurrent) as ex:
        futures = [ex.submit(call_fn) for _ in range(n_concurrent)]
        results = [f.result() for f in futures]
    wall_ms = (time.monotonic() - t0) * 1000
    ok = [r for r in results if r["ok"]]
    failed = [r for r in results if not r["ok"]]
    error_samples = list({r.get("error", "")[:100] for r in failed})[:5]
    return {
        "n_concurrent": n_concurrent,
        "wall_clock_ms": round(wall_ms, 1),
        "success_count": len(ok),
        "failure_count": len(failed),
        "error_samples": error_samples,
        "avg_individual_latency_ms": round(sum(r["latency_ms"] for r in results) / len(results), 1) if results else None,
        "p95_individual_latency_ms": round(sorted(r["latency_ms"] for r in results)[int(len(results) * 0.95) - 1], 1) if results else None,
        "max_individual_latency_ms": round(max((r["latency_ms"] for r in results), default=0), 1),
        "effective_throughput_rps": round(len(ok) / (wall_ms / 1000), 2) if wall_ms else None,
    }


def run_experiment_d():
    print("\n=== EXPERIMENT D: real burst sizes (100, 150 simultaneous) ===", flush=True)
    results = {"qwen3": [], "jev": []}
    for level in BIG_LEVELS:
        for rep in range(BIG_REPEATS):
            print(f"  firing qwen3 x{level} (rep {rep})...", flush=True)
            r_q = run_big_burst(qwen3_burst_call, level)
            results["qwen3"].append(r_q)
            print(f"    -> wall={r_q['wall_clock_ms']}ms ok={r_q['success_count']}/{level} throughput={r_q['effective_throughput_rps']}rps p95_individual={r_q['p95_individual_latency_ms']}ms", flush=True)
            print(f"  firing jev x{level} (rep {rep})...", flush=True)
            r_j = run_big_burst(jev_burst_call, level)
            results["jev"].append(r_j)
            print(f"    -> wall={r_j['wall_clock_ms']}ms ok={r_j['success_count']}/{level} throughput={r_j['effective_throughput_rps']}rps p95_individual={r_j['p95_individual_latency_ms']}ms errors={r_j['error_samples']}", flush=True)
    return {"raw": results}


def main():
    exp_c = run_experiment_c()
    exp_d = run_experiment_d()
    out = {"experiment_c_temperature": exp_c, "experiment_d_big_concurrency": exp_d}
    with open(os.path.join(os.path.dirname(__file__), "experiment_jev_temp_and_big_concurrency_results.json"), "w") as f:
        json.dump(out, f, indent=2)
    print("\n=== EXPERIMENT C SUMMARY ===", flush=True)
    print(json.dumps(exp_c["summary"], indent=2), flush=True)
    print("\n=== EXPERIMENT D SUMMARY ===", flush=True)
    for backend, rows in exp_d["raw"].items():
        print(f"  {backend}:")
        for r in rows:
            print(f"    {r}")


if __name__ == "__main__":
    main()

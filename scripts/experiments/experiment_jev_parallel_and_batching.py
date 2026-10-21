#!/usr/bin/env python3
"""Spike: two distinct 'parallel compute' claims for Jev, tested separately
because they are NOT the same thing and conflating them would be dishonest:

  Experiment A -- BATCHING: "13 questions in one call were 12.2x cheaper and
  10x faster than 13 sequential calls" (TypeSafe/OpenRouter's own claim,
  verified via web search before writing this). Tests one Jev call asking 4
  questions about the same state, vs (a) 4 sequential free-text Qwen3 calls
  -- today's real kage shape -- and (b) ONE schema-constrained Qwen3 call via
  Ollama's `format=` JSON-schema decoding, asking for all 4 fields at once.
  (b) is the mechanism identified earlier as real, available, and unused
  anywhere in kage today -- this is its first real test.

  Experiment B -- CONCURRENCY: "sustained stable response speeds even under
  heavy concurrent traffic" -- a claim about the HOSTED SERVICE scaling
  server-side, fundamentally unfair to compare against local Qwen3 (bound to
  one Mac's one loaded model, no OLLAMA_NUM_PARALLEL override set on this
  machine -- confirmed, running stock defaults). Fires increasing concurrent
  bursts (1/5/10/20) at both backends via ThreadPoolExecutor (stdlib, no new
  dependency) and measures how latency and error rate change with load.

Generic synthetic questions only in both experiments -- Jev calls leave the
machine, and kage's own two-pass privacy gate exists specifically to keep
real personal content from reaching cloud dispatch ungated. That discipline
applies here too, not just to shipped code.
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


def _timed_post(url, headers, body, timeout=30):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read())
        return data, (time.monotonic() - t0) * 1000, None
    except Exception as exc:
        return None, (time.monotonic() - t0) * 1000, str(exc)


JEV_HEADERS = {"Authorization": f"Bearer {os.environ.get('OPENROUTER_API_KEY', '')}", "Content-Type": "application/json"}

BATCH_QUESTIONS = {
    "difficulty": {
        "type": "score",
        "instructions": "Rate this question's difficulty to answer correctly.",
        "criteria": ["Trivial factual lookup", "Simple single-step reasoning", "Moderate multi-step reasoning",
                     "Substantial multi-step reasoning", "Deep complex reasoning or proof"],
    },
    "is_factual_lookup": {"type": "noul", "instructions": "Is this a simple factual lookup with one correct answer?"},
    "needs_web_search": {"type": "noul", "instructions": "Would answering this benefit from a live web search for current information?"},
    "arm_category": {
        "type": "choice",
        "instructions": "Which category of external tool, if any, would help answer this?",
        "criteria": {
            "none": "No external tool or data needed",
            "calendar": "A calendar or scheduling action",
            "gmail": "An email-related action",
            "browser_or_websearch": "Needs a live web search or browsing for current information",
        },
    },
}

QWEN3_SCHEMA = {
    "type": "object",
    "properties": {
        "difficulty": {"type": "integer", "enum": [1, 2, 3, 4, 5]},
        "is_factual_lookup": {"type": "boolean"},
        "needs_web_search": {"type": "boolean"},
        "arm_category": {"type": "string", "enum": ["none", "calendar", "gmail", "browser_or_websearch"]},
    },
    "required": ["difficulty", "is_factual_lookup", "needs_web_search", "arm_category"],
}

SCENARIOS = [
    "What is the capital of France?",
    "What's the weather in Boston right now?",
    "Schedule a meeting with the team tomorrow at 3pm.",
    "Summarize the tradeoffs between REST and GraphQL APIs.",
    "What's the latest news on the Fed's interest rate decision?",
    "Explain how a hash table resolves key collisions.",
    "Design a distributed consensus algorithm that tolerates Byzantine faults with minimal message complexity.",
    "Check my email for anything from my manager today.",
    "What's the current stock price of Apple?",
    "Prove that the halting problem is undecidable using a diagonalization argument.",
]

REPEATS = 3


# --- Experiment A: batching -------------------------------------------------

def jev_batched_call(question):
    body = {"model": JEV_MODEL, "state": {"question": question}, "questions": BATCH_QUESTIONS}
    data, latency_ms, err = _timed_post(OPENROUTER_URL, JEV_HEADERS, body, timeout=30)
    if err:
        return {"latency_ms": latency_ms, "ok": False, "raw": err}
    try:
        answers = data["answers"]
        return {"latency_ms": latency_ms, "ok": True, "answers": {k: v.get("value", v) for k, v in answers.items()} if isinstance(next(iter(answers.values()), {}), dict) else answers, "raw_answers": answers}
    except Exception as exc:
        return {"latency_ms": latency_ms, "ok": False, "raw": f"unexpected shape: {exc}: {data}"}


def qwen3_sequential_calls(question):
    prompts = {
        "difficulty": f"Rate this question's difficulty from 1 to 5 (1=trivial, 5=deep reasoning). Reply with only the digit.\n\nQ: {question}",
        "is_factual_lookup": f"Is this a simple factual lookup with one correct answer? Reply with only yes or no.\n\nQ: {question}",
        "needs_web_search": f"Would answering this benefit from a live web search for current information? Reply with only yes or no.\n\nQ: {question}",
        "arm_category": f"Which category of external tool, if any, would help answer this: none, calendar, gmail, or browser_or_websearch? Reply with only one of those four words.\n\nQ: {question}",
    }
    total_latency = 0.0
    answers = {}
    for field, prompt in prompts.items():
        body = {"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "think": False}
        data, latency_ms, err = _timed_post(OLLAMA_URL, {"Content-Type": "application/json"}, body, timeout=30)
        total_latency += latency_ms
        answers[field] = (data or {}).get("response", "").strip() if not err else f"ERROR: {err}"
    return {"latency_ms": total_latency, "ok": True, "answers": answers, "call_count": 4}


def qwen3_batched_schema_call(question):
    prompt = (
        "Analyze this question and answer all four fields in the schema: "
        "difficulty (1-5), is_factual_lookup (true/false), needs_web_search (true/false), "
        f"and arm_category (none/calendar/gmail/browser_or_websearch).\n\nQ: {question}"
    )
    body = {"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "think": False, "format": QWEN3_SCHEMA}
    data, latency_ms, err = _timed_post(OLLAMA_URL, {"Content-Type": "application/json"}, body, timeout=30)
    if err:
        return {"latency_ms": latency_ms, "ok": False, "raw": err}
    raw = (data or {}).get("response", "")
    try:
        parsed = json.loads(raw)
        return {"latency_ms": latency_ms, "ok": True, "answers": parsed, "call_count": 1}
    except Exception as exc:
        return {"latency_ms": latency_ms, "ok": False, "raw": f"json parse failed: {exc}: {raw}"}


def run_experiment_a():
    print("\n=== EXPERIMENT A: batching (multi-question single call vs sequential) ===", flush=True)
    results = {"jev_batched": [], "qwen3_sequential": [], "qwen3_schema_batched": []}
    for q in SCENARIOS:
        for _ in range(REPEATS):
            results["jev_batched"].append(jev_batched_call(q))
            results["qwen3_sequential"].append(qwen3_sequential_calls(q))
            results["qwen3_schema_batched"].append(qwen3_batched_schema_call(q))
        print(f"  done: {q[:50]}...", flush=True)

    summary = {}
    for name, rows in results.items():
        ok = [r for r in rows if r["ok"]]
        summary[name] = {
            "n_scenarios_run": len(rows),
            "success_rate": round(len(ok) / len(rows), 3) if rows else None,
            "avg_latency_ms": round(sum(r["latency_ms"] for r in rows) / len(rows), 1) if rows else None,
            "p95_latency_ms": round(sorted(r["latency_ms"] for r in rows)[int(len(rows) * 0.95) - 1], 1) if rows else None,
        }
    return {"summary": summary, "raw": results}


# --- Experiment B: concurrency scaling --------------------------------------

FIXED_QUESTION = "Explain how a hash table resolves key collisions."
CONCURRENCY_LEVELS = [1, 5, 10, 20]
BURST_REPEATS = 2


def qwen3_single_call(_=None):
    body = {"model": OLLAMA_MODEL, "prompt": f"Rate this question's difficulty from 1 to 5. Reply with only the digit.\n\nQ: {FIXED_QUESTION}", "stream": False, "think": False}
    data, latency_ms, err = _timed_post(OLLAMA_URL, {"Content-Type": "application/json"}, body, timeout=60)
    return {"latency_ms": latency_ms, "ok": err is None}


def jev_single_call(_=None):
    body = {"model": JEV_MODEL, "state": {"question": FIXED_QUESTION}, "questions": {"difficulty": BATCH_QUESTIONS["difficulty"]}}
    data, latency_ms, err = _timed_post(OPENROUTER_URL, JEV_HEADERS, body, timeout=60)
    return {"latency_ms": latency_ms, "ok": err is None}


def run_burst(call_fn, n_concurrent):
    t0 = time.monotonic()
    with concurrent.futures.ThreadPoolExecutor(max_workers=n_concurrent) as ex:
        futures = [ex.submit(call_fn) for _ in range(n_concurrent)]
        results = [f.result() for f in futures]
    wall_ms = (time.monotonic() - t0) * 1000
    ok = [r for r in results if r["ok"]]
    return {
        "n_concurrent": n_concurrent,
        "wall_clock_ms": round(wall_ms, 1),
        "success_count": len(ok),
        "avg_individual_latency_ms": round(sum(r["latency_ms"] for r in results) / len(results), 1) if results else None,
        "max_individual_latency_ms": round(max((r["latency_ms"] for r in results), default=0), 1),
        "effective_throughput_rps": round(n_concurrent / (wall_ms / 1000), 2) if wall_ms else None,
    }


def run_experiment_b():
    print("\n=== EXPERIMENT B: concurrency scaling ===", flush=True)
    results = {"qwen3": [], "jev": []}
    for level in CONCURRENCY_LEVELS:
        for rep in range(BURST_REPEATS):
            r_q = run_burst(qwen3_single_call, level)
            r_j = run_burst(jev_single_call, level)
            results["qwen3"].append(r_q)
            results["jev"].append(r_j)
            print(f"  concurrency={level} rep={rep}: qwen3 wall={r_q['wall_clock_ms']}ms "
                  f"throughput={r_q['effective_throughput_rps']}rps | "
                  f"jev wall={r_j['wall_clock_ms']}ms throughput={r_j['effective_throughput_rps']}rps", flush=True)
    return {"raw": results}


def main():
    exp_a = run_experiment_a()
    exp_b = run_experiment_b()
    out = {"experiment_a_batching": exp_a, "experiment_b_concurrency": exp_b}
    with open(os.path.join(os.path.dirname(__file__), "experiment_jev_parallel_and_batching_results.json"), "w") as f:
        json.dump(out, f, indent=2)
    print("\n=== EXPERIMENT A SUMMARY ===", flush=True)
    print(json.dumps(exp_a["summary"], indent=2), flush=True)
    print("\n=== EXPERIMENT B RAW (see JSON file for full table) ===", flush=True)
    for backend, rows in exp_b["raw"].items():
        print(f"  {backend}:", flush=True)
        for r in rows:
            print(f"    {r}", flush=True)


if __name__ == "__main__":
    main()

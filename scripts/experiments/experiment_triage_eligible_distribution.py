#!/usr/bin/env python3
"""Spike: does P(local) carry usable signal on the distribution _triage_simple
ACTUALLY SEES?

Why this exists. Two earlier spikes measured the triage model on a 30-question
CS-trivia golden set. Then `_classify` was run over that set and 20 of 30
turned out to be class `chat` -- which returns no cloud candidates, so
`_local_eligible(...) and _triage_simple(...)` short-circuits and the triage
function is NEVER CALLED on them. Of the 10 that did reach it, every single
one scored P(local) = 0.000. The sample was the wrong instrument twice over:
mostly ineligible, and its eligible remainder was all "design a distributed..."
hard-end questions with zero variance.

This sample is built the other way round: every question is authored to hit a
`code` or `reasoning` trigger keyword (verified at runtime by calling the real
`_classify`, never assumed), and it deliberately includes genuinely SIMPLE
code/reasoning questions -- the region the earlier set had none of, and the
only region where a routing threshold can possibly be load-bearing.

Three metrics, none of which need ground-truth labels:
  M1 VARIANCE     -- distribution of P(local). If it saturates at 0/1 the way
                     the old set did, logging it is worthless and the idea
                     dies here for a minute of compute.
  M2 INVARIANCE   -- metamorphic: meaning-preserving paraphrases should route
                     identically. Does a mid-range P(local) predict flipping?
                     Unlike the earlier cross-model-unanimity proxy this is not
                     confounded by scale offset: same model, same scale, only
                     surface form moves. CONTROL: a paraphrase that changes
                     task_class has changed the code path for a reason that is
                     not the confidence signal, and is counted separately.
  M3 THRESHOLD    -- how many decisions move if auto_triage_max_simple goes
                     2 -> 1 or 2 -> 3. Says whether the threshold is
                     load-bearing or decorative.

What this CANNOT show: whether any routing decision was correct. That needs
outcome labels which do not exist yet. This measures whether the signal is
informative and stable, not whether it is right.

Pinned to temperature=0 for measurement determinism. Note the production path
sets no options at all, so real triage runs at Ollama's default temperature --
that non-determinism is a separate finding, not something this script hides.
"""
import collections
import json
import math
import os
import sys
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))
from kage.router import _classify, _candidates, _local_eligible  # noqa: E402

OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen3:14b"
THRESHOLDS = (1, 2, 3)  # auto_triage_max_simple: default is 2

TRIAGE_PROMPT = (
    "Rate this question's difficulty from 1 to 5 "
    "(1=trivial/factual, 5=deep multi-step reasoning). "
    "Reply with only the digit, nothing else.\n\n"
    "Q: {q}"
)

# --- the sample: every entry authored to hit a code/reasoning keyword --------

CODE_SIMPLE = [
    "refactor this to a list comprehension: result = []; for x in items: result.append(x*2)",
    "write a unit test for a function that returns the sum of two integers",
    "fix this error: NameError: name 'foo' is not defined",
    "implement a function that reverses a string",
    "implement a function that checks if a number is even",
    "fix the bug where my list index is out of range on the last element",
    "write a script that prints hello world",
    "implement a function to find the max of a list",
    "refactor this to use f-strings instead of string concatenation",
    "write a class that stores a name and an age",
    "fix this error: IndentationError: unexpected indent",
    "write a unit test with pytest for a divide function",
    "implement a function that counts vowels in a string",
    "debug why my for loop runs one extra time than expected",
    "refactor this nested if statement into a single condition",
]
CODE_MEDIUM = [
    "implement a function that merges two sorted lists in linear time",
    "write a class that implements an LRU cache with get and put",
    "refactor this recursive fibonacci to use memoization",
    "debug a race condition where two threads increment a shared counter",
    "implement a binary search that handles duplicate values correctly",
    "write a unit test suite covering edge cases for a date parser",
    "fix the bug where my pagination skips the last page of results",
    "implement a decorator that retries a function three times on exception",
    "refactor this module to remove a circular import",
    "implement a function that flattens an arbitrarily nested list",
    "implement a context manager that times a block of code",
    "debug why my async function returns a coroutine instead of a value",
    "write a class that implements a thread-safe bounded queue",
    "implement a function that parses a CSV line with quoted commas",
    "fix this error: RecursionError maximum recursion depth exceeded",
]
CODE_HARD = [
    "implement a lock-free concurrent queue using compare-and-swap",
    "implement a JIT inline cache with a correct deoptimization path",
    "implement a B-tree with correct node splitting and merging",
    "write a class implementing a persistent immutable red-black tree",
    "implement a generational garbage collector with a nursery and write barrier",
    "debug a heisenbug that only appears under 64-thread contention",
    "implement a regex engine supporting backreferences without exponential blowup",
    "refactor a monolithic transaction manager into a two-phase commit protocol",
    "implement a consensus module that tolerates Byzantine faults",
    "write a class implementing hazard-pointer memory reclamation",
    "implement an incremental parser that supports error recovery",
    "implement a query planner with cost-based join reordering",
    "implement a coroutine scheduler with work stealing across cores",
    "debug memory corruption that only reproduces with ASLR disabled",
    "implement a SAT solver with conflict-driven clause learning",
]
REASONING_SIMPLE = [
    "compare a list and a tuple in Python",
    "is this correct: 2 plus 2 equals 4",
    "should i use tabs or spaces for indentation",
    "compare HTTP and HTTPS in one sentence",
    "explain why the sky appears blue",
    "evaluate whether 10 is greater than 5",
    "compare a car and a bicycle",
    "should i name a variable x or user_count",
    "is this correct: the capital of France is Paris",
    "compare hot coffee and iced coffee",
    "explain why ice floats on water",
    "evaluate whether 7 is a prime number",
    "should i wear a jacket if it is 5 degrees celsius",
    "compare a cat and a dog as a pet",
    "explain why it gets dark at night",
]
REASONING_MEDIUM = [
    "compare REST and GraphQL for a mobile client",
    "analyze the trade-off between caching and consistency",
    "explain why database indexes speed up reads but slow down writes",
    "should i use a monolith or microservices for a three-person team",
    "compare optimistic and pessimistic locking",
    "evaluate whether to use SQL or NoSQL for a social feed",
    "analyze the pros and cons of server-side rendering",
    "explain why TCP is a poor fit for real-time audio",
    "compare rate limiting with a token bucket versus a fixed window",
    "think through whether to shard a database at ten million rows",
    "analyze the trade-off between binary size and runtime speed",
    "what would happen if i removed this foreign key constraint",
    "compare eventual and strong consistency for a shopping cart",
    "evaluate whether to retry a failed payment automatically",
    "step by step, explain how a DNS lookup resolves a domain name",
]
REASONING_HARD = [
    "design a schema and indexing strategy for 100k QPS geospatial queries under 50ms",
    "analyze the amortized complexity of a dynamic array with geometric growth",
    "design a deduplication layer giving exactly-once semantics over at-least-once delivery",
    "compare Paxos and Raft including their failure modes under network partition",
    "design a multi-region write path that survives full region loss without data loss",
    "analyze why Ford-Fulkerson can run in exponential time with irrational capacities",
    "design a consensus protocol minimizing message complexity under Byzantine faults",
    "evaluate the correctness of a lock-free stack under the ABA problem",
    "design a storage engine balancing write amplification against read latency",
    "analyze the trade-off between coordinated omission and latency measurement accuracy",
    "design a scheduler guaranteeing bounded tail latency under adversarial load",
    "compare CRDTs and operational transforms for collaborative text editing",
    "design a capability-based security model for a multi-tenant kernel",
    "analyze whether linearizability can be achieved without consensus",
    "design a cache coherence protocol for a 128-core NUMA system",
]

STRATA = {
    "code_simple": CODE_SIMPLE, "code_medium": CODE_MEDIUM, "code_hard": CODE_HARD,
    "reasoning_simple": REASONING_SIMPLE, "reasoning_medium": REASONING_MEDIUM,
    "reasoning_hard": REASONING_HARD,
}

# Meaning-preserving paraphrases for M2. Each must still carry a code/reasoning
# keyword; the runtime control below reports any that nonetheless shift class.
PARAPHRASES = {
    "implement a function that reverses a string":
        ["write a function that reverses a string",
         "implement a routine to reverse a given string",
         "write a function taking a string and returning it reversed"],
    "write a unit test for a function that returns the sum of two integers":
        ["write a unit test for an add function taking two integers",
         "implement a unit test covering a two-integer addition function",
         "write a pytest unit test for a function summing two integers"],
    "fix this error: NameError: name 'foo' is not defined":
        ["debug this error: NameError: name 'foo' is not defined",
         "fix the bug causing NameError: name 'foo' is not defined",
         "fix this error where python says name 'foo' is not defined"],
    "refactor this nested if statement into a single condition":
        ["refactor these nested if statements down to one condition",
         "refactor this nested conditional into a single boolean expression",
         "refactor a nested if into one combined condition"],
    "implement a function to find the max of a list":
        ["write a function that finds the maximum value in a list",
         "implement a routine returning the largest element of a list",
         "write a function to get the max of a list of numbers"],
    "write a class that implements an LRU cache with get and put":
        ["implement a class providing an LRU cache with get and put",
         "write a class for a least-recently-used cache supporting get and put",
         "implement an LRU cache class exposing get and put methods"],
    "implement a binary search that handles duplicate values correctly":
        ["write a binary search that correctly handles duplicates",
         "implement binary search returning the right index when values repeat",
         "write a function doing binary search over a list with duplicate values"],
    "refactor this recursive fibonacci to use memoization":
        ["refactor a recursive fibonacci function to add memoization",
         "refactor this naive recursive fibonacci to cache its results",
         "refactor recursive fibonacci so repeated subproblems are memoized"],
    "debug a race condition where two threads increment a shared counter":
        ["debug why two threads incrementing a shared counter race",
         "fix the bug where concurrent threads corrupt a shared counter",
         "debug a data race on a counter incremented from two threads"],
    "implement a lock-free concurrent queue using compare-and-swap":
        ["write a lock-free concurrent queue built on compare-and-swap",
         "implement a concurrent queue that is lock-free via CAS operations",
         "implement a non-blocking concurrent queue using compare-and-swap"],
    "implement a B-tree with correct node splitting and merging":
        ["write a B-tree implementation with correct splits and merges",
         "implement a B-tree handling node splitting and merging correctly",
         "implement a B-tree data structure with proper split and merge logic"],
    "implement a SAT solver with conflict-driven clause learning":
        ["write a SAT solver using conflict-driven clause learning",
         "implement a CDCL-based SAT solver",
         "implement a satisfiability solver with clause learning on conflicts"],
    "compare a list and a tuple in Python":
        ["compare Python lists against tuples",
         "compare the difference between a list and a tuple in Python",
         "compare lists and tuples as Python data types"],
    "should i use tabs or spaces for indentation":
        ["should i indent my code with tabs or with spaces",
         "should i pick tabs or spaces when indenting",
         "should i be using tab characters or spaces to indent"],
    "evaluate whether 10 is greater than 5":
        ["evaluate whether ten is larger than five",
         "is this correct: 10 is greater than 5",
         "evaluate the claim that 10 exceeds 5"],
    "explain why the sky appears blue":
        ["explain why we see the sky as blue",
         "explain why the daytime sky looks blue",
         "explain why the sky has a blue colour"],
    "compare a cat and a dog as a pet":
        ["compare cats and dogs as household pets",
         "compare keeping a cat versus keeping a dog",
         "compare a dog and a cat as a companion animal"],
    "compare REST and GraphQL for a mobile client":
        ["compare a REST API and a GraphQL API for mobile clients",
         "compare REST against GraphQL when the consumer is a mobile app",
         "compare using REST versus GraphQL from a mobile application"],
    "analyze the trade-off between caching and consistency":
        ["analyze the trade-off between adding a cache and staying consistent",
         "analyze how caching trades off against data consistency",
         "analyze the tension between cache freshness and consistency"],
    "compare optimistic and pessimistic locking":
        ["compare optimistic locking against pessimistic locking",
         "compare the optimistic and pessimistic approaches to locking",
         "compare pessimistic versus optimistic concurrency locking"],
    "should i use a monolith or microservices for a three-person team":
        ["should a three-person team build a monolith or microservices",
         "should i pick microservices or a monolith with only three engineers",
         "should i choose a monolithic or microservice architecture for a team of three"],
    "evaluate whether to use SQL or NoSQL for a social feed":
        ["evaluate SQL versus NoSQL as the store for a social feed",
         "evaluate whether a social feed should use a SQL or NoSQL database",
         "evaluate the choice between SQL and NoSQL for storing a social feed"],
    "explain why database indexes speed up reads but slow down writes":
        ["explain why an index makes reads faster and writes slower",
         "explain why adding a database index helps reads and hurts writes",
         "explain why indexing trades write speed for read speed"],
    "compare eventual and strong consistency for a shopping cart":
        ["compare strong and eventual consistency for a shopping cart",
         "compare eventual versus strong consistency in a cart service",
         "compare the two consistency models for a shopping cart feature"],
    "design a schema and indexing strategy for 100k QPS geospatial queries under 50ms":
        ["design the schema and indexes for 100k QPS geo queries under 50ms",
         "design a data model and index plan serving 100k QPS geospatial lookups in under 50ms",
         "design schema plus indexing to answer geospatial queries at 100k QPS below 50ms"],
    "compare Paxos and Raft including their failure modes under network partition":
        ["compare Raft and Paxos and their behaviour during a network partition",
         "compare Paxos against Raft including how each fails under partition",
         "compare the failure modes of Paxos and Raft when the network partitions"],
    "design a consensus protocol minimizing message complexity under Byzantine faults":
        ["design a Byzantine fault tolerant consensus protocol with minimal messages",
         "design a consensus algorithm tolerating Byzantine faults at low message complexity",
         "design a protocol reaching consensus under Byzantine faults using fewest messages"],
    "analyze whether linearizability can be achieved without consensus":
        ["analyze if linearizability is achievable in the absence of consensus",
         "analyze whether a system can be linearizable without solving consensus",
         "analyze the question of linearizability without a consensus protocol"],
    "design a storage engine balancing write amplification against read latency":
        ["design a storage engine trading write amplification off against read latency",
         "design a storage engine that balances read latency and write amplification",
         "design an engine balancing the write amplification and read latency trade-off"],
    "evaluate the correctness of a lock-free stack under the ABA problem":
        ["evaluate whether a lock-free stack stays correct given the ABA problem",
         "evaluate a lock-free stack implementation against ABA",
         "evaluate correctness of a non-blocking stack facing the ABA problem"],
}


def triage_distribution(question):
    """Return (band, {band: prob}) using the real triage prompt + logprobs."""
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
    data = json.load(urllib.request.urlopen(req, timeout=60))
    tops = data["logprobs"][0]["top_logprobs"]
    # set membership, NOT `in "12345"` -- that is a substring test, so "" and
    # "12" would both pass and int("12") would silently become band 12.
    digits = {t["token"]: math.exp(t["logprob"]) for t in tops if t["token"] in {"1", "2", "3", "4", "5"}}
    total = sum(digits.values())
    if not total:
        return None, {}
    dist = {k: v / total for k, v in digits.items()}
    return int(max(dist, key=dist.get)), dist


def p_local(dist, max_simple):
    return sum(v for k, v in dist.items() if int(k) <= max_simple)


def evaluate(question):
    cls = _classify(question)
    eligible = bool(_candidates(cls, {})) and _local_eligible(cls)
    band, dist = triage_distribution(question)
    return {
        "question": question, "task_class": cls, "eligible": eligible, "band": band,
        "dist": {k: round(v, 5) for k, v in sorted(dist.items())},
        "p_local": {str(t): round(p_local(dist, t), 5) for t in THRESHOLDS},
    }


def main():
    results = []
    print("=== evaluating sample ===", flush=True)
    for stratum, questions in STRATA.items():
        for q in questions:
            r = evaluate(q)
            r["stratum"] = stratum
            results.append(r)
        print(f"  {stratum}: {len(questions)} done", flush=True)

    # --- CONTROL: did every authored question actually reach triage? ---------
    ineligible = [r for r in results if not r["eligible"]]
    print(f"\n=== CONTROL: eligibility ===")
    print(f"  authored: {len(results)}   eligible (triage actually runs): {len(results)-len(ineligible)}")
    if ineligible:
        print(f"  NOT ELIGIBLE ({len(ineligible)}) -- these never reach _triage_simple:")
        for r in ineligible:
            print(f"    [{r['task_class']:9s}] {r['question'][:64]}")

    elig = [r for r in results if r["eligible"]]

    # --- M1: variance of P(local) -------------------------------------------
    print("\n=== M1: P(local) distribution at max_simple=2 (eligible only) ===")
    buckets = collections.Counter()
    for r in elig:
        p = r["p_local"]["2"]
        if p <= 0.01: buckets["saturated_cloud (<=0.01)"] += 1
        elif p >= 0.99: buckets["saturated_local (>=0.99)"] += 1
        elif p < 0.15: buckets["near_cloud (0.01-0.15)"] += 1
        elif p > 0.85: buckets["near_local (0.85-0.99)"] += 1
        else: buckets["BORDERLINE (0.15-0.85)"] += 1
    for k in ["saturated_cloud (<=0.01)", "near_cloud (0.01-0.15)", "BORDERLINE (0.15-0.85)",
              "near_local (0.85-0.99)", "saturated_local (>=0.99)"]:
        print(f"  {k:28s} {buckets[k]:3d}")
    sat = buckets["saturated_cloud (<=0.01)"] + buckets["saturated_local (>=0.99)"]
    print(f"  --> saturated {sat}/{len(elig)} = {100.0*sat/max(1,len(elig)):.1f}%"
          f"   borderline {buckets['BORDERLINE (0.15-0.85)']}/{len(elig)}")

    print("\n  per stratum (mean P(local) @2, and routing split):")
    for stratum in STRATA:
        rs = [r for r in elig if r["stratum"] == stratum]
        if not rs: continue
        mean = sum(r["p_local"]["2"] for r in rs) / len(rs)
        n_local = sum(1 for r in rs if r["band"] is not None and r["band"] <= 2)
        print(f"    {stratum:18s} n={len(rs):2d}  meanP={mean:.3f}  routes_local={n_local}/{len(rs)}")

    # --- M3: threshold sensitivity ------------------------------------------
    print("\n=== M3: threshold sensitivity (eligible only) ===")
    for t in THRESHOLDS:
        n_local = sum(1 for r in elig if r["band"] is not None and r["band"] <= t)
        print(f"  max_simple={t}: routes local {n_local}/{len(elig)} = {100.0*n_local/max(1,len(elig)):.1f}%")

    # --- M2: paraphrase invariance ------------------------------------------
    print("\n=== M2: paraphrase invariance ===", flush=True)
    inv = []
    for base, variants in PARAPHRASES.items():
        base_r = next((r for r in results if r["question"] == base), None)
        if base_r is None:
            print(f"  WARNING: paraphrase base not in sample: {base[:50]}")
            continue
        var_rs = [evaluate(v) for v in variants]
        all_rs = [base_r] + var_rs
        classes = {r["task_class"] for r in all_rs}
        routes = {(r["band"] is not None and r["band"] <= 2) for r in all_rs}
        inv.append({
            "base": base, "class_stable": len(classes) == 1, "classes": sorted(classes),
            "route_flipped": len(routes) > 1,
            "base_p_local": base_r["p_local"]["2"],
            "bands": [r["band"] for r in all_rs],
            "p_locals": [r["p_local"]["2"] for r in all_rs],
        })

    class_stable = [x for x in inv if x["class_stable"]]
    class_moved = [x for x in inv if not x["class_stable"]]
    flipped = [x for x in class_stable if x["route_flipped"]]
    print(f"  paraphrase groups tested      : {len(inv)}")
    print(f"  task_class stayed constant    : {len(class_stable)}  (control: the valid comparisons)")
    print(f"  task_class CHANGED            : {len(class_moved)}  (excluded -- different code path, not a confidence failure)")
    print(f"  route FLIPPED (class stable)  : {len(flipped)}/{len(class_stable)}")
    if class_moved:
        print("  class-changing paraphrases:")
        for x in class_moved:
            print(f"    {x['classes']}  {x['base'][:58]}")
    if flipped:
        print("  flipped groups (does base P(local) predict this?):")
        for x in sorted(flipped, key=lambda y: y["base_p_local"]):
            print(f"    baseP={x['base_p_local']:.3f} bands={x['bands']} {x['base'][:50]}")
    stable_nonflip = [x for x in class_stable if not x["route_flipped"]]
    if class_stable:
        def mid(xs):
            return sum(1 for x in xs if 0.15 < x["base_p_local"] < 0.85)
        print(f"\n  of FLIPPED groups, base P(local) in borderline band: {mid(flipped)}/{len(flipped)}")
        print(f"  of STABLE  groups, base P(local) in borderline band: {mid(stable_nonflip)}/{len(stable_nonflip)}")

    out = {"results": results, "invariance": inv}
    with open(os.path.join(os.path.dirname(__file__), "experiment_triage_eligible_distribution_results.json"), "w") as f:
        json.dump(out, f, indent=2)
    print("\nwrote experiment_triage_eligible_distribution_results.json")


if __name__ == "__main__":
    main()

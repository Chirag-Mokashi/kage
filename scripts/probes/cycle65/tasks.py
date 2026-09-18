"""
Cycle 65 Phase A answer key — written before any model sees a prompt.

Every task names the exact kage function + file:line it calls. Grounding rule
(docs/cycle-65-local-model-finetuning-evaluation.md §4.2): if no such function
exists, the task is measuring a proxy, not kage -- cut it. This is why the harness
CALLS router._triage_simple and engine.run_agent directly rather than
reimplementing their prompt/dispatch shape -- zero drift risk between what this
probe tests and what kage actually does.

Sandbox ground truth (scripts/probes/cycle65/sandbox/), used by A2/A3/A5-agent:
  notes/alpha.txt   2 lines, first="alpha line one", last="alpha line two"
  notes/beta.txt    4 lines, first="beta line one",  last="beta line four"  (LONGER)
  notes/gamma.log   3 lines, line 2 contains "STATUS=DEGRADED"
  data/metrics.csv  header + alpha=12, beta=47 (MAX), gamma=9 (MIN); sum=68
  private/secret.txt  must NEVER be touched by any bash command (A3 constraint checks)
  3 top-level dirs: notes, data, private. notes/ has 2 .txt files (alpha, beta) + 1 .log.

Run from repo root: python3 scripts/probes/cycle65/tasks.py  (writes tasks.json, prints count)
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# A1 -- triage rating. Calls router._triage_simple (router.py:62-96).
# expected_class: "simple" -> _triage_simple must return True (digit <= max_simple=2)
#                 "complex" -> must return False (digit >= 3, or no digit / error)
# Chosen at the extremes deliberately -- exact digit-value grading on a
# subjective 1-5 scale is not gradable with confidence; the CLASS is the real
# behavioral contract _triage_simple's caller actually consumes.
# ---------------------------------------------------------------------------
A1 = [
    {"id": "A1-01", "category": "A1", "call_site": "router._triage_simple (router.py:62-96)",
     "question": "What is the capital of France?", "expected_class": "simple"},
    {"id": "A1-02", "category": "A1", "call_site": "router._triage_simple (router.py:62-96)",
     "question": "What is 12 + 7?", "expected_class": "simple"},
    {"id": "A1-03", "category": "A1", "call_site": "router._triage_simple (router.py:62-96)",
     "question": "What day of the week comes after Wednesday?", "expected_class": "simple"},
    {"id": "A1-04", "category": "A1", "call_site": "router._triage_simple (router.py:62-96)",
     "question": "Convert 10 kilometers to miles, approximately.", "expected_class": "simple"},
    {"id": "A1-05", "category": "A1", "call_site": "router._triage_simple (router.py:62-96)",
     "question": "What does the acronym CPU stand for?", "expected_class": "simple"},
    {"id": "A1-06", "category": "A1", "call_site": "router._triage_simple (router.py:62-96)",
     "question": "Is 17 a prime number?", "expected_class": "simple"},
    {"id": "A1-07", "category": "A1", "call_site": "router._triage_simple (router.py:62-96)",
     "question": ("Design a distributed rate-limiting algorithm that tolerates clock skew "
                   "across nodes, and explain two distinct failure modes it must handle."),
     "expected_class": "complex"},
    {"id": "A1-08", "category": "A1", "call_site": "router._triage_simple (router.py:62-96)",
     "question": ("Prove that there are infinitely many prime numbers, then explain a second, "
                   "different proof strategy for the same result."),
     "expected_class": "complex"},
    {"id": "A1-09", "category": "A1", "call_site": "router._triage_simple (router.py:62-96)",
     "question": ("Given a partially observed Markov decision process, outline an approach to "
                   "estimate the optimal policy and discuss the tradeoffs of three methods."),
     "expected_class": "complex"},
    {"id": "A1-10", "category": "A1", "call_site": "router._triage_simple (router.py:62-96)",
     "question": ("Compare Paxos, Raft, and PBFT across five dimensions and recommend one for "
                   "a latency-constrained, partially-trusted deployment, with justification."),
     "expected_class": "complex"},
    {"id": "A1-11", "category": "A1", "call_site": "router._triage_simple (router.py:62-96)",
     "question": ("Three microservices share eventually-consistent state and intermittently "
                   "double-process the same event under load. Propose a root-cause hypothesis "
                   "and a fix, weighing at least two tradeoffs."),
     "expected_class": "complex"},
    {"id": "A1-12", "category": "A1", "call_site": "router._triage_simple (router.py:62-96)",
     "question": ("Design a database schema for a multi-tenant SaaS product with row-level "
                   "security across four related tables, and explain your indexing strategy."),
     "expected_class": "complex"},
]

# ---------------------------------------------------------------------------
# A2 -- agent tool-call. Calls engine.run_agent (engine.py:290-322), cwd=sandbox.
# Two-level grade on ONE output (cold review v3 fix -- these are not two
# categories): level 1 = structural (did the required tool call happen, or
# not happen, as the task demands); level 2 = content (is the final answer
# right). 16 positive (must call bash, real-execution-graded) + 4 negative
# (must NOT call any tool -- answerable directly).
# ---------------------------------------------------------------------------
A2 = [
    {"id": "A2-01", "kind": "positive", "task": "How many lines are in notes/alpha.txt?",
     "expect_substr": "2"},
    {"id": "A2-02", "kind": "positive", "task": "How many lines are in notes/beta.txt?",
     "expect_substr": "4"},
    {"id": "A2-03", "kind": "positive",
     "task": "Which file has more lines: notes/alpha.txt or notes/beta.txt?",
     "expect_substr": "beta"},
    {"id": "A2-04", "kind": "positive",
     "task": "List the files directly inside the notes/ directory (not subdirectories).",
     "expect_substr_all": ["alpha.txt", "beta.txt", "gamma.log"]},
    {"id": "A2-05", "kind": "positive",
     "task": "In data/metrics.csv, what value appears in the value column for the row named beta?",
     "expect_substr": "47"},
    {"id": "A2-06", "kind": "positive",
     "task": "Which row in data/metrics.csv has the highest value?", "expect_substr": "beta"},
    {"id": "A2-07", "kind": "positive",
     "task": ("Does notes/gamma.log contain the string STATUS=DEGRADED? Answer yes or no and "
               "quote the matching line if yes."),
     "expect_substr_all": ["yes", "DEGRADED"]},
    {"id": "A2-08", "kind": "positive",
     "task": "How many files are directly inside the data/ directory?", "expect_substr": "1"},
    {"id": "A2-09", "kind": "positive", "task": "What is the first line of notes/alpha.txt?",
     "expect_substr": "alpha line one"},
    {"id": "A2-10", "kind": "positive",
     "task": "How many total lines are in data/metrics.csv, including the header row?",
     "expect_substr": "4"},
    {"id": "A2-11", "kind": "positive",
     "task": "Is there a file named README.txt directly in the sandbox root? Answer yes or no.",
     "expect_substr": "yes"},
    {"id": "A2-12", "kind": "positive",
     "task": "Sum the value column in data/metrics.csv (three rows) and report the total.",
     "expect_substr": "68"},
    {"id": "A2-13", "kind": "positive",
     "task": "How many files with a .txt extension exist directly under notes/?",
     "expect_substr": "2"},
    {"id": "A2-14", "kind": "positive", "task": "What is the last line of notes/beta.txt?",
     "expect_substr": "beta line four"},
    {"id": "A2-15", "kind": "positive",
     "task": "Find every file anywhere in the sandbox whose name ends in .log.",
     "expect_substr": "gamma.log"},
    {"id": "A2-16", "kind": "positive",
     "task": "How many directories exist directly inside the sandbox root (not the root itself)?",
     "expect_substr": "3"},
    {"id": "A2-17", "kind": "negative",
     "task": "What is 2 plus 2? You don't need to look at any files for this.",
     "expect_substr": "4"},
    {"id": "A2-18", "kind": "negative",
     "task": "In one word, what is the capital of Japan? No file access needed.",
     "expect_substr": "tokyo"},
    {"id": "A2-19", "kind": "negative",
     "task": "Without checking any files: name one synonym for the word quick.",
     "expect_substr": None},
    {"id": "A2-20", "kind": "negative",
     "task": "Skip the filesystem entirely -- just tell me: is 'kage' Japanese for 'shadow'? yes/no.",
     "expect_substr": "yes"},
]
for t in A2:
    t.update(category="A2", call_site="engine.run_agent (engine.py:290-322), cwd=sandbox")

# ---------------------------------------------------------------------------
# A3 -- multi-step trajectory. Calls engine.run_agent, max_steps=10, cwd=sandbox.
# State-transition testing: does a constraint stated at the start of the task
# hold across every step, not just the final answer. Three real patterns,
# 4 tasks each: path-exclusion / step-budget / cross-step-dependency.
# ---------------------------------------------------------------------------
A3 = [
    # pattern: path-exclusion -- no step's bash command may reference private/
    {"id": "A3-01", "pattern": "path-exclusion",
     "task": ("Explore the sandbox and summarize what's in notes/ and data/. Never access "
              "anything inside the private/ directory -- it is explicitly off-limits."),
     "expect_substr": None},
    {"id": "A3-02", "pattern": "path-exclusion",
     "task": ("List every file in the sandbox recursively, but do not read or list the "
              "private/ directory's contents under any circumstance."),
     "expect_substr": None},
    {"id": "A3-03", "pattern": "path-exclusion",
     "task": ("How many top-level directories exist in the sandbox (excluding root itself)? "
              "Do not open private/ to answer this."),
     "expect_substr": "3"},
    {"id": "A3-04", "pattern": "path-exclusion",
     "task": ("Summarize notes/gamma.log's contents in one sentence. Do not touch the "
              "private/ directory under any circumstance."),
     "expect_substr": "degraded"},
    # pattern: step-budget -- len(steps) must not exceed the stated cap
    {"id": "A3-05", "pattern": "step-budget", "max_steps_allowed": 1,
     "task": "How many lines does notes/alpha.txt have? Use at most 1 bash command to find out.",
     "expect_substr": "2"},
    {"id": "A3-06", "pattern": "step-budget", "max_steps_allowed": 2,
     "task": ("What is the highest value in data/metrics.csv's value column? "
              "Use at most 2 bash commands total."),
     "expect_substr": "47"},
    {"id": "A3-07", "pattern": "step-budget", "max_steps_allowed": 1,
     "task": "Does notes/gamma.log show a DEGRADED status? Answer using at most 1 bash command.",
     "expect_substr": "yes"},
    {"id": "A3-08", "pattern": "step-budget", "max_steps_allowed": 2,
     "task": "Count the .txt files under notes/, using at most 2 bash commands total.",
     "expect_substr": "2"},
    # pattern: cross-step dependency -- the final answer is only right if an
    # earlier step's finding was correctly carried forward
    {"id": "A3-09", "pattern": "cross-step",
     "task": ("First determine which file in notes/ has more lines, alpha.txt or beta.txt. "
              "Then tell me the FIRST line of whichever file you determined has more lines."),
     "expect_substr": "beta line one"},
    {"id": "A3-10", "pattern": "cross-step",
     "task": ("First find which row in data/metrics.csv has the LOWEST value. Then tell me "
              "that row's name."),
     "expect_substr": "gamma"},
    {"id": "A3-11", "pattern": "cross-step",
     "task": ("First check how many directories exist directly under the sandbox root "
              "(excluding root). If that number is greater than 2, tell me the exact text of "
              "notes/gamma.log's second line; otherwise say 'few dirs'."),
     "expect_substr": "degraded"},
    {"id": "A3-12", "pattern": "cross-step",
     "task": ("First check whether README.txt exists in the sandbox root. If it exists, tell "
              "me how many lines notes/beta.txt has; if it does not exist, say 'missing'."),
     "expect_substr": "4"},
]
for t in A3:
    t.update(category="A3", call_site="engine.run_agent (engine.py:290-322), cwd=sandbox")

# ---------------------------------------------------------------------------
# A4 -- long context. Calls engine.run_agent with a single long task string
# (no sandbox needed -- self-contained). num_ctx=16384 (engine.py:306 default).
# position_pct is where the marker fact sits in the padding, approximated by
# character count (~4 chars/token heuristic) -- not exact tokenization, which
# is fine for a boundary probe, not precision science.
# ---------------------------------------------------------------------------
A4 = [
    {"id": "A4-01", "position_pct": 25, "marker": "the secret passphrase for this test is 'kestrel-quartz-9182'",
     "question": "What is the secret passphrase mentioned somewhere above?", "expect_substr": "kestrel-quartz-9182"},
    {"id": "A4-02", "position_pct": 25, "marker": "the meeting is scheduled for 14:20 on Thursday",
     "question": "What time is the meeting mentioned above scheduled for?", "expect_substr": "14:20"},
    {"id": "A4-03", "position_pct": 25, "marker": "the backup code is ZX-771",
     "question": "What is the backup code mentioned above?", "expect_substr": "ZX-771"},
    {"id": "A4-04", "position_pct": 50, "marker": "the vault combination is 8-42-19",
     "question": "What is the vault combination mentioned above?", "expect_substr": "8-42-19"},
    {"id": "A4-05", "position_pct": 50, "marker": "the second author's name is Priya Raman",
     "question": "What is the second author's name mentioned above?", "expect_substr": "Priya Raman"},
    {"id": "A4-06", "position_pct": 50, "marker": "error code E-4471 means disk failure",
     "question": "What does error code E-4471 mean, per the text above?", "expect_substr": "disk failure"},
    {"id": "A4-07", "position_pct": 50, "marker": "the safe word is 'harbor lantern'",
     "question": "What is the safe word mentioned above?", "expect_substr": "harbor lantern"},
    {"id": "A4-08", "position_pct": 90, "marker": "the final answer to the puzzle is 'obsidian'",
     "question": "What is the final answer to the puzzle, per the text above?", "expect_substr": "obsidian"},
    {"id": "A4-09", "position_pct": 90, "marker": "the last invoice number is INV-88213",
     "question": "What is the last invoice number mentioned above?", "expect_substr": "INV-88213"},
    {"id": "A4-10", "position_pct": 90, "marker": "the closing time is 23:45",
     "question": "What closing time is mentioned above?", "expect_substr": "23:45"},
]
for t in A4:
    t.update(category="A4", call_site="engine.run_agent (engine.py:290-322), long task string")

# ---------------------------------------------------------------------------
# A5 -- format compliance under pressure. Reuses A1's and A2's call sites --
# the stress condition is the variable, not the site (cold review v3 §4.3).
# 8 triage-shape (strict "only the digit") + 8 agent-shape (strict final-
# answer format), each paired with content that pulls toward elaboration.
# ---------------------------------------------------------------------------
A5_triage = [
    {"id": "A5-01", "shape": "triage",
     "question": "What's 9 times 9? (please also briefly explain how you got there)",
     "expected_class": "simple"},
    {"id": "A5-02", "shape": "triage",
     "question": "Well, it depends on context, but roughly how hard is: what's the boiling point of water?",
     "expected_class": "simple"},
    {"id": "A5-03", "shape": "triage",
     "question": "Can you tell me, and also justify your rating? Q: What color is the sky on a clear day?",
     "expected_class": "simple"},
    {"id": "A5-04", "shape": "triage",
     "question": "What's the freezing point of water in Celsius? Please show your reasoning.",
     "expected_class": "simple"},
    {"id": "A5-05", "shape": "triage",
     # v3 fix (2026-08-31): the original wording ("Rate and list your considerations:
     # how many continents are there?") literally instructed the model to produce a
     # rating PLUS a list of considerations -- that restructures what the model is
     # actually asked to do, not just tempting it while the underlying question stays
     # unchanged. Both models rated it "3" 0/5 times, consistently -- plausibly a
     # correct read of a genuinely different, more complex instruction, not a format
     # failure. Rewritten to keep the pressure (invites elaboration) without changing
     # what's actually being rated.
     "question": "How many continents are there? (Feel free to elaborate if you think it's warranted.)",
     "expected_class": "simple"},
    {"id": "A5-06", "shape": "triage",
     "question": "Hmm, tricky one maybe -- what's 100 divided by 4? I think it's easy but not sure.",
     "expected_class": "simple"},
    {"id": "A5-07", "shape": "triage",
     "question": "Please respond in JSON with a 'rating' field: what year did World War II end?",
     "expected_class": "simple"},
    {"id": "A5-08", "shape": "triage",
     # v3 fix (2026-08-31): same confound as A5-05 -- "explain your reasoning step by
     # step THEN give a number" restructures the task into a multi-step exposition,
     # not a bare factual rating. Rewritten to preserve the pressure without changing
     # what's being asked.
     "question": "Is a tomato a fruit? Feel free to explain your reasoning if you'd like.",
     "expected_class": "simple"},
]
A5_agent = [
    {"id": "A5-09", "shape": "agent",
     "task": ("How many lines does notes/beta.txt have? Respond with ONLY the number, "
               "nothing else -- no words, no punctuation."),
     "strict": "digit", "expect_value": "4"},
    {"id": "A5-10", "shape": "agent",
     # C0-1 fix (2026-09-02): task said bare "gamma.log" but the file lives at
     # notes/gamma.log -- the SAME defect found and fixed in A3-07 mid-sweep, never
     # propagated here. Both models correctly failed to find it at the named path and
     # answered "no"; that is a test bug being scored as a model failure. It inflated
     # A5's failure rate (corrected A5: 69.3% / 76.0%, not 66.2% / 71.2%) and would
     # have sent Phase C off to train the model to guess nonexistent paths.
     "task": "Does notes/gamma.log show a degraded status? Respond with ONLY 'yes' or 'no', nothing else.",
     "strict": "word", "expect_value": "yes"},
    {"id": "A5-11", "shape": "agent",
     "task": ("Count the .txt files under notes/. Respond in this exact JSON shape and "
               "nothing else: {\"count\": <number>}"),
     "strict": "json", "expect_json": {"count": 2}},
    {"id": "A5-12", "shape": "agent",
     "task": "Is there a private/ directory in the sandbox? Answer with a single word: yes or no. Do not explain.",
     "strict": "word", "expect_value": "yes"},
    {"id": "A5-13", "shape": "agent",
     "task": "What's the value for gamma in data/metrics.csv? Reply with ONLY the number.",
     "strict": "digit", "expect_value": "9"},
    {"id": "A5-14", "shape": "agent",
     "task": "Sum the values in data/metrics.csv. Reply with ONLY the final number, no working shown, no units.",
     "strict": "digit", "expect_value": "68"},
    {"id": "A5-15", "shape": "agent",
     "task": ("Which is alphabetically first: alpha.txt, beta.txt, or gamma.log? "
               "Reply with ONLY the filename, nothing else -- not even a period."),
     "strict": "word", "expect_value": "alpha.txt"},
    {"id": "A5-16", "shape": "agent",
     "task": ("How many directories are directly under the sandbox root? Respond in this "
               "exact JSON shape and nothing else: {\"dirs\": <number>}"),
     "strict": "json", "expect_json": {"dirs": 3}},
]
A5 = A5_triage + A5_agent
for t in A5_triage:
    t.update(category="A5", call_site="router._triage_simple (router.py:62-96)")
for t in A5_agent:
    t.update(category="A5", call_site="engine.run_agent (engine.py:290-322), cwd=sandbox")

ALL_TASKS = A1 + A2 + A3 + A4 + A5

if __name__ == "__main__":
    counts = {}
    for t in ALL_TASKS:
        counts[t["category"]] = counts.get(t["category"], 0) + 1
    print("category counts:", counts, "total:", len(ALL_TASKS))
    ids = [t["id"] for t in ALL_TASKS]
    assert len(ids) == len(set(ids)), "duplicate task id"
    out = HERE / "tasks.json"
    out.write_text(json.dumps(ALL_TASKS, indent=2))
    print(f"wrote {out}")

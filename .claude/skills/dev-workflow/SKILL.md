---
name: dev-workflow
description: kage's locked 7-step implementation gate — cloud plans and reviews, local (Qwen3) writes all code and tests, local runs them. Covers how to write a task description a 14B model can actually execute, the kage ask dispatch mechanics and its known failure modes, how to apply and grade what comes back, and the mistake-log format that feeds Layer 6. Use before writing any implementation code or test in this repo, and whenever a cycle moves from pitch to execution.
compatibility: kage-specific. Requires Ollama running with qwen3:14b, the kage CLI on PATH via uv, a seeded `scratch` identity, and Bash. The prompt-craft guidance generalizes to any weaker-executor handoff; the invocations and failure modes are this stack's.
---

# Dev Workflow

Cloud plans and reviews. **Local writes every line of implementation code and every test.**
Local runs them. The three roles do not collapse.

The instant cloud writes the code itself, the review step has nothing independent to check,
and — the part that actually costs something — **the learning signal is destroyed.** That
signal is the entire reason the split exists. The code is the byproduct.

---

## The seven steps

```
1. PLAN code     → cloud    a task DESCRIPTION, not code
2. WRITE code    → local    Qwen3 implements it
3. REVIEW code   → cloud    NEVER skipped
4. PLAN tests    → cloud    what to test and why
5. WRITE tests   → local    Qwen3 implements it
6. REVIEW tests  → cloud    NEVER skipped
7. RUN tests     → local    uv run pytest, via Bash
```

Tests are written after **every** step, never batched at the end.

**Step 8 (release ritual) is gated, not auto-chained.** A green suite is not authorization
to ship. Report that 1–7 are done and wait for Chirag's explicit go-ahead before invoking
the `release-ritual` skill. Same reasoning as CLAUDE.md's "suggest, don't execute."

---

## Step 1 is a description, not a diff

**This is the rule most likely to be violated, because violating it feels efficient.**

If cloud writes the literal final code and local's only job is to echo it back
byte-identical, the workflow still *looks* followed — local was dispatched, a diff was
verified, tests passed. But every correction that surfaces is a *transcription-fidelity*
failure (truncation, a mangled docstring, lost indentation), not a *code-quality* failure.
That teaches nothing about how to phrase a task so a 14B model implements it correctly,
which is the only thing `kage learn` can actually optimize. **Transcription produces zero
learning signal and is deprecated for authoring code and tests.**

The line to hold:

| Cloud supplies (specification) | Local supplies (implementation) |
|---|---|
| File and insertion point | The function body |
| Exact signature and return type | Control flow, error handling shape |
| Named seams to reuse (`_cli._write_audit`, `guard.neutralize`) | The calls to them |
| Edge cases that must be handled, stated as behavior | How they're handled |
| What "done" looks like | |

Giving the signature is specification. Giving the body is transcription.

### Writing a description Qwen3 can execute

Qwen3 14B is materially weaker at *reasoning* and reliable at *following precise
instructions*. So remove every inference the task doesn't strictly require. Do not make it
derive the design; hand it the design in prose and let it write the code.

A good dispatch names, explicitly:

- **The file and where** — "in `src/kage/serve.py`, add a method to `_Handler`, directly
  after `start_time`"
- **The exact signature** — including type hints and defaults
- **The behavior**, as prose, including *why* — one or two sentences
- **The seams to reuse, by name** — otherwise it reinvents them. This is the single
  highest-value line in most dispatches.
- **Every edge case it must handle**, stated as a condition, not a hint
- **The constraints** — match surrounding style; no comments unless the repo's own rule
  calls for one; do not refactor adjacent code; do not add imports beyond those named
- **Output format** — "output only the code, no markdown fences, no commentary"

Anti-patterns that produce garbage: "make it robust", "handle errors appropriately",
"follow best practices", "you know what to do". Every one of those is a reasoning task
handed to the component least able to do it.

---

## Step 2 — dispatch mechanics

```bash
uv run kage ask "$(cat spec.txt)" --limit 1 --no-sources --identity scratch
```

Every flag is load-bearing — each was earned by a live failure:

- **`--identity scratch`** — `_detect_arms` scans the raw prompt text for keywords
  (`browser`, `calendar`, `event`, `email`, `article`…). A spec that merely *contains* one
  as a literal string fires a **real** arm call mid-generation — live Calendar.app, live
  Playwright — bloating the prompt past `ollama_num_ctx` and silently truncating the
  output. No exception, just a short answer. Arms are configured per-identity, so an
  identity with none configured is a hard guarantee rather than a hope.
- **`scratch` must be pre-seeded** — with zero notes, retrieval returns empty context and
  the local system prompt's own rule takes over: Qwen3 returns *"I don't know — nothing in
  your notes covers this"* instead of doing the task. Deterministic, not a flake. Fix once
  per kage home: `kage remember --identity scratch --yes '<placeholder>'`
- **`--limit 1`** — never the default (injects unrelated notes that bleed into output),
  never `0` (unhandled ChromaDB `TypeError`).
- **`--no-sources`** — keeps the trailer out of the captured text.

**Say "Output", never "Reply"** in the prompt — `reply` is a registered gmail arm trigger.

### The output ceiling — measured, not estimated

A single completion truncates at **~140–150 output lines regardless of prompt size**
(confirmed twice in Cycle 63: a 325-line prompt and a 188-line prompt both cut at ~143).
The ceiling is on *output* tokens, so trimming the prompt does not help. **Split the work
into chunks whose expected output is ≤110 lines each.** Chunk at natural boundaries — one
function, one test — so each piece is independently reviewable.

---

## Step 3 — review what came back

Cloud reviews the *generated* code. This is where cross-model review earns its cost: a
stronger model checking a weaker one's actual output. Check, in order:

1. **Does it parse?** `python3 -c "import ast; ast.parse(open(p).read())"`
2. **Did it use the named seam, or reinvent one?** The most common real defect.
3. **Does it handle every edge case the description named?** Check each by name.
4. **Did it wander outside scope** — refactored something adjacent, added an unrequested
   abstraction, "improved" a nearby line?
5. **Docstring integrity** — Qwen3 sometimes collapses `"""…"""` to a single `"`, a syntax
   error that a whitespace-insensitive diff cannot see. Grep the marker count.
6. **`uvx ruff@0.16.2 check <file>`** — and confirm any finding is genuinely new by
   `git stash`-ing and re-running against the unmodified file.

### Applying it

**Never via the Edit or Write tool.** Those are cloud authoring, which is the exact
collapse this gate prevents. Apply through Bash — a `cp`, or a Python script doing
anchor-based replacement with a **uniqueness assert** before it writes:

```python
count = content.count(old)
assert count == 1, f"expected 1 occurrence, found {count}"
```

That assert is not ceremony. It has caught a bad anchor that would have silently replaced
the wrong block.

If comparing text, use **`diff -w`, not `diff -b`** — `-b` ignores whitespace *amount* but
not whitespace *absence*, so it will pass a line that lost its entire leading indentation.
(Found live, Cycle 64.)

---

## Cold review — who reviews depends on who authored

The load-bearing axis is **who authored the artifact**, not whether a review step exists.

- **Cross-model review → always keep.** Cloud reviewing Qwen3's code and tests (steps 3
  and 6). Cloud cannot have "already verified" what a 14B model wrote.
- **Pitches are authored by cloud** → their cold review must come from an *independent*
  context (a subagent, or a fresh session). Cloud is warm on its own pitch.
- **Security-critical or complex steps** (egress, gate logic, auth, model wiring) get a
  subagent cold review *in addition* to cloud-inline, because cloud wrote the spec and is
  warm on the design even when cold on the code.
- **Self-review → drop.** Do not spawn a subagent to re-check cloud's own reasoning on
  Opus 5; supply the evidence standard instead of a "double-check yourself" instruction.

Tag each step **mechanical / security-critical / complex** when writing the plan, and
schedule the subagent passes then — not after something breaks.

---

## The mistake log — the actual deliverable

After every cloud correction of local's output:

```bash
kage remember --project kage-corrections --yes --identity personal "Correction log -- <feature> Step N (date): ..."
```

`kage learn` reads these (`memories.project = 'kage-corrections'`, FTS-matched on
`"correction" "log"` — so keep that phrase literally in the text) and runs ProTeGi over
them to rewrite the prompt templates local is dispatched with. Monitor auto-triggers a pass
at 7+ new corrections. A log entry that ProTeGi cannot learn from is wasted.

Make each entry contain, explicitly:

- **What the dispatch asked for** — quote or summarize the instruction that failed
- **What local actually produced** — the specific wrong output
- **Why it's wrong** — the real consequence
- **`Pattern:`** — the generalizable lesson, on its own line. *This is the line ProTeGi
  extracts.* "Qwen3 got it wrong" is not a pattern. "A spec that names a seam without
  saying *use this, don't reimplement* gets a reimplementation" is.

Log **bidirectionally** — cloud-introduced bugs too. Cycle 64's own entry records two
cloud errors and zero local ones, which is itself information.

---

## When the gate legitimately bends

It has bent exactly once as policy: Cycle 55, after repeated *demonstrated* local failures
at pure shell/heredoc **delivery mechanics** — not design — Chirag approved cloud applying
an already-fully-specified fix. Conditions that made it legitimate: the failure was
mechanical rather than intellectual, the fix was already specified in full, Chirag approved
it explicitly, and each instance was logged.

That is the whole bar. "Local is slow" and "this is faster" are not on it.

---

## Ceiling

`ponytail:` this skill optimizes the *handoff*; it does not verify that local's output is
semantically correct — that is step 3's job and step 7's, and a passing test suite is the
only real proof. The prompt-improvement loop is also currently **manual in-session** plus
**`kage learn` in batch**; there is no mechanism that automatically feeds a correction back
into the *next* dispatch within the same session. Upgrade path if that bites: have step 1
read the active learned prompt for the `code` class (`kage learn --status`) and prepend it.
Not built — the corrections corpus is still small enough that in-session memory covers it.

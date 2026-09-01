---
name: research-verification
description: Verifies technical or factual claims using executable ground truth and primary sources before locking an engineering decision. Use when validating research findings, checking a library/tool/API/licensing claim, resolving sources that contradict each other, or before writing any pitch or cycle doc that depends on an external claim being true.
license: MIT (workflow skeleton adapted from daymade/claude-code-skills fact-checker, MIT; extended)
compatibility: Requires python3 (stdlib only) for scripts/verify.py; the kage CLI (kage ask --limit 1) with its browser/websearch arms for local extraction; bash for executable claims (compile probes, curl, CLI --help); WebFetch/WebSearch for cloud-side gather and judgment.
metadata:
  origin: daymade/claude-code-skills fact-checker (MIT) — checklist, comparison table, status codes, and ambiguity/precision/time-sensitivity guidance reused; the executable-ground-truth tier, the SCRIPT/LOCAL/CLOUD routing split, and the Step 6 operational-knowledge-capture gates are original to kage, validated live 2026-08-03/04 across 16 local-model extraction runs (including deliberate fabrication traps), script-level failure-path tests, and a full voice-stack probing pass (STT/TTS/VAD/speaker-ID/orchestrator)
---

# Research Verification

Verify a claim before it locks an engineering decision. A claim is a lead, not a fact, until it survives this workflow — and a claim that contradicts something already verified on this machine is a signal to re-check the *new* claim, not a reason to overwrite the old evidence.

## When to use

Trigger when:
- Validating a research agent's or web search's findings before applying them to a locked decision
- Checking a library, model, API, or licensing claim ("does X still exist," "is Y discontinued," "does Z support this")
- Two sources disagree and it matters which one is right
- About to write a pitch/cycle doc whose design depends on an external fact
- **Stating a fact about kage's own repo or history** — how many releases a branch spans,
  when a tag was cut, how long a PR has been open, how many call sites a seam has, when a
  file last changed. These are **rank-1 SCRIPT-tier**: one `git`/`gh` command, free,
  deterministic, no ambiguity. They are also the easiest claims in the whole taxonomy to
  state from memory *without noticing you are making a claim at all*, because they feel
  like recall rather than research — see the failure below.

**A self-claim is a claim.** Step 6g already says a fact kage recorded about itself is
"just one kage made about itself — treat it exactly like an external one." Applied at
*trigger* time, that means: a number about this repo, written into a durable doc, gets
computed before it is written. Proven case, 2026-08-31: a `release-ritual` skill edit
asserted a PR "stayed open across **six** separate release rituals (v0.56.0–v0.62.0)" and
that its title sat "**three** releases stale." Both were fabricated — the truth was four
and one — and both were checkable by a single loop over `git log -1 --format=%ci <tag>`
compared against `gh pr view <N> --json createdAt`. The claims were typed into a file
whose own second paragraph reads *"Every count in this ritual is computed, never
recalled."* The rule was on screen, in bold, and did not fire, because the number was
never recognized as a **claim** in the first place — it was mistaken for a memory. That
recognition step is what this trigger exists to supply.

## Three executors

| Tier | Executor | Cost | Good at | Never give it |
|---|---|---|---|---|
| **SCRIPT** | `scripts/verify.py`, bash, compile probes | free, deterministic | Structured data, running the real thing, anything with an exact answer | Prose, semantics |
| **LOCAL** | Qwen3 via `kage ask --limit 1` | $0 against the Claude quota — outside the pool, not merely cheaper | Extracting a named field or verbatim sentence from a page | Any judgment call |
| **CLOUD** | Claude (this session) | the scarce resource | Scoping, stance, contradiction, applying results | Bulk page reading |

**Governing rule: structured → SCRIPT · prose → LOCAL · judgment → CLOUD.** Always do the cheapest thing that can actually answer.

## Task routing — every sub-task, assigned

The point is not that most *steps* go local; it is that every **token-heavy** sub-task does. CLOUD appears often below but only ever on tiny inputs — it reads ~30-token quotes, never pages.

| # | Sub-task | Tier | Volume |
|---|---|---|---|
| 1a | Identify which locked decision is at stake | CLOUD | tiny |
| 1b | Split bundled prose into atomic one-fact claims | **LOCAL** | heavy (whole report) |
| 1c | Name the exact field/phrase that settles each claim | CLOUD | tiny |
| 1d | State what would falsify each claim | CLOUD | tiny |
| 2a | Reachability + which tier should handle the URL | **SCRIPT** | free |
| 2b | Does an executable probe exist for this claim? | CLOUD | tiny |
| 3a | Fetch structured data (JSON APIs) | **SCRIPT** | free |
| 3b | Run the executable probe (compile, CLI, live API) | **SCRIPT** | free |
| 3c | Extract quote from an unstructured page | **LOCAL** | heavy (whole page) |
| 3d | Discovery search for candidate URLs | **LOCAL**\* | heavy |
| 4a | Assign source rank | CLOUD | tiny |
| 4b | Stance: supports / contradicts / silent | CLOUD | tiny (~30 tok/claim) |
| 4c | Contradiction vs kage's own verified history | CLOUD | tiny |
| 5 | Decide and write what survives | CLOUD | small |
| 6a | Jot a scratch note on any setup/environment fact found | whichever tier is already executing | tiny |
| 6b | Did the decision this fact supports actually lock? | CLOUD | tiny |
| 6c | Re-run the fix in isolation to confirm root cause vs symptom | **SCRIPT** | free |
| 6d | Judge: root-cause fix, or a band-aid likely to rot? | CLOUD | tiny |
| 6e | Stamp the promoted fact with today's date | **SCRIPT** | free |
| 6f | Name the condition that would invalidate this fact | CLOUD | tiny |
| 6g | Re-check a promoted fact before relying on it later | **SCRIPT** | free |
| 6h | Interpret a version/config mismatch found in 6g | CLOUD | tiny |

\*3d is **blocked today** — the websearch arm reports healthy but returns zero results, and the browser arm truncates multi-parameter (`&`) URLs. Falls back to CLOUD until those are fixed; fixing them is the single biggest remaining token win.

Two sub-tasks deserve their reasoning stated, because both look like they could move down a tier and cannot:

- **1c stays CLOUD** — naming the right field *is* the expertise. Knowing to ask for `pushed_at` rather than `updated_at` is what separates a real staleness check from a repo that merely looks alive.
- **4b stays CLOUD** — tested directly: given a page, Qwen3 quoted the exactly correct contradicting sentence and then labelled it "SILENT." Extraction is reliable; stance is not.

And one that *does* move down, with a guard: **1b goes LOCAL**, because splitting a long report into atomic claims is transformation, not judgment. CLOUD then reads only the resulting claim list (tiny) to confirm nothing was dropped — a cheap check that catches a bad decomposition before it poisons everything downstream.

## Workflow

Copy this checklist to track progress:

```
Research Verification Progress:
- [ ] 1a SCOPE      [CLOUD]   which decision is at stake
- [ ] 1b DECOMPOSE  [LOCAL]   split into atomic one-fact claims  -> CLOUD confirms none dropped
- [ ] 1c/1d FRAME   [CLOUD]   name the exact field + falsification criteria per claim
- [ ] 2a ROUTE      [SCRIPT]  verify.py check <url>  -> SCRIPT | LOCAL | SKIP
- [ ] 2b PROBE?     [CLOUD]   is there something runnable that settles this?
- [ ] 3a/3b EXECUTE [SCRIPT]  verify.py fetch/github, compile probes, CLI --help
- [ ] 3c EXTRACT    [LOCAL]   kage ask template, prose pages only
- [ ] 4  JUDGE      [CLOUD]   rank + stance + contradiction check, from quotes alone
- [ ] 5  APPLY      [CLOUD]   survivors only; the rest stay labeled unverified leads
- [ ] 6  CAPTURE     [mixed]  scratch during EXECUTE -> promote only what locked + passed the gates
```

### Step 1: SCOPE — `[CLOUD]` · decompose via `[LOCAL]`

**1a `[CLOUD]`** — state precisely which locked decision this research could change. If the answer is "none," stop: there is nothing to verify.

**1b `[LOCAL]`** — if the input is a long report or a multi-claim summary, have the local model split it into atomic one-fact claims rather than reading the whole thing on cloud:

```
kage ask --limit 1 "Below is a research summary. List every distinct factual claim it makes,
one per line, verbatim where possible. Do not verify, judge, or comment on them. Only list.

<paste report>"
```

Then read only the resulting list on cloud and confirm nothing was dropped — a cheap check on a tiny input that catches a bad decomposition before it poisons every step after it. Skip 1b entirely when there are only a handful of claims; it earns its keep on long reports, not short ones.

**1c/1d `[CLOUD]`** — for each claim, name:
- The exact field, value, or sentence that would confirm or deny it (not "check if this is accurate" — name the thing)
- What evidence would falsify it

Vague scoping is the single biggest cause of downstream failure — a claim like "check if this library is good" cannot be verified; "does `pipecat-ai/smart-turn`'s `license.spdx_id` equal `BSD-2-Clause`" can. Naming the field is also where the expertise lives: asking for `pushed_at` rather than `updated_at` is the difference between a real staleness check and a dead repo that looks alive.

### Step 2: CLASSIFY — `[SCRIPT]` then `[CLOUD]`

**2a — let the script route it (free, instant).** Never spend a ~40s local call on a page that cannot answer:

```bash
scripts/verify.py check <url>
```

It returns `ROUTE = SCRIPT` (structured JSON → use `fetch`), `ROUTE = LOCAL` (real server-rendered prose → use the extraction template), or `ROUTE = SKIP` (404, unreachable, or a client-rendered page whose text was never sent to begin with — a model cannot read what isn't in the response). A `SKIP` is a legitimate ❓ Unverifiable, not a cue to try harder.

**2b — decide whether an executable probe exists** `[CLOUD]`. Can this claim be settled by running something rather than reading something? A framework's existence → a compile probe. A CLI subcommand → its own `--help`. A licensing field → a live API call. If yes, it is a rank-1 claim and belongs in Step 3a/3b regardless of what any document says.

Misclassifying here is low-cost — Step 3 surfaces it, and both wrong directions fail loudly and instantly.

### Step 3a/3b: EXECUTE testable claims — `[SCRIPT]`

Run the real thing. This is rank-1 evidence — it outranks even the vendor's own documentation, because a doc can be correct and still not describe *this specific machine, this specific version, this specific config*.

For structured data, use the bundled verifier rather than a model — same input, same output, every time:

```bash
scripts/verify.py github <owner/repo>              # survey: stars, pushed_at, license, archived
scripts/verify.py fetch <url> <field> [<field>...] # targeted; dotted paths e.g. license.spdx_id
```

Two details that matter when reading its output:
- **`pushed_at`, not `updated_at`.** `updated_at` moves when anyone stars a repo, so it makes a dead project look alive. A vague ask picked exactly this wrong field in testing (`updated_at 2026-07-26` for a repo whose last actual commit was `2025-08-26`).
- **Exit codes are meaningful.** `fetch` exits 1 if a field you named by name is missing — that means *do not cite this as evidence*. `github` is a survey and exits 0 even when an optional field is legitimately absent (many real repos have no license).

For everything else executable, run it directly: a compile probe (`swiftc -parse`), a CLI's own `--help`, a live API call. Anything whose answer the machine itself can settle.

**Probe hygiene — a probe can lie about its own result:**
- **Run Python probes with `-u`.** Piped stdout is block-buffered, and a native library that calls `exit()` discards that buffer — so prints that *did* execute vanish. Verified 2026-08-04: this made a `try/except` look like it never ran, which nearly produced a wrong root cause. A missing print is not evidence the line didn't execute.
- **Check the exit code, don't infer the failure mode.** `1` (a clean `exit()`) and `134` (SIGABRT) mean very different things and imply different fixes.
- **A null result from an unvalidated probe proves nothing.** Confirm the probe can detect a positive before trusting its negative — a `strings` grep for a Swift symbol returned nothing purely because Swift symbols aren't stored that way.
- **Isolate the layer.** When a stack fails, call the bottom layer directly (raw `ctypes` rather than the wrapper) to find out which layer is actually broken instead of blaming the top one.

### Step 3c: EXTRACT from prose — `[LOCAL]`

Only for URLs that Step 2a routed `LOCAL`. Route the fetch to the local model via the kage CLI's browser arm — $0 against the Claude quota. Use this exact template; every line was earned by a failed test:

```
kage ask --limit 1 "browse to <URL> . Find the value of <EXACT FIELD NAME>
                    (or: the sentence containing <EXACT PHRASE>).
Output in exactly this format:
QUOTE: <verbatim value, or NONE FOUND>
DATE:  <date visible, or NONE>
Do not judge whether anything is true. Only extract."
```

Five rules, each backed by a specific test result:

1. **Always `--limit 1`, never the default and never `0`.** The default injects kage's own memory notes into context, which bled into a "quote" as a fabricated date on 3/3 identical runs in testing. `--limit 0` crashes with an unhandled ChromaDB `TypeError` — a real bug, not a valid setting.
2. **Name the exact field or phrase.** A vague "the most relevant passage" ask picked `updated_at` (2026-07-26, made a dead repo look active) over `pushed_at` (2025-08-26, the truth) — a true quote supporting a false conclusion. Naming the field fixed it on the first retry.
3. **Say "Output," never "Reply."** Kage's arm-detection keywords include ordinary English words (e.g. `gmail`'s trigger list includes "reply") — the word in your own template can silently fire the wrong arm on every call.
4. **Explicitly forbid judgment.** Local extraction is reliable; local stance is not. Tested directly: asked to judge whether a claim was supported/contradicted, Qwen3 quoted the *exactly correct sentence* and then called it "SILENT" when it directly contradicted the claim. Extraction and judgment are different tasks — only delegate the first.
5. **`NONE FOUND` is a valid, trustworthy answer.** Verified across a 404, an unreachable JS-heavy page, and a claim genuinely absent from a real page — zero fabrication in any case. Never treat an empty result as a cue to guess or try harder; treat it as the correct answer.

### Source hierarchy

Rank strictly — a lower rank does not "average out" a higher one; a contradiction from a higher rank always wins:

1. **Executable ground truth on this machine** (compile probe, live API call, a CLI's own `--help`) — beats everything, including the vendor's own docs
2. **The vendor's own artifact** (API response, official docs, repo files, pricing page)
3. **Primary research** (the paper's own abstract/page, not a summary of it)
4. **Two independent corroborating accounts**
5. **Blog or aggregator — a lead, never a finding**

### Step 4: JUDGE — `[CLOUD]` (never delegate this step)

Compare the Step 3 evidence against each claim from Step 1.

| Claim | Executor | Evidence (quote/output) | Rank | Status |
|---|---|---|---|---|
| `pipecat-ai/smart-turn` license is BSD-2-Clause | SCRIPT | `license.spdx_id = BSD-2-Clause` | 1 | ✅ Confirmed |
| `SpeechAnalyzer`/`SpeechTranscriber` exist on this machine | SCRIPT | `swiftc -parse` → `PARSE-OK: symbols resolve` | 1 | ✅ Confirmed |
| SpeechAnalyzer needs the same TCC auth as SFSpeechRecognizer | LOCAL | *"SpeechAnalyzer transcriber modules don't send audio data... to Apple's servers"* | 2 | ❌ Contradicted |
| Porcupine's free tier was discontinued 2026-06-30 | SCRIPT (routed SKIP) | `verify.py check` → 1,535 bytes, ~0 words server-rendered; client-rendered page | — | ❓ Unverifiable |

**Status codes:** ✅ Confirmed · ❌ Contradicted · ⚠️ Superseded/stale (was true, isn't now) · ❓ Unverifiable — mark as an open lead, not a downgraded guess, when every source attempted fails (e.g. a page that fails in both WebFetch and the browser arm).

**Contradiction check:** if a new claim contradicts something already verified on this machine, that is a signal to scrutinize the *new* claim harder — old, hands-on-verified evidence outranks a new secondhand one until the new one is itself checked at rank 1 or 2.

### Step 5: APPLY — `[CLOUD]`

Show the comparison table. Only ✅/❌/⚠️ rows with real evidence get written into memory, CLAUDE.md, or a locked decision. ❓ rows stay explicitly labeled as unverified leads — never silently dropped, never silently promoted.

### Step 6: CAPTURE operational knowledge — scratch, then gate, then promote

Distinct from a claim's verdict (Steps 4-5) is *how you reached it*: a required package pin, a system dependency, a build fix, a probing technique that worked. Real reusable value for whatever gets built next — but only for the path actually chosen, and only once it's actually correct, not merely the first thing that stopped an error.

**6a `[whichever tier is executing]`** — the moment Step 3 turns up a setup/environment fact (not the claim's answer, the *how*), append one line to a scratch file in the session's scratchpad (e.g. `env-notes.md`). Free — no memory write, no extra token cost.

**Before promoting anything to permanent memory, three gates — this is [[project_skeptical_operating_value|Skeptical]] applied to kage's own cache, not just to external sources:**

- **6b `[CLOUD]` — did the decision this fact supports actually lock?** Same discipline Step 5 already applies to claims. A fix discovered while probing a path that got rejected (e.g. a rejected engine's install quirks) is left in the scratchpad — it expires with the session, nothing to delete by hand.
- **6c/6d `[SCRIPT]` then `[CLOUD]` — root-cause check, not a ponytail pass.** Ponytail needs a multi-layered codebase to check a fix against — an existing module, an existing pattern to reuse instead of reinventing. A scratch probe script has none of that; it's already minimal by construction, so ponytail has nothing to bite on here. What matters instead: is the fix addressing the actual cause, or papering over a symptom? 6c re-runs the fix in isolation (SCRIPT, the same layer-isolation technique from Step 3 — e.g. today's raw `ctypes` call that proved the espeak-ng path truly can't be overridden, not just that phonemizer's wrapper couldn't do it). 6d is cloud judging root-cause vs. band-aid from that result — a band-aid is the one likely to silently break on the next package update. (Ponytail still applies in full, later — Cold Review already checks real implementation code against it, where a richer codebase actually exists to check against.)
- **6e/6f `[SCRIPT]` then `[CLOUD]` — stamp it, don't just store it.** 6e tags the fact with today's date (mechanical). 6f names what would invalidate it — a version bump, an upstream fix, an OS update — the same discipline as a ponytail comment naming its ceiling. A fact with no expiry condition reads as permanent when it never was.

**6g/6h `[SCRIPT]` then `[CLOUD]` — at USE time, in a future session, re-check before trusting it.** A promoted fact is still a claim, just one kage made about itself — treat it exactly like an external one per [[feedback_verify_primary_sources_not_secondhand]]. 6g is a cheap deterministic re-check (a version match, a quick rerun of the original one-liner). 6h only fires if that check reveals a mismatch, and decides whether the fact needs re-verifying from scratch.

Skip Step 6 entirely when Step 3 revealed nothing beyond the claim's own answer — most single-fact checks have no operational residue worth keeping.

## Handling ambiguity

When sources conflict: prioritize the higher rank on the hierarchy above, not the more recent one *unless* recency is itself the disputed fact. Note the discrepancy rather than picking silently.

When every source fails: mark ❓ Unverifiable and say so plainly — do not fall back to a lower-ranked source without flagging that you did.

## Numerical precision and time-sensitivity

Match precision to the source — if the API returns `9853`, write `9853`, not "~9.8k." Always attach a date to a claim that can change (license, pricing, star count, "current" anything) — "current" and "latest" silently rot; a dated fact does not.

## Limitations

This skill cannot:
- Judge subjective or architectural trade-offs — only Step 4 (cloud) makes stance calls, and only from evidence gathered in Step 3
- Read a client-rendered page. `verify.py check` detects these and routes `SKIP` rather than failing silently, but the content stays genuinely unreachable — that is an honest ❓, not a retry cue
- Guarantee local extraction quality on page types beyond what has been tested (JSON APIs, server-rendered docs pages, GitHub issues). PDFs in particular are unvalidated
- Discover sources on its own right now — sub-task 3d is blocked by the websearch/`&`-truncation arm bugs, so candidate URLs come from cloud until those are fixed
- Guarantee a Step 6 promoted fact stays true forever — it is dated and carries an invalidation condition precisely because it can go stale (a package release, an OS update); 6g's re-check exists because "we verified this once" is not "this is still true"

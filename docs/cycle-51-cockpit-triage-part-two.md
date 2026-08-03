# Cycle 51 — Cockpit triage, part two: the residue of the 16-item list

*Status: **PLAN v1** (cloud-authored, diagnostic runbook). No code changes. **Needs one cold review before Phase 0 runs** — Cycle 47's runbook took two cold-review passes and each found blocking errors (a wrong DB path that would have made every SQL probe silently return empty; a `kage queue list` command that does not exist). A runbook's probe targets are exactly as load-bearing as a pitch's line citations.*
*Date drafted: 2026-08-03*
*Sequencing: **after Cycle 50 ships.** Phases run sequentially, each pausing for Chirag to review findings before the next.*
*Output: a verdict per item, which becomes the input to renumbering and rescoping every cycle after this one — including Cycle 52, whose number may move.*

---

## Why this cycle exists, and why it had no document until now

**Cycle 51 was never drafted. It was created by a renumbering.** Cycle 48 named its
"needs more diagnosis" bucket *Cycle 50*. Cycle 49 v3 then cut the thinking stream into its
own pitch, which claimed 50 under the draft-time numbering rule, displacing the bucket to
51 — and that displacement was recorded as a *note inside `cycle-48-cockpit-bug-fixes.md`*
rather than by creating a file.

The doc-naming rule covers *"a pitch takes the next number when drafted."* It has no clause
for *"a number created by displacing an existing bucket,"* so the bucket accumulated
references from four separate documents while remaining invisible to `ls docs/cycle-*`.

**This nearly caused a collision on 2026-08-03.** Cycle 52 was drafted the same day; the
highest numbered *file* was 50, so the obvious next number was 51. It was only avoided
because the author grepped the document text rather than trusting the file listing.

**The rule gap this exposes, worth carrying forward:** a number is claimed the moment
anything references it, not the moment a file exists. Renumbering an existing bucket must
create the file, not just annotate the old one.

---

## What changed since Cycle 47 — this is not a second copy of that cycle

Cycle 47 diagnosed 16 problems from a 48-hour live test, all unknown. Cycle 51 inherits the
*residue*: 8 items Cycle 48 could not scope, 7 Cycle 49 deferred, and 1 found during Cycle
50's cold review. **Crucially, they are not all undiagnosed** — several have confirmed root
causes and are waiting on a fix cycle, not on a probe.

Treating them uniformly is the mistake this document exists to prevent. Cycle 48 v1 and v2
both failed cold review for exactly this: bundling items with hard diagnoses alongside items
with soft ones, and letting the soft ones set the pace.

**Three kinds of work are mixed in this bucket, and they need different handling:**

```
   D — DIAGNOSED       root cause confirmed. Needs a fix cycle, not a probe.
                       Running a probe here is wasted motion.

   P — PROBE           genuine unknown, or a hypothesis needing an A/B.
                       This is the only category Phases 0-3 apply to.

   Q — DECISION        not a bug. A spec gap or design question only Chirag
                       can close. A probe cannot answer it and will stall.
```

---

## The 16 items, consolidated

**This table is now authoritative.** The corresponding tables in
`cycle-48-cockpit-bug-fixes.md` and `cycle-49-cockpit-bug-fixes-part-two.md` are superseded
and should be read as pointers here.

| # | Item | Kind | State |
|---|---|---|---|
| A1 | **`post_queue_approve` dispatches delete-proposals to `write_note`** | **D** | **Confirmed 2026-08-03.** `webapi.py:509` calls `_lib.write_note(approval_id)` unconditionally. `write_note` (`librarian.py:~640`) reads `note_json` and never branches on `action`; the only `action == 'delete'` check in the file is `librarian.py:545`, which is the **display** path added by Cycle 49. **There is no approval-side delete handler at all** — approving a delete proposal writes a note instead of deleting one. Cycle 49 called this *"higher priority than most of this list."* Data integrity, HITL path. |
| A2 | #14 orphan rows (2 rows) | **D** | Unblocked by Cycle 49's `forget` repair. Two rows, delete by hand under Chirag's eye. No cycle needed. |
| A3 | #5 knowledge cap → **ingestion**, not retrieval | **D** | Probed 2026-08-02: `kage recall "Cycle 46…"` returns zero because nothing is indexed. 90 docs in `docs/`, 8 ever imported, all 2026-06-05. `kage import` has no dedup on `source` (`cli.py:741`). Unblocked by Cycle 49 (`forget` now works, so a bulk import is reversible). |
| A4 | Agent-receipt hardcoded "nothing left your machine" | **D** | `cockpit.html:2469`. Cycle 46's agent receipt hardcodes the claim while `run_agent` executes arbitrary bash. Cycle 49 shipped honest provenance for the *chat* receipt, so **two adjacent receipts in one UI now disagree.** |
| A5 | Local turn + network arm renders `0 masked` | **D** | Found in Cycle 50's cold review. `arms.py:356` runs `two_pass_gate` on the unmasked local path when `browser`/`websearch` fires, but it discards its mapping, so `masked_count` stays 0. The receipt understates a real egress. Pre-existing on `answer_once` too. |
| A6 | Queue + audit identity backend | **D** | `get_queue` takes no identity; `/kage/audit` has no identity dimension while the live log carries `family`/`school`/`personal-us` records. Named, scoped, real backend work. |
| A7 | Calendar row identity | **D** | Zero identity references in `calendar_write.py`. Write-arm schema change + backwards-compat for existing proposal files. |
| A8 | `memories.superseded_by` holds a title, not an id | **Q** | 0 rows use it today. Whether that is the right design is a question, not a defect. Cheap to decide, cheaper to leave. |
| B1 | #4 agent gives prose, not execution | **P** | `engine.py:271-273` breaks immediately when step 1 returns no `tool_calls` — one prose turn, zero steps, no signal. `run_agent` also hardcodes `"think": False` (`engine.py:257`) against the user's live `ollama_think: True`, and Qwen3 tool-calling degrades with thinking off. **Hypothesis needing an A/B**, not a known fix. Also `kage_src` derives from `Path.cwd()` (`:234-235`). |
| B2 | #13 Scout produces 0 cards | **P** | Cycle 48 v2 blamed an unchecked returncode; nothing established the provider exited non-zero (`claude -p` printing a rate-limit notice plausibly exits 0). The load-bearing fix is a structural `## Tier 1` assertion, but the actual failure is still unconfirmed. |
| B3 | #7b browser arm hallucinates after a successful fetch | **P** | **Never diagnosed.** The only true unknown in the list. |
| B4 | #8 timeout ceiling / 502s | **P** | Latent, unobserved since the stale-process fix. Cycle 48 v2 cited the wrong file — `engine.py` line ~262 is the *agent* loop; chat runs through `_post_json` (`http.py:15`), streaming through `engine.py:135` at 300s. Needs a repro attempt before it is worth scoping. |
| B5 | #11 formulaic phrasing | **P** | 4 prompt sites + 2 `Context:` wrapper sites, all load-bearing anti-fabrication text hardened across Cycles 30.2 and 33.1. Needs a live A/B across local and cloud. Research task in a bug-fix costume; payoff is an opening phrase. **Lowest value in the bucket — schedule last or drop.** |
| C1 | #3 chat has no local file access | **Q** | Cycle 48 v2 closed this "as-designed"; that was an assumption. No design artifact says kage shouldn't read files, no file arm exists (`arms.py` registers four), and agent mode *does* have bash. **A probe cannot answer this — it is a spec decision.** |
| C2 | #7a websearch triggering | **Q→P** | Real, but Cycle 48 v2's mechanism was wrong: adding `"look up"` / `"search for"` re-runs the experiment Cycle 33 already failed when it dropped `'google '` for over-triggering. kage has local intent classifiers (`_triage_simple`, `_scout_triage`) — routing detection through one is a **design decision**, and it is also an egress change. |
| C3 | #6 agents not invokable from cockpit | **Q** | Scout/Librarian/Monitor have no cockpit trigger path. New surface, own cycle. Nothing to diagnose — it was never built. |
| C4 | #1 markdown renderer | **Q** | The cockpit reaches `POST /v1/agent`, an unsandboxed `bash -c` behind a 10-pattern regex, so an XSS sink here is an **RCE path**. Today's `replaceThinking` uses `textContent` — genuinely safe. Needs an implementation contract and a JS harness; **neither exists**, and the harness is its own cycle. |

**Tally: 7 D · 5 P · 4 Q.** Only the five **P** items are what Phases 0–3 below actually
diagnose. That is the single most useful output of writing this document — the bucket is
less than a third probe work.

---

## Phase 0 — Ground truth (no changes)

Much less is needed than Cycle 47 required, because the paths are now known-good. Carry
forward Cycle 47's hard-won corrections rather than rediscovering them:

- DB is `~/.kage/indexes/kage.db`. **`~/.kage/kage.db` is a 0-byte decoy** — a probe against
  it silently returns empty rather than erroring.
- Vector store is `~/.kage/chroma/`. **`~/.kage/indexes/chroma/` is a stale leftover.**
- `approval_queue` / `staging_queue` live in `~/.kage/indexes/kage.db`, not `state/queue.db`.
- `kage serve` prints port and bearer token to **stdout**, not stderr. Token is in
  `~/.kage/config.json`, not `state.json`.
- There is no top-level `kage queue` — the command is `kage librarian queue`.
- `sqlite3` CLI probes need `-cmd ".timeout 5000"`; the app's `busy_timeout` is
  per-connection and not inherited.

**Snapshot before anything else,** so later phases compare against a fixed point: index row
counts, `docs/` file count, queue depth by action type, and the current `git rev-parse HEAD`
(Cycle 50 will have shipped — record which commit the probes ran against).

**One new Phase 0 item:** confirm whether any `action='delete'` row currently sits in
`approval_queue`. If one does, **do not approve it from the cockpit** until A1 is fixed —
that is the live trigger for the data-integrity bug.

---

## Phase 1 — Static probes (grep + code read, no server)

Applies to **B1, B2, B4** only.

- **B1** — confirm the two hypotheses independently: (a) that the loop breaks on step 1 with
  no `tool_calls`, (b) that `"think": False` is hardcoded against config. Both are code
  reads. Do **not** conflate them — (b) being true does not make it the cause.
- **B2** — read Scout's report parser against a real report file that produced 0 cards. The
  question to answer is *which* structural assertion fails, not whether one should exist.
- **B4** — enumerate every timeout on the chat path and record the actual value at each:
  `_post_json` (`http.py`), `engine._stream_local` (300s), and the agent loop. Cycle 48 v2
  cited the wrong one; do not inherit that.

## Phase 2 — CLI probes (state-reading, no writes)

- **B2** — run `kage scout run` against a saved report, not a fresh fetch, so the probe is
  deterministic and costs no tokens.
- **B4** — attempt a repro with an explicit `"model":"ollama"` payload. **Never use
  `"model":"local"`** — it is unrecognized and resolves to Ollama only by accident of
  current config, which would silently make the probe non-reproducible.

## Phase 3 — Live reproduction (needs `kage serve`)

- **B1** — the A/B: identical task, `think` on vs off, tool-calling on vs off. Include a
  control curl proving the model *can* call tools at all, to separate "model limitation"
  from "wiring bug."
- **B3** — the only genuine unknown. Reproduce a successful browser-arm fetch and observe
  what the model does with it. No hypothesis exists; this phase is to build one.
- **B5** — only if B1–B4 are closed and there is appetite. Live A/B across local and cloud.

---

## Phase 4 — Decisions for Chirag (not probes)

**These gate the renumbering and should be answered early, not last.** Each closes a **Q**
item and determines whether a cycle exists at all downstream:

1. **C1 — should kage chat read local files?** If yes, that is a new arm with an egress and
   identity story. If no, say so in a design artifact so it stops being re-litigated.
2. **C2 — route arm detection through a local intent classifier?** Design change plus an
   egress change; Cycle 33 already failed the naive substring approach.
3. **C3 — cockpit triggers for Scout/Librarian/Monitor.** Own cycle if yes.
4. **C4 — markdown renderer: build the JS harness first, or keep `textContent`?** The
   harness is its own cycle. This also gates Cycle 52's scope.
5. **A8 — `superseded_by`: title or id?** 0 rows affected, cheap either way.

---

## What this cycle produces

1. A verdict per **P** item — root cause or an explicit "still unknown."
2. Answers to the five **Q** decisions.
3. **A renumbering pass**, executed once 1 and 2 are in hand: the **D** items get real cycle
   numbers and files, Cycle 52's number is confirmed or moved, and every superseded table in
   Cycles 48/49 is converted to a pointer at this document.

## Non-goals

- **No fixes.** Cycle 47's discipline, and the reason it worked: diagnosis and repair in one
  cycle means the repair sets the pace and the diagnosis gets truncated.
- **No probes for D or Q items.** Seven items already have root causes and four need
  decisions. Probing them is wasted motion and pads the cycle into the over-scoping failure
  mode that re-scoped Cycles 48 and 49.
- **No renumbering until the verdicts are in** — that is the whole reason this cycle runs
  before Cycle 52.

## Open question

**Should A1 (`post_queue_approve`) wait for this cycle at all?** It is fully diagnosed,
confirmed by code read on 2026-08-03, sits in the HITL approval path, and silently writes a
junk note instead of performing a deletion. Everything else here can wait for a verdict.
This one has its verdict. **Recommendation: pull it out as a small hotfix ahead of Cycle
51**, on the Cycle 28.1 precedent — a data-integrity bug in a write chokepoint got its own
dotted hotfix rather than waiting for the next scheduled cycle.

# Cycle 51 — Cockpit triage, part two: the residue of the 16-item list

*Status: **COMPLETE** (diagnostic runbook, no code changes — as scoped). Two cold reviews done 2026-08-04, against live HEAD (post-Cycle-50). Review #1: B1's three `engine.py` citations had drifted by Cycle 50's insert (now `:293`, `:279`, `:256-257`); the item tally undercounted by 1 (C2's `Q→P` hybrid, now called out explicitly as 17 items total). Review #2 (independently re-checking review #1's fixes, not just the rest of the doc): both v2 fixes verified correct and current; two further minor citation/plan gaps found — A3's `cli.py` line pointer off by 3 (now `:744`) plus a note that its supporting stats are stale, and Phase 3's B1 A/B test named two levers (`think`, tool-calling) that kage's `/v1/agent` endpoint doesn't actually expose, now made explicit that the A/B must run directly against Ollama's API. A1's headline data-integrity claim, all six Phase 0 ground-truth facts, and B5's site count all independently re-derived and held up across both passes. Phases 0-3 executed 2026-08-04/05: A1 shipped separately as Cycle 51.1 (v0.51.0); B1 deferred to a parallel Cycle 51.2; B2 remains the sole open probe; B3 diagnosed as likely-not-a-bug and B4 root-caused live (see "Phase 3 results" below) — a real ChromaDB long-process staleness bug, not the timeout theory; B5 dropped. Phase 4 (Chirag's decisions) is next.*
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
| A3 | #5 knowledge cap → **ingestion**, not retrieval | **D** | Probed 2026-08-02: `kage recall "Cycle 46…"` returns zero because nothing is indexed. `kage import` has no dedup on `source` (`cli.py:744`). Unblocked by Cycle 49 (`forget` now works, so a bulk import is reversible). Original probe stats (90 docs, 8 imported, all 2026-06-05) are stale as of this review — `docs/` now has 94 files and the live DB has zero `docs/`-sourced rows; re-snapshot in Phase 0 rather than trusting these numbers. |
| A4 | Agent-receipt hardcoded "nothing left your machine" | **D** | `cockpit.html:2469`. Cycle 46's agent receipt hardcodes the claim while `run_agent` executes arbitrary bash. Cycle 49 shipped honest provenance for the *chat* receipt, so **two adjacent receipts in one UI now disagree.** |
| A5 | Local turn + network arm renders `0 masked` | **D** | Found in Cycle 50's cold review. `arms.py:356` runs `two_pass_gate` on the unmasked local path when `browser`/`websearch` fires, but it discards its mapping, so `masked_count` stays 0. The receipt understates a real egress. Pre-existing on `answer_once` too. |
| A6 | Queue + audit identity backend | **D** | `get_queue` takes no identity; `/kage/audit` has no identity dimension while the live log carries `family`/`school`/`personal-us` records. Named, scoped, real backend work. |
| A7 | Calendar row identity | **D** | Zero identity references in `calendar_write.py`. Write-arm schema change + backwards-compat for existing proposal files. |
| A8 | `memories.superseded_by` holds a title, not an id | **Q** | 0 rows use it today. Whether that is the right design is a question, not a defect. Cheap to decide, cheaper to leave. |
| B1 | #4 agent gives prose, not execution | **D — fixed by Cycle 51.2** | Resolved by a parallel session's Cycle 51.2 (`docs/cycle-51.2-agent-system-grounding.md`), doc status **SHIPPED v0.51.1** as of 2026-08-05: live-tested (~40 trials, 3 independent cold reviews) confirmed `"think": False` does NOT break tool-calling — the real defect was `_AGENT_SYSTEM` giving the model zero project grounding. Fix applied to `engine.py`, 8 new tests, full suite 1392/1392 — verified independently in this doc's own unification pass, **not yet committed to git** (see status line). |
| B2 | #13 Scout produces 0 cards | **P** | Cycle 48 v2 blamed an unchecked returncode; nothing established the provider exited non-zero (`claude -p` printing a rate-limit notice plausibly exits 0). The load-bearing fix is a structural `## Tier 1` assertion, but the actual failure is still unconfirmed. |
| B3 | #7b browser arm hallucinates after a successful fetch | **D (likely not a real bug)** | **Diagnosed 2026-08-05 (Phase 3).** Three live arm-fetch repros (`httpbin.org/uuid`, `example.com` verbatim quote against a training-data-mismatched current wording, a not-on-the-page question) all came back faithful — no fabrication observed. The historical symptom is very likely a garbled/misread B4 502, not a real hallucination. See Phase 3 findings below. |
| B4 | #8 timeout ceiling / 502s | **D** | **Root cause confirmed 2026-08-05 (Phase 3), live and deterministic — not the timeout-ceiling theory.** `kage serve`'s long-lived process holds a stale ChromaDB `SharedSystemClient` view that desyncs from on-disk writes made by other processes, throwing `Error finding id` on every `/v1/chat/completions` call once desynced (arm or no arm). See Phase 3 findings below. |
| B5 | #11 formulaic phrasing | **Dropped** | Per this doc's own guidance ("schedule last or drop"). Not run — B3/B4 investigation surfaced a higher-value finding and used the available Phase 3 budget. |
| C1 | #3 chat has no local file access | **Q** | Cycle 48 v2 closed this "as-designed"; that was an assumption. No design artifact says kage shouldn't read files, no file arm exists (`arms.py` registers four), and agent mode *does* have bash. **A probe cannot answer this — it is a spec decision.** |
| C2 | #7a websearch triggering | **Q→P** | Real, but Cycle 48 v2's mechanism was wrong: adding `"look up"` / `"search for"` re-runs the experiment Cycle 33 already failed when it dropped `'google '` for over-triggering. kage has local intent classifiers (`_triage_simple`, `_scout_triage`) — routing detection through one is a **design decision**, and it is also an egress change. |
| C3 | #6 agents not invokable from cockpit | **Q** | Scout/Librarian/Monitor have no cockpit trigger path. New surface, own cycle. Nothing to diagnose — it was never built. |
| C4 | #1 markdown renderer | **Q** | The cockpit reaches `POST /v1/agent`, an unsandboxed `bash -c` behind a 10-pattern regex, so an XSS sink here is an **RCE path**. Today's `replaceThinking` uses `textContent` — genuinely safe. Needs an implementation contract and a JS harness; **neither exists**, and the harness is its own cycle. |

**Tally (updated post-Phase 3, 2026-08-05): 17 items — 10 D · 1 P · 4 Q · 1 Q→P (C2) · 1
dropped (B5).** Originally 7 D · 5 P · 4 Q · 1 Q→P; Phase 3 diagnosed B1 (superseded by a
parallel cycle), B3, and B4, and B5 was dropped per its own "schedule last or drop" note.
Only **B2** remains genuinely open as a probe item. C2 is still gated behind its own Phase 4
decision first (route detection through a local classifier or not) and only becomes probe
work if that decision says yes.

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

- **B1** — the A/B: identical task, `think` on vs off, tool-calling on vs off. **Neither
  lever is exposed by kage's `/v1/agent` endpoint** — `run_agent` hardcodes both
  `"think": False` and `"tools": [_BASH_TOOL]` with no request-body override — so this A/B
  must be run as a hand-built curl straight against Ollama's `/api/chat`, bypassing kage
  entirely, the same way Phase 2's B4 item is explicit about `"model":"ollama"` vs the
  config-accident `"model":"local"`. Include a control curl proving the model *can* call
  tools at all, to separate "model limitation" from "wiring bug."
- **B3** — the only genuine unknown. Reproduce a successful browser-arm fetch and observe
  what the model does with it. No hypothesis exists; this phase is to build one.
- **B5** — only if B1–B4 are closed and there is appetite. Live A/B across local and cloud.

---

## Phase 3 results (live, 2026-08-05)

**B1 skipped deliberately** — a parallel session was independently running Cycle 51.2
(`docs/cycle-51.2-agent-system-grounding.md`) against this exact question with ~40 live
trials, a stronger method than a single hand-built curl. Re-running it here would have been
duplicated work; deferred to that cycle's own status and cold-review history.

**B3 — three live arm-fetch repros via `kage ask -i personal`, all faithful:**
1. `"Browse to https://httpbin.org/uuid and tell me the exact uuid value..."` → matched the
   arm's real output.
2. `"Browse to https://example.com and quote the exact paragraph text..."` → returned the
   *current* live wording ("...for use in documentation examples without needing
   permission. Avoid use in operations."), not the older, famous canonical text ("...for use
   in illustrative examples...") that model training data almost certainly contains. This is
   a clean discriminator: the model used the real fetched content over its prior.
3. `"...tell me who owns the domain and when it was registered"` (not present on the page)
   → correctly said the information wasn't available, no fabrication.

No hallucination reproduced in three attempts spanning literal quoting, a training-data
conflict, and an information-not-present bait. **Verdict: B3 is very likely a misattribution
of the B4 502** (below), not a distinct bug. Not disproven with certainty — three trials is
not exhaustive — but no positive evidence for a real hallucination mechanism exists, and a
concrete alternative explanation does.

**B4 — found while chasing B3, and fully explains it:**

A plain no-arm sanity query through the live `/v1/chat/completions` endpoint failed with the
same error the arm-triggering queries would have hit downstream:

```
$ curl -s -X POST http://localhost:11435/v1/chat/completions ... \
    -d '{"model":"ollama","messages":[{"role":"user","content":"What is 2+2?"}]}'
{"error": "kage: request failed -- Error executing plan: Internal error: Error finding id"}
HTTP 502
```

Deterministic — reproduced 3/3 times, arm and no-arm alike, always the same message.
`"Error finding id"` is ChromaDB's own internal error string (confirmed against
`chromadb/test/test_api.py` in the installed package), raised from `_search_vec`'s
`collection.get()` / `.query()` calls (`cli.py:542+`) — which run on **every**
`/v1/chat/completions` request via `_prepare`'s `_cli._search` call (`engine.py:26`),
regardless of whether an arm fires.

Running the identical code path directly (`asyncio.run(engine.answer_once(...))` in a fresh
one-off process, bypassing the running server entirely) **succeeded with no error** — same
question, same config, same on-disk data. The failure is specific to going through the
already-running `kage serve` process (PID confirmed running since **2026-08-02 16:19:50**,
~3 days at time of test), not to the code or the data.

**Root cause, confirmed by reading the installed ChromaDB source directly** (not inferred):
`chromadb.api.client.SharedSystemClient` keeps a **process-wide, class-level cache**
(`_identifier_to_system: ClassVar[Dict[str, System]]`, keyed by `persist_directory`). Every
`chromadb.PersistentClient(path=chroma_dir)` call inside one process — including
`kage.vector.VectorIndex.collection()`, which does construct a fresh `PersistentClient` on
every call (`vector.py:10` — this was checked and ruled out as the cache layer) — resolves
to the *same* cached in-memory `System` the process's first chroma access ever created. That
`System` is never re-read from disk. A long-lived process like `kage serve` therefore holds
a chroma view that can silently desync from anything another process writes to the same
directory (`kage remember`, `forget`, `reindex`, a Librarian approve/delete) — and once
desynced, an id the server's cached segment index still expects but that no longer matches
disk throws exactly `Error finding id`. Short-lived CLI invocations (`kage ask`, etc.) always
construct a fresh process and therefore a fresh `System`, so they never hit this.

**Not established:** the exact write that triggered the desync. No `librarian_write`,
`librarian_delete`, `forget`, or `reindex` audit event appears in `~/.kage/audit.jsonl` after
the server's start timestamp — the trigger may be something that doesn't audit-log at this
layer, or activity from the parallel session using a path this search didn't check. The
mechanism is confirmed by code + live reproduction; the specific trigger event is not.

**Confirmed 2026-08-05 (post-commit):** restarted `kage serve` and re-ran the identical
no-arm sanity query 3 times — clean `HTTP 200` every time (previously 100% `502` on the same
request). This closes the loop on the mechanism: the fix isn't written yet (no code change
shipped for B4), but a restart is a full, if temporary, workaround, and confirms the
diagnosis rather than just the hypothesis. A durable fix (periodic refresh, a
`SharedSystemClient`-aware invalidation, or moving off a long-lived in-process client) is
still unscoped — no cycle number assigned, deliberately, per the deferred renumbering pass
above.

**B5 — dropped**, per the doc's own "schedule last or drop" note. Not run; Phase 3 budget
went to the B3/B4 finding instead.

---

## Phase 4 — Decisions for Chirag (not probes)

**Answered 2026-08-05.** Each closes a **Q** item and determines whether a cycle exists at
all downstream:

1. **C1 — should kage chat read local files? DECIDED: yes.** A new read-only file arm for
   Chat mode (distinct from Agent mode's bash access) — needs its own egress/identity story
   since it's a new arm, not a bash escape hatch. Not yet cycle-numbered.
2. **C2 — route arm detection through a local intent classifier? DECIDED: yes.** Route
   websearch/browser triggering (#7a) through an existing local classifier
   (`_triage_simple`/`_scout_triage`-shaped) rather than re-tuning keywords — Cycle 33
   already showed the naive substring approach over-triggers. Design change plus an egress
   classification change. Not yet cycle-numbered.
3. **C3 — cockpit triggers for Scout/Librarian/Monitor? DECIDED: not now.** Stays CLI-only.
   Real gap (#6/#7 from the original 48-hour test), deliberately deferred rather than added
   to an already-busy queue (Cycle 51.1/51.2 hotfixes, Cycle 52).
4. **C4 — markdown renderer: build the JS harness first, or keep `textContent`? DECIDED: keep
   `textContent`.** The RCE-adjacency (cockpit reaches an unsandboxed bash endpoint) means a
   rendering XSS sink here is a real escalation path, not cosmetic. Harness-first is its own
   future cycle — Cycle 52 stays scoped to the thinking panel, no renderer sub-scope added.
5. **A8 — `superseded_by`: title or id? DECIDED: id.** Consistent with every other reference
   column in the schema; stable across a title edit. 0 rows affected today — schema-
   correctness call, not a migration.

---

## What this cycle produces

1. ~~A verdict per **P** item~~ — **done.** B1 deferred to a parallel Cycle 51.2; B3 diagnosed
   likely-not-a-bug; B4 root-caused live; B5 dropped. Only B2 (Scout 0-cards) remains a genuinely
   open probe.
2. ~~Answers to the five **Q** decisions~~ — **done,** 2026-08-05 (see Phase 4 above).
3. **A renumbering pass — deliberately deferred, not started.** Chirag's explicit call
   2026-08-05: drafting 7+ new fix pitches (A3–A7, B4, C1, C2) in the same sitting that just
   closed a diagnosis-only cycle would repeat the exact over-scoping failure that forced
   Cycles 48 and 49 to be re-cut. Cycle 52 needs no move — C4's decision keeps it scoped to
   the thinking panel with no renderer sub-scope. The superseded-table pointers in Cycles
   48/49 already exist (checked 2026-08-05, both already point here). What's left is purely
   assigning numbers to individual fix pitches as each gets drafted, per the doc-naming
   rule's "assigned at draft time" clause — not something to do speculatively in bulk. **This
   cycle is otherwise complete.**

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

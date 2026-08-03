# Cycle 49 — Cockpit bug fixes, Part 2: delete integrity, queue identity, receipt honesty

*Status: **SHIPPED** (commit `32c9fdc`, 2026-08-03; released as v0.49.0; pushed). Branch: `cycle-49-cockpit-bug-fixes`. Five cold reviews total: three pitch-level (17 blockers + 8 spec gaps + ~15 warnings, all applied or explicitly deferred), a fourth subagent review scoped to Slice 3's shipped code alone (GO, zero blockers), and a fifth **consolidated** subagent review across the full diff — the first pass to look at all three slices together — which found 2 real blockers the first four reviews missed, both now fixed:*
*- **The unlink-after-commit fix (Defect C) was never actually shipped.** A meta-check I ran during Slice 1 execution correctly proved the original bug and then, while restoring the file afterward, silently reintroduced a version of it — unlink one line before `commit()` instead of after. Every "all tests pass" I reported afterward was true and irrelevant: the one test that exercises this path fails earlier in the function than either line, so it couldn't have caught the ordering either way. The consolidated review reproduced real data loss with a live probe. Fixed, and a new test (`test_forget_commit_failure_preserves_markdown`, which raises from `commit()` itself rather than from a `DELETE`) now covers exactly this path — meta-checked by reintroducing the bug and confirming the new test fails.*
*- **`list_pending_approvals` could still raise** on a syntactically-valid-but-wrong-shape `identities.json` (missing the `identities` key, or an entry missing `label`) — `identity.py`'s `get_identity()` only wraps JSON *parse* failures as `RegistryCorruptError`, not shape failures, so those two cases threw a raw `KeyError` past every `except` clause. Same failure class as Cycle 28.1. Fixed narrowly inside `list_pending_approvals` (not in `identity.py`, which is outside this cycle's scope) with 2 new regression tests.*
*A third, smaller fix landed the same pass on my own initiative (not a subagent finding): `staging_identity`, an internal-only raw label, was shipping straight through the row dict into the `/kage/queue` JSON response — unused today, but exactly the shape of leak this cycle exists to prevent. Popped before return, with its own regression test.*
*1371/1371 tests green (+20 from baseline: 5 Slice 1 + 5 Slice 2 + 6 Slice 3 + 4 from the consolidated-review fixes), zero test-suite pollution to real `~/.kage` state. Every negative/absence assertion in this cycle — no side effect, transaction rollback, masking-invariant preservation, the `egresses_query` regression, and now the commit-ordering and registry-shape gaps — was live meta-checked: the exact bug reintroduced on purpose, confirmed the test catches it, then reverted. That discipline is what caught the consolidated review's own findings once they were fixed, and it's the reason the ordering bug was findable at all — the DoD claim "all items verified" in an earlier draft of this status line was false and has been corrected here rather than quietly overwritten.*
*Date: 2026-08-02*
*Predecessors: `docs/cycle-47-cockpit-triage.md` (diagnosis), `docs/cycle-48-cockpit-bug-fixes.md` (Part 1, shipped as v0.48.0).*
*Successors: Cycle 50 (`docs/cycle-50-thinking-stream.md` — the thinking-stream **backend**, cut from this cycle), Cycle 51 (items still needing diagnosis), Cycle 52 (`docs/cycle-52-cockpit-thinking-ui.md` — the cockpit thinking panel, split out of Cycle 50 on 2026-08-03).*
*Discipline: 7-step dev-workflow gate per slice. Local writes all code and tests; cloud reviews every slice.*
*Branch: `cycle-49-cockpit-bug-fixes`.*

> **v4 changelog — cold review #3.** Review #3 was the first to see Slice 3, which was
> wholesale new text in v3. It found a **fail-dangerous** bug there, plus eight places where
> the pitch was prose where it needed to be a spec. It also prompted a check that overturned
> a claim **all three reviews had confirmed**:
>
> - **`memories.superseded_by` is not a note-id reference.** Every review "confirmed the
>   8-row table row-for-row" — but each verified the column *exists* in `store.py:115`, not
>   what it *contains*. `annotate_memory` (`librarian.py:206-221`) writes whatever value it
>   is given, and the Librarian's own instruction (`librarian.py:872`) passes
>   `value=new_note_title` — **a title string, not an id**. An
>   `UPDATE … WHERE superseded_by = <mem_id>` would match nothing. Confirmed empirically
>   against the live DB: **0 rows** have a non-null `superseded_by`, and 0 join to a real
>   note id. **Row 8 is removed; the enumeration is 3 of 7, not 3 of 8.**
>   *Lesson for the INVARIANT ENUMERATION RULE: pasting the grep proves a column exists. It
>   does not prove the column is the kind of reference you assumed. The semantic check is a
>   separate step.*
> - **B1 (fail-dangerous): v3's Slice 3 reused a masking flag as a network flag.**
>   `arms.py:341`'s `egresses_query` answers *"should I mask the query before handing it to
>   this arm?"* — not *"does this arm reach the network?"* `tests/test_cli.py:6077` pins a
>   supported config (`browser` transport with `egresses_query: False`) under which v3's
>   prescription would render *"nothing left your machine"* while Playwright fetches a live
>   page — recreating the exact falsehood Slice 3 exists to remove.
> - **B2/B4: two invariant enumerations were missing.** Slice 3 changes a return-dict
>   contract with **5** fake implementations; Slice 2 makes a function raise that has **4**
>   callers, one of them on the warm-context path that `ask`/`chat`/`remember` all traverse.
> - **Every "reuse X" / "mirror Y" is now written out as code.** Review #3's core finding was
>   that this pitch is a spec for a small local model, and prose like *"mirror `write_note`'s
>   handling"* invites Qwen3 to copy a `reject_approval(...)` **write** into a read path.

---

## The inclusion bar

1. **Diagnosis verified first-hand** — code read at HEAD, not inherited.
2. **Fix is bounded** — known lines at known locations, no new mechanism.
3. **No unbounded danger** — no new sink for untrusted content, no unreviewed egress change.
4. **The check is obvious** — clear what proves it, with a harness that exists.

**Honest qualification on bar 4 (review #3, B6).** v3 claimed bar 4 was "met without
qualification." That was wrong: **Slices 2 and 3 both have a JS half** (`cockpit.html:1972`
and `:2315`) and the repo has no JS harness. The backing logic for both is Python and fully
testable; the rendering is not. **Every DoD assertion below is therefore written against a
Python return value, not against the DOM**, with the rendering verified by hand. That is
the honest form of the claim.

---

## In scope

### Slice 1 — `forget` is a partial delete that crashes on the rows it should clean

**Defect A — crash before delete.** `cli.py:1495` calls `_read_body(path)` for the
confirmation preview; `notes.py:8` is a bare `.read_text()`. A note whose markdown file is
already gone raises `FileNotFoundError` out of the command. **The orphan rows are
unforgettable via the tool built to forget them** — which is why bug #14 is blocked on this.

**Fix at the call site, not in `_read_body`.** `_read_body` has **13 call sites**
(`notes.py:6`; `cli.py:184, 367, 784, 948, 978, 1264, 1495, 2108`; `engine.py:38`;
`mcp_server.py:152, 239`; `retrieval.py:50`; `privacy.py:92`). Making it swallow `OSError`
would silently change `recall`, `ask`, `list`, and the privacy scanner — a much larger blast
radius than the bug. Write exactly this at `cli.py:1495`:

```python
try:
    body = _read_body(path)
except OSError:
    body = "(markdown file missing)"
```

**Defect B — 3 of 7 SQL note-id references cleaned.** Enumerated over **every `CREATE TABLE`
and `ALTER TABLE` in `src/kage/`** — not just `store.py`. All three reviews re-ran this grep
independently and confirmed that `staging_queue` (`librarian.py:46`), `monitor_alerts`
(`monitor.py:44`) and `scout_runs` (`scout.py:513`) hold no note ids.

| # | Table.column | Source | Cleaned today? |
|---|---|---|---|
| 1 | `memories.id` | `store.py:8` | ✅ `cli.py:1508` |
| 2 | `memory_fts.id` | `store.py:16` | ✅ `cli.py:1509` |
| 3 | `chunks.note_id` | `store.py:19` | ✅ `cli.py:1507` |
| 4 | `memory_projects.mem_id` | `store.py:26` | ❌ **add** |
| 5 | `memory_identities.mem_id` | `store.py:31` | ❌ **add** |
| 6 | `approval_queue.note_id` | `store.py:144` | ❌ **add, guarded** |
| 7 | `session_turns.note_ids` (JSON array) | `store.py:51` | ❌ **excluded by decision** |

Rows 4 and 5 are **the identity wall's own backing tables**.

**Not in this table, and why:** `memories.superseded_by` (`store.py:115`) holds a **note
title**, not an id — see the v4 changelog. It is not a note-id reference and no statement
should target it. **Two references outside SQL**, recorded so the next person does not
re-derive them: ChromaDB vector ids, cleaned at `cli.py:1516` but *after* `conn.close()` and
catching only `OllamaUnavailable`; and `learn.py`'s `source_note_ids` in learn state.
Neither is in scope.

**The three statements, verbatim**, inserted immediately after `cli.py:1509`:

```python
conn.execute("DELETE FROM memory_projects   WHERE mem_id  = ?", (mem_id,))
conn.execute("DELETE FROM memory_identities WHERE mem_id  = ?", (mem_id,))
conn.execute("DELETE FROM approval_queue    WHERE note_id = ? AND decision IS NULL", (mem_id,))
# session_turns.note_ids is deliberately NOT cleaned: it is conversation history — a record
# of what was actually retrieved at the time — not a live reference. Rewriting it to hide
# that a since-deleted note was once used would falsify that history. (Cycle 49, Chirag's call.)
```

**`AND decision IS NULL` is load-bearing.** `approval_queue.decision` is never cleared;
decided rows persist as the record of a human HITL decision. An unguarded delete would erase
already-approved and already-rejected decisions. (`note_id` is written only by
`stage_for_deletion` (`librarian.py:255`); `request_approval` (`librarian.py:497`) inserts
`NULL`.)

**This is destructive SQL against the identity wall's tables — the shape Cycle 48 v1 was
rejected for.** The distinction, stated so review can check it: every statement is scoped to
a **single already-matched `mem_id`** from the confirmed `SELECT` at `cli.py:1481-1484`. No
pattern, no bulk, no `WHERE` over a user-supplied string. Cycle 48 v1's rejected slice
deleted by predicate across rows the user never saw.

**Defect C — the unlink is outside the transaction, and it runs first.** `cli.py:1503`
unlinks the markdown **before** the DELETEs (`1507-1509`) and the commit (`1510`). If any
statement in between raises, `finally: conn.close()` rolls the DB back while the declared
source of truth is already gone. Adding three statements widens that window.

**Move the unlink to between `conn.commit()` (`1510`) and `finally: conn.close()`.** Review
#2 traced this: `path` stays in scope, the confirm-branch `typer.Exit()` fires earlier, the
chroma delete at `1516` is already outside the transaction, and `test_cli.py`'s existing
`forget` tests survive. `Store.connect()` sets no `isolation_level`, so `close()` without
`commit()` rolls back.

**Honest limit — the DoD must not overclaim.** There is no cross-medium atomicity between
SQLite and the filesystem. Unlink-after-commit still permits DB-rows-gone/markdown-present
if `unlink` itself raises. That is the strictly better failure direction — a recoverable
orphaned file rather than an unrecoverable orphaned row — and it is the most this can promise.

**Real-schema test rule applies.** Four tables, so at least one test against a real
`init_schema()` database, not a monkeypatched connection.

### Slice 2 — the queue drawer can tell the truth about Librarian rows

`librarian.list_pending_approvals` (`librarian.py:528`, SELECT at `535-539`) already does
`LEFT JOIN staging_queue sq ON sq.id = aq.staging_id` and selects `sq.source AS source`.
**Add `sq.identity AS staging_identity` to that SELECT** — the pitch previously noted it was
missing but never said to add it.

**Resolution is a three-step fallback, not one column** (`librarian.py:658-659`, `671`):

```python
if not note.get("identity"):                 # 1. note_json wins if present
    note["identity"] = sq[1] or "personal"   # 2. staging identity, else 3. "personal"
identity = _identity_mod.resolve_write_identity(note.get("identity") or "personal")
```

The `sq` merge block is **skipped when `staging_id IS NULL`**, in which case the `LEFT JOIN`
yields `NULL` but the write still lands on `"personal"`. Rendering "unknown" there would be
a *new* false label replacing the one Cycle 48 removed.

**Use `resolve_write_identity` (`identity.py:102`), not `active_group`.** This reverses a v2
prescription that came from cold review #1 and was wrong: `active_group` (`identity.py:92`)
catches `RegistryCorruptError` and returns the **raw ungrouped label**, rendering a
confidently-wrong identity exactly when the registry is corrupt — the Cycle 28.1 failure
mode. `resolve_write_identity`'s docstring states it is built on `get_identity()` directly
*so that a `RegistryCorruptError` propagates as itself*.

**Return two fields per row, not one string.** One string cannot distinguish a group
literally *named* "registry unreadable" from the error state:

| Field | Type | Values |
|---|---|---|
| `write_identity` | `str \| None` | the resolved group, or `None` in any non-resolved state |
| `identity_state` | `str` | `"resolved"` \| `"read_only"` \| `"registry_corrupt"` \| `"n/a"` |

`"n/a"` is for `action='delete'` rows — they carry `staging_id = NULL` and
`note_json = {"note_id": …, "action": "delete"}` with no identity, so a "write identity"
would describe a path that does not write.

**Resolve per row, and never raise. Write exactly this shape** inside the row loop in
`list_pending_approvals`:

```python
if row["action"] == "delete":
    row["write_identity"], row["identity_state"] = None, "n/a"
else:
    label = (json.loads(row["note_json"]).get("identity")
             or row["staging_identity"] or "personal")
    try:
        row["write_identity"], row["identity_state"] = _identity_mod.resolve_write_identity(label), "resolved"
    except _identity_mod.ReadOnlyIdentityError:
        row["write_identity"], row["identity_state"] = None, "read_only"
    except _identity_mod.RegistryCorruptError:
        row["write_identity"], row["identity_state"] = None, "registry_corrupt"
```

**Take no action in either handler — return a state string only.** v3 said "mirror
`write_note`'s own handling," and the row directly beneath that sentence read
`reject_approval(...)`. A local model can plausibly copy that **write** into a **listing**
call, silently rejecting approvals as a side effect of rendering a drawer. This function
must have no side effects.

**Why raising is not an option — enumerated callers.** `resolve_write_identity` propagates
`RegistryCorruptError`, so letting it escape `list_pending_approvals` changes the contract of
a function with four callers:

```
src/kage/cli.py:2288           kage librarian queue
src/kage/cli.py:2343           kage librarian approve
src/kage/webapi.py:477         wrapped in try/except → the whole queue silently vanishes
src/kage/warm_producers.py:93  warm-context refresh → an unwrapped raise breaks ask/chat/remember
```

The `warm_producers` caller is why this must be caught per row rather than at the boundary.

**Rendering:** insert into the `q-meta` div at `cockpit.html:1972`, keyed on
`identity_state`. `"n/a"` renders nothing.

**Calendar rows stay unlabelled — verified.** `grep -c identity src/kage/calendar_write.py`
returns **0**. Adding one means a proposal-schema change on kage's only WRITE arm with
backwards-compat for existing proposal files. **Cycle 51.**

### Slice 3 — the receipt claims "nothing left your machine" when a network arm ran

`cockpit.html:2315` renders *"🛡 Stayed fully local — nothing left your machine."* whenever
`maskedCount === 0 && loc`. But `_prepare` calls `_cli._call_arm` (`engine.py:49`) for every
detected arm regardless of destination, and the `browser` (Playwright) and `websearch`
(SearXNG over HTTP) arms make **network requests**. So the receipt can show `1 arm` and
"nothing left your machine" simultaneously.

Branch placement is correct: `masked = destination != "ollama"` (`engine.py:24`), so a local
turn always has `masked_count == 0` and always reaches the `else if (loc)` branch at
`cockpit.html:2314`; a cloud turn can never reach it.

**B1 — extract the transport predicate ONLY. Do not carry the `egresses_query` override.**
`arms.py:341` reads:

```python
egressing_default = base_transport in ('sse','browser','http') or transport in ('sse','browser','http')
if arm.get('egresses_query', egressing_default):     # ← a MASKING policy decision
```

`egresses_query` answers *"should I mask the query text before handing it to this arm?"* —
**not** *"does this arm reach the network?"* `tests/test_cli.py:6077`
(`test_call_arm_base_egresses_query_false_not_flipped_by_override`) pins an explicitly
supported config: `{'browser': {'transport': 'browser', 'egresses_query': False}}`. Carrying
the override into the receipt would render "nothing left your machine" while Playwright
fetches a live page — **recreating the exact falsehood this slice removes.**

**The helper — name, home, signature, body:**

```python
# arms.py  (no import cycle: arms imports http/identity/privacy/runtime only)
_EGRESSING_TRANSPORTS = ('sse', 'browser', 'http')

def arm_reaches_network(arm_name: str, identity: str) -> bool:
    """True if this arm's transport leaves the machine. Deliberately ignores the
    `egresses_query` flag — that is a masking-policy decision, not a network fact.
    ponytail: transport-based, so an arbitrary local `stdio` MCP server that makes its
    own network calls reads as local. Upgrade path: a per-arm `reaches_network` declaration.
    """
    arm = runtime.config.data.get('arms', {}).get(arm_name, {})
    merged = {**arm, **_identity.identity_arm_overrides(identity, arm_name)}
    return (arm.get('transport', 'stdio') in _EGRESSING_TRANSPORTS
            or merged.get('transport', 'stdio') in _EGRESSING_TRANSPORTS)
```

`_call_arm` then becomes `if arm.get('egresses_query', arm_reaches_network(arm_name, identity)):`
— one expression, one definition, no duplicated transport tuple. `tests/test_cli.py:6077`
and `:6098` already pin the base-vs-merged masking invariant through `_call_arm`, so a
botched extraction is caught by existing tests.

**Threading — verified implementable.** `_prepare` (`engine.py:23-75`) has both `identity`
and each `arm_name` in scope and needs nothing from `_call_arm`. Collect
`egressing_arms: list[str]` (the **detected** subset of `arm_names`, not the
successfully-invoked subset — over-reporting is the safe direction and should stay that
way), return it from `_prepare` and `_finish_buffered`, and add it to `kage_provenance` at
`serve.py:224`.

**B2 — adding a key to that return dict breaks 5 fakes.** `serve.py:224` uses bracket access
and sits **outside** the `try:` at `serve.py:210-214`, so a missing key is a `KeyError` in
the handler thread. Every fake `answer_once` must gain the field:

```
tests/test_serve.py:24     (live_server fixture — blast radius is most of the file)
tests/test_serve.py:685
tests/test_stream.py:90
tests/test_agent.py:44
tests/test_cli.py:7492
```

No test asserts provenance shape by equality (`test_serve.py:657-660` uses `in` and key
access), so a new key is additive-safe on the assertion side. The breakage is entirely on
the producer side.

**B3 — gate on presence, not emptiness.** The file's existing pattern
(`cockpit.html:2292-2293`) would give `var egressing = Array.isArray(...) ? ... : []`, under
which an **absent** key means empty means the reassurance still renders — so every path that
forgets to thread the field silently regresses, starting with the streaming path Cycle 50
adds next (and `prov = prov || {}` at `cockpit.html:2291`). Write exactly:

```js
} else if (loc && Array.isArray(prov.egressing_arms) && prov.egressing_arms.length === 0) {
```

**Scope note (W2).** `cockpit.html:2305`'s `rflow` line also renders `'stayed local'` for any
`loc` turn. That reading is *destination*-oriented — it is paired with `'escalated to cloud'`
— and is left unchanged deliberately. Only the `eglocal` absolute claim at `:2315` is fixed.

---

## Deferred to Cycle 51

> **SUPERSEDED 2026-08-03 — this table is no longer authoritative.**
> Consolidated into **[`cycle-51-cockpit-triage-part-two.md`](cycle-51-cockpit-triage-part-two.md)**
> together with Cycle 48's bucket. Note especially that the `post_queue_approve`
> delete-action row below was **confirmed by code read on 2026-08-03** — `write_note` never
> branches on `action`, and the only `action == 'delete'` check in `librarian.py` is the
> display path added by this cycle. It is a confirmed data-integrity bug in the HITL
> approval path, and Cycle 51 recommends pulling it out as a hotfix rather than letting it
> wait for a diagnosis it no longer needs.

| Item | Why |
|---|---|
| **#1 markdown renderer** | The cockpit reaches `POST /v1/agent`, an unsandboxed `bash -c` behind a 10-pattern regex, so an XSS sink here is an RCE path. Today's `replaceThinking` uses `textContent` (`cockpit.html:2322`) — genuinely safe. Needs an implementation contract and a JS harness; neither exists. |
| **Calendar row identity** | Zero identity references in `calendar_write.py`. Write-arm schema change + backwards-compat. |
| **#14 orphan rows (2 rows)** | Unblocked by Slice 1, but still two rows. Delete by hand after Slice 1 lands. |
| **`post_queue_approve` delete-action bug** | `webapi.py:509` dispatches every librarian row to `write_note` regardless of action, so **approving a delete proposal writes an empty `"untitled"` note instead of deleting anything.** Real, pre-existing, higher priority than most of this list. |
| **Agent-receipt hardcoded claim** | `cockpit.html:2469` (Cycle 46's agent receipt) hardcodes the same "nothing left your machine" line, and `run_agent` executes arbitrary bash. Out of scope only because the agent path has no provenance plumbing at all — **but note that shipping Slice 3 leaves two adjacent receipts in one UI disagreeing**, which is a reason to take this early. |
| **`memories.superseded_by` semantics** | Holds a title, not an id (v4 changelog). Whether that is the right design is a separate question from `forget`; 0 rows use it today. |
| **#13 Scout validation, #4 agent execution, #3 file access, #7a arm detection, #11 phrasing, #5 ingestion, #6, #7b, #8** | The original Cycle 48 "needs more diagnosis" bucket, renumbered 50 → 51. Each needs a probe, not a pitch. |

---

## Slices

```
   Slice 1   cli.py                              forget: crash + unlink order + 3 deletes
   Slice 2   librarian.py + cockpit.html         true identity on Librarian queue rows
   Slice 3   arms.py + engine.py + serve.py      network-arm signal + honest "stayed local"
                                   + cockpit.html + 5 test fixtures
```

Three slices, six files. Slices 1 and 2 are independent; Slice 3 is independent of both.
Review #2 confirmed the 1↔2 interaction is safe: if `forget` deletes an `approval_queue` row
between `write_note`'s Step 1 and its atomic claim, the
`UPDATE … WHERE id=? AND decision IS NULL` matches zero rows and `write_note` returns
`False` — no double-write, no lost rejection.

## Review plan

- **This pitch: three cold reviews complete**, all independent subagents against the real
  repo. #2 corrected a wrong prescription introduced by #1; #3 was the first to see Slice 3
  and found a fail-dangerous bug plus the `superseded_by` semantic error that all three had
  previously waved through. **No fourth pitch review.**
- Slices 1 and 2: cloud-inline review.
- **Slice 3 additionally gets a subagent cold review at the code stage** — it adds a field to
  `kage_provenance` and changes an egress-adjacent seam in `arms.py`.
- One consolidated cloud review before merge.

## Definition of done

*Every assertion below is against a Python return value; the two JS renderings are verified
by hand (see the bar-4 qualification).*

- Suite green, including the 5 updated fake `answer_once` fixtures.
- `forget` succeeds on a note whose markdown file is missing.
- After a `forget`: zero rows in `memory_projects`, `memory_identities`, and **undecided**
  `approval_queue` for that id; **decided `approval_queue` rows preserved** — assert
  explicitly, it is the one that silently destroys data.
- `session_turns.note_ids` is **unchanged** by `forget` — the deliberate omission, asserted
  so a future refactor cannot quietly "fix" it.
- A real-`init_schema()` test covering all four tables.
- Transaction integrity: monkeypatch `conn.execute` to raise on the third DELETE; assert the
  markdown file still exists **and** all rows are intact.
- `list_pending_approvals` returns `write_identity` + `identity_state` per row; a corrupt
  registry yields `("registry_corrupt", None)` and **does not raise** — assert via the four
  callers, especially `warm_producers`.
- A read-only identity row yields `read_only`, and `list_pending_approvals` performs **no
  write** (assert `approval_queue.decision` is still `NULL` after listing).
- `arm_reaches_network` returns `True` for a `browser`-transport arm **even when
  `egresses_query` is `False`** — the B1 regression test.
- A local turn with `browser`/`websearch` does **not** claim "nothing left your machine";
  **a calendar-only local turn still does.** Both directions required.
- `tests/test_cli.py:6077` and `:6098` still pass — the masking invariant survived the
  extraction.
- Mistake log per slice via `kage remember --project kage-corrections`.

## Non-goals

- No streaming, no markdown renderer, no calendar identity field, **no new destructive CLI
  command** (Slice 1 adds statements to an existing one), no bulk import.
- No change to the masked/unmasked branching, the buffering rule, or the gate.
- No rewriting of `session_turns.note_ids`.

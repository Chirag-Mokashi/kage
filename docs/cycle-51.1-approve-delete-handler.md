# Cycle 51.1 — the approve-delete handler (hotfix)

*Status: **SHIPPED — committed `8772af5`, pushed, released as v0.51.0 (bundled with Cycle 50) on
2026-08-04.** Executed via the 7-step gate: local (Qwen3) wrote all code and tests across 9
dispatches. A fourth review — the consolidated post-execution pass required for any
write-chokepoint/HITL change — found one more real, live-reproduced bug beyond the three
pre-execution rounds below: `_delete_approved_note` hardcoded the embed model instead of
reading it from config like `write_note` does, which would have silently broken vector
cleanup on any system with a non-default `embed_model`. Fixed and reverified; full suite
1384/1384 green. Pitch-stage history (three cold reviews done 2026-08-04 —
past this project's normal 1-2 pass cap, run at Chirag's request for extra confidence on a
write-chokepoint/HITL change; findings kept surfacing real (if progressively smaller) bugs
through all three, so the extra pass earned its cost.
Review #1 (v1→v2): the independently re-run invariant grep confirmed the 4 call sites, but
found an internal contradiction (migrating site 4 — the Librarian ADK tool — to `approve()`
would hand the agent a genuine unsupervised-delete chain the Non-goals section claimed was
out of scope) and two execution bugs — `chroma.delete(ids=[])` raises on real chromadb
(verified by direct execution) and was unguarded on the "missing note" success path the
design requires; `content_path` was never captured before the row holding it gets deleted.
Review #2 (v2→v3), independently re-verifying review #1's fixes rather than trusting them:
all three held up, but found the single most severe issue in either pass — `note_id` is only
reliable in `note_json`, never the `approval_queue.note_id` column, because `request_approval`
(a tool the Librarian agent already holds, untouched by this cycle) inserts that column as
`NULL` for every action unconditionally, including `'delete'` (`librarian.py:509`); every
test built against `stage_for_deletion`-created rows would pass regardless of which source an
implementer picked, since that path happens to populate both. Also found: step 7 needed an
`OllamaUnavailable` exception wrap (a real delete must not misreport as failed when only the
vector-index update degrades), the atomic-claim loser path was implied but never specified
even though Test 5 depends on it, three existing tests (`test_post_queue_approve_success`,
`test_post_queue_approve_exception`, `test_librarian_run_approve_prompt`) will break on the
migration and need repointing in the same PR, and both migrated CLI sites echo "approved and
written" even on a delete. All fixed in v3 — a new step 0 resolves the target exclusively
from `note_json`, step 1 documents the claim-loser fallback, step 7 is wrapped, the three
tests are named for repointing, and the CLI echo is folded into the backend slice as a
same-class truthfulness fix alongside the cockpit one.
Review #3 (v3→v4, a genuinely fresh top-to-bottom read rather than another delta check):
found two self-inconsistent counts left over from earlier edits (the Tests section said
"Eight" against a ten-row table; the load-bearing bullets said "Seven" against eight items —
both fixed), one citation contradiction (`librarian.py:645` vs. `:648` for the same SELECT,
now both `:648`), and one real, previously-unnoticed spec gap: step 0's malformed-`note_json`
path called `reject_approval` with an unresolved id, but `reject_approval` — unlike
`write_note` — is **exact-match only**, no prefix support; a prefix call would return `False`
silently and leave the row permanently stuck undecided. Fixed by giving
`_delete_approved_note()` an explicit signature (`resolved_id`, `note_json`, both sourced
from `approve()`'s own prefix resolution) so the unresolved-id path is structurally
unreachable rather than a rule to remember — now in the fourth-review summary above).*
*Date drafted: 2026-08-04*
*Scope: **backend first and properly**, then one small front-end addition. Per Chirag 2026-08-04 — the back end is what matters; the front end is the visual half and rides at the end.*
*Sequencing: runs **before** Cycle 51's Phase 0, despite the number. The dotted number says which bucket the item came from (Cycle 51's item A1), not what order it runs in — same as Cycle 28.1, which shipped ahead of the next scheduled cycle for the same reason: a confirmed data-integrity bug in a write chokepoint does not wait for a diagnosis cycle it has no diagnosis work left in.*

---

## The bug

Approving a **delete** proposal does not delete anything. It writes a junk note instead.

`post_queue_approve` (`webapi.py:508-513`) calls `_lib.write_note(approval_id)` unconditionally.
`write_note` (`librarian.py:635`) was built for one action — create — and never branches:
its own `SELECT` (`librarian.py:648`) fetches `id, note_json, staging_id, decision` and
**does not fetch the `action` column at all**. There is no `DELETE` statement and no
`chroma.delete()` call anywhere in the function.

So a delete proposal — whose `note_json` is `{"note_id": ..., "action": "delete"}` with no
title and no body (written by `stage_for_deletion`, `librarian.py:272-273`) — falls straight
through the create path:

```
   note_json {"note_id": "x", "action": "delete"}
        |
        v
   title = note.get("title", "untitled")     -> "untitled"
   body  = note.get("body", "")              -> ""
        |
        v
   INSERT INTO memories (...)                -> a real note, titled "untitled", empty
   markdown file written to memory/*.md      -> a real file on disk
        |
        v
   the note you asked to delete              -> still there, still indexed
   librarian_flag = 'suggest_delete'         -> still set, now permanently
```

Net effect of one APPROVE click: the target note survives, a junk note is created, and the
flag that marked the target stays set forever. Wrong in three directions at once, silently,
in the one path whose entire purpose is that a human approved it.

**Why it looked handled.** Cycle 49 added an `action == 'delete'` branch at
`librarian.py:545` — but that is inside `list_pending_approvals`, the **display** path. It
makes the queue *render* correctly (`identity_state: 'n/a'`), which is exactly why nothing
looked broken. It is the only `action` check in the file outside proposal creation.

**Test coverage today: one test, and it is the display path.**
`test_list_pending_approvals_delete_action_has_no_identity` (`tests/test_librarian.py:1053`)
is the sole test in 1122 lines that touches a delete action. **Zero tests approve one.**

---

## Invariant enumeration — `write_note` has FOUR call sites, not one

Per the INVARIANT ENUMERATION RULE. Grep output pasted verbatim, not described from memory:

```
$ grep -rn "write_note" src/ | grep -v "def write_note"
src/kage/librarian.py:697:  (a log string, not a call)
src/kage/librarian.py:960:  write_note,                          <- ADK agent tool list
src/kage/webapi.py:510:     result = _lib.write_note(approval_id) <- cockpit APPROVE button
src/kage/cli.py:2314:       ok = _lib.write_note(item["id"])      <- `kage librarian run` interactive
src/kage/cli.py:2325:       ok = _lib.write_note(approval_id)     <- `kage librarian approve <id>`
```

| # | Site | Reached by | Broken on a delete row today | Migrates to `approve()`? |
|---|---|---|---|---|
| 1 | `webapi.py:510` | cockpit APPROVE button | yes | **yes** |
| 2 | `cli.py:2314` | `kage librarian run` → `[a]pprove` | yes | **yes** |
| 3 | `cli.py:2325` | `kage librarian approve <id>` | yes | **yes** |
| 4 | `librarian.py:960` | **the Librarian LLM, as a tool** | yes | **no — stays on `write_note`, see Design** |

**A pitch that named only the cockpit would have been wrong by 4x** — the same undercount
shape as Cycle 28.1 (claimed 2 write sites, real answer 4). The cold review must re-run this
grep independently rather than trusting the table.

**Site 4 deserves its own sentence.** `write_note` is in the Librarian agent's tool list
alongside `stage_for_deletion`, which *returns the approval_id it just created*. The agent
therefore holds both halves of a chain it can execute unaided: propose a deletion, then call
`write_note` on the id it was handed. Today that chain corrupts memory instead of deleting;
after this fix it would *actually delete*, autonomously, with no human in between. **That is
a real HITL hole and it is not this cycle's job to close** — but the fix must not quietly
make it worse. See Non-goals.

---

## Design — one chokepoint, four callers

**Recommendation: a new `librarian.approve(approval_id)` chokepoint that reads `action` and
dispatches.** **Three** call sites move to it — webapi and both `cli.py` sites. **Site 4 (the
Librarian ADK tool list, `librarian.py:960`) stays on `write_note` directly, unmigrated.**
`write_note` keeps its body and its honest name as the create branch.

**Site 4 is deliberately left behind, not an oversight.** Cold review #1 caught a real
contradiction in an earlier draft: migrating site 4 to `approve()` would hand the Librarian
agent — which already holds `stage_for_deletion` — a chokepoint that can actually execute a
delete, chaining `stage_for_deletion` → `approve(approval_id)` into an unsupervised delete
with no human in between. Today that same chain only corrupts memory (site 4 calling
`write_note` on a delete-shaped id still hits the pre-existing junk-note bug, unchanged) —
worse, but not *irreversibly autonomous*. A docstring warning does not gate an ADK tool call;
it only informs the model's choice. So the fix must stop short of site 4: the agent's
tool list is untouched by this cycle, the delete path for an agent-approved deletion remains
exactly as broken as it is today, and closing that hole for real (removing the tool, or
adding a second gate) is named in Non-goals as its own decision, not folded in here.

```
                       approve(approval_id)          <- the only public entry point
                              |
              reads approval_queue.action
                              |
             +----------------+----------------+
             |                                 |
      action == 'delete'                  everything else
             |                                 |
    _delete_approved_note()              write_note()   [unchanged]
```

**Why a chokepoint and not a branch inside `write_note`:** branching in place is fewer lines
and zero call-site churn, and it was the tempting option. It loses on two counts that this
project has already paid for once each:

1. **Site 4 is an LLM tool.** The agent picks tools by name and docstring. A `write_note`
   that silently also deletes is a misleading tool description handed to a model — the exact
   surface `guard.py` exists to keep honest. The tool entry must change to `approve` with a
   docstring naming both outcomes.
2. **Cycle 28.1's shape is the proven one here.** `resolve_write_identity` became the single
   function every memory writer routes through, and that is why the class of bug stayed
   fixed. Four callers of a two-behavior function is the same problem in the same table.

The cost is small and bounded: `approve()` is ~12 lines, `write_note`'s body is untouched,
and the 15 existing tests that call `write_note` directly keep passing unchanged (it stays
public — the create branch is still a legitimate thing to call and test, and site 4 keeps
calling it exactly as today).

**`approve()` must preserve `write_note`'s prefix-matching contract.** `write_note`'s own
SELECT (`librarian.py:648`) resolves a caller-supplied id *prefix* via `LIKE ... ESCAPE`
(`kage librarian approve <8-char-prefix>` is a real, tested call shape —
`test_write_note_matches_on_id_prefix`). `approve()`'s own `action`-read query must resolve
the same prefix to the same full row *before* branching, or a prefix-style call regresses
silently on the create path it used to handle fine. Use the identical `LIKE ... ESCAPE`
pattern for the read, and pass the **resolved full id** (not the caller's prefix) into
whichever branch runs next.

**The alternative, named honestly:** branch inside `write_note`, change nothing else. Lazier,
and it does fix all four sites in one edit. Rejected on the tool-description point above,
which is a real security-adjacent surface, not a style preference. If the cold review
disagrees, this is the decision to revisit.

---

## `_delete_approved_note()` — the load-bearing details

Mirror `cli.py`'s `forget()` (`cli.py:1471`) — the canonical delete, already repaired by
Cycle 49. Do **not** re-derive it; the two must not drift.

**Signature: `_delete_approved_note(resolved_id: str, note_json: str) -> bool`.** Both
arguments come from `approve()`'s own prefix-resolving read (the `LIKE ... ESCAPE` query
described above) — `resolved_id` is always the **full** id, never the caller's possibly-short
prefix. This matters specifically because of step 0 below: `reject_approval` (`librarian.py
:1039`), unlike `write_note`, is **exact-match only** — it has no `LIKE`/prefix support — so
calling it with an unresolved prefix returns `False` silently and leaves the row stuck at
`decision IS NULL` forever, permanently invisible to the queue. Passing `resolved_id`
in from the start makes that failure mode structurally unreachable rather than relying on an
implementer to remember it at the one call site that needs it.

```
   0. resolve target    target_note_id = json.loads(note_json).get("note_id")
                        -- from note_json, NEVER approval_queue.note_id column (see below)
                        -- missing/None -> reject_approval(resolved_id, reason="malformed
                           delete proposal -- no note_id"), return False. Do not proceed.
   1. atomic claim      UPDATE approval_queue SET decision='approved', decided_at=?
                        WHERE id=? AND decision IS NULL      -- rowcount must be 1
                        -- rowcount 0 (lost the race): re-read decision, return
                           decision == 'approved', same fallback as write_note's own
                           equivalent case (librarian.py:725-734). Do not treat as failure.
   2. read note fields  SELECT content_path FROM memories WHERE id=?     -- BEFORE step 3
                        SELECT id FROM chunks WHERE note_id=?             -- deletes it
   3. delete rows       chunks, memories, memory_fts,
                        memory_projects, memory_identities
   4. delete siblings   DELETE FROM approval_queue
                        WHERE note_id=? AND decision IS NULL
   5. COMMIT
   6. unlink markdown   missing_ok=True          -- AFTER the commit, never before
   7. chroma.delete     ids=chunk_ids  -- ONLY if chunk_ids is non-empty, AND wrapped in
                        try/except OllamaUnavailable (embed-model/schema mismatch is a real,
                        separate failure from the empty-list case — see below)
   8. audit             _write_audit({"event": "librarian_delete", ...})
```

**Step 0 is new in this revision, and it is the most important line in the document.**
`request_approval` (`librarian.py:497-525`) — a tool the Librarian agent already holds,
independent of anything this cycle touches — inserts `approval_queue.note_id` as a **literal
`NULL`, unconditionally, for every action including `'delete'`** (`librarian.py:509`, the
`VALUES (?, ?, NULL, ...)`). Only `stage_for_deletion` populates that column with a real id;
`request_approval` never does. Both tools can produce a `action='delete'` row. **The
`note_id` column cannot be trusted as the delete target — it is silently NULL on an entire
class of legitimately-shaped rows.** `note_json` is the only field every delete-shaped row
reliably carries the target in (`stage_for_deletion` writes `{"note_id": ..., "action":
"delete"}` there too), and it's also what `write_note` already universally parses today
(`note = json.loads(row[1])`, `librarian.py:660`) — reading `note_id` from `note_json` is the
only choice consistent with how every other field in this system is already sourced. An
implementer who reached for the conveniently-named column instead — a natural mistake, since
the tests written against `stage_for_deletion`-created rows would still pass either way,
because that path happens to populate both — would ship a delete path that silently no-ops
on any row created via `request_approval(action='delete', ...)`.

**Step 7's exception handling is also new.** `runtime.vector.collection()`
(`src/kage/vector.py:9-28`) raises `OllamaUnavailable` on an embed-model or schema-version
mismatch — a real, separate failure mode from the empty-`ids` case the `if chunk_ids:` guard
handles. If it fires, steps 3-6 have already committed and unlinked — a real delete already
happened — but an unwrapped step 7 would propagate the exception up through
`post_queue_approve`'s broad `except Exception` (`webapi.py:512-513`) as `{"ok": False,
"error": ...}`, misreporting a completed delete as a failure and skipping step 8's audit
entirely. Wrap it exactly as `forget()` does (`cli.py:1523-1527`,
`try: ... except OllamaUnavailable: <warn, don't raise>`) — the delete already succeeded;
only the vector index update is what's degraded.

Cold review #1 caught two gaps in this list against `forget()`, the function it claims to
mirror — both are now folded in above, not left implicit:

- **`content_path` must be read before step 3 deletes the `memories` row that holds it.**
  The original draft's step 2 only read `chunk_ids`; step 6 then had nothing to unlink from.
  `forget()`'s very first query (`cli.py:1481`) reads `content_path` for exactly this reason —
  hold it across the delete+commit boundary in a local variable, same as `forget()` does.
- **`chroma.delete(ids=[])` is not a no-op — it's a hard `ValueError`.** Confirmed by direct
  execution against the installed chromadb client: `coll.delete(ids=[])` raises
  `ValueError: Expected IDs to be a non-empty list, got 0 IDs in delete.` `forget()` guards
  this exact call with `if chunk_ids:` (`cli.py:1523`). The "missing note is a success, not a
  crash" case below is precisely the scenario that hits this — a note with no `memories` row
  has no chunks either, so `chunk_ids` is `[]`, and an unguarded step 7 would crash the one
  path this design most wants to keep resilient. The guard is mandatory, not optional.

Eight things in that order are load-bearing, and each one is a bug if moved:

- **Resolve the target from `note_json`, never the `note_id` column (step 0).** Covered in
  full above — this is the single highest-severity item in this list.
- **A lost claim race is a fallback, not a failure (step 1).** If `rowcount` isn't 1, another
  caller already claimed this row first (e.g. two near-simultaneous cockpit clicks). Re-read
  `decision` and return `decision == 'approved'` — do **not** return `False` or raise. This is
  the exact pattern `write_note` already uses for its own claim (`librarian.py:725-734`);
  diverging from it here would make the two entry points behave differently under the same
  race, and Test 5 (double-approve) is written assuming this fallback exists.
- **Wrap step 7 in `try/except OllamaUnavailable` (step 7).** Covered in full above — an
  embed-model/schema mismatch after a real delete has already committed must not be reported
  as delete failure.
- **Claim before step 4, always.** Step 4 deletes *undecided* approval rows for the note —
  which, before step 1 runs, includes **the row currently being executed**. Claiming first
  flips it to `'approved'`, so `AND decision IS NULL` spares it naturally. Reverse the order
  and the approval erases its own audit trail mid-execution.
- **Commit before unlink (step 5 before 6).** This is Cycle 49's exact lesson, on the exact
  same operation: unlinking first means a commit failure destroys the markdown — the source
  of truth — while the DB rolls back. That fix was silently reverted once and survived three
  green-test checkpoints before a cold review caught it with a live probe. Assume it will be
  gotten wrong again; the test in §Tests must distinguish the two orderings.
- **`missing_ok=True`.** The note may have lost its file already. A delete must never crash
  on a target that is *more* deleted than expected.
- **Revert the claim on failure.** `write_note` already does this (`librarian.py:766-777`) —
  without it a failed delete leaves the approval permanently marked `'approved'` with nothing
  deleted, which is unretryable and invisible.
- **Missing note is a success, not a crash.** If `memories` has no row for `note_id` (already
  forgotten by hand between proposal and approval), the deletes are no-ops and `chunk_ids` is
  `[]` — this is exactly the case the `if chunk_ids:` guard above exists for. Mark the
  approval decided, audit it, return `True`. The user's intent — *that note should not
  exist* — holds.

**`session_turns.note_ids` is deliberately left alone**, matching Cycle 49's decision in
`forget()`: it is conversation history, not a live reference, and rewriting it to hide a
since-deleted note would falsify that history. Carry the comment over verbatim so the next
reader does not "fix" it.

**CTM:** `_emit_ctm_note` is create-shaped — it reads `note_json` for a title a delete does
not have. **Skip it for deletes.** A precedent note saying "approved: untitled" teaches the
Librarian nothing and pollutes the few-shot pool. Named here so skipping is a decision, not
an omission.

---

## Tests (cloud plans; local writes)

Ten, all in `tests/test_librarian.py`, all against a **real `init_schema()` database** per
the REAL-SCHEMA TEST RULE — a monkeypatched connection cannot catch what this cycle is about.

| # | Test | Fails if |
|---|---|---|
| 1 | `approve` on a delete row removes the note from `memories`, `memory_fts`, `chunks`, `memory_projects`, `memory_identities` | the bug is present at all — this is the regression anchor |
| 2 | `approve` on a delete row creates **no** new `memories` row | the create path still runs (today's exact failure) |
| 3 | the markdown file is gone on a normal delete; **when the commit is forced to fail, the file still survives** — catches the unlink-ordering revert | file unlinked before commit |
| 4 | the executing approval row ends `decision='approved'`, not deleted | step 4 ran before step 1 |
| 5 | double-`approve` deletes once and the second call returns cleanly | the atomic claim is missing (cockpit double-click) |
| 6 | `approve` on a `note_id` with no `memories` row (zero chunks) returns `True` and marks the row decided, **without raising** | the `if chunk_ids:` guard is missing — this is a real chromadb `ValueError`, not a hypothetical |
| 7 | `approve` on a create row still writes the note (unchanged create-path regression check) | the dispatch branch is inverted or `write_note` was touched |
| 8 | `approve` resolves an **id prefix** to the same row for both branches, matching `write_note`'s existing prefix contract | `approve()`'s own read uses exact `id=?` instead of `LIKE ... ESCAPE`, silently regressing `kage librarian approve <prefix>` |
| 9 | `approve` on a delete row built via `request_approval(action='delete', note_json={"note_id": ...})` **(not `stage_for_deletion`)** deletes the right note | the target was read from the `note_id` column instead of `note_json` — that column is always `NULL` on this construction path, so this is the one test the other nine cannot substitute for |
| 10 | a delete proposal with `note_json` missing a `note_id` key gets **actually marked `'rejected'`** — not a crash, not a silently stuck `decision IS NULL` row | step 0's malformed-input guard calls `reject_approval` with a **prefix** id instead of the resolved full id; `reject_approval` is exact-match only (no `LIKE`/prefix support, unlike `write_note`), so a prefix call returns `False` and leaves the row permanently undecided |

Plus one in `tests/test_webapi.py`: `post_queue_approve` on a delete row reaches the delete
path, not `write_note` — the cockpit's own wire. Plus one in `test_librarian.py`:
`assert write_note in build_librarian(cfg).tools` — confirming site 4's tool list is
unchanged (ADK stores tools as a plain list of function objects, so this is a direct,
unambiguous membership check, not a mock).

**Three existing tests break on this migration and must be updated in the same PR, not left
red:** `test_post_queue_approve_success` / `test_post_queue_approve_exception`
(`tests/test_webapi.py:204-215`) and `test_librarian_run_approve_prompt`
(`tests/test_cli.py:7695-7705`) all monkeypatch `write_note` directly to verify sites 1 and 2
route to it. Once those sites call `approve()` instead, the patches target a function that's
no longer invoked and the assertions fail. Repoint all three at `librarian.approve` — same
behavior being tested (does this call site route to the right function), same monkeypatch
shape, different target name.

**Meta-check, mandatory (Cycle 49's lesson):** for tests 2, 3 and 4 — all negative/ordering
assertions — inject the exact bug, confirm the test goes red *for the predicted reason*,
restore, and **diff the restored file against a saved copy**. A green rerun is not evidence;
Cycle 49's reverted fix passed three of them.

---

## CLI truthfulness — one-line fix, same class as the cockpit fix

Both migrated `cli.py` sites echo **"approved and written"** unconditionally
(`cli.py:2314-2315` inside `librarian_run`, `cli.py:2325-2330` inside `librarian_approve`) —
true for a create, false for a delete. Small enough to fold into the backend slice rather
than defer to the front-end section: have `approve()` return which branch it took (or check
`action` before printing) and echo "approved and deleted" on that path. No new test required
beyond what already covers the echo text today, updated to match both outcomes.

## Front end — the small half, after the back end is green

The queue renders a delete proposal **identically to a create proposal**. `cockpit.html:1968`
computes `var text = r.sanitized_preview || r.reason || r.action` — and `stage_for_deletion`
fills `sanitized_preview` with *the first 200 characters of the note being deleted*
(`librarian.py:266`). So the row shows note content under a plain `APPROVE` button: it reads
as "save this note," and it means "destroy this note." `r.action` is only ever displayed as a
third-choice fallback that a real delete row never reaches.

Three lines of change, all in `renderQueueLive` (`cockpit.html:1965-1976`):

1. Read `r.action` and mark the row (`is-delete` class) when it is `'delete'`.
2. Label the destructive intent in the row text — "DELETE note: <preview>" — instead of
   letting the preview stand alone and read as authorship.
3. Change the button label on those rows to `APPROVE DELETE`.

Optionally, the meta line: `identity_state === 'n/a'` currently falls through all three
ternaries and renders empty. "removes from memory" fits the slot and costs one branch.

**This is intentionally last and intentionally small.** It is a legibility fix on top of a
correctness fix — worth doing, worth nobody's attention until the back end is right. If the
cycle has to stop early, it stops here, and the back end still shipped whole.

---

## Non-goals

- **Not closing the site-4 HITL hole, and not widening it either.** The Librarian agent
  holding both `stage_for_deletion` and (as of this cycle) an execute-approval tool would be
  a real, new capability, which is why `approve()` does **not** replace `write_note` in the
  agent's tool list (see Design) — site 4 keeps calling `write_note` directly, unchanged.
  Whether the agent *should* eventually be given real delete power, gated some other way, is
  a genuine open question — but it's a decision for Cycle 51 Phase 4, not a side effect of a
  hotfix.
- **Not touching `reject_approval`.** Rejecting a delete leaves `librarian_flag =
  'suggest_delete'` set on a note nobody is deleting. Real, adjacent, separate — and it is a
  cosmetic flag, not data loss.
- **Not the two orphan rows (Cycle 51 item A2).** Different item, done by hand.
- **No diagnosis work.** Everything here is confirmed by code read, twice, by two independent
  cold reviews of the Cycle 51 runbook.

---

## Definition of done

1. Sites 1–3 route through `approve()`; site 4 still calls `write_note` directly, confirmed
   by a test reading `build_librarian()`'s tool list. The grep is re-run and pasted into the PR.
2. Ten librarian tests + one webapi test + the site-4-unchanged test green (test 9 — a
   `request_approval`-constructed delete row — is non-negotiable, it's the only test that
   distinguishes reading `note_json` from reading the `note_id` column); three existing tests
   (`test_post_queue_approve_success`, `test_post_queue_approve_exception`,
   `test_librarian_run_approve_prompt`) repointed at `approve`, not left red; three
   meta-checks confirmed red-then-restored with a byte-identical diff.
3. Full suite green (1373 today).
4. `librarian_delete` appears in `audit.jsonl` for a real approved delete, including on the
   `OllamaUnavailable` branch (delete still commits; only the audit's vector-index note differs).
5. Front-end rows for deletes are visually distinct from creates before the click; CLI echo
   says "deleted" not "written" on a delete outcome.
6. One consolidated cold review of the applied diff — write-chokepoint + HITL path.

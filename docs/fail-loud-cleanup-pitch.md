# Fail-loud + honest-truncation cleanup (ponytail-audit slice)

*Status: PITCH — authored 2026-07-17 from a ponytail audit + independent Fable cold review. **NOT started. Execution BLOCKED — see Prerequisite.***
*Cycle number: PROVISIONAL. Cycles 35 (monitor pause-resume) and 36 (a–d: coverage audit/study/master-list, cockpit wiring + `webapi.py`) are in flight and **uncommitted in the working tree** as of this writing. This slice is numbered after they land — likely 37, or a 36 sub-slice; TBD once the tree is clean.*
*Discipline: 7-step dev-workflow gate. Local (Qwen3) writes all code/tests; cloud reviews. Ponytail restrictions lifted post-Kaggle → these are complete fixes, not deferrals.*
*Provenance: ponytail audit (43 markers, 20 files) triaged 4 real punts; Fable cold-review confirmed 3, rescoped 1, corrected 1 over-flag, and found 1 more. Net = the 4 below.*

---

## Prerequisite (hard gate — do not start until this clears)

The working tree currently has **uncommitted Cycle 35/36 work from another session** on the exact files this slice touches:
`monitor.py`, `librarian.py`, `cli.py` all modified (+164 lines), plus new `webapi.py` / `static/` / `test_monitor_control.py` / `test_webapi.py`. The **Cycle 36-2a TOCTOU fix is sitting uncommitted inside `librarian.write_note`** — the exact function Fix 2 below targets.

**Rule: do not begin this slice until that work is committed and the tree is clean for these files.** Executing now would interleave two sessions' edits to the same functions with no way to separate them. When the tree is clean, the WRITE step must **re-verify every line anchor below against the then-current code** (line numbers will have moved; `write_note`'s internal structure changed under the 36-2a atomic-claim fix).

---

## What this is (one line)

Four sites that **silently drop or silently truncate** a hand-off, a tool result, or an embedding — extending two principles kage already locked (Cycle 30.3 *fail-loud inter-agent hand-off*, Cycle 33.1 *honest failure markers over plausible garbage*) to sites that were missed. Not a new capability; hygiene that makes existing failures visible instead of invisible.

## The principle (already established, just not applied everywhere)

- **Cycle 30.3** narrowed a blanket `except Exception: pass` in Scout's deposit loop to audit `scout_deposit_parse_error` + emit a visible warning — because a silent drop of an inter-agent hand-off is invisible everywhere. **Fix 1 is the same bug at the Monitor deposit site.**
- **Cycle 33.1** made the browser arm return an honest "WEB SEARCH FAILED" marker instead of feeding a plausible-looking block page to the model as if it were real content. **Fix 3 is the same bug on the shell-arm timeout path.**

## Invariant enumerations (cold review MUST re-run these against the then-current tree, not trust this list)

**(a) Memory writers — which chunk the body before embedding, which don't:**
```
$ grep -rn "_embed(\|runtime.embed.embed(" src/kage/*.py
cli.py:274   _embed(chunk_text)         # _save        -> chunks (chunk.py, _CHUNK_TARGET=1500)
cli.py:816   _embed(chunk_text)         # import_      -> chunks
cli.py:872   _embed(chunk_text)         # import_      -> chunks
cli.py:349   _embed(query)              # search       -> short query, safe
librarian.py:769  runtime.embed.embed(body, ...)   # write_note -> FULL BODY, no chunking  <-- OUTLIER
```
`write_note` is the **only** memory writer that bypasses the chunking pipeline and embeds the whole body as one pseudo-chunk (records `char_end: len(body)`), so a >6000-char note silently hits `embed.py`'s `text[:6000]` clip → head-only vector, metadata claims full coverage.

**(b) Arm transports — timeout behavior:**
```
$ grep -n "async def _call_arm_" src/kage/arms.py
_call_arm_shell (97)   -> on asyncio.TimeoutError: kills proc, decodes PARTIAL chunks,
                          returns them, audits success=bool(data)  <-- returns partial as success, UNMARKED
_call_arm_mcp (139)    -> (re-verify) MCP client timeout path
_call_arm_browser (182)-> (re-verify) MCP/Playwright path; Cycle 33.1 added _is_blocked_page marker
_call_arm_http (222)   -> _http._get raises on timeout (no partial-return path)
```
Only the **shell** path returns unmarked partial output as success. Cold review re-verifies mcp/browser don't share the shape.

**(c) Silent-swallow sites near the deposit/digest path:** `monitor.py:793` (`except: pass` on deposit) and the fact that `_deposit_context_snapshot` (monitor.py ~720) *does* guard `KeyError` on the observations file while `_digest_impl` (monitor.py:762) does **not** — same file, inconsistent robustness.

---

## The four fixes

### Fix 1 — monitor.py:793: silent Monitor→Librarian deposit drop
**Now:** `try: _deposit_context_snapshot(digest[:600]) except Exception: pass`. A persistent deposit failure (locked DB, schema drift) drops the daily hand-off forever with zero signal.
**Fix:** narrow + audit, mirroring Cycle 30.3 exactly — emit a `monitor_deposit_error` audit event (with the exception type) and a visible `⚠` line; keep going (the digest itself is already written, so this stays non-fatal — but *visible*).

### Fix 2 — librarian.write_note: whole-body embed bypasses chunking (silent truncation)
**Now:** embeds the full body as one pseudo-chunk; >6000-char notes get head-only vectors (via `embed.py`'s clip), degrading dedup/similarity for long approved notes.
**Fix (rescoped per Fable):** fix the **root cause at the write site** — chunk the body the same way `_save` does (the enumerated (a) pipeline), instead of patching `embed.py` with a warning. This makes the 6000-clip unreachable and makes `write_note` consistent with every other writer. **Interacts with the uncommitted 36-2a `write_note` restructure — must be written on top of that, not before.**

### Fix 3 — arms.py:118-131: shell-arm timeout returns partial output as success
**Now:** on `asyncio.TimeoutError` the proc is killed, partial `chunks` are decoded and returned, audited `success=bool(data)`. A hung Calendar/Mail script yields a partial list the model presents as complete — the exact anti-pattern Cycle 33.1 fixed for the browser arm.
**Fix:** on timeout, append a `\n[TRUNCATED — arm timed out]` marker to the returned text and audit `timeout: true`, so the model (and the anti-fabrication prompt clause) treat it as incomplete, not as the full answer.

### Fix 4 — monitor.py:762: one malformed observation line crashes the whole digest
**Now:** `r['ts']` / `r['findings']` are read *outside* the `except json.JSONDecodeError` guard, so a valid-JSON line missing either key raises `KeyError` and kills the entire digest run — while the deposit path guards the same file.
**Fix:** guard the key access (`.get` with a skip, or move inside the try), consistent with `_deposit_context_snapshot`'s handling of the same file. Minor, but same "don't let one bad record kill the run" family.

## Scope

**In:** the 4 sites above, as one cohesive "make silent failures loud" slice (3 of the 4 are literally the same principle).
**Out:** the ~36 legitimate ponytail simplifications the audit confirmed as keepers (token estimates, O(n) scans, keyword-routing ceiling, FTS operator-strip, guard denylist tripwire — all accurate ceilings, not bugs). The downgraded `cli.py:2984` plus-address unescape (cosmetic registry field only — Fable traced the blast radius; keep). Deferred feature seams (`scout.py:442` yt-dlp, `observe.py:114` browser-URL stub).

## Test plan (local writes in step 5)

- **Fix 1:** monkeypatch `_deposit_context_snapshot` to raise → assert a `monitor_deposit_error` audit event is written and the digest file still exists (non-fatal but visible). **Real-schema rule:** at least one test exercises the deposit against a real `init_schema()` DB, not a mocked conn (the failure mode is schema/DB-shaped).
- **Fix 2:** write_note on a >6000-char body against a **real `init_schema()` DB** → assert multiple chunk rows exist with contiguous `char_start`/`char_end` covering the whole body (not one pseudo-chunk with `char_end=len(body)`). This is the real-schema-test-rule case — a mocked conn can't catch the chunk-row shape.
- **Fix 3:** `_call_arm_shell` with a handler that sleeps past the timeout → assert the returned text ends with `[TRUNCATED — arm timed out]` and the audit record has `timeout: true`.
- **Fix 4:** `_digest_impl` fed an observations file with one valid-JSON line missing `findings` → assert the digest run completes (skips/handles the bad line) instead of raising `KeyError`.

## Cold review

The *findings* already had an independent Fable cold-review pass (confirmed 3, rescoped Fix 2 to the write site, corrected the cli.py:2984 over-flag, found Fixes 3 & 4). Per discipline, the **pitch itself** gets one more independent cold review (fresh subagent, re-running the enumeration greps against the then-current post-35/36 tree) **before any code is written** — because the anchors will have moved and Fix 2 layers on top of an uncommitted restructure.

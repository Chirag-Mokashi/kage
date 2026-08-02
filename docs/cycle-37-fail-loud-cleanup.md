# Cycle 37 — Fail-loud cleanup (Part A: 4 silent-failure sites)

*Status: **SHIPPED** (commits `3cf035f` + follow-up `ddb47e0`; released as v0.37.0; pushed to `origin/main` 2026-08-02). Authored 2026-07-17 (ponytail-comment audit + Fable cold review), executed 2026-07-19. Follow-up fix (per-chunk commit durability for Fix 2) committed 2026-07-21 as `ddb47e0` after post-commit cold review found the partial-failure edge case.*
*Cycle number: this file was `docs/codebase-cleanup-pitch.md` (Part A section) until Part A landed, under the then-current "number earned at commit" rule. That rule reversed 2026-07-20 (see [Cycle 38](cycle-38-codebase-refactor.md)) — pitches now get numbered at draft time. Part B (refactor/simplification, including the cli.py split), still `[proposed, not started]`, is now **Cycle 38** — see `docs/cycle-38-codebase-refactor.md`.*
*Discipline: 7-step dev-workflow gate. Local (Qwen3) wrote all code/tests via `kage ask`; cloud planned, reviewed, and caught bugs before every apply. Ponytail restrictions lifted post-Kaggle → complete fixes, not deferrals.*
*Provenance: ponytail-comment audit (43 markers) triaged 4 real punts, Fable-confirmed. The pitch's own enumeration was independently re-verified exact by a cold-review pass on 2026-07-19 before execution began.*

> ### Post-ship changelog — subagent cold review (2026-07-19) found 1 real bug
> The commit above shipped all 4 fixes + 4 tests, full suite green (1162/1162). Per the discipline's "whole feature gets one consolidated subagent cold-review" rule — which had NOT yet run before the commit — a fresh subagent reviewed the actual diff afterward, independent of the session that wrote it.
>
> **Verdict: Fixes 1, 3, 4 correct, no issues.** Non-vacuous tests, no regressions (checked every caller of the 4 touched functions), no resource leaks, no audit-schema drift (other consumers already read both `type`- and `event`-keyed records).
>
> **Fix 2 (librarian.write_note chunking) had a real follow-up bug.** The embed loop's `conn2.commit()` sat once, *after* the whole per-chunk loop, inside a blanket `except Exception: pass`. If chunk N of a multi-chunk note failed to embed, chunks `1..N-1` had already been written into ChromaDB but their `needs_embed=0` UPDATEs were never committed (`conn2.close()` on an uncommitted connection implicitly rolls back) — so a future `kage reindex` retry would re-embed chunks that were already done, a duplicate-embed edge case. Exactly the class of silent-failure bug this cycle exists to close.
>
> **Follow-up fix:** `conn2.commit()` moved inside the loop, after each chunk's UPDATE — a partial failure now only leaves the *actually-failed* chunk (and anything after it) at `needs_embed=1`. New test `test_write_note_partial_embed_failure_commits_prior_chunks` proves it (verified non-vacuous: fails against the pre-fix code via a stash/revert check). Written + reviewed + full suite green (1163/1163). **Not yet committed as of this writing** — same local-commit-only discipline as the original 4 fixes.

---

## Prerequisite — ✅ CLEARED 2026-07-19

Cycles 35 (`2f9cd38`) and 36 (`7e9f430`) landed before this slice executed; the tree was clean.

**Reconciliation note (historical):** the Cycle 35 commit `2f9cd38` is titled "...+ fail-loud cleanup" and committed an earlier draft of this pitch doc, but it implemented a **different, complementary** fail-loud pass (LIKE-wildcard escaping in approval-id match, inter-process locks on `gate.append_queue` / `learn.accept_pending`, stable-id backfill for privacy-queue entries). It did NOT implement the four fixes below — verified 2026-07-19 all four were still open in committed code before this cycle executed.

---

## What this is (one line)

Four sites that **silently drop or silently truncate** a hand-off, a tool result, or an embedding — extending two principles kage already locked (Cycle 30.3 *fail-loud inter-agent hand-off*, Cycle 33.1 *honest failure markers over plausible garbage*) to sites that were missed. Not a new capability; hygiene that makes existing failures visible instead of invisible.

## The principle (already established, just not applied everywhere)

- **Cycle 30.3** narrowed a blanket `except Exception: pass` in Scout's deposit loop to audit `scout_deposit_parse_error` + emit a visible warning — because a silent drop of an inter-agent hand-off is invisible everywhere. **Fix 1 is the same bug at the Monitor deposit site.**
- **Cycle 33.1** made the browser arm return an honest "WEB SEARCH FAILED" marker instead of feeding a plausible-looking block page to the model as if it were real content. **Fix 3 is the same bug on the shell-arm timeout path.**

## Invariant enumerations (as verified pre-execution)

**(a) Memory writers — which chunk the body before embedding, which don't:**
```
$ grep -rn "_embed(\|runtime.embed.embed(" src/kage/*.py
cli.py:274   _embed(chunk_text)         # _save        -> chunks (chunk.py, _CHUNK_TARGET=1500)
cli.py:816   _embed(chunk_text)         # import_      -> chunks
cli.py:872   _embed(chunk_text)         # import_      -> chunks
cli.py:349   _embed(query)              # search       -> short query, safe
librarian.py:769  runtime.embed.embed(body, ...)   # write_note -> FULL BODY, no chunking  <-- OUTLIER
```
`write_note` was the **only** memory writer that bypassed the chunking pipeline and embedded the whole body as one pseudo-chunk (recorded `char_end: len(body)`), so a >6000-char note silently hit `embed.py`'s `text[:6000]` clip → head-only vector, metadata claiming full coverage.

**(b) Arm transports — timeout behavior:**
```
$ grep -n "async def _call_arm_" src/kage/arms.py
_call_arm_shell (97)   -> on asyncio.TimeoutError: kills proc, decodes PARTIAL chunks,
                          returns them, audits success=bool(data)  <-- returned partial as success, UNMARKED
_call_arm_mcp (139)    -> unaffected, different shape
_call_arm_browser (182)-> unaffected; Cycle 33.1 already added _is_blocked_page marker
_call_arm_http (222)   -> _http._get raises on timeout (no partial-return path)
```
Only the **shell** path returned unmarked partial output as success.

**(c) Silent-swallow sites near the deposit/digest path:** `monitor.py:793` (`except: pass` on deposit) and the fact that `_deposit_context_snapshot` (monitor.py ~720) *did* guard `KeyError` on the observations file while `_digest_impl` (monitor.py:762) did **not** — same file, inconsistent robustness.

---

## The four fixes (as shipped)

### Fix 1 — monitor.py: silent Monitor→Librarian deposit drop
**Was:** `try: _deposit_context_snapshot(digest[:600]) except Exception: pass`.
**Now:** narrows the except, mirroring Cycle 30.3 exactly — emits a `monitor_deposit_error` audit event (with `error_type`) and a visible warning line; stays non-fatal (the digest itself is already written) but *visible*.

### Fix 2 — librarian.write_note: whole-body embed bypassed chunking
**Was:** embedded the full body as one pseudo-chunk; >6000-char notes got head-only vectors.
**Now:** chunks the body via `_chunk_note` (same pipeline `_save` uses) and writes one `chunks` row + one embed/ChromaDB-add call per chunk. Post-ship follow-up (see changelog above): per-chunk commit for partial-failure durability.

### Fix 3 — arms.py: shell-arm timeout returned partial output as success
**Was:** on `asyncio.TimeoutError` the proc was killed, partial `chunks` decoded and returned, audited `success=bool(data)`.
**Now:** on timeout, appends a `\n[TRUNCATED -- arm timed out]` marker to the returned text and audits `timeout: true` — matching the browser arm's existing ASCII-dash marker convention (`WEB SEARCH FAILED -- ...`) rather than the pitch draft's em-dash.

### Fix 4 — monitor.py: one malformed observation line crashed the whole digest
**Was:** `r['ts']` / `r['findings']` read outside the JSON-decode guard, so a valid-JSON line missing either key raised `KeyError` and killed the entire digest run.
**Now:** guards via `.get()` with safe defaults, consistent with `_deposit_context_snapshot`'s handling of the same file.

## Scope

**In:** the 4 sites above, as one cohesive "make silent failures loud" slice.
**Out:** the ~36 legitimate ponytail simplifications the audit confirmed as keepers (token estimates, O(n) scans, keyword-routing ceiling, FTS operator-strip, guard denylist tripwire). The downgraded `cli.py:2984` plus-address unescape (cosmetic registry field only). Deferred feature seams (`scout.py:442` yt-dlp, `observe.py:114` browser-URL stub).

## Test plan (as shipped)

- **Fix 1:** `test_digest_impl_deposit_error_is_audited_not_crashed` — a raising `_deposit_context_snapshot` still produces the digest file and a `monitor_deposit_error` audit record.
- **Fix 2:** `test_write_note_chunks_long_body` (real `init_schema()` DB, satisfies the REAL-SCHEMA TEST RULE) — a >6000-char body produces multiple contiguous chunk rows, not one. Plus the post-ship `test_write_note_partial_embed_failure_commits_prior_chunks`.
- **Fix 3:** `test_call_arm_shell_timeout_returns_truncated_marker` — a real `asyncio.timeout()` fires via a fake proc that sleeps past the deadline; asserts the marker string and `timeout: true`.
- **Fix 4:** `test_digest_impl_skips_malformed_observation_line` — a line missing `findings` no longer raises; the digest run completes.

## Cold review

- **Pitch-level:** Fable pass (pre-execution) confirmed 3 of the original findings, rescoped Fix 2 to the write site, corrected an over-flag on `cli.py:2984`, and found Fixes 3 & 4. A second independent pass (2026-07-19, subagent) re-derived the enumeration from source and verified all 4 findings exact.
- **Code-level:** cloud-inline review during execution caught 5 real bugs in local's output before anything was applied (a `lambda: raise ...` syntax error, a mangled f-string, a dead loop-counter that would have busy-spun instead of testing the timeout path, a wrong expected-string in a test assertion, a leaked sqlite connection on an exception path) — all logged to `kage-corrections`.
- **Post-commit, independent subagent review** (see changelog above) — the mandatory step that had been skipped before the first commit — found the Fix 2 partial-commit durability bug described above.

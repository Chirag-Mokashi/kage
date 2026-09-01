# Cycle 58 — Receipt honesty: arm-level masking (A5) + the agent-mode false claim (A4)

*Status: SHIPPED 2026-08-11, v0.57.0. 2 cold reviews on the pitch; executed via the
7-step dev-workflow gate (local wrote every code/test fragment as byte-verified
transcription, cloud planned+reviewed); full suite 1430/1430 passed (1421 baseline + 9
new tests, exact match, zero regressions); the original A5 reproduction probe re-run
against the fix and confirmed flipped (`masked_count: 1` where it previously showed
`0`).*

Closes two backlog items from `docs/backlog.md`, both live-reproduced on 2026-08-11
before this pitch was written (probe scripts, not code reading). Both are the same
class of defect: **a receipt that states something the code cannot back up.** They sit
in two adjacent surfaces of one UI, and today those two surfaces disagree with each
other about how much kage is willing to claim.

---

## Why these two together

Cycle 49 established the rule this cycle extends: *a receipt may only claim what the
backend actually knows.* It fixed the chat receipt's "nothing left your machine" by
deriving `egressing_arms` from arm **transport** rather than a masking-policy flag.

That fix left two holes on either side of it:

- **A5** — the chat receipt now correctly says *"an arm reached the network"*, but
  still says **`0 masked`** on those exact turns, because real masking that happened
  one layer down is discarded before the receipt is built. It understates.
- **A4** — the agent receipt, three lines away in the same file, still hardcodes the
  literal string Cycle 49 removed from chat. It overstates.

One cycle, one principle, two directions of the same lie. Splitting them would mean
touching `cockpit.html`'s receipt rendering twice in two cycles.

---

## A5 — local turn + network arm renders `0 masked`

### What actually happens (live-reproduced)

`probe_a5_masking.py`, two steps, real code paths:

1. `arms._call_arm("browser", "...SECRET-VALUE-12345...", "personal")` with the browser
   transport handler stubbed to capture its input. The handler received
   `[REDACTED_1]` — **the masking is real and it works.**
2. The identical scenario through `engine.answer_once(..., destination="ollama")`
   returned `masked_count: 0`, `egress_diff: []`, while `egressing_arms` correctly
   contained `browser`.

So the receipt reports zero masking on a turn where masking demonstrably occurred.

### Root cause — three independent contributors

```
arms.py:357     question = gate.two_pass_gate(question, source=f'{transport}-arm')[0]
                                                                                  ^^^
                the mapping is discarded at the subscript. Unconditional --
                this happens on cloud turns too (see "secondary finding" below).

engine.py:25    masked = destination != "ollama"
                -> for a local turn, _finish_buffered's entire masking block
                   (lines 85-93) is skipped, so _req_map is never populated
                   from any source at all.

engine.py:175   "masked_count": 0,   <- answer_stream's LOCAL branch hardcodes it
engine.py:176   "egress_diff": [],      independently of _finish_buffered.
```

The third one is the path the cockpit actually uses: Cycle 52 made `send()` always
request `stream: true`, so every live cockpit chat turn goes through `answer_stream`.
Fixing only `_finish_buffered` would leave the user-visible bug untouched.

### Secondary finding (in scope, cheap)

`arms.py:357` discards the mapping **regardless of destination** — it is not a
local-only bug. On a cloud turn the count still comes out right, structurally rather
than coincidentally: `_prepare` passes the same `question` variable into both the arm
call (line 51) and `q_for_answer` (line 76, `f"[{context_bar}]\n{question}"`, always a
superset string), so anything the arm sees is always also present in the text
`_finish_buffered` masks at the chat layer — the same secret gets masked twice, and the
second mapping is the one counted. (Cold review, 2026-08-11: confirmed via trace; the
earlier "only in the arm-bound query" framing described a case this code path can't
actually produce.) What's genuinely lost even on cloud turns is attribution — nothing
records that a masking event was *caused by an arm call* rather than the chat-level
pass, so there's no way to audit which layer actually did the work.

The fix below closes this as a side effect of doing A5 properly, at no extra cost.

### Fix — one shared per-request map (the Cycle 23 precedent)

Cycle 23 already established the pattern: *condensed query + history + retrieved
context are masked through one shared per-request map.* Arm calls were never joined to
that map. Join them.

**1. `arms.py` — `_call_arm` gains a keyword-only out-param.**

```python
async def _call_arm(arm_name, question, identity, timeout=30.0, *, mask_map=None):
    ...
    if arm.get('egresses_query', egressing_default):
        from kage import gate
        question, _m = gate.two_pass_gate(question, source=f'{transport}-arm',
                                          existing_mapping=mask_map)
        if mask_map is not None:
            mask_map.update(_m)
```

`redact.substitute` returns a **new** dict (`mapping = dict(existing_mapping or {})`,
`redact.py:41`) rather than mutating — hence the explicit `.update()`. Passing
`existing_mapping=mask_map` when it is `None` is exactly today's behavior, so every
caller that does not opt in is bit-for-bit unchanged. Passing it when it is a dict also
makes placeholder numbering continue consistently across multiple arms in one turn,
which is the whole point of the shared-map pattern.

An out-param rather than a changed return type is deliberate: `_call_arm` returns
`str | None` and has **6 production call sites** (enumerated below). A tuple return
would break all 6 plus ~20 test doubles to serve one caller.

**2. `engine.py` `_prepare` — accumulate across arms, return it.**

```python
arm_mask_map: dict[str, str] = {}
for arm_name in arm_names:
    result = await _cli._call_arm(arm_name, question, identity, mask_map=arm_mask_map)
```

Added to `_prepare`'s return dict as `arm_mask_map`.

**3. `engine.py` `_finish_buffered` — seed `_req_map` instead of starting empty.**

```python
_req_map: dict[str, str] = dict(prep.get("arm_mask_map") or {})
```

Chat-layer masking then continues numbering from there, `masked_count = len(_req_map)`
picks up arm entries for free, and the double-masking coincidence goes away.

`egress_diff` (line 103) drops its `if prep["masked"]` guard and becomes unconditional:

```python
egress_diff = [{"placeholder": k, "value": v} for k, v in _req_map.items()]
```

The map is empty when nothing was masked, so this is identical for every existing case
and correct for the new one. Net: one branch deleted.

**4. `engine.py` `answer_stream` local branch — derive, don't hardcode.**

Lines 175-176 read from `prep["arm_mask_map"]` the same way. This is the line the
cockpit actually hits.

### Enumerated call sites (INVARIANT ENUMERATION RULE)

`grep -rn "_call_arm(" src --include="*.py"`, run 2026-08-11 against HEAD:

```
src/kage/arms.py:330          def _call_arm(...)                    <- the seam itself
src/kage/webapi.py:905        _arms._call_arm("calendar", ...)      <- unchanged
src/kage/warm_producers.py:77 _arms._call_arm("calendar", ...)      <- unchanged
src/kage/warm_producers.py:85 _arms._call_arm("gmail", ...)         <- unchanged
src/kage/cli.py:80            async def _call_arm(*a, **kw)         <- delegation shim,
                                                                      passes kwargs through
src/kage/cli.py:1311          _call_arm(_arm_name, ...)             <- unchanged (see below)
src/kage/engine.py:51         _cli._call_arm(arm_name, ...)         <- THE ONLY ONE CHANGED
src/kage/mcp_server.py:251    _cli._call_arm(arm_name, ...)         <- unchanged (see below)
```

**Exactly one production call site changes.** `cli.py:1311` (`kage ask`) and
`mcp_server.py:251` already run their own `two_pass_gate` passes with their own shared
mapping (`cli.py:1338-1343`, `mcp_server.py:272-275`) and neither renders a cockpit
receipt, so they are deliberately out of scope. The cold review should re-run this grep
rather than trust this list.

**Test doubles that break** — `engine.py:51` gaining a kwarg breaks any monkeypatched
`_call_arm` whose signature does not accept it. Confirmed by grep, three fakes, all in
`tests/test_engine.py` (lines 72, 113, 124), each declared
`async def fake_call_arm(arm_name, question, identity)`. Each needs `**kw` added. The
fakes in `test_webapi.py`, `test_warm_producers.py`, and `test_cli.py` patch call sites
that are **not** changing and must be left alone.

### Cockpit — fixing the backend alone would create a NEW false claim

`receiptHtml` (`cockpit.html:2484-2512`) currently branches:

```
:2502   if (maskedCount > 0 && egressDiff.length)  -> "what the cloud actually saw"
                                                      "N values substituted before
                                                       dispatch · restored in your copy"
:2508   else if (loc && egressing_arms.length === 0) -> "Stayed fully local"
```

With A5 fixed, a **local** turn with a network arm reaches the first branch for the
first time — and both of its embedded claims are then false:

- *"what the **cloud** actually saw"* — no cloud was involved; the **arm** saw it.
- *"restored in your copy"* — restore only runs under `if prep["masked"]`
  (`engine.py:97`), which is False on local turns. Nothing is restored.

So the copy must branch on `loc`. For the local-arm case:
**"🛡 what the arm actually sent"** / *"N values substituted before the arm call."* —
with no restore claim.

(Line 2508 needs no change: it is an `else if`, and Cycle 49 already made it require
`egressing_arms.length === 0`.)

### Found, not fixed here

On a local turn the arm's *result* is never restored, so if a network arm echoes the
masked query back, a literal `[REDACTED_1]` can surface in the answer. This exists
today and is unchanged by this cycle. It is not fixed here because the honest fix
belongs on the streaming path (`_stream_local` cannot restore a placeholder split
across chunks without buffering, which would break Cycle 32's local-streams-live
invariant). Narrow reachability: local turn **and** network arm **and** the arm echoes
the query **and** a vault/PII hit. Logged to `docs/backlog.md` instead.

Also: the `chat_dispatch` audit write (`engine.py:97`) stays gated on `prep["masked"]`,
unchanged by this cycle. After the fix, local-turn arm-level masking becomes honestly
visible in the *cockpit receipt* but still produces no `audit.jsonl` record — an
audit-trail asymmetry between the two, distinct from and smaller than the receipt bug
this cycle actually closes. Not fixed here; logged for the same reason as the restore
gap above.

---

## A4 — the agent receipt claims what nothing measured

### What actually happens (live-reproduced)

`probe_a4_agent_receipt.py`: real Chromium, real `cockpit.html`, real `kage serve`,
with `engine.run_agent` stubbed to return one step whose command was
`curl -s https://api.github.com/zen` and whose output was a real external API response.
The DOM rendered the curl command and its output, and directly beneath them rendered
**"nothing left your machine."**

### Root cause

`cockpit.html:2744` is a hardcoded literal in `agentSend()`'s render block. This is not
a stale value — there is no value. The entire agent pipeline carries no network signal:

```
engine.py:347   return {"steps": steps, "answer": answer, "step_count": len(steps)}
engine.py:264   _run_bash -> subprocess.run(["bash", "-c", cmd])   # no classification
engine.py:334   _DESTRUCTIVE.search(cmd)                           # denylist, unrelated
```

`_DESTRUCTIVE` blocks a fixed denylist (`rm -r`, `mkfs.`, `git push --force`, …) and
says nothing about network reach. So **no backend change could make the current string
accurate** — the claim is unverifiable by construction.

### Fix — stop asserting it

Cycle 49's own precedent: *absent evidence of egress means unknown, not empty — make no
claim.* Applied here, the receipt should state what is genuinely known (the loop and
the model ran locally; N steps) and mark what is not (what those commands did).

Recommended:

```
⚡ local agent · 3 steps · commands not audited for network use
```

Silently deleting the segment is worse: the user then cannot distinguish *"we checked
and nothing left"* from *"we never checked."* The explicit unknown is the Transparent
option.

**Considered and rejected: inferring network use from command text.** Scanning for
`curl`/`wget`/`ssh`/`git push` is exactly the substring-keyword ceiling `_detect_arms`
already has and that backlog item **C2** exists to remove. It could only ever be used
fail-safe (escalate to "may have used the network", never de-escalate to a safety
claim), which means its entire output space is *"maybe"* vs *"unknown"* — near-zero
information for a real keyword list to maintain. Not worth it. If Chirag wants it, it
is a clean bolt-on later and this cycle's structure does not block it.

### Testability refactor (small, motivated)

The agent receipt is built inline inside `agentSend()`, so it cannot be unit-tested the
way `receiptHtml` can. Extract the string-building into a pure
`agentReceiptHtml(data)` alongside `receiptHtml`, and wrap both in
`CYCLE58-RECEIPT-START` / `CYCLE58-RECEIPT-END` markers — the same extraction
mechanism `tests/test_cockpit_render.py` already uses for `renderMarkdown`.

---

## Files changed

| File | Change |
|---|---|
| `src/kage/arms.py` | `_call_arm` keyword-only `mask_map` out-param (~4 lines) |
| `src/kage/engine.py` | `_prepare` accumulate + return; `_finish_buffered` seed + unconditional `egress_diff`; `answer_stream` local branch derive |
| `src/kage/static/cockpit.html` | `receiptHtml` local-vs-cloud egress copy; extract `agentReceiptHtml`; replace the A4 literal; `CYCLE58-RECEIPT-*` markers |
| `tests/test_engine.py` | 3 existing fakes gain `**kw`; new A5 tests |
| `tests/test_cli.py` | new `_call_arm` out-param tests (arms tests live here) |
| `tests/test_cockpit_receipt.py` | **new** — node-extraction tests for both receipts |

`cli.py`, `mcp_server.py`, `webapi.py`, `warm_producers.py`, `gate.py`, `redact.py`,
`serve.py` are **untouched**.

---

## Tests

Deliberately **no Playwright**. Both receipt builders are pure string functions, so the
`test_cockpit_render.py` node-extraction pattern covers them at a fraction of the cost
and with none of the stateful-fixture risk the FULL-SUITE VERIFICATION RULE was written
about (Cycle 57).

**A5 — `tests/test_cli.py`** (arms seam)
1. `_call_arm` with `mask_map={}` on an egressing arm populates the dict **and** the
   handler receives masked text.
2. `_call_arm` with no `mask_map` behaves exactly as before (regression guard on the 6
   unchanged call sites).
3. Two arms sharing one map continue placeholder numbering rather than colliding.

**A5 — `tests/test_engine.py`**
4. `answer_once(destination="ollama")` + network arm + vault value →
   `masked_count > 0` and `egress_diff` non-empty. *This is the exact assertion that
   fails on today's code — the probe's step 2.*
5. `answer_stream(destination="ollama")` → the terminal provenance frame carries the
   same non-zero count. *Guards the line the cockpit actually hits.*
6. A cloud turn's `masked_count` does not double-count a value present in both the
   arm-bound query and the chat text.
7. A local turn with a **non-network** arm still reports `0 masked`.

**A4/A5 — `tests/test_cockpit_receipt.py`** (new, node extraction)
8. `agentReceiptHtml` output contains no "nothing left your machine" for any input.
9. `receiptHtml` with `destination:'ollama'` + masked values renders the arm copy and
   **not** the word "cloud" and **not** "restored in your copy".
10. `receiptHtml` with a cloud destination still renders the original cloud copy.

---

## Definition of done

- [x] All 10 tests above written by local (byte-verified transcription), reviewed by
      cloud, passing.
- [x] `uv run pytest -q` full suite green: 1430 passed (1421 baseline + 9 new, zero
      regressions).
- [x] The A5 probe re-run against the fix now reports non-zero — flipped: `masked_count:
      1`, `egress_diff` populated, where it previously showed `0`/`[]`.
- [x] `grep -c "nothing left your machine" src/kage/static/cockpit.html` returns 1 (the
      Cycle 49 chat-receipt string, now at `:2514` — line number shifted by the new
      `CYCLE58-RECEIPT-START` marker inserted above it, same string, still earned).
- [x] `docs/backlog.md`: A4 and A5 struck through; the local-restore gap and the
      audit-trail asymmetry (found in cold review 2) both added.
- [ ] Release ritual (all four): version bump `0.56.0` -> `0.57.0` in `pyproject.toml`
      + `src/kage/__init__.py`, CHANGELOG entry, git tag, status line in this doc.

---

## Cold reviews

- [x] Review 1 (2026-08-11, subagent, fresh context) — independently re-ran the
      `_call_arm` grep, hand-traced the seeding-collision risk against `redact.py`'s
      counter-derivation logic (confirmed structurally safe: numbering is regex-derived
      from existing placeholder keys and values are deduped, so seeding `_req_map`
      cannot collide or duplicate), verified every cited line number, confirmed
      `egress_diff` exposure is not a new trust boundary (already exposed identically
      for cloud turns on the same token-gated localhost endpoint), and confirmed
      `answer_stream`'s only caller (`serve.py:386`) is unaffected elsewhere. One
      correction applied: the secondary finding's illustrative counterexample was
      unreachable given `_prepare`'s actual variable flow — fixed above. No load-bearing
      flaw found.
- [x] Review 2 (2026-08-11, subagent, fresh context) — independently grepped every
      existing test asserting `masked_count`/`egress_diff`/the receipt strings; confirmed
      none assert the buggy behavior on a real arm+PII scenario (the only 3 tests that
      would break are the 3 signature fakes Review 1 already found), confirmed the
      `prep["masked"]==False` + no-arm case is bit-for-bit unchanged, ran the DoD's
      `grep -c` check live (2 today, correctly reduces to 1), confirmed `_stream_local`
      has no interaction with the new code path, and re-verified the `arm_mask_map`
      threading character-by-character against the actual `_prepare` loop. No
      load-bearing flaw found. One polish addition applied: the audit-trail asymmetry
      (local-turn arm masking now visible in the receipt but still absent from
      `audit.jsonl`) added to "Found, not fixed here" above.
- [x] Review 3 (2026-08-11, subagent, fresh context) — consolidated review of the
      **applied code** (commit `1caf4cb`), not the pitch: independently re-derived the
      `_call_arm` call-site grep, hand-traced `_prepare`/`_finish_buffered`/
      `answer_stream`'s control flow against the real diff (confirmed `arm_mask_map` is
      unconditionally present in `_prepare`'s return, ruling out a `KeyError` on any
      path), read the live `cockpit.html` JS and ran `test_cockpit_receipt.py` directly
      against real Node, and checked `serve.py` to confirm `egress_diff` exposure is
      identical across destinations. Found one real defect:
      `test_answer_once_cloud_no_double_count_with_arm_masking` didn't test what its
      docstring claimed — proven by checking out the pre-fix commit and running the test
      against it: **it passed against the bug**, because the chosen question text
      repeated the same secret the arm masked, so the chat-layer pass alone produced the
      same count with zero dependency on `arm_mask_map` seeding. Fixed: renamed to
      `test_answer_once_cloud_arm_masking_survives_into_chat_layer_seed`, arm-bound
      secret changed to one absent from the chat-layer text
      (`onlyseenonthearm@synthetic.test`) so the count can only come from seeding.
      Re-verified both directions live: fails against `1caf4cb~1` (`0 == 1`), passes
      against the fix. Full suite re-run: still 1430/1430, zero regressions.

---

## Dev workflow

```
1 PLAN code     -> cloud (this doc)
2 WRITE code    -> local (Qwen3 via kage ask)
3 REVIEW code   -> cloud
4 PLAN tests    -> cloud
5 WRITE tests   -> local
6 REVIEW tests  -> cloud
7 RUN tests     -> local
```

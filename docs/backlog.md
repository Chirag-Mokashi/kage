# kage — open backlog & known issues

*Living tracker. Update this file in place — don't create a dated copy. When something
ships: either strike it through (`~~like this~~`) with the fix date/commit if the record is
worth keeping, or delete the line outright if the cycle doc that fixed it is record enough.
Your call each time.*

*Every item should carry a "confirmed" date. An item older than a couple weeks should be
re-verified live before it's trusted or acted on — code moves, and this file is a set of
point-in-time observations, not guaranteed-current state (same discipline as
[[project_skeptical_operating_value]]).*

---

## Diagnosed, root-caused, unscoped

From `docs/cycle-51-cockpit-triage-part-two.md`'s Phase 3/4. Renumbering into individual
pitches was deliberately deferred (Chirag's call, 2026-08-05) to avoid the over-scoping that
forced Cycles 48/49 to be re-cut. These are real, named, and ready to draft whenever picked up.

- [ ] **B4 (Chroma staleness) — `kage serve`'s 502s.** Confirmed 2026-08-05. The long-lived
  process caches ChromaDB's `System` per-directory at process level and never re-reads disk;
  an out-of-process write (`remember`/`forget`/`reindex`/a Librarian approve) desyncs it, and
  every subsequent `/v1/chat/completions` call throws ChromaDB's own `Error finding id`. Live
  workaround only: restart `kage serve`. No durable fix written (periodic refresh /
  `SharedSystemClient`-aware invalidation / moving off a long-lived in-process client — all
  unscoped). **User-visible and probably the highest-value item on this list.**
- [ ] **B2 — Scout produces 0 cards sometimes.** Still a genuinely open probe, not diagnosed.
  Cycle 48's "unchecked returncode" theory is unconfirmed — `claude -p` printing a rate-limit
  notice plausibly still exits 0.
- [ ] **A3 — knowledge capped at an old cycle.** Root cause: `kage import` has no dedup on
  `source` (`cli.py:744` as of 2026-08-04, re-verify). Stats need re-snapshotting — the
  triage doc's own numbers (90/8 docs) were already stale when written.
- [x] ~~**A4 — Agent-mode receipt lies.**~~ **SHIPPED 2026-08-11, Cycle 58
  (`docs/cycle-58-receipt-honesty.md`).** The agent receipt no longer hardcodes "nothing
  left your machine" — it now says "commands not audited for network use," an honest
  unknown rather than a false claim, since `run_agent`'s return shape carries no network
  signal at all. 2 cold reviews, 1430/1430 tests pass.
- [x] ~~**A5 — local turn + network arm renders `0 masked`.**~~ **SHIPPED 2026-08-11,
  Cycle 58 (`docs/cycle-58-receipt-honesty.md`).** `_call_arm` gained a `mask_map`
  out-param threaded through `_prepare`/`_finish_buffered`/`answer_stream`'s local branch;
  the arm's own masking event is now captured instead of discarded. Also closed as a side
  effect: the unconditional mapping-discard that affected cloud turns too (no arm
  attribution, even though the count usually came out right by coincidence). Re-run of the
  original reproduction probe confirms the fix live: `masked_count: 1`,
  `egress_diff: [{'placeholder': '[REDACTED_1]', 'value': 'SECRET-VALUE-12345'}]` where it
  previously showed `0`/`[]`. Not fixed here (logged, narrow reachability): a local turn's
  arm *result* is never restored, so an echoing network arm could surface a literal
  placeholder in the answer; and the `chat_dispatch` audit write stays gated on
  `prep["masked"]`, so local-turn arm masking is now visible in the receipt but still
  produces no `audit.jsonl` record.
- [ ] **A6 — queue + audit have no identity dimension.** `get_queue` takes no identity;
  `/kage/audit` has no identity dimension while the live log carries `family`/`school`/
  `personal` records.
- [ ] **A7 — calendar-write rows carry zero identity references.** Write-arm schema change +
  backwards-compat needed for existing proposal files.
- [ ] **C1 — decided yes, not drafted.** Give Chat mode a read-only file arm, distinct from
  Agent mode's bash access — needs its own egress/identity story since it's a new arm.
- [ ] **C2 — decided yes, not drafted.** Route arm-detection (websearch/browser triggering)
  through a local intent classifier instead of keyword matching — Cycle 33 already showed the
  naive substring approach over-triggers.

*(A2, A8: resolved/decided, no cycle needed — not tracked here. C3: decided **not now**,
locked, not backlog.)*

## Blocked

- [ ] **Cycle 45.4 — agent provider policy.** Undrafted. Direct prerequisite for cockpit bugs
  #6/#7: Scout/Librarian/Monitor/arms aren't callable from the cockpit at all until this
  exists (quota-pool cloud allowlist for Scout/Librarian/router).

## Known bugs — confirmed live 2026-08-04, RE-CHECK BEFORE TRUSTING

Several sibling items from the same sweep have since shipped (markdown rendering → Cycle 55;
agent-mode fix → Cycle 51.2), so treat this sub-list as leads, not current fact, until
re-verified.

- [ ] `kage websearch status` reports `reachable: yes` even when SearXNG returns 0 results on
  every query.
- [ ] Browser arm: URLs containing `&` silently truncate.
- [ ] `arms.py` — `'reply'` is still a registered gmail arm-trigger keyword, collides with any
  prompt using the ordinary English word "reply."
- [ ] `kage ask --limit 0` — unhandled ChromaDB `TypeError`, raw traceback surfaces to the
  user instead of a clean error.

## Found 2026-08-12, unfixed and unnumbered

- [x] ~~**Agent mode is fully broken — `agentReceiptHtml is not defined`.**~~ **FIXED
  2026-08-12, commit `baa2081`** (no cycle doc — too small/clear-cut to warrant a pitch;
  the commit message is the record). Root cause: `agentReceiptHtml` (added Cycle 58) was
  declared inside the Chat IIFE, but its only caller, `agentSend()`, lives in the separate
  Agent IIFE — a different JS closure, out of scope. Every Agent-mode turn ran its bash
  command(s) fine, then threw on render, so the user never saw the answer. Fix: moved
  `receiptHtml` + `agentReceiptHtml` to the outer `<script>` scope, same place
  `renderMarkdown`/`escapeHtml` already live — reachable from every nested IIFE instead of
  just one. Live-confirmed broken, then live-confirmed fixed via a real cockpit Agent-mode
  call. Full suite 1437/1437 passed. **Known test blind spot, not fixed here:**
  `test_cockpit_receipt.py` passed throughout this bug's entire life — it extracts the
  function by regex and evals it in an isolated Node context, which proves the function's
  own logic but never its real reachability from its actual call site on the page.

## Found 2026-08-13, unfixed and unnumbered (cont'd)

- [ ] **Agent mode's final answer can misreport its own tool output — confirmed, not
  inferred.** Live run via `run_test_pipeline.py` (gemini-generated browser-arm probe):
  the real bash step printed `{"status": "ERROR", "message": "...expected str, bytes or
  os.PathLike object, not tuple"}` — a genuine Python `TypeError` from a bug in the
  generated script. Local's own final-answer text reported a *different* result:
  `{"status": "FAIL", "message": "Mismatch: Expected '/test_no_ampersand', Got 'null'"}` —
  plausible-sounding, same shape, but not what actually happened. Verified by diffing the
  logged raw step output against the logged final answer directly, not by inference.
  This means trusting Agent mode's chat-bubble summary alone (the only thing cockpit's UI
  currently shows — see the "agentReceiptHtml" fix and the render path in general) can
  give a **wrong** result even when execution itself worked correctly and produced an
  unambiguous real error. Not scoped yet — needs its own investigation into whether this
  is a `_AGENT_SYSTEM` prompt gap (no instruction to quote real tool output verbatim in
  the final answer) or a deeper local-model summarization-drift issue. Directly relevant
  to the already-logged "no progress visibility" item above — if the *summary* can't be
  trusted either, visibility into raw steps isn't optional polish, it's load-bearing.
- [ ] **`run_test_pipeline.py`-generated scripts can contain real bugs of their own** —
  expected in general (cloud-generated code isn't exempt from the usual review discipline)
  but worth naming the two concrete kinds seen so far so future runs can be read for them
  specifically: (1) a trailing-comma tuple typo (`x = f"..." ,` — classic Python mistake,
  silently changes an assignment's type); (2) a fabricated CLI invocation the model assumed
  existed (`kage open-browser`) rather than verifying against `kage --help` first, despite
  its own comment honestly flagging it as an unverified assumption. Neither is a pipeline
  bug — both are exactly what code review is for — but a generated script's own
  self-flagged "ASSUMPTION" comments are worth grep-ing for and checking before trusting a
  generated probe's result.

## Found 2026-08-13, unfixed and unnumbered

- [ ] **`/v1/agent` has no timeout anywhere — neither side.** Confirmed by reading both ends
  of the path, not assumed: `kage serve` never sets `.timeout` on `ThreadingHTTPServer` or
  its handler (Python default is `None` — holds a request open indefinitely), and
  `agentSend()`'s `fetch('/v1/agent', ...)` (`cockpit.html:2746`) has no `AbortController`/
  `signal` at all. A genuinely stuck task and a legitimately long-running one are
  indistinguishable to the cockpit — both just show "…running…" forever. Not a case of an
  existing ceiling being too low; there is no ceiling to tune.
  **Real timing data** (4 live runs via `engine.run_agent`, instrumented):
  | Run | Steps | Total | Per-step | What it did |
  |---|---|---|---|---|
  | Triage call alone | — | 2.9s | — | difficulty rating only |
  | Simple 1-step (`kage --help`, answer from it) | 1 | 6.6s | 6.6s | one cheap bash call |
  | Small local-only, needed retries | 6 | 14.8s | 2.5s | messy multi-attempt, no real subprocess calls inside |
  | Cloud-generated script w/ 5 real `kage ask` calls inside | 6 | 400s+ | 65s+ | each bash step's *own script* made real Ollama round-trips |
  **Finding:** the agent loop itself is cheap (~2-7s/step, Ollama reasoning between tool
  calls). Wall-clock blows up when the *script local writes and runs* makes its own real
  subprocess calls inside a single bash step — invisible to `agent_bash_timeout`'s
  120s-per-command ceiling until most of it is already consumed, and multiplied by local's
  common need for 2-3 self-corrected retries (see the scoping bug + timeout-pipeline pilots
  the same day).
  **Scope, two separate pieces:**
  1. Lower `max_steps` from 10 to ~6 for cockpit-unsupervised use — every real run so far,
     success or failure, resolved within 6 steps; no observed benefit from the extra 4.
  2. Add a real wall-clock ceiling that doesn't exist today — client-side `AbortController`
     + timer on `agentSend()`'s fetch, ~180-240s: generous enough for a legitimate
     multi-call script, tight enough to stop a genuine hang instead of running forever
     silently.
  **Not in scope here, flagged as the bigger unsolved piece:** progress visibility. Even a
  well-tuned timeout still means the full window elapses with nothing shown — streaming
  intermediate agent steps back to the cockpit as they happen is the real fix, and it's a
  UI change, not a config number. Deferred to next weekly quota reset alongside the
  cloud-provider fallback utility above (same session, same reason).

## Found 2026-08-12, unfixed and unnumbered (cont'd)

- [ ] **Shared cloud-provider fallback utility — extract from Scout, make it reusable.**
  Deferred to next weekly quota reset (Chirag's call, 2026-08-13 — cloud session tokens
  are low right now). Motivated by a live test-generation pilot: `_call_cloud`/
  `runtime.cloud.complete` (used by `cli.py`, `webapi.py`, and ad-hoc orchestration scripts)
  has zero fallback logic — a provider running out of quota mid-task just fails outright.
  Cycle 53 already built a real, working fallback-chain pattern, but it's inlined directly
  in `scout.py:637`–`676`'s `run()` function, coupled to Scout's own dispatch shape (ADK
  pipeline vs `shell-llm`), and retries on *any* `Exception`, not specifically quota
  exhaustion. Nothing else in the codebase can call into it.
  **Scope:** extract into a shared `cloud.py` function, e.g.
  `complete_with_fallback(chain: list[str], system: str, messages: list[dict], cfg: dict)`,
  that Scout (refactored to use it instead of its own loop), and any future dispatch path,
  all call into. Two real refinements over Scout's current version: (1) discriminate
  quota/rate-limit-shaped failures (HTTP 429, provider-specific quota error text) from
  other exceptions, rather than retrying blindly on anything; (2) checkpoint at the
  *task/prompt* level before the cloud call (matching Scout's existing pre-cloud
  checkpoint), not a token-level "resume mid-generation" — that's not achievable across
  different providers/tokenizers, and the framing should say so explicitly so nobody
  designs toward it later.
  **Real product code** (lives in shipped `src/kage/cloud.py`, reused by a real feature) —
  goes through the normal 7-step dev-workflow gate when picked up, not a probe/experiment.
  Not drafted as a cycle pitch yet.
  **Live evidence this is real, not hypothetical (2026-08-13):** running the same task
  through `run_test_pipeline.py` twice hit two different real failures on `openrouter-reason`
  in a row — once an empty target file after execution "completed" with no error, once a
  300-second hang ending in `CloudError: Provider 'openrouter-reason' request failed:
  'choices'`. Traced the second one: `cloud.py:131` catches `KeyError` (among others) and
  wraps it in a generic message, discarding the actual response body before raising —
  `'choices'` means the API returned something that wasn't a normal completion, but there's
  no way to tell from the error alone whether that was a 429, a quota-exhaustion message, or
  something else. **Additional scope item, found live:** log the raw response body (or at
  least its HTTP status) before raising `CloudError`, not just the exception repr — a
  future fallback utility can't discriminate quota-shaped failures per the refinement above
  if the information needed to discriminate is already thrown away one layer down.

- [ ] **Agent mode doesn't explore an ambiguous directory before giving up.** Corrected
  2026-08-12 (not a cross-turn history gap — Chirag's correction): `_AGENT_SYSTEM`
  (`engine.py:227`–`231`) already has the right discipline — "if `find` returns more than
  one file, STOP, list every candidate, and ask the user which one they meant" — but it's
  scoped only to test-file discovery under `tests/` via `find`. Live-reproduced: told
  `uv run python scripts/probes/` (a directory) plus "run the first one," within a SINGLE
  agent turn the model never ran `ls scripts/probes/` to discover the real candidates —
  it just asked the human for a filename with no list attached. Fix direction (per Chirag):
  generalize the same discipline to any directory/command, not just `tests/` — either list
  candidates and ask (matching the existing pattern), or resolve deterministically
  (lexicographically first, stating that's the interpretation used) and let the user correct
  it. Likely a `_AGENT_SYSTEM` prompt addition, not new code.
- [ ] **Agent mode needs provider selection — hardcoded to Ollama.** Confirmed:
  `run_agent(task, cfg, max_steps=10)` (`engine.py:279`–`294`) reads only `cfg["ollama_url"]`
  / `cfg["ollama_model"]`, no provider parameter at all — cockpit's Agent mode (the one with
  bash execution) cannot dispatch to `openrouter-reason`, `gemini`, or any of the ~18 other
  configured providers. Blocks the plan (Chirag's call, 2026-08-12) to move deep-dive
  black-box/white-box/gray-box testing work off the Claude Code session and into a separate
  cockpit session that can compare how well different cloud providers write tests. Not
  drafted — needs a design decision on how a provider gets selected per Agent-mode turn
  (composer dropdown? per-task flag in the task string?) before it's a pitch.
- [ ] **Composer has no arrow-key history recall.** Confirmed: zero `ArrowUp`/`ArrowDown`
  listeners anywhere in `cockpit.html` — the textarea only handles `Enter` (`cockpit.html`
  lines ~2678, ~2716, Chat and Agent send respectively). Terminal/Claude-Code-style behavior
  (up-arrow cycles backward through previously sent messages in the session, down-arrow
  forward) doesn't exist at all, not just imperfect. Straightforward to add: a per-session
  array of sent messages + a cursor, wired to both composer keydown handlers.

## Found 2026-08-11, unfixed and unnumbered

- [ ] **The nonexistent-cycle confabulation bug.** `_CHAT_SYSTEM_PROMPT`'s anti-fabrication
  clause covers calendar/email/personal data but not project/memory data — kage can confabulate
  a confident, detailed answer about a cycle that doesn't exist by lifting content from a real,
  different cycle doc. See `docs/awareness-brainstorm-2026-08-10.md`.
- [ ] **`renderMarkdown` language-tag fence bug.** `cockpit.html:1910` — fence detection is an
  exact string match (`line === '```'`), so any language-tagged opener (`` ```js ``,
  `` ```python ``, etc. — the normal form real LLM output uses) is never recognized. Worse than
  it looks: the real *closing* fence then gets misread as a fresh opener, silently swallowing
  all subsequent content into a spurious code block. Live on the answer-render path today. See
  [[project_renderMarkdown_langtag_fence_bug]].

## Longer-term / parked (not urgent)

- [ ] **Cycle 38 — codebase refactor Part B.** `cli.py` split, dead-code removal.
  `[proposed, not started]`.
- [ ] **Layer 6 procedural pattern mining.** Extend `learn.py` to catch docs-lagging-code
  gaps. No pitch, no enforcement mechanism chosen.
- [ ] Capability bootstrap, mobile arm, device layer, personal customization layer — all
  explicitly parked, later-stage, not near-term.

## Process backlog

- [ ] **The renumbering pass itself.** Turn the "Diagnosed, root-caused, unscoped" section
  above into properly-numbered pitch docs, one at a time as each gets drafted (per the
  doc-naming rule's "assigned at draft time" clause) — not speculatively in bulk.

---

*Cross-reference: `docs/cycle-51-cockpit-triage-part-two.md` (source of the A/B/C items),
`docs/awareness-brainstorm-2026-08-10.md` (source of the confabulation bug), memory's
`project_pending_test_probe_punchlist.md` (the 2026-08-04 sweep this file's "Known bugs"
section is drawn from).*

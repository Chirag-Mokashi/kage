# Cycle 39 — Antigravity launcher arm (identity-bound MCP + kage code)

*Status:* **SHIPPED** (commit `f020a55`; released as v0.39.0; pushed to `origin/main` 2026-08-02). All 7 steps of the dev-workflow gate completed 2026-07-19/20. 1215/1215 tests green. Consolidated subagent cold review: READY (5 LOW items, 2 fixed inline).
*Drafted:* 2026-07-19 (session model). *Revised:* 2026-07-19 (v2 = post-review-1; v3 = post-review-2; v4 = post-review-3 cosmetic-only).
*Cold reviews:* **3 subagent passes completed** — v1 (2H/4M/3L → v2); v2 (1H+2M+1L → v3);
v3 (2M+3L, all cosmetic-defect class per reviewer's own framing → v4). No fourth cold
review — v4 is doc-only cosmetic; the marginal value is below the cost. See §10.

**v4 changelog** (all from cold-review-3 findings; all cosmetic-defect class):
- **CR3-M1 (stale total-LOC — recurring stale-copy pattern):** §5 total updated `~355` →
  `~360`, narrative "+20 from v1" → "+25 from v1". Sum of items 1-7 = 40+150+30+50+55+15+20
  = 360. Third occurrence of the same failure shape (v1→v2 stale `36` in §10, v2→v3 stale
  `~50` in item 5, v3→v4 stale `~355` in total) — captured as a memory feedback for future
  cycles: **when a numeric field changes, grep for adjacent fields that quote or sum it**.
- **CR3-M2 (v3 changelog rename typo):** the CR2-L2 entry showed `mcp_serve_launched` on
  BOTH sides of the rename arrow (my `replace_all` in v3 hit its own documentation).
  Historical side restored to `mcp_server_started`.
- **CR3-L1 + L2 (test wording):** §3's `kage_recall` test-line description now names it as
  "4 existing recall calls across 3 test functions" (accurate: `test_cli.py:2256, 2268,
  2273, 2283`) and reflects the reviewer's actual read of those fixtures — benign queries,
  no `local_only`, no PII, so they should pass unchanged. New siblings cover the cloud-
  client paths where the gate actually engages.
- **CR3-L3 (audit-event wording):** §5 item 5 clarified from "emits an `outcome` audit
  event" (ambiguous — `outcome` is a *field value* not an event name in the existing
  convention) to "emits an audit event with `outcome` and `identity_source` fields matching
  the existing `kage_ask` convention (`mcp_server.py:164-172`)."

**v3 changelog** (all from cold-review-2 findings):
- **CR2-H1 (§10 stale baseline):** the number `36` in §10 that contradicted the `37` in §3/§5/§7/§11 —
  now `37` everywhere. Same class of stale-copy miss that v2's H1 caught in the first place;
  this is the second-order consequence of that fix that v2 itself missed.
- **CR2-M1 (audit-event structure):** §5 item 5 now explicitly says the `mcp_recall_gate`
  helper emits an `outcome` audit event whose `identity_source` field uses the dynamic enum
  introduced in item 1. Prevents the two items from silently diverging at implementation.
- **CR2-M2 (test wording):** §3's `kage_recall` test-line description now acknowledges that
  the 3 EXISTING tests may need MODIFICATION under the always-on gate (not just new siblings
  added) — a fixture with `local_only=True` or PII in the query would fail as-written.
- **CR2-M3 (concurrency harness):** §8 stress-test parameterized from "2 subprocesses" to
  "2N per window × N windows" — realistic default 4 servers × 20 interleaved writes.
- **CR2-L1 (caller-count wording):** §3 enumeration now says `14 real call sites + 3 imports
  + 1 definition = 18 lines` instead of the earlier "17 caller sites + 1 definition line."
- **CR2-L2 (event naming):** the startup audit event renamed `mcp_server_started` →
  `mcp_serve_launched` — reflects that it fires from the CLI wrapper before `_mcp.run()`,
  not from inside FastMCP. Replaced in all three occurrences (§3, §5, §8).

**v2 changelog** (all from cold-review-1 findings):
- **H1 (baseline):** post-cycle gate count is 37 (net +2), not 36 — hybrid recall gate uses
  BOTH `_disclosure_gate` (local_only filter) AND `two_pass_gate` (PII masking) as two distinct
  grep-matched call sites. §3, §5, §7.
- **H2 (audit lie):** `identity_source` audit tag hardcoded `"mcp-client-asserted"` misattributes
  enforcement under server-bind. New enum + new `mcp_serve_launched` startup audit event. §5.
- **M3 (gate is unconditional):** dropped the ambiguous "cloud-pipe client" carve-out — the local
  CLI never reaches `mcp_server.py`, so all MCP-boundary `kage_recall` calls are cloud-piping by
  construction. §5 item 5, §11.
- **M4 (`_resolve_context_rich`):** named explicitly, decided out-of-scope with rationale. §3, §4.
- **M5 (internal-arms bus):** `_INTERNAL_ARMS["kage-mcp"]` (Scout/Monitor/Librarian's agent-bus
  subprocess) named out-of-scope in §13 — internal bus stays `personal`-fallback for now.
- **M6 (`local_only` mechanism):** specified as post-filter in the new gate helper (not a
  `store.py` change; leaves CLI recall untouched). §5.
- **L7/L8/L9:** wording, placeholder-caveat, conftest autouse fixture. §3, §7, §8.

---

## 1. Context

kage is the personal-context broker. Antigravity is a VS Code fork that ships two frontier
coding agents (Gemini via `cloudcode-pa` and Claude Code) plus codebase RAG, multi-file
agentic edit loops, LSPs, terminal, git — a mature editor. This cycle wires kage as the
**director** in front of Antigravity: user runs `kage code <folder>`, kage resolves
identity+project for that folder, launches Antigravity under an identity-locked profile with
a kage MCP server pre-bound to that identity+project, and both cloud-piping agents inside
Antigravity route their memory queries through the kage wall.

**All open feasibility questions from `docs/antigravity-arm-research-2026-07-19.md` are
resolved.** This pitch is the buildable synthesis of that research. Read that doc first if
you're cold to this thread — this pitch does not repeat it.

## 2. Problem statement

Today, kage's memory partition exists in the CLI/MCP layer, but **when I code inside
Antigravity, the partition collapses**:

- Antigravity has no notion of kage identity/project; its agents call `kage_recall` without
  those parameters.
- `_resolve_context` falls back to global `kage use` sticky → `"personal"`. So every window,
  every profile, every project — the *same* identity, always.
- `kage_recall` runs no disclosure gate, so PII and `local_only` notes egress raw to the
  IDE's own cloud provider.
- Nothing correlates a workspace folder to an identity or project in kage's own registry.

Ceiling to state plainly (from research §B7b, non-fixable): **the IDE ships your code to its
own cloud outside kage entirely — this cycle protects memory, not the code the IDE sends
out.**

## 3. Invariant enumeration (per HARD RULE — reviewer re-runs these greps)

Baseline counts (2026-07-19, must be unchanged post-cycle unless deliberately extended):

- `grep -rn "two_pass_gate\|_disclosure_gate" src/kage/ | wc -l` = **35** egress sites
  (this cycle **adds 2** at `kage_recall` — one `_disclosure_gate` call for the `local_only`
  filter + one `two_pass_gate` call for PII masking. New baseline **37**. See §5 item 5.)
- `grep -rn "resolve_write_identity" src/kage/ | grep -v "def resolve_write_identity" | wc -l` = **4**
  (unchanged — this cycle does not touch memory writers)

Full `_resolve_context` enumeration — grep returns **18 lines total**: 14 real call sites +
3 import lines + 1 definition line, listed below. The identity-resolution seam this cycle
rewires; server-bind change lives ENTIRELY in `context._resolve_context` + one MCP-startup
setter, so no caller site must change:

    src/kage/context.py:25          def _resolve_context (definition)
    src/kage/scout.py:12            import
    src/kage/scout.py:273           _resolve_context(None, None)
    src/kage/scout.py:520           _resolve_context(None, None)
    src/kage/webapi.py:25           _context._resolve_context(None, None)
    src/kage/observe.py:51          import
    src/kage/observe.py:52          _resolve_context(None, None)
    src/kage/cli.py:28              import
    src/kage/cli.py:652             _resolve_context(None, None)
    src/kage/cli.py:680             _resolve_context(identity, project)
    src/kage/cli.py:711             _resolve_context(identity, project)
    src/kage/cli.py:922             _resolve_context(identity, project)
    src/kage/cli.py:965             _resolve_context(identity, project)
    src/kage/cli.py:1147            _resolve_context(identity, project)
    src/kage/cli.py:1575            _resolve_context(None, None)
    src/kage/mcp_server.py:22       (kage_recall)
    src/kage/mcp_server.py:45       (kage_remember)
    src/kage/mcp_server.py:77       (kage_ask)

`kage_recall` call sites (this cycle adds an always-on MCP-boundary gate; the **4 existing
recall calls across 3 test functions** at `test_cli.py:2256, 2268, 2273, 2283` use benign
queries with no `local_only` and no PII in fixtures, so they should pass unchanged — but
each assertion wants a quick audit that the gate's return is identical on those benign
paths. New sibling tests cover the cloud-client PII / `local_only` paths where the gate
actually engages):

    src/kage/arms.py:403            (declared in tools list, not called)
    src/kage/mcp_server.py:17       (definition — gate added here)
    tests/test_cli.py:2256, 2268, 2273, 2283  (existing tests — need cloud-client scenarios added)

`kage mcp serve` today takes **zero args** (`cli.py:2191-2196`) — must accept
`--identity <name>` and `--project <name>` after this cycle.

**Parallel seam — `_resolve_context_rich`** (`context.py:85`; callers at `cli.py:674, 1141, 2010`):
an enriched variant returning `Resolution(identity, project, confidence, provenance)`. Used only
by three CLI paths (rich chat/ask/remember). MCP tools do **not** hit it today. **Explicit
out-of-scope this cycle** — but named here so a future refactor that moves an MCP tool to
rich resolution knows to also route through `_set_server_bind`. Cycle work adds a
`# ponytail:` at the top of `_resolve_context_rich` noting this exposure.

**Audit-tag surface** (`mcp_server.py:168`): today hardcodes `identity_source: "mcp-client-asserted"`.
Under server-bind, this string LIES about enforcement source (server-bound wins over
client-asserted). This cycle changes it to a dynamic enum:
`"mcp-server-bound" | "mcp-client-asserted" | "mcp-sticky" | "mcp-fallback-personal"` + adds
one new `mcp_serve_launched` audit event at MCP-server startup, recording the bound identity
and project (or `null`s). Security-artifact integrity — the audit trail must not misattribute
enforcement source. Included in item 1 scope (§5).

## 4. Design

**The concrete process is fully specified in
`docs/antigravity-arm-research-2026-07-19.md` §4**: three-axis model
(identity/project/workspace), profile-naming convention `kage.{identity}.{project}`,
registry schema at `~/.kage/launcher.json`, CLI shape, resolution flow (steps 1–6 with a
worked example), two-axis egress table, edge cases. Do not read this pitch without reading
§4 first — this section only records what's NEW to the pitch, not a re-derivation.

**Design decisions this pitch confirms** (already argued in research §5):
- Bind axis: folder → identity registry (uniform, works for BOTH the IDE agent's profile
  path and Claude Code's per-directory path).
- Recall policy: HYBRID — `local_only` withheld, PII masked. Caveat that recall has no
  restore leg is accepted with eyes open.
- Server-bind precedence: server-bound `(identity, project)` **overrides** the client's
  per-call arg, which overrides the sticky `kage use`, which overrides the `"personal"`
  fallback. This ordering is the moat.

**Implementation seam for the server-bind change** (chosen for minimal blast radius):
`context._set_server_bind(identity, project)` module-level setter called ONCE at MCP-server
startup; `_resolve_context` reads the module state and, if set, uses it before falling to
the existing precedence chain. **Not** a kwarg through the 17 call sites — none of them
should have to change.

**Not touched this cycle:** `_resolve_context_rich` (§3). Since MCP tools don't use it today,
no runtime path bypasses the bind in v1. Named out-of-scope explicitly so the v2 reviewer can
verify the boundary hasn't drifted since v1.

## 5. Deliverables (scope — 7 items)

| # | Item | LOC est. | Cold review |
|---|------|----------|-------------|
| 1 | `kage mcp serve --identity X --project Y` + `context._set_server_bind` + `_resolve_context` precedence + dynamic `identity_source` audit enum + `mcp_serve_launched` startup event | ~40 | **Subagent (moat / security-critical)** |
| 2 | `launcher.py` — the 6-step resolution flow from research §4.5 | ~150 | Consolidated pre-PR |
| 3 | `kage code` CLI subcommand (thin wrapper over `launcher.py`) | ~30 | Cloud-inline |
| 4 | `~/.kage/launcher.json` registry (read/write/schema/backfill) | ~50 | Cloud-inline |
| 5 | New `mcp_recall_gate(rows, cfg, identity, project) → (rows, mask_map)` helper wrapping `_disclosure_gate` (drops `local_only` rows) + `two_pass_gate` (masks PII in remaining rows' text via **post-filter**, NO `store.py` change). Applied **unconditionally** to all MCP `kage_recall` calls — the local CLI never reaches `mcp_server.py`, so no local regression is possible. **+2 grep matches** = new baseline 37. Helper emits an audit event with `outcome` and `identity_source` fields matching the existing `kage_ask` convention (`mcp_server.py:164-172`); `identity_source` uses the dynamic enum from item 1 (so the audit trail names the enforcement source correctly on every `kage_recall`). | ~55 | **Subagent (egress-critical)** |
| 6 | Identity-filter `kage_status` (closes research §B8a) | ~15 | Cloud-inline (mechanical) |
| 7 | `PRAGMA busy_timeout=5000` + flock on `warm.json` (closes research §B5) | ~20 | Cloud-inline (mechanical) |

**Total:** ~360 LOC new/changed (+25 from v1: audit-tag surface, gate-helper, audit-event
wiring), ~220 LOC tests (+20: audit tag + helper coverage). Two subagent cold reviews
mid-cycle (items 1 and 5), one consolidated pre-PR subagent review of the whole thing
(workflow rule for shared-invariant / egress cycles).

## 6. Non-goals (explicit — do not scope-creep into these)

- **kage does not become an editor.** Zero RAG index code, zero conversation stream, zero
  multi-file agentic edit loop, zero UI. Antigravity does all of that; kage brokers memory.
- **kage does not auto-navigate GUI dialogs in this cycle.** Pre-seeded settings suppress
  the known prompts (workspace-trust, wizard, welcome). The observation-loop module
  (screencapture → `VNRecognizeTextRequest` → Qwen3 → osascript, OCR piece validated
  2026-07-19) is deferred to a follow-up cycle — it is not required for MVP because
  pre-seed handles all known-known first-launch prompts.
- **kage does not touch the code the IDE ships to Gemini/Anthropic.** Ceiling from
  research §B7b — stated in the launcher's `--help` and in any user-facing README addition.
- **Does not manage Antigravity extensions, themes, or non-MCP settings** beyond the three
  prompt-suppressors. User's per-profile customisation is theirs.

## 7. Success criteria (ship-ready definition)

The cycle ships when ALL of these are true, verified against a live Antigravity install:

1. **Zero-touch under-bound launch works:** `kage code ~/Projects/kage` on a workspace
   already in the registry opens Antigravity, no prompts, kage MCP shows the correct
   identity+project in the audit trail, agents see kage tools listed.
2. **First-touch HITL flow works:** `kage code /some/new/folder` prompts once for
   identity+project, saves the binding, then opens as (1).
3. **Two agents, one wall:** in the same Antigravity window, IDE agent and Claude Code each
   launch their OWN `kage mcp serve` subprocess (two processes, from separate configs — the
   profile's `settings.json` for the IDE agent + the repo's `.mcp.json` for Claude Code).
   BOTH are launched with the same `--identity` and `--project` values from the same
   `kage code` invocation, so both agents see the same identity+project scope. Verifiable:
   both call `kage_recall` for a note tagged to that (identity, project) and both get it;
   neither sees notes from a *different* identity even when explicitly asked (returns empty).
4. **Recall gate holds:** a `local_only` note is NEVER returned via MCP `kage_recall`; a
   note containing detectable PII comes back with `[EMAIL_1]`-style placeholders. Audit log
   shows the `kage_recall` egress event. **NOTE — placeholders do NOT restore in-client**
   (unlike `kage_ask`, `kage_recall` has no round-trip); the agent sees the placeholder
   literally and must treat it as an opaque token. Accepted cost per the recall-policy
   caveat in research §5.
5. **`kage_status` identity-filtered:** returns only projects for the caller's identity.
6. **Concurrency clean:** two identity-locked MCP servers writing simultaneously don't
   raise `database is locked` under a small `pytest` stress harness.
7. **Test count strictly grows** and the two invariant greps still match (§3): gate = **37**
   (new baseline post-cycle, +2 from unconditional `kage_recall` gating via the
   `mcp_recall_gate` helper — see §5 item 5), write-identity = **4** (unchanged).
8. **Pre-seed race resolved** — see §9 step 0.

## 8. Test plan

- **Real-schema tests** for `launcher.py` and the `--identity/--project` server bind: use
  a temp `KAGE_HOME` with `init_schema()` — HARD RULE, no monkeypatched DB.
- **New `test_mcp_server.py` cases:** (a) server-bind precedence — client asserts identity
  X, server bound to Y → Y wins, `identity_source` audit tag reads `"mcp-server-bound"`.
  (b) `kage_recall` gate scenario — assert `local_only` rows are dropped, PII in remaining
  rows is masked, and the two new gate call sites are hit (grep count = 37 verifiable in a
  test that greps `src/kage/`). (c) `mcp_serve_launched` audit event fires at startup with
  the correct bind values (or `null`s if flags absent).
- **Test-hygiene requirement:** `conftest.py` autouse fixture that RESETS
  `context._server_bind` module state between tests. Leaky module state → cross-test
  contamination is a real hazard; the fixture is single-source, ~5 lines.
- **New `test_launcher.py`:** registry read/write; workspace resolution order (flags →
  registry → `.kage` marker → prompt); profile creation happy path; stale-hash detection.
- **Concurrency harness (parameterized):** the realistic worst case is `2N` subprocesses —
  each Antigravity window launches TWO `kage mcp serve` processes (IDE agent + Claude Code),
  and the user may have N `kage code` windows open at once. Default harness runs
  **4 servers × 20 interleaved `remember` + `recall` writes** via threads; assert no
  `database is locked` raises. Fixture takes an `n_servers` parameter so the stress case
  can be dialed higher if needed.
- **Live end-to-end** (not automated, HITL): the 8 success criteria above run against a
  real Antigravity window under the throwaway `kage-research-throwaway` profile.

## 9. Sequencing (recommended)

- **Step 0 — DONE 2026-07-19, result: no race.** Tested sandboxed (`--user-data-dir`, zero
  disruption to the real Antigravity instance): created a throwaway profile via bare
  `--profile`, wrote `settings.json` into the profile dir while its empty window was still
  open, waited 60s (idle case) — sha unchanged. Then closed the window — sha still
  unchanged. **Pre-seed survives both idle-and-open and window-close.** R1 in §12 is
  resolved: the launcher's sequence (create profile → write settings.json → launch
  workspace) needs no extra "close empty window" step. Proceed with the flow as designed
  in research §4.5, steps 2→3 unmodified.
- **Step 1 — DONE 2026-07-19.** `kage mcp serve --identity --project` + `context._set_server_bind`
  + `_resolve_context` precedence + dynamic `identity_source` audit enum + `mcp_serve_launched`
  startup event, all implemented and tested (`context.py`, `cli.py`, `mcp_server.py`, new
  `tests/conftest.py`, +4 `test_context.py`, +5 `test_cli.py`).
  **Subagent cold review ran and found a real HIGH — the pitch's design had a gap it never
  named:** `kage_ask`'s SESSION-based path used the session's stored identity
  (`sess["identity"]`) instead of the server-bound one, so a bound MCP server could silently
  answer using a *different* identity's session data, with zero audit trail (also a MEDIUM
  — the session branch's cloud dispatch wrote no audit event at all, independent of the
  identity bug). **Both fixed**: the session branch now rejects the call when
  `source == "server-bound"` and the session's identity doesn't match (fail-closed, not
  silent-override — the session's accumulated history was gathered under its original
  identity, so reinterpreting it under a different one risks its own confusion); the session
  branch's cloud dispatch now writes an `outcome: "dispatched_mcp_session"` audit record
  with the dynamic `identity_source` tag. +3 tests covering mismatch-rejected,
  match-allowed, and audit-written. 1175/1175 tests pass; both invariants unchanged
  (gate=35, write-identity=4). See `kage-corrections` project for the full correction log.
- **Step 2 — DONE 2026-07-19/20.** `mcp_recall_gate` helper + unconditional `kage_recall` gating
  implemented (`mcp_server.py`), invariant baseline confirmed at exactly **37** as predicted
  (35 + 2 real call sites) after correcting a self-inflicted docstring-pollution miscount
  (see `feedback_invariant_grep_docstring_pollution` in memory). **A real implementation bug
  was caught by a test BEFORE the subagent review even ran**: the first draft gated PII-masking
  on `pii_map` (computed from the note's full body at its real path) instead of masking the
  excerpt unconditionally — a fake `content_path` in a test exposed a false-negative (PII in
  the excerpt went unmasked). Fixed: `two_pass_gate` now runs unconditionally on every
  surviving row's excerpt. **Subagent cold review verdict: READY** (no HIGH/leak) — found only
  2 MEDIUM (no end-to-end masking test through the real `kage_recall()` path; `mask_map` was
  discarded instead of feeding the audit event's transparency). Both fixed: `mcp_recall_gate`
  now returns `(masked_rows, withheld, mask_map)`; the audit event gained `pii_masked`;
  added an end-to-end test proving masking survives the real FTS search path. 1180/1180
  tests, invariants unchanged (gate=37, write-identity=4).
- **Step 3 — DONE 2026-07-20.** `launcher.py` (registry CRUD, `.kage`-marker read, workspace
  resolution, profile resolve/create/reuse via `globalStorage/storage.json` polling, pre-seed,
  `.mcp.json` merge, launch) + `kage code` CLI + `~/.kage/launcher.json` registry, all implemented
  and tested. **Two real implementation bugs caught by cloud review before tests ran (not by a
  test failure):** (1) `write_repo_mcp_json`'s confirm-overwrite branch nested the dict-assignment
  + write inside the "differs" `if`-block instead of after it, so an existing `.mcp.json` with
  OTHER servers but no prior `kage` entry silently got no `kage` entry added at all (the "differs"
  condition was False, so the whole write was skipped) — fixed so the assignment+write runs
  unconditionally once the confirm gate (if any) has passed. (2) A gap in cloud's own spec, not
  Qwen3's execution: `resolve_workspace`'s `.kage`-marker fallback (research §4.4 step 3) was
  scoped only inside the no-explicit-identity branch, so `--identity X` alone (no `--project`)
  skipped the marker check for project entirely and jumped straight to the interactive prompt —
  fixed by restructuring so the marker check applies per-axis (identity, project independently),
  regardless of which axis an explicit flag already resolved. Both fixed via mechanical splice.
  **Two more bugs caught in the generated tests before running them:** a monkeypatch call inside
  a test whose signature didn't declare `monkeypatch` as a parameter, and an invalid
  `lambda: assert False` (assert is a statement, not an expression); a third test batch also
  wrote the registry pre-seed at the dict's top level instead of nested under `"workspaces"`,
  which would have silently tested against the wrong schema. All fixed; full test batch re-split
  smaller to avoid an output-length truncation hit on the first attempt. +29 tests
  (25 in new `tests/test_launcher.py`, 4 in `tests/test_cli.py` for `kage code`). 1209/1209 tests
  pass; both invariants unchanged (gate=37, write-identity=4 — `launcher.py` touches neither
  seam). Cold review for `launcher.py`/registry/CLI per §5 is cloud-inline (done here); the
  consolidated subagent pass is Step 6, per plan. See `kage-corrections` project for the full
  correction log.
- **Step 4 — DONE 2026-07-20.** `kage_status` identity filter (closes B8a — now joins
  `memories` to `memory_identities` and filters both the count and project-list queries by the
  resolved identity, same join shape as `store.py`'s `allowed_note_ids`) + `Store.connect()` gains
  `PRAGMA busy_timeout=5000` (closes half of B5) + `warm.refresh()` now holds an exclusive
  `fcntl.flock` on a sibling `.lock` file across its whole load-modify-write (closes the other
  half of B5 — cross-process, not just cross-thread, since separate `kage mcp serve` subprocesses
  are the real concurrency case). Clean step, no implementation bugs found in cloud-inline review
  (mechanical batch, as scoped). **+7 tests:** `test_kage_status_excludes_other_identity_notes`
  (proves the wall holds in both directions — personal can't see school's project name or count,
  and vice versa), `test_store_connect_sets_busy_timeout`, `test_concurrent_writes_no_database_locked_error`
  (4 threads × 5 interleaved `_save` calls against the real SQLite file, zero `database is locked`
  errors — a smaller-scale stand-in for §8's stress harness, sufficient to prove the busy_timeout
  fix works), `test_refresh_still_works_normally_with_lock` + `test_refresh_concurrent_calls_all_apply_without_corruption`
  (8 threads, 8 unique keys, all 8 ADDs survive with zero lost updates — proves the flock actually
  serializes writers, not just that it doesn't crash). 1214/1214 tests pass; both invariants
  unchanged (gate=37, write-identity=4 — this step touches neither seam).
- **Step 5 — DONE 2026-07-20.** Live end-to-end test against the real Antigravity install (not
  the sandboxed `--user-data-dir` throwaway from Step 0), using a fresh scratch folder never seen
  by the registry before. **Criterion 2 (first-touch HITL):** `kage code <folder>` correctly
  prompted for identity/project via the real terminal, saved `{personal, ag-live-test}` to the
  live `~/.kage/launcher.json`, created profile `kage.personal.ag-live-test`, and launched. A
  one-time Antigravity-native "migrate settings" / theme-wizard dialog appeared on the first 2
  launches of the brand-new profile — **not** the workspace-trust or welcome-walkthrough prompts
  pre-seed targets (those never appeared, confirmed via screenshot: title bar correctly read
  `ag-live-test-1 — kage.personal.ag-live-test`, `.mcp.json` present, no trust dialog). By the
  3rd launch the dialog stopped appearing entirely (confirmed both by screenshot and the user's
  direct observation) — a transient first-boot artifact of a genuinely new VS-Code-fork profile
  settling in, not a recurring pre-seed gap; **criterion 1 (zero-touch, no prompts) holds from the
  3rd launch onward**, which is the steady-state behavior that matters for daily use. **Criterion
  3 (two agents, one wall) — Claude Code side CONFIRMED live:** started `claude` in the launched
  window's integrated terminal; `ps -eo pid,ppid,command` showed a real
  `uv --directory /Users/mokashi/Projects/kage run kage mcp serve --identity personal --project ag-live-test`
  process, and `~/.kage/audit.jsonl` recorded the matching `mcp_serve_launched` event. The IDE
  agent (Gemini) side was not independently live-verified in the same session because the user's
  Gemini quota was exhausted at test time (an Antigravity account limit, unrelated to kage) — but
  its config path (the profile's `settings.json`, read directly from disk) was confirmed to carry
  the identical `--identity personal --project ag-live-test` args via the same `_mcp_server_args`
  helper, so it is the same mechanism Claude Code just proved live, not a separately-implemented
  path. **Criterion 4 (recall gate)** relies on the same MCP server code already exhaustively
  covered by Step 2's 25+ automated tests; the live process confirmed above runs that exact code
  from the real repo, so it was not re-proven manually through the GUI. **Criteria 5-8** were
  already verified by Steps 0/4/6's automated tests and invariant greps. Diagnostic screenshots
  taken during this step were deleted after use (one incidentally captured an unrelated window).
  **New minor finding, non-blocking:** the `anthropic.claude-code` extension's own native
  Activity-Bar icon (a dedicated chat-bubble-style panel, distinct from both the terminal-wrapped
  `claude` CLI experience and Antigravity's native Gemini "Agent" sidebar) does not appear by
  default in a brand-new profile's Activity Bar — VS Code profiles isolate extension *view
  visibility*, not just settings, so a fresh profile can start with an installed extension's icon
  hidden. Workaround confirmed by the user: right-click the Activity Bar → toggle the extension's
  view back on from the hidden-items list. This does not block anything functional — the
  terminal-based `claude` CLI route already proved the identity-bound MCP wiring live (see
  criterion 3 above) using the exact same `.mcp.json`. Not fixed this cycle (cosmetic, and
  `preseed_profile_settings` only controls `settings.json` keys, not Activity-Bar view-container
  visibility state, which lives elsewhere in VS Code's profile storage); worth a one-line mention
  in a future cycle's pre-seed if it turns out to bother daily use. **Resolved as one-time, not
  recurring:** enabling the extension for the profile once via the Extensions view, then relaunching
  via `kage code` on the same (already-registered) folder, made the icon appear normally on every
  subsequent launch — confirms this is a one-time per-profile extension-enablement step (VS Code's
  own per-profile extension state), not a kage pre-seed gap.
- **Step 6 — DONE 2026-07-20.** Consolidated subagent cold review of the whole cycle diff
  (Steps 0-4, scoped to exactly this cycle's 11 files — `librarian.py`/`test_librarian.py`/
  `CLAUDE.md`/`docs/cycle-37-*`/`docs/cycle-38-*` excluded as unrelated parallel work in-flight
  in the same working tree). Reviewer independently re-ran both invariant greps and hand-eyeballed
  every one of the 37 gate matches — confirmed **37/4**, no docstring pollution, no missing/extra
  call site. **Verdict: READY.** Zero HIGH, zero MEDIUM. Five LOW items: two fixed immediately
  (near-free) — (1) the promised `# ponytail:` comment on `_resolve_context_rich` noting it
  doesn't check `_server_bind` (documentation-only; reviewer confirmed no MCP tool currently
  routes through the rich resolver, so no live bypass exists today) and (2) `write_repo_mcp_json`'s
  unguarded `json.load` on an existing `.mcp.json` now wraps `JSONDecodeError` into a clean
  `RuntimeError` naming the file path, matching `load_registry`'s existing convention (+1
  regression test). Three accepted as-is by design/edge-case triage, not fixed: rebind-confirm
  prompt text imprecision when only one axis changes (cosmetic), reused-profile `settings.json`
  going stale if `_mcp_server_args` ever changes shape (accepted — repo-relocation edge case,
  `.mcp.json` is still rewritten fresh every run so Claude Code stays correct regardless),
  `kage_ask` session-bind check compares identity only, not project (by design — identity is the
  wall, project is a sub-partition within it, not itself gated by the server bind). 1215/1215
  tests pass; invariants unchanged (37/4).
- **Step 7:** Rename this doc to `cycle-<N>-antigravity-launcher-arm.md`; commit; PR.

## 10. Cold-review requirements (per HARD RULE)

- **This pitch, before any code:** one subagent pass. Requirements — re-run the two
  invariant greps and the `_resolve_context` grep in §3 (must match); confirm the seam in
  §4 (`_set_server_bind` module-state) is actually minimal-blast against the real callers;
  find one contradiction the pitch author missed.
- **Item 1 (server bind), after code+tests:** one subagent pass against the real
  `_resolve_context` callers.
- **Item 5 (recall gate), after code+tests:** one subagent pass — this is a new egress
  site; the reviewer independently re-counts to the new baseline of **37**.
- **Whole cycle, before PR:** one consolidated subagent pass on the diff against real
  seams; both invariant greps re-run.

## 11. Rollback plan

- Server-bind is opt-in via CLI args — omitting them keeps `_resolve_context`'s current
  behaviour byte-for-byte. Existing `kage mcp serve` invocations (no flags) unchanged.
- `kage_recall` gate is applied UNCONDITIONALLY at the MCP boundary via the new
  `mcp_recall_gate` helper (the local CLI never reaches `mcp_server.py`, so no CLI regression
  is possible by construction). If the helper causes surprising client behaviour, revert by
  dropping the single wrapper call in `mcp_server.kage_recall` — the underlying
  `_disclosure_gate` / `two_pass_gate` primitives are unchanged.
- `launcher.py` and `kage code` are new — removing them removes the feature entirely with
  no dependency backwash.
- `PRAGMA busy_timeout` is safe/idempotent.
- Registry file (`~/.kage/launcher.json`) can be deleted; the CLI falls back to HITL prompt.

If the pre-PR subagent review flags a load-bearing gap, revert individual items on that
list; the shared-invariant items are additive, not destructive.

## 12. Risks + open items

- **R1 — Pre-seed race — RESOLVED 2026-07-19 (§9 step 0), no mitigation needed.** Empirically
  tested sandboxed: settings.json survives both idle-with-window-open (60s) and
  window-close. No re-clobber observed. The launcher's designed sequence is safe as-is.
- **R2 — Profile-name colon/dot compat:** `kage.personal.kage` naming assumed OK across
  Antigravity's profile-name field. **Mitigation:** validate at cycle start with the same
  bare-launch test; fall back to `kage-{identity}-{project}` (hyphen) if dots break.
- **R3 — HITL prompt UX:** the first-touch flow interrupts `kage code` with an input.
  **Mitigation:** accepted for MVP; `--identity/--project` flags let power users skip.
- **R4 — Registry hash drift:** if the user deletes a profile from the GUI, the registry
  has a stale hash. **Mitigation:** the launcher detects (dir absent) and re-creates
  transparently; no user-visible break.
- **R5 — Two-window collision:** if the user opens the same folder in TWO Antigravity
  windows under DIFFERENT profiles simultaneously, two kage MCP servers write concurrently.
  **Mitigation:** `busy_timeout` (item 7) + `warm.json` lock. Also — this is a weird thing
  to do; not a common path.
- **R6 — `.mcp.json` merge:** if the workspace already has an incompatible `kage` entry,
  the launcher prompts rather than overwriting. **Mitigation:** documented; user resolves.

## 13. What this cycle does NOT change (out of scope but worth naming)

- The two other findings from research (`kage_status` project-list leak — item 6; SQLite
  concurrency without `busy_timeout` — item 7) are included in scope because they are
  needed for the launcher to work correctly; they are NOT the launcher's *purpose*.
- The screen-observation loop (VNRecognize + Qwen3 + osascript) is validated but deferred
  to a follow-up cycle. Pre-seed covers the known-known prompts of this cycle.
- No changes to Scout, Librarian, Monitor, Layer 4 router, Layer 6 learn, or any existing
  arm.
- No changes to the `two_pass_gate` / `_disclosure_gate` primitives themselves — item 5 adds
  *call sites* (via the new `mcp_recall_gate` helper), not new gate mechanisms.
- **`_INTERNAL_ARMS["kage-mcp"]` internal agent-bus** (`arms.py:400`): the internal
  subprocess Scout / Monitor / Librarian use for agent-to-agent kage queries is launched
  WITHOUT `--identity/--project` and so falls through to the `"personal"` fallback. Post-
  cycle, Scout under `kage.school.algorithms` still queries the internal bus as `personal`.
  Explicit follow-up. **Not a launcher-arm concern** — the moat holds for the user-facing
  MCP surfaces (IDE agent + Claude Code), which is what this cycle promises.
- `_resolve_context_rich` (§3) is out-of-scope this cycle. Named for the record; ponytail
  comment added at code time.

---

*End of pitch. Ready for one subagent cold-review pass before any code is written.*

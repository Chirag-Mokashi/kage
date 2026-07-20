# Cycle 38 — Codebase refactor (Part B: simplification/dedup/cli.py split)

*Status: PITCH — **NOT started**, `[proposed, not started]`. Part A (correctness/fail-loud) shipped separately as [Cycle 37](cycle-37-fail-loud-cleanup.md); this doc covers Part B only.*
*Cycle number: **38**, assigned at draft time (doc-naming HARD RULE reversed 2026-07-20 — numbers are now assigned when a pitch is drafted, not deferred to execution). This doc was briefly `docs/codebase-cleanup-pitch.md` under the old rule; renamed the same day the rule flipped.*
*Discipline: 7-step dev-workflow gate. Local (Qwen3) writes all code/tests; cloud reviews. Ponytail restrictions lifted post-Kaggle → complete fixes, not deferrals.*
*Provenance: whole-codebase pass (37 modules, 10.8k LOC) for excess/dead/duplicated code, using the ponytail lens fresh — not keyed to existing `ponytail:` comments.*

> ### v2 changelog — independent cold review (2026-07-19), 2 BLOCKERS found
> The reviewer re-derived every enumeration from source. **B3 (dead code) and B6 (coupling, 5 importers / 26 symbols) verified EXACT and unchanged.** The failures were concentrated in §B7's mechanism:
>
> - **BLOCKER 1 — the shim mechanism does NOT preserve patch points once the *caller* moves.** v1's central claim ("leave a thin shim, `monkeypatch.setattr(cli, "_x", fake)` keeps working") holds only while the caller stays inside `cli.py`. When `_search` moves to `retrieval.py`, `retrieval._search` resolves *retrieval's* `_embed`, so the **82 patches on `cli._embed` silently stop reaching it**. Same shape for `_search_fts` (11), `_search_vec` (7), `_allowed_note_ids` (16) — all move *with* `_search` in one step, neutralising ~34 more. Keeping them live would require the moved module to call back through `cli` = **circular import** (reviewer verified the natural direction is clean: retrieval/notes/store/config/http/gate/cloud/privacy/identity import **zero** cli symbols). So v1 faced an unacknowledged forced choice: accept circularity, or migrate hundreds of test patches — contradicting its own "pure move, no behaviour change, suite green after every step." **→ §B7.2 rewritten: test-patch migration is now a first-class, budgeted part of every step, preferring the existing `runtime.*` seams.**
> - **BLOCKER 2 — the surface-guard test gave false confidence.** It asserted a symbol *exists* as a `cli` attribute; a shim always satisfies that while being an ineffective patch point, so the guard would stay green through every break in Blocker 1. **→ §B7.3 rewritten: it must assert *effectiveness* (patch the shim, assert a downstream caller observes the fake), not existence.**
> - **SHOULD-FIX — `paths.py` was a ponytail violation.** `runtime.config.home` **already exists** as the seam and `notes.py`/`privacy.py`/`identity.py` already use it; a new `paths.py` would be a 6th path authority, and re-exported constants create two independent bindings (patching `cli.KAGE_HOME` would not move `paths.KAGE_HOME`). **→ Step 1 now routes through the existing seam; `paths.py` dropped.**
> - **SHOULD-FIX — risk mis-ranked.** `_save` (119 patches) is a leaf-ish writer; **Step 6 (`_search` cluster) is the real highest risk** — 5 interdependent functions, ~34 intra-cluster + 82 `_embed` patches, *and* an import-time-bound external consumer (`scout`). **→ Step 6 split further and re-ranked HIGHEST.**
> - **SHOULD-FIX — B1a is NOT unblocked by Phase 1** (v1 overstated it). Phase 1 removes the `_cli.X` awkwardness but none of the *semantic* divergences that actually block unification. **→ §B7.7 corrected; §B1a rescoped (below).**
> - **B1a rescoped — `engine.answer_once` is the WEAKEST copy, not the canonical one.** Converging `cli.ask` onto it as-is would **regress Cycle 29.1's num-ctx protection** (engine has no `budget.trim_notes_to_budget`), silently relabel egress provenance (gate `source` differs: `"ask"`/`"mcp"`/`"chat"`), change the masking shape (engine gates once over a folded bar; `cli.ask` gates 4 inputs through a shared map), and swap the stricter notes-only system prompt for `_CHAT_SYSTEM_PROMPT`. These are **legitimate divergences, not drift.** → Target is now *extract a shared core*, NOT force callers through `answer_once`.
> - **Count corrections:** audit-ts **39** (not 51, overcounted); ADK-runner **6** `InMemoryRunner` sites (not 4 — monitor has 3); `cli.X` in tests **842**; `monkeypatch.setattr(cli,` **575**; helpers **41** (59 commands + 41 = 100 defs). B2a (11), B2d (4), B2e (4) confirmed exact.
> - **NIT — B2b's fix would change audit-record shape.** Several sites stamp `ts` *before* the operation (e.g. `arms._call_arm_shell` stamps before spawning, audits after); self-stamping moves those timestamps past the operation's duration — a behaviour change in a security-relevant log. → `_write_audit` self-stamps only where the caller doesn't pass an explicit `ts`.
> - **NIT (historical)** — Part A Fix 2 and B1b/B7 both touch `librarian.write_note`; Part A landed first (Cycle 37) and B1b/B7's decomposition plan must account for the chunking rewrite Fix 2 already made.

---

# PART B — Refactor / simplification (whole-codebase ponytail audit, 2026-07-19)

*Fresh pass over all 37 modules (10,769 LOC), not keyed to existing `ponytail:` comments — hunting excess, dead, and duplicated code through the lazy-senior-dev lens ("the best code is the code never written; deletion over addition"). Every line-count/anchor below reflects the pre-Part-B tree and MUST be re-derived before execution (line numbers will have moved; the cold review re-runs the greps).*

## B0. The one intersection with (now-shipped) Cycle 37

`ruff` flags **21 SIM105 "suppressible-exception"** sites — `try/except: pass` that it wants collapsed into `contextlib.suppress()`. **Several of these were the exact silent-swallow sites Cycle 37 made LOUD** (e.g. `monitor.py:793`, now fixed). The linter's suggestion is the *opposite direction* from Cycle 37's principle. **Rule: never blanket-apply SIM105** — apply it only to sites Cycle 37's audit confirmed are genuinely ignorable, not to any remaining `except: pass` without re-checking whether it's actually silent-failure debt.

## B1. Structural (high value, larger effort)

**B1a — The ask-pipeline is implemented THREE times (headline, security-relevant).** `cli.ask` (186 lines) and `mcp_server.kage_ask` (235 lines) each inline the full *retrieve → disclosure-gate → arms → dispatch → restore* flow; **neither calls `engine.answer_once`**. Cycle 32 extracted `engine.answer_once`/`answer_stream` but wired it only to the new `serve.py` endpoint, leaving the two older paths as parallel copies. Three copies of the egress/gate flow = three places to keep in sync — this is precisely the failure mode that produced the **Cycle 33.1 gap** ("anti-fabrication clause wired for chat only, not ask/mcp") and the mask-transport gap. **Fix: converge `cli.ask` and `mcp_server.kage_ask` onto `engine.answer_once` (extend it to cover the arm + `--auto` routing branches they need).** Biggest single win — deletes ~200+ duplicated lines AND removes a standing class of gate-drift bugs. *Files: cli.py, mcp_server.py, engine.py.*

**B1b — God-functions to decompose.** Longest bodies: `mcp_server.kage_ask` (235), `cli.doctor` (219), `librarian.write_note` (207 — now includes the Cycle 37 Fix 2 chunking rewrite), `cli.ask` (186), `cli.chat` (186), `cli.learn` (132), `librarian.distill_and_judge` (115), `cli.status` (107), `cli._save` (99). B1a shrinks `ask`/`kage_ask`/`chat` directly. `doctor` (219) is a flat sequence of independent checks → extract one helper per check group.

**B1c — `cli.py` god-module (3048 LOC, 59 Typer commands + 43 helpers).** **DECIDED: split it, incrementally** (Chirag, 2026-07-19 — future-proofing: a 3k god-module only grows toward 10k and unreadability). This is no longer "optional/lowest priority." **Full step-by-step plan: see §B7.**

## B2. Duplication (mechanical DRY wins, clear + safe)

| # | Pattern | Sites | Fix | Files |
|---|---|---|---|---|
| B2a | Provider-config merge `{**DEFAULT_PROVIDERS.get(x,{}), **cfg["providers"].get(x,{})}` | **~11** (cli ×5, scout ×2, monitor, librarian, mcp_server, cloud) | `cloud.resolve_provider(name, cfg) -> dict` | mixed |
| B2b | Audit-timestamp boilerplate `_dt...isoformat(timespec="seconds")` at every audit call | **39** *(v2: was 51, overcounted)* | `_write_audit` self-stamps `ts` **only when the caller doesn't pass one** — several sites deliberately stamp *before* the operation (e.g. `arms._call_arm_shell` stamps pre-spawn, audits post), and blind self-stamping would shift those past the operation's duration = a behaviour change in a security-relevant log | mixed (cli 10, librarian 10, scout 9…) |
| B2c | ADK runner dance (create_session → run → get_session → read state) | **6** *(v2: was 4, undercounted)* — monitor ×3 (629/664/770), scout ×2 (478/537), librarian ×1 (941) | `run_adk_agent(agent, text, output_key) -> str` helper | monitor/librarian/scout |
| B2d | Inline `len(x) // 4` token estimate (canonical `budget.estimate_tokens` already exists!) | 4+ (cli ×1, mcp_server, session ×2) + char-proxy comments in scout/librarian | call `budget.estimate_tokens` | mixed |
| B2e | Ollama `/api/generate` url + `{model,prompt,stream,think,options:num_ctx}` payload | **4** (cli ×2, mcp_server, guard) | `local_generate(prompt, cfg, **opts) -> str` helper (also unifies num_ctx handling) | mixed |

B2a and B2b are the highest-leverage: ~11 and ~39 sites of pure boilerplate. Note the helpers span many files, which is the main reason to do the whole thing as **one coordinated pass**, not piecemeal.

## B3. Dead code (delete)

- **`librarian._bootstrap_catalog`** (librarian.py:88) — defined, **never called** anywhere in src or tests. Delete.
- **`observe._get_browser_url`** (observe.py:113) — dead stub returning `None`, **never called**. Delete, or wire it if the browser-URL-in-observe feature is actually wanted.
- **DORMANT Google OAuth + SSE arm transport** — `arms._get_google_token` + the SSE path (arms.py:33-64) + `cli.arm_auth` command (cli.py:998-~1040), ~50+ lines kept "importable but inert." It flips live only if `google_oauth.refresh_token` exists. **DECIDED 2026-07-19 (Chirag): KEEP dormant — do not delete.** Out of scope; the SSE transport is the seam a future real Google/remote-MCP arm would use.

## B4. Lint hygiene (ruff — cheap, mostly auto-fixable)

`uvx ruff check src/kage/` → 814 findings (pre-Cycle-37 count; re-run after Cycle 37's diff). Actionable, non-noise:
- **~41 safe auto-fixes** (`ruff check --fix`): 5 unused imports (incl. `observe.py` `os`,`timezone`; `librarian.py` `OllamaUnavailable`), 7 multi-import-per-line, 10 `datetime.timezone.utc`→`datetime.UTC`, 4 empty f-strings, redundant open-modes, quoted annotations.
- **6 RUF059 unused-unpacked-vars** + a few F841 — real dead assignments, review individually.
- **719 E501 line-too-long** — do NOT hand-fix; this is a *formatter adoption* decision → add `ruff format` + a line-length setting to `pyproject.toml` (pre-commit already on the SDLC wishlist). One-time, mechanical, separate from this pitch.
- **6 RUF001/003 ambiguous-unicode** — mostly kage's intentional box-drawing/emoji markers; likely `# noqa` or ignore-rule, not fixes.

## B5. Sequencing + scope call

- **Recommended order:** B4 auto-fixes + B3 deletions (cheap, low-risk, shrinks the surface) → B2 dedupe (helpers) → B1a pipeline unification (highest value, needs care + a security cold-review since it touches all egress/gate paths) → B1b/B1c decomposition (optional, last).
- **B1a specifically needs its own security cold-review** (subagent, egress-golden-test coverage) — collapsing three gate copies into one is exactly the kind of change that can silently drop a gate step if done carelessly. This is the one Part-B item with real risk, not just churn.

## B6. Cycle 35/36 coupling audit — "will the fresh code break when we change the base?" (2026-07-19)

Chirag's concern, checked directly: does 35/36's new code depend on the base (cli internals, ask-pipeline) in ways Part B's refactors would break? **Answer: real coupling exists, but it is finite, now fully enumerated, and 35/36 did NOT make it worse.**

**The cli.py public surface (what a split/unify MUST preserve).** cli.py is a *de-facto shared library*, not just a CLI entrypoint — **5 modules import its internals:**
```
engine.py, mcp_server.py, serve.py   → import cli as _cli   (use ~25 _cli.X symbols)
scout.py                             → from kage.cli import _search, _disclosure_gate
webapi.py (Cycle 36, NEW)            → from kage.cli import _connect, _reindex_run,
                                          KAGE_HOME, MEMORY_DIR, INDEX_DIR, DB_PATH, CONFIG_PATH
```
The 25 `_cli.X` symbols in use: `CloudError, DEFAULT_PROVIDERS, KAGE_HOME, OllamaUnavailable, _CHAT_SYSTEM_PROMPT, _answer, _call_arm, _call_cloud, _condense_query, _config, _connect, _detect_arms, _disclosure_gate, _gate_conversation, _ollama_chat_payload, _post_json, _read_body, _read_section, _resolve_chat_destination, _resolve_context, _save, _search, _session_append, _session_load, _session_turns, _write_audit`.

**The specific breakage risks our refactors create (now mapped, not surprises):**
- **B1c (cli split):** if it moves `_connect` / `_reindex_run` / the 5 path constants, **webapi.py breaks**; if it moves `_search` / `_disclosure_gate`, **scout.py breaks**. Mitigation = the Cycle-12 re-export-shim precedent, but now against this *exact* preserved list, plus updating the 5 importers in lockstep.
- **B1a (ask-pipeline unify):** engine/mcp_server/serve reach back into `_cli.X` for the pipeline pieces — unification is actually *easier* once the substrate is extracted (engine imports the substrate directly instead of borrowing from cli).

**Good news — 35/36 did NOT worsen the debt (verified):**
- `webapi.py` is a genuine **dashboard** (get_status/doctor/queue/audit/…): **0** `two_pass_gate`/`_disclosure_gate`/`answer_once`/`DEFAULT_PROVIDERS` — it is NOT a 4th ask-pipeline or gate copy. The ask-pipeline is still exactly **3** copies.
- Cycle 35 **already used the extraction pattern** we're planning: it split `reindex` → `_reindex_force`/`_reindex_pending`/`_reindex_run`, and webapi consumes the extracted `_reindex_run`. Precedent that the pattern works in this codebase, today.
- Only new duplication: **2** audit-ts instances in webapi (fold into B2b). No new provider-merge, no new gate copy.
- `CloudError` / `OllamaUnavailable` / `DEFAULT_PROVIDERS` are **already** re-exported into cli from `cloud.py`/`embed.py` — not cli-owned, so moving them is free.

**The reframe this forces on B1c (the split plan).** The split is NOT primarily "move commands into files." cli.py's real problem is that it *owns shared substrate 5 modules depend on*. Safe order:
- **Phase 1 — extract substrate to proper homes, cli re-exports for back-compat, update the 5 importers:** path constants → `runtime.config` seam (NOT a new `paths.py`, see v2 changelog); `_connect` → `store.py`; `_post_json` → `http.py` (exists); `_write_audit` → `privacy.py` (exists); `_search`/`_disclosure_gate` → `retrieval.py`/`gate.py` (exist); `_call_cloud` → `cloud.py` (exists); note-IO `_read_body`/`_read_section` → `notes.py` (exists). Each extraction is small + independently testable; re-export keeps `cli.X` and the 5 importers green during transition.
- **Phase 2 — move the command handlers** into `cli/commands/<group>.py` (they no longer drag the substrate with them). Lower risk once Phase 1 is done.
- **This also unblocks B1a**: after Phase 1, engine/mcp_server can import the substrate directly, so unifying the three ask paths stops meaning "reach into cli."

**Net answer to the concern:** nothing in 35/36 is a landmine — but the refactor sequence must be *substrate-first, commands-second, re-exports as the safety net*, driven by the enumerated surface above (cold review re-runs the grep). The full step-by-step B1c plan (the cli.py deep-dive) builds on exactly this map.

## B7. The `cli.py` incremental split — full plan (deep-dive 2026-07-19)

*Chirag's brief: "incrementally split it so we don't make any mistakes. It's okay if you take longer, but everything should be built correctly and tested." This plan is built to that bar: substrate-first, one movement per commit, full suite green after every step, revertable.*

### B7.1 What's actually in cli.py (measured, not assumed)

- **3048 LOC** = **59 Typer commands** + **43 module-level helpers**.
- Commands by sub-app: **root 18** (init, use, where, remember, import, reindex, list, recall, ask, forget, status, doctor, migrate, chat, serve, learn) · **monitor 11** · **librarian 7** · **identity 6** · **scout 4** · **calendar 4** · **allow 3** · **sensitive 3** · **websearch 3** · **arm 1** · **mcp 1** · **privacy 1**.
- Helpers split into two very different groups:
  - **Already thin shims (Cycle 12 legacy)** — e.g. `_call_arm`, `_detect_arms`, `_check_arm_health`, `_session_*`, `_condense_query`, `_new_id`, `_write_audit`, `_disclosure_gate`, `_gate_conversation`, `_embed`, `_get_chroma`, `_rerank`. These already delegate to extracted modules; **nothing to do**.
  - **Real implementations still owned by cli.py** — `_save` (99 lines), `_reindex_force` (87), `_repair_identity_tags` (85), `_migrate_identity_axis` (63), `_answer` (45), `_search`/`_search_vec` (42 each), `_triage_simple` (38), `_call_cloud_chat` (29), `_read_body` (15), plus `_config`, `_post_json`, `_connect`, `_search_fts`, `_allowed_note_ids`, `_rrf_fuse`, `_ollama_status`, the 5 path constants. **These are the substrate to extract.**

### B7.2 The two hard constraints (why a naive split breaks everything)

1. **External importers (from §B6):** 5 modules import cli internals — `engine`/`mcp_server`/`serve` (~25 `_cli.X` symbols), `scout` (`_search`, `_disclosure_gate`), `webapi` (`_connect`, `_reindex_run`, 5 path constants).
2. **Test coupling is the real landmine — heavier than Cycle 12's:** tests reference `cli.X` **845 times**, including **~585 `monkeypatch.setattr(cli, …)`** (534 in `test_cli.py`, 32 `test_engine`, 12 `test_stream`, 5 `eval_retrieval`, 2 `test_serve`). Most-patched: `cli.app` **283**, `cli._save` **119**, `cli.OllamaUnavailable` **100**, `cli._search` 28, `cli._pii_scan` 21, `cli._session_create` 18, `_disclosure_gate`/`_config`/`_answer` 14 each.

**⚠ v1's mitigation was WRONG — corrected here (cold-review BLOCKER 1).** Cycle 12's shim pattern *does* exist in this file:
```python
def _detect_arms(*a, **kw): return _arms._detect_arms(*a, **kw)
```
…and `monkeypatch.setattr(cli, "_x", fake)` keeps working **only while the CALLER stays inside `cli.py`.** The moment a caller moves out, it resolves its *new* module's globals, and the cli-targeted patch is silently bypassed. Verified failure cases:

| Moved caller | Patches silently neutralised |
|---|---|
| `_search` → `retrieval.py` (Step 6) | `cli._embed` **82**, `_search_fts` 11, `_search_vec` 7, `_allowed_note_ids` 16 |
| `_save` → `notes.py` (Step 11) | `cli._embed` (again), `_connect`, `_new_id`, `_chunk_note`, `KAGE_HOME` |

Making the moved module call back through `cli` to preserve the patch point **creates a circular import** — and the natural dependency direction is currently clean (`retrieval`, `notes`, `store`, `config`, `http`, `gate`, `cloud`, `privacy`, `identity` import **zero** cli symbols). So the circularity would be introduced *purely* to serve the tests. That is unacceptable.

**Corrected rule — the premise "pure move, zero test changes" is abandoned.** Each step explicitly budgets **test-patch migration**, in this precedence order:
1. **Prefer an existing `runtime.*` seam.** Cycle 12 built these exactly to dissolve this coupling (`runtime.embed`, `runtime.config`, `runtime.vector`, `runtime.cloud`). Where a patch targets something behind a seam (notably the 82 `cli._embed` patches → `runtime.embed`), migrate the test to the seam. This *removes* coupling rather than relocating it.
2. **Otherwise, repoint the patch to the new home** (`retrieval._embed`, `notes._save`) in the **same commit** as the move.
3. **Keep the `cli.X` shim** regardless, for external importers and back-compat — but never rely on it as the patch point for a moved caller.

"Full suite green after every step" still holds — tests are updated *within* the step, not after.

> **Second subtlety (unchanged, still applies):** `from kage.cli import X` (scout, webapi) binds at *import time*, so patching `cli.X` never affects them. When a symbol they import moves, update those importers to the new home directly.

### B7.3 Phase 0 — safety net FIRST (no code moves)

1. Record the green baseline (full suite; Cycle 37 landed at 1162 tests, 1163 with the pending follow-up fix).
2. **Add a surface-guard test — asserting EFFECTIVENESS, not existence (cold-review BLOCKER 2).** v1 proposed asserting each preserved symbol still *exists* as a `cli` attribute. That is worthless here: a shim always satisfies it while being an ineffective patch point, so the guard would have stayed green through every break in §B7.2. The guard must instead, for each high-traffic seam symbol, **patch it and assert a downstream caller actually observes the fake** (e.g. patch `cli._embed`/`runtime.embed`, call `cli._search`, assert the fake was hit). Existence checks may accompany it for the §B6 external-import list, but they are not the safety device.
3. Freeze both lists in the test file so drift is visible in review.
4. **Inventory the patch targets per planned step** (which tests patch what) so each step's test-migration cost is known *before* the move, not discovered mid-way.

### B7.4 Phase 1 — extract substrate (implementation moves, shim stays)

Leaf-first, lowest-risk-first. **One group per commit; full suite after each.** Most modules already exist.

| Step | Move | → Home | Risk (v2, re-ranked) |
|---|---|---|---|
| 1 | path constants — **use existing `runtime.config.home` seam; do NOT create `paths.py`** (ponytail: 6th path authority + re-exported constants create two independent bindings, so `cli.KAGE_HOME` patches wouldn't reach it) | `runtime.config` (exists) | low, but **constants can't be shimmed as functions** — migrate the 6 `KAGE_HOME` / 4 `CONFIG_PATH` patches to the seam |
| 2 | `_connect` | `store.py` | low |
| 3 | `_config` | `config.py` (exists) | low |
| 4 | `_post_json` | `http.py` (exists) | low |
| 5 | `_read_body`, `_read_section`, `_new_id` | `notes.py` (exists) | low |
| **6** | **`_search` cluster — SPLIT INTO SUB-STEPS, do not move as one commit:** 6a `_rrf_fuse`+`_rerank` (leaves) · 6b `_allowed_note_ids` · 6c `_search_fts` · 6d `_search_vec` · 6e `_search` (last; update `scout`'s import-time binding here) | `retrieval.py` (exists) | **HIGHEST** — 5 interdependent fns, ~34 intra-cluster patches + **82 `cli._embed`** patches (migrate to `runtime.embed`), + import-time-bound `scout` consumer |
| 7 | `_call_cloud_chat`, `_ollama_chat_payload`, `_answer` | `cloud.py` / new `answer.py` | med |
| 8 | `_triage_simple` | `router.py` (or `triage.py`) | low |
| 9 | `_migrate_identity_axis`, `_repair_identity_tags` | `identity.py` (exists) | low |
| 10 | `_reindex_force/_pending/_run` | **new `index.py`** | med (**webapi imports `_reindex_run`** — repoint in same commit) |
| 11 | `_save` (99 lines) | `notes.py` | high (119 patches) — but **not** the worst; it's a leaf-ish writer. Still: alone, own commit. |

Fold the §B2 DRY helpers in here opportunistically (e.g. `cloud.resolve_provider`, `_write_audit` self-stamping `ts`) since these are the same files being touched.

### B7.5 Phase 2 — move the commands into a package

Only after Phase 1 (commands no longer drag substrate with them). `cli.py` → package `cli/`:
- `cli/__init__.py` — builds `app`, registers sub-apps, **re-exports the full preserved shim surface**.
- `cli/commands/<group>.py` — one per sub-app.

**Order: most-isolated first** → `privacy`(1), `allow`(3), `sensitive`(3), `websearch`(3), `calendar`(4), `identity`(6), `arm`(1), `mcp`(1) → then `scout`(4), `librarian`(7), `monitor`(11) → **root commands LAST** (`ask`/`chat`/`status`/`doctor` are the most entangled; `ask`/`chat` also shrink first via B1a).

> **Non-negotiable:** `cli.app` is used **283 times** in tests (`CliRunner().invoke(cli.app, …)`). The package `__init__.py` MUST expose the fully-assembled `app`. This is the single highest-blast-radius symbol in the split.

### B7.6 Test discipline (the "correctly and tested" bar)

- **Full suite green after EVERY step** — never batch two moves into one commit.
- **One movement per commit**, conventional-commit message naming the moved symbols → any breakage is bisectable and revertable in one step.
- Surface-guard test (Phase 0) must stay green throughout.
- Steps 6, 10, 11 (external importers / highest patch count) additionally get a **subagent cold review** before merge.
- No behavior change anywhere in B7 — it is a pure move/re-export refactor. Any diff that changes behavior is out of scope by definition.
- **Every step also gets a post-commit independent subagent cold review** (learned from Cycle 37 — inline cloud review alone missed a real durability bug in Fix 2; it was only caught by a dedicated post-hoc subagent pass).

### B7.7 Interaction with the rest of the plan

- **Phase 1 helps B1a but does NOT unblock it (v1 overstated this — cold review).** Phase 1 removes the `_cli.X` reach-around awkwardness, which is real but cosmetic. The *actual* blockers to unification are semantic and untouched by Phase 1: engine lacks `budget.trim_notes_to_budget` (converging `cli.ask` onto it as-is would **regress Cycle 29.1 num-ctx protection**), the gate `source` label differs per caller (`"ask"`/`"mcp"`/`"chat"` — feeds privacy-queue + audit provenance), the masking shape differs (engine gates once over a folded bar vs `cli.ask`'s 4 gated inputs through a shared map), and the system prompts differ (`_CHAT_SYSTEM_PROMPT` vs the stricter notes-only contract). **B1a must therefore extract a shared core that preserves each of these as explicit parameters — not funnel callers through today's `answer_once`.**
- Phase 2 is independent of B1a and can follow either.

## Part B open questions (for Chirag) — ALL RESOLVED 2026-07-19
1. ~~B1a scope~~ **RESOLVED: incremental.** Converge `mcp_server.kage_ask` onto `engine.answer_once` first (provable via egress golden tests), then `cli.ask` in a second slice. Order: engine (exists) → mcp_server → cli.ask (last; has interactive extras).
2. ~~DORMANT Google OAuth (B3)~~ **RESOLVED: keep dormant.**
3. ~~Formatter (B4)~~ **RESOLVED: adopt `ruff format`** — but AFTER Part B lands, as its own standalone `style:` commit, line-length 100. Not now.
4. ~~cli.py split (B1c)~~ **RESOLVED: DO split it, incrementally.** Chirag's call, future-proofing: a 3k-line god-module only grows (→10k, unreadable). Not "leave it monolithic." Requires a careful, tested, step-by-step split — see the dedicated **B1c deep-dive plan** (§B7) above.

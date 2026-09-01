# Cycle 38 — Codebase refactor (Part B: simplification/dedup/cli.py split)

*Status: **SHIPPED 2026-08-28, v0.61.0 (Phase 2b; Phase 1+2a shipped 2026-08-26, v0.60.0).**
Phase 0 (§B7.3, the safety-net tests), Phase 1 (§B7.4, substrate extraction, 11 steps),
Phase 2a (§B7.5a, `cli.py` → package + 11 sub-app moves, 13 steps), and now Phase 2b
(§B7.5b, the 17 root commands, 2026-08-28) are all DONE and shipped — see each section's
own execution-report blockquote for what landed. **B1a (§B7.7, converging `ask`/`chat`/
`kage_ask` onto `engine.answer_once`) is the only piece of this doc still NOT done** —
Phase 2b's own execution report explicitly did not touch `ask`/`chat`'s bodies beyond the
reach-back mechanics, so B1a remains exactly as blocked as §B7.7 describes, and is left
unticked below rather than falsely marked done. v3
(2026-08-24) re-audited every count against current source after 24 cycles of drift;
B3 and B4 below are now resolved/superseded by later cycles and should not be
re-executed. v4 (2026-08-24, same day, a 3rd fully independent review round) found
the July-19 ORIGINAL draft itself had two categorical errors that survived
v1/v2/v3/v3.1 untouched — `cli.ask`'s line count was wrong by ~85% (344, not 186 —
now the largest function in the god-function list, not the smallest), and 8
functions B7.1 called "real implementations, substrate to extract" were already thin
re-export shims at draft time (several since Cycle 12, one — `_reindex_run` — since
Cycle 35). Also caught an error in v3.1's OWN correction (`cli._search`'s monkeypatch
count: v3.1 said 99, real number is 104) and an unverified blanket claim (B2b's "39
sites, confirmed unchanged" — real count is 63/74, never actually re-checked). See
the v4 annotations throughout B1b/B6/B7 for the corrected figures. Part A
(correctness/fail-loud) shipped separately as [Cycle 37](cycle-37-fail-loud-cleanup.md);
this doc covers Part B only.*
*Cycle number: **38**, assigned at draft time (doc-naming HARD RULE reversed 2026-07-20 — numbers are now assigned when a pitch is drafted, not deferred to execution). This doc was briefly `docs/codebase-cleanup-pitch.md` under the old rule; renamed the same day the rule flipped.*
*Discipline: 7-step dev-workflow gate. Local (Qwen3) writes all code/tests; cloud reviews. Ponytail restrictions lifted post-Kaggle → complete fixes, not deferrals.*
*Provenance: whole-codebase pass (37 modules, 10.8k LOC as of 2026-07-19; now 43 modules, 13.1k LOC as of the 2026-08-24 re-audit — `cli.py` itself barely moved, 3048→3136 LOC) for excess/dead/duplicated code, using the ponytail lens fresh — not keyed to existing `ponytail:` comments.*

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

> ### v3 changelog — re-audit against current source (2026-08-24), 24 cycles after v2
> This pitch sat untouched since 2026-07-19 while Cycles 38–62 all landed on top of it — including several that directly touch the exact surface this doc enumerates (`cli.py` itself, its importers, `engine.py`). Re-derived every count in this doc against today's source rather than trusting the July numbers, per this doc's own instruction ("MUST be re-derived before execution"). Findings:
>
> - **B6's external-importer surface (the single highest-stakes fact in this whole plan) is CONFIRMED UNCHANGED.** Still exactly 5 modules (`engine`, `mcp_server`, `scout`, `serve`, `webapi`), still the same 26-symbol union, still the same specific symbols per importer (`scout` still only `_search`/`_disclosure_gate`; `webapi` still only `_connect`/`_reindex_run`/the 5 path constants). The riskiest single count in §B7.4 — **82 `cli._embed` patches** for Step 6 — is exactly unchanged, as is `_allowed_note_ids` (16). Nothing here has silently drifted.
> - **B3 (dead code) is now fully RESOLVED — drop it, don't re-execute it.** `librarian._bootstrap_catalog` no longer exists anywhere in `src/` or `tests/` (deleted in some intervening cycle, likely Cycle 56's dead-code sweep). `observe._get_browser_url` is no longer a dead stub returning `None` — Cycle 43 wired it up as real JXA-based browser-URL capture, the "wire it" branch this pitch itself offered as an alternative to deletion. Both items: done, not by this plan, but done.
> - **B4 (lint hygiene) is fully SUPERSEDED — drop it entirely.** Cycle 56 shipped a real `[tool.ruff]` config (`pyproject.toml`'s `[tool.ruff.lint]`, with `external`/`ignore` recording *why* each deviation is deliberate) plus a CI gate. `ruff check src/kage/` reports **zero findings** today, not the 814 this section was written against.
> - **B2 (all 5 duplication patterns) CONFIRMED STILL PRESENT, still real debt.** B2a (provider-config merge) is still ~11 sites, now including one *inside* `cloud.py`'s own `CloudClient.complete()` — the exact function that should own the proposed `resolve_provider()` helper. B2c (ADK runner dance) is still `monitor.py`/`librarian.py`/`scout.py`. B2d (inline token estimate vs `budget.estimate_tokens`) is still `cli.py`/`mcp_server.py`/`session.py` (×2). B2e (Ollama `/api/generate` payload) is still `cli.py`/`mcp_server.py`/`guard.py`. None of this drifted or resolved itself — still a legitimate mechanical win.
> - **B1a (ask-pipeline triplication) is not just still present — it got MORE divergent.** `cli.ask` and `mcp_server.kage_ask` (now `async def`, unchanged from July in that respect) still do not call `engine.answer_once`/`answer_stream`. Since v2's four named "legitimate divergences" (num-ctx protection, gate `source` label, masking shape, system prompt), Cycle 61 added a **fifth**: `engine.answer_once`/`answer_stream` now take a `screen_context: str = ""` parameter that neither `cli.ask` nor `mcp_server.kage_ask` has any equivalent of. Any future B1a execution must treat this as a fifth explicit parameter to preserve, not something Phase 1's extraction conveniently absorbs.
> - **Test-coupling counts DRIFTED and need a fresh §B7.4 patch-migration budget before any Step is executed.** `cli.X` references in tests: **842 → 884**. `monkeypatch.setattr(cli, …)`: **575 → 627**. Per-file, `test_cli.py` is unchanged (534) and `eval_retrieval.py`/`test_serve.py` are unchanged (5/2), but **`test_engine.py`'s count more than doubled (32 → 71)** and `test_stream.py` grew (12 → 15) — almost certainly from Cycles 50/58/61 all landing new `engine.py` behavior with their own patch-heavy tests. This does not change the risk *ranking* (Step 6 is still highest), but the exact per-symbol migration table in §B7.4 must be re-pulled from source immediately before that step is executed, not assumed from this doc.
> - **Net call: no execution started.** This re-audit is diagnosis-only — B3/B4 are marked resolved/superseded above but not deleted from the doc below (kept as historical record of the original audit); B1, B2, B6, B7's substance otherwise stands. The next session that actually executes any B7 step must re-pull that step's specific patch list at execution time regardless — this re-audit does not replace that per-step discipline, it just confirms the plan's overall shape is still sound enough to be worth executing from.

---

# PART B — Refactor / simplification (whole-codebase ponytail audit, 2026-07-19)

*Fresh pass over all 37 modules (10,769 LOC), not keyed to existing `ponytail:` comments — hunting excess, dead, and duplicated code through the lazy-senior-dev lens ("the best code is the code never written; deletion over addition"). Every line-count/anchor below reflects the pre-Part-B tree and MUST be re-derived before execution (line numbers will have moved; the cold review re-runs the greps).*

## B0. The one intersection with (now-shipped) Cycle 37

`ruff` flags **21 SIM105 "suppressible-exception"** sites — `try/except: pass` that it wants collapsed into `contextlib.suppress()`. **Several of these were the exact silent-swallow sites Cycle 37 made LOUD** (e.g. `monitor.py:793`, now fixed). The linter's suggestion is the *opposite direction* from Cycle 37's principle. **Rule: never blanket-apply SIM105** — apply it only to sites Cycle 37's audit confirmed are genuinely ignorable, not to any remaining `except: pass` without re-checking whether it's actually silent-failure debt.

## B1. Structural (high value, larger effort)

**B1a — The ask-pipeline is implemented THREE times (headline, security-relevant).** *(Superseded by the v2/v3 blockquotes immediately below and the v5 note further down — this paragraph's "converge onto `engine.answer_once`" fix is not the current target; read on before acting on it.)* `cli.ask` (186 lines) and `mcp_server.kage_ask` (235 lines) each inline the full *retrieve → disclosure-gate → arms → dispatch → restore* flow; **neither calls `engine.answer_once`**. Cycle 32 extracted `engine.answer_once`/`answer_stream` but wired it only to the new `serve.py` endpoint, leaving the two older paths as parallel copies. Three copies of the egress/gate flow = three places to keep in sync — this is precisely the failure mode that produced the **Cycle 33.1 gap** ("anti-fabrication clause wired for chat only, not ask/mcp") and the mask-transport gap. **Fix: converge `cli.ask` and `mcp_server.kage_ask` onto `engine.answer_once` (extend it to cover the arm + `--auto` routing branches they need).** Biggest single win — deletes ~200+ duplicated lines AND removes a standing class of gate-drift bugs. *Files: cli.py, mcp_server.py, engine.py.*

> **v3 re-audit (2026-08-24): still fully present, and one divergence harder than in July.** Re-confirmed live: `cli.ask` and `mcp_server.kage_ask` (now `async def`) still do not call `engine.answer_once`/`answer_stream`. Cycle 61 added a **fifth legitimate divergence** beyond the four v2 already named — `answer_once`/`answer_stream` now take `screen_context: str = ""`, which neither older copy has any equivalent of. Any execution of this fix must preserve that as an explicit parameter too, not assume Phase 1's extraction absorbs it for free.

> **v5 — Cycle 63 (2026-08-28): the five-item count above is itself an undercount, and `kage_ask` is two pipelines, not one.** A dedicated diagnosis cycle re-derived the whole map from source rather than adding a sixth item to this list: the real divergence count is **~19, across 5 variants** (`ask`, `chat`→`answer`, `kage_ask` session, `kage_ask` stateless, `engine`), not 5 divergences across 3. Three are live defects nobody chose and no test catches — a `mask_map` gap that lets an arm-question placeholder and a caller placeholder collide on the same label with different real values (live-verified), a stateless-`kage_ask` path that skips the `budget` module entirely (not merely `num_predict` — input trimming too), and a split local-model config key (`cfg["model"]`, README-documented, vs. the undocumented `cfg["ollama_model"]` that every display/receipt surface actually reads). It also found the fix this section proposes has an undisclosed cost: `ask`/`kage_ask` dispatch via Ollama's `/api/generate` (flat prompt) while `engine` uses `/api/chat` (templated messages) — converging onto `engine.answer_once` as worded above would silently change what the model receives for kage's most-used command, not just relocate code. This v5 note does **not** re-litigate v2/v3's own corrections (engine's missing `trim_notes_to_budget`, the rescoped "extract a shared core" target) — those already stand. See `docs/cycle-63-ask-pipeline-divergence-map.md` for the full re-derived table, the three-way DELIBERATE/DEFECT/UNDECIDED classification, and `tests/test_ask_pipeline_drift.py` for the executable guard pinning what should never drift silently again. B1a remains open — nothing in Cycle 63 converges or fixes anything.

**B1b — God-functions to decompose.** Longest bodies: `mcp_server.kage_ask` (235), `cli.doctor` (219), `librarian.write_note` (207 — now includes the Cycle 37 Fix 2 chunking rewrite), `cli.ask` (186), `cli.chat` (186), `cli.learn` (132), `librarian.distill_and_judge` (115), `cli.status` (107), `cli._save` (99). B1a shrinks `ask`/`kage_ask`/`chat` directly. `doctor` (219) is a flat sequence of independent checks → extract one helper per check group.

> **v4 correction (2026-08-24, a 3rd fully independent review round found this): `cli.ask` was
> wrong by ~85% since the ORIGINAL 2026-07-19 draft — not later drift.** AST-measured today:
> `cli.ask` is **344 lines** (L1125-1468), confirmed via `git show` at the original July 19 commit
> that it was already 344 lines then. This survived v1's original measurement, v2's independent
> cold review, and v3/v3.1's "re-derived every count" passes untouched — nobody had actually
> opened this specific function body across 4 rounds of review. At 344 lines, `ask` is now the
> **largest** function in this entire list — larger than `kage_ask` (248, also corrected from 235
> — smaller drift, just normal growth over cycles), `write_note` (213), `doctor` (217). The
> decomposition priority this list implies (`kage_ask` as the biggest target) is backwards; `ask`
> is. Re-verified the rest of this list while at it: `doctor` 217 (was 219, minor), `chat` 183 (was
> 186, minor), `learn` 131 (was 132, minor), `distill_and_judge` 104 (was 115, minor), `status` 104
> (was 107, minor) — all close, drift-scale changes; only `ask` was categorically wrong.

**B1c — `cli.py` god-module (3048 LOC, 59 Typer commands + 43 helpers — corrected 2026-08-24 to
3136 LOC, 60 commands; see B7.1 for the full re-audit).** **DECIDED: split it, incrementally** (Chirag, 2026-07-19 — future-proofing: a 3k god-module only grows toward 10k and unreadability). This is no longer "optional/lowest priority." **Full step-by-step plan: see §B7.**

## B2. Duplication (mechanical DRY wins, clear + safe)

| # | Pattern | Sites | Fix | Files |
|---|---|---|---|---|
| B2a | Provider-config merge `{**DEFAULT_PROVIDERS.get(x,{}), **cfg["providers"].get(x,{})}` | **~11** (cli ×5, scout ×2, monitor, librarian, mcp_server, cloud) | `cloud.resolve_provider(name, cfg) -> dict` | mixed |
| B2b | Audit-timestamp boilerplate `_dt...isoformat(timespec="seconds")` at every audit call | **39** *(v2: was 51, overcounted)* | `_write_audit` self-stamps `ts` **only when the caller doesn't pass one** — several sites deliberately stamp *before* the operation (e.g. `arms._call_arm_shell` stamps pre-spawn, audits post), and blind self-stamping would shift those past the operation's duration = a behaviour change in a security-relevant log | mixed (cli 10, librarian 10, scout 9…) |
| B2c | ADK runner dance (create_session → run → get_session → read state) | **6** *(v2: was 4, undercounted)* — monitor ×3 (629/664/770), scout ×2 (478/537), librarian ×1 (941) | `run_adk_agent(agent, text, output_key) -> str` helper | monitor/librarian/scout |
| B2d | Inline `len(x) // 4` token estimate (canonical `budget.estimate_tokens` already exists!) | 4+ (cli ×1, mcp_server, session ×2) + char-proxy comments in scout/librarian | call `budget.estimate_tokens` | mixed |
| B2e | Ollama `/api/generate` url + `{model,prompt,stream,think,options:num_ctx}` payload | **4** (cli ×2, mcp_server, guard) | `local_generate(prompt, cfg, **opts) -> str` helper (also unifies num_ctx handling) | mixed |

B2a and B2b are the highest-leverage: ~11 and ~39 sites of pure boilerplate. Note the helpers span many files, which is the main reason to do the whole thing as **one coordinated pass**, not piecemeal.

**v3 re-audit (2026-08-24): all 5 patterns confirmed still present, none resolved by intervening cycles.** B2a is still ~11 sites, now including one *inside* `cloud.py`'s own `CloudClient.complete()` — exactly the function that should own the proposed `resolve_provider()` helper. B2c is still `monitor.py`/`librarian.py`/`scout.py`. B2d is still `cli.py`/`mcp_server.py`/`session.py` (×2). B2e is still `cli.py`/`mcp_server.py`/`guard.py`. This section's mechanical-DRY case is exactly as strong as it was in July.

## B3. Dead code (delete) — **RESOLVED, both items done by later cycles, do not re-execute**

- ~~**`librarian._bootstrap_catalog`** (librarian.py:88) — defined, **never called** anywhere in src or tests. Delete.~~ **RESOLVED**: confirmed gone from `src/` and `tests/` entirely as of the 2026-08-24 re-audit (deleted in some intervening cycle).
- ~~**`observe._get_browser_url`** (observe.py:113) — dead stub returning `None`, **never called**. Delete, or wire it if the browser-URL-in-observe feature is actually wanted.~~ **RESOLVED**: Cycle 43 wired it up as real JXA-based browser-URL capture (Safari/Chrome/Brave/Canary) — the "wire it" branch, confirmed live-called as of the 2026-08-24 re-audit.
- **DORMANT Google OAuth + SSE arm transport** — `arms._get_google_token` + the SSE path (arms.py:33-64) + `arm_auth` command (now `src/kage/cli/commands/arm.py`, moved verbatim there by Phase 2a Step 6), ~50+ lines kept "importable but inert." It flips live only if `google_oauth.refresh_token` exists. **DECIDED 2026-07-19 (Chirag): KEEP dormant — do not delete.** Out of scope; the SSE transport is the seam a future real Google/remote-MCP arm would use. *(Not re-verified in the 2026-08-24 re-audit; this is a "keep as-is" decision, not a pending action, so it wasn't re-checked.)*

## B4. Lint hygiene (ruff — cheap, mostly auto-fixable) — **SUPERSEDED, do not re-execute**

**Fully superseded by Cycle 56 (v0.55.0, shipped 2026-08-11-ish)**: a real `[tool.ruff]` config now lives in `pyproject.toml` (`external`/`ignore` lists recording *why* each deviation is deliberate, per-item docs in `docs/cycle-56-lint-config-and-dead-code.md`), the 41 safe auto-fixes landed, and a CI gate enforces it going forward. `ruff check src/kage/` reports **zero findings** as of the 2026-08-24 re-audit. Nothing below this line should be re-attempted; the historical numbers are kept only for provenance.

~~`uvx ruff check src/kage/` → 814 findings (pre-Cycle-37 count; re-run after Cycle 37's diff). Actionable, non-noise:~~
- **~41 safe auto-fixes** (`ruff check --fix`): 5 unused imports (incl. `observe.py` `os`,`timezone`; `librarian.py` `OllamaUnavailable`), 7 multi-import-per-line, 10 `datetime.timezone.utc`→`datetime.UTC`, 4 empty f-strings, redundant open-modes, quoted annotations.
- **6 RUF059 unused-unpacked-vars** + a few F841 — real dead assignments, review individually.
- **719 E501 line-too-long** — do NOT hand-fix; this is a *formatter adoption* decision → add `ruff format` + a line-length setting to `pyproject.toml` (pre-commit already on the SDLC wishlist). One-time, mechanical, separate from this pitch.
- **6 RUF001/003 ambiguous-unicode** — mostly kage's intentional box-drawing/emoji markers; likely `# noqa` or ignore-rule, not fixes.

## B5. Sequencing + scope call

- **Recommended order:** B4 auto-fixes + B3 deletions (cheap, low-risk, shrinks the surface) → B2 dedupe (helpers) → B1a pipeline unification (highest value, needs care + a security cold-review since it touches all egress/gate paths) → B1b/B1c decomposition (optional, last).
- **B1a specifically needs its own security cold-review** (subagent, egress-golden-test coverage) — collapsing three gate copies into one is exactly the kind of change that can silently drop a gate step if done carelessly. This is the one Part-B item with real risk, not just churn.

## B6. Cycle 35/36 coupling audit — "will the fresh code break when we change the base?" (2026-07-19)

Chirag's concern, checked directly: does 35/36's new code depend on the base (cli internals, ask-pipeline) in ways Part B's refactors would break? **Answer: real coupling exists, but it is finite, now fully enumerated, and 35/36 did NOT make it worse.**

**The cli.py public surface (what a split/unify MUST preserve).** cli.py is a *de-facto shared library*, not just a CLI entrypoint — **5 modules import its internals** *(as of this 2026-07-19 snapshot; `webapi.py` was retired from this list by Phase 2a's final commit, `3767c7e` — it imports nothing from `kage.cli` any more, so the current count is 4: `engine`, `mcp_server`, `serve`, `scout`)*:
```
engine.py, mcp_server.py, serve.py   → import cli as _cli   (use 26 _cli.X symbols)
scout.py                             → from kage.cli import _search, _disclosure_gate
webapi.py (Cycle 36, NEW)            → from kage.cli import _connect, _reindex_run,
                                          KAGE_HOME, MEMORY_DIR, INDEX_DIR, DB_PATH, CONFIG_PATH
```
The 26 `_cli.X` symbols in use *(corrected from "~25"/"The 25" — the literal list here always had
26 items; the prose calling it 25 was an uncorrected internal contradiction with the v3 changelog's
own separate "26-symbol union" claim, now reconciled)*: `CloudError, DEFAULT_PROVIDERS, KAGE_HOME,
OllamaUnavailable, _CHAT_SYSTEM_PROMPT, _answer, _call_arm, _call_cloud, _condense_query, _config,
_connect, _detect_arms, _disclosure_gate, _gate_conversation, _ollama_chat_payload, _post_json,
_read_body, _read_section, _resolve_chat_destination, _resolve_context, _save, _search,
_session_append, _session_load, _session_turns, _write_audit`. **Re-confirmed unchanged 2026-08-24,
3rd independent review round** — same 5 importers, same 26 symbols, same per-importer breakdown.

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

> **Post-Step-2 correction (2026-08-24) — this section is now a historical snapshot,
> not current reality, for two specific facts.** Step 1 executed differently than this
> section anticipated (it did NOT keep `_connect` as a re-export shim during path
> constants' migration — that was a separate symbol, untouched by Step 1). Step 2 then
> retired `_connect` from `cli.py` entirely (no shim at all, not even a back-compat
> one, since a function shim was judged unnecessary once its only two real callers —
> `webapi.py`'s 5 internal call sites and `mcp_server.py`'s 1 external
> `_cli._connect()` call, the latter never enumerated in this section's original
> `engine.py, mcp_server.py, serve.py → 26 _cli.X symbols` collective claim — were
> both migrated to call `runtime.store.connect()` / `_runtime.store.connect()`
> directly in the same commit). Current reality: **the `_cli.X` union is 25 symbols,
> not 26**; `webapi.py`'s direct import is now `_reindex_run, KAGE_HOME, MEMORY_DIR,
> INDEX_DIR, DB_PATH, CONFIG_PATH` (6 symbols, not 7). See §B7.4's Step 2 execution
> report below for the full account, including a gap an independent cold review found
> in `mcp_server.py`'s actual usage that this section's original enumeration missed.

## B7. The `cli.py` incremental split — full plan (deep-dive 2026-07-19)

*Chirag's brief: "incrementally split it so we don't make any mistakes. It's okay if you take longer, but everything should be built correctly and tested." This plan is built to that bar: substrate-first, one movement per commit, full suite green after every step, revertable.*

### B7.1 What's actually in cli.py (measured, not assumed)

*Figures below are a pre-Phase-1 snapshot (2026-08-24 re-audit, before any code moved).
Current reality after Phase 1 + Phase 2a + Phase 2b: `src/kage/cli/__init__.py` is 330
lines (down from 2502 at Phase 2a's start, 1679 at Phase 2b's start), a package with all
11 sub-apps AND all 17 root commands split into `cli/commands/`. Only app assembly + the
re-export/shim surface remain in `__init__.py` — the 17 root commands measured below are
no longer accurate as a description of what's in that file; see the Phase 2b execution
report in §B7.5a below for what actually moved.*

- **3136 LOC** (2026-08-24 re-audit; was 3048) = **60 Typer commands** (was stated 59 — the
  original per-sub-app breakdown below always summed to more than its own stated total, an
  internal arithmetic error present since v1 and never caught) + module-level helpers.
- Commands by sub-app, corrected 2026-08-24: **root 17** (not 18) · **monitor 10** (not 11) ·
  librarian 7 · identity 6 · scout 4 · calendar 4 · allow 3 · sensitive 3 · websearch 3 · arm 1 ·
  mcp 1 · privacy 1 — these last 8 match the original exactly; only root and monitor were off,
  both by one, in the same direction.
- Helpers split into two very different groups:
  - **Already thin shims — nothing to do.** `_call_arm`, `_detect_arms`, `_check_arm_health`,
    `_session_*`, `_condense_query`, `_new_id`, `_write_audit`, `_disclosure_gate`,
    `_gate_conversation`, `_embed`, `_get_chroma`, `_rerank` (all in the original list, confirmed).
    **v4 addition (2026-08-24, a 3rd independent review round found this): several functions the
    original list called "real implementations... the substrate to extract" were ALREADY thin
    shims at the time of the original 2026-07-19 draft — not later drift, a misclassification
    from day one that survived v1/v2/v3/v3.1 untouched.** AST-confirmed today, and confirmed via
    `git show` at the July 19 commit that each was already this way then: `_connect` (2 lines,
    `return runtime.store.connect()`), `_config` (2 lines, `return runtime.config.data`),
    `_post_json` (2 lines, delegates to `kage.http._post_json` — its own comment literally says
    *"Call-time forwarder ... during transition"*, a self-documented shim nobody read),
    `_read_body`/`_read_section`/`_new_id` (2 lines each, delegate to `kage.notes`),
    `_call_cloud_chat` (5 lines, not the stated 29 — delegates to `runtime.cloud.complete`),
    `_reindex_run` (2 lines — this one WAS extracted, by Cycle 35, well before this pitch was even
    drafted; CLAUDE.md's own Cycle 35 entry says so), `_rrf_fuse` (2 lines) and `_allowed_note_ids`
    (3 lines, within the Step 6 search cluster). **This means Steps 2, 3, 4, 5, the `_call_cloud_chat`
    portion of Step 7, the `_reindex_run` portion of Step 10, and the `_rrf_fuse`/`_allowed_note_ids`
    portion of Step 6 in §B7.4 below are already logic-complete** — what remains for those specific
    symbols is deleting the residual `cli.X` wrapper and repointing test patches / the one external
    importer (`webapi` imports `_connect` and `_reindex_run`), not extracting real logic. This
    LOWERS the real effort for those steps; it does NOT lower the test-patch-migration risk, since
    patches still target the symbol regardless of how thin its body is.
  - **Real implementations still owned by cli.py — genuinely need extraction (all line counts
    re-verified 2026-08-24; corrections vs. the original in parens):** `_save` 97 (was 99), `_search`
    40 (was 42), `_search_vec` 40 (was 42), `_search_fts` 30 (newly individually counted — real,
    substantial logic, was folded into the cluster without its own number before), `_answer` 36
    (was 45), `_triage_simple` 36 (was 38), `_reindex_force` 85 (was 87), `_reindex_pending` 57
    (newly individually named — real, substantial logic, previously only referenced collectively
    as "`_reindex_force/_pending/_run`"), `_repair_identity_tags` 83 (was 85),
    `_migrate_identity_axis` 43 (was 63 — the one over-count in this batch, ~32% high), plus
    `_ollama_status` and the 5 path constants (not independently re-measured — small/trivial by
    inspection, low risk either way). **These, and only these, are the real substrate this cycle's
    effort actually needs to spend on.**

### B7.2 The two hard constraints (why a naive split breaks everything)

1. **External importers (from §B6):** 5 modules import cli internals — `engine`/`mcp_server`/`serve` (26 `_cli.X` symbols — corrected from "~25", see B6), `scout` (`_search`, `_disclosure_gate`), `webapi` (`_connect`, `_reindex_run`, 5 path constants).
2. **Test coupling is the real landmine — heavier than Cycle 12's:** tests reference `cli.X` **842 times** *(this body text originally said 845; corrected here in v3 to match the v2 "Count corrections" baseline above — the two had never been reconciled)*, including **~575 `monkeypatch.setattr(cli, …)`** (534 in `test_cli.py`, 32 `test_engine`, 12 `test_stream`, 5 `eval_retrieval`, 2 `test_serve`). Most-patched: `cli.app` **283**, `cli._save` **119**, `cli.OllamaUnavailable` **100**, `cli._search` 28, `cli._pii_scan` 21, `cli._session_create` 18, `_disclosure_gate`/`_config`/`_answer` 14 each.
>
> **v3 re-audit (2026-08-24): these counts drifted, re-pull before executing any step.** `cli.X` refs: **842 → 884**. `monkeypatch.setattr(cli, …)`: **575 → 627**. Unchanged: `test_cli.py` (534), `eval_retrieval.py` (5), `test_serve.py` (2). Grew: **`test_engine.py` more than doubled, 32 → 71**; `test_stream.py` 12 → 15 — almost certainly from Cycles 50/58/61 landing new `engine.py` behavior with their own patch-heavy tests. The two counts that matter most for Step 6's risk ranking are unchanged and re-confirmed: **`cli._embed` still 82**, `_allowed_note_ids` still 16. Risk ranking is unaffected; the exact per-symbol migration table still needs a fresh pull at execution time.
>
> **v3.1 correction (2026-08-24, caught by an independent cold review of the v3 pass itself):** the first v3 pass claimed to have "re-derived every count" but only actually re-checked `cli._embed`/`_allowed_note_ids` from the "most-patched" list above — the rest went unverified despite that claim. Re-checked properly now: **`cli.app` is 297 today, not 283** — this is the one correction that matters, since B7.5 calls it "the single highest-blast-radius symbol in the split" and states 283 as an unqualified present-tense fact. The rest of that list mixes two different measures inconsistently (some are `monkeypatch.setattr` counts specifically, others are total `cli.X` references) inherited from the original July methodology, which this doc never labeled clearly: `cli.OllamaUnavailable`'s **100** and `cli._save`'s **119** are *total references*, not monkeypatch counts — both symbols have **zero** `monkeypatch.setattr(cli, …)` patches today (confirmed: they're tested via direct calls / `pytest.raises`, not mocking), while `OllamaUnavailable`'s total-reference count is unchanged at exactly 100 and `_save`'s total-reference count is 135 today (was cited as 119). `cli._pii_scan` and `cli._session_create` are the same story — 0 monkeypatch hits today, tested by direct call instead (though `_session_create`'s own total-reference count has separately drifted 18→21, missed by this same v3.1 pass despite specifically re-examining this exact symbol — see v4 below). `cli._search`'s monkeypatch count is **99** today (not 28 — the original 28 turns out to be the total `cli._search` attribute-reference count, confirmed exactly, not an undercounted monkeypatch figure as speculated here). None of this changes Step 6's risk ranking (still highest, now backed by a higher not lower `_search` patch count) or Step 11's (`_save`, now arguably *lower* risk than originally scoped if the real migration surface for that specific mechanism is 0 rather than 119) — but the per-symbol table must be re-pulled with a clearly labeled methodology (monkeypatch-count vs total-reference-count, not silently mixed) before either step executes.
>
> **v4 correction (2026-08-24, a 3rd independent review round, this time catching an error in the
> v3.1 correction ITSELF):** the "99" just above is wrong — missed the single-quote variant
> (`monkeypatch.setattr(cli, '_search'`, 5 more instances). The real total is **104** (99
> double-quote + 5 single-quote). Two corrections deep and still wrong until a third, fully
> independent pass checked the checker — exactly the discipline this file's own cold-review rule
> exists for. Also: B2b (audit-timestamp boilerplate, described elsewhere in this doc as "39
> sites") was asserted "confirmed still present, none of this drifted" by the v3 changelog without
> ever being individually re-counted. Real count today: **63** `isoformat(timespec="seconds")`
> instances and **74** `_write_audit(` call sites — nearly double the stated 39, per-file
> breakdown also wrong (`cli` 11 not 10, `librarian` 8 not 10, `scout` 15 not 9), driven largely by
> Cycle 42's OAuth-quota audit events in `webapi.py` (now 9 calls, up from a stated "2 audit-ts
> instances") that didn't exist when B6 was first written. `privacy.py`'s `_write_audit` still does
> not self-stamp `ts` today — the B2b fix proposed in this doc is genuinely unapplied, and the real
> debt is larger than stated, not smaller.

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

> **STATUS: DONE, 2026-08-24.** All four items below are built and green on today's
> tree; nothing in Phase 1 (§B7.4) has started. Full suite: **1485 passed** (was 1480
> before this doc's own v3/v3.1/v4 re-audits added 0 tests; +5 from this phase).
> Written via the 7-step dev-workflow gate: cloud planned + reviewed, local (Qwen3
> via `kage ask`) wrote the test file (in two dispatches — the first hit an output
> length limit mid-file and truncated; a second, smaller dispatch asked only for the
> missing tail, verified byte-identical to the original spec, then mechanically
> concatenated — no logic was cloud-authored). `tests/test_docs_current.py`'s
> enforcement floor caught the doc drift this file's own addition caused (README/
> CLAUDE.md test-count anchors), fixed in the same commit.

1. ~~Record the green baseline~~ **DONE** — 1480 passed pre-Phase-0 (today's actual
   baseline; the "1162/1163" figure above is a stale reference to Cycle 37's own
   baseline at draft time, 24 cycles before this pitch was re-audited).
2. ~~**Add a surface-guard test — asserting EFFECTIVENESS, not existence**~~ **DONE**
   — `tests/test_cli_surface_guard.py` (5 tests): `test_embed_patch_reaches_search`
   patches `cli._embed`, calls `cli._search`, and asserts the patched fake was
   actually invoked with the real query text (not just present as an attribute);
   `test_allowed_note_ids_patch_reaches_search_vec` patches `cli._allowed_note_ids`
   to two different fake return values and asserts `cli._search_vec` produces two
   different real outcomes (empty vs. the seeded note) — proving the patch is
   genuinely observed, exactly the BLOCKER 2 property v1's existence-only guard
   could never have caught. Both effectiveness tests will start failing the moment
   a future step moves `_search`/`_search_vec` to `retrieval.py` without migrating
   the patch target in the same commit — which is the entire point.
3. ~~Freeze both lists in the test file~~ **DONE** — the 26-symbol B6 union
   (`CLI_X_SYMBOLS`), scout's 2-symbol subset, and webapi's 7-symbol subset are all
   frozen as module-level constants in `tests/test_cli_surface_guard.py`, each with
   its own existence-check test (3 more of the file's 5 tests).
4. ~~**Inventory the patch targets per planned step**~~ **DONE, but built as a
   re-runnable script, not a static table** — `scripts/probes/cli_patch_inventory.py`
   (ungated per Cycle 62's precedent, written directly, not through the gate — it is
   tooling, not application code or a test). Computes per-symbol `cli.X` reference
   counts and `monkeypatch.setattr(cli, "X"/'X', ...)` counts, per test file, live
   from the actual tree. Built specifically because this doc's own count for
   `cli._search`'s monkeypatch sites was wrong **three times in a row** (v2: 28, v3.1:
   99, v4: 104) — each correction was still a manual grep a human/model had to
   remember to re-run and cross-check by hand. Run before executing **any** B7.4
   step; do not trust the numbers frozen in §B7.2/§B7.4 above without re-running it
   first. Sanity-checked against v4's own figures immediately after being written:
   agrees exactly pre-Phase-0 (`_search` 104, `_embed` 82, `_allowed_note_ids` 16,
   `app` 297) and correctly reflects the +3/+2/+1 deltas Phase 0's own new test file
   just added to those same counts — confirming the script measures reality rather
   than reproducing whatever number was last hand-typed into this doc.

### B7.4 Phase 1 — extract substrate (implementation moves, shim stays)

Leaf-first, lowest-risk-first. **One group per commit; full suite after each.** Most modules already exist.

| Step | Move | → Home | Risk (v2, re-ranked) |
|---|---|---|---|
| 1 | path constants — **use existing `runtime.config.home` seam; do NOT create `paths.py`** (ponytail: 6th path authority + re-exported constants create two independent bindings, so `cli.KAGE_HOME` patches wouldn't reach it) | `runtime.config` (exists) | ~~low~~ **DONE, 2026-08-24 — turned out to be the biggest single step so far, see below** |
| 2 | `_connect` — **already a 2-line shim to `runtime.store.connect()` (v4, 2026-08-24)** | `store.py` | **DONE, 2026-08-24 — see execution report below** |
| 3 | `_config` — **already a 2-line shim to `runtime.config.data` (v4, 2026-08-24)** | `config.py` (exists) | **DONE, 2026-08-24 — see execution report below** |
| 4 | `_post_json` — **already a 2-line shim to `kage.http._post_json` (v4, 2026-08-24) — its own comment says "during transition"** | `http.py` (exists) | **DONE, 2026-08-24 — see execution report below** |
| 5 | `_read_body`, `_read_section`, `_new_id` — **all three already 2-line shims (v4, 2026-08-24) — `_new_id` actually forwards to `kage.session`, not `kage.notes` as this row originally claimed** | `notes.py` (exists) / `session.py` for `_new_id` | **DONE, 2026-08-24 — see execution report below** |
| **6** | **`_search` cluster — SPLIT INTO SUB-STEPS, do not move as one commit:** 6a `_rrf_fuse`+`_rerank` (leaves — **`_rrf_fuse` already a 2-line shim, v4**) — **DONE, 2026-08-24, see execution report below** · 6b `_allowed_note_ids` (**already a 3-line shim, v4 — but its "→ retrieval.py"
destination was wrong: no such symbol exists there; real home is a new
`identity.allowed_note_ids`, since the function's actual job is combining
`identity.active_group` with `runtime.store.allowed_note_ids`, not retrieval logic
— DONE, 2026-08-24, see execution report below**) · 6c `_search_fts` (30 real lines — **DONE, 2026-08-25, see execution report below**) · 6d `_search_vec` (40 real lines — **DONE, 2026-08-25, see execution report below**) · 6e `_search` (40 real lines, last; update `scout`'s import-time binding here — **DONE, 2026-08-25, see execution report below; ALL of Step 6 is now COMPLETE**) | `retrieval.py` (exists) | **HIGHEST** — real risk is unchanged by the v4 shim findings: patch volume drives the risk, not logic complexity. ~34 intra-cluster patches + **82 `cli._embed`** patches (migrate to `runtime.embed`, re-confirmed unchanged 2026-08-24), + import-time-bound `scout` consumer. Only 3 of the 5 symbols (`_search`/`_search_fts`/`_search_vec`) have real logic to actually move |
| 7 | `_call_cloud_chat` (**already a 5-line shim to `runtime.cloud.complete`, v4 — was wrongly stated as 29 real lines**), `_ollama_chat_payload` (not re-verified 2026-08-24), `_answer` (36 real lines, was stated 45) | `cloud.py` / new `answer.py` | med — lower than stated; only `_answer` (and possibly `_ollama_chat_payload`) is real work — **DONE, 2026-08-25, see execution report below** |
| 8 | `_triage_simple` (36 real lines, was stated 38) | `router.py` (or `triage.py`) | low — **DONE, 2026-08-25, see execution report below** |
| 9 | `_migrate_identity_axis` (43 real lines, was stated 63 — the one over-count found in the v4 pass), `_repair_identity_tags` (83 real lines, was stated 85) | `identity.py` (exists) | low — **DONE, 2026-08-25, see execution report below** |
| 10 | `_reindex_force` (85 real lines, was stated 87), `_reindex_pending` (57 real lines, individually named for the first time in v4 — previously only referenced collectively), `_reindex_run` (**already a 2-line shim, v4 — extracted by Cycle 35 before this pitch was even drafted**) | **new `index.py`** | med (**webapi imports `_reindex_run`** — repoint in same commit) — real work is `_reindex_force`/`_reindex_pending` only — **DONE, 2026-08-25, see execution report below** |
| 11 | `_save` (97 lines, was stated 99) | `notes.py` | high (119 patches, re-derived to **138** — see execution report) — but **not** the worst; it's a leaf-ish writer. Still: alone, own commit. — **DONE, 2026-08-25, see execution report below; Phase 1 (Steps 1-11) is now COMPLETE** |

Fold the §B2 DRY helpers in here opportunistically (e.g. `cloud.resolve_provider`, `_write_audit` self-stamping `ts`) since these are the same files being touched.

> **Step 1 execution report (2026-08-24) — the "low risk" label was wrong; this was the
> biggest step so far, and it surfaced two real findings neither v1-v4 review round caught.**
>
> **Finding A — a function shim and a constant shim are NOT the same mechanism.** PEP 562
> module `__getattr__` only intercepts attribute access from OUTSIDE the module
> (`cli.KAGE_HOME`, `from kage.cli import KAGE_HOME`); it never fires for a bare-name
> lookup inside cli.py's own code (`LOAD_GLOBAL` reads `globals()` directly and raises
> `NameError` on a miss, it does not fall through to `__getattr__`). This means making
> `cli.KAGE_HOME` "live" for external readers does **nothing** for the ~62 internal
> uses of the bare name inside cli.py — those had to be rewritten to read
> `runtime.config.home` (etc.) directly, confirmed live: running `kage ask` after
> removing the 6 static constants but before finishing the internal rewrite crashed
> immediately with `NameError: name 'KAGE_HOME' is not defined` at the first untouched
> call site. Real scope actually executed: `config.py` gained `memory_dir`/`index_dir`/
> a public `config_path` (was private `_config_path`); `cli.py`'s 6 static constants
> replaced with a `_PATH_ATTRS` dict + module `__getattr__` shim, and all 46 internal
> call sites (44 usages + the definitions) rewritten to `runtime.config.<x>`;
> `webapi.py`'s 5-constant import from `cli` dropped entirely in favor of its own
> already-imported `_runtime.config.<x>` (17 call sites); `tests/conftest.py`'s shared
> `webapi_home` fixture simplified from 5 individual `monkeypatch.setattr(webapi, ...)`
> calls to one `monkeypatch.setattr(runtime, "config", Config(home))`; 8 loose
> `test_cli.py` sites that patched a `cli.X` constant WITHOUT also patching
> `runtime.config` fixed (found by grepping for exactly this pattern before touching
> anything — see Finding B below for why that grep mattered, and for a count
> correction to this number); `test_webapi.py`'s
> `scout_home` fixture and 2 `post_monitor_pause/resume` assertions migrated off
> `webapi.KAGE_HOME` (which no longer exists as an attribute at all post-migration).
>
> **Finding B — real, but its severity was overstated in an earlier draft of this
> report; corrected here by an independent subagent cold review.** `test_vec_search_
> respects_project_partition` writes to and reads from a REAL (unmocked) ChromaDB at a
> test-controlled temp path; before the fix it patched `cli.CHROMA_DIR` directly, which
> is exactly the kind of patch that goes silently dead the moment `_get_chroma()`'s
> internals are rewritten to read `runtime.config.chroma_dir` instead. The first draft
> of this report claimed this would have made the test "silently start reading the
> developer's actual `~/.kage/chroma`" — **that's wrong.** `tests/conftest.py`'s
> pre-existing autouse `_isolate_kage_home` fixture (shipped since Cycle 48, unrelated
> to this step) already re-points `runtime.config` at an isolated tmp dir before
> *every* test in the suite runs. So the real, verified failure mode is: `_get_chroma()`
> would have resolved to that *other*, still-isolated autouse tmp dir — mismatched
> against the specific tmp dir this test itself wrote real ChromaDB data into — producing
> a hard, loud **test failure** (wrong/empty results), not a silent real-`~/.kage` data
> leak. The fix (patch `runtime.config` instead of `cli.CHROMA_DIR`, in the same commit
> as the internal rewrite) is equally necessary either way; only the failure-mode
> description was wrong. The other 5 originally-loose sites (4 `_get_chroma` tests + 1
> `_read_section` test) remain harmless in practice as originally assessed — the
> `_get_chroma` tests fully mock `chromadb.PersistentClient` itself (ignoring whatever
> path it's given), and the `_read_section` test's "missing file" assertion holds
> regardless of which home directory is checked — but all were fixed uniformly rather
> than leaving several "safe by luck, for now" patches sitting in the suite. Correction:
> the count of loose sites fixed in `tests/test_cli.py` is **8, not 6** (1
> `_read_section` + 5 `_get_chroma` + 1 `_vec_search` + 1 `_search_handles_missing_
> markdown`) — an earlier draft of this report undercounted by 2.
>
> **Finding D (from the same independent review) — one external call site this report
> initially missed, and one now-vestigial patch left as a deliberate deferral.**
> `src/kage/mcp_server.py:373` reads `_cli.KAGE_HOME` twice via dotted attribute access
> (`from kage import cli as _cli`, per B6) — a real external reader this report's
> account of "which modules touch these constants" never enumerated. Functionally
> fine: dotted external access is exactly the case PEP 562 `__getattr__` DOES
> intercept, so it resolves live from `runtime.config.home` same as any other external
> reader; nothing to fix. Separately: `tests/test_cli.py`'s shared `_patch_home` helper
> (used by many tests, including the 4 bare `cli.DB_PATH` reads at lines 663/679/689/
> 3079) still does the old bare `monkeypatch.setattr(cli, attr, val)` for all 6 names
> in addition to patching `runtime.config` — those bare patches are now dead weight for
> cli.py's own behavior (which reads `runtime.config` directly) and exist only to keep
> those few legacy bare-read call sites passing; they're also the reason
> `test_path_attrs_getattr_shim_tracks_runtime_config` needs its `monkeypatch.delattr`
> workaround at all (see Finding C). Left as-is deliberately — dropping them is a real
> but separate cleanup, out of scope for this step; noted here for whoever executes a
> later step so it isn't rediscovered from scratch.
>
> **Finding C (found while writing this step's own regression test, not by the pitch or
> prior review rounds) — pytest's `monkeypatch` and a PEP 562 module `__getattr__`
> interact badly.** `monkeypatch.setattr(cli, "KAGE_HOME", val)` followed by teardown
> does NOT restore "no attribute, fall through to `__getattr__`" — it restores
> `cli.__dict__["KAGE_HOME"]` to a **snapshotted value** (whatever `runtime.config.home`
> was at the moment of the *first* such patch), because `hasattr(cli, "KAGE_HOME")` is
> `True` via `__getattr__` even before anything ever patches it, so monkeypatch believes
> the attribute already existed and restores by value instead of by `delattr`. Confirmed
> with a standalone repro against `_pytest.monkeypatch.MonkeyPatch` directly (see the
> session transcript). Net effect: the *first* test in a pytest session that patches one
> of these 6 names permanently poisons it in `cli.__dict__` for every later test that
> reads it without repatching — defeating the shim's live-tracking silently, for the
> rest of that session only. **Zero production impact** (nothing in real `kage` usage
> ever monkeypatches itself) and zero impact on any of the 1480 pre-existing tests
> (every one of them that reads a `cli.X` path constant already explicitly patches it
> first, so none of them were ever relying on the dynamic fallback). The one test that
> tries to prove the shim's live-tracking directly
> (`test_path_attrs_getattr_shim_tracks_runtime_config`) has to clear any inherited
> poisoning first via `monkeypatch.delattr(cli, name, raising=False)` before it can
> observe genuine `__getattr__` behavior — documented in both the test's own docstring
> and `cli.py`'s `__getattr__` docstring so a future reader doesn't have to
> re-derive this.
>
> **Net:** `1480 → 1486` tests (the safety-net + this step's own regression test), full
> suite green, real `kage doctor`/`status` verified live against the actual `~/.kage`
> after the migration. Doc-currency floor (`tests/test_docs_current.py`) re-satisfied.

> **Step 2 execution report (2026-08-24) — small, clean, as advertised, with one real
> gap the pitch itself never enumerated.** `_connect`'s ENTIRE body was already
> `return runtime.store.connect()` (confirmed via `git show` before touching anything),
> and `store.Store.connect()` already existed — so, unlike Step 1's path constants,
> nothing needed to be ADDED to the substrate module; every caller just needed
> repointing straight at the existing seam.
>
> **Scope actually executed:** `cli.py`'s `_connect` function definition deleted
> outright (no back-compat shim kept, function or otherwise — see the design note
> below for why); all 18 internal call sites in `cli.py` rewritten from `_connect()`
> to `runtime.store.connect()` (a safe blanket `_connect()` → `runtime.store.connect()`
> substring replace, applied only after the definition itself — which also contains
> the literal substring `_connect()` — was removed first, to avoid mangling it into a
> syntax error). `webapi.py` dropped `_connect` from its `from kage.cli import (...)`
> block and its 5 internal call sites migrated to its own already-imported
> `_runtime.store.connect()`. **`mcp_server.py`'s single external `_cli._connect()`
> call (line 356) — a real external reader this pitch's own B6 enumeration never
> listed per-symbol for `engine`/`mcp_server`/`serve`, exactly the same class of gap
> Step 1's cold review caught for `KAGE_HOME`** — migrated to a newly-added
> `from kage import runtime as _runtime` plus `_runtime.store.connect()` (mcp_server.py
> previously imported nothing from `kage.runtime` at all). 2 `test_cli.py` sites that
> `monkeypatch.setattr(cli, "_connect", mock_connect)` to inject a fake connection
> wrapper (testing `forget`'s execute/commit failure paths) migrated to
> `monkeypatch.setattr(runtime.store, "connect", mock_connect)` — patching the seam
> object's bound method directly, the correct migration target per §B7.2's own
> "prefer an existing `runtime.*` seam" precedence rule.
>
> **A live-caught gap the first pass of this step missed: 3 direct `cli._connect()`
> calls in `test_cli.py`** (`test_save_local_only_writes_frontmatter_and_db`,
> `test_save_auto_flags_local_only_from_project_config`,
> `test_save_non_local_project_not_flagged`) that call `cli._connect()` directly to
> inspect DB state after a `_save()`, not via `monkeypatch.setattr`. The original grep
> plan only searched for `monkeypatch.setattr(cli, "_connect"` sites and missed these —
> caught immediately by running the full suite after the first round of edits (3
> failures, `AttributeError: module 'kage.cli' has no attribute '_connect'`), fixed
> with the same blanket substring replace used elsewhere in this step.
>
> **Design note — why no back-compat shim at all, unlike Step 1's path constants.**
> `_connect` is a plain function, not a "constant whose value drifts" — there is no
> live-tracking problem a shim would solve, and (per B7.2's own corrected rule) the
> whole point of "prefer the seam over relocating the coupling" is to make the
> `cli.X` indirection disappear where nothing genuinely needs it anymore. Since both
> of `_connect`'s only two external readers (`webapi.py`, `mcp_server.py`) were
> migrated in the same commit, keeping a shim would have been pure, immediately-dead
> weight. This DOES mean `_connect` drops out of the B6-preserved `_cli.X` surface —
> `tests/test_cli_surface_guard.py`'s `CLI_X_SYMBOLS` (26 → 25) and `WEBAPI_IMPORTS`
> (7 → 6) frozen lists updated in the same commit, and Phase 0's own existence-check
> test (`test_cli_x_symbol_union_present`) caught the omission immediately when it was
> first tried without updating those lists — the safety net built in Phase 0 working
> exactly as intended, not a surprise.
>
> **Net:** 1486/1486 tests passing (no net change in count — this step removes/
> repoints code, it doesn't add or remove test cases), real `kage doctor`/`recall`
> verified live against the actual `~/.kage` after the migration. An independent
> subagent cold review of Step 1 (run before this step started) is what surfaced the
> `mcp_server.py`-enumeration-gap pattern that made catching this step's own
> `mcp_server.py` gap straightforward rather than another missed site.

> **Step 3 execution report (2026-08-24) — the "low risk" label undercounted the real
> test-patch surface by roughly 2.5×, though the production-code side really was as
> small as advertised.** `_config`'s entire body was, like `_connect`, already
> `return runtime.config.data` (confirmed via `git show` before touching anything) —
> the production-code migration was genuinely trivial: 18 internal `cli.py` call
> sites (13× `cfg = _config()`, plus `_cfg = _config()`, `runtime.embed.embed(text,
> _config())`, `_serve.run(_config())`, `_mon._observe_impl(_config())`,
> `_mon._digest_impl(_config())`) rewritten to `runtime.config.data`, the function
> definition deleted outright (no shim, same reasoning as Step 2 — a plain property
> read has no live-tracking problem a shim would solve, and both of its external
> readers were migrated in the same commit), and `mcp_server.py`'s 5 `_cli._config()`
> call sites repointed to `_runtime.config.data` via the `_runtime` import Step 2
> already added. `webapi.py` was confirmed via grep to have **zero** `_config` usage
> — nothing to touch there.
>
> **The real size was on the test side, and this pitch's own B7.1 count (line 221:
> "`_disclosure_gate`/`_config`/`_answer` 14 each") was wrong before this step even
> started** — the actual count, re-grepped fresh rather than trusted from the doc per
> the invariant-enumeration rule, was **36 `cli._config` references across
> `test_cli.py`** (24 monkeypatch/mock.patch injection sites returning a literal fake
> dict, 10 direct `cfg = cli._config()` reads, 2 dedicated `_config`-behavior tests)
> plus 2 more `monkeypatch.setattr("kage.cli._config", ...)` sites in `test_monitor.py`
> — 38 total, not 14. Unlike `_connect` (at most 2 real monkeypatch sites), `_config`
> was being used throughout the suite as a dependency-injection seam for arbitrary
> config dicts, not merely as an accessor — a materially different, larger shape of
> problem than the doc's risk classification implied, though still nowhere near
> Step 6's `_search` cluster scale.
>
> **Migration mechanism chosen for the injection sites:** `runtime.config` is always a
> real `Config` instance in every test (conftest.py's autouse fixture guarantees this),
> and `Config.data` is a read-only `@property` with no setter — so
> `monkeypatch.setattr(runtime.config, "data", {...})` is not legal Python (properties
> without a setter reject instance-attribute assignment). The chosen equivalent,
> applied uniformly at all 24 `test_cli.py` sites and both `test_monitor.py` sites, is
> a **class-level property override**: `monkeypatch.setattr(type(runtime.config),
> "data", property(lambda self: {...}))` for `monkeypatch.setattr(cli, "_config", ...)`
> sites, and `mock.patch.object(type(runtime.config), "data", new_callable=
> mock.PropertyMock, return_value={...})` for the 3 `mock.patch.object` sites — both
> revert cleanly via their respective fixtures' normal teardown, and both affect only
> the single `Config` instance actually live in each test (there is only ever one).
> The 10 direct-read sites (`cfg = cli._config()`) became `cfg = runtime.config.data`;
> the 2 `assert cli._config() == {}` reads became `assert runtime.config.data == {}`.
> The two dedicated tests exercising `_config`'s missing-file/invalid-JSON fallback
> behavior (`test_config_returns_empty_dict_when_file_missing`,
> `...on_invalid_json`) were renamed to `test_config_data_...` and their docstrings/
> section header updated to describe `Config.data` rather than the now-deleted
> `cli._config` — the behavior itself is `Config.data`'s (in `config.py`, untouched by
> this step) and was already correctly covered; only the name of what was being
> asserted needed to change.
>
> **`tests/test_cli_surface_guard.py`'s `CLI_X_SYMBOLS` list dropped `_config`
> (25 → 24)**, same mechanism as Step 2's `_connect` removal — Phase 0's own
> existence-check test caught the omission immediately when first tried without
> updating the list, the safety net working as designed rather than surprising anyone.
>
> **Net:** 1486/1486 tests passing on the first full-suite run after all edits (no
> net change in test count — this step migrates existing test bodies, it doesn't add
> or remove test cases), real `kage doctor` verified live against the actual
> `~/.kage` after the migration.

> **Step 4 execution report (2026-08-24) — the smallest production change of the
> three shim retirements so far, but the largest single test-patch surface: 70 sites
> in one file, not the comment's own claimed "~39."** `_post_json`'s entire body was,
> like `_connect`/`_config`, already `return _http._post_json(url, payload, headers,
> timeout)` (confirmed via `git show`) — and `kage.http._post_json` itself needed
> zero changes; three of its four production consumers (`cloud.py`, `embed.py`,
> `webapi.py`) already imported it directly from `kage.http`, confirmed via grep
> before touching anything, so this step's real production surface was just the two
> stragglers still going through `cli.py`: `cli.py`'s own 4 internal call sites
> (rewritten to `_http._post_json(...)`) and `mcp_server.py`'s 1 external call site
> (`_cli._post_json(...)` → `_http._post_json(...)`, needing a new `from kage import
> http as _http` import mcp_server.py didn't have — the same "external reader nobody
> enumerated per-symbol" gap class Steps 1 and 2's cold reviews both caught, this time
> found directly rather than needing a review pass). `guard.py`'s own `guard._http`
> patch sites (`test_guard.py`) were already correct and untouched by this step —
> confirmed via grep, not assumed.
>
> **The real test-patch count, re-grepped fresh rather than trusted from either the
> doc's table or cli.py's own in-code comment:** 68 `monkeypatch.setattr(cli,
> "_post_json", ...)` sites + 1 single-quote variant + 1 direct `cli._post_json(...)`
> call in `test_cli.py` = 70, not the ~39 the comment at the deleted wrapper's own
> definition site claimed. (A separate cluster of ~4 `cloud._post_json` patches in the
> same file, testing `cloud.py`'s dispatch functions, was already correctly targeting
> `cloud.py`'s own direct `kage.http` import from a prior cycle and is untouched by
> this step — confirmed by reading the surrounding code, not by pattern-matching the
> string alone, since a naive grep for `_post_json` would have conflated the two.)
> Unlike `_config` (a property needing a class-level override) or `_connect` (a bound
> method on a singleton object), `_post_json` is a plain module-level function, so the
> migration was a pure substitution of the patched *object* — `cli` → `cli._http` (the
> existing `from kage import http as _http` binding cli.py already carries) — with
> every site's own fake-response body left untouched, applied as one blanket
> substring replace (`monkeypatch.setattr(cli, "_post_json"` → `monkeypatch.setattr(
> cli._http, "_post_json"`) plus a second pass for the single-quote variant and the
> one direct call. The one dedicated behavioral test (`test_post_json_success_return`,
> exercising the real HTTP-response-parsing logic against a faked `urlopen`) was kept
> in place and repointed to call `cli._http._post_json(...)` directly, with its
> docstring updated to note the retirement rather than silently going stale.
>
> **`tests/test_cli_surface_guard.py`'s `CLI_X_SYMBOLS` dropped `_post_json`
> (24 → 23)**; `WEBAPI_IMPORTS` needed no change — confirmed via grep that `webapi.py`
> never imported `_post_json` from `cli` at all (it already had its own direct
> `kage.http` import), so unlike Steps 2 and 3 there was nothing to drop from that
> list this time.
>
> **Net:** 1486/1486 tests passing on the first full-suite run after all edits (no
> net change in test count). Live-verified beyond just `kage doctor` this time,
> since `_post_json` sits directly on the real local-generation HTTP path: `kage ask
> "reply with exactly: OK"` round-tripped through the migrated `_http._post_json`
> call against the actual running Ollama and returned the correct single-word answer.

> **Step 5 execution report (2026-08-24) — three symbols, two real homes, and the
> table row's own "notes.py" destination was wrong for one of them.** All three —
> `_read_body`, `_read_section`, `_new_id` — were, like the prior three shims,
> already pure 2-line forwarders (confirmed via `git show`): `_read_body`/
> `_read_section` to `kage.notes` (which already held the real implementation,
> including frontmatter-stripping and the OSError→"" fallback), but `_new_id`
> forwards to `kage.session._new_id()` — `kage.notes` has no such symbol at all.
> The B7.4 table row's "→ `notes.py` (exists)" destination for all three, inherited
> unchanged through the v1-v4 review rounds, was never actually re-checked
> per-symbol; corrected in the table this step (see above).
>
> **Scope actually executed.** cli.py: all three wrapper `def`s deleted outright (no
> shims — same reasoning as Steps 2-4); 7 internal `_read_body(` call sites and 3
> internal `_read_section(` call sites rewritten to `_notes._read_body(`/
> `_notes._read_section(` (cli.py already imports `notes as _notes`); the 1 internal
> `_new_id()` call site (inside `_save`) rewritten to `_session._new_id()` (cli.py
> already imports `session as _session`). **External readers, re-enumerated fresh
> rather than trusted from any prior list:** `engine.py` had 2 sites
> (`_cli._read_section`/`_cli._read_body`) and needed a new `from kage import notes
> as _notes` import (it had none); `mcp_server.py` had 4 sites (2 matched pairs, not
> the 3 pairs first assumed before grepping) and likewise needed a fresh `from kage
> import notes as _notes` import. `privacy.py` and `retrieval.py` were confirmed via
> grep to already call `_notes._read_body`/`_notes._read_section` directly — zero
> changes needed there. `_new_id` has **no external readers at all** (confirmed via
> repo-wide grep) and was never part of the B6-preserved `_cli.X` surface, so its
> retirement is pure internal cleanup with no test-patch migration attached.
>
> **Test-patch migration — same undercount pattern as every prior step, smaller in
> absolute terms than Steps 3/4 but still real.** Re-grepped fresh: `test_cli.py` had
> 11 `_read_body` monkeypatch sites (8 double-quote object-form, 2 single-quote
> object-form, 1 string-path form — `monkeypatch.setattr("kage.cli._read_body", ...)`,
> a variant none of the prior three steps had encountered) plus 2 `_read_section`
> monkeypatch sites and 4 direct `cli._read_section(...)` calls in dedicated
> behavioral tests (proving the real frontmatter-stripping/slicing/missing-file
> logic — these were repointed to call `notes._read_section(...)` directly rather
> than deleted, same treatment `_post_json`'s one dedicated behavioral test got in
> Step 4). `test_engine.py` had 7 more `_read_body` sites and `test_stream.py` had 2 —
> both needed a fresh `from kage import notes` import added, since neither file had
> ever needed to reach `notes.py` directly before (they'd always gone through
> `cli._read_body`, which is exactly why the migration was necessary: patching
> `cli.X` after `engine.py`'s internal calls move to `_notes.X` would silently stop
> having any effect). All patch-object migrations were pure substring substitutions
> (`cli` → `notes` as the patched target), each site's own fake-return-value body
> left untouched — the same low-complexity mechanism `_post_json` used, since
> `_read_body`/`_read_section` are plain functions, not a property (`_config`'s
> problem) or requiring a fresh import at a new home (they already had one).
>
> **`tests/test_cli_surface_guard.py`'s `CLI_X_SYMBOLS` dropped both `_read_body`
> and `_read_section` (23 → 21)**; `_new_id` was never in that list, so no entry to
> remove for it. `SCOUT_IMPORTS`/`WEBAPI_IMPORTS` needed no change — neither symbol
> was ever in either list (confirmed via grep).
>
> **Net:** 1486/1486 tests passing on the first full-suite run after all edits (no
> net change in test count). `kage doctor` and a live `kage ask` empty-context
> round-trip against real Ollama both verified post-migration; the deeper
> retrieval-path behavior (frontmatter stripping, char-offset slicing, missing-file
> handling) is covered by the 4 dedicated `notes._read_section` tests migrated in
> this same step, which exercise real file I/O against a temp directory rather than
> a mock — writing a throwaway note into the real `~/.kage` store for a manual smoke
> test was deliberately skipped as unnecessary given that coverage already existed.

> **Step 6a execution report (2026-08-24) — the first slice of the pitch's own
> HIGHEST-risk step, scoped narrower than the table row names but the row itself
> undercounted its own leaf cluster.** The table lists 6a as "`_rrf_fuse`+`_rerank`",
> but `retrieval.py` (and cli.py's re-export layer) actually holds **five** tightly
> coupled leaf symbols, not two: `_rrf_fuse`, `_rerank`, `_get_reranker` (a third
> 2-line forwarder the table never named), plus `_RERANK_POOL` (a plain `int`
> re-export, value 25, never reassigned at runtime — confirmed via grep, so unlike
> Step 1's path constants this snapshot carried no staleness risk) and
> `_reranker_cache` (a **shared mutable list reference**, not a value snapshot —
> `cli._reranker_cache is _retrieval._reranker_cache`, so mutating either name
> mutated the same object; its own in-code comment already said as much). All five
> were folded into 6a rather than leaving cli.py with a half-migrated remnant of one
> subsystem — confirmed via repo-wide grep that **none of the five have any external
> reader outside cli.py/retrieval.py** (no engine.py/mcp_server.py/webapi.py/scout.py
> changes needed, unlike every step so far).
>
> **Scope actually executed:** all five wrapper defs/re-export lines deleted from
> cli.py outright; 7 internal call sites (4× `_rerank(`, 1× `_rrf_fuse(`, 2×
> `_RERANK_POOL`) inside `_search` rewritten to `_retrieval._rerank(`/
> `_retrieval._rrf_fuse(`/`_retrieval._RERANK_POOL`. One self-inflicted bug caught
> immediately by the IDE's own live diagnostics mid-edit, before the test suite even
> ran: a blanket `_RERANK_POOL` → `_retrieval._RERANK_POOL` substring replace also
> matched inside the re-export definition line itself
> (`_RERANK_POOL: int = _retrieval._RERANK_POOL`), corrupting it into
> `_retrieval._RERANK_POOL: int = _retrieval._retrieval._RERANK_POOL` — caught by a
> "Cannot annotate non-self attribute" type error the instant the edit landed, fixed
> by deleting the (by-then-dead) re-export line entirely rather than patching the
> corruption, since nothing needed it to exist anymore. Same failure class Steps 2-5
> already guard against (delete the def/re-export line *before* the blanket
> substring replace, never after) — this time the definition line wasn't a `def`
> containing the target substring in a *callable* position, it was a value
> re-export containing it in a *value* position, a variant the established
> discipline hadn't specifically named before.
>
> **Test migration:** `test_cli.py` needed a fresh `from kage import ... retrieval
> ...` import (not there before). 26 sites migrated from `cli` to `retrieval` as the
> patched/called target: 13× `cli._reranker_cache[...]` (list-index reads/writes on
> the shared object — correct either way since it's the same list, but migrated for
> consistency and because `cli._reranker_cache` no longer exists once the re-export
> line is gone), 3× `cli._get_reranker()`, 4× direct `cli._rerank(...)` calls in
> dedicated behavioral tests, 3× `mock.patch.object(cli, "_rerank", ...)` and 1×
> `mock.patch.object(cli, "_rrf_fuse", ...)` (both testing `cli._search`'s own
> dispatch logic — these needed migrating because `_search`'s internals now call
> `_retrieval._rerank`/`_retrieval._rrf_fuse` directly, so a patch left on `cli`
> would have gone silently inert), and 2× direct `cli._rrf_fuse(...)` calls in
> dedicated fusion-correctness tests. None of these symbols were ever in
> `tests/test_cli_surface_guard.py`'s `CLI_X_SYMBOLS`/`SCOUT_IMPORTS`/
> `WEBAPI_IMPORTS` frozen lists (confirmed via grep before starting), so that file
> needed no changes this step — the first step in this cycle where that's been true.
>
> **Net:** 1486/1486 tests passing on the first full-suite run after all edits. Live
> verification took an unplanned detour: `kage recall`/`kage doctor` against the
> real `~/.kage` store returned "No matches" for queries known to hit real content,
> which briefly looked like a regression — traced with a `git stash`/`stash pop`
> round-trip to confirm the identical "No matches" result already existed at HEAD
> *before* this step's changes (a pre-existing identity-wall/tagging state issue in
> the real personal store, entirely unrelated to this refactor and out of scope for
> it). Live verification instead ran directly against `kage.retrieval`:
> `_rrf_fuse`'s dedup-and-fusion behavior, `_get_reranker()`'s real
> not-installed-fallback path, and `_rerank`'s real fallback-when-no-model path all
> confirmed working correctly post-migration.
>
> **One real issue from the independent cold review, fixed before commit:** deleting
> the two re-export lines left only 1 blank line before `def _save` where ruff's
> `I001` (Cycle 56's CI-gated import-sort/formatting check) wants 2 — `git
> stash`-verified as a genuine regression, not pre-existing (HEAD has exactly 1
> unrelated pre-existing `I001` at the `http` import; the working tree briefly had
> 2). Fixed with a single blank line; `uvx ruff check src/kage/cli.py` now shows only
> the same pre-existing error HEAD already had, and the full suite re-ran green
> (1486/1486) after the fix.

> **Step 6b execution report (2026-08-24) — the table's own destination for this
> symbol was wrong, the same class of gap Step 5 found for `_new_id`.** cli.py's
> `_allowed_note_ids(identity, project)` was a real 3-line function (confirmed via
> `git show`) — `from kage import identity as _id; return
> runtime.store.allowed_note_ids(_id.active_group(identity), project)` — combining
> two existing seams (`identity.active_group`, `runtime.store.allowed_note_ids`).
> **`retrieval.py` has no `_allowed_note_ids` symbol at all** (confirmed via grep) —
> unlike every prior symbol in this cycle, there was no single existing module
> holding the real implementation to repoint callers at.
>
> **Design choice: a new function in `identity.py`, not 3 inlined call sites.**
> Inlining `runtime.store.allowed_note_ids(_id.active_group(identity), project)` at
> each of cli.py's 3 internal call sites would have duplicated 2 lines of real
> combining logic three times — against this project's own "three similar lines is
> better than a premature abstraction" guidance in spirit, but this isn't three
> similar lines, it's the same two lines of logic copy-pasted, which is different.
> `identity.py` already owns `active_group` and already uses the identical
> lazy-import-`runtime`-to-avoid-circular-deps pattern twice (`_stores_dir`,
> `save_identities`) — so a new `identity.allowed_note_ids(label, project)`,
> following that same established local-import convention, keeps the combining logic
> in exactly one place and fits the module's existing shape. Named without a leading
> underscore, matching every other symbol already in `identity.py`
> (`load_identities`, `active_group`, `resolve_write_identity`, etc. — all public,
> no underscore prefix; the underscore was cli.py's own internal-function
> convention, not a property of the real function).
>
> **Scope actually executed:** new `identity.allowed_note_ids` added; cli.py's
> wrapper deleted outright; its 3 internal call sites (`_search_fts`, `_search_vec`,
> the `list` command) each gained a local `from kage import identity as _id` import
> (matching cli.py's own established convention — `identity` is imported locally 13
> times in this file at HEAD, one of which is the retired `_allowed_note_ids`
> wrapper's own body, so the count genuinely elsewhere (outside the function this
> step deletes) is 12, not 13 — corrected here after the cold review caught the
> off-by-one. Never at module level either way, and this was true before this step;
> confirmed there's no actual circular-import constraint forcing that pattern, it's
> simply the file's existing style, so a 3rd instance of it here is consistency, not
> a new precedent) and now call `_id.allowed_note_ids(identity,
> project)`. Confirmed via repo-wide grep: zero external readers of
> `_allowed_note_ids` anywhere outside cli.py — no engine.py/mcp_server.py/
> webapi.py/scout.py involvement, the second consecutive sub-step where that's true.
>
> **Test migration:** 29 sites in `test_cli.py` (14 `monkeypatch.setattr(cli,
> "_allowed_note_ids", ...)` patches, 15 direct `cli._allowed_note_ids(...)` calls in
> dedicated identity-wall-invariant behavioral tests) migrated to target
> `kage_identity` — the module's existing import alias in this file (`from kage
> import identity as kage_identity`, already present, no new import needed). Also
> updated Phase 0's own dedicated effectiveness test,
> `test_allowed_note_ids_patch_reaches_search_vec` in
> `tests/test_cli_surface_guard.py` — this is precisely the "effectiveness rot"
> class that file's own module docstring names as its second failure mode (a
> re-export shim satisfying `hasattr()` after the real monkeypatch point has moved
> elsewhere): the test's patch target moved from `cli` to the new `identity` import,
> and its docstring/assertion messages were rewritten to describe the real seam
> rather than silently going stale describing an architecture that no longer
> exists. `_allowed_note_ids` was never in any of `CLI_X_SYMBOLS`/`SCOUT_IMPORTS`/
> `WEBAPI_IMPORTS` (confirmed via grep), so no frozen-list changes needed.
>
> **Net:** 1486/1486 tests passing on the first full-suite run after all edits.
> `uvx ruff check` shows only the same 1 pre-existing error HEAD already had (no new
> lint regression this time — the Step 6a blank-line lesson was applied proactively
> during this step's edits). `kage doctor` clean; a direct
> `identity.allowed_note_ids('personal', None)` call and a live `kage list --limit
> 3` both executed correctly post-migration (the latter correctly reported "Nothing
> saved yet" — the same pre-existing real-data identity-tagging state Step 6a's
> investigation already traced and ruled out as unrelated to this refactor, not a
> new regression).

> **Step 6c execution report (2026-08-25) — the first sub-step with a genuine move,
> not a re-export retirement.** Unlike every leaf symbol in 6a/6b, `retrieval.py` had
> no `_search_fts` at all (confirmed via grep before starting) — the pitch's "→
> `retrieval.py` (exists)" destination was correct here, but this time because the
> destination module already existed for OTHER reasons (it holds `_rrf_fuse`/
> `_rerank`/`_get_reranker`), not because it already held this function. cli.py's
> `_search_fts` was a real 30-line implementation (confirmed via `git show`): builds
> an FTS5 MATCH query from the split query terms, resolves the identity-wall allow-set
> via `identity.allowed_note_ids` (the function Step 6b just built), and executes
> against `runtime.store.connect()`.
>
> **Scope actually executed:** the full function body moved into `retrieval.py`
> byte-for-byte, placed before `_rrf_fuse` (its natural reading order — a search
> function producing candidate rows, followed by the fusion/rerank functions that
> consume them). `retrieval.py` gained two new module-level imports it didn't have
> before — `from kage import identity as _identity` and `from kage import runtime`
> (both confirmed circular-import-safe: `runtime.py` doesn't import `retrieval`,
> `identity.py` has zero kage imports at module level) — matching this repo's
> dominant conventions (`from kage import runtime` bare, no alias, per 9 other
> modules; `from kage import identity as _identity`, per 3 other modules), and
> consistent with `retrieval.py`'s own existing style of aliasing cross-module
> imports with an underscore (`notes as _notes`). The function kept its underscore
> prefix in its new home, matching `retrieval.py`'s existing symbols (`_rrf_fuse`,
> `_get_reranker`, `_rerank` are all private-by-convention here, unlike
> `identity.py`'s public-naming convention Step 6b followed) — the naming
> convention is home-module-specific, not a blanket rule. cli.py's own copy deleted
> outright; its 2 internal call sites (inside `_search`'s FTS-only and hybrid-fusion
> branches) repointed to `_retrieval._search_fts(...)`. Confirmed via grep: zero
> external readers of `_search_fts` anywhere outside cli.py — no engine.py/
> mcp_server.py/webapi.py/scout.py involvement, the third of five 6-sub-steps where
> that's held true (6b and this one; 6a needed none either).
>
> **Test migration:** 19 sites in `test_cli.py` — 11 `monkeypatch.setattr(cli,
> "_search_fts", ...)` + 3 `mock.patch.object(cli, "_search_fts", ...)` (both testing
> `cli._search`'s own dispatch/fusion logic, needing migration since `_search`'s
> internals now call `_retrieval._search_fts` directly) + 5 direct `cli._search_fts(
> ...)` calls in dedicated behavioral tests exercising the real FTS5
> query/identity-wall-integration logic against a real temp SQLite DB — all
> repointed to `retrieval` as the target, using the `retrieval` import Step 6a
> already added to this file (no new import needed this step). `_search_fts` was
> never in `test_cli_surface_guard.py`'s frozen lists and no other test file
> references it (confirmed via grep), so no further test-file changes needed.
>
> **Net:** 1486/1486 tests passing on the first full-suite run after all edits.
> `uvx ruff check src/kage/cli.py src/kage/retrieval.py` shows only the same 1
> pre-existing error at the `http` import — no new regression, the Step 6a
> blank-line lesson (verify blank-line count around every deletion site before
> moving on) applied proactively again. `kage doctor` clean; a direct
> `retrieval._search_fts(...)` call executed correctly against the real store,
> returning `[]` for a query/identity combination with no matching allowed notes —
> the same pre-existing sparse `memory_identities` tagging state already documented
> in Step 6a's execution report, not a new issue, and not worth re-diagnosing here
> given the migrated tests already cover the real logic against a controlled DB.

> **Step 6d execution report (2026-08-25) — same shape as 6c (a genuine ~40-line
> move, `retrieval.py` didn't have this symbol before), plus one new architectural
> decision this cycle hadn't needed yet: a real, deliberate call-back from
> `retrieval.py` into `cli.py`.** `cli._search_vec` resolves the identity-wall
> allow-set, then calls `_get_chroma()` (still in cli.py) to get a live ChromaDB
> collection, queries it, deduplicates chunks by note_id keeping the
> lowest-distance match, and returns 8-tuples. Confirmed via `git show` this was a
> real 41-line function (def + body), not a shim.
>
> **Why `_get_chroma` did NOT move with it.** `_get_chroma` has 5 OTHER internal
> cli.py callers beyond `_search_vec` (`_save`, `reindex`, `forget`, etc. — confirmed
> via grep, corrected from an initial miscount of 6 caught by the cold review) and
> **73 of its own test-patch sites** — a separate migration on a scale comparable to
> this entire Step 6 cluster, never named anywhere in the B7.4 table.
> Folding it into 6d would have silently tripled this sub-step's real scope; leaving
> it in cli.py keeps 6d narrowly scoped to the one symbol the table actually names.
> This means `retrieval._search_vec` must call back into `cli.py` — the reverse of
> every other direction this cycle has moved in. Handled with a **lazy** `from kage
> import cli as _cli` inside the function body (not at `retrieval.py`'s module
> level, which would deadlock: `cli.py` already imports `retrieval` at ITS module
> level, so a matching module-level import the other way would create a genuine
> unresolvable cycle). By the time `_search_vec` is actually *called*, both modules
> are already fully loaded — confirmed live, not just reasoned about: `from kage
> import cli, retrieval` succeeds, and a real call to `retrieval._search_vec` with a
> correctly-dimensioned (768-float) embedding against the actual `~/.kage` ChromaDB
> collection returned real results end-to-end (`_get_chroma()` → real
> `vector.collection` → real chromadb query), proving the call-back path is live,
> not just importable. **This residual coupling is flagged here explicitly as a
> known, deliberate scope boundary** — `_get_chroma`'s own eventual move (not
> currently in this cycle's plan) would close the loop and let this lazy import be
> deleted; it is not a regression or an architecture violation today, since cli.py
> was always going to remain a real module in this system, just a thinner one.
>
> **Scope actually executed:** function moved byte-for-byte into `retrieval.py`
> (right after `_search_fts`), with two changes beyond `_get_chroma`'s new lazy
> import: the identity-wall resolution now uses the module-level `_identity` import
> Step 6c already added (no new local import needed, unlike `_search_fts`'s
> equivalent change) — everything else (the ChromaDB `where`/`count`/`query` calls,
> the dedup-by-note_id loop, the 8-tuple return shape) is unchanged. cli.py's copy
> deleted outright; its 1 internal call site (inside `_search`'s `run_vec` closure)
> repointed to `_retrieval._search_vec(...)`. Confirmed via grep: zero external
> readers of `_search_vec` outside cli.py/retrieval.py.
>
> **Test migration:** 21 sites in `test_cli.py` (7 `monkeypatch.setattr(cli,
> "_search_vec", ...)` + 1 `mock.patch.object` + 13 direct `cli._search_vec(...)`
> calls in dedicated behavioral tests) repointed to `retrieval`. **Deliberately left
> unchanged**: every `monkeypatch.setattr(cli, "_get_chroma", ...)` site in those
> same tests — `_get_chroma` never moved, so its patch target is still correctly
> `cli`, and (per the live call-back check above) `retrieval._search_vec`'s lazy
> `_cli._get_chroma()` reference resolves to that same patched module attribute at
> call time. Also updated Phase 0's own effectiveness test in
> `test_cli_surface_guard.py` (`test_allowed_note_ids_patch_reaches_search_vec`) —
> its two direct `cli._search_vec(...)` calls became `retrieval._search_vec(...)`,
> its docstring rewritten to describe the new home AND to explicitly call out that
> the still-`cli`-targeted `_get_chroma` patch is itself proof the lazy call-back
> path is genuinely live, not merely present — the exact "effectiveness rot"
> discipline this file exists to enforce, applied to the new cross-module coupling
> this step introduced, not just the symbol that moved. `_search_vec` was never in
> any of `CLI_X_SYMBOLS`/`SCOUT_IMPORTS`/`WEBAPI_IMPORTS`, and no other test file
> references it.
>
> **Net:** 1486/1486 tests passing on the first full-suite run after all edits.
> `uvx ruff check` shows only the same 1 pre-existing error — no new regression.
> `kage doctor` clean; the live 768-dim `retrieval._search_vec` round-trip described
> above is the strongest live verification this cycle has run so far, since it
> incidentally proves the new cli.py call-back path end-to-end against the real
> ChromaDB collection, not just that the modules import cleanly.

> **Step 6e execution report (2026-08-25) — the last and largest sub-step of the
> whole `_search` cluster, and the first (only) one with a genuine external reader
> beyond cli.py/retrieval.py: `scout.py`'s import-time binding.** `cli._search` was
> the 40-line hybrid FTS5+vector orchestrator: resolves rerank config, dispatches
> `_search_fts`/`_search_vec` concurrently via `ThreadPoolExecutor`, falls back to
> FTS-only on `OllamaUnavailable`, fuses via RRF, backfills excerpts for vector-only
> hits via `_notes._read_body`, and reranks if configured. Confirmed via `git show`
> this was real, unshimmed logic.
>
> **Scope actually executed.** Moved byte-for-byte to the end of `retrieval.py`
> (after `_rerank`, since it's the top-level orchestrator consuming everything else
> already defined in the file). Every cross-module qualified reference
> (`_retrieval._RERANK_POOL`/`_search_fts`/`_search_vec`/`_rrf_fuse`/`_rerank`)
> became a bare local reference now that all five live in the same module.
> `retrieval.py` gained two new module-level imports: `from concurrent.futures
> import ThreadPoolExecutor` (stdlib, trivial) and `from kage.embed import
> OllamaUnavailable` (the real class, no circularity risk — `embed.py` imports
> neither `cli` nor `retrieval`). `cli._embed()` — the third lazy-call-back
> candidate this cycle, after `_get_chroma` (Step 6d) — did **not** move: 3 other
> internal cli.py callers, 93 of its own test-patch sites (re-grepped fresh, not
> assumed), the same reasoning as Step 6d's `_get_chroma` decision almost exactly.
> Handled identically: a lazy `from kage import cli as _cli` inside `_search`'s
> body, `_cli._embed(query)` inside the `run_vec` closure.
>
> **cli.py cleanup beyond the function itself:** with `_search` gone, `_retrieval`
> and `ThreadPoolExecutor` briefly looked unused — confirmed via grep that all of
> cli.py's own `_retrieval.X` references lived *inside* `_search`, so removing the
> function made the whole import dead everywhere else too... except cli.py's own 3
> internal call sites to `_search` itself (in `list`, `ask`, and one more) still
> need `_retrieval._search(...)`, so `_retrieval` stays imported for that. **A real
> self-inflicted near-miss caught before it went anywhere**: an early pass removed
> the `_retrieval` import based on a grep run *before* those 3 call sites had been
> repointed from bare `_search(` to `_retrieval._search(` — caught immediately by
> the IDE's live "Could not find name `_retrieval`" diagnostics the moment the
> (correct, still-needed) import was deleted, restored in the same edit pass before
> any test ran. `ThreadPoolExecutor` genuinely had zero remaining cli.py uses and
> was removed for real.
>
> **External readers — the one genuinely new kind of change in this whole cluster.**
> `engine.py` (1 site) and `mcp_server.py` (3 sites) each gained a `from kage import
> retrieval as _retrieval` import and had their `_cli._search(...)` calls repointed
> to `_retrieval._search(...)`. **`scout.py`'s `from kage.cli import _disclosure_gate,
> _search`** — the import-time binding the pitch doc named specifically for this
> step — split into `from kage.cli import _disclosure_gate` (unchanged home) plus a
> new `from kage.retrieval import _search` (alphabetically placed after `kage.pii`,
> matching the block's existing per-module ordering). Confirmed live:
> `import kage.scout; kage.scout._search` resolves to the real function.
> `webapi.py`/`serve.py` confirmed via grep to have zero `_search` usage.
>
> **Test migration — the largest single-symbol test surface in this entire cycle,
> and the one place a real gap slipped through the first pass.** Re-grepped fresh:
> `test_cli.py` had **100** sites (77 double-quote + 5 single-quote
> `monkeypatch.setattr(cli, "_search", ...)` + 18 direct `cli._search(...)` calls),
> all migrated to target `retrieval`. **A real gap: the first migration pass missed
> a fourth patch *shape* entirely** — 5 sites using pytest's string-path form,
> `monkeypatch.setattr("kage.cli._search", ...)`, inside `TestChatCommand` — a
> variant none of Steps 1-6d's `_search`-cluster symbols had used, so no prior grep
> pattern in this cycle had ever needed to check for it. This was NOT caught by
> static review; it was caught by the full test suite itself, which is exactly what
> that step of the workflow is for: 5 real `AttributeError: 'module' object at
> kage.cli has no attribute '_search'` failures on the first full-suite run,
> immediately traced to the missing pattern via a fresh grep for
> `"kage\.cli\._search"` across all test files, fixed with the same blanket
> substring replace, and confirmed via a repo-wide sweep that no other search-cluster
> symbol (across all of Steps 1-6e) has this string-path variant still targeting
> `cli` for something that actually moved. `test_engine.py` (18 sites) and
> `test_stream.py` (4 sites) each needed a fresh `retrieval` import and the same
> `cli`→`retrieval` migration for their `_search` patches (both files' internals
> now reach `_search` via `engine.py`, which itself now calls `_retrieval._search`).
> `tests/eval_retrieval.py` (5 direct calls) — **not part of the collected pytest
> suite** (`testpaths = ["tests"]`, but pytest's default `python_files` pattern
> only matches `test_*.py`/`*_test.py`, and this file is named `eval_retrieval.py`
> — confirmed via `grep "python_files" pyproject.toml` returning nothing, i.e. no
> override) — migrated anyway for correctness (a syntax-parse check confirmed it
> still parses cleanly), since it would otherwise silently break the moment anyone
> next tries to run it directly. `tests/test_scout.py`'s 5 `monkeypatch.setattr(scout,
> "_search", ...)` sites (corrected from an initial miscount of 8, caught by the cold
> review) needed **zero changes** — `scout.py` binds `_search` as its
> own local name at import time, so patching `scout._search` directly was already
> correct regardless of which module `_search`'s real home is, and stays correct
> after this move.
>
> Phase 0's own effectiveness test, `test_embed_patch_reaches_search` in
> `tests/test_cli_surface_guard.py`, had its own docstring predict this exact move
> word-for-word ("If `cli._search` ever moves to another module (Step 6 in the
> pitch), this test starts failing the moment the move happens without also
> migrating the patch target") — updated to call `retrieval._search(...)` while
> deliberately leaving its `cli._embed`/`cli._get_chroma` patches untouched (neither
> moved), docstring rewritten to explain why. A **new** existence-check test,
> `test_scout_retrieval_import_surface_present` (with a new frozen
> `SCOUT_RETRIEVAL_IMPORTS = ["_search"]` list), was added to keep watching scout's
> *new* direct-import surface the same way `test_scout_import_surface_present`
> already watches its (now `_disclosure_gate`-only) import from `cli` — closing
> what would otherwise have been a silent coverage gap for the exact kind of drift
> this whole test file exists to catch. `CLI_X_SYMBOLS` dropped `_search` (21 → 20);
> `SCOUT_IMPORTS` dropped `_search`, leaving `["_disclosure_gate"]`.
>
> **Doc-sync fallout:** the one new test function added a real test to the suite
> (AST-counted total 1483 → 1484, 37 files unchanged), tripping
> `tests/test_docs_current.py`'s enforced README.md/CLAUDE.md sync checks —
> exactly the mechanism `.claude/skills/release-ritual` describes as the
> "enforcement floor." Fixed: README.md's tree entry for `test_cli_surface_guard.py`
> (6 → 7 tests, repositioned in the count-descending tree) and its totals line, plus
> CLAUDE.md's test-count line, both updated to 1484.
>
> **Net:** 1487/1487 tests passing (pytest's own `--collect-only` count, inflated by
> parametrization beyond the 1484 AST-def-count `test_docs_current.py` actually
> checks — both numbers independently confirmed, not conflated). `uvx ruff check`
> across all 5 touched production files shows only the single pre-existing error.
> `kage doctor` clean; a live `kage ask "reply with exactly: OK"` round-tripped
> through the fully-migrated `retrieval._search` orchestrator end-to-end (hybrid
> dispatch, the lazy `_cli._embed` call-back, fallback logic, all of it) against
> real Ollama and returned the correct answer — **this closes all of Step 6
> (6a-6e), the pitch's own declared HIGHEST-risk step, with every sub-step
> independently cold-reviewed and committed.**

> **Step 7 execution report (2026-08-25) — four real symbols across two
> destination modules (one brand new), plus two constants the table never
> named, plus a self-caught design mistake mid-step.** The table names 3
> symbols; the real cluster had 6: `_call_cloud` (3 lines) and `_call_cloud_chat`
> (5 lines, confirmed real not a shim) both dispatch to `runtime.cloud.complete`;
> `_ollama_chat_payload` (17 lines) builds the shared Ollama `/api/chat` payload;
> `_answer` (36 lines) is the local-vs-cloud answer generator; `_LOCAL_SYSTEM_PROMPT`
> and `_CHAT_SYSTEM_PROMPT` are string constants `_answer`/`_ollama_chat_payload`
> default to or accept. `_call_cloud` was folded in even though the table's list
> didn't name it, because it's a 1-line forward to `_call_cloud_chat` AND has a
> real external reader (`mcp_server.py`) — the same "tightly-coupled unnamed
> sibling" pattern Step 6a hit with `_get_reranker`.
>
> **Destinations, decided by what the code actually does, not by symbol
> grouping:** `_call_cloud`/`_call_cloud_chat` → `cloud.py` (which already existed,
> and whose own module docstring had *already* predicted this exact move: "cli
> re-exports `CloudError` + `DEFAULT_PROVIDERS` and forwards `_call_cloud_chat`/
> `_call_cloud` to `runtime.cloud.complete()`" — pure cloud-dispatch logic, no
> local-answer concern). `_ollama_chat_payload`/`_answer`/both system-prompt
> constants → a genuinely new `src/kage/answer.py` (the table's own suggested
> name) — these are about generating an answer from either source, a different
> concern than raw cloud transport, and `answer.py` needed to import `cloud.py`
> for `_answer`'s cloud branch anyway. `_call_cloud`/`_call_cloud_chat` kept
> their underscore prefix in `cloud.py`, matching that module's existing
> `_dispatch_claude`/`_dispatch_openai_compat`/etc. private-helper convention
> (its *public* symbols — `CloudClient`, `register_provider_type` — are the
> registration API, a different tier).
>
> **Circular-import handling, now the third and fourth instances of the same
> established pattern (Steps 6d/6e):** `runtime.py` imports `CloudClient` from
> `cloud.py` at module level, so `cloud.py` cannot import `runtime` at ITS
> module level without a genuine cycle — `_call_cloud_chat` lazily imports
> `runtime` inside its own body instead. Separately, `cli.py`'s `_write_audit`
> (11 other internal callers, 6 test-patch sites — its own future migration,
> not part of this step) stays in cli.py, so `_answer`'s ollama branch (which
> logs a context-window-filled event) reaches it via a lazy `from kage import
> cli as _cli` inside `_answer`'s body — the same shape as `_get_chroma` (6d)
> and `_embed` (6e), now clearly an established idiom rather than a one-off.
> `answer.py` itself needed no lazy imports for `cloud`/`http`/`embed` — none of
> those import `cli` or `answer` back, confirmed via grep before writing the
> module.
>
> **A real design mistake caught and reversed before it left this step.** The
> first pass kept `_call_cloud`/`_call_cloud_chat`/`_answer`/`_ollama_chat_payload`/
> both prompts as **module-level value aliases** in cli.py (e.g. `_answer =
> _answer_mod._answer`) rather than deleting them outright — a pattern no
> other step in this cycle has used, and one that would have silently
> reintroduced the exact indirection this whole refactor exists to remove
> (a test patching `cli._answer` would still work for cli.py's *own* internal
> callers, since Python resolves a bare global name through the module's
> `__dict__` at call time, but it would quietly diverge from every other
> step's discipline of moving the test surface to the real owning module).
> Caught by re-reading the diff before running anything, reversed in the same
> pass: the aliases were deleted, and cli.py's own 3 internal call sites
> (`_call_cloud` × 2, `_answer` × 1) were repointed to `_cloud._call_cloud(...)`
> / `_answer_mod._answer(...)` like every other step.
>
> **A second, real gap that DID require the full suite to catch — two
> functions passed as bare callback REFERENCES, not calls.** `_call_cloud` is
> passed by name (not invoked) to `run_librarian_learning_pass`/
> `run_learning_pass` at two call sites — a shape no earlier step's `grep
> "_call_cloud("` (parenthesis-anchored) could ever match, since there's no
> paren. Ruff's own `F821 Undefined name` check caught both immediately once
> the definition was deleted, fixed by passing `_cloud._call_cloud` instead.
> Worth naming as a fourth patch/reference *shape* this cycle has now hit,
> alongside the string-path monkeypatch form 6e found: object-attribute calls,
> object-attribute patches, string-path patches, and now bare reference-passing.
>
> **A third gap, caught only by the full suite itself (not ruff, not grep):**
> 4 single-quote object-form monkeypatch sites — `monkeypatch.setattr(cli,
> '_answer', ...)` — survived the first migration pass because every prior
> grep in this step checked double-quote and string-path forms but not the
> single-quote *object*-form variant specifically for `_answer` (6e's own
> single-quote check had been for a different symbol). 4 real `AttributeError`
> failures on the first full-suite run, found via a fresh single-quote-specific
> grep, fixed identically to the other 76 sites.
>
> **Test migration, final tally in `test_cli.py`:** `_call_cloud`
> (39 double-quote + 1 single-quote monkeypatch + 18 direct calls = 58),
> `_call_cloud_chat` (1 monkeypatch + 2 direct calls = 3), `_answer` (5
> double-quote + 4 single-quote monkeypatch + 9 direct calls + 5 string-path =
> 23) — 84 sites total, all migrated to target `cloud`/`answer` respectively
> (a fresh `answer` import added; `cloud` was already imported).
> `_ollama_chat_payload` has zero direct test-patch sites in `test_cli.py` — only
> exercised indirectly through `_answer`. `test_engine.py`'s 13 `_answer`
> monkeypatch sites (engine.py's internals now call `_answer_mod._answer`/
> `_answer_mod._ollama_chat_payload` directly) migrated the same way, with a
> fresh `answer` import. `test_stream.py` had zero real hits (its `answer_stream`/
> `answer_once` name matches were engine.py's own unrelated functions, confirmed
> by reading each site, not just grep-matching the substring "answer").
> `tests/test_cli_surface_guard.py`'s `CLI_X_SYMBOLS` dropped `_CHAT_SYSTEM_PROMPT`,
> `_answer`, `_call_cloud`, `_ollama_chat_payload` (20 → 16); `SCOUT_IMPORTS`/
> `WEBAPI_IMPORTS`/`SCOUT_RETRIEVAL_IMPORTS` needed no change (none ever
> referenced these symbols). `_LOCAL_SYSTEM_PROMPT`/`_CHAT_SYSTEM_PROMPT` have
> zero test-patch sites anywhere (only ever read as plain string constants,
> confirmed via repo-wide grep).
>
> **Net:** 1487/1487 tests passing (pytest's collect-count; AST-def count
> unchanged at 1484 since no test functions were added or removed this step —
> purely migration). `uvx ruff check` across all 5 touched production files
> shows only the single pre-existing `I001`, re-confirmed against HEAD via
> `git stash` to rule out a new regression at the (slightly larger, now
> 3-line) `# noqa: E402` import block. `kage doctor` clean; a live `kage ask
> "reply with exactly: OK"` round-tripped through the fully-migrated
> `answer._answer` local-Ollama branch end-to-end and returned the correct
> answer. The cloud-dispatch branch (`cloud._call_cloud_chat`) was not
> exercised with a real paid API call in this verification pass — its
> dispatch logic is covered by the extensive existing behavioral test suite
> (58+ `_call_cloud`/`_call_cloud_chat` test sites, now all passing against
> the new location) rather than a live production API round-trip, consistent
> with how this cycle has avoided incurring real external costs for
> verification wherever a real test suite already covers the same logic.
>
> **A fourth real issue, found by the independent cold review, not by any
> re-verification pass in this step: a fifth reference shape.** `_call_cloud`
> is also called directly from four `scripts/probes/*.py` dev-tooling scripts
> as `_cli._call_cloud(...)` — external-script attribute access on `cli`,
> distinct from all four in-repo patch/call shapes already found this cycle
> (object-call, object-patch, string-path-patch, bare-reference-passing).
> This step's own sweeps only checked `src/` and `tests/`, never `scripts/`,
> so the break went undetected until the cold review grepped more broadly.
> Two of the four are tracked, already-committed files
> (`run_test_pipeline.py`, `self_correcting_pipeline.py`); two are untracked
> new files (`generate_and_run_all_probes.py`, `_gen_helper.py`). None crashed
> loudly — each call site is wrapped in a broad `try/except Exception`, so the
> break degraded to a silently-swallowed error in the pipeline's JSON log
> rather than a visible traceback, arguably worse than a hard failure. Fixed
> directly (`scripts/probes/*` is explicitly ungated tooling per CLAUDE.md, no
> dev-workflow-gate detour needed): each file's import changed from `cli as
> _cli` to (`cloud as _cloud`, added alongside where `_cli` was still needed
> for `_triage_simple`, or replacing it outright where `_call_cloud` was the
> only use), and each call site now reads `_cloud._call_cloud(...)`. Verified
> via `ast.parse` on all four files plus a live `from kage import cloud;
> cloud._call_cloud` resolution check. Two stale comments (cloud.py's own
> module docstring, one test_cli.py comment) describing the now-inaccurate
> "cli re-exports _call_cloud_chat/_call_cloud" architecture were also
> corrected in the same pass. Full suite re-ran green (1487/1487) after these
> fixes; `scripts/probes/*`'s own pre-existing, unrelated lint debt (import
> ordering, an `re.S` vs `re.DOTALL` nit) was left untouched — confirmed via a
> targeted `ruff check` that none of it is new or caused by this fix.

> **Step 8 execution report (2026-08-25) — genuinely low-risk, as labeled; the
> smallest step so far.** `_triage_simple` (36 real lines) moved verbatim from
> `cli.py` to `router.py`, which already held its three closely-coupled
> siblings `_classify`/`_candidates`/`_local_eligible` (Cycle 18/30.1, predating
> this refactor entirely) — a real, natural home already existed, unlike Step
> 6b's `_allowed_note_ids` where the pitch's claimed destination didn't exist.
>
> **Design choice, stated explicitly rather than silently picked:** cli.py's
> own 2 internal call sites (`_resolve_chat_destination`, `ask`) keep calling
> the bare name `_triage_simple(...)`, unchanged, because `_triage_simple` was
> added to the *existing* `from kage.router import _candidates, _classify,
> _local_eligible` line rather than being prefixed as `_router._triage_simple`
> the way Steps 6-7 prefixed their moved symbols (`_retrieval.X`, `_cloud.X`,
> `_answer_mod.X`). This deliberately matches the sibling convention already
> in place for `_classify`/`_candidates`/`_local_eligible` (which cli.py has
> imported by bare name, unprefixed, since before this cycle) rather than
> the module-prefix convention Steps 6-7 introduced for their *newly*-touched
> destination modules — the four always get called together at the same 2
> call sites, so mixing prefix styles among them would read as arbitrary.
> This is a plain `from module import name` binding, not a re-export shim:
> `cli._triage_simple` is a real, direct reference to the same function
> object as `router._triage_simple` (confirmed live: `_cli._triage_simple is
> router._triage_simple` → `True`), so it carries none of Step 1-7's
> "shim vs. real move" ambiguity.
>
> Zero external readers besides cli.py's own 2 call sites, `test_cli.py`
> (12 direct calls + 8 monkeypatch sites, re-confirmed via
> `cli_patch_inventory.py` and a targeted sweep for the string-path and
> bare-reference-passing shapes — neither present), and one external-script
> reference in `scripts/probes/run_test_pipeline.py` (`_cli._triage_simple(task,
> cfg)`, flagged by Step 7's cold review as a fifth reference shape to always
> check going forward) — that last one needed **no fix at all**, confirmed
> live, precisely because of the bare-import design choice above: `cli`
> still exposes `_triage_simple` as a real attribute.
>
> **One real gap found by the full-suite run** (not by the initial static
> sweep): `_triage_simple`'s FoundationModels backend branch calls
> `_fm._call_fm(...)`, and cli.py's own `from kage import fm as _fm` import
> became dead once the function moved (confirmed via grep: zero remaining
> `_fm.` uses in cli.py) — deleted. Four tests
> (`test_triage_simple_foundation_models_backend_used`,
> `..._default_backend_never_calls_fm`, `..._empty_response_fails_closed`,
> `..._exception_fails_closed`) monkeypatched `cli._fm` directly
> (`monkeypatch.setattr(cli._fm, "_call_fm", ...)`) — a sixth reference shape,
> patching an attribute *of* an already-patched-symbol's own dependency
> module, never seen in Steps 1-7 since no earlier moved symbol had an
> internal sub-dependency tests reached through the owning module this way.
> All 4 failed with `AttributeError: module 'kage.cli' has no attribute
> '_fm'` the instant the import was removed — fixed by repointing to
> `router._fm` (added `router` to `test_cli.py`'s existing `from kage import
> answer, cli, cloud, notes, retrieval, runtime` line). Since `cli._fm` and
> `router._fm` were always the same module object (Python module singleton),
> this was a pure rebind, not a behavior change. Full suite re-ran green
> (1487/1487); `ruff check` confirmed the pre-existing 141-error baseline is
> unchanged (`git stash` comparison, same count before and after).

> **Step 9 execution report (2026-08-25) — genuinely low-risk, both stated
> line counts confirmed exact (43 and 83).** `_migrate_identity_axis` and
> `_repair_identity_tags` moved verbatim from `cli.py` to `identity.py`,
> renamed to `migrate_identity_axis`/`repair_identity_tags` (dropping the
> leading underscore) to match `identity.py`'s own existing public-function
> convention (`load_identities`, `get_identity`, `active_class`, `allowed_note_ids`
> etc. all carry no underscore; only its one internal helper `_stores_dir`
> does) — the same "home module's convention wins" rule Step 6b already
> established for `allowed_note_ids`.
>
> Both functions already used `runtime.store.connect()`/`runtime.config.X`
> and (in `_repair_identity_tags`'s case) a lazy `from kage import identity as
> _id` to call `_id.get_identity(...)` on itself from outside its own module —
> once moved, that becomes a plain same-module `get_identity(identity)` call,
> a real simplification, not just a relocation. `identity.py` already imports
> `runtime` lazily per-function (never at module level, to avoid a circular
> import back from `runtime.py`), so both new functions follow that exact
> existing pattern rather than introducing a new one. Added one new
> module-level import identity.py needed for the first time: `import re`
> (used by `repair_identity_tags`'s frontmatter regex).
>
> cli.py's two callers were repointed: the `migrate` command (previously
> called the bare local name `_migrate_identity_axis(...)`) now does `from
> kage import identity as _id` + `_id.migrate_identity_axis(...)`; the
> `identity repair` command already had `_id` imported (it needed
> `_id.RegistryCorruptError` for its except-clause) and its
> `_repair_identity_tags(...)` call became `_id.repair_identity_tags(...)`
> in place — a rename, not a new import.
>
> Inventory re-run independently (`cli_patch_inventory.py
> _migrate_identity_axis _repair_identity_tags`): 4 direct calls, 0
> monkeypatch sites for `_migrate_identity_axis`, all in `test_cli.py`,
> repointed to `kage_identity.migrate_identity_axis(...)` (that alias already
> existed in `test_cli.py`'s import line — no new import needed there).
> **`_repair_identity_tags` had zero references anywhere in `tests/` — a
> pre-existing test-coverage gap, not something this step introduced or is
> in scope to fix** (`identity_repair`'s CLI command has never had a direct
> test; noting it here rather than silently leaving it undiscovered, per the
> project's skeptical/fail-loud discipline, but not fixing it under this
> step's mechanical-migration scope). A broader grep across `src/`, `tests/`,
> `scripts/`, and `docs/` found only two other hits, both historical/dated
> snapshot docs (`docs/cycle-12-modularity.md`, `docs/cycle-28.1-hotfix.md`)
> that are deliberately not retroactively updated per this repo's own
> doc-naming convention — left untouched.
>
> Full suite: 1487/1487 green on the first run (no missed reference shape
> this time — likely because neither symbol had any monkeypatch sites to
> miss). `ruff check` on the three touched files: 141 errors, confirmed via
> the same pre-existing baseline as every prior step (no new regression).
> Live end-to-end smoke test against a real temp `~/.kage` home: `kage
> migrate --dry-run` and `kage identity repair --dry-run` both exit 0 and
> produce correct output through the new `identity.py` location.
>
> Independent cold review found one real (cosmetic) issue: `identity.py`'s
> module docstring still said only "Registry CRUD for ~/.kage/identities.json"
> after gaining two data-migration functions that aren't registry CRUD —
> fixed in the same commit.

> **Step 10 execution report (2026-08-25) — the first Step to create a
> brand-new module (`index.py`) since Step 7's `answer.py`; both line counts
> confirmed exact (85 and 57), the 2-line `_reindex_run` shim claim also
> confirmed exact.** All three of `_reindex_force`/`_reindex_pending`/
> `_reindex_run` moved verbatim to the new `src/kage/index.py`, keeping their
> underscore prefix — unlike Step 9's `identity.py` (which had an existing
> no-underscore public convention to match), a brand-new module has no
> established convention of its own, so this follows the majority precedent
> from Steps 6-7 (`retrieval.py`, `answer.py`) instead: keep the underscore,
> since these remain internal implementation helpers, not a stable public API.
>
> **`_get_chroma`/`_embed`/`_chunk_note` all stay in `cli.py`** (never part of
> this move — `_get_chroma`/`_embed` were already established as permanent
> `cli.py` residents by Step 6d's reasoning; `_chunk_note` itself actually
> lives in `chunk.py` but is re-exported into `cli.py`'s own namespace by
> bare-name import, "used via cli.* in tests" per that import block's own
> comment). `index.py`'s two real functions reach all three via a single lazy
> `from kage import cli as _cli` import at the top of each function body —
> the same established call-back pattern `retrieval.py` already uses for
> `_get_chroma`/`_embed`. This wasn't optional for `_chunk_note`: a real test
> (`test_reindex_force_chunk_insert_failure_propagates`) monkeypatches
> `cli._chunk_note` and expects `reindex --force`'s effective behavior to
> change — had `index.py` instead done a direct module-level `from kage.chunk
> import _chunk_note`, that binding would never see the patch (module
> singletons mean `cli._chunk_note` and a fresh direct import are the same
> function object only until something monkeypatches the `cli` attribute
> specifically), silently breaking that test's real intent even though the
> test would likely still nominally "pass or fail" for an unrelated reason.
> Caught before writing any code, by checking test-patch shapes before
> migrating (per this cycle's own established discipline), not by a
> follow-up fix.
>
> **`_reindex_run` is the one symbol here with a real external reader**:
> `webapi.py` imported it directly from `cli.py` (`from kage.cli import
> (_reindex_run,)`) — repointed to `from kage.index import _reindex_run` in
> the same commit, per the pitch's own explicit note. `cli.py`'s own
> `reindex` command (the only other caller) now imports `_reindex_run` by
> bare name from `kage.index`, added to its existing `from kage.router
> import ...` style import block — `_reindex_force`/`_reindex_pending`
> themselves needed NO import into `cli.py` at all, since nothing outside
> `index.py`'s own `_reindex_run` ever called them directly (confirmed via
> grep: their only two callers were each other, both now co-resident in the
> same new module).
>
> `tests/test_cli_surface_guard.py` updated to match: `_reindex_run` dropped
> from `WEBAPI_IMPORTS` (which now documents only `cli.py`'s own surface) and
> a new `WEBAPI_INDEX_IMPORTS = ["_reindex_run"]` + `test_webapi_index_import_surface_present`
> added, mirroring Step 6e's `SCOUT_RETRIEVAL_IMPORTS` precedent exactly for
> the same reason: a symbol whose real external reader moved to importing
> from a different module needs its own tracked list, not silent removal.
> This is a genuinely new test function (1487 → 1488), so README.md/CLAUDE.md's
> AST-enforced test-count lines were updated in the same commit (1484 → 1485
> tests; `test_cli_surface_guard.py`'s own tree-entry count bumped 7 → 8 and
> repositioned in the count-descending list, right after `test_sensitive.py`).
>
> No missed reference shape this time (0 direct calls, 0 monkeypatch sites for
> `_reindex_force`/`_reindex_pending` themselves in any test file — every
> existing test exercises them exclusively through the real `reindex --force`
> CLI command via `CliRunner`, never a direct function call). Full suite:
> 1488/1488 green. `ruff check` on all four touched source files: 2
> pre-existing errors, confirmed via `git stash`/`git stash pop` diff to be
> byte-identical to the baseline (only line-number shifts from the new import
> line, no new finding). Live end-to-end smoke test against a real temp
> `~/.kage` home, with `cli._get_chroma`/`cli._embed` patched to a fake
> in-memory collection: `remember` → `reindex --force` round-tripped
> correctly through `cli.reindex` → `index._reindex_run` →
> `index._reindex_force` → back into `cli._chunk_note`/`cli._embed` →
> `coll.add(...)`, confirmed both `webapi._reindex_run is index._reindex_run`
> and `cli._reindex_run is index._reindex_run` are `True` (same singleton
> function object reachable from both external readers).

> **Step 11 execution report (2026-08-25) — the last symbol move of Phase 1;
> "97 real lines" confirmed exact. Re-derived patch count: 138 total
> references (132 `test_cli.py`, 3 `test_cli_surface_guard.py`, 3
> `eval_retrieval.py`), all direct calls — ZERO monkeypatch sites for `_save`
> itself** (unlike Step 6's cluster, nothing ever mocks `_save` — every test
> calls it directly to seed real data, so this step had no patch-effectiveness
> risk of its own, only sheer call-site volume). The pitch's "119 patches"
> figure was stale/from an earlier drift snapshot; re-run via
> `cli_patch_inventory.py _save` per this cycle's own invariant-enumeration
> rule rather than trusted from the doc.
>
> `_save` moved verbatim to `notes.py`, keeping its underscore prefix
> (matching `notes.py`'s own existing `_read_body`/`_read_section`
> convention — the same "home module's convention wins" rule as Steps 6/9).
> `_get_chroma`/`_embed`/`_chunk_note` stay `cli.py` residents as established;
> `_save` reaches them via the same lazy `from kage import cli as _cli`
> call-back pattern now used a third time in this refactor (after
> `retrieval.py` and `index.py`) — confirmed necessary, not just consistent
> style: 149 combined `monkeypatch.setattr(cli, "_get_chroma"/"_embed"/
> "_chunk_note", ...)` sites across the test suite rely on `_save` observing
> those patches.
>
> **A genuine circular-import constraint surfaced here that hadn't come up in
> any earlier step**: `_save`'s original body did `mem_id = _session._new_id()`
> as a plain call against cli.py's own module-level `from kage import session
> as _session` import. `notes.py` cannot import `session` at module level,
> because `session.py` imports `privacy` at ITS module level, and `privacy.py`
> already imports `notes` at ITS module level — a module-level `notes → session`
> import would close a real cycle (`notes → session → privacy → notes`).
> Fixed with a lazy `from kage import session as _session` placed inside
> `_save`'s own body, alongside the (already-lazy in the original)
> `from kage import identity as _identity_mod` — both were local imports in
> the pre-move code already, so only `session` needed the *reason* for
> staying lazy to be identified and stated, not a change in mechanism. Found
> and fixed before writing any code (by mapping the actual import graph
> module-by-module), not by a circular-import crash during testing.
>
> **`_save` is the first Phase-1 symbol with a real external reader outside
> the `engine.py`/`mcp_server.py`/`serve.py` trio's already-covered union**:
> `mcp_server.py`'s `kage_remember` MCP tool called `_cli._save(...)`
> directly. Unlike Step 10's `_reindex_run` (where `webapi.py` needed a
> brand-new `from kage.index import _reindex_run` import line),
> `mcp_server.py` already imported `notes` directly for unrelated reasons —
> so this needed only a one-line call-site repoint
> (`_cli._save(...)` → `_notes._save(...)`), no new import. Deliberately did
> **not** add a new tracked list (mirroring `WEBAPI_INDEX_IMPORTS`/
> `SCOUT_RETRIEVAL_IMPORTS`) for this: those exist specifically because
> scout.py/webapi.py have narrow, single-purpose import subsets worth
> tracking in isolation; `mcp_server.py` is one of the three broad importers
> `CLI_X_SYMBOLS` already exists to cover, and it imports 7 modules broadly
> already — adding a dedicated list for one relocated symbol inside an
> already-broad importer doesn't match why those two narrow lists exist.
> `_save` itself dropped from `CLI_X_SYMBOLS` (16 → 15, comment added
> documenting why, following every prior step's precedent).
>
> Two stale-comment fixes found and corrected in the same pass (not by cold
> review — found via a full-repo grep sweep before committing, per this
> cycle's own discipline): `librarian.py`'s "`state mirrors cli.py _save()
> convention`" comment → `notes._save()`; `cli.py`'s own `kage.chunk`
> re-export comment, which claimed `_save`/`reindex` as "in-module callers"
> of `_chunk_note" — both are gone from cli.py now, so the comment was
> rewritten to name the real reach-back callers (`notes._save`,
> `index._reindex_force`/`_reindex_pending`) instead.
>
> **A real, executable break found outside `src/`/`tests/`, by grepping the
> whole repo rather than stopping at those two directories** (the same
> lesson Step 7's cold review taught with `scripts/probes/*.py`, generalized
> here to a location that isn't `scripts/probes/` at all):
> `scripts/cockpit_live_test.py`'s `mknote()` helper and
> `docs/cockpit-live-test-runbook.md`'s matching manual runbook snippet both
> shell out to `uv run python -c "from kage import cli, librarian; nid =
> cli._save(...)"` — a real, executable command that would have started
> failing with `AttributeError: module 'kage.cli' has no attribute '_save'`
> the next time either was actually run, silently (the runbook is manual
> copy-paste; the script's own error handling would have surfaced it, but
> only on next use, long after this commit). Both fixed directly (neither
> file is `scripts/probes/`, but both are dev-tooling/manual-runbook
> material, not gated production code — the same reasoning Step 7 applied).
>
> Full suite: 1488/1488 green (one frozen-count assertion,
> `len(CLI_X_SYMBOLS) == 16`, needed updating to `15` in the same commit —
> caught immediately by the first full-suite run, not missed). `ruff check`
> across all eight touched files: 169 pre-existing errors, confirmed via
> `git stash`/`git stash pop` diff to be the exact unchanged baseline (same
> count before and after). Live end-to-end smoke tests against a real temp
> `~/.kage` home: `kage remember` round-tripped through
> `cli.remember` → `notes._save` → back into `cli._chunk_note`/`cli._embed`/
> `cli._get_chroma`; confirmed `hasattr(cli, "_save")` is now `False` and
> `hasattr(notes, "_save")` is `True`; and `mcp_server`'s real
> `kage_remember` MCP tool function invoked directly (with
> `mcp_allow_writes` set), confirmed it reaches `notes._save` and returns
> `{"saved": True, ...}` with a real written note id.
>
> **Phase 1 (B7.4, Steps 1-11) is now fully COMPLETE.** All eleven planned
> symbol/cluster moves off `cli.py` have landed, each independently
> cold-reviewed and committed. Phase 2 (B7.5 — splitting `cli.py`'s commands
> into a package) is next, not yet started.
>
> Independent cold review found one real issue: the `CLI_X_SYMBOLS` comment
> block's first draft referenced a `MCP_SERVER_NOTES_IMPORTS` tracked list "below"
> that was never actually added (a leftover from an earlier draft of the
> reasoning, before the decision not to add one was finalized) — fixed by
> rewriting the comment to state the real reasoning (why no new list is
> warranted here, unlike Step 6e/10's narrow-importer lists) and name the
> real effectiveness coverage instead (`test_mcp_remember_write_gate_on`,
> confirmed by name to exist in `test_cli.py`). The review independently
> verified that test really does exercise `mcp_server.kage_remember` for
> real and would surface an `AttributeError` if the `notes._save` binding
> broke — no coverage gap, just a dangling forward-reference in the comment.

### B7.5 Phase 2 — move the commands into a package

Only after Phase 1 (commands no longer drag substrate with them). `cli.py` → package `cli/`:
- `cli/__init__.py` — builds `app`, registers sub-apps, **re-exports the full preserved shim surface**.
- `cli/commands/<group>.py` — one per sub-app.

**Order: most-isolated first** → `privacy`(1), `allow`(3), `sensitive`(3), `websearch`(3), `calendar`(4), `identity`(6), `arm`(1), `mcp`(1) → then `scout`(4), `librarian`(7), `monitor`(11) → **root commands LAST** (`ask`/`chat`/`status`/`doctor` are the most entangled; `ask`/`chat` also shrink first via B1a).

> **Non-negotiable:** `cli.app` is used **297 times** in tests as of the 2026-08-24 re-audit (was 283 in July — see the v3.1 correction in §B7.2; `CliRunner().invoke(cli.app, …)`). The package `__init__.py` MUST expose the fully-assembled `app`. This is the single highest-blast-radius symbol in the split.

### B7.5a Phase 2a (2026-08-25) — refined scope: sub-apps only, root commands deferred

Planned in a dedicated plan-mode session (two independent subagent cold-review passes on
the plan itself before any code moved — the first two attempts crashed on an account
session-usage limit mid-review; re-verified directly by the planning session instead, then
a third subagent pass succeeded and found 4 more real issues, all fixed before execution).
Re-derived `cli.py`'s real size at execution time: **2502 lines** (was 3048/3136 at various
earlier audit points in this doc — Phase 1's 11 steps already pulled substantial substrate
out before Phase 2 was ever reached).

**Scope, deliberately narrower than B7.5's original sketch above:** only the 11 Typer
sub-apps move (`privacy`, `mcp`, `allow`, `sensitive`, `scout`, `arm`, `websearch`,
`calendar`, `identity`, `librarian`, `monitor`) — root commands (`ask`/`chat`/`doctor`/
`status`/`learn`/etc.) are explicitly deferred. Primary reason: measured, not assumed —
`_session_approvals` (a module-level mutable dict, 9 monkeypatch sites, the single nastiest
re-export trap in this whole split) is confined entirely to `ask` (lines 618-964) and
touches zero sub-apps. B1a (converging `cli.ask`/`mcp_server.kage_ask` onto
`engine.answer_once`) is a secondary, non-blocking reason to sequence root commands later,
not the load-bearing one — B7.6 already establishes B7 as a pure zero-behavior-change move,
so root commands could in principle move verbatim before B1a lands; this plan just doesn't
choose to bundle that risk in here.

**Order (ascending line count, two named bootstrap exceptions):** `privacy`(38) →
`mcp`(17, pulled ahead of its actual size rank specifically to prove the harder `_cli.`
reach-back pattern early, on the smallest possible body) → `allow`(38) → `sensitive`(40) →
`scout`(46) → `arm`(55) → `websearch`(65) → `calendar`(72) → `identity`(140) →
`librarian`(142) → `monitor`(154). A 12th, final commit syncs README.md/CLAUDE.md and
retires `WEBAPI_IMPORTS`/`test_webapi_import_surface_present` (confirmed stale: `webapi.py`
imports nothing from `kage.cli` since Phase 1 Step 10 repointed its last symbol to
`kage.index`).

**Re-verified independently, live, before any step executed** (not just reasoned about):
10 of 11 sub-apps reference zero monkeypatched `cli` helpers (grepped the real line ranges
for `_embed`/`_get_chroma`/`_chunk_note`/`_write_audit`/`_disclosure_gate`/`_detect_arms`/
`_call_arm`/`_require_init`/`_disp`/`_resolve_context` and 16 more names) — only `mcp`
touches any (`_require_init` ×1, `_write_audit` ×1); `python -m kage.cli` genuinely requires
a `cli/__main__.py` once `cli.py` becomes a package (live-tested: fails with `'pkg' is a
package and cannot be directly executed` without one); a package-level PEP 562
`__getattr__` behaves identically to a module's (live-tested with a minimal repro); the
`mcp` reach-back's specific asymmetry — a submodule lazily importing back into its own
still-initializing parent package's `__init__.py`, not a flat sibling module like Phase 1's
cases — is safe because the lazy import only executes at call time, after the package's own
module-level code has already finished (live-tested). 7 of the 11 new command-module
basenames (`privacy`, `sensitive`, `scout`, `websearch`, `identity`, `librarian`, `monitor`)
intentionally shadow an existing unrelated top-level domain module of the same name; safe
by Python's full-dotted-path import resolution, and every existing command body already
reaches its same-named domain module via the safe aliased-absolute form, which travels with
the verbatim move unchanged.

> **Step 0 execution report (2026-08-25) — package conversion, zero command moves.**
> `git mv src/kage/cli.py src/kage/cli/__init__.py`; added empty
> `src/kage/cli/commands/__init__.py`; added `src/kage/cli/__main__.py`
> (`from kage.cli import app` + `if __name__ == "__main__": app()`); removed the now-dead
> `if __name__ == "__main__": app()` guard from the tail of `__init__.py` (redundant once
> `__main__.py` owns that responsibility — kept it would have silently misled a reader into
> thinking `-m kage.cli` runs it, when only `__main__.py` does). Zero other content changes
> — this step is a pure structural move. Full suite: **1488/1488 green on the first run**, no
> missed reference. `ruff check` before/after: 1 pre-existing error, byte-identical (`git
> stash`/`git stash pop` comparison). Live verification beyond the suite: `python -m
> kage.cli doctor` exits 0 against the real `~/.kage`; `kage --help` lists all 11 sub-apps;
> `from kage.cli import app, DB_PATH` resolves both the assembled Typer app and the PEP 562
> path-constant shim correctly through the new package boundary.
>
> Independent cold review found one real (minor) issue outside the diff's own scope:
> `CHEATSHEET.md:110`'s "Where things live" quick-reference still pointed at the now-gone
> literal path `~/Projects/kage/src/kage/cli.py` — fixed to `~/Projects/kage/src/kage/cli/`
> in this commit, since it's a human-facing doc nobody else was slated to sync.

> **Steps 1-11 + final commit execution report (2026-08-25) — Phase 2a COMPLETE.**
> All 11 sub-apps moved verbatim, in the planned order, one commit each, every step's own
> independent subagent cold review passing clean on the first attempt (no fix-then-recommit
> cycle needed at any step — a first for this refactor): `privacy`(`5b0e3c8`) → `mcp`
> (`f8b4495`, the one `_cli.` reach-back case, `_require_init`/`_write_audit` via a lazy
> `from kage import cli as _cli`) → `allow`(`2dfe570`) → `sensitive`(`2b6ee6e`) →
> `scout`(`648175c`) → `arm`(`0f937f7`, plus a real dead-import cleanup this move
> surfaced — `urllib.parse`/`urllib.request` became genuinely unused in `cli/__init__.py`
> but `ruff`'s submodule-import tracking couldn't see it, since the still-used
> `urllib.error` kept the base name `urllib` looking "used") → `websearch`(`ed25155`, first
> re-export case: 8 test sites do `from kage.cli import websearch_install/uninstall/status`
> as plain functions, satisfied by a direct function-object re-export since every monkeypatch
> those tests apply targets a shared module/class, never `cli.websearch_*` itself) →
> `calendar`(`b209602`) → `identity`(`fab478b`, 140 lines, dominated by
> `identity_bootstrap`'s `DEFAULT_LABELS`/`vault_map` seeding logic) →
> `librarian`(`5e15c40`, 142 lines; `librarian_approve`'s raw-SQL-before-`_lib.approve()`
> ordering — reading the `action` column before the row can be mutated — verified to survive
> unchanged) → `monitor`(`7420f8b`, 154 lines, the largest sub-app; second re-export case,
> `monitor_run`/`monitor_install`, including a string-path monkeypatch on
> `kage.arms._resolve_repo_root` confirmed safe because the reach-back stayed a lazy,
> function-body-local import) → final doc-sync commit (`3767c7e`): retires
> `WEBAPI_IMPORTS`/`test_webapi_import_surface_present` (confirmed `webapi.py` imports
> nothing from `kage.cli`, zero grep hits), fixes 3 stale `src/kage/cli.py` flat-file
> references in CLAUDE.md plus README's per-file tree entry, syncs both docs' test-count
> lines to the real AST-based total.
>
> `cli/__init__.py`: **2502 → 1679 lines** across Steps 1-11 (~823 lines moved out, close to
> the plan's ~807-line estimate). Final suite: **1487/1487** (1488 minus the one test
> function retired alongside `WEBAPI_IMPORTS` — both docs' test-total lines now read 1484,
> matching `test_docs_current.py`'s AST-based count, a stable pre-existing gap of 3 against
> pytest's own collected total of 1487, unrelated to this phase). `ruff check src/kage/cli/`:
> 1 pre-existing, unrelated I001 finding, unchanged at every single step. Every step also got
> a live smoke test beyond the suite (`kage <name> --help`, and for `arm` specifically a real
> `kage arm auth` invocation exercising the moved function body, not just its help text).
> Basename-collision safety (7 of 11 new command modules deliberately shadow an existing
> top-level domain module) and the `mcp` reach-back's parent-package asymmetry were both
> re-confirmed live rather than re-argued at each relevant step.
>
> **Deferred, unchanged from the plan:** root commands (`ask`/`chat`/`doctor`/`status`/
> `learn`/etc.) — carries the `_session_approvals` double-binding trap, sequenced after B1a.
> The `cli._embed` → `runtime.embed` call-back debt (B7.2's "unacceptable" verdict, never
> addressed across either phase) remains real, unresolved debt — an explicit decision still
> owed before any root-command phase, not a default.

### B7.5b Phase 2b (2026-08-28) — the 17 root commands, one file per command

Planned in a dedicated plan-mode session with two independent subagent cold-review passes
on the plan itself before any code moved (the second explicitly requested by Chirag after
the first came back clean — "is another cold review required?" — which found one minor
gap, fixed before approval). Layout decided after Chirag asked for deliberation on 17
per-command files vs. ~5 domain-grouped ones: per-command won because `cli/commands/`
already has a total, exception-free convention from Phase 2a (filename = CLI command
name) that a taxonomy layer would break, and the 14B local model that writes kage's code
benefits most from a mechanical mapping with nothing to infer.

Bundled the v0.60.0 release (Phase 1 + Phase 2a, partial-status) as Part 1 of the same
plan before Part 2 (this phase) began — see the release commit `5d29274` and this doc's
own top-of-file status line for that history.

**Order (ascending line count, `ask` last by construction):** `serve`(6, bootstrap — proves
the `_cli.` reach-back on the smallest possible body) → `where`(10) → `reindex`(11) →
`migrate`(18) → `code`(21, explicit `name="code"`) → `remember`(40) → `list`(40, explicit
`name="list"`) → `recall`(41) → `import`(47, file `import_.py` — `import.py` is a
`SyntaxError`) → `init`(48) → `use`(56, explicit `name="use"`) → `forget`(60, first
`_get_chroma()` reach-back) → `status`(105) → `learn`(132, basename collides with
`kage/learn.py`, safe by full-dotted-path resolution) → `chat`(184) → `doctor`(218) →
`ask`(345, largest command in the codebase; `_session_approvals` — see below).

**The `_session_approvals` trap, resolved as planned.** `ask` carries a module-level
mutable dict at `cli/__init__.py`, read/written from all 3 call sites inside `ask`'s body,
protected by 9 tests doing `monkeypatch.setattr(cli, "_session_approvals", {})`. A
re-export alias would silently defeat every one of those tests (a rebound attribute vs. a
stale captured dict object) — the plan's own live pre-proof showed exactly this failure
mode. Fixed the way every other reach-back in this refactor is fixed: `ask.py` does `from
kage import cli as _cli` inside the function body and reaches the dict as
`_cli._session_approvals[...]` at call time, never a bound name. Step 17 got a **second,
dedicated** cold review on just this property (beyond the standard per-step review),
which independently re-derived the mechanism from first principles, wrote its own live
reproduction of the monkeypatch-vs-lazy-lookup distinction, and ran all 9 protecting
tests — all passed, no defect found.

**Two real bugs found and fixed during Step 17 (`ask`), both self-caught before either
cold review ran:**
1. `_classify`/`_candidates`/`_local_eligible`/`_triage_simple` were initially imported
   directly from `kage.router` — by analogy to `_resolve_context`, which correctly *does*
   stay a direct import. Wrong for these four specifically: 18+ test sites do
   `monkeypatch.setattr(cli, "_classify"/"_candidates"/"_local_eligible"/"_triage_simple",
   ...)`, which only a call-time `_cli.X(...)` reach-back can see — a direct import creates
   a second, independent binding a `cli.X` patch cannot reach. Caused 9 real test failures
   before being caught and fixed. The distinguishing rule this surfaced, now the correct
   general test for *any* future move in this codebase: it is not "is this symbol also
   imported directly elsewhere in `cli/__init__.py`" — it is "does any test patch `cli.X`
   specifically," independent of how many other places call it.
2. `ask` itself needed a function-object re-export (`ask = _ask_cmds.ask` in
   `cli/__init__.py`) that this plan's own earlier site survey had explicitly ruled
   unnecessary ("Zero root commands are imported or called directly"). One test does
   `inspect.getsource(cli.ask)` — direct source introspection, not a `CliRunner` call —
   which requires `cli.ask` to resolve as a real attribute. A genuine gap in the plan's own
   verification, not anticipated by either cold-review round on the plan itself; caught by
   a failing test during execution and fixed the same way Phase 2a's `websearch`/`monitor`
   re-exports were fixed.

Every one of the 17 steps got its own independent subagent cold review before commit
(Step 13's crashed mid-run on a host-machine-sleep API error and was not resumable;
completed that step's remaining verification directly instead, disclosed in its commit
message — the same fallback Phase 2a already established for this failure class). Step 17
additionally got the dedicated `_session_approvals` review described above, run in
parallel with its standard comprehensive review. Zero fix-then-recommit cycles were needed
at the commit level — every real bug found (Steps 8's `subprocess` regression, Step 11's
`_write_active` re-export, Step 17's two bugs above, and a handful of near-miss orphaned
lines self-caught before any test run) was found and fixed *before* that step's commit,
never requiring a follow-up commit to undo a mistake.

Commits, in order: `serve`(`df50240`) → `where`(`e8ca1e6`) → `reindex`(`8b880ce`,
removed dead `_reindex_run` import) → `migrate`(`4725dcd`) → `code`(`712dbe8`) →
`remember`(`fe2279e`) → `list`(`b48a8c9`) → `recall`(`6b47af1`, restored `subprocess` as
a shared-module-object patch handle after a real regression) → `import`(`a6484d6`) →
`init`(`0a64fb7`) → `use`(`d4b7dfa`, `_write_active` re-export) → `forget`(`4ca99b2`) →
`status`(`ca1d31a`) → `learn`(`3fcc93d`) → `chat`(`d1eeee6`, removed dead `_answer_mod`
import) → `doctor`(`c4afc54`, removed 4 dead imports, fixed an import-ordering finding) →
`ask`(`a3b4e99`, the two bugs above).

`cli/__init__.py`: **1679 → 330 lines** across the 17 steps (~1349 lines moved out — more
than the plan's own ~1382-line estimate of what the 17 commands held, since several
now-dead module-level imports were also removed along the way). Final suite: **1487/1487**,
unchanged throughout every step. `ruff check src/kage/cli/`: the same single pre-existing,
unrelated I001 finding, unchanged at every step. `kage --help` stayed byte-identical to the
pre-Phase-2b baseline across all 17 moves — no registration-order or command-name
regression. Every step also got a live invocation of the moved command's real body, not
just `--help` (Step 5's live-invocation choice had a real side effect — it launched an
actual Antigravity IDE window and wrote a real `~/.kage/launcher.json` entry; disclosed to
Chirag immediately, who had already closed the window; later steps deliberately chose
invocations that could not mutate real state or launch a GUI).

**Not done here, unchanged from the plan:** B1a (converging `ask`/`chat`/`kage_ask` onto
`engine.answer_once`) — Phase 2b was an explicitly pure move, zero behavior change, so none
of B1a's four (now five, per the v3 re-audit above) named semantic blockers were touched.
The `cli._embed`/`cli._get_chroma` call-back debt also remains exactly as it was —
deliberately deferred to its own future cycle, per the same reasoning Phase 2a already
recorded (157 combined patch sites is a cycle, not a slice inside a move cycle).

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

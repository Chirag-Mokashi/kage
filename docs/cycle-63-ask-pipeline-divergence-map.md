# Cycle 63 — the ask-pipeline divergence map

*Status: **SHIPPED 2026-08-28, diagnosis-only, no production code changes** (`git diff
--stat src/` empty throughout). Companion executable guard: `tests/test_ask_pipeline_drift.py`
— 14 tests (9 passing invariants + 5 `xfail(strict=True)` defect records for D1×2/D2×1/D3×2).
Two independent cold reviews on the plan (7 findings fixed across two rounds, including a
third-round undercount on the exact key this doc's own existence is meant to stop happening
again) plus one independent cold review of the finished test file, which found a real
false-pass in the three shared-mapping tests: `_EchoCloud`'s literal echo meant those tests
would pass even if masking never ran at all, since the raw values were never transformed to
begin with. Fixed by asserting on both sides of the round-trip — the outbound payload must
never carry the raw values, proving masking occurred — and live-verified with the same
flip-test technique the reviewer used (`ask.py`'s cloud-masking block temporarily disabled,
confirmed the fixed test now fails, `src/` restored and reconfirmed clean). Corrects and
supersedes the divergence-count claim in `docs/cycle-38-codebase-refactor.md` §B1a; does not
fix anything B1a still has open. 1496 tests pass, 5 xfailed as designed, `tests/test_docs_current.py`'s 7 enforced checks pass.*
*Cycle number assigned at draft time, per the doc-naming rule (highest prior: Cycle 62).*

## Why this doc exists

`docs/cycle-38-codebase-refactor.md` §B1a proposes converging kage's duplicated
"answer a question with retrieved context" pipelines onto `engine.answer_once`, and names
**five** semantic divergences blocking it. That five-item list is itself a cautionary tale:
it grew from four to five across three review rounds (v1→v2→v3) without anyone re-deriving
it from source, and B7.1 in the same doc records a function whose line count was wrong by
85% for four straight rounds because "nobody had actually opened this specific function
body." Prose divergence lists rot quietly. This doc re-derives the map from real source, and
`tests/test_ask_pipeline_drift.py` pins the parts of it that should never silently drift
again.

**This cycle fixes nothing.** It documents three live defects it found along the way and
adds an executable guard so a future fix cycle inherits verified ground truth instead of
another four-round game of telephone.

## The five pipeline variants (not three)

`kage_ask` is internally **two** pipelines, not one — a stateful session path that delegates
to `answer._answer`, and a stateless path that hand-rolls its own Ollama call. So the real
count is five variants across four files:

1. **`cli/commands/ask.py`** — the `ask` command (345 lines, the largest single command in
   the codebase).
2. **`cli/commands/chat.py` → `src/kage/answer.py`** — the `chat` REPL, which delegates
   dispatch to `answer._answer`.
3. **`mcp_server.py`'s `kage_ask`, session path** (`identity`/`project`/`session_id` all
   supplied) — also delegates to `answer._answer`.
4. **`mcp_server.py`'s `kage_ask`, stateless path** (no session) — hand-rolls its own
   `/api/generate` call, independent of `answer.py`.
5. **`engine.py`'s `answer_once`/`answer_stream`** — backs `kage serve` and the cockpit.

## Comparison table

Line numbers current as of 2026-08-28 (post Cycle 38 Phase 2b — `ask`/`chat` now live in
`cli/commands/`). Re-verify at execution time of any future cycle that touches this map;
do not carry these forward as fact indefinitely.

| Axis | `ask` | `chat`→`answer` | `kage_ask` stateless | `kage_ask` session | `engine` |
|---|---|---|---|---|---|
| Local Ollama endpoint | `/api/generate` (`ask.py:312`) | `/api/chat` (`answer.py:78`) | `/api/generate` (`mcp_server.py:326`) | `/api/chat` (via `answer.py`) | `/api/chat` (`answer.py:78`, used at `engine.py:144`) |
| Local model config key | `cfg["model"]` (`ask.py:311`) | `cfg["ollama_model"]` (`answer.py:52`) | `cfg["model"]` (`mcp_server.py:325`) | `cfg["ollama_model"]` (via `answer.py`) | `cfg["ollama_model"]` (`answer.py:52`) |
| Cloud dispatch API | `cloud._call_cloud` | `cloud._call_cloud_chat` | `cloud._call_cloud` (`mcp_server.py:311`) | `cloud._call_cloud_chat` (via `answer.py`) | `cloud._call_cloud_chat` (via `answer.py`) |
| System prompt | 2 inline variants (`ask.py:246-258`, `:261-267`) | `_LOCAL_SYSTEM_PROMPT`, **undeclared** (`chat.py:174` passes no `system_prompt`) | 2 inline variants, byte-identical to ask's (`mcp_server.py:284-296`, `:299-305`) | `_LOCAL_SYSTEM_PROMPT`, **undeclared** (`mcp_server.py:177` passes none) | `_CHAT_SYSTEM_PROMPT`, explicit (`engine.py:106`, `:143`) |
| Gate `source` label | `"ask"` | `"chat"` | `"mcp"` | `"mcp"` | `"chat"` |
| Gated inputs (count, shared map) | 4 — question, context, arm_context, bar (`ask.py:234,236,237,239`) | 3 — question+bar, context, per history turn (`chat.py:166,169,172`) | 3 — context, arm_context, question (`mcp_server.py:278,280,281`) | 3 — question, per history turn, context (`mcp_server.py:169,172,175`) | 3 — question+bar, per history turn, context (`engine.py:98,101,104`) |
| Arm detection/call | yes (`ask.py:202,207`) | **none** | yes (`mcp_server.py:254,257`) | none | yes (`engine.py:50,55`) |
| `mask_map=` threaded into `_call_arm` (Cycle 58) | **no** (`ask.py:207`) | n/a | **no** (`mcp_server.py:257`) | n/a | **yes** (`engine.py:55`, seeded at `:94`) |
| `budget.trim_notes_to_budget` (input trim) | yes (`ask.py:175`) | yes (`chat.py:139`) | **no** | no | **no** |
| `num_predict` reserved (output cap) | yes (`ask.py:329`) | yes (via `answer._ollama_chat_payload`) | **no** (`mcp_server.py:332`) | yes (via `answer.py`) | yes (via `answer.py`) |
| Disclosure-gate audit events | 5 outcomes (`auto_downrouted_local`, `blocked_all_local`, `denied_by_user`, `dispatched`, `dispatched_fallback`) | **none** | 2 outcomes | 1 outcome | **none** |
| HITL approval prompt | yes, `typer.confirm` + `_session_approvals` (`ask.py:117` area) | no | no | no | no |
| `--auto` cost-aware triage | yes (`_classify`/`_candidates`/`_local_eligible`/`_triage_simple`) | no | no | no | no |
| Streaming | no | no | no | no | yes (`answer_stream`/`_stream_local`) |
| Session-turn recording | no | yes (`chat.py:192,196`) | no | yes (`mcp_server.py:202,203`) | no |
| Warm context bar | yes | yes | no | no | yes |
| Learned-prompt injection | yes (`ask.py:314-317`) | no | no | no | no |
| Conversation history | **none at all** | yes | no | yes | yes (caller-supplied) |
| Empty-context sentinel | `"(no relevant notes found)"` | `""` | same as `ask` | `""` | `""` |
| Output contract | `typer.echo` side effects, `None` return | `typer.echo`, `None` return | `dict` return | `dict` return | `dict` return / streamed deltas |

**Byte-identity of the "duplicated" prompts — proven by hash, not eyeballed.** SHA-256 over
every string literal >200 chars in each file: `ask.py` has exactly 2 long prompt constants,
and **both** have byte-identical twins in `mcp_server.py`. `mcp_server`'s prompts are not an
independent "stricter contract" — they are a copy-paste of `ask`'s.

## Three-way classification

### DELIBERATE — preserve, do not converge away

- **HITL approval + `_session_approvals`** — ask-only by design; the CLI is the interactive
  surface, the others are not.
- **`--auto` triage and multi-provider fallback** — ask-only; no other copy has a routing
  decision to make, since `chat`/`kage_ask`/`engine` all take `destination`/`provider` as a
  given.
- **Streaming** — engine-only; the others are synchronous request/response by design.
- **Return contract** (`typer.echo`/`None` vs `dict` vs streamed deltas) — each copy's
  contract matches its caller (a terminal, an MCP client, an HTTP handler).
- **Notes-only vs. general-knowledge system prompts** — `ask`/`kage_ask`'s "answer only from
  context" contract is a deliberate product choice distinct from `chat`/`engine`'s
  conversational, general-knowledge-permitted contract.
- **Gate `source="chat"` shared by `chat.py` and `engine.py`** — reclassified here (v1's plan
  draft treated this as an unnamed sixth divergence risk; it is not one). `chat.py`'s REPL
  and `engine.py`'s `kage serve`/cockpit backend genuinely are the same "chat" surface from
  the privacy queue's point of view — sharing a label is correct, not drift.

### DEFECT — real, unintentional, fix in a future cycle (not this one)

**D1 — Cycle 58's `mask_map` out-param never reached `ask` or `kage_ask`.**
Only `engine.py:55` passes `mask_map=arm_mask_map` into `_call_arm`; `ask.py:207` and
`mcp_server.py:257` call it with no such kwarg. This is **not an egress leak** —
`arms._call_arm` (`arms.py:357`) still runs `two_pass_gate` on the outbound arm question
whether or not `mask_map` is supplied, so nothing extra reaches the network. What's lost is
`existing_mapping` seeding and the `mask_map.update()` write-back (`arms.py:358-359`).

The real consequence is sharper than "an undercounted receipt." `redact.substitute`
(`redact.py:34-41`) restarts its per-label placeholder counters at zero whenever
`existing_mapping` is absent — its own docstring says the parameter exists "to continue
numbering consistently across REPL turns." So the arm's gate and the caller's own gate each
independently mint `[EMAIL_1]` for whatever the first email-shaped value each of them sees —
**which can be two different real values.** Live-verified during this cycle's planning
(pure `redact.substitute`, no queue writes, no production code touched):

```
arm    -> contact [EMAIL_1] about it   {'[EMAIL_1]': 'alice@corp.example'}
caller -> my address is [EMAIL_1]      {'[EMAIL_1]': 'bob@home.example'}
restoring the arm's masked text with the CALLER's map:
  "contact [EMAIL_1] about it" -> "contact bob@home.example about it"
```

If an arm's masked output text (carrying its own `[EMAIL_1]`) ever gets echoed back through
the caller's restore step, the caller substitutes the wrong person's data — not a missing
restore, a **cross-value substitution**. Two things keep this from being worse than it
sounds, and both need confirming end-to-end before a fix cycle prioritizes this: (a) it only
bites when both texts trigger the *same* PII label (email vs. email, not email vs. phone);
(b) it is unconfirmed whether an arm's own gated text, as opposed to the arm's raw returned
content, is what actually reaches the final answer on the restore path. `engine` avoids all
of this because it seeds `_req_map` from `arm_mask_map` at `engine.py:94` — the one line
`ask`/`kage_ask` lack.

**D2 — `kage_ask`'s stateless path skips the `budget` module entirely, not just truncation
protection.** `mcp_server.py:325-332` builds its Ollama payload as
`{"model": ..., "prompt": ..., "stream": False, "options": {"num_ctx": ...}}` — no
`num_predict`, and no `budget.trim_notes_to_budget` on the input side either. `num_predict`
is a **cap, not a floor** (`budget.num_predict_for` returns `min(reserved_output, num_ctx)`,
`budget.py:38-43`); omitting it means Ollama's own unbounded default applies
(`docs/cycle-32-slice3-streaming.md:63` records this as the reason the cap exists). This is
**not a Cycle 29.1 regression** — that cycle's own doc states plainly "No num_predict
changes" (`docs/cycle-29.1-num-ctx-hotfix.md:90`); `num_predict` protection is Cycle 31.
Every other local dispatch path in the fleet sets it, one way or another.

**D3 — the local model has two config keys, and every surface that displays which model
answered reads the wrong one relative to what README documents.** Exhaustively enumerated
(top-level `cfg`, `"qwen3:14b"` default):

- **`cfg["model"]` — 6 sites:** `router.py:84` (triage classification), `guard.py:146`
  (Scout's local guard), `mcp_server.py:325` (stateless dispatch), `mcp_server.py:378`
  (`kage_status`), `ask.py:311` (dispatch), `doctor.py:127` (health check).
- **`cfg["ollama_model"]` — 8 sites:** `answer.py:52` (the one real shared *dispatch* read,
  used by `chat`/`kage_ask` session/`engine`), `engine.py:117`/`:189` (answer provenance
  `provider` field), `engine.py:305` (inside `run_agent`, an unrelated bash-tool feature —
  not part of the ask pipeline), `mcp_server.py:184` (turn-recording label),
  `chat.py:185` (turn-recording label), `serve.py:422`/`:444` (the cockpit's own receipt and
  the `/v1/chat/completions` HTTP response's `model` field).

**README documents `model` as the canonical key** (`README.md:406`: `{ "model":
"llama3.2:3b" }`); `ollama_model` appears zero times in `README.md` or `CHEATSHEET.md`. The
practical consequence: a user who follows kage's own README and sets `model` changes `ask`'s
dispatch, `kage_ask`'s stateless dispatch, the router's `--auto` triage class, Scout's guard,
and what `kage doctor` reports — while `chat`, `kage_ask`'s session path, `engine`, `serve`,
and the cockpit keep dispatching against `qwen3:14b` on `ollama_model`, **and every one of
those surfaces' own receipts/labels reports `qwen3:14b` back to the user**, so there is no
visible sign anything is split. Both keys are unset in the real `~/.kage/config.json` today
— this is latent, not currently biting — but it is exactly the kind of drift that stays
invisible until someone sets one of the two keys and gets confused by a `doctor` report that
doesn't match what the cockpit is doing.

### UNDECIDED — needs Chirag's call before any fix cycle

- **`engine` and `chat` emit zero disclosure-gate audit events.** `ask` writes 5 distinct
  `outcome`s, `kage_ask` writes 1-2; `engine._prepare`'s disclosure gate (`engine.py:32`) and
  `chat.py`'s (`:114`) are both silent. Is this a gap (a local-only-blocked note should be
  auditable on every surface) or intentional (the cockpit/REPL already show it inline,
  in-band, so a separate audit record is redundant)?
- **The byte-identical duplicated prompts** (`ask.py`/`mcp_server.py`, both variants). Dedupe
  into a shared constant, or leave as independent copies? Blocked today regardless by
  `tests/test_cli.py:6475`'s `test_ask_arm_branch_prompt_has_anti_fabrication_clause`, which
  pins the exact string via `inspect.getsource(cli.ask)` — a source-text assertion that would
  need rewriting to survive an extraction.
- **The undeclared-prompt divergence.** `chat.py:174` and `mcp_server.py:177` both call
  `_answer(...)` with no `system_prompt` argument, so both silently get `_LOCAL_SYSTEM_PROMPT`
  — the weakest of the four prompt variants (no anti-fabrication clause, no arm-awareness) —
  while `engine` explicitly opts into `_CHAT_SYSTEM_PROMPT`. Is `chat`/`kage_ask`-session's
  weaker prompt intentional, or an oversight from `answer.py`'s default-argument shape making
  the omission silent rather than an error?

## What a future convergence cycle must decide first

The endpoint question, because it is a product decision hiding inside what §B1a frames as a
refactor: `ask` and `kage_ask`'s stateless path build a flat, concatenated prompt string for
Ollama's `/api/generate`; `chat`/`kage_ask`-session/`engine` send a real `messages` array
with a `system` role to `/api/chat`. `/api/chat` applies the model's own chat template;
`/api/generate` does not. For `qwen3:14b` specifically, that changes how thinking blocks are
delimited and how much weight the system prompt carries relative to the user turn.
Converging `ask` onto `engine.answer_once` as `§B1a` currently phrases it would silently
change what the model actually receives for kage's single most-used command — that is a
decision for a human to make explicitly, not an refactor side-effect.

## Corrections to `docs/cycle-38-codebase-refactor.md` §B1a

The doc has already partially corrected itself across three prior review rounds — do not
re-assert what it already says. Its `v2 changelog` blockquote (the one beginning *"B1a
rescoped — `engine.answer_once` is the WEAKEST copy, not the canonical one"*) already states
engine lacks `budget.trim_notes_to_budget` and already redirects the fix target from
"converge onto `answer_once`" to "extract a shared core, preserving divergences as explicit
parameters" — and a second blockquote in §B7.7 (*"Phase 1 helps B1a but does NOT unblock
it"*) restates the same. Those are correct and current; this doc does not repeat them.

What genuinely needs adding, because no existing annotation in that doc says it:

1. **The divergence count is ~19 across 5 variants, not 5 divergences across 3 variants** —
   sharper than even the doc's own most-recent (v3) count of "five," which itself only grew
   by re-discovering one new item (Cycle 61's `screen_context`) per round rather than by a
   full re-derivation.
2. **The `/api/generate` vs `/api/chat` endpoint split**, named above — no version of §B1a's
   text names this, and it is the single fact most likely to make a future "just converge
   it" attempt into a silent behavior change.
3. **The original B1a body text** (*"The ask-pipeline is implemented THREE times… Fix:
   converge `cli.ask` and `mcp_server.kage_ask` onto `engine.answer_once`"*) is superseded by
   its own later blockquote corrections directly below it in the same file — worth an
   explicit "superseded, see the v2/v3 blockquotes above" marker for a reader who stops at
   the first paragraph instead of reading the annotations that follow it.

§B1a itself remains open; nothing here closes it.

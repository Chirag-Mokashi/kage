# Cockpit ↔ Backend Coverage Audit

*Pre-pitch verification (2026-07-16). Two-way traceability BEFORE drafting the frontend↔backend wiring pitch, so nothing is missed. Direction A = is every backend capability surfaced in the cockpit? Direction B = does every cockpit element have a real backend to wire to? Backend surface enumerated from `cli.py`, `mcp_server.py`, `serve.py`, `~/.kage/*`, and the sqlite schema. Cockpit surface from `docs/.cockpit-mockup-backup.html`.*

Legend: ✅ covered/backed · 🟡 partial or data-empty · 🔴 gap (not surfaced / no backend) · ⬛ intentionally out (dropped or setup-only).

---

## Detailed verification (2026-07-16, second pass) — claims checked against ground truth

Every gap claim below was verified against the actual files/code (not paraphrase):
- **Cockpit inventory complete** — 6 drawers (audit/doctor/memory/queue/scout/sessions), left sections (Today/Agents/Model-limits/Correction-ledger/Moving-line/Arm-receipts) + right widgets (warm/privacy/wall/waiting), 4 topbar buttons, 7 vitals, 1 switch (monitor). Nothing missed.
- **CONFIRMED gaps:** `identities.json` = `{"identities": []}` (registry empty, identities hardcoded); `warm.json` absent on disk; **no `browser.open`** (browser arm is headless *fetch*, `identity_arm_overrides` exists but returns `{}` — no open capability); **no task store** (grep found only routing `task_class` — Today "assembled tasks" is cockpit-invented).
- **CORRECTION — wall-integrity is NOT a gap:** `arms.py:316` writes an `arm_blocked` audit event on every read-only write-arm refusal → the per-identity "N refused" is derivable from `audit.jsonl`. Reclassified 🟡→✅ in the table below.
- **CORRECTION — the emails ARE in the backend (PII vault), just not identity-mapped:** `~/.kage/sensitive.json` holds 5 real emails as flat masking patterns `EMAIL1–5` (`<EMAIL_REDACTED>`, `<EMAIL_REDACTED>`, `<EMAIL_REDACTED>`, `<FAMILY_EMAIL>`, `<EMAIL_REDACTED>`). They exist ONLY as PII values to mask — there is **no `personal→EMAIL1` association**, and `identities.json` is empty. Also: config arms all route to `identity=personal` (no per-identity overrides), and the mockup's display emails are *wrong* (mockup school = `c.mokashi@...`, vault = `mokashi.ch@...`). **So identity-bootstrap can SEED accounts from the vault** (user confirms the label→identity mapping) but still must: populate the registry, map each vault email to an identity, and configure per-identity arm overrides. arm-acct row: note-count ✅, email 🟡 (values exist in vault, mapping doesn't).
- **Engine provenance is PARTIAL, not absent:** `engine.answer_once` returns `{answer, sources, provider, withheld_count}` — so the receipt basics (*which model*, *N masked*) are backable now; **triage rating, arms-fired list, egress-diff substitution pairs, per-note gate outcome are NOT emitted** (net-new).
- **Audit vocabulary is richer than the drawer models:** live types = `arm_call`(601), `internal_arm_call`(427), `scout_deposit_empty`(260), `scout_fetch`(141), `librarian_bootstrap`(84), `warm_fact_dropped`(53), `warm_bar_dropped`(45), `neutralize_unavailable`(39), `dispatch`(25), `scout_report`(20), `librarian_write`(9), `context_window_filled`(7), plus `arm_blocked`. **`route`/`gate` are NOT record types** — they're fields on `dispatch`. The audit drawer's taxonomy must be rebuilt on these real types.
- **Confirmed real backends:** `privacy_queue.jsonl` (27 rows), `pending_learned.json` (24KB), librarian `staging_queue`, calendar `~/.kage/calendar/proposals/`.

---

## Direction A — Backend → Frontend (is each backend capability surfaced?)

| Backend capability | Surfaced in cockpit? | Where / gap |
|---|---|---|
| `ask` / `chat` / `serve` (answer) | ✅ | chat pane (streams from `/v1/chat/completions`) |
| Layer-4 routing + `_triage_simple` | ✅ | engine path indicator + receipt "triage N/5" |
| model override | ✅ | engine dropdown |
| providers (config) | ✅ | model-limits rail (call counts) |
| usage/quota ledger | 🔴 | **does not exist** — model-limits % is a seam; counts derivable from audit.jsonl |
| `recall` / `list` / FTS / chroma | ✅ | memory browser drawer (read) |
| `remember` (write) | 🟡 | not a direct control by design (Librarian is sole writer); reaches memory via queue |
| `forget` | ⬛ | dropped (Fable) — deferred |
| `import` | ⬛ | dropped (Fable) — undercuts Librarian-sole-writer |
| `reindex` | 🔴 | not surfaced (maintenance) — candidate for doctor panel |
| `use` / `where` (active context) | ✅ | identity × project switchers + `[cwd]` source tag |
| 3e gate / masking | ✅ | privacy-gate widget + egress-diff + receipts |
| `sensitive list/add/scan` (vault) | 🟡 | vault readout shows count (read); add/scan not controls |
| `allow` + `privacy review` (queue) | ✅ | unified queue → privacy section (vault/allow/skip) |
| audit.jsonl | ✅ | audit drawer (filter + real record shapes) |
| `identity list/show` | 🟡 | identity switcher + wall integrity — **but registry is EMPTY (bootstrap never run); cockpit hardcodes 4** |
| `identity set-class/add-account/bootstrap/repair` | 🔴 | identity management not surfaced anywhere |
| `memory_identities` / wall | ✅ | wall-integrity widget |
| Scout (`run/status/digest`) + `scout_runs` | ✅ | scout card + digest drawer + schedule readout |
| Librarian (`queue/approve/reject`) | ✅ | unified queue → librarian section |
| Librarian `locate` | ✅ | memory browser shows source `.md` path |
| Librarian `scan` / `status` | 🟡 | not directly surfaced |
| Monitor (`pause/resume/status`) | ✅ | monitor card toggle (**now REAL — Cycle 35**) + `watching:` status |
| Monitor `install/uninstall` | ⬛ | setup — not a cockpit control |
| `monitor_alerts` table | ✅ | doctor panel → "what didn't happen" feed |
| arms read (calendar/gmail/browser/websearch) | ✅ | arm receipts + vitals arm dots |
| calendar-WRITE (`propose/queue/approve/reject`) | ✅ | unified queue → calendar section (+ proposal expand) |
| `arm auth` | 🔴 | not surfaced (setup) |
| `websearch install/uninstall/status` | 🔴 | arm lifecycle not surfaced (usage shows in arm receipts) |
| Layer-6 `learn` + `pending_learned`/`learned_prompts`/`learn_state` | 🟡 | correction ledger + queue "learn" section show count/last; **prompt version history + rollback not surfaced** |
| `sessions` / `session_turns` | ✅ | session-history drawer (via footer SESSION) |
| `warm.json` | 🟡 | warm-context widget — **store not yet created on disk** |
| `doctor` | ✅ | doctor panel |
| `status` | ✅ | vitals bar + status readouts |
| `init` / `migrate` | ⬛ | one-time setup — not a cockpit control |
| `mcp serve` (MCP exposure) | 🔴 | not surfaced — "who else can touch kage's brain" (Fable-flagged) |

**Direction-A gaps to decide in the pitch:** usage ledger (for real limits), identity management + bootstrap (registry empty), reindex (→doctor?), `arm auth` + websearch lifecycle (setup surfaces?), learn version/rollback, MCP-exposure readout, `warm.json` creation.

---

## Direction B — Frontend → Backend (does each cockpit element have a real backend?)

| Cockpit element | Backend it maps to | Status |
|---|---|---|
| identity switcher | `identity.py` registry | 🟡 real, but **data empty (needs bootstrap)** |
| project switcher + `[cwd]` tag | `_resolve_context` / `where` | ✅ |
| engine path "which model is answering" | routing + per-turn report from engine | 🟡 engine must EMIT the live answering model |
| model override dropdown | provider config + route | ✅ |
| search → memory browser | `recall` / `list` | ✅ |
| queue badge + waiting-on-you | 4 real queues (staging/approval/privacy_queue/pending_learned + calendar proposals) | ✅ |
| audit button/drawer | audit.jsonl | ✅ |
| settings → doctor | `doctor` | ✅ |
| theme toggle / datetime | pure client | ⬛ no backend needed |
| arm-acct line (email + note count) | note count ← memory_identities ✅; email ← vault `sensitive.json` (EMAIL1–5), flat, not identity-mapped | 🟡 values exist, mapping doesn't |
| shadow-log "while away" | scout_runs + staging + monitor + corrections counts | ✅ derivable |
| Today — events | calendar arm (read) | ✅ |
| **Today — "assembled tasks"** | **no single source** (synthesis of cal/notes/agent follow-ups) | 🔴 needs a defined assembly, or stays derived |
| Today — manual task add | none | 🔴 seam-marked "not persisted" |
| agent cards (scout/librarian/monitor) | agent `status` | ✅ |
| **monitor on/off toggle** | `kage monitor pause/resume` | ✅ **now REAL (Cycle 35)** |
| monitor/scout schedule lines | scout_runs + launchd state | ✅ |
| model-limits counts | audit.jsonl provider+ts | ✅ (bars); % needs ledger 🔴 |
| correction ledger | learn_state / pending_learned | ✅ |
| **the moving line (% local/wk)** | derivable from audit.jsonl | 🟡 no stored weekly series — needs a compute step |
| arm receipts | audit.jsonl arm records | ✅ |
| chat thread / turns | sessions / session_turns | ✅ |
| answer receipt (local/triage/arms/masked) | per-turn provenance | 🟡 engine must EMIT it |
| provenance chips | retrieved notes + gate outcome | 🟡 engine must EMIT per turn |
| egress diff | gate substitution map | 🟡 engine must EMIT per turn |
| composer | `/v1/chat/completions` | ✅ |
| warm-context widget | warm.json | 🟡 store not yet created |
| privacy gate (masked/review/vault) | gate + privacy_queue + sensitive.json | ✅ |
| wall-integrity counts | audit.jsonl `arm_blocked` events (arms.py:316) + memory_identities | ✅ derivable (verified) |
| vitals: RAM | psutil | ✅ |
| vitals: session → history | sessions | ✅ |
| vitals: cloud-24h spark | audit.jsonl (24h egress) | 🟡 derivable, needs compute |
| vitals: arms dots | arm health | ✅ |
| vitals: warm ring / mask→rest | warm hit-rate / gate session count | ✅ / ✅ |
| **vitals: uptime** | needs a real process/daemon source | 🔴 |
| scout digest drawer | scout digest md | ✅ |
| **memory browser "open link"** | identity-scoped `browser.open` per profile | 🔴 **profiles NOT configured — honest seam; the arm doesn't exist yet** |
| doctor panel | doctor checks + monitor_alerts | ✅ |
| sessions drawer | sessions / session_turns | ✅ |
| ambient identity banner + tints | identity class | ✅ |

**Direction-B gaps (cockpit shows it, backend thin/absent):** Today assembled-tasks (no source), manual task persistence, model-limits % (no ledger), moving-line series, per-turn provenance/receipt/egress-diff emission from engine, warm.json creation, wall-integrity countable blocks, uptime source, memory-browser identity-scoped open-link (arm doesn't exist), identity registry empty.

---

## The read-endpoints the pitch will need (derived from the ✅/🟡 rows)

Read: `/limits` (audit-derived counts + config), `/memory` (recall/list, wall-scoped), `/audit` (tail jsonl), `/queue` (4 sources merged), `/doctor`, `/sessions`, `/status` (vitals: RAM/warm/arms/session/uptime), `/warm`, `/today` (calendar + assembled tasks), `/identity` (registry), `/agents` (scout/librarian/monitor status + schedules), `/learn` (ledger + versions), per-turn provenance on the chat stream.
Write/action: queue approve/reject/vault/allow/skip/accept, **monitor pause/resume (DONE)**, calendar approve→execute, identity-scoped browser.open (needs the arm).

## Net-new backend work the pitch must scope (not just wiring)

1. **Usage/quota ledger** — so model-limits % is real (or keep counts + drop %).
2. **Identity bootstrap + registry population** — cockpit identities are hardcoded; registry is empty.
3. **Per-turn provenance emission** — engine/serve must return receipt + provenance chips + egress-diff data per answer.
4. **`browser.open` identity-scoped arm** — for the memory-browser open-link (profiles).
5. **Today task-assembly** source (or accept it's derived/synthetic).
6. **Small compute helpers** — moving-line weekly series, cloud-24h spark, wall-integrity block counts, uptime.
7. **warm.json** lifecycle (create-on-first-use).

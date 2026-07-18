# Cockpit ↔ Backend — MASTER Gap List (consolidated)

*The single pre-pitch checklist. Combines: (1) this session's complete two-way study (`cycle-36b-coverage-study.md` + `cycle-36a-coverage-audit.md`), (2) the Fable "what's missing in the UI" pass that produced the 7 new panels this session, and (3) the 2026-07-15 Batch A/B awareness-rail additions. Every item appears once, with status. Detailed backing in the two companion docs.*

**Status key:**
`✅ DONE` UI built + backend real · `🔧 WIRE` backend ready, just expose it · `📊 COMPUTE` derive from audit.jsonl (small helper) · `🔴 BUILD` net-new backend · `➕ ADD-UI` backend exists, no cockpit surface yet · `⬛ SKIP` intentional.

---

## 1 · Already DONE this session (UI built + a real backend behind it)
*(from the Fable panel pass + Batch A/B — do NOT re-scope, only wire)*

| Item | Backend | Status |
|---|---|---|
| Unified "Waiting on you" queue (4 sources) | staging_queue / approval_queue / privacy_queue / pending_learned / calendar proposals | ✅ / 🔧 wire approve-reject routes |
| Memory browser (search/list) | recall / list / memory_fts | ✅ / 🔧 |
| Audit drawer | audit.jsonl | ✅ / 🔧 (rebuild taxonomy on real types — see §4) |
| Doctor panel | `doctor` checks | ✅ / 🔧 |
| Session history | sessions / session_turns | ✅ / 🔧 |
| Monitor on/off toggle | `monitor pause/resume` | ✅ **backend shipped Cycle 35** / 🔧 |
| Agent schedule readouts | scout_runs + launchd | ✅ / 🔧 |
| Privacy vault readout | sensitive.json | ✅ / 🔧 |
| Monitor alerts | monitor_alerts table | ✅ / 🔧 |
| Project-source `[cwd]` tag | `where` / _resolve_context | ✅ / 🔧 |
| Model-limits call counts | audit.jsonl provider+ts | ✅ / 📊 |
| Wall integrity | audit.jsonl `arm_blocked` + memory_identities | ✅ / 📊 (verified derivable) |
| Arm receipts | audit.jsonl arm records | ✅ / 🔧 |
| Ambient identity tint / banner | identity class | ✅ |
| Shadow log "while away" | scout_runs + staging + corrections | ✅ / 📊 |
| Guard badges | `neutralize` events | ✅ / 🔧 |
| Answer receipt — *which model / N masked* | engine returns `{provider, withheld_count}` | ✅ / 🔧 (flow to UI) |

## 2 · COMPUTE-over-audit (derivable, needs a small helper — no new store)
| Item | Source |
|---|---|
| Model-limits % → keep counts, or build ledger | audit.jsonl (counts ✅; % needs ledger 🔴) |
| Moving line (% local / week) | audit.jsonl provider+ts, weekly bucket |
| Cloud-24h sparkline | audit.jsonl 24h egress |
| Wall-integrity per-identity counts | audit.jsonl `arm_blocked` |
| Shadow-log counts | scout_runs / staging / corrections |

## 3 · NET-NEW BACKEND (real build — the heart of the pitch) 🔴
| Item | Why it's net-new |
|---|---|
| **Identity bootstrap** — populate registry (empty `{"identities":[]}`) | + **map vault emails → identities** (EMAIL1/2→personal, 3→school, 4→family, 5→burner; confirmed) + **per-identity arm overrides** (all arms currently `personal`) |
| **Per-turn provenance emission** | engine emits only `{provider, withheld_count}` — needs triage rating, arms-fired list, egress-diff substitution pairs, per-note gate outcome |
| **`browser.open` identity-scoped arm** | for memory-browser "open link" (browser arm is headless fetch; no open capability) |
| **Today task-assembly** source | no task store exists — synthesize (calendar + note follow-ups + agent queue) or accept synthetic |
| **`warm.json` lifecycle** | store not created on disk; warm widget has nothing to read |
| **Uptime source** | no process/daemon uptime wired |
| **Usage/quota ledger** *(optional)* | only if real model-limits % is wanted (else keep counts) |

## 4 · ADD-UI (backend exists — cockpit just doesn't surface it yet) ➕
**SURFACED 2026-07-17** — every item below now has an honest-seam cockpit surface (published to the live artifact). This closes PART B's "backend has it, frontend doesn't." The *data wiring* is still the pitch's job — these fold into §1's "UI built + 🔧 wire" pattern. Only the one item that needs net-new backend (real rail data ↔ identity bootstrap) stays in §3.

| Item | Backend that exists | Where surfaced |
|---|---|---|
| ✅ **Layer-6 learn: prompt versions + rollback** | learned_prompts / learn_state | Correction ledger — router `v5` + `⟲ rollback` (live) |
| ✅ **Self-learning loops: EPM + CTM** | learn.py / librarian.py | Correction ledger — Librarian EPM `v3` + CTM few-shot |
| ✅ **Learn accept / view-diff** (pending prompt) | pending_learned.json (24KB, real) | Queue `learn` section (was already done) |
| ✅ **Identity management** (readout; CRUD stays CLI by "awareness over control") | identity.py | Doctor — `identity registry · 4 · groups: none · kage identity (CLI)` |
| ✅ **MCP exposure readout** (`mcp_allow_writes:true` + 4 tools) | mcp_server.py | Doctor — **Exposure** tier (`writes ON` amber) |
| ✅ **Serve status** (endpoint up? token) | serve.py | Doctor — **Exposure** tier (`serve /v1 · :8765 · token-gated`) |
| ✅ **Triage-backend chip** (qwen3 vs FoundationModels) | fm.py / auto_triage_backend | Doctor — `triage backend · qwen3 · FM opt-in` |
| ✅ **Task-class in receipt** (code/research/…) | Layer-4 `_classify` | Chat receipt `rflow` (was already done) |
| ✅ **Websearch lifecycle** (install/status) | websearch.py | Doctor — `websearch · SearXNG · :8888 · installed` |
| ✅ **Vault add/scan; allowlist (two-pass detail)** | sensitive.py / gate.py `allow` | Privacy widget — `2 ALLOW` row + `add / scan · kage sensitive` |
| ✅ **Reindex action** (→ doctor) | `reindex` | Doctor — `index maintenance` + `reindex` button (live) |
| ✅ **Config readouts** (cloud_provider, ollama_think/num_ctx, routing) | config.json | Doctor — `routing · cloud=claude · think=on · num_ctx 16384` |
| ✅ **Richer audit types** in the drawer | `internal_arm_call`, `neutralize_unavailable`, `context_window_filled`, `warm_fact_dropped`, `scout_fetch/report`, `librarian_bootstrap` | Audit drawer — +6 rows (11 → 17 shown) |
| 🔴 **Real identity/project/limits data** behind hardcoded rails | — | **stays §3** (ties to identity bootstrap) |

## 5 · SKIP (intentional — do not build) ⬛
`forget` · `import` / import drop-zone *(prior Fable item #11, dropped)* · `init` · `migrate` · `arm auth` · `monitor install/uninstall` · `scout bootstrap` · `websearch install/uninstall` as controls · `remember` as a direct write (Librarian is sole writer) · raw observe AX event stream.

---

## Reconciliation note — nothing lost from prior checks
- **Fable "what's missing" pass (7 panels):** items 1,2,3,6,7,8,9,10,14 → **§1 DONE**; item 4 (Layer-6) → split: ledger DONE, versions/rollback → **§4**; item 5 (real rail data) → **§3/§4** (identity bootstrap); item 11 (import) → **§5 SKIP**; item 12 (usage ledger) → **§3**; item 13 (MCP) + 15 (triage chip) → **§4**.
- **Batch A/B (2026-07-15):** all 10 built as UI (**§1**); their backend-completeness now tracked — egress-diff/receipt/provenance (A1-3) need emission (**§3**), moving-line (B6) needs compute (**§2**), wall-integrity (B8) derivable (**§2**), the rest real.

## The pitch, in one sentence
Most of the cockpit is **§1 wiring** over shipped backends; the actual build is **§3 (net-new)** — dominated by **identity bootstrap** and **per-turn provenance** — plus **§2 compute helpers**; **§4** is optional UI adds where the backend already exists; **§5** stays untouched.

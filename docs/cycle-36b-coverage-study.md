# Cockpit ↔ Backend — Complete Two-Way Study

*Exhaustive study (2026-07-16), verified against `cli.py`, `mcp_server.py`, `serve.py`, `engine.py`, `arms.py`, `identity.py`, `gate.py`, the sqlite schema, `~/.kage/*`, and the full cockpit HTML. Companion to `cycle-36a-coverage-audit.md` (the row-by-row matrix). This doc is the two GAP lists, grouped and complete.*

Verdicts: 🔴 real gap (build or seam) · 🟡 partial (data/derivation exists, needs work) · ⬛ intentional (drop / setup-only / by-design).

---

## PART A — Missing from the BACKEND, that the FRONTEND shows
*(cockpit displays or implies it; backend doesn't fully back it — "frontend fiction to resolve")*

**Identity & accounts**
- 🔴 **Identity registry empty** — `identities.json = {"identities": []}`; cockpit's 4 identities are hardcoded.
- 🟡 **Emails → identity mapping** — the 5 real emails live in the PII vault (`sensitive.json`, EMAIL1–5) but flat/unmapped. Bootstrap can seed from them; the map (personal→EMAIL1/2, school→EMAIL3, family→EMAIL4, burner→EMAIL5) must be set + confirmed.
- 🔴 **Per-identity arm routing** — all 4 arms in config are `identity=personal`; switching to school in the cockpit does NOT route gmail/calendar to a school account. Needs per-identity arm overrides.

**Chat provenance (the receipts under each answer)**
- 🟡 **"Which model answered" / "N masked"** — `engine.answer_once` DOES return `{provider, withheld_count}`, so these are backable; they just need to flow to the receipt + topbar engine indicator live.
- 🔴 **Triage rating, arms-fired list, egress-diff substitution pairs, per-note gate outcome** — NOT emitted by the engine today. The expandable receipt / provenance chips / egress-diff need a richer per-turn provenance payload.

**Awareness rails (derivable but no store/compute yet)**
- 🔴 **Model-limits %** — no usage/quota ledger exists. Call **counts** ARE derivable from `audit.jsonl` (✅). Either build the ledger for real %, or keep counts + drop % (seam).
- 🟡 **Moving line (% local / week)** — derivable from `audit.jsonl` provider+ts, but no stored weekly series; needs a compute step.
- 🟡 **Cloud-24h sparkline** — derivable from `audit.jsonl` (24h egress), needs compute.
- ✅ **Wall-integrity counts** — derivable from `audit.jsonl` `arm_blocked` events (verified) + `memory_identities`.

**Today panel**
- 🔴 **"Assembled tasks"** — NO task store anywhere (grep found only routing `task_class`). The list is cockpit-invented; needs a real assembly source (calendar + note follow-ups + agent queue) or stays synthetic.
- 🔴 **Manual task-add** — not persisted (already seam-marked).

**Memory browser**
- 🔴 **"Open link" identity-scoped** — no `browser.open` capability exists; the browser arm is headless *fetch*. `identity_arm_overrides` exists but returns `{}`. Needs a new profile-scoped open arm (the honest seam).

**Vitals / stores**
- 🔴 **`warm.json`** — the warm-context store isn't created on disk yet (widget has nothing to read).
- 🔴 **Uptime** — no process/daemon uptime source wired.

---

## PART B — Missing from the FRONTEND, that the BACKEND has
*(real backend capability with no cockpit surface)*

**Memory / context engine**
- ⬛ `forget` (dropped — deferred), `import` (dropped — undercuts Librarian-sole-writer).
- 🔴 `reindex` — maintenance, unsurfaced (candidate: doctor panel action).
- ⬛ `remember` as a direct write control — by design (Librarian is sole writer; reaches memory via the queue).

**Identity subsystem**
- 🔴 `identity set-class / add-account / bootstrap / repair` — identity management has NO cockpit surface at all.
- 🔴 **Identity groups** (shared memory pool, distinct arm routing) — not surfaced.
- 🔴 **Identity class read-only/quarantine enforcement** is shown (badges), but managing it isn't.

**Layer-6 learning (the project's stated deliverable)**
- 🔴 `learn --status` — active prompt version per task-class, not surfaced (ledger shows only the count-to-7).
- 🔴 `learn --rollback` — prompt version rollback, not surfaced.
- 🔴 `learn --librarian` (EPM — learns from rejections) + **Librarian CTM** (approvals few-shot) — the self-learning loops are invisible.
- 🟡 `pending_learned.json` (24KB, a real pending prompt) — the queue "learn" section models it, but the accept/view-diff isn't wired.

**Privacy / gate**
- 🟡 `sensitive add / scan` — vault is shown read-only (count); adding/scanning patterns isn't a control.
- 🟡 **Two-pass detail** — Pass-1 (vault silent redaction) vs Pass-2 (generic PII + allowlist/queue) is only partially legible; `allow list/add/remove` maps to the privacy queue but the allowlist itself isn't shown.
- 🟡 `guard.sanitize_fact` (warm-fact sanitization) + the `warm_fact_dropped`/`warm_bar_dropped` events — not surfaced.

**Routing (Layer 4)**
- 🔴 **Task-class** (code / research / multimodal / reasoning / chat) — the classification isn't shown in the receipt.
- 🔴 **Triage backend** (qwen3 vs FoundationModels, Cycle 34 `auto_triage_backend`) — not surfaced (Fable's "triage-backend chip").
- 🟡 **Cost-aware down-routing** (`auto_downrouted_local`) — only in the audit drawer, not celebrated on the moving line.

**Config / system knobs** (cockpit has NO settings surface — mostly by "awareness over control", but some deserve READOUTS)
- 🔴 **MCP exposure** — `kage mcp serve` + 4 tools + `mcp_allow_writes: true`; "who else can touch kage's brain" is invisible (Fable-flagged).
- 🔴 **Serve status** — is the `/v1` endpoint up, token-gated; not surfaced.
- 🔴 **Config readouts** — default `cloud_provider`, `ollama_think`, `ollama_num_ctx`, routing-table override — not shown.
- 🔴 **`websearch install/uninstall/status`** — SearXNG lifecycle; unsurfaced (usage shows in arm receipts).
- ⬛ `arm auth`, `init`, `migrate` — setup/one-time.

**Agents**
- ⬛ `monitor install/uninstall`, `scout bootstrap` — setup (pause/resume IS surfaced now).
- 🔴 `librarian scan / status` — not surfaced.
- 🟡 **Observe AX event stream** (app-switch/typing-pause) — Monitor's *input*; the digest is shown, the raw events aren't (probably fine).

**Audit drawer — richer than it models**
- 🟡 Real `audit.jsonl` types NOT in the drawer's taxonomy: `internal_arm_call` (427), `arm_blocked`, `neutralize_unavailable` (39 — a fail-open guard signal worth surfacing), `warm_fact_dropped`, `warm_bar_dropped`, `context_window_filled` (7 — the num-ctx tripwire), `scout_fetch`/`scout_report`, `librarian_bootstrap`. And `route`/`gate` are fields on `dispatch`, not types — the drawer's row model must be rebuilt on real records.

---

## Summary — the real work, deduped

**Net-new backend (build):** identity bootstrap + email mapping + per-identity arm overrides · per-turn provenance emission (triage/arms/egress-diff/gate-outcome) · `browser.open` identity-scoped arm · Today task-assembly source · `warm.json` lifecycle · uptime source · (usage ledger — or drop model-limits %).

**Compute-over-audit (small helpers, no new store):** model-limits counts · moving-line weekly % · cloud-24h spark · wall-integrity `arm_blocked` counts · rebuild audit-drawer taxonomy on real types.

**New frontend surfaces to add (backend already exists):** learn version/rollback + self-learning loops · identity management · MCP-exposure + serve-status readout · triage-backend + task-class chips · websearch lifecycle · reindex/doctor actions · vault add/scan · richer audit types.

**Pure wiring (backend ready, expose it):** queue (4 sources) · audit tail · memory recall/list · sessions · doctor checks · arm receipts · privacy/vault read · monitor pause-resume · warm ring · RAM · wall-integrity.

**Intentional (leave):** forget, import, init, migrate, arm auth, monitor/websearch install-uninstall, remember-as-direct-write.

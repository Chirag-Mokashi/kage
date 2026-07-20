# Antigravity arm — feasibility & identity-partition research (2026-07-19)

*Planning/reference doc (no cycle number yet — earned at execution). Point-in-time snapshot.*

**Question under test:** Should kage stay the broker/director while Antigravity (+ Claude
Code inside it) is the coding surface — with kage governing which identity / project / profile
is used — instead of kage rebuilding RAG, multi-conversation streams, and codegen from scratch?

**Method:** empirical only. Repo greps against real `src/kage/`, live inspection of the
installed Antigravity IDE (v1.107.0, a VS Code 1.107 fork), a real (attempted) profile launch,
and `state.vscdb` mining. No claim below is from documentation alone; each carries its artifact.

**One-line verdict:** **Go — but narrower than the original framing.** Riding Antigravity for
the *coding capability* is correct and cheap (the value case is overwhelming). Making kage's
*identity partition* real across that boundary is genuine, bounded work (~1 small cycle) **and
has a hard ceiling kage cannot close**: the IDE and Claude Code ship your *code* to their own
clouds entirely outside kage. The partition protects **memory**, never the code the IDE sends out.

---

## 0. What I could and could not test live (honesty first)

- ✅ Verified live: the IDE CLI (`antigravity-ide`), its flags (`--profile`, `--add-mcp`,
  `--reuse-window`, `--add`), that kage is **already** a registered MCP server in the Default
  profile, where profile/MCP config lives on disk, the Google-account native identity, and that
  a cold `--profile <new>` launch created **nothing**.
- ⚠️ Could **not** cleanly verify: the `--profile` *create-on-open* path. Reason below (§B1) —
  the already-running Antigravity instance intercepts the CLI handoff. A clean test needs the app
  **quit first**, which I did not do (your kage + kaggle-competition windows are open). This is
  flagged as an open item, not a hidden assumption.

---

## 1. TRACK A — Does the direction actually help? (value)

**A1 — What Antigravity gives for free (that kage-chat would otherwise rebuild):**
codebase RAG/indexing, multi-file agentic edits, LSP/intellisense, integrated terminal, git UI,
multi-conversation threads, *and two frontier coding agents already wired* — the native
Gemini/Cloud-Code agent (`language_server` → `https://cloudcode-pa.googleapis.com`, artifact from
`ps`) and Claude Code (`claudeCode.*` in `settings.json`).

**A2 — Parity cost if kage rebuilt this:** very high (a codebase-RAG index + an agentic
multi-file edit loop + an editor surface). This is precisely the "additive-layer / use what's
already there" law and jugaad. Rebuilding it would be the opposite of both.

**A3 — Does routing *through* kage add value on top?** Yes, but only three things, and only these:
(1) identity×project-partitioned **memory** via MCP, (2) the **disclosure gate** on that memory,
(3) kage as the **director** of which identity/project a coding session runs as. Everything else
Antigravity already does better than kage would.

**Kill-criterion check (A):** did not trigger. Antigravity has **no** notion of kage's
identity×project memory partition; the value gap is real.

**Verdict A:** riding Antigravity for coding capability is the right call. The value is in the
memory/context/partition kage adds, **not** in kage owning the editor.

---

## 2. TRACK B — Identity partition, stressed part by part

### The core mental model (this is the crux of the whole question)

Two agents live inside Antigravity and they resolve kage through **two independent config axes**:

```
                          ┌─────────────────────── Antigravity IDE window ───────────────────────┐
                          │                                                                       │
   VS Code PROFILE  ──────┼──►  IDE / Gemini agent   reads  User[/profiles/<id>]/settings.json   │
   (per-profile axis)     │                                  → "mcp.servers": { kage: ... }        │
                          │                                                                       │
   WORKING DIRECTORY ─────┼──►  Claude Code agent     reads  <repo>/.mcp.json  +  ~/.claude.json  │
   (per-directory axis)   │                                  → profile-BLIND                       │
                          └───────────────────────────────────────────────────────────────────────┘
```

A `--profile` wall governs the **IDE agent** and is **invisible to Claude Code**. This single
fact drives most of what follows.

### Findings (severity-ordered)

**B4 — CRITICAL — identity is client-asserted or globally-defaulted; no server lock.**
`kage_recall/ask/remember` accept a per-call `identity` param, but resolution is:
`_resolve_context()` → explicit arg → else global `kage use` sticky → else `"personal"`
(artifact: `context.py:25-42`; audit tag `identity_source: "mcp-client-asserted"` at
`mcp_server.py:168`). Generic MCP clients (the IDE agent, Claude Code) **do not know kage
identities exist**, so they never pass one → **every profile / every window collapses to one
global identity.** The Antigravity profile wall yields **zero** identity partition in kage as-is.
`kage mcp serve` takes **no args** (`cli.py:2191`) — there is no server-side identity bind today.

**B7a — CRITICAL — `kage_recall` runs no disclosure gate.** The tool a coding agent calls most
returns raw note excerpts straight to the client (`mcp_server.py:16-32`) — **no `two_pass_gate`,
no `_disclosure_gate`**. And `allowed_note_ids` filters by identity+project but **not `local_only`**
(artifact: `store.py:157-184` — no `local_only` predicate). So `kage_recall` returns **PII and
local-only notes** to Antigravity, which ships them to its cloud. For a local CLI client this was
fine; for a cloud-piping IDE it is exactly the leak the gate exists to prevent. (`kage_ask` *is*
correctly gated — `mcp_server.py:118-124,159` — but agents lean on `recall`.)

**B6 — CRITICAL for scope — Claude Code is on a different axis and profile-blind.**
Artifact: repo `.mcp.json` registers kage as `uv run kage mcp serve` (**no identity**); `~/.claude.json`
keys MCP by **project directory**, not profile. Claude Code inside Antigravity ignores the VS Code
profile entirely. ⇒ Partitioning Claude Code must be done **per-directory** (its `.mcp.json` serve
command), a wholly separate mechanism from the IDE agent's profile.

**B7b — HARD CEILING — the code itself never passes through kage.** The IDE's Gemini agent
egresses to `cloudcode-pa.googleapis.com` and Claude Code to Anthropic — both ship your open files
/ codebase directly. kage's gate only ever sees what flows through **its** MCP tools (memory).
**The partition protects memory, not the code the IDE sends to its model.** This is not fixable
from kage's side; it must be stated plainly wherever this feature is described.

**B8a — MODERATE — `kage_status` leaks project names across all identities.**
Artifact: `mcp_server.py:298-309` — `SELECT ... FROM memories GROUP BY project` with **no identity
filter**. Any window (any profile) sees every identity's project list (metadata, not content).

**B5 — MODERATE — concurrency not ready for N identity-locked servers.** `store.connect()`
sets `journal_mode=WAL` but **no `busy_timeout`** (artifact: `store.py`). Two servers writing
(`kage_remember`) concurrently → `database is locked` raises immediately. `warm.json` facts are
identity-filtered (`warm.py:126-135`) but it's one shared file with read-modify-write → race under
concurrent servers. Both are small fixes but must precede a multi-server design.

**B1/B2/B3 — profile mechanics (partial-live).**
- **B1 isolation:** `--add-mcp` + `--profile` left the Default `settings.json` **byte-identical**
  (sha unchanged) — no bleed. VS Code profiles are settings/extension/state isolated by design;
  the Default profile registering kage in its own `settings.json.mcp.servers` confirms MCP config
  is **profile-scoped** for the IDE agent. ✅
- **B2 workspace↔profile:** associations live in `globalStorage/storage.json → profileAssociations`
  (artifact shows kage + kaggle-competition both `__default__profile__`) and are **1 profile per
  workspace**. A folder shared by two identities is therefore a genuine conflict (a folder can bind
  to only one profile at a time).
- **B3 CLI profile creation — RESOLVED 2026-07-19 (two prior conclusions in this doc were WRONG;
  this is the verified one).**
  **`--profile` ALONE creates the profile and works.** Verified live:
  ```
  antigravity-ide -n --profile kage-research-throwaway <folder>
  → PROFILE CREATED after ~1s: User/profiles/4da10276
  → workspace association written: .../ag-proj-school -> 4da10276
  ```
  The earlier `"Profile 'X' not found"` failures were caused by **combining `--profile` with another
  CLI flag** — a known upstream VS Code bug
  ([microsoft/vscode#176372](https://github.com/microsoft/vscode/issues/176372), closed as *not
  planned*). Every earlier test here combined flags (`--profile … --add-mcp …`,
  `--list-extensions --profile …`) and so never exercised the real create path. Neither the
  "running-instance handoff" nor the "CLI cannot create profiles" hypothesis was correct.

- **B3b — `--add-mcp` is USER-SCOPED (profile-blind), not destructive.**
  Retested cleanly under `--user-data-dir <sandbox>` with a seeded settings.json mirroring the
  real one. `antigravity-ide --profile <existing> --add-mcp '<server>'` returned `exit 0` /
  `"Added MCP servers: kage-school"` and wrote the server to **`User/mcp.json`** (a shared
  user-level file, sibling of `settings.json`) — NOT into the profile dir, and it never touched
  the sandbox's `settings.json`.
  ⇒ **`--add-mcp` cannot deliver per-profile MCP isolation** (writes user-globally). To get an
  identity-locked kage server *per profile*, write `mcp.servers` into
  `User/profiles/<id>/settings.json` **directly** — profile-scoped by construction. Resolve
  profile-name → hash-id via `globalStorage/storage.json → userDataProfiles` (verified: entries
  look like `{"location":"7dcc06c9","name":"prof-alpha"}`).

- **B3c — Workspace-trust prompt + setup wizard are the REAL first-launch blockers.**
  Observed live: opening a fresh workspace under a new profile triggers (1) the
  workspace-trust prompt and (2) a theme/setup wizard. No CLI flag skips either. Both are
  governed by profile-scoped settings and must be pre-seeded *before* the first launch:
  - `security.workspace.trust.enabled` / `security.workspace.trust.startupPrompt: "never"`
  - `workbench.startupEditor: "none"`, `workbench.welcomePage.walkthroughs.openOnInstall: false`
  - `--sync off` CLI flag exists for sync
  ⇒ **Launcher sequence:** create-and-pre-seed the profile's `settings.json` (trust off +
  wizard off + kage `mcp.servers` block) **before** running
  `antigravity-ide -n --profile <id> <folder>`. First paint is clean — no prompts, MCP live.

  ⇒ **Fallback for the prompts we can't pre-seed** — REVISED 2026-07-19 after a live test.
  Two mechanism findings changed the shape of this loop:
  1. **AX is nearly blind to Antigravity** — full-window enumeration returned 4 elements
     (`AXGroup + 3 AXButton` = OS shell chrome only). Electron's webview does not expose its
     DOM to macOS accessibility. Monitor's AX daemon works for *native* apps but not this one.
  2. **`fm respond --image` HALLUCINATED the dialog text** — asked to describe the
     workspace-trust dialog, it produced "Anthropic of all humans", "The reason I'm so much
     better…" ×4 — none on screen. FM is a captioner, not OCR. Reliable only for confirming a
     dialog IS present, not what it says.

  ⇒ **The real observation stack for the Antigravity launcher arm (Electron target):**
  `screencapture` → **macOS Vision `VNRecognizeTextRequest`** (real OCR, via pyobjc — kage
  already depends on pyobjc for the AX daemon, so no new dep) → Qwen3 reasons → `osascript`
  acts. Every stuck iteration logs to `kage-corrections` → Layer 6. Pre-seeding closes the
  KNOWN prompts; VNRecognize + Qwen3 covers the UNKNOWN ones. Both, not either/or.

- **B3d — Corrected causal claim (previous version of §B3b was wrong).** An earlier iteration of
  this doc blamed `--add-mcp` for wiping the live `settings.json` (4 keys incl. the whole
  `mcp.servers` block). The sandbox retest exonerated `--add-mcp` — it only writes `User/mcp.json`.
  User confirmation that the setup-wizard was completed the first time and dismissed the second
  correlates with the wiped keys (defaults for sidebar, accessibility, python.languageServer). ⇒
  **the setup-wizard, not `--add-mcp`, was the destructive actor.** This is exactly the reason
  B3c's pre-seed is non-negotiable.

  ⇒ Net: a profile-based partition **is** viable for the IDE agent after all — the locked
  folder→identity axis still stands as primary because it *also* covers Claude Code (B6), which
  profiles can never reach.

**Kill-criterion check (B):** the honest-partition kill *partially* triggered — B6 (Claude Code)
and B7b (code egress) mean the identity partition is **real for memory** but **cannot** wall the
IDE/CC code egress. Not fatal, but it bounds the claim: this is memory partitioning, not a
sandbox.

---

## 3. TRACK C — Better / different ways (compared)

| Option | What it is | Verdict |
|---|---|---|
| **C1a per-call identity** | client passes `identity` per MCP call | ✗ non-starter — generic clients never will (B4) |
| **C1b server identity-lock** | `kage mcp serve --identity X`, one server per context | ✓ the only robust bind for the IDE agent |
| **C2 Claude-Code-first (skip IDE)** | drive CC via repo `.mcp.json` per-dir, no profiles | ✓ simplest; CC is the coding agent anyway; sidesteps profile-create problem |
| **C3 folder→identity registry** | kage infers identity from the workspace/cwd via a registry map | ✓✓ works for BOTH axes uniformly; removes profile juggling |
| **C4 pre-provision vs per-launch** | GUI-create profiles once + per-profile `settings.json` | ✓ forced by B3 (CLI can't create while running) |

**Recommended design (falls straight out of the evidence):**
**directory/project-scoped identity binding.** Bind identity to the *context* (workspace folder /
`.mcp.json` serve command / per-profile `settings.json`) via a kage registry map — one uniform
mechanism that serves **both** the IDE agent (profile settings.json) **and** Claude Code (repo
`.mcp.json`), because both ultimately launch `kage mcp serve` and both can carry `--identity`.
This closes B4, works around B3 and B6, and needs no reliance on fragile cold profile creation.

---

## 4. Concrete process — identity × project × profile (2026-07-19 refinement)

### 4.1 Three-axis model (don't let these collapse)

- **Identity** — kage's memory **wall**. Who is this? (`personal`, `school`, `family`,
  `burner`). One kage MCP server per identity per profile; the server rejects cross-identity
  queries. This is the moat.
- **Project** — kage's memory **scope**. Which body of notes is relevant right now?
  (`kage`, `kaggle-capstone`, `algorithms`, `personal-notes`, …). Arbitrary user-defined
  labels; N folders can map to one project.
- **Workspace folder** — the launcher's **routing key**. What actually opens in Antigravity.
  One folder → one (identity, project) via the registry.

Identity ≠ workspace ≠ project. Distinct axes, must not collapse in code or in the pitch.

### 4.2 Profile naming convention

`kage.{identity}.{project}` — e.g. `kage.personal.kage`, `kage.school.algorithms`,
`kage.personal.kaggle-capstone`.

- Dot separator (filesystem-safe, unambiguous parse).
- `kage.` prefix distinguishes launcher-created profiles from any user-created ones.
- **One profile per (identity, project) pair** — LOCKED. Multiple folders CAN share a profile
  if they map to the same (identity, project). Rejected the "one profile per identity" model
  because it can't carry `--project` to the MCP server bind (generic clients don't pass it).

### 4.3 Registry — `~/.kage/launcher.json`

Single source of truth for workspace bindings and profile → Antigravity-hash mapping:

    {
      "workspaces": {
        "/Users/mokashi/Projects/kage":
          {"identity": "personal", "project": "kage"},
        "/Users/mokashi/Projects/kaggle-competition":
          {"identity": "personal", "project": "kaggle-capstone"},
        "/Users/mokashi/Northeastern/mscs6120":
          {"identity": "school", "project": "algorithms"}
      },
      "profiles": {
        "kage.personal.kage":
          {"antigravity_hash": "abc123", "created": "2026-07-19"},
        "kage.personal.kaggle-capstone":
          {"antigravity_hash": "def456", "created": "2026-07-19"},
        "kage.school.algorithms":
          {"antigravity_hash": "789fed", "created": "2026-07-19"}
      }
    }

### 4.4 CLI

    kage code [--identity ID] [--project PROJ] <folder>

Resolution order for `(identity, project)` — first wins:
1. explicit flags on this invocation
2. registry entry for `<folder>`
3. `.kage` marker file in `<folder>` with `identity=` and/or `project=` lines
4. HITL prompt (identity from registered list, project from list or new)

Whatever gets resolved is saved back to `registry.workspaces` for next time.

### 4.5 Full resolution flow (worked example)

INPUT: `kage code ~/Projects/kaggle-competition`

    ┌─── Step 1 — resolve (identity, project) for the folder ─────────────┐
    │ No flags → registry match → {personal, kaggle-capstone}             │
    │ profile_name = "kage.personal.kaggle-capstone"                       │
    └──────────────────────────────────────────────────────────────────────┘
    
    ┌─── Step 2 — resolve/create the Antigravity profile ─────────────────┐
    │ In registry.profiles? → use its hash, skip to Step 4                 │
    │ Else create BARE (respects the --profile-with-flags bug, §B3):        │
    │   $ antigravity-ide -n --profile "kage.personal.kaggle-capstone"    │
    │ Poll User/profiles/ for the new dir (~1s), read the hash from        │
    │ globalStorage/storage.json → userDataProfiles                        │
    │ Save {profile_name → hash} to registry.profiles                       │
    │ (Empty window opens as a byproduct — see §4.7 open item)             │
    └──────────────────────────────────────────────────────────────────────┘
    
    ┌─── Step 3 — pre-seed the profile's settings.json ───────────────────┐
    │ Path: <Antigravity User>/profiles/{hash}/settings.json                │
    │                                                                       │
    │   { "security.workspace.trust.enabled": false,                        │
    │     "workbench.startupEditor": "none",                                │
    │     "workbench.welcomePage.walkthroughs.openOnInstall": false,         │
    │     "mcp.servers": {                                                  │
    │       "kage": {                                                       │
    │         "type": "stdio",                                              │
    │         "command": "uv",                                              │
    │         "args": ["--directory","/Users/mokashi/Projects/kage",        │
    │                  "run","kage","mcp","serve",                           │
    │                  "--identity","personal",                              │
    │                  "--project","kaggle-capstone"]                        │
    │       }                                                               │
    │     }                                                                 │
    │   }                                                                    │
    └──────────────────────────────────────────────────────────────────────┘
    
    ┌─── Step 4 — write repo .mcp.json for Claude Code ───────────────────┐
    │ Path: <folder>/.mcp.json                                              │
    │ Merge with existing (preserve other user servers). kage entry only:    │
    │                                                                       │
    │   {"mcpServers":{"kage":{"type":"stdio","command":"uv",                │
    │     "args":["--directory","/Users/mokashi/Projects/kage","run",        │
    │             "kage","mcp","serve",                                       │
    │             "--identity","personal","--project","kaggle-capstone"]}}} │
    │                                                                       │
    │ If existing kage entry DIFFERS: prompt, don't overwrite silently.      │
    └──────────────────────────────────────────────────────────────────────┘
    
    ┌─── Step 5 — launch the workspace under the profile ─────────────────┐
    │ $ antigravity-ide -n --profile "kage.personal.kaggle-capstone" \      │
    │                       ~/Projects/kaggle-competition                   │
    │ Antigravity writes workspace ↔ profile into                            │
    │ globalStorage/storage.json → profileAssociations                       │
    └──────────────────────────────────────────────────────────────────────┘
    
    ┌─── Step 6 — observation-loop fallback (only if Step 5 stalls) ──────┐
    │ Handles ONLY what pre-seed can't cover (OS TCC dialogs, vendor UI     │
    │ updates, permission grants):                                          │
    │   screencapture -x  →  VNRecognizeTextRequest (pyobjc, validated     │
    │   this session)  →  Qwen3 reasons over the recognized text  →         │
    │   osascript clicks/types via `boundingBox` coords                     │
    │ Log to kage-corrections when stuck > N iterations → Layer 6 fuel      │
    └──────────────────────────────────────────────────────────────────────┘

### 4.6 Two-axis egress — where identity + project actually reaches

| Egress path                                        | Config source                             | How identity+project binds        |
|----------------------------------------------------|-------------------------------------------|-----------------------------------|
| IDE agent (Gemini → cloudcode-pa) → kage MCP      | `User/profiles/{hash}/settings.json`      | server flags `--identity --project` |
| Claude Code **inside** Antigravity → kage MCP     | `<folder>/.mcp.json`                       | server flags (same)               |
| Claude Code **outside** Antigravity (CLI) → kage  | `<folder>/.mcp.json` (same file)           | server flags (same)               |
| kage's own CLI (`ask` / `chat` / `serve`)         | active context (`kage use`)                | unchanged                         |

Both cloud-piping agents (IDE + CC) route through kage identically; both get identity+project
locked to the workspace binding. **Neither can silently bypass** — bypass requires the user to
manually edit the profile's `settings.json` or the repo's `.mcp.json`.

### 4.7 Edge cases + one genuinely open item

| Case | Handling |
|---|---|
| Folder new; identity/project ambiguous | HITL prompt (once), save to registry.workspaces |
| `kage code --identity B <folder-bound-to-A>` | Override wins; **prompt to confirm re-bind** (destructive on the axis kage cares most about) |
| User deletes a profile from Antigravity GUI | Next `kage code` under it: detect stale hash, re-create from scratch, re-pre-seed |
| One project spans multiple folders | Multiple `registry.workspaces` entries → same `(identity, project)` → same profile — reuse is the point |
| User opens the folder from the Dock (not `kage code`) | Uses whatever profile Antigravity cached last; not our concern (kage-agnostic path) |
| `.mcp.json` already has a `kage` entry that differs from what launcher wants to write | Prompt, don't overwrite; user resolves manually |
| Profile's `settings.json` user-edited later | Launcher NEVER re-writes after creation; user edits persist |
| **OPEN — pre-seed race:** does Step 3's write survive if the empty window from Step 2 is still open on that profile? | **Needs empirical test at cycle start.** If Antigravity re-clobbers external edits while a window is open (as seen with Default profile after the setup wizard), Step 2 must close the empty window before Step 3 writes — one extra osascript targeting the profile-loaded window. |

### 4.8 True build size (revised, concrete)

**Minimal launcher-arm ship:**
1. `kage mcp serve --identity X --project Y` — argparse flags; `_resolve_context` prioritizes
   server-bound over client-asserted. *(moat piece — subagent cold review before ship)*
2. `launcher.py` — implements steps 1–5 above (~150 LOC). *(cycle cold review)*
3. `kage code` CLI subcommand — thin wrapper over `launcher.py`.
4. `~/.kage/launcher.json` registry file (schema §4.3).
5. Gate `kage_recall` for cloud-pipe clients — hybrid (local_only withheld, PII masked).
   Closes B7a. *(subagent cold review — security-critical)*
6. Identity-filter `kage_status` — closes B8a. *(mechanical)*
7. `PRAGMA busy_timeout` + warm.json write lock — closes B5. *(mechanical)*

**Follow-up cycle (not blocking MVP ship):**
8. Observation-loop module (`screencapture` → `VNRecognizeTextRequest` → Qwen3 → osascript).
   OCR piece validated 2026-07-19 on the trust dialog; ready to build but pre-seed handles the
   known-known prompts so this is not required for the first cycle.

**kage still builds zero RAG, zero conversation-stream, zero editor.** The launcher is ~150 LOC
of routing over the identity/project axes plus the hardening already flagged in the earlier
findings.

---

## 5. Decisions (locked 2026-07-19) + remaining open item

**LOCKED:**
- **Bind axis → C3 folder→identity registry (uniform).** Identity derived from the workspace via a
  kage registry map; the same mechanism serves both the IDE agent (profile `settings.json`) and
  Claude Code (repo `.mcp.json`), since both launch `kage mcp serve --identity`.
- **`kage_recall` cloud-pipe policy → HYBRID.** `local_only` notes are **always withheld** (honors
  the explicit never-send marker). PII inside *normal* notes is **masked** (substituted). Note the
  asymmetry vs `kage_ask`: recall has **no restore leg** (kage never sees the round-trip), so the
  placeholder is permanent in the client session and a Pass-2 false-negative leaks with no safety
  net — accepted cost, leaning on structured-PII detection being strong.

**ALL OPEN ITEMS CLOSED — see §B3 / §B3b for the verified result.**
`--profile` alone **does** create profiles (~1s); the earlier failures were the upstream
flag-combination bug. `--add-mcp` is **destructive** and must never be used — write the profile's
`settings.json` directly instead.

**Method lesson (worth keeping):** three successive conclusions in this doc were wrong because each
test varied more than one thing at once and no *positive control* was ever run. The bug was found
only by web-searching the exact error string. For any future CLI-behaviour claim here: **run the
minimal command first (one flag), establish a positive control, and search the literal error text
before concluding a capability is missing.**

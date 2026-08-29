# Local JARVIS-clone sweep — 2026-08-24 (triggered by the "Umi" video)

*Point-in-time addendum to [personal-ai-landscape-2026-07-27.md](personal-ai-landscape-2026-07-27.md) — that doc is the durable 18-project survey; this one is a narrower, dated follow-up covering 5 new projects surfaced while chasing down an Instagram-viral local voice assistant called "Umi." Read the July doc first for the full framework (Parts 3/4/5/6 — convergences, differentiation, inspirations, positioning); this doc doesn't repeat that scaffolding.*

**Trigger:** Chirag saw a demo video of "Umi" — a local, on-device voice assistant with a particle-orb UI, JARVIS-style personality, and browser-tool execution. No public repo for "Umi" itself was found after real verification (GitHub repo search, GitHub code search on the exact on-screen UI strings, multi-angle web search) — it's most likely an individual's unpublished personal build, consistent with a whole active genre of near-identical from-scratch JARVIS clones. Gemini (asked first) suggested 3 architecturally-similar repos; all 3 verified real via the GitHub API. Two more turned up during a direct search for "Umi" + orb + JARVIS.

**This confirms the pattern already named in Part 3 of the July survey** ("Whisper + Piper/Kokoro + Ollama as the canonical local voice stack") — every project below reuses that same stack, personality-skinned differently.

---

## Rank-1 verification pass (2026-08-24, later same day) — corrects the README-based section below

The first pass of this doc compared the five projects from their **READMEs**. A second pass
through the `research-verification` skill re-checked every claim against **rank-1 evidence**
(the GitHub API for health; each repo's actual `requirements.txt`/`package.json`/`pyproject.toml`
for the stack). Several first-pass claims did not survive. **Where this section and the
README-based one below disagree, this section wins** — a dependency file is what the machine
actually installs; a README is what someone wrote about it once.

### Health — these five are NOT peers, and one is a trap

| Repo | Stars | `pushed_at` | License | Real status |
|---|---:|---|---|---|
| `katipally/openlive` | 263 | 2026-07-18 | MIT | **The only genuinely substantial, active project.** 2 open issues, real release cadence |
| `EliseyRotar/jarvis-ai` | 5 | 2026-08-17 | MIT | Active but tiny — a personal project, one week fresh |
| `tudormatei/jarvis-local` | 7 | 2026-03-27 | none | Stale ~5 months |
| `PanPenek/JarvisAi` | 4 | 2026-03-01 | none | **`created_at` and `pushed_at` are the same day** — a single-day dump, never touched again |
| `AIXerum/AI-Voice-Assistant` | 1 | 2024-10-17 | none | **Dead ~22 months** |

**`PanPenek/JarvisAi` is the exact trap the skill warns about:** its `updated_at` is
2026-08-23 (yesterday) — which makes it look alive — but that field moves when *anyone stars
the repo*. `pushed_at` shows the last actual commit was 2026-03-01, the same day it was
created. The first pass of this doc cited its `read_screen` tool as "independent confirmation"
that kage's Cycle 61 screen-context work was worth building. **That weighting was wrong** — a
4-star repo abandoned the day it was created is weak corroboration, not independent
validation. Cycle 61 stands on its own merits; it does not need this repo's endorsement.

### Stack claims that changed under rank-1 evidence

- **`EliseyRotar/jarvis-ai` — its own three sources contradict each other.** The README says
  "Hermes Agent v0.20.1 + Ollama Cloud + Piper TTS." Its `pyproject.toml` *description* says
  "Claude Agent SDK + Hyprland + piper TTS." Its actual dependencies say **`claude-agent-sdk`**
  and **`edge-tts`** — Microsoft's *cloud* TTS service — with **no piper anywhere in the
  dependency list at all**. So "local voice assistant" is wrong twice over: cloud reasoning
  *and* cloud speech synthesis. It is also Linux-only (Hyprland, a Wayland compositor).
- **`tudormatei/jarvis-local` is not runnable on this hardware.** `requirements.txt` pins
  `torch==2.6.0+cu124` behind `--extra-index-url https://download.pytorch.org/whl/cu124` —
  CUDA/NVIDIA only — plus `keyboard`, which needs root on Linux and does not work properly on
  macOS. Irrelevant as a reference implementation for kage's actual machine. It also ships
  `selenium`, so the first pass's "no tools" claim (taken from the README) was wrong.
- **`AIXerum/AI-Voice-Assistant` is 100% cloud — now confirmed at rank 1**, not inferred:
  `deepgram-sdk`, `langchain-groq`, `langchain_google_genai`, `tavily-python`. The first pass
  called this correctly; it is now settled deterministically rather than from prose.
- **`PanPenek/JarvisAi` genuinely is local** — `faster-whisper`, `openWakeWord`, `kokoro`,
  `ollama`, `chromadb`, `sqlalchemy` — and it has **`pyautogui`**, i.e. real mouse/keyboard
  actuation. That last detail matters more than anything else in this sweep (see the kage gap
  below), even though the repo itself is abandoned.
- **`katipally/openlive` is a Node/TypeScript pnpm monorepo** on Electron (`desktop:build:mac`
  /`win`/`linux`), Node ≥22.13, MIT, vitest — a genuinely different tech stack from kage's
  Python, which limits direct code reuse but not design borrowing.

**Net:** of five projects, exactly **one** (`openlive`) is substantial, active, and licensed
clearly enough to treat as a serious reference. Two are effectively dead. The genre is much
thinner than a GitHub-topic browse makes it look.

---

## The 5 projects, real architecture (first pass — README-based, superseded above where they conflict)

### tudormatei/jarvis-local (7 stars)
Ollama LLM + NVIDIA Parakeet STT (auto-downloaded) + Pocket TTS, streaming TTS-starts-before-LLM-finishes for ~1.9-2.0s end-to-end latency. Session-only conversation memory (no persistence). No tools/arms, no security posture beyond "runs locally," no multi-user. **The simplest, most honest of the five** — does one thing (fast local voice loop) and nothing else.

### AIXerum/AI-Voice-Assistant (1 star)
**Not actually local**, despite living in the same GitHub-topic neighborhood — Llama3 via Groq API + Gemini API for reasoning, Deepgram for STT/TTS, all cloud. 6 tools (calendar, contacts, email, web search, personal knowledge). No memory persistence documented, credentials in a `.env` file with no encryption mentioned, no multi-user.

### katipally/openlive (263 stars — most substantial of the five)
Full on-device pipeline: Silero VAD, Whisper STT, Kokoro (28 voices) or Supertonic (10 voices) TTS, all running in-browser on WebGPU — audio literally never leaves the machine. **Genuinely novel idea: pluggable "brains"** — not just API models (Anthropic/OpenAI/Google/xAI/DeepSeek/Groq/Ollama) but *coding agents themselves* (Claude Code, Codex, Cursor, OpenCode, Hermes) via the Agent Client Protocol (JSON-RPC over stdio), so you can literally talk to Claude Code as your voice backend. API keys **encrypted at rest with AES-256-GCM**. Per-user voice-profile export/import, but no real multi-user workspace isolation — voice cloning is personalization, not identity partitioning.

### PanPenek/JarvisAi
Any OpenAI-compatible API (Ollama, LM Studio, NVIDIA NIM, cloud) — deliberately backend-agnostic. **31 built-in tools**, including a `read_screen` tool that does screenshot + OCR and returns visible text *with coordinates* — same territory kage just shipped in Cycle 61 (AX + OCR screen context), independent confirmation this is a real, converging need in the genre, not a kage-specific idea. Long-term memory via **SQLite + ChromaDB** — structurally the same storage choice kage made independently. Sliding-window auto-summarization for context overflow. Sandboxed file paths, 10s exec timeout on code execution. No identity/permission model beyond that — tools execute directly, no approval step.

### EliseyRotar/jarvis-ai
Hermes Agent v0.20.1 backbone running on **Ollama Cloud** (`gpt-oss:120b`) — despite the "local voice-driven AI operator" framing, the actual reasoning is cloud-hosted, same gap as AIXerum. faster-whisper STT, Piper TTS, openwakeword ("hey_jarvis"), Italian+English. MCP integrations for WhatsApp, Firefox (Playwright), and Android (wireless ADB — real remote device control). Per-project Hermes profiles with isolated memory + `SOUL.md` persona files, two swappable personas (JARVIS formal / ELI6 direct). **Explicitly documented risk, stated in its own README: "Hermes agent executes shell commands and reads/writes files without confirmation."** Its only stated mitigation is binding to localhost and a prompt-injection pattern scanner — no approval gate of any kind.

---

## Comparison against kage — what's real, not generic

| Axis | kage | This sweep |
|---|---|---|
| **Local-first, actually** | Default is local Ollama; cloud is opt-in per query | 2 of 5 (jarvis-local, openlive) are genuinely local by default; 2 of 5 (AIXerum, EliseyRotar) are **cloud despite local branding** — worth remembering when reading any "local AI" README at face value |
| **Write-action safety** | HITL propose→approve→execute (Calendar), denylist-guarded bash in Agent mode | **PanPenek and EliseyRotar both execute tools directly with no approval step** — EliseyRotar's own README names this as a known risk with no real mitigation beyond "don't expose the port." This is a live, current example of exactly the failure mode kage's HITL design exists to prevent — not a hypothetical. |
| **Memory storage** | Markdown source of truth, SQLite FTS5 + ChromaDB derived index, identity-partitioned | PanPenek independently converged on SQLite + ChromaDB — validates the storage choice; none of the five partition memory by identity/account the way kage does |
| **PII/secrets handling** | Two-pass reversible mask/restore gate before any cloud egress; sensitive vault | **None of the five have anything comparable.** openlive gets closest with AES-256-GCM-encrypted API keys at rest — a genuinely good, narrow practice kage doesn't currently do (see below) |
| **Screen awareness** | Cycle 61: AX tree + OCR fallback, gated through the same two-pass egress gate | PanPenek's `read_screen` (OCR + coordinates) is the same idea, shipped independently — real external confirmation this was worth building, not validation of any specific implementation choice |
| **Pluggable backend concept** | Local Qwen3 vs named cloud providers, routed by Layer 4 | openlive's "coding agent as voice brain" (talk to Claude Code itself via ACP) is a genuinely different axis kage hasn't considered — not "which model," but "which *agent*, including ones with their own tool loop" |
| **Personality/persona files** | Identity registry (JSON) with per-identity trigger prompts | EliseyRotar's `SOUL.md`-per-profile is the same Hermes pattern already logged in the July survey (Part 5, item 6) — reconfirms that Tier-B inspiration is still live, not stale |

**Checked, not a gap after all.** Verified directly against `src/kage/cloud.py` and a live `~/.kage/config.json`: kage's `config.json` never stores an actual API key — each provider entry carries only `api_key_env` (the *name* of an environment variable), and `cloud.py:145` reads the real key from `os.environ` at dispatch time. Kage already sidesteps openlive's problem by a stronger mechanism than encrypting a key at rest — it never persists the secret in its own files at all, delegating storage entirely to the shell environment. openlive's AES-256-GCM pattern would be a downgrade, not an upgrade, if adopted here. Good example of why step 3 of the recurring-practice pattern below (verify against current code, don't assume a gap) matters — the first-pass instinct here was wrong.

**What doesn't change:** the July survey's Part 4 differentiation table holds up against all five of these too — none has identity partitioning, a reversible PII gate, a sensitive vault, or HITL-for-writes as a first-class design. Kage's "unique sum" claim survives a second, independent sample.

**Both claimed differentiators re-verified in kage's own code this pass, not assumed:**
`gate.two_pass_gate` exists at `gate.py:139` with the real reversible-mapping return
(`tuple[str, dict]`, so the caller can `restore()`); `identity.identity_arm_overrides` exists
at `identity.py:60` returning genuine per-identity, per-arm overrides. These are real
implementations, not aspirational doc claims.

---

## Verified kage gaps (rank-1, read from kage's actual code)

Three axes where this genre does something kage does not. Each checked against kage's source,
not remembered.

### GAP 1 — kage can see the screen but cannot act on it. Not tracked anywhere.

`src/kage/screen.py` (Cycle 61) exposes exactly four functions — `_frontmost_app_info`,
`capture`, `_check_identity_provenance`, `to_prompt_block`. **All read.** A grep across
`src/kage/*.py` for any actuation primitive (`pyautogui`, `CGEvent` post, `keystroke`, click,
mouse) returns **only** `observe.py:96-101`, which calls
`CGEventSourceSecondsSinceLastEventType` — that reads *idle time*. It is sensing, not acting.
There is no code path anywhere in kage that moves a cursor, sends a keystroke, or clicks
anything.

Meanwhile `PanPenek/JarvisAi` ships `pyautogui` (full mouse/keyboard control) and
`EliseyRotar/jarvis-ai` drives Android over ADB (tap, swipe, screenshot, app launch).
**This is the literal "hands-free PC control" from the Umi video that started this thread** —
and it is kage's single most visible capability gap against the entire genre.

**The important part: kage's own architecture already prescribes the shape.** `CLAUDE.md:178`
states the GUI-arm principle as *"Monitor AX daemon + FoundationModels local vision + Qwen3
(reasoning over what's seen) → **osascript (the action leg)**."* The action leg is named as
intended design and **has never been built**. Cycle 61 shipped the seeing half; the acting
half was never scoped. It is not in `docs/backlog.md` at all — verified by grep.

**Not an automatic adopt.** The July survey's own "actively avoid" list includes free code
execution as a primary tool, and unrestricted `pyautogui` sits adjacent to that. But kage
already has the containment pattern this would need: a named, HITL-gated write arm, exactly
like Cycle 26's calendar-write (`propose → approve → execute`). The gap is real and the shape
is already decided by kage's own principles — what is missing is a cycle, not a design debate.

### GAP 2 — `run_agent` is hard-locked to Ollama. Already tracked; this sweep adds evidence.

`engine.run_agent` (`engine.py:290`) reads only `cfg["ollama_url"]` / `cfg["ollama_model"]` and
posts to `ollama_base + "/api/chat"` — no provider parameter, bypassing kage's own Layer 4
router and `cloud.py` entirely. **Already in `docs/backlog.md:745`**, correctly diagnosed,
with the open design question stated as *"how a provider gets selected per Agent-mode turn."*

What this sweep adds is external evidence that the gap is real and a concrete precedent for
the open question: 3 of 5 projects here support pluggable reasoning backends, and `openlive`
answers the selection question in a way kage has not considered — it treats **coding agents
themselves** as interchangeable backends (Claude Code, Codex, Cursor, OpenCode) over the
**Agent Client Protocol, JSON-RPC over stdio**. That is a different axis from kage's
provider routing: not "which model answers," but "which agent, including one that runs its own
tool loop." Logged against the existing backlog entry rather than as a new item.

### GAP 3 — kage has no voice surface at all, while all five do.

Cycle 60 evaluated TTS backends and re-locked D10 (2026-08-23, `say`/AVSpeechSynthesizer
Premium, Kokoro dropped) — but **nothing was built**; that cycle explicitly shipped no product
code. Every project in this sweep has a working voice loop today. This is a known, deliberate
sequencing choice rather than an oversight, so it is recorded here as context for cycle
planning, not filed as a new backlog defect.

---

## Genuinely new ideas — nothing below appears anywhere in kage's docs, backlog, or code

*Added 2026-08-24 after Chirag correctly pointed out that the "gaps" section above only
returns kage's own unexecuted plans. Every idea here was grepped against `docs/*.md`,
`CLAUDE.md`, `src/kage/*.py`, and the memory directory before being listed — each is absent,
and the verification is stated per item. All six come from `openlive`'s `docs/ARCHITECTURE.md`,
the only substantial project in the sweep.*

### 1. Read the *content* of other tools' sessions, not just their token counts

**What openlive does:** its History sidebar surfaces each external agent's **own on-disk
session store** — Claude's JSONL, Codex's rollout format, Cursor's meta format, OpenCode and
Hermes' SQLite — and **deduplicates them against its own conversations**, so work done in the
CLI shows up inside the app.

**Verified absent from kage:** kage *already walks* `~/.claude/projects/**/*.jsonl` — that's
`claude_usage.py`, Cycle 40, with an incremental cursor (`mtime_ns`+size) and 90-day rollover
already built. But `claude_usage.py:188` sums `message.usage` and nothing else. **kage reads
those files purely to count tokens and never looks at what was said.**

**Why this may be the single best idea in the sweep for kage specifically:** kage's stated
identity is the *broker* — "local-first personal context broker between me and my cloud AI
stack." Right now it knows how many tokens Claude Code burned in this repo, and is completely
blind to the fact that Cycles 55 through 62 were *designed inside those very transcripts*. The
richest record of real work on kage is sitting in files kage already opens, and it reads past
the content to get to the numbers. The Librarian is already the distill-and-judge engine; the
walker already exists; the identity/project axes already exist to tag what it finds. This is a
small delta on shipped infrastructure that would close the gap between what kage claims to be
and what it actually ingests.

**The honest caution:** those transcripts are the highest-density PII/secret surface on the
machine (they contain pasted keys, real names, private repo contents). This would have to run
behind `two_pass_gate` from the first line of code, not bolted on — and probably local-only
by default, never cloud-distilled without an explicit opt-in per project.

### 2. Ride the external tool's own session store instead of duplicating it

**What openlive does:** for Claude it sets `CLAUDE_CODE_ENTRYPOINT=claude-vscode` and lets
sessions persist in `~/.claude/projects/<cwd-slug>/`, then resumes them with the protocol's own
`session/load`. It deliberately does **not** build a parallel session store for agents that
already have one — and the payoff is that a conversation started in openlive stays resumable
from the plain `claude --resume` CLI, and vice versa.

**Verified absent from kage:** kage owns its session state exclusively (`session_turns` in
SQLite, `session._session_get_or_create`). Nothing in kage reads or writes another tool's
session format for continuity.

**Why it's interesting here:** this is textbook **jugaad** — don't pay to rebuild state the
tool already maintains, ride it. It's also the exact inverse of a trap kage has already hit
once: Cycle 51's B4, where `kage serve` cached ChromaDB's `System` at process level and
desynced from on-disk truth written by another process. Borrowing the canonical store instead
of mirroring it structurally cannot desync.

### 3. Capability *honesty* — advertise fewer capabilities than you actually have

**What openlive does, in its own words:** *"OpenLive advertises no fs/terminal capabilities —
a voice app isn't an editor."* It has the ability; it declines to declare it. Agents therefore
never form the request, rather than forming it and being refused.

**Verified absent from kage:** grep for `capability honesty`, `advertise.*capabilit`,
`declare.*capabilit` across all docs, CLAUDE.md, and source returns one unrelated hit in
`docs/kage-test-seed.md` (a test case about a model being honest about its own limits — a
different sense entirely). The concept does not exist in kage.

**Why this is the most architecturally interesting idea in the sweep:** *every* kage security
mechanism is **downstream and reactive** — the disclosure gate blocks at egress, the identity
wall filters at retrieval, HITL intercepts at execution, the destructive-command regex catches
at dispatch. All of them let the request form and then refuse it. Capability honesty is
**upstream and preventive**: shape what the model believes is possible so the unwanted request
is never constructed at all.

**And kage has a ready-made place to put it.** `kage mcp serve` advertises its full tool set
(`kage_recall`, `kage_remember`, `kage_ask`, `kage_status`) to any connecting client
*regardless of identity* — a read-only identity (a real class since Cycle 28) still sees
`kage_remember` in the advertised list and only gets refused at execution time. **Advertising a
per-identity reduced tool list would be a genuinely new defensive layer**, built on an identity
mechanism that already ships. It also fails safer: a tool that was never advertised can't be
invoked by a prompt-injected client that ignores refusals.

### 4. Liveness watchdogs — distinguishing "slow" from "dead"

**What openlive does:** an `AgentSupervisor` wraps every agent with **per-turn watchdogs of
three distinct kinds — start, first-output, and stall** — plus restart-once-then-fail, and
every failure becomes both a spoken one-liner and a structured error, so *"sessions are never
left stuck."*

**Verified absent from kage:** the only `watchdog` hit in the entire repo is a Cycle 43 note
saying "No FSEvents/watchdog" about *filesystem* watching — unrelated. There is no stall
detection, no first-output detection, and no restart policy anywhere.

**Why kage needs the distinction specifically:** `run_agent` bounds a turn by `max_steps=10` —
a **count**, not a measure of progress. A hung Ollama generation, a model streaming one token
a minute, or a tool that starts and produces nothing are all invisible to a step counter. kage
does bound individual pieces (`agent_bash_timeout`, arm timeouts) but never the *turn as a
whole*, and there's an open backlog item noting `/v1/agent` has no timeout at all. The genuinely
new primitive is the **first-output watchdog** — a flat timeout cannot tell a slow-but-working
turn from a dead one, but "produced nothing at all within N seconds" can, and the two deserve
different responses. This is Cycle 37's fail-loud principle applied to *liveness* rather than
to errors, which kage has never extended it to.

### 5. Spawn subprocesses in their own process group so the whole tree dies

**What openlive does:** *"adapters spawn in dedicated process groups so disposal terminates
the entire `npx → node → binary` tree."*

**Verified absent from kage:** grep for `process group`, `setsid`, `preexec_fn`,
`process_group` across all docs and all of `src/kage/` returns **zero hits**.

**Why this is a real, currently-invisible bug class in kage:** kage spawns subprocesses
constantly — shell arms via `_call_arm_shell`, stdio MCP servers, `vision.py`'s deliberately
per-call subprocess, `kage learn` from Monitor, the launcher's IDE + MCP children, and the
browser arm, which is **Playwright MCP — literally an `npx → node → chromium` chain, the exact
shape openlive names.** When kage times out a shell arm it kills its direct child; anything
that child spawned is orphaned and keeps running. There's already circumstantial evidence this
is murky: Cycle 54 had to confirm a fix by checking `ps aux` to establish whether a timeout
"genuinely killed (not just disconnected from)" the process. Process groups make that
question deterministic instead of empirical.

### 6. Permission requests answerable *through the same channel that raised them*

**What openlive does:** permission requests are **spoken aloud and rendered as
voice-answerable chips** — the approval happens in the voice channel, not by going somewhere
else.

**Verified absent from kage:** nothing in the docs or memory covers approving through voice.
The closest prior art is `docs/mobile-arm-brainstorm.md`'s framing of "an approval tapped on
the bus" as a crossing — but that's a *tap*, on a different device, not an in-channel answer.

**Why this is a sequencing risk, not just a feature:** HITL propose→approve→execute is one of
kage's genuine differentiators, and it is currently **desk-bound** — it requires the CLI or the
cockpit. The moment a voice surface ships (D10 is now re-locked, so that's a real near-term
path), every write arm becomes unusable hands-free: kage would ask permission out loud and
then require you to walk back to a keyboard to grant it. That directly contradicts both
**Seamless** and **Invisible**. Worth deciding *before* the voice cycle, because retrofitting
an approval channel into a shipped voice loop is much worse than designing it in.

---

**Two smaller notes, worth a line each:** openlive normalizes an **`effort`** knob across
providers (`packages/harness/src/effort.ts`) as a first-class cross-vendor concept — kage has
triage difficulty 1-5 and mentions Opus effort levels in CLAUDE.md, but no unified abstraction.
And it renders **generic UI pickers from what an agent declares over the protocol**
(`set_model`/`set_mode`/`set_option`, switchable mid-session) rather than hardcoding panels —
kage's cockpit hardcodes everything, which is part of why the Agent-mode provider gap needs UI
work at all.

**None of these six are being added to `docs/backlog.md`** — they are inspiration, not
diagnosed defects, and adding undecided ideas to a defect tracker is how that file rots. If any
gets picked up, it earns a backlog entry or a cycle number at that point.

---

## UPDATE — the Umi creator was found, and their *other* two repos matter more than Umi would have

Chirag supplied the creator's Instagram handle (`thecidsama`), which resolved immediately:
**[github.com/TheCidSama](https://github.com/TheCidSama)**, display name **"Cid Kagenou"** —
the protagonist of *The Eminence in Shadow* (*Kage no Jitsuryokusha ni Naritakute*). The same
source kage's own name comes from. Account created 2026-06-14, **2 public repos**.

**Umi itself is not among them — confirming, now at rank 1 with the actual creator's repo list
in hand, that it is unpublished.** That question is settled; stop searching for it.

But the two repos that *are* published are more directly useful to kage than Umi would have
been, because each is one clean subsystem rather than a personality-skinned whole.

### `notchpilot` (Swift, macOS) — an ambient HITL surface, and a mediation point kage isn't using

*"A Dynamic Island-style macOS notch companion for Claude Code — monitor sessions, approve
permission gates, and get task notifications from the notch."*

How it actually works: it installs hooks into `~/.claude/settings.json`, runs a
**loopback-only (127.0.0.1) local server** that sessions report lifecycle events to, and
**tails transcripts from `~/.claude/projects`** for live output. Approvals ride Claude Code's
**`PreToolUse` decision interface** — when a session hits a permission prompt the notch expands
into a popup with the exact tool call and three buttons (Deny / Allow once / Allow for
session). Ambient state is a pixel-art octopus: idle blinking, animated while working, **amber
with agitated tentacles when approval is needed.**

**Three separate things here that kage has never considered, each verified absent:**

**(a) A third HITL surface — ambient, neither desk-bound nor voice.** Idea 6 above framed the
desk-bound-HITL problem and proposed voice as the answer. `notchpilot` gives a better answer
for a Mac: the notch. Always visible, zero context switch, no speech required, and it degrades
to a glance. Against kage's own characteristics this scores better than voice does — it is
genuinely **Silent**, **Invisible**, and **Aware** at once, which a spoken permission prompt
is not. If kage ever moves HITL off the desk, this shape deserves to be evaluated *against*
voice rather than after it.

**(b) `PreToolUse` — kage's own thesis, at a point kage doesn't occupy.** Verified: no Claude
Code hook is referenced anywhere in kage's docs, `CLAUDE.md`, or source, and
`~/.claude/settings.json` currently has **zero hooks configured**. Yet kage defines itself as
*"MEDIATOR — a second layer of myself between intent and the world"*, and `PreToolUse` is
**literally an interception point between an agent's intent and its action**, on the tool
Chirag uses most. kage integrates with Claude Code as an *MCP server* — a capability kage
offers *downstream*. A hook is the opposite direction: kage sitting *upstream* of Claude Code's
own tool calls, able to observe, gate, or veto them. That is a strictly larger claim on the
mediator role than anything kage currently does, and the mechanism is a config file kage
already knows the path to.
**Serious caution:** this is a security-critical trust boundary of a kind kage has never built
— it would put kage in the execution path of another agent's tools. Nothing about this is a
quick win, and it would need the full cold-review treatment. But as a *strategic* direction it
is the most on-thesis idea in this entire sweep.

**(c) "Only surfaces decisions the terminal would require anyway."** `notchpilot` respects the
CLI session's existing permission mode (`default`/`plan`/`acceptEdits`/`bypassPermissions`) and
its `permissions.allow` rules — it deliberately does **not** invent a parallel permission
model, it is a *surface* for the existing one. That is kage's own
[[project_additive_layer_principle]] (thin layer on top, inherit the platform's security
rather than rebuild it) applied to an approval UI, and it is the discipline that keeps such a
feature from becoming a second, diverging source of truth about what is allowed.

### `whisper-chan` (Python) — one concrete missing piece in kage's voice plan

*"Local, private speech-to-text ... Whisper implemented from scratch in plain PyTorch. Live mic
transcription with sub-second latency, voice gate, and macOS echo-cancelled capture."*

Most of this kage has already decided differently and should not revisit — D8 is re-locked on
`SpeechAnalyzer` (no model download, no TCC prompt, ~70× realtime), and the d-vector voice gate
is already D5/Resemblyzer. But one element is a genuine, verified hole:

**macOS "Voice Processing I/O" for echo cancellation — grepped absent from every kage voice doc
and memory file.** whisper-chan pins it to 16 kHz mono and gets, for free, *removal of audio
the machine itself is playing*, plus noise suppression and automatic gain.
**Why this is load-bearing and not a detail:** kage's barge-in design (D10/D11) is Silero VAD
detecting speech during TTS playback, with a 300 ms sustain gate. Without echo cancellation the
mic hears **kage's own TTS**, VAD fires on it, and kage interrupts itself — the 300 ms gate
does not help, because kage's own speech is sustained, not a backchannel. Every barge-in number
in Cycle 60 was measured on delegate callback timestamps, never against live speaker output
(§7.C says so explicitly: *"Residual-audio bleed ... not yet probed, since it requires driving
actual speaker output timing"*). So this failure mode has never been tested for. Voice
Processing I/O is the named macOS API that solves it, and it is worth knowing *before* the
voice pipeline gets built, not after it self-interrupts.

Two smaller, non-load-bearing notes from the same repo, worth keeping as calibration data:
concrete d-vector thresholds from real use (accept ≥0.72; same-speaker typically >0.75; others
<0.65; **profiles are device-specific because changing microphone shifts similarity**), and the
design stance of treating Whisper as a 30-second batch model with no incremental encoder state,
decoding each utterance exactly once at a natural pause.

---

## Establishing this as a recurring practice

Chirag asked (2026-08-24) to make this a standing habit: whenever a similar local-assistant/agent project surfaces (a video, a repo, a launch post), do a real comparison against kage — not just log the name, actually fetch the README and compare architecture — and use it as an ongoing inspiration/pressure-test source, not a one-time survey.

**Working pattern going forward:**
1. When something new surfaces, verify it's real first (GitHub API check, not just trusting a description) — same discipline as this sweep and the earlier "Umi" verification.
2. Fetch real source (README at minimum) rather than comparing off a one-line pitch.
3. Compare against kage's *actual current* code/architecture, not a remembered snapshot — check current implementation before claiming a gap or a match.
4. Write the comparison to a new dated doc like this one (`docs/local-jarvis-clone-sweep-YYYY-MM-DD.md` or similarly named for the genre in question), cross-linking back to `personal-ai-landscape-2026-07-27.md` rather than duplicating its full scaffolding.
5. Anything that surfaces a concrete, actionable gap (like the API-key-encryption question above) goes to `docs/backlog.md`, not just this doc — a comparison doc is where the finding is *explained*; the backlog is where it's *tracked* until acted on.

This doesn't need a new cycle number (per the doc-naming schema, it's a planning/reference doc, not a body of implementation work) — it only earns a cycle number if a specific finding from a future sweep turns into an actual pitch.

---

## Sources

- [tudormatei/jarvis-local](https://github.com/tudormatei/jarvis-local)
- [AIXerum/AI-Voice-Assistant](https://github.com/AIXerum/AI-Voice-Assistant)
- [katipally/openlive](https://github.com/katipally/openlive)
- [PanPenek/JarvisAi](https://github.com/PanPenek/JarvisAi)
- [EliseyRotar/jarvis-ai](https://github.com/EliseyRotar/jarvis-ai)

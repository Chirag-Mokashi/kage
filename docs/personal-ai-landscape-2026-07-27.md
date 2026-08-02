# Personal-AI landscape — what everyone else is building and how kage fits

*Kind: planning / reference (no cycle number). Snapshot date: 2026-07-27.*
*Scope: adversarial survey of open-source Jarvis/Friday/Ultron-class projects to find (a) reusable ideas for kage, (b) patterns worth avoiding, (c) honest positioning of kage's differentiation.*
*Related: `docs/golden-gate-deep-dive-2026-07-27.md`, `docs/voice-arm-research-2026-07-26.md`.*

---

## Part 1 — The market has fractured into 8 categories

Per the danielrosehill/Personal-AI-Resources curated collection (108 projects catalogued):

| Category | Count | Kage plays here? |
|---|---:|---|
| Memory & Persistence | 21 | ✓ (markdown source-of-truth + Chroma) |
| Context Engineering | 10 | ✓ (Layer 3e gate, retrieval) |
| Personal AI Assistants & OS | 34 | ✓ (the primary category) |
| Second Brain & Knowledge Management | 17 | partial (Librarian) |
| Personal Agents & Automation | 16 | ✓ (arms) |
| Personalization & User Modeling | 4 | ✓ (identity axis) |
| Email & Communication | 1 | ✓ (gmail arm) |
| Data & Information Management | 1 | partial |

**Curator's observations worth internalizing:**
- No dominant platform has emerged. Modular layers compete.
- MCP is the plumbing standard everyone accepts.
- Memory is being decoupled from assistants as a first-class layer.
- Gap: nobody has cross-platform identity portability or memory-pruning frameworks.
- Ecosystem is imbalanced — 34 assistants vs 1 email tool vs 1 data tool.

---

## Part 2 — Standout projects (deep briefs)

### 2.1 — openinterpreter/01 (5.1k stars, active)
**Three-layer split:** clients (audio capture) → servers (orchestration) → Interpreter core (natural language → executable code). Two server variants: Light Server (ESP32 satellites) + LiveKit Server (WebRTC + OpenAI Realtime API).

**Uses:** OpenAI Realtime API (primary), profiles in `software/source/server/profiles`, executes generated code freely.

**Danger:** README explicitly warns "lacks basic safeguards; only run on devices without sensitive info." Executes arbitrary code without confirmation — the exact opposite of kage's arm-restricted + HITL pattern.

**Learning:** Client/server split as ESP32 vs desktop is a genuinely good template for kage's future device layer (Alexa/phone/room mics).

### 2.2 — modelscope/ultron (Apache-2.0)
**Three "hubs":**
- **Memory Hub** — 3-tier HOT/WARM/COLD with percentile-based rebalancing by hit frequency; embedding-based semantic search; auto-generated L0/L1 summaries; LLM-based type classification; deduplication; **Presidio PII redaction** before storage.
- **Skill Hub** — 82,089 external ModelScope skills indexed. Skills *self-evolve*: when a memory cluster hits enough evidence, a skill re-crystallizes with "provenance-grounded verification" + "structure-score upgrade gate" preventing regression.
- **Harness Hub** — publishes complete agent profiles (persona + memories + skills) as shareable blueprints. 201 preset "souls" — 173 roles + 16 MBTI types + 12 zodiac categories.

**Missing:** No explicit tenant/context partitioning. Multi-agent access to shared memory pools — the opposite of kage's identity partition.

**Learning for kage:** the HOT/WARM/COLD tiering is genuinely good. Kage's memory today is flat; adding hit-frequency rebalancing could speed retrieval on the fast path.

### 2.3 — InterGenJLU/jarvis (AMD ROCm dual-GPU beast)
**18-layer shared priority chain** routing ALL requests (voice/console/web) through single `ConversationRouter`. Layers evaluated top-to-bottom, return on first match:
- P0-P2.8: deterministic checks
- P3-P3.7: memory/artifact operations
- Pre-P4: compound request planning
- P4-LLM: LLM tool calling
- P4-Skill: skill routing
- Fallback: LLM conversation

**Stack:** Qwen3.5-35B-A3B MoE Q3_K_M (~19.5 GB VRAM), faster-whisper base (~0.1-0.2s STT), Kokoro-82M TTS (voice blending 50/50), Porcupine wake word, nomic-embed-text-v1.5 embeddings.

**MCP:** Bidirectional bridge — outbound server exposes JARVIS tools to Claude Code; inbound client consumes external MCP servers as native tools. **This is the pattern kage should copy.**

**Memory:** MemGPT-inspired per-turn fact extraction to SQLite. `recall_memory` tool does text + FAISS semantic search. 5-phase interaction artifact cache (hot/warm/cold tiers) enables reference resolution ("the second result").

**Claim:** 100% tool-calling accuracy across 1,200+ trials. Face-recognition proactive greetings via InsightFace ArcFace.

**Learning:** the 18-layer router + bidirectional MCP + interaction-artifact cache are all patterns kage could adopt.

### 2.4 — TimLukaHorstmann/J.A.R.V.I.S. (non-commercial license)
**Stack:** LangGraph + FastAPI + WebSocket streaming. LLM: local GGUF via llama-cpp OR Gemini 2.5-flash. STT: Faster-Whisper. TTS: pluggable — ElevenLabs / Kokoro / XTTS / Fish-Speech / Chatterbox.

**MCP:** Uses MCP servers for Google Maps, Brave Search, Fetch, Weather. Local tools for DuckDuckGo, Wikipedia, calculator, translator, Spotify, Home Assistant, OpenWB EV charger, macOS system controls.

**UI:** Vanilla HTML/CSS/JS with thought-streaming (`<think>` traces visible during agent reasoning).

**Memory:** SQLite for chat sessions AND long-term memory. Editable via FastAPI.

**Learning:** the MCP-servers-as-tools + local-tools-fallback split is exactly what kage does with arms. The `<think>` visible-reasoning UX is worth stealing for the cockpit.

### 2.5 — rezaulhreza/jarvis
**~6000-line Python backend + 3500-line React frontend.** Multi-agent orchestrator with task decomposition. Async parallel tool executor (concurrent tools, not sequential).

**Context:** Auto-compacts using LLM-powered summarization. Proportional token allocation adapts to model sizes (4K-1M+ tokens).

**Tools:** 35+ tools. LLM-based intent classification + heuristic fallback. **Dynamic selection sends only 3-8 relevant tools per query rather than all 30+** (via semantic pruning). Multimodal generation via FLUX.1 / Wan2.1 / DiffRhythm.

**Killer feature:** auto-detects `JARVIS.md` / `CLAUDE.md` files in the working directory for project context.

**Learning:** the "3-8 relevant tools per query" pruning is a real efficiency win. Kage's arm detection today loads all arms; semantic pre-filter could reduce prompt tokens meaningfully.

### 2.6 — kortix-ai/suna (source-available)
**Session-based sandboxes on git branches** — each agent runs in a disposable Linux microVM on its own branch. Work returns via Change Requests (PRs) for human review before merging.

**Tools:** 3000+ apps via server-side connectors with scoped OAuth. MCP + OpenAPI + GraphQL + raw HTTP.

**Security posture:** Encrypted `.env` via dotenvx, AWS Secrets Manager, secrets never exposed to model or logs.

**Not real open source:** source-available for self-hosting; commercial licensing required.

**Learning:** the git-native "company config" model is intriguing — kage's config is JSON today; a git-tracked config with diffable identity/arm/provider rules could be adopted directly (Chirag already uses git heavily). The change-request pattern maps onto kage's propose→approve→execute HITL model.

### 2.7 — screenpipe/screenpipe (YC S26)
**Event-driven capture** — NOT continuous. Listens for OS events (app switches, clicks, typing pauses, scrolling), captures on state change only. ~5-10% CPU, ~5-10 GB/month storage vs 2GB/8h for continuous.

**Extraction:** OS accessibility tree first (structured), Apple Vision / Windows OCR / Tesseract as fallback.

**Stack:** Rust + Tauri (desktop app), local SQLite + FTS5 for indexing.

**Pipes:** YAML-frontmatter markdown files with **deterministic data-access permissions** — `allow-apps`, `deny-apps`, `time-range`, `allow-raw-sql`, `allow-frames`. Enforcement at 3 OS layers: skill gating, agent interception, server middleware.

**MCP server:** exposes screen history for Claude Desktop / Cursor / Cline / Continue.

**Learning:** **the YAML-frontmatter permissions pattern is directly transferable to kage's arms.** Instead of hard-coded arm restrictions, arms could declare their access matrix in YAML and kage enforces at 3 layers. **This is probably the single most adoptable pattern in the whole landscape for kage.**

### 2.8 — myshell-ai/AIlice (MIT)
**"Text computer" architecture** — LLM as CPU, agents as processes, tools as syscalls. **Interactive Agents Calling Tree (IACT):** agents string together via calling relationships; each agent can create/call sub-agents AND *dialogue with its caller* (bidirectional, pause/resume).

**Self-construction:** at runtime, agents write new `ext-modules` and dynamically load them without restart.

**Custom embedded scripting language** parses LLM output as semi-natural / semi-formal with regex. Syntax: `VAR := <!|"CONTENT"|!>`, `!FUNC<!|params|!>`.

**Constraints:** Requires 70B+ models locally (dual RTX 4090s recommended). Sub-5000-line codebase — deliberately minimal.

**Learning:** the IACT bidirectional pattern (agent can ask clarifying questions of caller) is a fundamentally different mental model from kage's one-shot arms. Worth considering as a future arm-v2 shape.

### 2.9 — open-jarvis/OpenJarvis (Apache-2.0)
**Eight built-in agents across 3 modes:**
- On-demand: ReAct, CodeAct, orchestrator
- Scheduled: morning digest
- Continuous: monitoring operative

**Framework contribution:** treats "energy, FLOPs, latency, and dollar cost as first-class constraints alongside accuracy." CLI benchmark: `jarvis bench skills`. Closed learning loop via DSPy: `jarvis optimize skills --policy dspy`.

**Research claim:** "local language models already handle 88.7% of single-turn chat and reasoning queries."

**Stack:** Python 3.10+ + Rust extensions, Tauri GUI, Ollama, uv, MkDocs.

**Learning:** the energy/latency/cost as benchmark axes matches kage's newly-measured probe discipline. Kage's Layer 6 (`kage learn`) is philosophically similar to DSPy optimization — different mechanism, same outcome.

### 2.10 — Nous Research Hermes Agent (61k stars in 2 months)
**Modular event-driven architecture.** Profile-per-agent with:
- `config.yaml` — configuration
- `SOUL.md` — identity document
- `memory_store.db` — SQLite-backed persistent memory
- gateway process per profile
- cron job definitions per profile

**Holographic memory:** fact-based storage in SQLite with FTS5 full-text search.

**Closed learning loop:** agent improves after every task without fine-tuning or model updates.

**Security:** container hardening, namespace isolation for subagents, credential rotation from day one.

**Learning:** the `SOUL.md` identity-per-profile pattern is philosophically identical to kage's identity registry with distinct trigger prompts. Hermes formalizes it more.

### 2.11 — menonpg/soul.py + qbtrix/soul-protocol
**soul.py:** persistent identity via separable components (identity files + memory logs). "Identity anchors" concept. Hybrid RAG+RLM retrieval. Multi-anchor resilience roadmap — identity survives partial memory failures. Published with an arXiv paper.

**soul-protocol:** proposed OPEN STANDARD for portable AI identity, memory, and emotion. "Like HTTP but for AI companions."

**Learning:** the multi-anchor resilience concept (identity survives if any 1 of N anchor files corrupts) is a good discipline for kage's single-anchor identity today. Cheap defensive addition.

### 2.12 — clawsouls/soulclaw
**Soul-driven agent framework on OpenClaw.** Persistent identity + 4-tier memory + 80+ personas + 20+ messaging channels. Explicit persona system with MBTI-shaped presets.

**Not kage's fit** — kage is one persona (the COMPLEMENT), not a persona market. But the 4-tier memory + messaging channels are interesting.

### 2.13 — Voice-focused (from earlier research)
- **novik133/jarvis** — KDE Plasma 6, C++/QML, 100% offline, 6 action primitives (`run_command`, `open_terminal`, `write_file`, `open_app`, `open_url`, `type_text`)
- **Julian-Ivanov/jarvis-voice-assistant** — built with Claude Code, double-clap wake, Playwright browser automation, Claude Haiku + ElevenLabs, Windows-only
- **llm-guy/jarvis** — Qwen3 1.7b via Ollama + LangChain, wake word "Jarvis", pyttsx3 TTS, minimal (1 tool example)
- **maharab549/ultron-ai** — Vue3 + FastAPI + Docker sandbox, Plan-Act decomposition, LM Studio + OpenAI + DeepSeek

---

## Part 3 — Convergences (what everyone is adopting)

1. **MCP as the tool protocol standard.** 81k+ GitHub stars, 97M downloads/month, supported by Anthropic/OpenAI/Google/Microsoft/AWS. Kage already has an MCP server; consider MCP client for consuming external tools.
2. **Memory as first-class architecture** — decoupled from context window, stored in SQLite/vector DB, retrieved semantically. HOT/WARM/COLD tiering appearing in multiple projects (Ultron, InterGenJLU, soulclaw).
3. **SQLite + FTS5 as local storage default.** Kage already uses this pattern.
4. **Local-first with cloud fallback.** Almost every serious project has this posture.
5. **Whisper + Piper/Kokoro + Ollama as the canonical local voice stack.** Wyoming protocol (Home Assistant) standardizes it.
6. **Identity/soul/persona as a named artifact** — SOUL.md in Hermes, identity files in soul.py, agent profiles in Ultron Harness Hub. Kage's identity registry maps here.
7. **YAML-frontmatter permissions** for skills/pipes/agents (Screenpipe pipes, Suna change requests, Hermes profiles). Machine-verifiable access control.
8. **Closed learning loops** — DSPy in OpenJarvis, ProTeGi in kage's Layer 6, holographic memory in Hermes, self-evolving skills in Ultron.
9. **Semantic tool pruning** — send only 3-8 relevant tools per query instead of all 30+ (rezaulhreza/jarvis).
10. **Priority-chain routing** — deterministic checks first, LLM last (InterGenJLU's 18-layer chain).

---

## Part 4 — Where kage genuinely differentiates

Comparing kage to every project surveyed:

| Kage feature | Other projects with this | Uniqueness |
|---|---|---|
| Identity axis with per-identity ARM routing (school/personal/kaggle → different Gmail accounts) | None | **Unique** |
| Two-pass PII egress gate with reversible mask/restore | Ultron (Presidio, but non-reversible) | **~Unique** |
| Multi-provider cloud router with Layer 4 keyword+difficulty triage | rezaulhreza (multi-provider only); TimLuka (hybrid only) | **~Unique** |
| Arm pattern (restricted named tools) vs code execution | Suna (change-request review), Hermes (namespace isolation) | Rare (most execute code freely) |
| HITL propose→approve→execute for write arms (Calendar Cycle 26) | Suna's PR review | **~Unique** among voice AIs |
| Markdown files as memory source of truth (Chroma is derived) | Khoj partial | **Unique in this shape** |
| Sensitive vault (user-defined regex PII patterns) | None | **Unique** |
| Layer 6 ProTeGi prompt learning from correction log | Hermes closed loop, OpenJarvis DSPy | Similar family, different mechanism |
| Explicit account-scoped arm routing per identity | None | **Unique** |
| Kage-corrections mistake log as build artifact | None | **Unique** |

**Kage's distinctive combination:** identity-partitioned + reversible-gated + arm-restricted + HITL for writes + local-first-with-selective-cloud + markdown-source + correction-learning. **No other project in the survey has all of these.**

**What kage is NOT doing well vs the field:**
- Task decomposition / multi-step planning (Suna, Ultron, AIlice all better)
- Memory tiering by access frequency (Ultron better)
- Bidirectional agent-caller dialogue (AIlice's IACT better)
- MCP client (consuming external MCP servers as arms) (InterGenJLU has bidirectional; kage server-only)
- Semantic tool pruning at query time (rezaulhreza better)
- YAML-frontmatter permissions on arms (Screenpipe pattern better)
- Cross-anchor identity resilience (soul.py better)
- Energy/latency/cost as first-class benchmark axes (OpenJarvis explicit)

---

## Part 5 — Inspirations to consider (ranked)

### Tier A — should adopt (high value, low disruption to kage's architecture)

1. **YAML-frontmatter permissions on arms** (Screenpipe pattern). Each arm declares `allow-identities`, `deny-projects`, `require-confirmation`, `allow-shell-commands`, etc. Enforce at 3 layers: arm registry, dispatch time, egress gate. **~50 LOC + arm-YAML rewrite for existing arms.**
2. **MCP client alongside kage's existing MCP server** (InterGenJLU bidirectional pattern). Consuming external MCP servers as arms lets kage tap the 150+ community MCP servers without writing arm wrappers. **~200 LOC.**
3. **Semantic tool pruning at query time** — instead of loading all arms into the arm-detection prompt, embed the arm descriptions once and select top-3 per query (rezaulhreza pattern). **~100 LOC + reuse existing embeddings.**

### Tier B — worth prototyping (medium value)

4. **HOT/WARM/COLD memory tiering with hit-frequency rebalancing** (Ultron) — kage's Chroma retrieval is flat; access-frequency tiering would speed the fast path.
5. **Priority-chain router** (InterGenJLU 18-layer pattern) — kage's Layer 4 router is coarser; a chain of P0-P5 deterministic-to-LLM layers gives observable routing decisions.
6. **`SOUL.md` identity document per identity** (Hermes pattern) — kage's identity registry is JSON; markdown identity docs with system-prompt fragments would be more editable and match kage's markdown-source-of-truth philosophy.
7. **Interaction artifact cache** for reference resolution ("the second result", "that thing you mentioned") (InterGenJLU) — kage doesn't handle these deictic references today.
8. **Multi-anchor identity resilience** (soul.py) — cheap defensive: each identity has N mirror files, corruption in any 1 doesn't lose the identity.

### Tier C — interesting but not immediate

9. **AIlice IACT bidirectional pattern** (arm can ask caller for clarification) — fundamental redesign of arm invocation. Worth for arm-v2 someday.
10. **Git-native config** (Suna) — kage's config is JSON; a git-tracked config with diffable identity/arm/provider changes would leverage Chirag's git workflow. Reversible upgrade path.
11. **Thought streaming in cockpit UI** (TimLuka) — visible `<think>` traces during Scout/Librarian reasoning.
12. **DSPy-style skill optimization** (OpenJarvis) — kage has ProTeGi; DSPy is a different family with different tradeoffs. Might complement, not replace.

### Actively avoid (from the survey)

13. **Free code execution as primary tool** (Open Interpreter 01, AIlice with 70B+ models) — dangerous, exactly what kage's arm restriction avoids.
14. **Continuous 24/7 recording** (Screenpipe if configured that way, Rewind) — kage's Monitor is event-driven; keep it that way.
15. **Persona market with MBTI presets** (soulclaw) — kage is one persona (COMPLEMENT).
16. **Face-recognition proactive greetings** (InterGenJLU) — surveillance-adjacent, doesn't fit kage's invisible-mediator ethos.
17. **Cloud-first architecture** (most managed platforms) — violates Local characteristic.
18. **Managed platform lock-in** (Suna, Retell, Vapi) — violates Modular characteristic.

---

## Part 6 — Kage's positioning in one paragraph

**Kage plays a different game than "sassy voice Jarvis" clones.** The Jarvis-clone genre optimizes for "sounds like Iron Man's assistant"; kage optimizes for "invisible mediator between me and everything else." The voice layer, when it comes, will be a UX for the broker — not the point of it. Closest philosophical neighbors:
- **Kortix Suna** (change-request HITL, session isolation) — but managed platform
- **Nous Hermes Agent** (SOUL.md identity + closed learning loop) — but no arm-restriction
- **Modelscope Ultron** (Presidio PII + skill hub) — but no identity partition or HITL
- **Screenpipe** (event-driven observation + YAML permissions) — but no reasoning tier
- **soul.py** (multi-anchor identity) — but research project, not integrated system

**Kage's unique sum:** identity-partitioned × reversibly-gated × arm-restricted × HITL-for-writes × local-first × markdown-source × correction-learning. That combination doesn't exist elsewhere.

---

## Sources

- [openinterpreter/01](https://github.com/openinterpreter/01)
- [modelscope/ultron](https://github.com/modelscope/ultron)
- [InterGenJLU/jarvis](https://github.com/InterGenJLU/jarvis)
- [TimLukaHorstmann/J.A.R.V.I.S.](https://github.com/TimLukaHorstmann/J.A.R.V.I.S.)
- [rezaulhreza/jarvis](https://github.com/rezaulhreza/jarvis)
- [Julian-Ivanov/jarvis-voice-assistant](https://github.com/Julian-Ivanov/jarvis-voice-assistant)
- [novik133/jarvis](https://github.com/novik133/jarvis)
- [llm-guy/jarvis](https://github.com/llm-guy/jarvis)
- [kortix-ai/suna](https://github.com/kortix-ai/suna)
- [screenpipe/screenpipe (YC S26)](https://github.com/screenpipe/screenpipe)
- [mediar-ai/screenpipe (older fork)](https://github.com/mediar-ai/screenpipe)
- [myshell-ai/AIlice](https://github.com/myshell-ai/AIlice)
- [open-jarvis/OpenJarvis](https://github.com/open-jarvis/OpenJarvis)
- [maharab549/ultron-ai](https://github.com/maharab549/ultron-ai)
- [Xplo8E/ultron-ai](https://github.com/Xplo8E/ultron-ai)
- [Nous Research Hermes Agent — coverage](https://medium.com/@sathishkraju/i-switched-from-openclaw-to-hermes-agent-heres-what-nobody-told-me-5f33a746b6ca)
- [menonpg/soul.py](https://github.com/menonpg/soul.py)
- [Persistent Identity in AI Agents (arXiv)](https://arxiv.org/html/2604.09588v1)
- [qbtrix/soul-protocol](https://github.com/qbtrix/soul-protocol)
- [clawsouls/soulclaw](https://github.com/clawsouls/soulclaw)
- [Personal-AI-Architecture/the-architecture](https://github.com/Personal-AI-Architecture/the-architecture)
- [danielrosehill/Personal-AI-Resources](https://github.com/danielrosehill/Personal-AI-Resources)
- [Best Open-Source Personal AI Assistants 2026 — Vellum](https://www.vellum.ai/blog/best-open-source-personal-ai-assistants)
- [MCP in 2026 — DEV Community](https://dev.to/pooyagolchian/mcp-in-2026-the-protocol-that-replaced-every-ai-tool-integration-1ipc)
- [State of AI Agent Memory 2026 — mem0](https://mem0.ai/blog/state-of-ai-agent-memory-2026)

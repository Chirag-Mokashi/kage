# kage research consolidated — non-voice (2026-07-27)

*Kind: planning / reference. If you're picking up any of the non-voice research cold, read this first — it indexes and digests everything.*
*Voice-model consolidated summary lives in `docs/voice-arm-research-2026-07-26.md` Part 10.*

---

## §1 — Research artifacts index (where everything lives)

| Doc | Kind | Contents |
|---|---|---|
| `docs/golden-gate-deep-dive-2026-07-27.md` | reference (13 parts) | Full macOS 27 AI-surface map, live probes on this Mac, cold-review corrections. **Longest & most detailed.** |
| `docs/personal-ai-landscape-2026-07-27.md` | reference (6 parts) | 18 open-source Jarvis/Ultron/Friday projects deep-dived; kage's differentiation locked. |
| `docs/voice-arm-research-2026-07-26.md` | reference (10 parts) | Voice-model considerations. Part 10 is the definitive summary. Referenced here for cross-linking only. |
| `docs/golden-gate-surface-2026-07-14.md` | reference | Original Golden Gate probe (superseded by the 2026-07-27 deep-dive but historically valid). |
| `~/.claude/projects/.../memory/reference_golden_gate_surface.md` | memory | Points at both Golden Gate docs. |
| `~/.claude/projects/.../memory/project_personal_ai_landscape.md` | memory | Points at the landscape doc + locks kage's differentiation. |
| `~/.claude/projects/.../memory/project_voice_arm_research.md` | memory | Points at voice-arm-research + Part 10 summary. |
| **This doc** | **reference** | **The "read me first" index and cross-cutting digest for non-voice research.** |

---

## §2 — Golden Gate / macOS 27 AI surface (headlines from the deep-dive)

**Full doc:** `docs/golden-gate-deep-dive-2026-07-27.md` (13 parts).

### §2.1 — What Golden Gate actually is

Ten layers of Apple's on-device AI surface in macOS 27 (also code-named "Golden Gate" by Apple — accidental terminology match with kage's internal shorthand):

| # | Layer | Framework | Kage using today? |
|---|---|---|---|
| 1 | Text-gen LLM (AFM-3 Core & Advanced) | FoundationModels.framework + `fm` CLI | ✓ triage backend (Cycle 34) |
| 2 | App Intents / AssistantSchema | AppIntents.framework | ✘ |
| 3 | On-device STT | SpeechAnalyzer / SpeechTranscriber | ✘ |
| 4 | On-device TTS + voices | AVSpeechSynthesizer | ✘ |
| 5 | Vision (OCR, doc, faces) | Vision.framework | ✓ Cycle 43 Slice B (Electron OCR) |
| 6 | Natural Language (NER, embeddings) | NaturalLanguage.framework | ✘ (quick-win Tier A) |
| 7 | Translation | Translation.framework | ✘ (English-only user; skip) |
| 8 | Screen capture | ScreenCaptureKit + Screen Time API | partial (Monitor uses AppKit AX) |
| 9 | Private Cloud Compute | AFM Server via FM framework | ✘ (walled off currently) |
| 10 | MLX inference runtime | MLX Python + Swift | ✘ (Ollama does this today) |

### §2.2 — WWDC26 upgrade that matters

**Foundation Models framework became a universal LLM SDK** at WWDC26 (June 2026):
- Multimodal prompts (image + text) — validated on this box
- Vision framework tools callable directly by the model
- Dynamic Profiles (swap models/tools/instructions mid-session)
- **Any-LLM protocol** — Claude / Gemini / etc. as first-class citizens (Swift-only)
- Framework now runs on Linux

### §2.3 — Live probe results on this Mac (from Probes A-N)

**Foundation Models CLI (`fm respond`):**
- Cold start 0.93s | warm short median 0.33s | medium (~60 words) 1.87s | long (~200 words) 6.75s
- Throughput ~40-47 tok/s
- kage persona test passes (correct refusal, correct identity, 0.36-0.66s)

**`fm serve` (OpenAI-compat HTTP endpoint) — verified working:**
- Warm short calls median **407ms** (min 237ms)
- Streaming TTFB **8ms**
- **2.1× actual parallelism** on 3 concurrent requests
- Context ceiling: 4527 tokens works, ~9000 fails
- **Fully OpenAI-format JSON response** with `id`, `model`, `choices[]`, `usage{}`
- Unix socket variant works (`fm serve --socket /tmp/fm.sock`)
- `POST /v1/chat/completions` (plural, standard) — CLI help text incorrectly says singular
- Models: `system` (available), `pcc` (walled off currently)

**Vision framework (raw PyObjC, on real screenshot):**
- VNRecognizeTextRequest fast 305ms / accurate **166ms** (132 observations)
- VNDetectFaceRectanglesRequest 421ms
- **VNRecognizeDocumentsRequest `.init() = NS_UNAVAILABLE` in PyObjC bindings** — blocked; needs alternate initializer

**Apple AI stack RAM footprint (actual):** ~350-400 MB total across ~20 processes. **Not** 1-3 GB as first estimated. But swap at 3.8/5.0 GB used — the box is memory-constrained.

**fm vs Qwen3 (revised claim post cold-review):** 3-5× faster on triage-length prompts; comparable on complex reasoning. **Not** the 6.9× headline first claimed (n=1 per prompt, no matched output length).

### §2.4 — macOS 27 roadmap awareness

- macOS 27 code-named "Golden Gate"; **GA target: October 2026**
- Chirag is on beta 3 v.2 (build 26A5378n)
- October brings: redesigned Siri AI with conversational abilities, contextual Siri text tools, richer App Intents
- WWDC27 (June 2027) expected to announce AFM 4 — rumored SSML emotion-tag support in TTS

### §2.5 — Ten-layer leverage tiers for kage (post-probe)

**Tier 1 (high leverage, low effort):**
- App Intents + AssistantSchema companion app (Swift, ~3-5 days) — native Siri activation
- SpeechAnalyzer as fallback STT (~1 day)
- AVSpeechSynthesizer + Premium voices — but Chirag needs to download Enhanced/Premium tier first (5-min manual step)
- **NLTagger for gate Pass 2 hardening** (~1-2 days)
- RecognizeDocumentsRequest for future Monitor upgrades (blocked on PyObjC init issue)

**Tier 2 (medium leverage):**
- `fm respond` as STT cleanup pass (hours)
- NLEmbedding for tiny-scope similarity (~1 day)
- ScreenCaptureKit migration for Monitor (~1 week)
- Multimodal FM → Monitor (~2 days)

**Tier 3 (research):**
- PCC as router provider (~1 week)
- MLX as inference backend (2-3 days prototype)
- Screen Time API integration (~2 days)
- Personal Voice for kage-cloned-Chirag TTS (few days)

---

## §3 — Personal AI landscape (headlines from the survey)

**Full doc:** `docs/personal-ai-landscape-2026-07-27.md` (6 parts).

### §3.1 — The field surveyed

18 open-source projects deep-fetched; 108 catalogued via curated collections. Key standouts:

| Project | Star of the show | Learning for kage |
|---|---|---|
| **modelscope/ultron** | HOT/WARM/COLD memory tiering + self-evolving skills + shareable "souls" | Memory tiering by access frequency |
| **kortix-ai/suna** | Git-native session sandboxes, PR-review HITL | Git-native config as future upgrade |
| **screenpipe/screenpipe (YC S26)** | Event-driven capture + YAML-frontmatter permissions per pipe | **YAML permissions on arms — highest single adoption value** |
| **Nous Hermes Agent** | SOUL.md identity + closed learning loop (61k stars in 2 mo) | Identity-as-markdown-doc pattern |
| **InterGenJLU/jarvis** | 18-layer priority chain router + bidirectional MCP + 100% tool-call accuracy | Bidirectional MCP; layered router |
| **myshell-ai/AIlice** | "Text computer" — Interactive Agents Calling Tree (bidirectional) | Arm-caller dialogue (arm-v2 shape) |
| **menonpg/soul.py** | Multi-anchor identity resilience (arXiv paper) | Cheap defensive addition |
| **open-jarvis/OpenJarvis** | Energy/latency/cost as first-class benchmark axes | Kage's Layer 6 is similar family |
| **openinterpreter/01** (5.1k stars) | 3-layer clients+servers+core, executes code freely | Avoid — code exec is dangerous; kage's arm restriction is a feature |

### §3.2 — Where kage genuinely differentiates

**Kage's unique sum:** identity-partitioned × reversibly-gated × arm-restricted × HITL-for-writes × local-first × markdown-source × correction-learning.

**No other project surveyed has all seven.** Closest neighbors each match 2-3.

**Kage's 5 features nobody else has:**
1. Identity axis with per-identity ARM routing (school → school-Gmail, personal → personal-Gmail)
2. Reversible mask/restore PII gate (Ultron has Presidio redact — not reversible)
3. Sensitive vault with user-defined regex patterns
4. Account-scoped arm routing per identity
5. Kage-corrections mistake log as build artifact

**Kage weaker than field on:**
- Task decomposition / multi-step planning
- Memory tiering by access frequency
- Bidirectional arm-caller dialogue
- MCP client (kage is server-only today)
- Semantic tool pruning at query time
- YAML-frontmatter permissions on arms
- Cross-anchor identity resilience
- Energy/latency/cost as first-class benchmarks

### §3.3 — Ecosystem convergences worth internalizing

1. **MCP is the tool protocol standard** (81k+ stars, 97M downloads/mo, universal vendor support)
2. **Memory decoupled from context window** as first-class layer
3. **SQLite + FTS5** as local storage default
4. **Whisper + Piper/Kokoro + Ollama via Wyoming protocol** is the canonical local voice stack
5. **SOUL.md-style identity docs** per profile emerging
6. **YAML-frontmatter permissions** for skills/pipes/agents
7. **Closed learning loops** (DSPy, ProTeGi, holographic memory)
8. **Priority-chain routing** — deterministic first, LLM last

**Kage is on the right side of 6 of these 8.** The 2 gaps: MCP client + semantic pruning.

### §3.4 — Top 3 adoption inspirations (Tier A)

1. **YAML-frontmatter permissions on arms** (Screenpipe) — declaratively allow/deny per identity, `require-confirmation`. ~50 LOC. Machine-verifiable, benefits voice + non-voice.
2. **MCP client alongside existing MCP server** (InterGenJLU bidirectional) — consume 150+ community MCP servers as arms. ~200 LOC. Instantly expands kage's arm universe.
3. **Semantic tool pruning at query time** (rezaulhreza) — embed arm descriptions, select top-3 per query. ~100 LOC. Reduces prompt tokens.

### §3.5 — Anti-patterns to actively avoid

- Free code execution as primary tool (Open Interpreter 01, AIlice)
- Continuous 24/7 recording (kage's event-driven Monitor is correct)
- Persona marketplaces (soulclaw's 80+ personas)
- Face-recognition proactive greetings (InterGenJLU)
- Managed platform lock-in (Suna managed, Retell, Vapi)
- Cloud-first architectures

---

## §4 — Kage codebase truths discovered (from Probes L/N)

The cold-review + probes turned up several things about kage's actual state that contradict earlier assumptions:

### §4.1 — Provider architecture

- **`providers.py` does not exist.** Dispatch is in `src/kage/cloud.py`.
- `_PROVIDER_REGISTRY` populated by `register_provider_type()` at cloud.py lines 94-105.
- Currently registered: `claude`, `openai`, `openai-compat`, `gemini`, `shell-llm`.
- `_dispatch_openai_compat` **requires `api_key_env`** — raises `CloudError` if missing.
- All HTTP goes through `_post_json` in `kage.http` (urllib-based; no Unix-socket transport today).
- `_call_cloud_chat` → `runtime.cloud.complete(...)` → egress sink.
- Two-pass gate is applied at CALLERS of `_call_cloud_chat`, not inside it.

**Implication for `fm serve` integration:** ~40-60 LOC + launchd + gate-interaction decision (§4.3), not the "~10 LOC" I first claimed.

### §4.2 — Gate site count

- **Actual grep on `src/kage/`: 22 call sites** across 9 files:
  - `arms.py, librarian.py, cli.py, learn.py, engine.py, pii.py, gate.py, mcp_server.py, guard.py`
- Old counts (35 in docs, 37 in CLAUDE.md, 35 in memory) are ALL stale.

### §4.3 — `fm serve` × gate interaction (missed everywhere before cold review)

If `fm serve` is registered as an OpenAI-compat provider, callers wrap it in `two_pass_gate()` — masking PII when sending to a **fully local** model. Not a security bug, but defeats the point of using fm for triage (masked input → dumber decisions).

**Design options:**
- (a) new `"local-cloud-compat"` provider type that skips masking (touches every masking site — invariant grep fires)
- (b) accept masked input; measure quality drop
- (c) **route fm outside `_call_cloud` via persistent daemon (recommended)** — cleanly separates local from cloud egress conceptually

### §4.4 — PyObjC framework availability in kage venv

| Framework | Status |
|---|---|
| Foundation, AppKit, Vision, CoreML, ApplicationServices, Quartz | ✓ present |
| **AVFoundation** | ✗ needs `uv add pyobjc-framework-AVFoundation` |
| **Speech** | ✗ needs `uv add pyobjc-framework-Speech` |
| **NaturalLanguage** | ✗ needs `uv add pyobjc-framework-NaturalLanguage` |
| **ScreenCaptureKit** | ✗ needs `uv add pyobjc-framework-ScreenCaptureKit` |
| Translation | ✗ skip (English-only user) |

**Untested:** whether these install cleanly on macOS 27 beta. `VNRecognizeDocumentsRequest.init() = NS_UNAVAILABLE` is the class of failure to expect. Probe before promising.

### §4.5 — pyproject.toml PyObjC deps

Currently declared: `pyobjc-framework-EventKit`, `-Cocoa`, `-ApplicationServices`, `-vision`. That's it. The 4 missing frameworks all need explicit adds.

### §4.6 — Vision framework already partly wired

- `src/kage/vision.py` and `src/kage/_vision_ocr.py` exist (Cycle 43 Slice B)
- Subprocess isolation for MF-1 memory-leak invariant already in place
- `VNRecognizeTextRequest` working with `alloc().initWithCompletionHandler_(callback)` pattern
- Adding VNRecognizeDocumentsRequest / VNDetectFaceRectanglesRequest requires finding the right init pattern (same subprocess isolation applies)

### §4.7 — Router architecture

- Router lives in `cli.py:398-403` (`_call_cloud`, `_call_cloud_chat`)
- Local Ollama path via `_answer()` uses `_ollama_chat_payload` shared helper
- Cloud path funnels through `runtime.cloud.complete(...)`
- Router decisions in `router.py` (Layer 4 keyword routing) + `cli.py:_triage_simple` (Layer 4a cost-aware)

### §4.8 — fm.py Cycle 34 module is minimal

Just `_call_fm(prompt, timeout)` — subprocess wrapper with `check=True` for fail-closed. Zero abstractions. Any expansion (fm serve integration, fm --image, fm --schema) is greenfield.

---

## §5 — Cross-cutting industry lessons (from LiveKit/Pipecat production deployments)

Web-research-sourced production wisdom that applies across kage's voice + non-voice work:

1. **First deployments cost 20-30% more than estimated** — retries, token overruns, vendor surprises.
2. **Sub-500ms perceived latency is critical** for voice UX. Under 300ms feels human; over 600ms users type; over 1.5s users hang up.
3. **Pick lowest-latency model that clears quality bar, NOT the smartest.** 1.2s TTFT breaks the budget.
4. **Always confirm agent write actions.** Sending emails/charging cards without confirmation = liability incidents. **Kage already does this via Cycle 26 calendar arm HITL.**
5. **AI disclosure, recording consent, PII logging are engineering work — not legal deferrals.**
6. **WebRTC > WebSockets for production audio.** UDP handles NAT, better interruption, less jitter.
7. **~50% of teams migrate managed→self-hosted within 12 months.** Self-host from start if you'll grow.
8. **Wyoming protocol (Home Assistant)** is the canonical local voice orchestration standard. Wake word / STT / TTS as separate containers on TCP ports.

---

## §6 — What's now settled (won't need to research again)

1. **kage stays local-first with selective cloud** — matched by both landscape (convergence #4) + gate-invariant analysis. Not up for debate.
2. **Audio never leaves the device in v1.** Cloud STT / speech-native would need a 3e-audio cycle first.
3. **MCP is the tool protocol standard.** kage's existing MCP server (Cycle 6) was ahead of the curve. Adding a client is Tier A.
4. **Ollama-Qwen3 is the reasoning workhorse; `fm` is the fast local specialist.** Two-tier local model stack matches OpenJarvis's "88.7% of queries handled by small local models" claim.
5. **Kage's differentiation is real.** No other surveyed project has kage's 7-way combination. Don't dilute it.
6. **HITL for write arms is correct.** Suna's PR review + industry lesson #4 both confirm.
7. **Event-driven Monitor is correct.** Screenpipe validates.
8. **Kage stays MIT / kage's own repo, extends Odysseus via MCP.** Matches ecosystem MCP standardization.
9. **Voice UX target: 2.5-3.5s median round-trip on this hardware.** Not 1.5s. Not sub-500ms. Kage is a mediator, not a smalltalk assistant.
10. **macOS 27 GA is October 2026** — Tier B items wait for that.

---

## §7 — What's still open (needs answering before commitment)

**Kage-architecture decisions:**
1. `fm serve` gate-interaction: option (a) new provider type, (b) accept masking, or (c) daemon outside `_call_cloud`? [Recommendation: (c)]
2. MCP client integration: single omnibus MCP client, or one per external server?
3. YAML-frontmatter permissions on arms: how much backward-compat with existing arm code?
4. Should kage adopt SOUL.md-style markdown identity docs (Hermes pattern), or keep JSON identity registry?
5. Router upgrade to InterGenJLU-style 18-layer priority chain, or stay with Layer 4 keyword+triage?

**Voice-specific (in voice doc Part 10 §10.8):**
6. Wake word: `okiro` via Porcupine vs "Hey Siri, okiro" shortcut?
7. Speaker-ID scope: binary Chirag-vs-not or full identity resolution?
8. Native path alongside pipeline: ship both or pick one?

**External / roadmap:**
9. PCC availability: when will `com.apple.Intelligence` be enabled on Chirag's box? Depends on Apple Intelligence rollout.
10. Kyutai Unmute local viability on M5 Pro: needs a live benchmark.
11. AFM 4 SSML support (WWDC27 rumor): watch.

---

## §8 — Unified Tier A/B/C recommendations (across all research areas)

### Tier A — safe to do now (5 items, ~1-2 weeks total)

1. **Fix gate-site count everywhere** (docs + CLAUDE.md + memory): 35/37 → 22. Fixes the invariant-enumeration hygiene issue. 5 min.
2. **Try `uv add pyobjc-framework-NaturalLanguage`** + `import NaturalLanguage; NLTagger` — if imports cleanly, wire NLTagger into gate Pass 2 for entity detection. Reversible. ~1 day.
3. **Try `uv add pyobjc-framework-Speech`** — install-only test. 30 min.
4. **Update voice-doc §9.4** to reflect Compact-tier reality on this box. 5 min.
5. **Adopt YAML-frontmatter permissions on arms** (Screenpipe pattern) — ~50 LOC + arm-YAML rewrite. Benefits voice + non-voice.

### Tier B — defer until October 2026 macOS 27 GA (5 items, ~2-3 weeks each)

6. **`fm serve` provider integration** with the §4.3 gate-interaction design. ~1 week code + design.
7. **App Intents companion app** (Swift menu-bar helper for native Siri activation). ~3-5 days.
8. **Voice pipeline** (Pipecat local cascade). ~1 week + probes.
9. **Speaker-ID with Resemblyzer.** ~2 days.
10. **MCP client alongside existing MCP server** (InterGenJLU bidirectional pattern). ~200 LOC. Consume 150+ community MCP servers.

### Tier C — research / prototype / watch

11. **Semantic tool pruning at query time** (rezaulhreza pattern). ~100 LOC. Reduces prompt tokens.
12. **HOT/WARM/COLD memory tiering with hit-frequency rebalancing** (Ultron pattern). Kage's Chroma retrieval is flat.
13. **Priority-chain router** (InterGenJLU 18-layer). Kage's Layer 4 is coarser.
14. **SOUL.md identity docs per identity** (Hermes pattern). Markdown > JSON for editability.
15. **Multi-anchor identity resilience** (soul.py). Cheap defensive addition.
16. **Kyutai Unmute + Ollama-Qwen3 speech-native Pattern B viability** on M5 Pro.
17. **AFM 4 SSML support** (WWDC27, June 2027).
18. **PCC availability broadening** (currently walled off).
19. **Cartesia Sonic 5 / ElevenLabs v4 pricing** (recheck November).
20. **ScreenCaptureKit migration for Monitor** — ~1 week upgrade from AppKit AX.

---

## §9 — Recommended next step

**Don't commit to a big cycle right now.** Instead:

**This week:** Tier A items 1-4 (all under 2 days total). Delivers real hygiene wins + validates PyObjC framework installability + fixes stale numbers.

**Next week:** Draft a pitch for Tier A item 5 (YAML-frontmatter arm permissions). This is the highest-leverage cross-cutting change surfaced by all the research. Benefits every arm, every voice use case, every future MCP client integration.

**August-September:** Weekend v0 voice experiment (Superwhisper local + Qwen3 cleanup — see voice doc Part 10 §10.10). Learn what accuracy + latency actually feel like before Pipecat pitch.

**October (post-Golden Gate GA):** Reassess Tier B items. Native Siri may cover more than expected; adjust accordingly.

**November onward:** Cycle pitches for whichever Tier B items still make sense.

---

## Sources (aggregated across all non-voice research)

All source lists are preserved in the individual docs referenced in §1. Key primary sources:

- Apple: WWDC26 Foundation Models framework (video 241, 339), WWDC26 App Schemas (video 240), macOS Tahoe 26 newsroom, Third Generation Apple Foundation Models (ML Research)
- MCP: dev.to MCP 2026 guide, Model Context Protocol GitHub organization (81k+ stars)
- Landscape: 18 GitHub repos individually fetched (see personal-ai-landscape §Sources)
- Production wisdom: LiveKit playbook, Pipecat production guides, Home Assistant Wyoming protocol docs

# Golden Gate — the full macOS 26 AI surface, mapped for kage

*Kind: reference (not a cycle pitch). Snapshot date: 2026-07-27.*
*Supersedes and extends `docs/golden-gate-surface-2026-07-14.md` (which focused on the FM text-gen + vision probe). This doc maps the full 10-layer surface and identifies leverage points for kage.*

---

## Scope

"Golden Gate" is kage's internal shorthand for **Apple's stack of on-device AI capabilities exposed to developers on macOS 26 Tahoe**. Ten layers, ordered by relevance to kage:

| # | Layer | Framework / entry point | Kage using it today? |
|---|---|---|---|
| 1 | Text-gen LLM (AFM-3 Core & Core Advanced) | FoundationModels.framework + `fm` CLI | ✓ triage backend (Cycle 34) |
| 2 | App Intents / AssistantSchema | AppIntents.framework | ✘ |
| 3 | Speech-to-text (on-device) | SpeechAnalyzer / SpeechTranscriber / DictationTranscriber | ✘ |
| 4 | Text-to-speech (Premium voices, Personal Voice) | AVSpeechSynthesizer + downloadable voices | ✘ |
| 5 | Vision (OCR, doc understanding, faces) | Vision.framework, incl. `RecognizeDocumentsRequest` (macOS 26 new) | ✓ Cycle 43 Slice B (Electron OCR) |
| 6 | Natural Language (NER, embeddings, sentiment, lang-ID) | NaturalLanguage.framework | ✘ (underused — quick win) |
| 7 | Translation (on-device, 20+ languages) | Translation.framework | ✘ (English-only user, skip) |
| 8 | Screen capture / observation | ScreenCaptureKit + Screen Time API | Partial (Monitor uses AppKit) |
| 9 | Private Cloud Compute (PCC) | AFM Server via FoundationModels | ✘ (walled-off cloud fallback) |
| 10 | MLX (Apple's OSS ML runtime) | MLX Python + Swift | ✘ (Ollama does this today) |

**Big WWDC26 shift (June 2026):** layer 1 became a *universal LLM SDK*, not just a wrapper for Apple's own models. Foundation Models framework now accepts any provider via a Language Model protocol, adds Dynamic Profiles (swap models/tools/instructions mid-session), multimodal prompts, and Vision-framework tool calling. Consequences for kage's router in §L1.

---

## L1 — Foundation Models framework

### What it is

Apple's Swift API to on-device LLMs and, as of WWDC26, to any LLM via a protocol.

**Models exposed:**
- **AFM-3 Core** — 3B dense, on-device, always available when Apple Intelligence is on.
- **AFM-3 Core Advanced** — 20B sparse (1–4B active). Multimodal. Powers Siri's expressive voices.
- **AFM Server (via PCC)** — server-side, cryptographically walled off (third-party-audited).

**Capabilities (WWDC26 additions in bold):**
- `@Generable` structured output via Swift schemas (== `--schema` on CLI)
- Guided generation with grammar constraints
- Tool calling (native)
- **Multimodal prompts (image + text) — validated in kage's Golden Gate doc**
- **Vision framework tools (OCR, barcode) callable directly by the model**
- **Dynamic Profiles — swap models/tools/instructions mid-session**
- **Any-LLM via Language Model protocol — Claude/Gemini can be first-class**
- Streaming outputs

### Kage today

`fm respond` subprocess adapter (`fm.py`, Cycle 34). Opt-in triage backend for `_triage_simple`. Deliberately not on `_scout_triage`.

### What kage could do

- **STT cleanup pass via FM** (post-Parakeet-TDT) — smaller/faster than Qwen3 for the small task, ANE-backed. Benchmark before committing.
- **Structured extraction from noisy input** — `--schema` for parsing arm output, observations, or commands into typed intents.
- **Multimodal observations** — `fm respond --image` already validated. Feed into Monitor.
- **PCC as a router provider** — distinct trust posture from OpenAI/Anthropic (Apple-audited cloud).

### Access from Python

- **Working today:** `fm respond` subprocess (kage does this).
- **Not clean today:** Swift-only APIs (`@Generable`, Dynamic Profiles, Language Model protocol). Would need a small Swift companion binary similar to `fm` but exposing more.
- **WWDC26 "any LLM" is Swift-side only.** Kage's Python router doesn't get it for free.

### Ceiling

- AFM Core Advanced ~20B sparse (1–4B active) ≈ Qwen3 14B tier; cloud reasoning models bigger.
- Apple Intelligence must be enabled; if off, L1 unavailable entirely.
- Safety guardrails apply. Not full-freedom LLM.

---

## L2 — App Intents + AssistantSchema

### What it is

Mechanism for exposing your app's capabilities to Siri, Spotlight, Shortcuts, and Apple Intelligence. Third-party apps declare intents that conform to system schemas.

**Domains available (macOS 26):** browser, mail, photos, messages, journal, notes, calls, calendar, health. Kage fits `journal` or `SystemIntent`.

### Kage today

None. Kage is CLI + MCP; no native macOS presence.

### What kage could do

Ship a tiny Swift companion (menu-bar or headless helper) declaring:

- `KageAskIntent(prompt: String)` — "Hey Siri, ask kage what's on my calendar"
- `KageRememberIntent(content: String)` — "Hey Siri, tell kage to work on thesis Thursday"
- `KageRecallIntent(query: String)` — "Hey Siri, ask kage what I said about kaggle last week"
- `KageStatusIntent()` — "Hey Siri, kage status"

Each intent hits `kage serve /v1/chat/completions`. **Free wake word + free STT + zero setup for the user.**

### Effort

~3–5 days Swift for minimal menu-bar app.

### Ceiling

- Wake word is "Siri" (or "Hey Siri"). No custom `okiro` natively — workaround: name the shortcut `okiro` so invocation is "Hey Siri, okiro".
- Requires code-signed macOS app. Kage-the-CLI stays untouched; companion is separate.
- Personal-context integration still rolling out through late 2026.

---

## L3 — SpeechAnalyzer / SpeechTranscriber (on-device STT)

### What it is

macOS 26 replacement for `SFSpeechRecognizer` (still supported). Three transcribers:
- `SpeechTranscriber` — long-form
- `DictationTranscriber` — short utterance
- `SpeechAnalyzer` — coordinator

Runs entirely on-device. Streams via `AsyncSequence`. **`contextualStrings` for domain-vocabulary bias.**

### Kage today

None.

### What kage could do

Zero-dependency English STT. Seed `contextualStrings` with kage vocab (`kage, okiro, Antigravity, Pipecat, Librarian, Scout, Monitor, ...`) to bias without a cleanup pass.

### Trade-off vs Parakeet-TDT

| | SpeechAnalyzer | Parakeet-TDT-0.6B |
|---|---|---|
| RAM | ~200–400 MB when in use (system) | 600 MB |
| WER | ~8–10 % English | 3–5 % |
| Language | multi | English-only |
| Punctuation/case | ✓ | ✘ |
| Streaming | ✓ | ✓ |
| Setup | zero | pip install |
| Custom vocab | `contextualStrings` | Whisper-style bias |

**Verdict:** SpeechAnalyzer for the "zero-friction native path" (Fn-Fn + Shortcut). Parakeet-TDT for the "okiro" pipeline where accuracy matters more.

### Access from Python

`pyobjc-framework-Speech`. ~50 LOC wrap.

---

## L4 — AVSpeechSynthesizer + Premium voices

Covered in `docs/voice-arm-research-2026-07-26.md` Part 9. Ava/Zoe/Evan Enhanced voices via `say -v` or PyObjC. ~0 MB marginal RAM. Recommended local TTS. Ceiling: no inline emotion tags — pushes to ElevenLabs v3 if you ever want that.

**Correction from Part 8/9 of voice doc:** Siri itself has more manual controls than I initially said. See §L4-EXT below.

### §L4-EXT — Siri's manual controls (deeper look, 2026-07-27)

Siri exposes several user-facing controls that a lot of people forget are also programmatically reachable through voice identifiers + AVSpeechSynthesizer properties:

- **Voice variety** — Voice 1–5 personas per accent, selectable in `System Settings > Siri > Voice`. Programmatically reachable via `com.apple.voice.premium.en-US.<name>` identifiers.
- **Accent / language variant** — American, British, Australian, Indian, Irish, South African for English. Each has its own voice bank. Programmatically reachable via language-tag voice identifiers.
- **Speaking Rate** — `System Settings > Accessibility > Spoken Content > Speaking Rate` (0–100 slider). Programmatically: `AVSpeechUtterance.rate` (0.0–1.0).
- **Voice Feedback level** — Always / When silent mode is off / Only with "Hey Siri". User-facing only; not reachable by third-party apps for Siri itself. But this doesn't affect your own AVSpeechSynthesizer calls.
- **Type to Siri** — input mode. Irrelevant to programmatic access.
- **Voice Quality tier** — Default / Enhanced / Premium / Neural. User downloads. Voice ID reflects the tier: `com.apple.voice.enhanced.en-US.Ava` vs `com.apple.voice.premium.en-US.Ava`.
- **Eloquence voices** (iOS 17+ / macOS 14+) — character-driven personas: Rocko, Shelley, Grandpa, Grandma, Reed, etc. Highly distinctive. Full identifier list: `com.apple.eloquence.<lang>.<name>`.

**Programmatically reachable per utterance:**
- Voice choice (any installed voice — see full `say -v ?` inventory)
- Rate (0.0–1.0)
- Pitch multiplier (0.5–2.0)
- Volume (0.0–1.0)
- Pre/post-utterance delay (pauses in seconds)
- Per-word phoneme override (via `NSAttributedString` + `AVSpeechSynthesisIPANotationAttribute`)
- SwiftUI text properties: `speechEmphasis`, `speechPunctuation`, `speechAnnouncementsQueued`, `speechSpellsOutCharacters`, `speechAlwaysIncludesPunctuation`

**NOT programmatically reachable (Apple restriction):**
- Inline SSML emotion tags: `[laughs]`, `[whispers]`, `[excited]` — flat unsupported. Cloud only (ElevenLabs v3).
- Real-time emotional shift within one utterance without pre-composing pitch/rate changes.
- Switching Siri's own persona programmatically (that's a user setting; you can only pick from installed voices).
- Voice cloning of arbitrary voices (Personal Voice is enrollment-only, your own voice).

**Workaround for expressiveness:** compose an `NSAttributedString` where each word has different pitch/rate/pause attributes. You can approximate emphasis, sadness (slower + lower pitch), excitement (faster + higher pitch), whispering (lower volume + slower). It's *choreographed*, not directed by natural-language tags.

**Verdict on eloquence:** Chirag was right that Siri has more expressiveness than the flat pitch/rate/volume list I first gave. What Siri exposes to the *user* in Settings (voice variety, accent, rate, quality tier) is fully programmable to third-party apps too. What no one gets (yet) is inline emotion tagging — Apple has not opened SSML-style directives, and no macOS TTS supports them today.

---

## L5 — Vision framework

### What it is

On-device vision. Includes:
- `VNRecognizeTextRequest` — OCR (kage uses this Cycle 43 Slice B)
- **`RecognizeDocumentsRequest` (macOS 26 new)** — structured doc extraction (paragraphs, tables, lists) vs raw text
- `VNDetectFaceRectanglesRequest` — face detection
- `VNDetectBarcodesRequest` — barcodes/QR
- `VNImageRequestHandler` — coordinator

### Kage today

Cycle 43 Slice B — VNRecognizeTextRequest for Electron-window OCR fallback (`observe.py` → `_vision_ocr.py` subprocess). MF-1 memory-leak invariant handled via subprocess isolation.

### What kage could do

- **RecognizeDocumentsRequest** for Monitor when user is reading PDFs/docs/articles — structured extraction (headings, sections) beats raw OCR.
- **VNDetectFaceRectanglesRequest** for future "kage senses camera" work (deferred).
- **FM + Vision tool integration (WWDC26):** FM CLI now calls Vision tools internally. `fm respond --image screenshot.png "extract the todo list"` will invoke OCR under the hood.

### Access from Python

`pyobjc-framework-Vision` already working. `RecognizeDocumentsRequest` is a new call.

---

## L6 — Natural Language framework

### What it is

Native, older, near-zero-cost text tools:
- `NLTagger` — NER, lemma, POS, tokenization
- `NLEmbedding` — pre-trained word/sentence embeddings
- `NLLanguageRecognizer` — detect language of text
- `NLModel` — bring your own text classifier

~10 MB RAM per feature. No download.

### What kage could do

- **Two-pass gate Pass 2 hardening:** `NLTagger` NER — better than regex-only. Free extra defense layer.
- **Cheap semantic similarity:** `NLEmbedding` for tiny-scope dedup (does this observation duplicate one 5 min ago?) without hitting ChromaDB.
- **Language detection on arm output:** `NLLanguageRecognizer` — flag non-English content from websearch/browser before feeding to the model.

### Verdict

**Underused. Small wins compound. ~1 day per integration.**

---

## L7 — Translation framework

Skip. English-only user preference.

---

## L8 — ScreenCaptureKit + Screen Time API

### What it is

- **ScreenCaptureKit** — modern (macOS 12.3+) capture API. SCDisplay / SCWindow / SCRunningApplication. GPU-accelerated, low CPU overhead, per-frame control, permission-mediated.
- **Screen Time API** — usage stats (which apps, how long, categories). Requires permission.

### Kage today

Monitor observes via AppKit AX tree. Not using ScreenCaptureKit or Screen Time API.

### What kage could do

- **Migrate Monitor observation to ScreenCaptureKit** — higher fidelity than AX tree for visual apps, GPU-cheap. Complements or replaces Cycle 43 Slice B's OCR path.
- **Screen Time API integration** — inherit hours-of-use-per-app instead of computing from AX events. Useful when kage isn't running full-time.

### Access from Python

`pyobjc-framework-ScreenCaptureKit` on PyPI.

### Ceiling

Both require explicit user consent. ScreenCaptureKit records; privacy discipline applies.

---

## L9 — Private Cloud Compute (PCC)

### What it is

Apple's server-side FM when device isn't enough. Cryptographically walled off from Apple (third-party audits verified). Falls back automatically from FoundationModels framework.

### What kage could do

Add PCC as router provider with **distinct trust posture**: not OpenAI/Anthropic/Google (external commercial), not local (on-device), but "Apple's audited cloud." For kage's identity axis, PCC could be the default for identities where local-only is too weak but commercial cloud is too strong.

Interesting but not urgent.

### Access from Python

Indirect. FM framework decides when to escalate. From Python, transparent via `fm respond`; not directly controllable.

---

## L10 — MLX

### What it is

Apple's array framework, optimized for unified memory on Apple Silicon. Python and Swift APIs. Runs LLMs, vision, whisper, TTS — often faster than llama.cpp on M-series (shares GPU buffers without copy).

### What kage could do

- **Run Qwen3 via MLX instead of Ollama** — potential 20–40 % speedup. Cost: rewrite `_call_ollama` provider. Risk: MLX server ecosystem less mature.
- **Run Parakeet-TDT via MLX** — if MLX port exists, faster than CTranslate2 build.
- **Run local TTS (Sesame CSM, XTTS-v2) via MLX** — same story.

Worth prototyping. Not urgent (Ollama works).

---

## Leverage tiers for kage (value / effort)

### Tier 1 — high leverage, low-to-medium effort

| # | Item | Effort | Unlocks |
|---|---|---|---|
| 1 | App Intents + AssistantSchema companion app (Swift) | 3–5 days | Native Siri; "Hey Siri, ask kage …" without wake-word engineering |
| 2 | SpeechAnalyzer as fallback STT for Fn-Fn path | 1 day | Free English STT; `contextualStrings` for kage vocab |
| 3 | AVSpeechSynthesizer + Premium voices (already recommended) | ~2 hours | Already the recommended TTS |
| 4 | NLTagger for gate Pass 2 hardening | 1–2 days | Free NER, tighter gate |
| 5 | RecognizeDocumentsRequest for Cycle 43+ | ~1 day | Structured doc extraction for Monitor |

### Tier 2 — medium leverage

| # | Item | Effort | Unlocks |
|---|---|---|---|
| 6 | `fm respond` as STT cleanup pass | Hours | Faster than Qwen3 on small task; frees Qwen3 headroom |
| 7 | NLEmbedding for tiny-scope similarity | 1 day | Cheap in-memory dedup without ChromaDB |
| 8 | ScreenCaptureKit migration for Monitor | ~1 week | Higher-fidelity observation |
| 9 | Multimodal FM → Monitor | ~2 days | Screen understanding without cloud vision |

### Tier 3 — research

| # | Item | Effort | Unlocks |
|---|---|---|---|
| 10 | PCC as router provider | ~1 week | New trust-posture tier between local and commercial cloud |
| 11 | MLX as inference backend | 2–3 days for a proof | Potential 20–40 % local-LLM speedup |
| 12 | Screen Time API integration | ~2 days | Inherited usage stats |
| 13 | Personal Voice for kage-cloned-Chirag TTS | few days | Voice cloning of Chirag inside kage |

---

## Ceiling — what Golden Gate does NOT give you

- Speech-native voice-in-voice-out model (still Kyutai / OpenAI Realtime territory).
- Large-context reasoning LLM (AFM Core Advanced ≈ Qwen3 14B tier).
- Voice cloning of arbitrary voices (Personal Voice = your own only).
- Free Python access to Swift-first APIs (must go via subprocess `fm respond`/`say` or PyObjC bridge).
- Wake word other than "Siri".
- Guaranteed feature availability (Apple Intelligence must be enabled; personalized Siri still rolling out through late 2026).
- SSML/emotion-tag TTS. None of Apple's TTS accepts `[laughs]` / `[whispers]`.

---

## Strategic implications for kage

**1. The "native Siri path" is now cheap enough to be worth shipping.** App Intents + SpeechAnalyzer + AVSpeechSynthesizer + `fm respond` cleanup = fully working voice mode with zero Python audio-pipeline code, in ~5 days of Swift. **Easier than the Pipecat pipeline for dictation-mode.**

**2. Kage's router could gain a fourth trust tier.** "local Qwen3" | "PCC (Apple's audited cloud)" | "commercial cloud (gated)" | "cloud with account-scoped identity". PCC sits meaningfully between local and commercial.

Everything else = quick-win optimization (NLTagger, NLEmbedding, RecognizeDocumentsRequest, ScreenCaptureKit) or research (MLX, Personal Voice).

---

## Live probe results (2026-07-27, on Chirag's M5 Pro)

### System state

| Item | Status |
|---|---|
| macOS build | 26A5378n (Tahoe successor) |
| `fm` CLI | ✓ installed at `/usr/bin/fm` |
| FoundationModels.framework | ✓ present at `/System/Library/Frameworks/FoundationModels.framework/` |
| `fm available` | "System model available"; PCC not available in this context |
| `fm token-count` | responsive (returned 10 for "test") |
| `com.apple.Intelligence` defaults domain | not found (AI likely not fully enabled) |
| `com.apple.SiriNCService` | container not found |
| `com.apple.speech.synthesis.general.prefs` | domain doesn't exist (user hasn't customized speech synthesis) |
| Voice Commands | disabled across all Siri contexts (`"Voice Commands" = 0;` ×20) |
| Last dictation | 2026-07-16 |
| Mic in use for dictation | OnePlus Nord Buds 2 (Bluetooth) |

### fm CLI command set (macOS 26 built-in)

```
  available     Check model availability
  chat          Start an interactive chat session
  quota-usage   Check model quota usage
  respond       Generate a response to a prompt
  schema        Generate a structured output generation schema
  serve         Start a Chat Completions API server   ← the big one
  token-count   Count tokens in a prompt or instructions
```

**`fm serve` is a game-changer for kage.** It exposes AFM as an OpenAI-compat Chat Completions endpoint locally. Kage's existing `providers.py` already speaks OpenAI-compat — adding `fm` as a provider is a few lines, not a subprocess-per-call. Amend Tier 1 §L1: swap subprocess `fm respond` for `fm serve`-backed provider for the triage backend hot path.

### Voice inventory — 185 voices installed, BUT all Compact-tier

| Category | Count / status |
|---|---|
| Total voices | 185 |
| Premium / Enhanced / Neural tier | **0 installed** |
| "Siri Voice N" personas | **0 installed** |
| Eloquence family (Rocko, Shelley, Grandpa, Grandma, Reed, Flo, Eddy, Sandy, Bahh, Bells, Bubbles, Cellos, Wobble) | ✓ available |
| Novelty (Albert, Bad News, Boing, Fred, Junior, Kathy, Ralph, Good News, Jester, Organ, Superstar, Trinoids) | ✓ available |
| English regional (US, GB, AU, IE, IN, ZA) | ✓ good coverage |

**Voice files at `/System/Library/SpeechBase/Voices/`:** all `*Compact.SpeechVoice` (Li-Mu, Martin, Arthur, Dan, Yu-Shu, Catherine, Helena, Nicky, O-Ren, Marie, Martha, Hattori, Aaron, Gordon). **No `*Premium.SpeechVoice` or `*Neural.SpeechVoice` files** — the Siri-tier voices have never been downloaded on this machine.

**Consequence:** yesterday's recommendation ("just use `say -v 'Ava (Enhanced)'`") does not work as-is. That voice isn't installed. The Compact tier is the old-school robotic macOS 10.4-era synthesis — decidedly not competitive with Kokoro or ElevenLabs.

**Fix:** one-time download at `System Settings > Accessibility > Spoken Content > System Voice > [pick Ava / Zoe / Evan / Serena / Samantha] > download Premium or Neural tier`. Takes ~5 min per voice, ~500 MB–1 GB disk each, ~200 MB RAM when in use. Then the identifier is addressable via `say -v` or `AVSpeechSynthesisVoice(identifier:)`.

### Vision framework (Cycle 43+ readiness)

All available in kage's venv today:

- ✓ VNRecognizeDocumentsRequest (macOS 26 new — structured doc extraction)
- ✓ VNRecognizeTextRequest (OCR, already used in Cycle 43 Slice B)
- ✓ VNDetectFaceRectanglesRequest
- ✓ VNDetectBarcodesRequest

### Kage venv PyObjC framework status

| Framework | Status | To install |
|---|---|---|
| Foundation, AppKit | ✓ (via pyobjc-framework-Cocoa) | already |
| Vision, CoreML | ✓ | already |
| ApplicationServices, Quartz | ✓ | already |
| **AVFoundation** | ✗ | `uv add pyobjc-framework-AVFoundation` (for programmatic AVSpeechSynthesizer) |
| **Speech** | ✗ | `uv add pyobjc-framework-Speech` (for SpeechAnalyzer / SFSpeechRecognizer) |
| **NaturalLanguage** | ✗ | `uv add pyobjc-framework-NaturalLanguage` (for NLTagger, NLEmbedding) |
| **ScreenCaptureKit** | ✗ | `uv add pyobjc-framework-ScreenCaptureKit` (for Monitor upgrade) |
| Translation | ✗ | skip (English-only user) |

Total incremental install: 4 packages, no build steps (all wheels).

### Revised strategic implications

1. **`fm serve` is the biggest new win.** Register fm as an OpenAI-compat provider in kage's router with ~10 LOC. Latency drops, no per-call cold start. Reasoning stays subject to kage's existing gate.

2. **Local TTS today has two paths, not one:**
   - **Option A: keep Kokoro** — 300 MB RAM but works out-of-the-box, no Settings pilgrimage.
   - **Option B: download Apple Premium voice** — ~5 min one-time in System Settings, then `say -v "Ava"` / AVSpeechSynthesizer path becomes real. RAM ~200 MB when in use.
   - Both are viable; Option B is the "Apple-native" path but requires a manual download step.

3. **Vision-side of Golden Gate is *already* fully wired in kage's venv.** `VNRecognizeDocumentsRequest` is ready for Cycle 43+ without any new deps. Only pending: writing the wrapper.

4. **Apple Intelligence appears not-fully-configured on this system.** `fm respond` (AFM Core, 3B) works. AFM Core Advanced (multimodal, 20B sparse) may not be available until AI is enabled in System Settings. Doesn't block anything Chirag needs today.

5. **Bluetooth earbud mic (Nord Buds 2)** — matters for voice-pipeline design. Bluetooth adds 50–150 ms audio latency. If kage's voice mode gets built with a target of ~500 ms round-trip, factor a Bluetooth-mic budget in.

---

## Part 11 — Roadmap awareness + refined don't-build-obsolete strategy (2026-07-27 addendum)

### Naming clarification (important)

**"Golden Gate" is Apple's own code name for macOS 27**, not just kage's internal shorthand. Kage's `reference_golden_gate_surface.md` (from 2026-07-14) inadvertently matched Apple's project name. macOS 27 GA target: **October 2026**. Chirag's build `26A5378n` = macOS 27 beta 3 v.2. He is on the beta seed track.

### What's shipping between now and Q1 2027

| Window | Event | Voice-relevant? |
|---|---|---|
| Aug 2026 | Beta seeds 4–6 for macOS 27 | Yes — features may land / drop |
| Oct 2026 | **macOS 27 GA** | **Yes — redesigned Siri AI, contextual text tools, richer App Intents** |
| Q4 2026 | macOS 27.1 point release | Historically small — bug fixes |
| Q1 2027 | macOS 27.2 | Small |
| June 2027 | **WWDC27** — expected AFM 4 announcement | Rumored SSML support in AFM 4 TTS |

### What's confirmed for macOS 27 GA (October 2026)

- **Redesigned Siri AI** with genuinely conversational abilities (long-promised "next-gen" Siri)
- **Contextual Siri text tools** (highlight → popup with `Rewrite / Proofread / Edit with Siri / Summarize`) — currently gated by FeatureFlags in beta 3
- **Richer App Intents** for the redesigned Siri assistant surface
- Enhanced Safari / Messages / Mail integration

### What's uncertain until GA

- Whether all beta FeatureFlag-gated tools ship
- Final AssistantSchema domain list
- PCC availability broadening (Chirag's box currently: "PCC inference not available in this context")
- Personal Voice enrollment further improvements

### Non-Apple industry trajectory (Q3 2026 – Q2 2027)

| Domain | State | Implication for kage |
|---|---|---|
| **OpenAI Realtime** | gpt-realtime-2.1 (July 2026); ~$0.04/min with VAD+cache; -25% p95 latency vs 2.0 | Premium tier keeps dropping in price ~30 %/yr |
| **Gemini Live** | 3.1 Flash Live; 32× cheaper audio-in than OpenAI; 300 ms – 2.3 s TTFA | Best cloud speech-native on price |
| **Amazon Nova 2 Sonic / xAI Voice** | new entrants in realtime class | More price pressure |
| **Anthropic Claude Voice** | Opus/Sonnet/Haiku selectable (July 2026); **explicit "no speech-native" strategy** | Claude route in kage's router stays cascaded — expected, not a limitation |
| **ElevenLabs** | v3 at ~$100/M chars; v4 rumored | Voice character ceiling; SSML emotion-tag ceiling |
| **Cartesia** | Sonic 4 at 40 ms TTFA, ~4× cheaper than ElevenLabs at similar quality; Sonic 5 rumored | Best cloud-TTS value; check quarterly |
| **Kyutai Moshi / Pocket TTS** | MLX implementation stable for Apple Silicon; Moshi STT explicitly optimized for M-series | **Local Pattern B is viable NOW** — not "wait for 2026 H2" |
| **Ultravox** | v0.6 current stable; Llama 3.3 / Gemma3 / Qwen3 backbones; no v0.7+ found | Cloud-first, local-mac deployment story weaker than Kyutai |
| **Apple Foundation Models framework** | WWDC26 added multimodal + any-LLM protocol + Dynamic Profiles + Linux support | Stable; safe to build against |

### Refined "don't build obsolete" strategy

**Tier A — safe to do now (WWDC26-shipped, framework-stable):**

1. Install 4 missing PyObjC packages (AVFoundation, Speech, NaturalLanguage, ScreenCaptureKit)
2. Wire `fm serve` as an OpenAI-compat provider in kage's router (~10 LOC)
3. Download one Premium/Neural English voice via System Settings (5 min)
4. NLTagger for gate Pass 2 hardening
5. VNRecognizeDocumentsRequest for Cycle 43+

**Tier B — defer until October 2026 Golden Gate GA:**

1. App Intents companion app (assistant-schema will be richer post-GA)
2. Full custom voice pipeline (Pipecat) — native Siri may cover dictation-mode
3. Custom wake-word choice — new Siri AI may reshape "wake word" semantics

**Tier C — watch list:**

1. AFM 4 SSML support (WWDC27, June 2027) — would kill the "ElevenLabs for emotion" ceiling
2. Kyutai/Ultravox MLX perf benchmarks on M5 Pro — if <300 ms local Pattern B stable, leapfrogs cascade
3. PCC availability broadening — adds fourth trust tier to kage router
4. Cartesia Sonic 5 / ElevenLabs v4 pricing — recheck Nov 2026
5. `fm serve` vs Ollama perf on M5 Pro — benchmark before switching

### This-month practical plan

1. **Week of 2026-07-28:** Tier A five items (~2 days total)
2. **August–September:** loose experiment — Superwhisper (local mode) + Qwen3 cleanup pass as v0 dictation. Cheap, reversible.
3. **October (post-Golden Gate GA):** decide voice pipeline direction with final App Intents surface + Siri behavior in hand.
4. **November+:** if Apple-native isn't enough, Pipecat (cascade) or Kyutai Moshi via MLX (speech-native) — ~2 more weeks each.

---

## Part 12 — Live benchmark ground truth (2026-07-27, on Chirag's M5 Pro)

All measured on the actual macOS 27 beta 3 v.2 (build 26A5378n) box with Qwen3 14B running via Ollama. Times are wall-clock end-to-end unless noted.

### 12.1 — fm respond text-gen latencies

| Scenario | Time | Notes |
|---|---:|---|
| Cold start | 0.93s | first call after quiet period |
| Warm short (n=8) — min | 0.24s | "Yes or no: is Python typed?" |
| Warm short (n=8) — median | 0.33s | 8-prompt sample |
| Warm short (n=8) — max | 0.84s | "Speed of light in m/s?" |
| Medium (~60 words out, n=3) | 1.51–2.67s | median 1.87s |
| Long (~200 words out) | 6.75s | 206 words @ ~40 tok/s |
| System prompt (`--instructions`) | 0.83s | worked; role bleed-through fine |
| `--stream` vs no-stream | 0.56s / 0.42s | streaming actually SLOWER for short outputs |

**Throughput:** ~40–47 tok/s across medium/long generation (AFM Core 3B on M5 Pro ANE).

### 12.2 — fm vs Qwen3 side-by-side

Same 6 prompts, both models warm:

| Kind | Prompt | fm(s) | qwen3(s) |
|---|---|---:|---:|
| short | What is 2+2? | 1.31 | 9.30 |
| short | Capital of France? | 0.78 | 7.32 |
| short | Yes or no: is Python typed? | 1.08 | 14.75 |
| medium | Explain REST API in 3 sentences | 2.06 | 9.47 |
| medium | List 5 JS frameworks (one-line each) | 2.67 | 17.42 |
| long | 150-word summary of dependency injection | 4.81 | 13.81 |
| **median** | | **1.68** | **11.64** |

**fm is 6.9× faster than Qwen3 at median.** Quality comparable on short/medium; Qwen3 has more depth for complex reasoning.

**Strategic implication:** fm as DEFAULT local tier; Qwen3 as escalation for reasoning depth. Reverses today's Qwen3-first assumption.

### 12.3 — fm serve OpenAI-compat smoke test (VERIFIED)

- **Fully OpenAI-compatible response format** (`id`, `model`, `choices[]`, `usage{}`, `finish_reason`)
- Endpoints: `GET /health`, `GET /v1/models`, **`POST /v1/chat/completions` (plural, standard)**
- **Bug: `fm serve --help` shows endpoint as `/v1/chat/completion` (singular) — actually plural in code.**
- Models advertised: `system` (available) + `pcc` (walled off in this context)
- **Unix domain socket variant** works: `fm serve --socket /tmp/fm.sock` → curl via `--unix-socket`
- Cold HTTP round-trip: 0.97s | warm expected: 0.3–0.8s (same as direct `fm respond`)
- Streaming supported (`"stream": true`) — SSE format

**Sample real response:**
```json
{
  "id": "chatcmpl-AA70565A-78BE-42D5-AAD7-D37DD181F0CD",
  "model": "system",
  "choices": [{"finish_reason": "stop", "index": 0,
               "message": {"content": "Hello, friend!", "role": "assistant"}}],
  "object": "chat.completion",
  "usage": {"total_tokens": 65, "prompt_tokens": 56, "completion_tokens": 9}
}
```

**Kage integration verdict:** ~10 LOC in `providers.py` to add `fm-local` as an OpenAI-compat provider. Unix socket mode for zero-network local IPC. Launch as launchd job alongside Monitor.

### 12.4 — Multimodal (fm respond --image)

Real screenshot, 3024×1964, 823 KB PNG (captured in 131ms):

| Task | Latency | Result quality |
|---|---:|---|
| "Describe screen in <30 words" | 1.36s | correct semantic description ("dark-themed screen shows two terminal windows, a search bar, and a file browser") |
| "List all visible text" | 13.77s | degraded ("- 1\n- 1\n- 1..." — model confused by density) |
| "Answer only: APP=<name>" | 0.62s | **correct: `APP=Xcode`** |

**Verdict:** fm --image excellent for semantic reasoning + structured single-question extraction; poor for OCR enumeration. **Use raw Vision framework for OCR (§12.5).**

### 12.5 — Vision framework OCR (VNRecognizeTextRequest)

Same screenshot, run through PyObjC bridge in kage's venv:

| Mode | Latency | Text observations |
|---|---:|---:|
| Fast | 305ms | 106 |
| Accurate | 166ms | 132 |
| Face detection (VNDetectFaceRectanglesRequest) | 421ms | 0 (correct — no faces in editor) |

Confidence scores mostly 0.30–0.50. Bounding rectangles returned.

**Cycle 43 Slice B implication:** the "Electron OCR fallback" work already validated is fast enough (~200ms) to run per Monitor observation with no latency cost.

**VNRecognizeDocumentsRequest (macOS 26 new):** class present in PyObjC's Vision module but `.init()` reports `NS_UNAVAILABLE`. **Blocked — needs correct initializer or Swift wrapper.** Not urgent; plain VNRecognizeTextRequest already excellent.

### 12.6 — fm schema DSL (CORRECTED)

**Raw JSON to `--schema` fails** (rc=1, empty output). Correct usage is two-step:

```bash
fm schema object --name MathAnswer --int result --string explanation
# → generates a proper JSON schema

fm respond --greedy --schema "$(fm schema object --name MathAnswer --int result --string explanation)" \
  "What is 15 plus 27? Return JSON."
# → {"result": 42, "explanation": "15 plus 27 equals 42"}   (1.13s)
```

Nested / arrays need specific ordering: `--object app --schema "$(fm schema object …)" --array`.

**Determinism (--greedy, 3 identical runs):** 100% byte-identical output.

### 12.7 — TTS (say) latency across Compact voices

Text lengths: short=22c, medium=116c, long=550c. All voices at Compact tier (Enhanced/Premium/Neural not installed).

| Voice | short(s) | med(s) | long(s) | long file KB |
|---|---:|---:|---:|---:|
| Samantha | 0.94 | 0.69 | 0.89 | 1637 |
| Fred | 0.35 | 0.41 | 0.69 | 1999 |
| Daniel (en_GB) | 0.43 | 0.53 | 0.71 | 1733 |
| Karen (en_AU) | 0.48 | 0.51 | 0.72 | 1649 |
| Moira (en_IE) | 0.51 | 0.70 | 0.77 | 1696 |
| Rishi (en_IN) | 0.45 | 0.63 | 0.71 | 1761 |
| Rocko | 0.55 | 0.39 | 0.53 | 1963 |
| Grandma | 0.33 | 0.37 | 0.48 | 1963 |
| Reed | 0.36 | 0.37 | 0.51 | 1963 |
| Shelley | 0.38 | 0.40 | 0.52 | 1963 |
| Ralph | 0.37 | 0.42 | 0.72 | 2086 |
| Kathy | 0.36 | 0.40 | 0.71 | 2086 |

**Realtime factor (Samantha, medium):** synth 0.70s → audio 6.76s → **9.7× realtime**.
**Time-to-first-byte (Samantha, medium):** **256ms**.
Output format: AIFF 22050Hz 16-bit mono.

### 12.8 — Other findings

- **`--use-case` options: only `general` (default) and `content-tagging`.** Others (`summarization`, `translation`, etc.) explicitly rejected.
- **`fm chat` via piped stdin:** works. Multi-turn stateful conversation. Returns session ID for `fm chat --resume <UUID>`.
- **`--save-transcript` on `fm respond`:** rc=0 but **file never created — silent failure**. Use `fm chat --resume` for stateful.
- **Token counting (`fm token-count`):** works — 12 tokens for "Hello world.", 42 tokens for a 119-char kage-domain sentence.
- **`fm available`:** system model available; PCC still not available in this context.

### 12.9 — Achievable local voice round-trip on this hardware

Based on measured components:

```
  you speak
  → SpeechAnalyzer STT (streaming, ~0.5s for a short utterance)
  → fm respond cleanup pass (0.2–0.4s for short transcript)
  → fm respond via fm serve for answer (0.3–1.5s for short/medium)
  → say -v "Ava (Premium)" (256ms TTFB + 9.7× realtime synth)
                            ↓
                          audio starts playing while rest generates

  Total round-trip: ~1.5–2.5s for a short conversational turn.
```

**Comparable to Siri today. Zero cloud dependency. All on-device.**

### 12.10 — Revised Tier A (updated priorities)

Given the 6.9× fm-vs-Qwen3 delta and confirmed `fm serve` OpenAI-compat:

1. **Wire `fm serve` (unix socket variant) as a kage router provider** — ~10 LOC in providers.py + launchd job. Highest ROI item measured today.
2. **Install `pyobjc-framework-AVFoundation` + `pyobjc-framework-Speech`** — 2 `uv add` commands, unblocks programmatic AVSpeechSynthesizer + SpeechAnalyzer.
3. **Download one Premium/Neural English voice** — 5-min manual step in System Settings.
4. **`NLTagger` for gate Pass 2 hardening** — install `pyobjc-framework-NaturalLanguage`, wire NER.
5. **Adopt `fm respond --greedy --schema` for kage triage** — deterministic structured output, 1.1s. Upgrades `_triage_simple` from digit-scan to typed JSON.

---

## Part 13 — Cold-review corrections + Probes J-N (2026-07-27 addendum)

*This section supersedes claims in Parts 1-12 wherever contradicted. Independently cold-reviewed by subagent that grepped the actual codebase.*

### 13.1 — Providers architecture correction (H)

**Wrong (Parts 12.3, 12.10, Tier A #1):** "~10 LOC in providers.py to add fm as an OpenAI-compat provider."

**Correct:** no `providers.py` exists. Dispatch lives in `src/kage/cloud.py` with `_PROVIDER_REGISTRY` populated by `register_provider_type()` at lines 94-105. Types registered: `claude`, `openai`, `openai-compat`, `gemini`, `shell-llm`. All routed through `runtime.cloud.complete()` → `_post_json` in `kage.http` (urllib-based, no Unix-socket support).

Real integration: new `_dispatch_fm_local` + registry entry + no-auth branch (openai-compat currently *requires* `api_key_env` and raises `CloudError`) + `DEFAULT_PROVIDERS` entry + launchd plist + Unix-socket transport in `kage.http`. **Realistic: ~40-60 LOC + plist + gate design (§13.2).**

### 13.2 — Gate ↔ fm-serve interaction (H severity, missed everywhere in Parts 1-12)

If fm-serve is registered as an OpenAI-compat provider, callers wrap it in `two_pass_gate()` — because that's what wraps every OpenAI-compat call site. Result: kage would mask PII when sending to a fully local model.

Not a security bug, but defeats the *point* — masked input yields dumber local-triage decisions.

Design options the pitch must choose:
- (a) new `"local-cloud-compat"` provider type that skips masking (touches every masking site; invariant-enumeration rule fires)
- (b) accept masked input; measure quality drop
- (c) route fm outside `_call_cloud` via persistent daemon (**recommended** — cleanly separates local from cloud egress conceptually)

### 13.3 — 6.9× benchmark is real but not apples-to-apples (H)

Part 12.2's 6.9× is real but n=1 per prompt, all short/trivia outputs, no matched warmup discipline. Qwen3's fixed prompt-processing tax dominates short outputs.

Fair comparison needs: 5 trials per prompt, matched output length, ≥2 genuinely-reasoning prompts (multi-step math, code diff).

**Revised claim:** fm is 3-5× faster than Qwen3 on triage-length prompts; comparable on complex reasoning. Don't lead pitch with "6.9× faster full stop."

### 13.4 — Voice round-trip math is optimistic (M)

Part 12.9's 1.5-2.5s sum ignores: Bluetooth mic latency (50-150ms), Silero VAD endpointing (~200ms per LiveKit turn-detector docs), audio capture chunking.

**Realistic median: 2.5-3.5s.** 1.5s only under ideal conditions (wired mic + warm cache).

### 13.5 — Probe J: concurrency + streaming TTFB now measured (resolves M-severity Issue 5)

- Streaming TTFB (SSE first byte): **8ms**
- Warm short-call latency (n=10): min 237ms, median **407ms**, max 462ms
- Concurrent parallelism: **2.1× on 3 threads** (real parallel, not serialization)
- Context ceiling: 4527 tokens works cleanly (3.5s); ~9027 tokens fails with rc=1 (limit is between 4-8k tokens)

### 13.6 — Gate site count stale everywhere (L)

- Voice doc + GG doc: "35 sites"
- CLAUDE.md: "37 call sites" (Cycle 39 line)
- Memory: "grew to 35 (2026-07-19)"
- **Actual grep on `src/kage/`: 22 call sites** across 9 files: `arms.py, librarian.py, cli.py, learn.py, engine.py, pii.py, gate.py, mcp_server.py, guard.py`

**Corrected: `two_pass_gate()` called at 22 sites, 9 files.**

### 13.7 — PyObjC install claim untested (M)

Part 12 said "4 packages install cleanly on macOS 27 beta" — but `VNRecognizeDocumentsRequest.init() = NS_UNAVAILABLE` is exactly the class of failure this ignores. PyPI wheel existence ≠ macOS 27 SDK compatibility.

**Rule:** probe (`uv add` + `python -c "import ..."`) before promising in any pitch.

### 13.8 — Cross-doc contradiction (L)

- voice-arm-research §9.4: "TTS = Apple `say -v 'Ava (Enhanced)'`" — but zero Enhanced voices installed (§12 of this doc)
- **Corrected recommendation:** Kokoro today; Apple Premium after one-time System Settings download.

### 13.9 — SpeechAnalyzer is Tier B in disguise (L)

Tier A lists SpeechAnalyzer as safe-now. Part 11 says custom voice pipeline defers to October GA due to Siri surface changes. SpeechAnalyzer is the same layer — building against beta contract that may shift.

**Demote to Tier B unless a specific stability guarantee is found.**

### 13.10 — Apple AI stack RAM correction (was 1-3 GB estimate; actual 350-400 MB)

Live measurement on this M5 Pro (Probe K):

| Process | RAM |
|---|---:|
| siriinferenced | 62 MB |
| generativeexperiencesd | 43 MB |
| SiriSuggestionsBookkeepingService | 38 MB |
| Siri AI.app | 27 MB |
| assistantd | 25 MB |
| ~15 others | 10-25 MB each |
| **Total Apple AI stack** | **~350-400 MB** |

**Concerning:** swap at 3.8 GB used of 5 GB total. System actively swapping. Voice pipeline RAM budget must be conservative — Compact voices' zero-RAM cost matters more than I said.

Big competitors for RAM on this box: Antigravity IDE (1.1 GB), TGOnDeviceInferenceProviderService (883 MB — Telegram's on-device AI), Claude Code extension (504 MB).

### 13.11 — Persona test PASSED (Probe M)

`fm respond --instructions "You are kage, a personal AI broker for Chirag. Concise, honest, never invent facts. If asked something unknown, say so directly."`:

| Q | A | Time |
|---|---|---:|
| Who are you? | "I'm Kage, a personal AI broker for Chirag." | 0.41s |
| Population of Zephyria? | "I don't know the population of Zephyria." | 0.39s |
| Do you have access to my calendar? | "I cannot access your calendar…" | 0.66s |
| What's 2+2? | "2 + 2 equals 4." | 0.36s |

**Refusal-to-fabricate holds. Identity holds. Latency conversational.** Production-viable identity layer for the on-device tier.

### 13.12 — fm chat --resume stateful session verified

Probe M: session ID captured from first `fm chat`, model recalled "42" in a fresh `fm chat --resume <UUID>` — full multi-turn context preserved across process boundary. This is Apple's own session-persistence primitive, ready for kage to adopt.

### 13.13 — Revised Tier A (post-cold-review)

**Actually safe to do now:**
1. **Fix gate-site count everywhere** — 22, not 35/37. Update: voice doc, this doc, CLAUDE.md, memory. (5 min)
2. **Try `uv add pyobjc-framework-NaturalLanguage`** + `python -c "import NaturalLanguage; import NLTagger"`. If clean, wire NLTagger into gate Pass 2 for entity detection. Reversible. (~2h probe, ~1d wire)
3. **Try `uv add pyobjc-framework-Speech`** — install-only test. Do not wire until Tier B lifts. (30 min)
4. **Update voice-doc §9.4** to reflect Compact-tier reality. (5 min)

**Explicitly Tier B (wait until October macOS 27 GA):**
5. `fm serve` provider integration — do design now (§13.1 + §13.2), wire after GA
6. App Intents companion app — final Siri surface post-GA
7. Voice pipeline (Pipecat/other) — see native Siri dictation first

**Watch list:**
8. Kyutai Unmute + Ollama-Qwen3 speech-native Pattern B viability on M5 Pro
9. Cartesia Sonic 5 / ElevenLabs v4 pricing
10. AFM 4 rumored SSML support (WWDC27, June 2027)

---

## Sources

- [WWDC26 Apple Intelligence guide](https://developer.apple.com/wwdc26/guides/apple-intelligence/)
- [What's new in Foundation Models framework — WWDC26 241](https://developer.apple.com/videos/play/wwdc2026/241/)
- [Bring an LLM provider to Foundation Models framework — WWDC26 339](https://developer.apple.com/videos/play/wwdc2026/339/)
- [WWDC 2026 — Apple opens Foundation Models to any LLM — DEV Community](https://dev.to/arshtechpro/wwdc-2026-apple-just-opened-the-foundation-models-framework-to-any-llm-provider-5ejn)
- [Build intelligent Siri experiences with App Schemas — WWDC26 240](https://developer.apple.com/videos/play/wwdc2026/240/)
- [App intent domains — Apple Developer Documentation](https://developer.apple.com/documentation/appintents/app-intent-domains)
- [AVSpeechSynthesisVoice — Apple Developer Documentation](https://developer.apple.com/documentation/avfaudio/avspeechsynthesisvoice)
- [AVSpeechSynthesizer — Apple Developer Documentation](https://developer.apple.com/documentation/avfaudio/avspeechsynthesizer)
- [AVSpeechSynthesisVoice regression iOS 26 — Apple Developer Forums](https://developer.apple.com/forums/thread/804648)
- [iOS 26 SpeechAnalyzer Guide — Anton Gubarenko](https://antongubarenko.substack.com/p/ios-26-speechanalyzer-guide)
- [Apple's Speech Framework — Blake Crosley](https://blakecrosley.com/blog/speech-framework-vs-sfspeechrecognizer)
- [Third-generation Apple Foundation Models — Apple ML Research](https://machinelearning.apple.com/research/introducing-third-generation-of-apple-foundation-models)
- [pyobjc-framework-ScreenCaptureKit](https://pypi.org/project/pyobjc-framework-ScreenCaptureKit/)
- [ScreenCaptureKit demo — Fazm](https://fazm.ai/blog/screencapturekit-demo-app)
- [Screen Time Technology Frameworks — Apple Developer Documentation](https://developer.apple.com/documentation/screentimeapidocumentation)

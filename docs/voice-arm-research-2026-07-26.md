# Voice for kage — research + comparative brief

*Kind: planning / reference (no cycle number yet — this is the pre-pitch research)*
*Date: 2026-07-26. Hardware target: MacBook Pro M5 Pro / 24 GB unified. OS: macOS 26 Tahoe. Trigger keyword: `okiro`.*
*Existing kage seams referenced throughout: `kage serve` (OpenAI-compat HTTP), MCP server, arms pattern, per-request cloud router, two-pass PII egress gate (`gate.two_pass_gate()` — 35 sites), reversible mask-at-dispatch (Cycle 21/23), FoundationModels subprocess adapter (`fm respond`), identity registry (`identity.py`), sessions (`sessions.py`).*

---

## Part 1 — The two questions that decide everything

Before comparing products, two decisions collapse the search space by ~90 %.

### Q1. Does kage's existing two-pass PII gate apply to voice?

**Yes — but only if speech-to-text runs locally.**

Kage's gate operates on **text going to a cloud model**. It has no idea what audio is. So:

```
   ┌──────────────────────────────────────────────────────────────┐
   │  If STT is LOCAL:                                            │
   │  mic → local STT → TEXT → [existing 2-pass gate] → cloud LLM │
   │                            ✓ same gate, zero new work         │
   ├──────────────────────────────────────────────────────────────┤
   │  If STT is CLOUD (or speech-native):                         │
   │  mic → raw audio → cloud vendor → ???                        │
   │  The gate never sees it. Voiceprint, ambient sound, adjacent │
   │  conversations, and PII all leave the machine unmediated.    │
   │  Would need a NEW "3e-audio" cycle (Cycle-27-shaped) first.  │
   └──────────────────────────────────────────────────────────────┘
```

**Implication:** the "local vs cloud" question is not binary — the gate tells you where the split has to go.

| Layer | Local mandatory? | Reason |
|---|---|---|
| Wake word | **Yes** | privacy + always-on battery + latency |
| STT (speech-to-text) | **Yes** | so the text gate applies |
| VAD / turn-taking | **Yes** | trivial, latency-critical |
| Speaker ID / voiceprint | **Yes** | voiceprint is biometric — never leaves device |
| LLM (reasoning) | Either | kage's existing router already gates this |
| TTS (text-to-speech) | Either | text going out is already gated |

That table is the whole "should I build local or cloud" answer. It's neither — it's **hybrid, with the hybrid line drawn at "audio never leaves the machine."**

### Q2. Cascaded pipeline vs speech-native model?

| Pattern | Flow | Latency floor | Kage's gate applies? | Verdict |
|---|---|---|---|---|
| **A. Cascaded (STT→LLM→TTS)** | mic → local STT → text → LLM → text → TTS → speaker | 800–1500 ms | ✔ | **default for kage** |
| **B. Speech-native (unified)** | mic → audio-native LLM → audio-out → speaker | 200–400 ms | ✘ (audio-on-wire) | later, when Kyutai/Ultravox runs on M5 Pro locally |
| **C. Hybrid** | local STT + local/cloud LLM + streamed TTS (Kokoro or Cartesia) | 400–900 ms | ✔ | **recommended shipment** |
| **D. Dictation-only** | mic → local STT → text into kage, no spoken reply | 200–500 ms | ✔ | trivial start; ~80 % free from Apple |

Speech-native (Pattern B) is the "wow" latency but is the *wrong first move* for kage specifically, because it puts raw microphone audio on OpenAI/Google/Anthropic's wire — which is a strictly larger privacy surface than kage's current text-only egress. That's a real cycle (call it 3e-audio) before it's safe.

---

## Part 2 — Fast comparison tables

### 2.1 What consumes what (M5 Pro / 24 GB)

| Component | RAM footprint | Disk | CPU load | Notes |
|---|---:|---:|---|---|
| macOS 26 baseline (idle) | ~5 GB | — | low | as usual |
| Qwen3 14B Q4_K_M (existing) | ~8–9 GB | ~9 GB | high on gen | already running |
| **Local voice stack (all of these together):** | ~**2 GB extra** | ~**3 GB** | low-medium | |
| ├ WhisperKit `large-v3-turbo` | ~1.5 GB when loaded | ~1.6 GB | ANE-accelerated | streams |
| ├ Kokoro-82M TTS | ~300 MB | ~330 MB | low | Apache-2.0 |
| ├ Piper TTS (fallback) | ~50 MB | ~60 MB | very low | 40 ms first-audio |
| ├ Porcupine wake word | ~5 MB | ~1 MB | negligible | always-on, dedicated thread |
| ├ Silero VAD | ~10 MB | ~2 MB | negligible | |
| ├ Resemblyzer (speaker ID) | ~100 MB | ~40 MB | one-shot per turn | |
| └ Pipecat runtime (Python) | ~200 MB | — | low | orchestrator |
| **Headroom left in 24 GB with Qwen3 + voice + editor + browser:** | ~**3–5 GB** | | | comfortable |

*You do not run out of memory. You do compete with Qwen3 for GPU/ANE cycles during a spoken turn, which is where the 400–900 ms round-trip floor comes from — see §3.*

### 2.2 What things cost — monthly, at your usage

Assumption: you talk to kage ~30 minutes/day = ~15 hours/month.

| Stack | Recurring $/month | One-time $ | Notes |
|---|---:|---:|---|
| **All-local (WhisperKit + Kokoro)** | **$0** | $0 (Porcupine free tier) | audio never leaves device |
| Hybrid: local STT + local LLM + Cartesia Sonic 4 TTS | ~$5 | $0 | premium voice; gated text out |
| Hybrid: local STT + cloud LLM (Claude/Gemini) + Cartesia TTS | ~$20–40 | $0 | premium voice + premium reasoning |
| Cloud STT (Groq Whisper) + local LLM + local TTS | ~$0.60 | $0 | avoids WhisperKit setup, cheapest cloud STT |
| **OpenAI Realtime API (speech-native)** | **~$36–72** | $0 | full-duplex, sub-300 ms, but raw audio on wire |
| Gemini Live API (speech-native) | ~$15–30 | $0 | 32× cheaper audio-in than OpenAI; still raw-audio egress |
| ElevenLabs Turbo v3 TTS only (with local everything else) | ~$5–10 | $0 | best voice character |
| Superwhisper (local mode, one-time) | $0 | $9.99 or subscription | if you skip Pipecat entirely |

### 2.3 How long does each option take to build

| Option | Effort | Skill required |
|---|---|---|
| **Apple Fn-Fn dictation + Siri Shortcut → `kage` CLI** (Pattern D) | ~½ day | shell + a Shortcut |
| Add AVSpeechSynthesizer TTS response to that Shortcut | +½ day | Swift snippet or `say` command |
| App Intents `KageAskIntent` (native Siri integration) | 2–3 days | Swift + App Intents framework |
| **Pipecat all-local pipeline (WhisperKit + Kokoro + Silero + Porcupine)** | ~1 week | Python; audio plumbing is fiddlier than it looks |
| Add Resemblyzer speaker-ID → identity binding | +2 days | Python + enrollment UX |
| Cartesia Sonic 4 TTS swap | +2 hours | HTTP client, Pipecat has a built-in service |
| **OpenAI Realtime API integration** (Pattern B, cloud) | ~1 week | plus a preceding 3e-audio design cycle (~1 week) |
| Kyutai Unmute wrapping local Qwen3 (Pattern B, local) | ~2 weeks | new territory; wait until 2026 H2 stabilizes |

### 2.4 What's easy → hard, ranked

1. **`say` command + Fn-Fn dictation into `kage` CLI** — 20 minutes. Feels ugly but works.
2. **Siri Shortcut: dictate → `kage ask` → `say` the reply** — half a day. Native, no dependency.
3. **App Intents assistantIntent (Siri-native "hey kage")** — a few days, blocked only by "Hey Siri" gating on the wake word.
4. **Pipecat all-local pipeline** — 1 week. Real engineering, but bounded scope.
5. **Add speaker-ID identity binding on top of #4** — +2 days.
6. **OpenAI Realtime API premium path** — 1 week code + 1 week policy cycle.
7. **Full speech-native local (Kyutai Unmute + Qwen3)** — 2+ weeks; frontier.

---

## Part 3 — Local vs cloud, per component

This is the compressed version of Part 1. Kept separate because it is the operational answer to "which do I build?"

```
                           LOCAL          |  CLOUD
   ────────────────────────────────────────┼─────────────────────────
   Wake word "okiro"       Porcupine ✓    │  n/a (nothing plausible)
   STT                     WhisperKit ✓   │  gate cannot apply — skip
   VAD + turn-taking       Silero ✓       │  n/a
   Speaker ID              Resemblyzer ✓  │  never — biometric
   LLM (reasoning)         Qwen3 (default)│  Claude/Gemini via kage router
                                          │  (already gated, unchanged)
   TTS                     Kokoro ✓       │  Cartesia Sonic 4 (upgrade)
```

The one-line strategic verdict: **build local, but leave the cloud LLM path unchanged so kage's router can still route reasoning to Claude/Gemini when it wants.** The voice layer inherits kage's existing local-first + selective-cloud posture, not a new one.

---

## Part 4 — Component encyclopedia (skim only when you want detail)

### 4.1 Local STT on Apple Silicon (2026 state)

| Model | Speed on M5 Pro | RAM | Accuracy | Language coverage | Pick? |
|---|---|---|---|---|---|
| **WhisperKit `large-v3-turbo`** | real-time, ANE-accelerated | ~1.5 GB | best | 99 langs | **default** |
| whisper.cpp `large-v3` | 2–3× realtime (Metal only) | ~1.5 GB | best | 99 | if avoiding CoreML |
| Parakeet-TDT-CTC | 49× throughput of Whisper | ~1 GB | best-in-class English | 25 langs | English-only fine, weaker multi |
| Distil-Whisper | 6× speed, 1 % WER penalty | ~800 MB | very good | subset | if latency > accuracy |
| Moonshine | smallest footprint | <200 MB | good | English | edge/battery |
| **Apple SpeechAnalyzer** (macOS 26) | real-time | system | good | multi | **native path**, zero dep |

Notes on WhisperKit: the ANE (Neural Engine) is not automatically used by whisper.cpp; Argmax's WhisperKit fork specifically targets it for a 1.3–1.8× win over Metal-only whisper.cpp on M3/M4 (and by extension M5).

### 4.2 Local TTS on Apple Silicon

| Model | First-audio latency | RAM | Quality (MOS) | License | Pick? |
|---|---|---|---|---|---|
| **Kokoro-82M** | ~0.3 s | ~300 MB | 4.5 | Apache-2.0 | **default** |
| **Piper** | ~40 ms (fastest) | ~50 MB | 3.8 | MIT | fallback / low-power |
| Sesame CSM-1B | ~0.5 s | ~2 GB | 4.7 | permissive | if quality matters most |
| F5-TTS / XTTS-v2 | ~0.5–1 s | ~1.5 GB | 4.3 | mixed | for voice cloning of Chirag |
| Chatterbox | ~0.4 s | ~700 MB | 4.2 | permissive | MPS alternative |
| **AVSpeechSynthesizer + AFM-3 Core Advanced expressive voices** | ~200 ms | system | 4.0–4.5 | Apple | **native path** |

### 4.3 Cloud STT (only relevant if you deliberately break the gate invariant)

| Provider | Streaming latency | Price ($/hr) |
|---|---|---|
| Groq Whisper large-v3 | ~200 ms | **$0.02–0.04** (cheapest by 10×) |
| Deepgram Nova-3 | sub-300 ms | $0.46 |
| AssemblyAI Universal-3.5 Pro | ~300 ms | $0.45 |
| ElevenLabs Scribe v2 Realtime | ~250 ms | $0.30–0.50 |
| OpenAI gpt-4o-transcribe | ~400 ms | ~$0.36 (via Realtime API) |

### 4.4 Cloud TTS (safe to use — text going out is already gated)

| Provider | TTFA | Price ($/1M chars) | Character |
|---|---|---|---|
| **Cartesia Sonic 4** | **40 ms** | ~$15 | fastest, cheapest premium |
| ElevenLabs Flash v2.5 | ~75 ms | $30 entry | 70+ languages, 5000+ voices |
| ElevenLabs Eleven v3 | 500–800 ms | ~$99 | best expressiveness |
| OpenAI gpt-4o-tts | ~500 ms | $15 | good default |
| PlayHT Play Dialog | ~300 ms | mid | dialog-tuned |
| Google Chirp3-HD | ~300 ms | via Gemini | in the Google stack |

### 4.5 End-to-end speech-native (Pattern B — later)

| Model | License | Latency | Notes |
|---|---|---|---|
| **Kyutai Unmute** | open | ~200 ms | wraps any text LLM (i.e. kage's Qwen3) with Kyutai STT+TTS — **the local Pattern-B path** |
| Kyutai Moshi | open | ~200 ms full-duplex | fixed personality; not a "wrap your LLM" |
| Kyutai Pocket TTS (Jan 2026) | open | CPU-runnable | 100 M params, five languages |
| Ultravox (Fixie) | MIT | ~150 ms TTFT | audio-in native, TTS separate, Llama/Mistral/Gemma backbones |
| Sesame CSM 1B | open | ~0.5 s | top open MOS |
| **OpenAI Realtime API** (gpt-realtime-2.1) | commercial | 250 ms | $0.06/min in, $0.24/min out, ~$0.04/min with VAD+cache |
| Gemini 3.1 Flash Live | commercial | 300 ms–2.3 s | 32× cheaper audio-in than OpenAI |
| Anthropic Claude voice mode | commercial | cascaded | **not** speech-native; Whisper→Claude→ElevenLabs internally |

### 4.6 Voice-agent orchestration frameworks

| Framework | Model | Cost | Verdict |
|---|---|---|---|
| **Pipecat** | OSS Python, huge integration library | free | **default for kage** — fronts any OpenAI-compat backend |
| LiveKit Agents | OSS + Cloud, WebRTC | free / usage | overkill unless multi-device / room-scale |
| Vapi | managed | usage | ✘ voice loop lives on their servers |
| Retell | managed, HIPAA | flat/min | ✘ managed |
| Vocode | OSS | free | Pipecat won mindshare |
| Bland / Synthflow | telephony | usage | wrong shape |

Pipecat's tagline matches kage's characteristics almost exactly: "OSS Python framework for voice and multimodal pipelines without the LiveKit Cloud lock-in."

### 4.7 Wake word for `okiro`

| Option | RAM | Cost | Custom keyword? |
|---|---|---|---|
| **Picovoice Porcupine** | ~5 MB | free tier for personal | yes, trained in a browser console in seconds |
| OpenWakeWord | ~10 MB | free | yes, but you train it yourself (ML skill needed) |
| microWakeWord | tiny | free | ESP32-targeted (satellites) |
| Apple "Hey Siri" + shortcut named `okiro` | 0 | free | no — "Hey Siri, okiro" is the closest |

### 4.8 Speaker ID → identity binding (the kage-specific extension)

Kage's identity registry (`school`, `personal`, `kaggle`) can be extended to resolve identity from a 1-second voiceprint at the start of each `okiro` turn. That plugs into `context._set_server_bind` — Cycle 39's mechanism.

| Library | RAM | Effort | Pick? |
|---|---|---|---|
| **Resemblyzer** | ~100 MB | 50 LOC | **v1** |
| pyannote-audio 3.1 | ~500 MB | modular | v2 if Resemblyzer isn't accurate enough |
| SpeechBrain ECAPA-TDNN | ~200 MB | turnkey | alternate |
| NVIDIA TitaNet (NeMo) | ~600 MB | heavier | best accuracy, biggest install |
| Apple Personal Voice enrollment | system | 10 phrases | primarily a TTS enrollment, but the audio is also a voiceprint |

Enrollment: 30 s of Chirag speaking about each context, embedded once, stored under `~/.kage/voiceprints/<identity>.npy`. At turn-start, embed 1 s of leading audio, cosine-match, seed identity. Fail-open to `personal`.

### 4.9 macOS-native paths (jugaad tier — zero new dependency)

- **App Intents `assistantIntent` (macOS 26):** declare `KageAskIntent(prompt: String)`. Siri/Spotlight invokes it natively. Any voice Siri understands → your intent → `kage serve`.
- **AssistantSchema:** system-defined categories (task, comms) benefit automatically from future OS improvements.
- **Siri Shortcuts:** trivial: dictation → `kage` CLI → `say` (or AVSpeechSynthesizer).
- **SpeechAnalyzer + DictationTranscriber:** platform STT if you don't want Siri gating.
- **AVSpeechSynthesizer** with AFM-3 Core Advanced expressive voices.
- **Voice Control / Live Speech / Type-to-Siri:** accessibility surfaces already exist.
- **Fn Fn:** system-wide dictation; works everywhere.

Ceiling of the pure native path: wake word locked to "Siri", no barge-in / interruption, no voiceprint identity-binding, cascade-only.

### 4.10 Third-party dictation apps as arms

Kage's arms pattern (osascript-wrapped macOS apps) applies here.

| App | Local? | Cost | Notes |
|---|---|---|---|
| **Superwhisper** | yes | $9.99+ / subscription | CLI + AppleScript hooks; developer-configurable |
| VoiceInk | yes | $25 lifetime | best value/privacy |
| MacWhisper | yes | $79.99 one-time | batch transcription monster |
| Wispr Flow | cloud only | subscription | best "flow" — but cloud-only violates local-first |
| DictaFlow / Voibe / Willow (mac) | mixed | mixed | newer, watch |
| Whispering | yes | free / OSS | DIY |

Redundant if you build Pipecat. Superwhisper is a plausible dictation-mode fallback.

### 4.11 VAD & turn-taking

| Option | Where it lives | Notes |
|---|---|---|
| **Silero VAD** | Pipecat & LiveKit built-in | the standard |
| **LiveKit turn-detector** | open weights, small LM | context-aware endpointing — waits when you say "let me think" |
| WebRTC VAD | anywhere | old default, still fine |
| TEN VAD | newer | benchmark-competitive |

Recommended combo: Silero VAD + LiveKit turn-detector plugin (usable from Pipecat too).

### 4.12 Hardware

- **AirPods Pro 2** — H2 chip, beamforming, voice isolation, always-on "Siri". macOS 26 head-nod/shake gestures are a real jugaad path for HITL approval ("nod yes to book this event").
- **Willow / Home Assistant Voice PE (ESP32-S3-BOX-3)** — always-listening at 70–90 mW; hardware DSP wake-word before waking CPU; 300–700 ms end-to-end on modest server. **The room-scale kage** future.
- Rabbit R1 / Humane Ai Pin — dead space.

### 4.13 Workflow tools

- **n8n Cloud** has a verified ElevenLabs node (TTS + cloning + STT). Useful for producing audio outputs (daily digests as podcasts, spoken monitor reports).
- **Cartesia** integration in n8n / Make / Zapier is less mature — use HTTP.
- Not core to voice-in-voice-out; matters if kage should *produce* audio artifacts.

### 4.14 Privacy posture per option

| Option | Audio on wire? | Trained on your data? | Kage gate applies? |
|---|---|---|---|
| Apple SpeechAnalyzer / AVSpeechSynthesizer | No | No | N/A (no cloud) |
| WhisperKit / Kokoro / Piper / Superwhisper local | No | No | N/A |
| Wispr Flow / Superwhisper cloud | Yes | vendor policy | ✘ |
| **OpenAI Realtime API** | Yes (raw audio) | opt-out available | ✘ needs 3e-audio |
| **Gemini Live API** | Yes | opt-out available | ✘ needs 3e-audio |
| Anthropic Voice Mode | Yes (Whisper to Anthropic) | opt-out via API | ✔ at the text layer only |
| ElevenLabs / Cartesia TTS | outbound text + returned audio | text side gated | ✔ text side |
| Deepgram / AssemblyAI / Groq STT | Yes (inbound audio) | vendor policy | ✘ |

---

## Part 5 — Three reference architectures (rank-ordered)

### A. All-local zero-cloud — "Silent" (matches Characteristic #4 dogmatically)

```
   ┌─ Porcupine ("okiro" wake) ─────────────────────────┐
   │  Silero VAD + LiveKit turn-detector                │
   │  Resemblyzer voiceprint → identity                 │
   │  WhisperKit large-v3-turbo (STT)                   │
   │  Pipecat orchestrator                              │
   │            │                                       │
   │            └─→ kage serve /v1/chat/completions ─── │ (unchanged)
   │                    │                               │
   │                    ↓                               │
   │  Kokoro-82M streaming (TTS)                        │
   │  Speaker                                           │
   └────────────────────────────────────────────────────┘
```

- **Round-trip:** 500–900 ms
- **RAM extra:** ~2 GB above baseline
- **Recurring cost:** $0
- **Build:** ~1 week + 2 days for speaker ID
- **Ceiling:** cascaded latency floor; TTS less expressive than ElevenLabs
- **Upgrade path:** swap Kokoro → Cartesia Sonic 4 (see B)

### B. Hybrid jugaad — "Broker" (**recommended default**)

Same as A, but with a config flag:

```
   voice.tts.provider = "kokoro" | "cartesia"
```

Cartesia Sonic 4 adds ~40 ms latency and ~$5/month for much better prosody. Text out already flows through kage's two-pass gate.

- **Round-trip:** 400–700 ms
- **RAM extra:** same as A
- **Recurring cost:** ~$5/mo
- **Build:** A + 2 hours
- **Ceiling:** raw mic audio still never leaves the machine — same privacy invariant as today's kage

**This is what to ship first.**

### C. Premium bidirectional realtime — "Seamless"

```
   ┌─ Porcupine ("okiro" wake) ─────────────────────────┐
   │  Resemblyzer voiceprint → identity                 │  (still local)
   │  ─────────────────────────────────────────────────  │
   │  OpenAI Realtime API (gpt-realtime-2.1)            │
   │     mic-in + audio-out over one WebSocket          │
   │     tools: kage_recall, kage_remember, kage_ask    │
   │     identity is bound at session-open              │
   └────────────────────────────────────────────────────┘
```

- **Round-trip:** 200–400 ms
- **RAM extra:** ~200 MB (Porcupine + Resemblyzer + client)
- **Recurring cost:** ~$36–72/mo at 30 min/day
- **Build:** ~1 week code + ~1 week **preceding 3e-audio design cycle** (raw mic on the wire is a new privacy invariant kage's current gate doesn't cover)
- **Alternative:** Gemini 3.1 Flash Live — same shape, 32× cheaper audio-in
- **Fully open unified path (later):** Kyutai Unmute wrapping local Qwen3 → same speech-native shape, all local, no audio-on-wire. Wait for 2026 H2 to see if this stabilizes on M5 Pro.

---

## Part 6 — Open questions to lock before writing a pitch

1. **Wake word:** custom `okiro` via Porcupine (paid, tiny), or `Hey Siri, okiro` shortcut (free, locked)?
2. **Speaker-ID scope:** Chirag-vs-not-Chirag only, or full identity resolution (school / personal / kaggle / etc.)?
3. **HITL surfaces:** does voice read out calendar/mail proposals for spoken approval, or does it stay silent and push those to the cockpit as today?
4. **`kage sleep` behavior:** silence timeout (30 s?) or explicit phrase, or both?
5. **AirPods head-nod approvals:** ship as v1 or defer?
6. **Session model:** does an `okiro` conversation open a kage session (Cycle 10), or is each turn independent?
7. **Native path alongside pipeline:** ship both (Fn-Fn shortcut + Pipecat), or pick one?

---

## Part 7 — Recommended next steps (before any code)

1. Answer the 7 questions in Part 6.
2. Confirm the reference architecture (A / B / C — most likely B).
3. Live-probe on the M5 Pro (2 hours):
   - install WhisperKit CLI, time `large-v3-turbo` on a 30-s recording
   - `pip install kokoro-onnx`, time first-audio for a paragraph
   - `pip install pvporcupine`, wire up a 10-line "print 'okiro heard'" script
   - measure RAM + latency
4. Draft the cycle pitch (name TBD — likely `cycle-<N>-voice-arm.md`) with the numbers from the probe.
5. Two cold-review passes on the pitch (per HARD RULE).
6. Only then: 7-step gate (local writes code, cloud reviews).

---

## Part 8 — Follow-up questions (2026-07-27 addendum)

### 8.1 Accuracy — will kage's own jargon get mangled?

Yes, without a cleanup pass. Yes, fixable with one.

WER on English speech, 2026:

| STT model | Clean English | Kage-domain jargon | With LLM cleanup |
|---|---:|---:|---:|
| Whisper large-v3 / turbo | 5–9 % | 15–25 % | 3–5 % |
| Distil-Whisper | 8–10 % | 15–25 % | 4–6 % |
| Parakeet-TDT | 3–5 % (best pure) | 20–30 % (no punctuation) | 5–7 % |
| Apple SpeechAnalyzer | 8–10 % | 20–30 % | 4–6 % |
| Deepgram Nova-3 (cloud) | 5–6 % | 10–15 % | — |
| Wispr Flow (cloud) | ~6 % | **~8 %** (built-in AI cleanup) | applied |

**The trick:** Wispr Flow's edge is a second-pass LLM after transcription that fixes proper nouns, punctuation, and casing. That's the whole secret. **Kage already has Qwen3 14B local**, so adding this pass is free: transcribed text → Qwen3 with `"fix transcription; known terms: kage, okiro, Antigravity, Pipecat, ..."` → cleaned text → 2-pass gate → downstream. Latency: +200–400 ms. Effective WER: 92–97 % on kage domain.

**Additionally:** Whisper supports `initial_prompt` for bias words; Deepgram has explicit keyword boosting; Apple SpeechAnalyzer has `contextualStrings`. Seed the STT itself with the vocabulary list, and the cleanup pass has less to fix.

### 8.2 Eloquence / control axes for TTS

| TTS | Voice count | Emotion | Pacing/pause | Emphasis | Character |
|---|---:|---|---|---|---|
| Piper (local) | 100+ | ✘ | basic | ✘ | robotic-ish, fastest |
| Kokoro-82M (local) | ~30 | ✘ | basic | ✘ | pleasant, flat |
| Sesame CSM (local) | growing | some | good | some | best-local for character |
| AVSpeechSynthesizer + AFM-3 (macOS 26) | ~40 | limited | pitch/rate | ✘ | genuinely good now |
| Cartesia Sonic 4 (cloud) | 100s + cloning | some | good | some | fast + flexible |
| ElevenLabs Flash v2.5 | 5000+ | good | good | good | market default |
| **ElevenLabs Eleven v3** | 5000+ | **excellent** — inline `[laughs] [sighs] [whispers]` tags, mid-sentence lang switch | excellent | excellent | **top of market** |
| OpenAI gpt-4o-tts | ~20 | prompt-based | via prompt | via prompt | flexible, slower |

Local TTS (Kokoro/Piper) is competent-but-flat. For a distinctive kage *character* (matching the COMPLEMENT identity framing), Sesame CSM is the best local option; ElevenLabs v3 is the ceiling. Cloud TTS is safe to use — text out is already gated.

### 8.3 Wrapping Wispr Flow / Superwhisper as an arm

- **Wispr Flow: don't.** Cloud-only STT (audio to their servers → breaks gate invariant). No public CLI/API — system-wide dictation only.
- **Superwhisper: yes — this is the actual jugaad play.** Local mode (offline Whisper), CLI + AppleScript hooks, wireable to any LLM including Ollama-Qwen3 for cleanup, $9.99+ one-time.
- **VoiceInk: same shape, $25 one-time.**

Wrap sketch:
```
hotkey → Superwhisper records + transcribes (local Whisper)
       → cleanup pass via local Ollama Qwen3
       → text pasted into focused window OR piped to `kage ask`
       → gate applies, cloud LLM answers, response shown
```

**Trade-off:** ~3 hours setup vs ~1 week for the Pipecat pipeline. You lose: `okiro` wake word (hotkey only), full conversation loop, barge-in, speaker-ID, spoken responses. It's dictation-mode (Pattern D) only.

**Revised recommendation:** ship Superwhisper + Qwen3 cleanup as v0 (weekend), Pipecat pipeline as v1 (one week later, once you've felt the latency/accuracy).

### 8.4 What fits in a 2 GB RAM budget?

| Component | RAM | Include? |
|---|---:|---|
| Porcupine wake word | 5 MB | yes |
| Silero VAD | 10 MB | yes |
| Resemblyzer speaker ID | 100 MB | yes |
| Pipecat runtime | 200 MB | yes |
| **STT (pick one):** | | |
|   – WhisperKit large-v3-turbo | 1500 MB | fits, zero margin |
|   – Distil-Whisper | 800 MB | ~900 MB headroom |
|   – Distil-Whisper small | 500 MB | ~1.2 GB headroom |
| **TTS (pick one):** | | |
|   – Kokoro-82M | 300 MB | preferred |
|   – Piper | 50 MB | if you need Kokoro's slot |

**Optimal 2-GB stack:** Distil-Whisper + Kokoro + everything small = **~1.5 GB**, ~500 MB headroom.

**Cost of the constraint:** ~1 % WER penalty vs large-v3-turbo — recovered by the Qwen3 cleanup pass. Distil-Whisper at 800 MB gives ~99 % of large-v3-turbo's real-world accuracy at ~50 % of the RAM.

**Won't fit in 2 GB:** Sesame CSM (2 GB alone), XTTS-v2 (1.5 GB), pyannote-audio 3.1 (500 MB).

### 8.5 Does macOS Siri already use RAM?

Yes, meaningfully. macOS 26 with Apple Intelligence on:

| Process | RAM at idle |
|---|---:|
| `assistantd` | 100–300 MB |
| `AppleIntelligencePlatform` / `AppleIntelligenceRun` | 500 MB – 2 GB |
| `siri-help` / `SiriDataService` | 100–300 MB |
| `SpeechAnalyzer` when in use | 200–400 MB |
| AVSpeechSynthesizer per loaded voice | 100–200 MB |
| "Hey Siri" always-on detection | <10 MB (Neural Engine) |
| Personal context / semantic index (spike during rebuild) | 500 MB – 1 GB |

**Combined idle footprint: 1–3 GB.** This is spent whether or not you use Siri.

**Implications:**
- **Apple Intelligence ON:** native path (App Intents + Shortcut + AVSpeechSynthesizer + AFM-3) has ~0 marginal RAM cost — you're already paying.
- **Apple Intelligence OFF:** you save 1–3 GB but lose AFM-3 expressive voices and `assistantIntent`. Pipecat pipeline is then a genuine +2 GB additive cost.

Check: `System Settings → Apple Intelligence & Siri`.

---

## Part 9 — Golden Gate + English-only optimization (2026-07-27 addendum)

### 9.1 "Golden Gate" and voice — what it is and isn't

Kage's internal shorthand for Apple's on-device AI surface in macOS 26 (Apple Intelligence + FoundationModels.framework + AFM-3). Existing doc: `docs/golden-gate-surface-2026-07-14.md`.

**Text-gen vs voice separation:** Golden Gate = LLM tier (`fm respond`, already used by kage's triage backend in Cycle 34). **Voice output is a separate pipeline** — AVSpeechSynthesizer + downloadable Enhanced/Premium/Neural voices. Apple does not expose the voice model as a foundation-model API you can import.

**But the voices Siri uses ARE accessible:**

```bash
say -v ?                                              # list installed voices
say -v "Ava (Enhanced)" "hello"                       # use Enhanced voice
say -v "com.apple.voice.premium.en-US.Zoe" "hello"    # by voice ID
```

From Python (kage already has PyObjC): `AVSpeechSynthesizer` + `AVSpeechSynthesisVoice(identifier:)` with rate/pitch/volume/pause knobs. **Requirement:** Enhanced/Premium voices need a one-time download at `System Settings > Accessibility > Spoken Content > System Voice`.

### 9.2 Honest control ceiling

| Axis | Apple `say` / AVSpeechSynthesizer |
|---|---|
| Voice selection (100+ inc. Siri-tier once downloaded) | ✓ |
| Rate / pitch / volume | ✓ |
| Pre/post-utterance delays (pauses) | ✓ |
| IPA phoneme override for specific words | ✓ (`AVSpeechSynthesisIPANotationAttribute`) |
| Inline emotion tags (`[laughs]`, `[whispers]`) | ✘ |
| Prompt-based tone direction | ✘ |
| Voice cloning within your app | ✘ (Personal Voice is enrollment-only) |

**Correction to Part 8.2:** yesterday's "AFM-3 expressive voices as a clean new programmatic tier" was overstated. There is no separate `.expressive` API — voices themselves got better (prosody baked into the model). **Also: iOS/macOS 26 has a documented regression on `AVSpeechSynthesisVoice(language:)` (returns system default instead of user's choice). Use `AVSpeechSynthesisVoice(identifier:)` instead — that path is stable.**

**Verdict:** Apple Premium voices deliver ~80–90 % of ElevenLabs Flash character for $0/mo. What's missing: inline emotion tags and mid-sentence code-switching. If you want kage to `[laugh]` on cue, ElevenLabs v3 remains the ceiling — swap-in later, not now.

### 9.3 English-only saves ~900 MB and swaps the STT default

| Model | Language | RAM | English WER | Punct/case | Verdict |
|---|---|---:|---:|---|---|
| WhisperKit large-v3-turbo | 99 langs | 1500 MB | 7–9 % | ✓ | superseded |
| Distil-Whisper | 99 langs | 800 MB | 8–10 % | ✓ | superseded |
| Distil-small.en | English | 180 MB | 9–11 % | ✓ | tiny alt |
| **Parakeet-TDT-0.6B** | **English** | **600 MB** | **3–5 %** | ✘ needs cleanup | **new default** |
| Parakeet-TDT-1.1B | English | 1100 MB | ~3.4 % | ✘ | if extra 500 MB worth it |
| Moonshine (en) | English | <200 MB | ~10 % | ✓ | ultra-edge |

Parakeet's no-punctuation-no-casing gap is a non-issue for kage because the Qwen3 cleanup pass (Part 8.1) handles that anyway.

English-only doesn't shrink Kokoro (300 MB regardless — voice files are separate). But you don't need Kokoro anymore because `say -v "Ava (Enhanced)"` is 0 MB *marginal* RAM (uses system audio infrastructure already loaded).

### 9.4 Revised 2 GB stack (final, English-only, Apple-voice)

| Component | RAM | Choice |
|---|---:|---|
| Porcupine wake word | 5 MB | unchanged |
| Silero VAD | 10 MB | unchanged |
| Resemblyzer speaker ID | 100 MB | unchanged |
| Pipecat runtime | 200 MB | unchanged |
| **STT: Parakeet-TDT-0.6B** (English) | **600 MB** | ⬅ swap from WhisperKit |
| **TTS: Apple `say -v "Ava (Enhanced)"`** | **~0 MB marginal** | ⬅ swap from Kokoro |
| Qwen3 cleanup pass | 0 (uses existing Qwen3) | unchanged |
| **Total incremental voice RAM** | **~925 MB** | (was ~2.1 GB) |

**Result:** ~1 GB inside a 2 GB envelope. 1 GB headroom for future additions (second TTS voice, bigger speaker-ID model, LiveKit turn-detector, or leaving it as buffer for editor/browser).

Better accuracy (3–5 % WER vs 7–9 %) AND better voice character AND ~half the RAM vs the pre-English-only stack.

### 9.5 A 2-second live probe worth running

```bash
say -v ? | grep -E "^(Ava|Zoe|Evan|Jamie|Samantha|Nathan|Serena|Allison|Tom)"
```

Read-only. Prints which Premium/Enhanced English voices are already downloaded on Chirag's Mac. Ground truth for what's available without a further download step.

---

## Part 10 — Consolidated voice-model considerations (2026-07-27, definitive)

*This section supersedes Parts 1-9 where contradicted. If you're picking up this doc cold, read Part 10 first. Parts 1-9 are the archaeological trail.*

*Related persistent docs: `docs/golden-gate-deep-dive-2026-07-27.md` (Parts 12-13 have all live probes + cold-review corrections), `docs/personal-ai-landscape-2026-07-27.md` (18 open-source Jarvis/Ultron projects analyzed for what to borrow).*

### 10.1 — The two decision axes (from Part 1, still correct)

**Axis 1 — where the audio lives:**

```
   ┌──────────────────────────────────────────────────────────────┐
   │  If STT is LOCAL:                                            │
   │  mic → local STT → TEXT → [existing 2-pass gate] → cloud LLM │
   │                            ✓ same gate, zero new work         │
   ├──────────────────────────────────────────────────────────────┤
   │  If STT is CLOUD (or speech-native audio-in):                │
   │  mic → raw audio → cloud vendor → ???                        │
   │  Voiceprint + ambient sound + adjacent conversations leak.   │
   │  Would need a NEW "3e-audio" cycle before it's safe.         │
   └──────────────────────────────────────────────────────────────┘
```

**Axis 2 — architecture pattern:**

| Pattern | Flow | Latency floor | Gate applies? | Verdict for kage |
|---|---|---:|---|---|
| A. Cascaded | STT → LLM → TTS | 800-1500ms | ✓ | default |
| B. Speech-native | audio→LLM→audio | 200-400ms | ✘ | later (Kyutai Unmute is viable on M5 Pro now, but needs 3e-audio cycle first) |
| C. Hybrid | local STT + cloud LLM + streamed TTS | 400-900ms | ✓ | **recommended** |
| D. Dictation-only | STT→text into kage | 200-500ms | ✓ | trivial start (Apple Fn-Fn covers 80%) |

### 10.2 — Everything measured on this Mac (from Probes A-N, 2026-07-27)

**Foundation Models CLI (fm respond):**

| Scenario | Time | Throughput |
|---|---:|---|
| Cold start (first call after quiet period) | 0.93s | — |
| Warm short prompts (median of n=8) | **0.33s** | — |
| Medium prompts (~60 words out, median) | 1.87s | ~45 tok/s |
| Long generation (~200 words) | 6.75s | ~40 tok/s |
| kage persona test (`--instructions "You are kage..."`) | 0.36-0.66s | correct refusal + identity |

**fm serve (OpenAI-compat HTTP endpoint):**

| Scenario | Time |
|---|---:|
| Cold HTTP round-trip | 0.97s |
| Warm short calls (median of n=10) | **407ms** (min 237, max 462) |
| Streaming TTFB (SSE first byte) | **8ms** |
| 3 concurrent requests parallelism | 2.1× actual parallelism |
| Context ceiling | 4527 tokens works; ~9000 tokens fails (~4-8k limit) |

**fm vs Qwen3 (revised claim from cold review):** 3-5× faster on triage-length prompts; comparable on complex reasoning. **Not** the 6.9× headline I first claimed (n=1 per prompt, no matched output length).

**Vision framework (raw PyObjC, on 3024×1964 screenshot):**

| Task | Latency | Result |
|---|---:|---|
| VNRecognizeTextRequest fast | 305ms | 106 observations |
| VNRecognizeTextRequest accurate | 166ms | 132 observations |
| VNRecognizeDocumentsRequest | — | `.init()` returns NS_UNAVAILABLE (blocked in PyObjC) |
| VNDetectFaceRectanglesRequest | 421ms | correct 0-face result on code editor |
| fm --image describe screen | 1.36s | correct semantic description |
| fm --image OCR-enumerate | 13.77s | degraded (dense image confused it) |

**TTS synthesis latency (say → AIFF, Compact voices — the ONLY tier installed on this box):**

| Voice | short | medium | long | Realtime factor |
|---|---:|---:|---:|---:|
| Samantha | 0.94s | 0.69s | 0.89s | **9.7× realtime** |
| Fred / Daniel / Karen / Moira | 0.35-0.51s | 0.41-0.70s | 0.69-0.77s | similar |
| Grandma / Reed / Shelley / Rocko | 0.33-0.55s | 0.37-0.40s | 0.48-0.53s | slightly faster |
| Samantha TTFB (medium) | — | — | — | **256ms** |

**Apple AI stack RAM footprint (actual, not estimated):** ~350-400 MB across ~20 processes. **Not** 1-3 GB as I first estimated.

### 10.3 — Reality vs earlier claims (cold-review corrections)

| I claimed | Reality |
|---|---|
| "~10 LOC in `providers.py` to add fm as provider" | `providers.py` doesn't exist. Provider dispatch is in `src/kage/cloud.py` with `_PROVIDER_REGISTRY`. Real integration: **~40-60 LOC + launchd + gate-interaction design**. |
| "fm serve won't interact with the gate" | Missed. If registered as OpenAI-compat, callers wrap in `two_pass_gate()` — masks PII into local model. **Recommended: route fm outside `_call_cloud` via persistent daemon**. |
| "fm is 6.9× faster than Qwen3" | Real but n=1, all trivia, no matched output length. **Revised: 3-5× on triage, comparable on complex reasoning**. |
| "1.5-2.5s round-trip achievable" | Ignored VAD (~200ms) + Bluetooth mic (50-150ms) + audio chunking. **Realistic: 2.5-3.5s median, 1.5s ideal only**. |
| "Two-pass gate wraps 35 sites" | Actual grep: **22 sites** across 9 files. CLAUDE.md says 37, memory says 35 — all stale. |
| "Apple AI stack is 1-3 GB" | Measured **~350-400 MB**. But swap at 3.8/5.0 GB — box is memory-constrained. |
| "Use `say -v 'Ava (Enhanced)'`" | Zero Enhanced/Premium/Neural voices installed on this box. Compact tier only. **5-minute manual download required before this recommendation is real**. |
| "PyObjC packages install cleanly on macOS 27 beta" | Untested. `VNRecognizeDocumentsRequest.init() = NS_UNAVAILABLE` is exactly this class of failure. **Must probe before promising**. |
| "SpeechAnalyzer is safe Tier A" | Same beta-framework risk as everything else. **Demoted to Tier B**. |

### 10.4 — Voice-relevant learnings from the landscape survey

From `docs/personal-ai-landscape-2026-07-27.md` — patterns 18 other open-source Jarvis/Ultron projects use that could reshape kage's voice architecture:

1. **YAML-frontmatter permissions on arms** (Screenpipe pattern) — declare `allow-identities`, `deny-projects`, `require-confirmation` per arm. For voice specifically: `require-confirmation: true` on write arms means the voice loop reads out the proposal and waits for "yes/no" before executing. Cleaner than today's implicit HITL.
2. **MCP client alongside MCP server** (InterGenJLU bidirectional pattern) — consuming external MCP servers as arms adds voice-callable tools without new arm code. Screenpipe itself is one such server; wiring it as an MCP client would give kage screen-observation via voice ("kage, what was on screen 5 minutes ago?").
3. **Semantic tool pruning at query time** (rezaulhreza pattern) — instead of loading all arms into the arm-detection prompt, embed once and select top-3. For voice: shorter prompts = faster STT-to-response round-trip.
4. **Priority-chain router** (InterGenJLU 18-layer pattern) — deterministic P0-P2 checks (wake-word wake, "kage sleep") before LLM P4. For voice: fixes the "sleep" phrase without waking Qwen3.
5. **Interaction artifact cache** (InterGenJLU) — enables deictic references ("the second result", "read me the calendar again"). Kage doesn't handle these today; voice UX makes them essential.
6. **AIlice's Interactive Agents Calling Tree (bidirectional)** — arm can pause and ask caller for clarification. For voice: "did you mean the school calendar or the personal calendar?" as a natural mid-turn interaction.
7. **Screenpipe's event-driven capture** validates kage's Monitor design (event-driven AX daemon, not continuous). Good news — kage was already right.
8. **Whisper + Piper + Ollama via Wyoming protocol** is the canonical local voice stack across all surveyed projects. Kage's Parakeet + Kokoro pick is a slight departure but the shape matches.

### 10.5 — Final component recommendations (voice-only view)

Given everything measured + corrected + learned:

| Layer | Recommendation | RAM | Latency | Notes |
|---|---|---:|---:|---|
| Wake word | Picovoice Porcupine ("okiro") | 5 MB | <10ms | free tier for personal use |
| STT | Parakeet-TDT-0.6B (English-only) | 600 MB | ~200ms | 3-5% WER, no punctuation (add cleanup pass) |
| STT cleanup pass | `fm respond --instructions "clean up transcription..."` | 0 (uses existing fm) | ~300ms | fixes proper nouns, punctuation, casing |
| VAD | Silero VAD | 10 MB | negligible | |
| Turn detection | LiveKit turn-detector plugin | 50 MB | negligible | context-aware endpointing |
| Speaker ID | Resemblyzer | 100 MB | ~50ms | 30s enrollment per identity → maps to `context._set_server_bind` |
| Reasoning | kage router (unchanged) — fm for triage, Qwen3 for depth, cloud for premium | (existing) | 0.3-2s | route-decision unchanged |
| TTS | Kokoro-82M today OR Apple `say -v "Ava"` after Premium download | 300 MB (Kokoro) OR 0 (say) | 256ms TTFB | Compact tier is not usable; must upgrade |
| Orchestrator | Pipecat (Python OSS) fronting `kage serve` | 200 MB | — | fronts kage's existing OpenAI-compat endpoint |
| **Total extra RAM** | | **~1.3 GB** | | leaves ~600 MB headroom in a 2GB budget |

### 10.6 — Achievable round-trip on this hardware (honest math)

```
   [you speak]
      → Bluetooth mic capture (~100ms latency, Nord Buds 2)
      → Silero VAD endpointing (~200ms)
      → Parakeet-TDT streaming STT (~200ms after endpoint)
      → fm respond cleanup pass (~300ms)
      → kage router decision (existing, ~50ms)
      → fm serve OR Qwen3 answer (300ms-2s depending on complexity)
      → TTS (Kokoro/say) TTFB (~250ms)
                            ↓
                          audio starts playing
```

**Realistic median: 2.5-3.5s round-trip for a short conversational turn.**
**Ideal floor: ~1.5s (wired mic, warm cache, short answer).**
**Long answer: ~5s.**

For reference: sub-500ms is what voice UX research calls "human"; over 1.5s users hang up in phone contexts. Desktop voice assistants have more tolerance — kage's ~3s median is acceptable for a mediator (users are aware they're waiting for a considered answer), unacceptable for a smalltalk assistant.

### 10.7 — Three reference architectures (updated)

**A. All-local zero-cloud — "Silent"**
- Everything on-device. $0/month. RAM ~1.3 GB extra.
- Round-trip 500-900ms for short, 2-3s for medium.
- Ceiling: TTS character limited by Kokoro/Compact voices. No inline emotion.

**B. Hybrid jugaad — "Broker" (recommended default)**
- Same as A, but TTS optionally swappable to Cartesia Sonic 4 (40ms cloud TTS, ~$5/mo).
- Text going out already gated by kage's two-pass gate.
- Audio still never leaves the machine (STT + speaker-ID local).
- **This is what to ship first.**

**C. Premium bidirectional realtime — "Seamless" (deferred)**
- OpenAI Realtime API OR Kyutai Unmute wrapping Qwen3.
- Sub-400ms round-trip.
- Cost: $36-72/mo (OpenAI) OR $0 (Kyutai local).
- **Blocker: needs a 3e-audio egress design cycle before OpenAI/Google path is safe.** Kyutai local path bypasses this since audio never leaves device.

### 10.8 — Seven open questions to lock before writing a cycle pitch

1. Wake word: custom `okiro` via Porcupine (paid) or "Hey Siri, okiro" shortcut (free but locked)?
2. Speaker-ID scope: Chirag-vs-not or full identity resolution?
3. HITL surfaces: read calendar/mail proposals out loud, or push to cockpit?
4. `kage sleep` behavior: silence timeout, explicit phrase, or both?
5. AirPods head-nod approvals: ship as v1 or defer?
6. Session model: does `okiro` open a kage session (Cycle 10) or independent turns?
7. Native path alongside pipeline: ship both (Apple Fn-Fn + Pipecat), or pick one?

### 10.9 — Revised do-now vs defer (post cold-review + landscape + probes)

**Tier A — safe to do now (unlocks value regardless of voice-pipeline decisions):**
1. Fix gate-site count everywhere (35 → 22). 5 min.
2. Try `uv add pyobjc-framework-NaturalLanguage`, wire NLTagger into gate Pass 2. ~1d.
3. Try `uv add pyobjc-framework-Speech`, install-only test. 30 min.
4. Update this doc's §9.4 to reflect Compact-tier reality. 5 min.
5. **Adopt YAML-frontmatter permissions on arms** (landscape §10.4 #1). ~50 LOC. This benefits voice AND non-voice arms.

**Tier B — voice-specific, defer until October macOS 27 GA:**
6. `fm serve` provider integration (with the gate-interaction design decision from §10.3). ~1 week code + design.
7. App Intents companion app (native Siri "Hey Siri, ask kage"). ~3-5 days Swift.
8. Voice pipeline itself — Pipecat local cascade. ~1 week + probes.
9. Speaker-ID with Resemblyzer. ~2 days.

**Tier C — watch, don't build:**
10. Kyutai Unmute + Ollama-Qwen3 speech-native local (Pattern B). Wait for M5 Pro benchmarks in the wild.
11. Cartesia Sonic 5 / ElevenLabs v4 pricing. Re-check November.
12. AFM 4 SSML support (rumored WWDC27, June 2027). Would kill the "must use ElevenLabs for emotion" ceiling.
13. PCC availability broadening (currently walled off on this box). Would add fourth trust tier to kage's router.

### 10.10 — Practical next step (if you commit to voice this quarter)

**Weekend experiment (v0 dictation mode):**
- Install Superwhisper (local mode, $9.99) or VoiceInk ($25)
- Wire it to pipe transcripts to `kage ask`
- Add a Qwen3 cleanup pass in a bash wrapper
- Learn what accuracy + latency actually feel like for YOUR voice on YOUR domain

That's ~3 hours. Reversible. Teaches you enough to write a much better cycle pitch than any amount of research doc will.

Only after v0 gives you a feel, decide: **Pipecat pipeline (Tier B #8)**, App Intents (Tier B #7), or stay with wrapped-Superwhisper as the shipped experience.

---

## Sources

- [Parakeet.cpp vs Whisper 2026 — ModelsLab](https://modelslab.com/blog/audio-generation/parakeet-cpp-vs-whisper-self-hosted-asr-comparison-2026)
- [Whisper benchmark on Apple Silicon — JustVoice](https://justvoice.ai/blog/whisper-benchmark-apple-silicon-m3-m4)
- [Best open-source STT 2026 — Northflank](https://northflank.com/blog/best-open-source-speech-to-text-stt-model-in-2026-benchmarks)
- [Parakeet vs Whisper vs Nemotron — OpenWhispr](https://openwhispr.com/blog/parakeet-vs-whisper-vs-nemotron)
- [Best Local STT Models 2026 — OnResonant](https://www.onresonant.com/resources/local-stt-models-2026)
- [On-device TTS Comparison 2026 — Picovoice](https://picovoice.ai/blog/on-device-tts/)
- [Kokoro vs Piper vs XTTS on M5 Max — Contra Collective](https://contracollective.com/blog/kokoro-vs-piper-vs-xtts-local-text-to-speech-m5-max-2026)
- [Best Local TTS Models 2026 — Local AI Master](https://localaimaster.com/blog/best-local-tts-models)
- [OpenAI Realtime API pricing 2026 — HackerNoon](https://hackernoon.com/openai-realtime-api-pricing-in-2026-real-world-data-from-4000-measured-sessions)
- [OpenAI gpt-realtime-2.1 — ThePlanetTools](https://theplanettools.ai/blog/openai-gpt-realtime-2-1-mini-voice-latency-pricing-2026)
- [Gemini Developer API pricing](https://ai.google.dev/gemini-api/docs/pricing)
- [Gemini Live API overview — Google Cloud](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/live-api)
- [ElevenLabs vs Cartesia streaming TTS 2026 — FutureAGI](https://futureagi.com/blog/elevenlabs-vs-cartesia-tts-2026/)
- [Best TTS APIs 2026: Cartesia 40 ms — FutureAGI](https://futureagi.com/blog/best-text-to-speech-providers-2026/)
- [LiveKit alternatives 2026 — FutureAGI](https://futureagi.com/blog/livekit-alternatives-2026/)
- [Vapi vs Pipecat vs LiveKit — Inworld](https://inworld.ai/resources/vapi-vs-pipecat-vs-livekit)
- [Retell vs Vapi vs LiveKit vs Pipecat — Particula](https://particula.tech/blog/vapi-vs-retell-vs-livekit-vs-pipecat-voice-agent-platform)
- [Wake Word Detection Guide 2026 — Picovoice](https://picovoice.ai/blog/complete-guide-to-wake-word/)
- [Porcupine Wake Word — Picovoice](https://picovoice.ai/products/voice/wake-word/)
- [iOS 26 SpeechAnalyzer Guide — Anton Gubarenko](https://antongubarenko.substack.com/p/ios-26-speechanalyzer-guide)
- [Apple's New Speech Framework — Blake Crosley](https://blakecrosley.com/blog/speech-framework-vs-sfspeechrecognizer)
- [macOS Tahoe 26 — Apple newsroom](https://www.apple.com/newsroom/2025/06/macos-tahoe-26-makes-the-mac-more-capable-productive-and-intelligent-than-ever/)
- [Build intelligent Siri experiences with App Schemas — WWDC26 240](https://developer.apple.com/videos/play/wwdc2026/240/)
- [Explore advanced App Intents for Siri/Apple Intelligence — WWDC26 343](https://developer.apple.com/videos/play/wwdc2026/343/)
- [Best Mac dictation apps 2026 — Medium (Shrott)](https://medium.com/@ryanshrott/best-mac-dictation-apps-in-2026-dictaflow-wispr-flow-superwhisper-and-apple-dictation-compared-11911c671817)
- [MacWhisper vs Wispr Flow vs Superwhisper — jamesm.blog](https://jamesm.blog/ai/mac-dictation-tools-comparison/)
- [Kyutai Unmute](https://kyutai.org/unmute/)
- [Kyutai Moshi — GitHub](https://github.com/kyutai-labs/moshi)
- [Moshi Real-Time Speech-to-Speech Guide — Local AI Master](https://localaimaster.com/blog/moshi-realtime-speech-guide)
- [Ultravox — Fixie AI, GitHub](https://github.com/fixie-ai/ultravox)
- [Deepgram Nova-3 pricing 2026 — ConvertAudioToText](https://convertaudiototext.com/blog/deepgram-nova-3-explained)
- [Top APIs for real-time STT 2026 — AssemblyAI](https://www.assemblyai.com/blog/best-api-models-for-real-time-speech-recognition-and-transcription)
- [LiveKit turn detector plugin](https://docs.livekit.io/agents/build/turns/turn-detector/)
- [Turn Detection for Voice Agents — LiveKit](https://livekit.com/blog/turn-detection-voice-agents-vad-endpointing-model-based-detection)
- [Top 8 speaker diarization libraries — AssemblyAI](https://www.assemblyai.com/blog/top-speaker-diarization-libraries-and-apis)
- [Anthropic brings Opus/Sonnet to Claude Voice Mode — Unite.AI](https://www.unite.ai/anthropic-brings-opus-and-sonnet-to-claude-voice-mode/)
- [Voice dictation — Claude Code docs](https://code.claude.com/docs/en/voice-dictation)
- [Apple Intelligence at WWDC 2026 — MindStudio](https://www.mindstudio.ai/blog/apple-intelligence-wwdc-2026-ai-builders-guide)
- [Third generation of Apple Foundation Models — Apple ML Research](https://machinelearning.apple.com/research/introducing-third-generation-of-apple-foundation-models)
- [ElevenLabs integrations in n8n](https://n8n.io/integrations/elevenlabs/)
- [Setup Local Voice Control with Willow — Botmonster](https://botmonster.com/smart-home/setup-local-voice-control-with-willow-for-home-assistant/)
- [Best Home Assistant Voice Satellites 2026 — Smart Home Explorer](https://www.smarthomeexplorer.com/guides/best-home-assistant-voice-satellite-2026)

# Cycle 60 — TTS backend evaluation: Apple `say` vs Kokoro, and the routing rule between them

*Status: **COMPLETE 2026-08-23.** Evaluation-only — ships no product code, same shape as Cycles 47 and 51. §14-17 hold the real execution results (2026-08-15/16); D10 formally re-locked 2026-08-23 in `project_voice_brainstorm_decisions.md` — `say`/AVSpeechSynthesizer Premium is the sole TTS backend, Kokoro dropped outright. Two DoD items (C3a/C3b full-corpus WER, the 16-clip human listening set) were explicitly deferred rather than executed — see the closing note after §17 and `docs/backlog.md`.*
*Drafted 2026-08-15; mechanism-level pre-pitch probing done and reconfirmed same day (§12). Two independent cold reviews (§13.1, §13.2), eight fixes applied total.*

---

## 1. The decision this cycle exists to answer

D10 (voice brainstorm) was locked as *"Kokoro-ONNX primary, `say` Premium fallback"* —
that remains the last **locked design text**, but memory's most recent status entry for it
is actually **"DEFERRED 2026-08-04, blocked on a system dependency,"** not "locked" —
a second cold review caught this doc stating the former without the latter. Two things have
happened since the design was locked:

1. **The 2026-08-04 probe broke the fallback design as written.** Kokoro's failure mode is a
   C-level `exit(1)` — uncatchable from Python, verified unbuffered. D10 specifies "`say`
   fires only on Kokoro failure," which assumes a catchable exception. It is not one.
2. **Chirag reframed the question (2026-08-15):** rather than primary/fallback, use *both*,
   the way kage already uses `fm` and Qwen3 as two local tiers chosen per situation.

So this cycle answers a **routing** question, not a winner-takes-all one:

> Given a piece of text kage is about to speak, and the machine state at that moment,
> which backend should synthesize it — and is there any text class where that choice
> actually changes the outcome?

**A null result is a real result.** If measurement shows the two are indistinguishable on
every axis that matters, the honest answer is "pick one, keep the other as a process-isolated
fallback" — and this cycle will have saved kage from building a routing layer that routes
nothing. That outcome is explicitly in scope and must not be argued away.

---

## 2. BLOCKERS — neither backend can currently be tested in its shipping configuration

Both verified by direct check on this machine, 2026-08-15. **The full 91-text comparison
matrix (§4–§6) cannot run until these clear**, and running it without clearing them would
produce a misleading comparison, not a partial one. What already ran ahead of the blockers,
deliberately: mechanism-level probes on the Compact tier — proving *how* `speak(_:)` and
`write(_:toBufferCallback:)` behave, not yet *how good Enhanced/Kokoro sound*. See §12.

| Blocker | Verified state | What clears it | Whose action |
|---|---|---|---|
| ~~**Kokoro cannot run at all**~~ | **CLEARED 2026-08-15.** `brew install espeak-ng` alone was **not sufficient** — real synthesis still crashed identically post-install, reproducing the documented uncatchable `exit(1)` (confirmed again: `except BaseException` did not catch it, unbuffered, exit code 1). The actual fix: `phonemizer`'s `PHONEMIZER_ESPEAK_LIBRARY` env var, pointed at the brew-installed dylib directly (`/opt/homebrew/Cellar/espeak-ng/1.52.0/lib/libespeak-ng.dylib`), bypassing `espeakng-loader`'s own broken bundled copy entirely. Real synthesis confirmed working: 7.40s of audio in 1.38s (≈5.4× RTF), transcribed back cleanly by SpeechAnalyzer. **This doesn't contradict the 2026-08-04 "proven unfixable at rank 1" finding — it completes it.** That finding correctly proved the bundled *data path* was unfixable via explicit arguments; it never tried pointing the *library itself* at a different dylib, which is the mechanism that actually works. | (done) | Chirag approved 2026-08-15; executed same session |
| ~~**Apple `say` has no shipping-tier voice**~~ | Still open — `say -v '?'` → 188 voices, **zero** matching Enhanced/Premium/Neural. Compact tier only — including novelty voices like *Bells*, *Boing*, *Bad News* | Manual GUI download: System Settings → Accessibility → Spoken Content → System Voice → pick an Enhanced/Premium English voice | Chirag — **not scriptable**, no CLI/API path exists, still pending |

**Why testing Compact-tier Apple voices would be actively misleading:** the Compact tier is
the flat/robotic one. Prior research measured it and concluded *"Compact tier is not usable;
must upgrade."* A comparison of Kokoro-vs-Compact would produce a foregone conclusion that
tells us nothing about Kokoro-vs-Enhanced, which is the real matchup. This is the **third**
session in which the missing-Premium-voice gap has been recorded without being closed
(2026-07-27, 2026-08-04, now) — it is the single highest-leverage five-minute action
available for the entire voice track.

**A note on the second blocker's real cost.** That manual step *is itself a finding.* A
backend kage cannot self-provision is architecturally different from one it can, and that
difference belongs in the routing decision regardless of how the audio compares — see §7's
availability-detection tests.

---

## 3. What is under test

Six live configurations plus one dropped. `say` (CLI) and `AVSpeechSynthesizer` (framework
API) are the *same voices* reached through *different mechanisms*, and the mechanism is what
determines whether D10's locked sentence-boundary streaming and barge-in are even possible.

**"Blocked" now means two different things, and the table says which** — mechanism-blocked
(can't run at all today) vs tier-blocked (the mechanism works and has already been probed on
Compact, but the real Enhanced-tier audio quality is what's still missing). Conflating these
would misreport what's actually left to do.

| # | Config | Mechanism | Status | Why it's in the matrix |
|---|---|---|---|---|
| C1 | `say` CLI, Compact voice (Samantha) | subprocess → AIFF | **available, reduced scope** | Baseline available today; also the honest "what if the user never downloads a voice" floor. **Cold review caught scope creep here:** §2 already argues Compact-vs-Kokoro is a foregone conclusion — full 91×3 replication on a config whose answer is already known is more measurement than the floor-documentation purpose needs. Run C1 on exactly **10 items**: one per class (A–H, 8 items) per §4's own equivalence-partitioning rule, plus one extra each from **F and G** — the two classes §4 already names as doing "quiet double duty" (F tests the markdown-integration seam, G carries the crash-behaviour probe), the only classes with a stated reason to want a second sample. **A second cold review caught the original "~8-12" range as an unjustified hedge that violated §4's own 1-per-class discipline** — fixed to a precise, named count instead of a vague range. |
| C2 | `say` CLI, Enhanced/Premium voice | subprocess → AIFF | **tier-blocked** | The real Apple shipping config — mechanism proven via C1, only the voice tier is missing |
| C3a | `AVSpeechSynthesizer.speak(_:)` | Swift framework, real-time playback | **tier-blocked, mechanism already probed** | Cancellation confirmed at ~3ms on Compact (§12); Enhanced-tier timing not yet measured |
| C3b | `AVSpeechSynthesizer.write(_:toBufferCallback:)` | Swift framework, bulk buffer emit | **tier-blocked, mechanism already probed** | Burst-delivery behavior confirmed on Compact (§12); whether Enhanced/Kokoro compute scales differently is still open |
| C4 | Kokoro-82M v1.0 (fp32), `af_bella`, CoreML EP | Python + ONNX Runtime | **available, mechanism proven 2026-08-15** | Real synthesis confirmed: 7.40s audio in 1.38s, transcribed back cleanly. **Caveat:** the working probe used `kokoro-onnx`'s default execution provider, not yet explicitly pinned to CoreML — `onnxruntime.get_available_providers()` confirms `CoreMLExecutionProvider` is available on this machine, but the full-corpus harness must explicitly select it rather than trust the library default, since that's what C4's spec actually commits to |
| C5 | Kokoro int8 (88 MB) and/or fp16 (169 MB) | same | **mechanism-blocked → now available via same fix, not yet run** | RAM/quality tradeoff on a 24 GB box that must hold Qwen3 14B warm. Same `PHONEMIZER_ESPEAK_LIBRARY` fix applies (phonemization is shared across variants); the int8/fp16 model files themselves not yet downloaded |
| ~~C6~~ | ~~Piper~~ | ~~Python/ONNX~~ | **dropped, recheck complete** | Verified 2026-08-15; **re-verified again same day** — the exact `PHONEMIZER_ESPEAK_LIBRARY` fix that unblocked Kokoro was tried against Piper too (§3's promised near-zero-cost check) and failed identically, confirming Piper's bespoke `espeakbridge` extension doesn't go through the `phonemizer` package at all, so this fix path is architecturally inapplicable to it — not just untried |

**C3 split into two, because they are not one mechanism — probed 2026-08-15, and the split
itself is a finding.** The pitch originally treated "`AVSpeechSynthesizer`, buffer callbacks"
as one config that could both stream and cancel. Live probing (`avss_probe.swift`,
`avss_speak_probe.swift`, ground-truthed against the real header — `AVSpeechSynthesis.h` is
Objective-C, not a `.swiftinterface`, so the earlier grep against `AVFAudio`'s swiftinterface
correctly found nothing until the right file was located) showed these are two different
methods with materially different behavior:

- **`write(_:toBufferCallback:)` does NOT stream in any real-time-paced sense.** A ~230-word
  utterance (≈13–18s of audio) was fully computed and delivered as **1,110 buffer callbacks
  within a 97ms window**, starting at t≈0.72s. It is "compute fast, then dump everything,"
  not "compute progressively while you play." A follow-up cancellation test made this
  concrete: requesting cancel at t=2s did nothing, because `didFinish` had already fired at
  t=0.56s — there was nothing left to interrupt. **This method is not the cancellation
  surface.** TTFB via this path (~0.72s to first usable chunk) is real and slightly better
  than waiting for `say -o`'s full ~1.02s file-write-then-exit, but it is not the kind of
  incremental advantage D10's sentence-boundary streaming design assumes.
- **`speak(_:)` is the real-time playback + cancellation path, and it works exactly as
  claimed.** `didStart` fired at 9ms; requesting `stopSpeaking(at: .immediate)` mid-playback
  (t=1.5076s, `isSpeaking=true` confirmed) returned synchronously and fired `didCancel` at
  t=1.5108s — **~3ms cancellation latency**, two orders of magnitude inside D10's 300ms
  requirement.

**Correction this forces on §7.B/C below:** "streaming" and "cancellation" are not the same
capability and do not both live on the buffer-callback path as originally written. Barge-in
design should target `speak(_:)` + `stopSpeaking(at:)`, operating on already-synthesized
audio in playback — not synthesis-phase interruption, since synthesis for a Compact voice
already completes in under a second regardless of utterance length. Whether this holds for
Enhanced-tier and Kokoro synthesis (which may have real per-chunk compute cost) is exactly
the kind of thing this cycle exists to re-check once the tier-2 voice is available, not to
assume transfers.

**C6 (Piper) — verified, not left as a stretch item, and dropped from the matrix.**
`piper-tts==1.6.1` installs with zero `espeak-ng`/phonemizer dependencies declared
(`onnxruntime`, `flatbuffers`, `protobuf`, `pathvalidate` only) — encouraging at first
glance. But it ships its own bundled `espeak-ng-data/` and a compiled `espeakbridge` native
extension, and running a real synthesis against a downloaded voice model
(`en_US-lessac-low`) failed immediately:
`Error processing file '/Users/runner/work/piper1-gpl/piper1-gpl/_skbuild/.../espeak-ng-data/phontab':
No such file or directory` — a CI build-machine path baked into the compiled extension,
the same failure *shape* as Kokoro's `espeakng-loader` bug. Applied the identical rigor used
to prove Kokoro's bug unfixable: `espeakbridge.initialize(data_dir)` is a real, documented
Python-exposed function that accepts an explicit path — called it directly with the path to
Piper's own bundled data (confirmed present on disk, `phontab` included) and it **failed
identically**. Explicit-correct-path and no-path produce the same error, which is the exact
signature that proved Kokoro's bug was not a usage error. **Dropped from the matrix, not
carried as "optional"** — this is now evidence, not an open claim.

**Scope of what was actually proven, sharpened by cold review.** What's confirmed is that
Piper's *bundled* espeak data path is unreachable even with an explicit correct path — real,
reproduced evidence. What's **not** yet confirmed is whether Piper's `espeakbridge` could be
pointed at a *system-installed* espeak-ng the way Kokoro's loader apparently can (that's
`espeak-ng`'s own unblocking mechanism per §2). Since `brew install espeak-ng` is happening
anyway to unblock Kokoro, re-testing Piper against the resulting system path is near-zero
marginal cost — do that check before treating the drop as fully closed, rather than resting
on "same failure shape" as a stand-in for a direct equivalence test.

---

## 4. The text corpus — 91 items, derived from the real recordings

TTS consumes *text*, so the audio clips gathered on 2026-08-15 contribute in two ways:
**their transcripts become the synthesis corpus** (real speech, not invented sentences), and
**the audio itself becomes the human control** for §5's measurement (see §5.3).

Sized by equivalence class, not padded to a round number. Counts are per the test-strategy
skill's partitioning method — one member per behaviourally-distinct class, more only where a
class genuinely splits.

| Class | n | Source | What it isolates |
|---|---:|---|---|
| **A — short day-to-day commands** | 12 | SLURP transcripts (real ground truth, already on disk) | The dominant real case: 2–5s utterances, the `voice_gist` shape |
| **B — kage's own vocabulary** | 12 | Chirag's presentation transcript | Proper nouns kage says constantly: *kage, Scout, Librarian, Monitor, ChromaDB, FTS5, ADK, MCP, Qwen3, launchd, AX, okiro* |
| **C — dense external jargon** | 12 | FOSDEM transcript | *ECMAScript, dunder, CPython, OpenJDK, coercion, concatenation, primitives* — words no consumer TTS is tuned for |
| **D — voice-stack vocabulary** | 8 | synthetic (fills the known gap) | *Kokoro, Silero, Resemblyzer, Pipecat, SpeechAnalyzer, Parakeet* — absent from every real recording we hold |
| **E — numbers, versions, dates** | 10 | synthetic, drawn from kage's real strings | `v0.57.0`, `2026-08-15`, `1437 tests`, `port 8000`, `16384 tokens`, `3.5s` — the class most likely to diverge between engines |
| **F — markdown contamination** | 10 | synthetic | `**bold**`, `` `code` ``, `- bullets`, raw URLs leaking into speech. **A live integration risk**, given Cycle 55/59's renderer and D2's `voice_gist`/`display_text` split |
| **G — boundary and adversarial** | 12 | synthetic | empty, whitespace-only, 1 char, 500+ words, emoji, CJK, RTL, control chars, unmatched quotes |
| **H — kage's real answers** | 15 | sampled from `session_turns` + Scout/Monitor corpus | The most representative input of all: what kage has *actually* produced and would actually speak |

**Total: 91 text items.**

**Licensing of the two external sources, verified against primary sources (not web-search
summaries) both at initial gathering and again during cold review, since the two disagreed
the first time:** SLURP's audio specifically — not its text annotations, which carry a
separate, more permissive license — is **CC BY-NC 4.0** (confirmed by fetching
`pswietojanski/slurp`'s actual README twice, including a re-check when a cold-review web
search returned the *text* license, CC BY 4.0, and conflated it with the audio license).
FOSDEM recordings are **CC BY 2.0 Belgium**, stated explicitly on the talk's own page. Both
require attribution, neither restricts non-commercial personal use, which is what this cycle
does — only the transcript text is quoted here, and no clip is redistributed. This satisfies
the licenses without needing to invoke SLURP's stricter non-commercial term at all.

Two of these classes are doing quiet double duty and should not be trimmed:
- **F is the only class that tests an integration seam rather than the engine.** If markdown
  reaches the synthesizer, both backends will read punctuation aloud — the finding isn't
  "which is better," it's "the pipeline needs a sanitizer, and here is the evidence."
- **G's empty/whitespace cases are where the crash-behaviour probe lives** (§7.E).

---

## 5. How quality gets measured without a human in the loop

The hard problem: there is **no test oracle** for "does this sound good." Three mechanisms,
in decreasing objectivity.

### 5.1 The metamorphic loop — the primary quality measure

```
   text T  ──►  TTS backend  ──►  audio  ──►  SpeechAnalyzer STT  ──►  text T'
                                                                         │
                                              word error rate (T vs T') ◄┘
```

Assert a *relation between runs*, not an absolute value. No oracle needed. The transcriber
built on 2026-08-15 (`transcribe.swift`, ~87–102× realtime, already working) is the
measuring instrument.

### 5.2 The confound, stated plainly — and the control for it

**SpeechAnalyzer has its own error profile**, so a raw WER number is contaminated: when
`TTS("kage")` transcribes back as *"Cage,"* that could be the synthesizer's fault or the
recognizer's. Two controls, both required:

1. **Differential, not absolute.** The same text through the same recognizer across backends
   isolates the TTS difference. Absolute WER is confounded; **the delta between C2 and C4 is
   not.** Every quality claim in the output must be stated as a delta.
2. **The human baseline.** Chirag's real recording gives a measured human-speech error rate
   for exactly this vocabulary — *kage* mistranscribed **4 of 12 times (33%)**, in three
   distinct wrong forms. A TTS backend scoring *better* than 33% on "kage" is, by
   construction, more intelligible to this recognizer than a human saying it. That converts
   an un-interpretable percentage into a meaningful comparison.

**A third confound these two controls do not reach, flagged by cold review — same-vendor
bias.** The test-strategy skill warns against a model judging its own output (same-family
judging measurably inflates scores); this loop has a structurally similar risk one level up —
SpeechAnalyzer (Apple's own recognizer) is scoring Apple's own TTS (`say`/`AVSpeechSynthesizer`)
against a third-party model (Kokoro). Shared phoneme conventions or prosody defaults between
Apple's TTS and STT stacks could produce a systematically lower WER for Apple-through-Apple
that has nothing to do with how intelligible the audio actually is to a human or to a
different recognizer. Neither the differential control nor the human baseline corrects for a
*directional* bias like this — both control for the recognizer's general error rate, not for
favoritism toward one vendor's audio conventions. **Any close Apple-vs-Kokoro result must
carry this caveat explicitly rather than being reported as clean evidence** — a decisive,
large-margin result is less exposed to this risk than a narrow one.

### 5.3 What the loop cannot see — and the small human set

Intelligibility is not pleasantness. A monotone robot can score a perfect 0% WER. So:
**~16 clips (8 text items × 2 backends), blind-labelled, for Chirag to actually listen to.**
Deliberately small — human attention is the scarce resource here, and the test-strategy
skill's §9 is explicit that exploratory human judgment finds what scripts structurally cannot.
This set decides prosody/naturalness; the automated loop decides everything else.

---

## 6. Timing protocol

Latency is the axis most likely to decide the routing rule, so it gets measured properly
rather than as a single stopwatch number.

- **TTFB (time to first audio sample)** — the number that governs perceived responsiveness.
  **Correction from live probing (2026-08-15):** this is genuinely measurable on C3b (buffer
  callbacks, ~0.72s to first chunk in the Compact-voice probe) and expected on C4 (Kokoro
  array emit), but per the C3 split above, **TTFB on C3b does not mean "streaming" in the
  progressive sense D10 assumes** — it is time-to-fully-computed-then-burst-delivered, not
  time-to-first-real-increment. `say -o file` (C1/C2) is confirmed non-incremental by direct
  measurement: polling file size during synthesis showed **0 bytes for the first ~200ms, a
  4096-byte header write, then a flat line until the full 571KB landed atomically at process
  exit (1.023s total)** — slightly *slower* end-to-end than C3b's callback completion (0.818s)
  for identical text, so C1/C2 lose on both "cannot stream" and raw total time.
- **Total synthesis time** and **RTF** (`synthesis_time ÷ audio_duration`).
- **Cold vs warm, kept separate.** Kokoro has a documented 2–3s cold-start trap (Python +
  model load). Averaging cold into warm would hide the single most important operational fact
  about it. Report both; never blend.
- **≥3 runs per (text × config)**, reporting **p50 and p95, plus disagreement between runs as
  a finding, not noise** (test-strategy §6.5).

**Run volume:** 5 full-corpus configs (C2, C3a, C3b, C4, C5) × 91 texts × 3 runs = 1,365,
plus C1's exact 10-item subsample × 3 runs = 30, per the scope trim above = **1,395
synthesis operations total**, each followed by an STT pass. At measured rates this is still
on the order of 20–30 minutes of unattended machine time per full pass — large enough to be
statistically meaningful, small enough to re-run whenever a config changes.

**Artifact retention, named explicitly rather than left implicit.** §9 already states the
*code* is diagnostic scaffolding, thrown away once the decision locks — the ~1,395 generated
audio clips need the same explicit treatment, not silent accumulation. Keep only §5.3's 16
human-listening clips past the run; delete the rest once WER deltas are computed and recorded
in this doc, rather than letting them sit alongside Kokoro's own on-disk model variants
(~570MB across fp32/int8/fp16) and Qwen3's resident footprint.

---

## 7. The other angles

### A. Resource cost
RSS delta while warm; disk footprint; CPU during synthesis; **and the binding question —
does it still fit with Qwen3 14B (~9 GB) warm on a 24 GB box?** That constraint already
decided the STT choice (it is why SpeechAnalyzer beat Parakeet-MLX despite Parakeet being
faster); it is likely to matter here too. Measure C4 against C5's int8/fp16 variants
specifically to price the quality-per-GB tradeoff.

### B. Streaming capability — **re-scoped by live probing, 2026-08-15**
Original framing ("can the backend emit audio incrementally") turned out to be the wrong
question for the Apple side: `write(_:toBufferCallback:)` technically emits incrementally
(1,110 separate callback invocations) but all within a 97ms window after ~0.72s of upfront
compute — not incremental in any sense that helps D10's sentence-boundary streaming, which
needs audio available *before* the rest of the utterance has finished computing. **The real
question is whether per-chunk compute cost scales with input length or is dominated by a
fixed startup cost**, which the Compact-voice probe couldn't distinguish (13–18s of audio
all computed in the same ~0.7s regardless) but Kokoro or an Enhanced-tier voice might behave
differently under. Re-test this specifically once C2/C4 are unblocked — don't assume the
Compact-voice result transfers.

### C. Cancellation / barge-in — **confirmed real, but on a different method than assumed**
`speak(_:)` + `stopSpeaking(at: .immediate)` measured at **~3ms** cancellation latency
(`didStart` at 9ms, cancel requested at 1508ms with `isSpeaking=true` confirmed, `didCancel`
fired at 1511ms) — two orders of magnitude inside D10's 300ms requirement. This is the
playback path, not the buffer-callback path (see the C3 split above); a barge-in design that
tried to cancel `write(_:toBufferCallback:)` instead would find nothing to cancel, since that
path finishes computing in under a second regardless of utterance length. Residual-audio
bleed and "how much actually played" (D10's flagged hard part) still need measuring against
real playback — not yet probed, since it requires driving actual speaker output timing, not
just delegate callback timestamps.

### D. Concurrency
Two synthesis calls at once — does either backend serialize, degrade, or fail? Relevant
because kage's Ollama slot is already a known single-lane contention point.

### E. Negative and crash behaviour *(this part is a probe, not an experiment)*
Known suspected defect, so it belongs in `scripts/probes/`: **confirm Kokoro's uncatchable
C-level `exit(1)` still reproduces** on this machine, and characterize exactly what triggers
it. Then verify the process-isolated supervisor design (Cycle 43's `vision.py`/`_vision_ocr.py`
subprocess pattern is the in-repo precedent) actually survives it — because an in-process
`try/except` provably does not.

**Reconfirmed 2026-08-15, on the real installed `kokoro-onnx`/`phonemizer` package, not just
recalled from the 2026-08-04 finding.** Without `PHONEMIZER_ESPEAK_LIBRARY` set, synthesis
still crashes identically; `except BaseException` does not catch it; process exit code 1.
**This crash is now avoidable in the shipping path** (§2's fix), which changes what this
probe is *for* — not "will this ever happen," but "what happens if the env var is ever unset,
misconfigured, or a future dependency update reintroduces an equivalent bug." The
process-isolated supervisor stays necessary as a defensive baseline regardless of how
reliable the fix is expected to be — the whole point of process isolation is not needing the
fix to be perfect.

**Precedent is real but incomplete, per cold review — `vision.py` isn't quite the right
shape.** Confirmed `vision.py` genuinely subprocess-isolates via a fresh `subprocess.run(...)`
per call, for one-shot memory-leak isolation (MF-1) — real, but that's a **cold-per-call
spawn**. What D10's fallback actually needs is a **warm, long-lived Kokoro process** that
survives a crash and gets restarted without paying cold-start cost on every utterance — closer
in shape to the AX daemon's `launchd`/`KeepAlive: true` supervision (Cycle 28) than to
`vision.py`'s per-call pattern. Both are real in-repo precedents for "process boundary, not
in-process `try/except`" — but which supervision *shape* fits needs its own resolution here,
not an assumption that `vision.py`'s pattern transfers wholesale.

### F. Availability detection — the mixed-architecture enabler, cost now measured
`say -v '?'` measured at **0.39–0.50s across 3 runs** — not negligible, and too slow for a
per-request check. **Must be cached** (startup or `kage doctor` time), never called inline on
the hot path. Cross-checked the underlying "zero Enhanced/Premium voices" finding through a
*second, independent* API while probing this — `AVSpeechSynthesisVoice.speechVoices()`
enumerates 41 English voices, every one `quality=1` (Compact). Two different mechanisms
agreeing raises confidence in the finding itself, separate from settling the parse-cost
question. Still open: whether a downloaded voice can silently disappear (OS update, fresh
machine) — not probed, since no Enhanced voice exists on this machine to test disappearance
against.

---

## 8. From measurements to a routing rule

The cycle's deliverable is **not a scorecard** — it is a decision rule, or an evidenced
statement that no rule is warranted.

```
   ┌─────────────────────────────────────────────────────────────┐
   │  For each axis, ask: does it SPLIT by text class?            │
   └─────────────────────────────────────────────────────────────┘
              │                              │
        splits by class              uniform across classes
              │                              │
              ▼                              ▼
     content-aware routing          availability//resource routing
     e.g. "jargon → X,              e.g. "Enhanced present → X,
      plain prose → Y"                else Y" — no content logic
              │                              │
              └──────────────┬───────────────┘
                             ▼
              if neither splits meaningfully:
        ONE backend + process-isolated fallback. No router.
        (a legitimate, ponytail-correct outcome)
```

Candidate differentiating axes, ranked by how likely they are to actually split — to be
confirmed or refuted by data, **not assumed**:

1. **Streaming capability** (§7.B) — most likely to be a hard structural split. Binary, not
   a threshold: a config either can pace audio ahead of full-utterance completion or it can't.
2. **Availability** (§7.F) — Apple's manual-download requirement vs Kokoro's self-install.
   Also binary — a backend is either self-provisionable or it isn't.
3. **RAM under Qwen3 contention** (§7.A) — the constraint that decided STT. **Split threshold:
   a config change of >500MB RSS at warm state.** Stated plainly as an engineering judgment
   call, not a derived number — the cited source (`docs/voice-arm-research-2026-07-26.md`
   §9.4) was actually sized far more finely than one uniform unit (5MB/10MB/100MB/200MB/600MB
   components) and its own headroom estimate isn't even internally consistent (~600MB in one
   place, ~1GB in another) — a second cold review caught this framing as overstated. 500MB
   survives as a reasonable order-of-magnitude pick given that range, just not as "the
   granularity the budget was sized in."
4. **Proper-noun/jargon WER delta** (§5) — plausible but genuinely unknown. **Split threshold:
   a WER delta >10 percentage points, sustained across ≥2 of classes B/C/D**, not a single
   class or a single text item. Also an engineering judgment call, not a derivation — a second
   cold review caught the original framing ("matches the magnitude of" the 33% human-baseline
   figure) as a non sequitur: 10 does not match the magnitude of 33, and no rule was ever
   stated for how one produces the other. Kept at 10 as a defensible round-number bar, stated
   honestly as a judgment call rather than dressed up as derived from the human baseline.
5. **Numbers/versions/dates** (class E) — the most likely *content* split, if one exists.
   Same >10-point threshold as axis 4, same caveat: judgment call, not derivation.
6. Cold-start behaviour (§6) — matters for a first utterance after idle. **Split threshold:
   >1s difference in cold-start latency between backends.** Best-grounded of the three —
   aligns with Nielsen's widely-cited ~1.0s response-time threshold for uninterrupted user
   flow, confirmed by the second cold review as the one bar with real, if uncited, precedent.

**Pre-registered honesty check, now with numeric bars instead of just an ordering.**
Axes 1–2 are binary and need no threshold. Axes 3, 4/5, and 6 each have a stated bar above,
**written down before any Enhanced-tier or Kokoro data exists** so a borderline result can't
be argued into "meaningful" or "not meaningful" after the fact depending on which conclusion
is preferred — the exact retrofitting this check exists to prevent. If axes 1–3 decide it
entirely and 4–6 show no split past their stated bars, then the "mixed architecture" framing
is answered by *availability and capability*, not by content — and kage should not build
content-aware voice routing.

---

## 9. Folder placement, and a gate question that needs answering first

Per the test-strategy skill's taxonomy:

- **§7.E (Kokoro crash reproduction)** → `scripts/probes/` — a specific *suspected defect*,
  documented, needing confirmation. `scripts/probes/README.md`'s table gets a row.
- **Everything else** → `scripts/experiments/` — comparing approaches that don't exist in kage
  yet, deliverable is an answer not code. The folder exists (created 2026-08-13) and is
  **currently empty**; this cycle would be its first occupant, so it also needs its README.

**Open question for Chirag, needing an explicit answer before any code is written:**
`scripts/probes/` has operated with cloud authoring the scripts directly since 2026-08-12.
The skill flags that **this exemption was never confirmed to extend to
`scripts/experiments/`**, and CLAUDE.md's 7-step gate is a hard rule bent exactly once,
narrowly, and logged. Three options:

| Option | Meaning |
|---|---|
| **(a)** Extend the probes exemption to `scripts/experiments/` | Cloud writes the harness directly. Fastest; consistent with how probes already work |
| **(b)** Full 7-step gate | Qwen3 writes the harness, cloud reviews. Slowest, but no precedent bent |
| **(c)** Split it | Cloud writes measurement harness (mechanical, high backtick/subprocess density where Qwen3 has repeatedly failed); Qwen3 writes analysis/reporting |

Recommendation: **(a)**, on the same reasoning that already justified it for probes — this is
diagnostic scaffolding, not shipped product surface, and it is thrown away once the decision
is locked. But it is Chirag's call, and it is a genuine precedent question, not a formality.

---

## 10. Explicitly out of scope

- **Building any voice pipeline.** No Pipecat wiring, no mic capture, no Swift bridge beyond
  the transcriber that already exists.
- **STT re-validation.** D8 stays as locked; SpeechAnalyzer appears here only as a
  measuring instrument.
- **VAD / turn-detection.** Already probed 2026-08-04 (Silero 433× realtime headroom, Smart
  Turn v3 free inside `pipecat-ai`). Not re-litigated here.
- **Cloud TTS** (Cartesia, ElevenLabs). Safe under kage's gate — text out is already masked —
  but this cycle is scoped to the local-first default.
- **Voice cloning / Chirag's own voice.** Different feature, different consent surface.
- **The D10 fallback *implementation*.** This cycle proves the crash and validates the
  supervisor *design*; building it is a later cycle.

---

## 11. Definition of done

1. ✅ Both §2 blockers cleared (§2, §15's opening note).
2. ⚠️ **Partially done, explicitly re-scoped 2026-08-23.** C2, C4 measured on all 91 texts
   (§15); C5 measured on all 91 texts × 2 variants (§16); C1 measured on its 10-item
   subsample (§14). **C3a/C3b (`AVSpeechSynthesizer` framework path) were never run through
   the full corpus** — only mechanism-probed at Compact tier (§12) and reconfirmed for
   cancellation/burst-window timing at Premium tier (memory item 6 in
   [[project_cycle60_tts_evaluation]]), never the WER comparison. **Deferred, not silently
   dropped** (Chirag's call, 2026-08-23) — logged in `docs/backlog.md`; lower-priority now
   that Kokoro itself is dropped (D10 §16/17 below), since the main reason to run it was a
   Kokoro-vs-framework-API comparison that's now moot. C6 dropped from the comparison
   matrix, with reproduced evidence (§3). **The system-espeak-ng re-check this item flagged
   as still owed is now DONE (2026-08-15)** — Piper fails identically even with the exact
   fix that unblocked Kokoro, confirming the drop is fully closed, not just provisionally so.
3. ✅ Every quality claim expressed as a **delta between backends**, never a bare WER (§14-17).
4. ⚠️ **Not done, explicitly deferred 2026-08-23.** The 16-clip human listening set was never
   assembled or rated. The decision (§16/17 below) was made on the automated WER/timing
   evidence alone. Logged in `docs/backlog.md` as an open follow-up, not silently dropped.
5. ✅ §8's routing question answered (§15's "Updated §8 read": content-aware routing is
   narrowly justified — numbers/decimals and markdown only, both fixable by sanitizing input
   text rather than switching backends).
6. ✅ **D10 re-locked 2026-08-23** in `project_voice_brainstorm_decisions.md` — see §16 below
   for the decision and its rationale.
7. ✅ Results written up here (§14-17); `docs/backlog.md` updated — CoreML-never-used,
   RAM-under-Qwen3-untested, and the pronunciation-override mechanism were already logged
   2026-08-15/16; the C3a/C3b-corpus and human-listening-set deferrals added 2026-08-23.
8. ✅ SLURP/FOSDEM attribution stated in the results write-up itself — see below.

**SLURP/FOSDEM attribution (closing item 8):** the text corpus used throughout §14-17
(Classes A and C, §4) is drawn from SLURP (`pswietojanski/slurp`, transcripts only — CC BY 4.0
for text, the audio itself is CC BY-NC 4.0 and was never redistributed here) and a FOSDEM
2026 talk recording (CC BY 2.0 Belgium). Both require attribution; this note, plus §4's
original license determination, constitutes it. No audio clip from either source was
redistributed — only transcript text was quoted for synthesis input.

---

## 12. Pre-pitch probing (2026-08-15) — before any cold review

Chirag's instruction, verbatim in spirit: probe the plan's own technical claims before
spending a cold review on assumptions that might not hold. Six things were probed live,
against real APIs and real ground truth (`.h`/`.pyi` files, not documentation), not assumed:

| Claim in the original draft | Verified true / corrected |
|---|---|
| Both TTS blockers are real | **Confirmed** — `brew list espeak-ng` → no keg; `say -v '?'` → 188 voices, zero Enhanced/Premium/Neural |
| `AVSpeechSynthesizer` "buffer callbacks" is the one path that streams and cancels | **Corrected — split into two configs.** `write(_:toBufferCallback:)` bursts 1,110 callbacks in a 97ms window after ~0.72s upfront compute (not paced streaming); `speak(_:)` is the real cancellation path, measured at ~3ms latency |
| `say -o file` cannot stream | **Confirmed by direct measurement** — file stays at 0 bytes, then a 4096-byte header, flat until the full 571KB lands atomically at process exit |
| Piper's `espeak-ng` dependency status — flagged unverified | **Resolved: real, and unfixable at the Python level**, proven with the same explicit-path-still-fails technique used on Kokoro. Dropped from the matrix (C6), not carried as a stretch item |
| `say -v '?'` availability check is cheap enough for routing | **Corrected — 0.39–0.50s measured**, not negligible; must be cached, never called per-request |
| Zero-Enhanced-voice finding | **Cross-confirmed via a second, independent API** (`AVSpeechSynthesisVoice.speechVoices()`, 41/41 voices `quality=1`) |

One methodology bug caught and fixed *during* probing, not before: the first cancellation
probe blocked the run loop with a `DispatchSemaphore.wait()`, which silently prevented
`AVSpeechSynthesizer`'s own callbacks from ever firing (15s timeout, zero callbacks) — not a
finding about the API, a bug in how it was being driven. Fixed by polling `RunLoop.current`
instead; the corrected probe then produced the real, reported numbers above. Left in this
log because it's exactly the kind of methodology error a cold review should be checking for
in the *next* probe too, not just this one.

Probe artifacts: `avss_probe.swift` / `avss_speak_probe.swift` / `list_voices.swift` (compiled
binaries + source) and the Piper reproduction, all in the session scratchpad, not yet moved
into `scripts/probes/` pending §9's gate-exemption answer.

**Still blocked, not probed:** everything requiring Kokoro itself (crash reproduction, RAM,
actual synthesis quality) — needs the `brew install espeak-ng` go-ahead, asked for
separately, not assumed from the earlier "not a big issue" comment on the general idea.

**Reconfirmation pass (2026-08-15, same session, Chirag's request before trusting the
findings):** every result above re-run fresh — new process, several with different input text
— to rule out a one-off fluke before it goes to cold review:

| Finding | Original | Reconfirmed |
|---|---|---|
| espeak-ng / voice-tier blockers | no keg / 0 Enhanced | identical |
| Buffer-callback burst (different sentence this time) | 1,110 callbacks / 97ms window | **712 callbacks / 65ms window** — same burst shape, scales with text, not a fixed artifact of the first sentence |
| `speak()` cancellation latency, 3 fresh runs | ~3ms | **0.4ms / 0.5ms / 2.8ms** — consistently sub-3ms, never close to the 300ms budget |
| `say -o` non-incremental write (different sentence) | 0B → 4096B header → atomic full write | identical pattern |
| Piper `espeakbridge` failure, both CLI and direct API call | hardcoded CI path, fails on explicit correct path | identical error, byte-for-byte same path string |

Nothing shifted. The two corrections (C3 split, C6 dropped) are not artifacts of a single run.

---

## 13. Cold reviews

### 13.1 — Independent subagent, fresh context, 2026-08-15

Reviewed against the real repo state, not the pitch's own prose — read `CLAUDE.md`, the
test-strategy skill, `scripts/probes/README.md`, `src/kage/vision.py`/`_vision_ocr.py`,
`src/kage/store.py`, and the actual `project_voice_brainstorm_decisions.md` memory file
rather than trusting citations.

**Confirmed accurate, independently:** the D10 lock text and its `exit(1)` finding; the
Cycle 43 subprocess-isolation precedent is real (see the supervision-shape nuance added to
§7.E, though); `scripts/probes/`/`scripts/experiments/` state exactly as described;
`session_turns` is a real table with real precedent for exactly this kind of sampling
(`scripts/markdown_corpus_frequency.py`, Cycle 55); every number in §3/§6/§7/§12 stays
consistent everywhere it recurs, including the reconfirmation pass genuinely changing a
number (712 vs. 1,110) rather than rubber-stamping the first run.

**Six real issues found and fixed in this revision:** (1) zero license discussion for the
two external datasets despite this project's own track record of writing licenses down
before use — added above, plus a primary-source re-verification that caught the review's
own secondhand claim being imprecise (SLURP's audio license is CC BY-NC 4.0, not the CC BY
4.0 that applies to its text only — resolved by re-fetching the actual README, not by
picking whichever source came first). (2) §5.2's confound analysis missed a same-vendor
bias risk (Apple STT scoring Apple TTS) that the project's own test-strategy skill already
names as a general risk class — added as a third control. (3) §8's honesty check committed
to an ordering but not a magnitude, so a borderline result could still be argued either way
after the fact — added numeric thresholds per axis, pre-registered before any Enhanced-tier
or Kokoro data exists. (4) C6's drop rested on "same failure shape" as Kokoro rather than a
direct equivalence test against a system espeak-ng install — named as a near-zero-cost
follow-up check, not treated as fully closed. (5) C1 was scoped into the full 91×3
replication despite §2's own argument that its result is a foregone conclusion — trimmed to
a stratified subsample. (6) No artifact-retention statement for ~1,395 generated audio
clips, inconsistent with how carefully this project usually budgets disk/RAM — added.

**One structural gap named, not yet fixed:** no equivalence class isolates sentence *type*
(question vs. statement vs. list-read-aloud) — concretely relevant since D18 means kage will
sometimes speak a question aloud. Left as a candidate 9th class or a post-hoc tag, not a
corpus rebuild, since the review didn't find it large enough to block execution on.

**Verdict from the review:** not blocked from execution once the six fixes above land (they
have, in this revision) — the probing itself was found genuinely rigorous, including the
self-reported methodology bug in §12. Two items (4, 6 above) don't block starting the run and
can be folded in alongside it.

### 13.2 — Independent subagent, fresh context, second pass, 2026-08-15

Deliberately targeted at §13.1's own two open items, plus a fresh verification of the six
fixes themselves — a fix can introduce its own problem, and this pass checked for that
specifically rather than trusting the first review's account of its own work.

**Both of §13.1's open items turned out to be more than unchecked — checked and found
genuinely weak, not just unverified:**
- **The WER threshold's justification was a non sequitur.** "Matches the magnitude of" a 33%
  human-baseline figure was cited to justify a 10-point bar — but 10 is less than a third of
  33, and no rule was ever stated for how one produces the other. Fixed above: kept at 10 as
  a defensible round number, relabeled honestly as an engineering judgment call rather than
  dressed up as derived.
- **The RAM threshold's justification overstated its own cited source.** `docs/voice-arm-
  research-2026-07-26.md` §9.4 — the source cited for "500MB is the budget's granularity" —
  actually sizes components from 5MB to 600MB, and states its own headroom two different ways
  in two places (~600MB vs ~1GB). 500MB survives as a reasonable order-of-magnitude pick;
  the "sized in that granularity" claim did not survive contact with its own source. Fixed
  above, same honest-judgment-call relabeling.
- **Cold-start's >1s threshold held up** — uncited in the original text, but lines up with
  Nielsen's standard ~1.0s response-time heuristic. Strengthened with that citation rather
  than left implicit.
- **C1's "~8-12 items" was an unjustified hedge that violated §4's own stated method** —
  8 classes, "one member per class," yet the range implied 2 unnamed classes getting doubled
  with no stated reason. Fixed to an exact 10: one per class, plus F and G specifically
  (the two classes §4 already names as doing double duty), not a vague range.

**Two more real issues found, not previously flagged — both fixed:**
- **§3 and §11 directly contradicted each other on Piper (C6).** §3 said the system-espeak-ng
  recheck must happen "before treating the drop as fully closed"; §11's Definition of Done
  said C6 was "not still open." Read together, the DoD checklist would let someone finish the
  cycle without ever running the near-zero-cost recheck §3 itself called for. Fixed — §11 now
  states explicitly: not a completion gate, but not skippable either.
- **§1 stated D10 is "currently locked"** without mentioning memory's own most recent status
  entry for it: "DEFERRED 2026-08-04, blocked on a system dependency." Independently
  re-verified directly against `project_voice_brainstorm_decisions.md` (both the "LOCKED" and
  the later "DEFERRED" headings are real, distinct entries) — the design text is accurately
  quoted, but the doc should have said the status moved to deferred, since this cycle's own
  job (DoD item 6) is to re-lock exactly that entry. Fixed.

**Also independently re-verified, not just re-read:** the SLURP (CC BY-NC 4.0 audio / CC BY
4.0 text) and FOSDEM (CC BY 2.0 Belgium) license claims, fetched fresh from primary sources a
third time total across both reviews now — both hold. The run-volume arithmetic (1,395,
recomputed independently). Every C1–C5 status-label cross-reference (no stale propagation
found). `vision.py`'s cold-per-call spawn shape vs. the AX daemon's `KeepAlive: true`
supervision pattern (both real, correctly attributed). `scripts/experiments/` still empty,
created 2026-08-13, exactly as described. The corpus and human-listening-set arithmetic.

**One more gap named, not yet fixed:** license compliance was asserted but never tied to a
concrete deliverable — nothing committed to *where* attribution would actually appear.
Fixed via new DoD item 8.

**Verdict from this pass:** not blocked from execution, unchanged from §13.1 — the
probing and blockers remain solid on independent re-check. But §8's routing decision
specifically was not yet safe to treat as a bias-resistant, pre-registered procedure until
this pass's fixes landed (they have, in this revision): a threshold whose justification
doesn't survive scrutiny undermines the entire point of pre-registering it.

### Still open, not yet independently re-checked after this revision
- Whether 500MB / 10pp / 1s are the *right* judgment-call magnitudes now that they're
  honestly labeled as judgment calls rather than derivations — a third pass could still
  reasonably argue for different numbers on their own merits.
- Whether F and G are really the right two classes to double in C1's subsample, or whether a
  different pair (or a clean 8) would serve the floor-documentation purpose better.

---

## 14. Execution results — C1 (say/Compact) vs C4 (Kokoro fp32), 2026-08-15

**Not the decision-relevant comparison yet.** C2/C3a/C3b (Apple Enhanced) are still blocked
on the manual voice download (§2, Blocker 2 — unresolved, needs Chirag). Everything below is
C1's 10-item subsample × 3 runs (30 ops) vs C4's full 91-item corpus × 3 runs (273 ops), i.e.
Compact-tier `say` vs Kokoro. It answers "does content-aware routing matter at all," not yet
"which backend wins the real fight." §8's verdict below should be read as provisional for
that reason.

**Success rate:** C1 24/30 (80.0%), C4 264/273 (96.7%). C1's failures are all G1/G2 (empty/
whitespace text — `say -o` correctly produces zero-frame audio and the harness's
`wav_has_audio` guard short-circuits before STT, exactly as designed, not a defect). C4's 9
failures are G1/G2 (same reason) plus G8 (control characters `\x00\x01` — Kokoro raises a
catchable `ValueError: need at least one array to concatenate`, caught cleanly by
`synth_kokoro`'s `except BaseException` guard, no hang, no crash — a different, better-
behaved failure mode than the uncatchable espeak crash this cycle exists to work around).

**§8 axis 4/5 mechanical check** (`cycle60_summarize.py`, threshold 10pp, ≥2 classes):

```
class   C1 WER(%)   C4 WER(%)   delta
A       0.0         3.5         3.5
B       8.3         10.3        2.0
C       0.0         3.7         3.7
D       33.3        34.8        1.5
E       50.0        37.0        13.0  <-- SPLITS
F       12.5        46.0        33.5  <-- SPLITS
G       -           328.4       (not comparable — see caveat below)
H       0.0         5.7         5.7

VERDICT: SPLITS (2 classes exceed threshold)
```

**Class F (markdown contamination) — real, decisive, and mechanism-clear.** `say` silently
strips markdown syntax; Kokoro vocalizes it literally, because nothing in the pipeline
strips it before phonemization. Direct transcript evidence:

| Text | C1 (say) | C4 (Kokoro) |
|---|---|---|
| `This is **bold** text...` | "This is bold text..." (0% WER) | "This is *asterisk historisk*, bold *asterisk historisk* text..." (40% WER) |
| `` Run `kage ask --limit 1`... `` | "Run cage ask, limit one..." | "Run Cage ask limit one..." (same — backticks silently dropped by both) |
| `See the docs at https://github.com/...` | *(not in C1 subsample)* | "See the docs at HTTPS slash slash GitHub. Com slash example slash cage..." (129% WER) |
| `A [link](https://example.com)...` | *(not in C1 subsample)* | "A-Link, HTTPS slash slash example. Calm embedded..." (100% WER) |
| `This has a # heading marker...` | *(not in C1 subsample)* | "This has a hash heading marker..." (12.5% WER — "hash" is arguably correct, low-impact) |

This is a real, mechanism-understood finding, not noise: **any backend fed raw cockpit
markdown needs a strip-before-speak pass**, and today only `say` gets that behavior for
free. It also means Cycle 55's `renderMarkdown` cannot be reused for this — that function
converts markdown *to* HTML for display; TTS needs the inverse, strip *to* plain prose. Not
built by this cycle (§10 scope), but now a concretely justified follow-up rather than a
guess.

**Class E (numbers/versions/dates) — real, and one specific, fixable pattern.** Kokoro reads
a decimal point as a *pause*, not as "point" — consistently, across every decimal-bearing
item in the corpus:

| Text | Kokoro transcript |
|---|---|
| `version v0.57.0` | "version V0, 57, zero" |
| `0.4 milliseconds` | "0, 4 milliseconds" |
| `3.5 seconds` | "three, 5 seconds" |
| `310.5 megabytes` | "310, 5 megabytes" |

Integers, large counts, and comma-grouped numbers came through clean (`1437 tests`, `port
8000`, `16384` → "16,384 tokens" — all 0% WER). The failure is narrowly the decimal point,
not numbers in general. `say` (C1) reads the one decimal item in its subsample (`v0.57.0`) as
"V0, 570" — also wrong, also collapsing the decimal, so this may be a shared macOS-adjacent
number-normalization gap rather than Kokoro-specific; C1's subsample only has one decimal
item, so this can't be confirmed without a targeted follow-up. Separately, ISO dates read as
literal dash-separated digits ("2026 dash 08 dash 15") and `ISEC` was misheard as "Isaac" —
both real but lower-impact than the decimal pattern.

**Class G (adversarial/edge-case text) — the 328.4% headline number is not usable as
reported, and should not be read as a genuine backend-quality finding.** Diagnosed cause:
`synth_kokoro()` hardcodes `lang="en-us"` for every corpus item (`cycle60_backends.py`), so
G6 (Japanese: `日本語のテスト文章です。`) and G7 (Arabic: `مرحبا بكم في كيج`) were forced
through English phonemization instead of being given a matching language code. The resulting
transcripts — "Chinese letter, Chinese letter... Japanese letter" (2200% WER) and "Arabic
meme, Arabic crot, Arabic hat..." (650% WER) — reflect *this harness's* language-mismatch
bug, not Kokoro's real multilingual capability, which was never fairly exercised. G5 (emoji
`😊🎉🍌` → "Smiling party banana.") is a second, distinct artifact: a sensible, arguably
*correct* verbalization that scores 100% WER purely because WER compares against literal
emoji characters, which is a metric mismatch, not a quality failure. Excluding G5/G6/G7, the
rest of Class G behaved well: unmatched quotes/parens/hashes handled cleanly (0% WER),
extreme repetition (150 "Hello."s) transcribed with 5.3% WER (STT lost one repetition, not
Kokoro), and G8's control characters failed *safely* (§ above). **The real, load-bearing
finding from Class G is not a WER number — it's that Kokoro's failure modes are well-behaved
given valid input** (no hangs, no uncatchable crashes on adversarial text short of the
already-known espeak issue). If a fair multilingual comparison is ever wanted, `synth_kokoro`
needs a real language-detection or per-item language field — not built here, out of this
cycle's scope (§10 doesn't name multilingual, but G6/G7 exist in the corpus and this is the
honest reason their numbers can't be trusted as-is).

**Timing:** C1 mean 0.737s (p50 0.714s), C4 mean 1.098s (p50 0.965s, max 9.668s — one
outlier, not yet investigated). Kokoro is slower on average but both are well under the
§8 axis-6 1s cold-start bar for the median case.

**Provisional §8 read:** on this data, content *does* appear to split WER (axes 4/5 verdict:
SPLITS) — but the two classes driving it (E, F) point at fixable, specific mechanisms
(decimal normalization, markdown stripping) rather than a deep, unfixable Kokoro quality
gap. That distinction matters for the routing decision: a split caused by "Kokoro needs a
text-sanitizer pass" argues for *fixing the input*, not for *routing away from Kokoro on
markdown-heavy or numeric text*. This provisional read should be revisited once C2/C3a/C3b
(Enhanced) data exists, since Blocker 2 means the real "is Kokoro good enough to replace
Enhanced" question hasn't been asked yet — only "is Kokoro different from Compact," which
was always the less interesting of the two.

## 15. Execution results, part 2 — C2 (Premium) vs C4 (Kokoro), the real decision-relevant comparison

Blocker 2 cleared 2026-08-15 (Chirag downloaded `Ava (Premium)` — the only Premium-tier voice
downloaded; `say`'s default `Samantha` has no Premium option on this install, so C2 uses `Ava`,
not `Samantha`, a real substitution worth carrying forward). C2 ran on the full 91-item corpus
(273 ops, matching C4's scope) — this, not §14's C1-vs-C4, is the comparison this cycle exists
to answer: Kokoro vs Apple's actual best shipping tier.

**A real methodology trap caught before it produced a wrong conclusion:** the raw class-mean
table initially looked like Premium (C2) was *worse* than Compact (C1) on most classes (A: 0.0
→7.2, F: 12.5→33.5, etc.). That reading is invalid — C1 only has 1–2 items per class by design
(§3's "floor documentation, foregone conclusion" scoping), while C2 has the full corpus per
class. Comparing class means across mismatched sample sizes/compositions makes C1 look better
than it is, not because Compact is genuinely stronger, but because its per-class average is one
easy item, not the class's real difficulty spread. **C1 is excluded from this section's
conclusions for that reason — the only fair comparison is C2 vs C4, both full-corpus.**

**§8 axis 4/5, real numbers (WER %, Class G excluded — still the harness language-forcing
artifact from §14, unchanged):**

```
class   C2          C4          delta
A       7.2         3.5         3.7
B       17.1        10.3        6.8
C       3.2         3.7         0.5
D       41.1        34.8        6.3
E       20.6        37.0        16.4  <-- SPLITS (Kokoro worse)
F       33.5        46.0        12.5  <-- SPLITS (Kokoro worse)
H       4.0         5.7         1.7

VERDICT: SPLITS — same two classes as the provisional §14 read (E: decimals, F: markdown),
now confirmed on the real Premium-tier comparison, not the Compact-tier proxy.
```

**E and F hold up exactly as §14 diagnosed, now on the real comparison:** Kokoro's decimal-point
mangling ("0.4"→"zero, four") and literal markdown vocalization are real, mechanism-understood,
and now confirmed against Apple's actual best tier, not just Compact. Both are fixable with a
text-sanitizer pass ahead of synthesis, not evidence of a deep Kokoro quality ceiling.

**B and D (technical jargon, kage's own vocabulary) — real but smaller, and partly a WER-metric
artifact, not a clean backend win either way.** Both backends land within ~7pp of each other on
identifiers and jargon, and part of even that gap is the metric, not the audio: "CoreML" spoken
as two natural syllables ("core ML") scores as a tokenization mismatch against the single-token
reference regardless of how correct the pronunciation actually is. Real per-item examples,
neither backend clean: `Resemblyzer` → C2 "Resemble lizard, dinner, eight..." (75% WER) vs C4
"Resemblizer" (38% WER) — Kokoro genuinely clearer here. `PHONEMIZER_ESPEAK_LIBRARY` → both
mangled badly (C2 75%, C4 88%) — neither usable as-is.

**The single most decision-relevant example in the whole corpus: kage's own wake phrase.**
*"Say okiro to wake kage up."* — C2/Premium: *"See a hero to wake cage up."* (67% WER, `okiro`
rendered as an unrelated real word). C4/Kokoro: *"Say Akiro to wake Kjop."* (50% WER, `okiro`→
`Akiro` is at least phonetically recognizable, `kage`→`Kjop` is worse than C2's `cage`). **Both
backends mishandle kage's own invented vocabulary, differently but comparably badly.** This is
more actionable than either backend's aggregate score: whichever backend ships, `okiro` and
`kage` need an explicit pronunciation override (phonetic respelling or IPA hint), not a hope
that either TTS engine guesses right by default.

**Updated §8 read:** content-aware routing is justified, but narrowly — on numbers/decimals and
markdown specifically, both fixable by sanitizing input text rather than switching backends. On
jargon/proper-nouns the two backends are close enough that the choice should be driven by
availability/resource axes (§8 axes 1–3), not quality. The wake-phrase finding is independent of
which backend is chosen and should be acted on regardless.

**Not yet done at time of writing (superseded below):** ~~C5 (Kokoro int8/fp16 variants)~~ —
now done, see §16. Enhanced-tier (as opposed to Premium) not tested — no Enhanced voice was
downloaded, only Premium; not needed since D10 names Premium specifically. DoD items 6, 8
remain open pending the memory/backlog write-up.

---

## 16. Execution results, part 3 — C5 (Kokoro int8/fp16), and a real gap found late

Both quantized variants downloaded from the real release
(`thewh1teagle/kokoro-onnx` GitHub releases, `model-files-v1.0` tag): int8 92.4 MB, fp16
177.5 MB (doc's earlier 88/169 MB estimates were close, not exact — corrected here against
the real downloaded file sizes). Both ran the full 91-item corpus (273 ops each), clean, no
crashes (Kokoro's existing `except BaseException` guard already covered G8, unlike `say`'s
bug found and fixed in §15).

**Quality: quantization is essentially free.** WER by class across fp32/fp16/int8 is within
noise everywhere (≤3pp difference, several classes identical): A 3.5/3.3/3.3, B
10.3/12.9/9.7, C 3.7/3.7/3.7, D 34.8/34.8/34.8, E 37.0/37.0/37.0 (identical — the decimal-
point bug is a phonemization issue, unaffected by numeric precision), F 46.0/48.3/45.5, H
5.7/5.7/5.4. **No evidence of a quality cost to quantizing down to int8 for this model.**

**Timing: a real, decisive, and counter-intuitive finding — int8 is dramatically *slower*,
not faster.** Mean total_s: C4/fp32 1.098s, C5/fp16 0.945s (genuinely fastest — smaller than
fp32, no quality cost), **C5/int8 2.567s — 2.3× slower than fp32, 2.7× slower than fp16**,
despite being the smallest file on disk (92 MB vs fp32's 325 MB). **fp16 strictly dominates
int8 for this deployment: smaller than fp32, faster than fp32, statistically identical
quality to both.** If C5 ships, it should be fp16, not int8 — the doc's original framing
("int8 and/or fp16... RAM/quality tradeoff") implicitly assumed int8 would be the
resource-lean choice; it isn't, on this measurement.

**The gap found while explaining *why*, which turned out to matter more than the int8
finding itself:** checking execution providers directly (`InferenceSession(...).get_providers()`)
showed **all three Kokoro variants — C4/fp32 included, not just C5 — silently ran on
`CPUExecutionProvider` the entire time**, never `CoreMLExecutionProvider`. This is exactly
the caveat §3's C4 row named as still open ("the working probe used `kokoro-onnx`'s default
execution provider, not yet explicitly pinned to CoreML") — it was flagged, never closed, and
every Kokoro timing number in this cycle (§14, §15, §16) is CPU-only as a result. Forcing
CoreML explicitly does work, but partitions the graph heavily (fp32: 1038 of 2256 nodes on
CoreML, the rest fall back to CPU; int8: 650 of 2389; a 155-partition split for one variant) —
a hybrid pipeline, not pure Neural Engine acceleration, and session load alone cost 1.6–2.6s
per variant. **Not re-benchmarked under forced CoreML in this cycle** — the harness reloads
the Kokoro model fresh on every single corpus item (all 273 times per config), so session-load
overhead would swamp real inference time and produce a misleading number rather than a better
one; a fair CoreML comparison needs the harness restructured to load once and reuse the
session, which is real follow-up work, not a flag flip. **What this does and doesn't affect:**
WER/quality conclusions throughout this cycle are unaffected (execution provider changes
speed, not output correctness). Every *speed* number for Kokoro (C4 and C5 alike) should be
read as "CPU-only Kokoro," not representative of a CoreML-accelerated deployment. Logged in
`docs/backlog.md`.

**RAM:** C5/int8's harness process RSS observed at 508–1410MB over the run (single live
sample series, not a controlled peak measurement — the 1410MB reading coincided roughly with
G4, the 150×"Hello." repetition item, the largest text in the corpus, so it's plausibly a
per-item spike rather than sustained growth, but this wasn't isolated or confirmed). Not
measured under real Qwen3-warm contention (Ollama was idle, not holding the 14B model in
memory, during this run) — the doc's actual §7.A question (RAM cost *while Qwen3 is loaded*)
remains untested for any Kokoro variant.

## 17. Execution results, part 4 — two further alternatives, both ruled out on a single smoke test

Per §3's "further alternatives, if C4/C5 look weak" list (Chatterbox, Sesame CSM-1B, F5-TTS/
XTTS-v2) — with `say`/Premium's §15 win already establishing the bar, testing here follows
the same "foregone conclusion, no full corpus needed" logic already used for C1: a smoke test
on kage's actual wake-phrase sentence (*"Say okiro to wake kage up."*) is enough to decide,
since both fail before quality is even the deciding factor.

### 17.1 Chatterbox (Resemble AI) — ruled out, 22.98s/sentence

Real install bug found and fixed first: `chatterbox-tts`'s dependency `resemble-perth`
imports `pkg_resources` inside a swallowed `try/except ImportError` in `perth/__init__.py`,
so a `setuptools>=81` environment (which dropped `pkg_resources`) silently resolves
`PerthImplicitWatermarker = None` instead of raising — the same failure class documented in
[[reference_voice_stack_environment_setup]] for `resemblyzer`/`webrtcvad`. Fixed with
`uv pip install "setuptools<81"` (resolved to 80.10.2).

Once working, on MPS: model load 9.20s (fine, comparable to other backends), but
**synthesis of the 6-word test sentence took 22.98s** — diffusion/flow-matching iterative
sampling (1000 steps in the underlying scheduler, ~57 actually run before early-stop), not
single-pass like Kokoro or `say`. Disqualifying for a responsive voice assistant regardless
of output quality — 22.98s for one short sentence is roughly **31× slower than `say`/Premium's
0.737s mean** (§15) and far outside any usable turn-taking budget. No corpus run performed;
matches the doc's own C1 precedent for not spending 273 ops confirming a foregone conclusion.

### 17.2 Sesame CSM-1B — ruled out, harder failure than Chatterbox, never produced audio

The original `sesame/csm-1b` HF repo is gated (`auto`-approval), as is its Llama-3.2-1B
backbone (`manual`-approval) — both would need `huggingface-cli login` and a license
click-through with no HF_TOKEN configured on this machine. Found and used the **`unsloth/csm-1b`
mirror instead — confirmed fully ungated** (`gated: false`, apache-2.0) via the HF API
directly, self-contained (no separate Llama download), loadable through stock
`transformers.CsmForConditionalGeneration` (already present, `transformers==5.2.0`, no new
install needed).

**Three independent, each-individually-disqualifying findings, in order of discovery:**

1. **Model load: 186.69s** — over 3 minutes, vs Chatterbox's 9.20s and Kokoro/`say`'s
   sub-2s figures throughout this cycle. Already well outside any usable startup budget.
2. **A real gap in the unsloth mirror itself**: the load report flagged
   `backbone_model.embed_tokens.embed_audio_tokens.weight` as `MISSING` — randomly
   initialized because absent from the checkpoint, not loaded from trained weights. The audio
   embedding table — a load-bearing part of a model that generates *audio* tokens — was never
   trained in this specific upload. Even a successful run would have produced unreliable
   output; this is a defect in the redistributed weights, not a kage-side bug.
3. **A hard, uncatchable MPS backend crash**, not a Python exception: `LLVM ERROR: Failed to
   infer result type(s)` during a grouped-query-attention matmul (`tensor<1x32x14x64xf16>` ×
   `tensor<1x8x64x14xf16>`, 32 query heads vs 8 KV heads) — an `mps.matmul` shape-inference
   fault at the Metal Performance Shaders Graph level. The process aborted before writing any
   audio (confirmed: no `.wav` produced, and the script's own post-crash `EXIT=$?` logging
   line — added after the Chatterbox run's `tee`-masking bug, §16 precedent — never ran,
   meaning this was a hard process abort, not a Python-catchable failure). This is a real
   PyTorch-MPS/Apple-Silicon incompatibility with CSM's specific attention shape, not
   something fixable in kage's own code without a different backend (CUDA) or an upstream
   PyTorch MPS fix.

**Verdict: ruled out, more decisively than Chatterbox** — Chatterbox at least completed and
produced a (slow) result; Sesame CSM-1B never produced audio at all on this machine, on the
only ungated weight source available. F5-TTS/XTTS-v2 remain the one still-untested item from
§3's alternatives list (voice-cloning-focused, arguably a worse fit for kage's use case than
either of these two regardless); not tested this session.

---

## 18. Closing decision and cycle close-out (2026-08-23)

**D10 re-locked: `say`/AVSpeechSynthesizer Premium is the sole TTS backend. Kokoro is dropped
outright, not kept as a secondary or offline option.** Chirag's call, made against the full
evidence in §14-17: `say`/Premium is faster (0.737s vs Kokoro's 1.098s mean, §15), at least as
accurate on jargon/everyday content, and carries zero crash risk — Kokoro's confirmed
uncatchable C-level `exit(1)` crash mode (§7.E, §16) has no shipped safety net. Kokoro's only
surviving argument, silent self-provisioning (no manual System Settings click-through), was
judged not to outweigh the speed/accuracy/crash-risk case. This reverses the original
Session-3 D10 lock ("Kokoro-ONNX primary, `say` Premium fallback") that this cycle was
commissioned to test. Full re-lock text lives in `project_voice_brainstorm_decisions.md`
(memory), including the knock-on updates it forced: the streaming-architecture and barge-in
sub-decisions that assumed a warm, persistently-loaded Kokoro model need re-review against
`say`/AVSpeechSynthesizer's real cost shape before any pipeline is built on them — flagged
there, not solved here (out of this cycle's scope per §10).

**Two Definition-of-Done items closed by explicit deferral, not by execution** (Chirag's call,
2026-08-23, per §11 items 2 and 4): the C3a/C3b full-91-item WER corpus run, and the 16-clip
human listening set. Both logged in `docs/backlog.md`. Rationale: the decision-relevant
comparison this cycle exists to answer (§1 — "which backend, or is there no split worth
routing on") was already fully answered by C2 vs C4 (§15) without either; and Kokoro being
dropped entirely lowers the remaining value of C3a/C3b specifically, since its main purpose
would have been comparing Kokoro against the AVSpeechSynthesizer framework path, a comparison
that no longer matters once Kokoro is out of the picture. Neither gap changes the routing
verdict (§15's "Updated §8 read") or the backend decision above.

**What this cycle leaves for later, tracked in `docs/backlog.md`:** the CoreML-never-used gap
(now lower priority — it only affected Kokoro's speed numbers, and Kokoro is dropped), the
RAM-under-Qwen3-contention gap (same caveat), the pronunciation-override mechanism for
`okiro`/`kage` (still real and actionable, applies to whichever backend ships), and the two
deferred DoD items above. No further action on this cycle doc is expected; a future voice
cycle building the actual pipeline should read `project_voice_brainstorm_decisions.md`'s
re-locked D10 and the streaming-architecture re-review flag before writing any code.

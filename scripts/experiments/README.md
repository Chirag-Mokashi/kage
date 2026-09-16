# scripts/experiments/

Time-boxed, throwaway harnesses for comparing approaches that don't exist in kage yet — the
deliverable is an answer, not shipped code (test-strategy skill's taxonomy). Distinct from
`scripts/probes/` (confirming a *suspected defect*) and `tests/` (protecting a *fixed* path).

This folder was empty until Cycle 60 (2026-08-15); its first occupant follows the same
cloud-authors-directly exemption `scripts/probes/` has used since 2026-08-12, extended here
with Chirag's explicit go-ahead rather than assumed.

| File | What it proves |
|---|---|
| `cycle60_corpus.py` | Generates the 91-item text corpus (docs/cycle-60-tts-backend-evaluation.md §4) as `cycle60_corpus.json`. Run: `python3 cycle60_corpus.py` |
| `cycle60_transcribe.swift` / `cycle60_transcribe` (compiled) | Real SpeechAnalyzer transcriber, JSON output, used as the metamorphic-loop measuring instrument (§5.1). No app bundle or authorization needed. Build: `swiftc -O -parse-as-library cycle60_transcribe.swift -o cycle60_transcribe` |
| `cycle60_backends.py` | TTS backend adapters — C1 (`say` Compact), C2 (`say` Premium), C4 (Kokoro fp32). Requires the ML venv (kokoro-onnx/soundfile), not kage's main project venv. |
| `cycle60_wer.py` | Word-error-rate scoring (Levenshtein over normalized words). Self-checks on `python3 cycle60_wer.py`. |
| `cycle60_harness.py` | Main runner — synthesizes, transcribes, scores, writes `cycle60_results.jsonl` (append-only, one line per run, survives interrupts). `<ml_venv>/bin/python cycle60_harness.py --config C1\|C2\|C4 --runs 3 [--limit N]` |
| `cycle60_summarize.py` | Aggregates `cycle60_results.jsonl` — success rate, WER by class/config, timing, and a mechanical check of §8's pre-registered routing thresholds (not eyeballed). `python3 cycle60_summarize.py` |
| `cycle60_avss_speak.swift` / `cycle60_avss_write.swift` (compiled) | C3a/C3b timing-only probes — `AVSpeechSynthesizer.speak(_:)` cancellation latency and `.write(_:toBufferCallback:)` burst-delivery window, parameterized by voice identifier so the same probe re-runs at any tier. Not part of the WER harness; run directly, e.g. `./cycle60_avss_speak "<text>" 1.5 "com.apple.voice.premium.en-US.Ava"`. |

**Two real, load-bearing findings from building this harness, not from its own tests:**

1. `say -o` on whitespace-only text produces a genuinely empty (0-frame) audio file, and
   feeding that to `SpeechAnalyzer` hangs indefinitely rather than erroring.
   `cycle60_backends.py` guards against this (checks frame count before handing off to STT);
   `cycle60_harness.py` also wraps every transcribe call in a 20s subprocess timeout as a
   second line of defense. Confirmed live 2026-08-15 during construction.
2. **`synth_say`'s `subprocess.run` call had no exception guard**, unlike `synth_kokoro`'s
   (which already had `except BaseException`). Class G8's control-character text
   (`\x00\x01...`) crashed it with an uncaught `ValueError: embedded null byte`, killing the
   *entire harness process* mid-run and silently discarding every remaining unmeasured item —
   caught only because a piped `tee` masked the real exit code (`$?` reported the pipeline's
   last command, not the crashed one) and the run had to be checked by tailing its own log,
   not trusted from the shell's reported success. Fixed to match `synth_kokoro`'s pattern;
   the partial run's C2 records were deleted and the corpus re-run clean rather than patched
   in place. Confirmed live 2026-08-15, mid-Cycle-60-execution.

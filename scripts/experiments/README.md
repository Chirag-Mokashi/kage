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

---

## Routing-confidence investigation (2026-09-22 → 27)

Asked whether kage should adopt **Jev** (TypeSafe's non-generative decision model), then
whether kage could get a calibrated routing signal locally at all. **Both answered no.** Full
findings — 3 buildable items, 5 dead ends, the verified facts — live in `docs/backlog.md`
§ *Found 2026-09-27*; read that before re-running anything here. Each script writes a
sibling `_results.json`.

Run in dependency order: the distribution script must run before the two that read its output.

| File | What it proves |
|---|---|
| `experiment_jev_vs_qwen3_triage.py` | 9-question pilot, Jev vs kage's real `_triage_simple` prompt. Latency, parse reliability, confidence signal. |
| `experiment_jev_vs_qwen3_triage_bulk.py` | Same at volume — 30 questions × 33 repeats (~1980 calls). Adds per-question consistency (flip rate) and p50/p95/p99. |
| `experiment_jev_parallel_and_batching.py` | Two *distinct* vendor claims, tested separately: multi-question batching in one call, and concurrency scaling (1/5/10/20). Also the first real test of Ollama's `format=` schema decoding — which measured **slower**, not faster. |
| `experiment_jev_temp_and_big_concurrency.py` | Fixes the temperature confound every earlier Qwen3 run had (pins `temperature: 0`, flip rate → 0.0) and fires genuine 100/150-simultaneous bursts to find each backend's real ceiling. |
| `experiment_fm_three_way_triage.py` | Adds FoundationModels as a third backend once `sudo fm license` was agreed (2026-09-23). 30 × 33 × 3 models. Plus FM `--greedy` vs default determinism. |
| `experiment_three_way_triage_controlled.py` | The sampling-controlled rerun of the above — Qwen3 at `temperature: 0`, FM at `--greedy`, Jev unchanged (exposes no sampling knob). The fair consistency comparison. |
| `experiment_triage_eligible_distribution.py` | **The instrument-correcting one.** Earlier sets were measured on questions `_triage_simple` never sees — `_local_eligible` gates on `code`/`reasoning`, so 20/30 of the original golden set classified `chat` and short-circuited. Builds 90 questions verified eligible by calling the real `_classify`, stratified simple→hard, and holds `STRATA`/`PARAPHRASES` that the two scripts below import. |
| `experiment_logprob_confidence_signal.py` | Whether logprob confidence predicts ambiguity. **Its headline is not significant** (p=0.637) — kept as the record of a failed validation, not as evidence. |
| `experiment_answer_perplexity_vs_verbalization.py` | Head-to-head of the two signal families by AUC. **Its result is an artifact** — it scores a difficulty-derived signal against difficulty labels, the same construct, so it reports AUC 1.000. Kept as the worked example behind the rule. |
| `experiment_judged_outcome_signal_comparison.py` | The honest version: Qwen3 answers, **FoundationModels judges** (cross-family, so not self-grading), and both signal families compete at predicting a genuinely BAD answer. Phase 0 validates the judge against sabotaged answers and **aborts** if it can't separate them. Also closes two appendix items — paraphrase invariance across thresholds 1/2/3, and saving the variant distributions. |
| `experiment_production_flip_calibration.py` | Calls the **real** `router._triage_simple` 30× per question. Shows production is non-deterministic (it sets no `options`), and that `P(local)` predicts its actual routing rate to MAE 0.0477 with 0/6 saturated controls flipping. |

**Three load-bearing lessons from building these, not from their results:**

1. **`t["token"] in "12345"` is a substring test, not membership** — `""` and `"12"` both pass,
   and `int("12")` silently becomes band 12. Present in two scripts here before an adversarial
   review caught it; not triggered on this sample only because every returned top-10 token
   happened to be a single character. Use a set.
2. **A proxy target that shares the signal's construct is a null test, not a weak one.** See
   `experiment_answer_perplexity_vs_verbalization.py` above — AUC 1.000 should be read as a bug
   in the experiment. The same signal scored 0.643 against real outcomes.
3. **`nohup … & ; sleep 3; tail` inside a backgrounded shell call reports completion when the
   *wrapper* finishes, not the job.** Verify the real PID with `ps` and block on
   `while kill -0 <pid>` instead, or a 20-minute run will be read as finished in 3 seconds.

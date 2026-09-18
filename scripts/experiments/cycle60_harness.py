"""Cycle 60 TTS backend evaluation -- main measurement harness (docs §5, §6).

Diagnostic scaffolding, not shipped product surface, thrown away once D10 re-locks.
Run with the ML venv's Python (kokoro-onnx/soundfile), e.g.:

    <hf_venv>/bin/python cycle60_harness.py --config C1 --runs 3
    <hf_venv>/bin/python cycle60_harness.py --config C4 --runs 3

Writes results incrementally to cycle60_results.jsonl (one JSON object per run) so a crash
or interrupt doesn't lose completed work -- append-only, matching Cycle 53's checkpoint
precedent for exactly this reason.
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from cycle60_backends import synth_say_compact, synth_say_premium, synth_kokoro  # noqa: E402
from cycle60_wer import word_error_rate  # noqa: E402

TRANSCRIBE_BIN = HERE / "cycle60_transcribe"
KOKORO_DIR = Path(
    "/private/tmp/claude-501/-Users-mokashi-Projects-kage/"
    "1d5ff4d8-91cb-4c7c-8f0a-c5e80f0f1fda/scratchpad/voice_probe/kokoro_models"
)
RESULTS_PATH = HERE / "cycle60_results.jsonl"
AUDIO_DIR = HERE / "_audio_scratch"
TRANSCRIBE_TIMEOUT_S = 20  # empty-audio hang confirmed live 2026-08-15; this bounds it


def transcribe(wav_path: Path) -> dict:
    """Runs the real SpeechAnalyzer transcriber with a hard timeout -- the empty-audio hang
    found live during harness construction means an unbounded call here is a real risk, not
    a theoretical one."""
    try:
        result = subprocess.run(
            [str(TRANSCRIBE_BIN), str(wav_path)],
            capture_output=True, text=True, timeout=TRANSCRIBE_TIMEOUT_S,
        )
    except subprocess.TimeoutExpired:
        return {"error": "transcribe timed out", "timed_out": True}

    try:
        return json.loads(result.stdout.strip())
    except (json.JSONDecodeError, ValueError):
        return {"error": f"unparseable transcriber output: {result.stdout!r} / stderr: {result.stderr!r}"}


def run_one(item: dict, config: str, run_idx: int, kokoro_variant: str = "fp32") -> dict:
    text = item["text"]
    tag = f"{config}_{kokoro_variant}" if config == "C5" else config
    audio_path = AUDIO_DIR / f"{item['id']}_{tag.replace('/', '_')}_run{run_idx}.wav"
    record = {"item_id": item["id"], "class": item["class"], "config": tag,
              "run": run_idx, "text": text, "ts": time.time()}

    if config == "C1":
        synth = synth_say_compact(text, audio_path)
    elif config == "C2":
        synth = synth_say_premium(text, audio_path)
    elif config == "C4":
        synth = synth_kokoro(text, audio_path, KOKORO_DIR, variant="fp32")
    elif config == "C5":
        synth = synth_kokoro(text, audio_path, KOKORO_DIR, variant=kokoro_variant)
    else:
        raise ValueError(f"unknown config {config!r} -- only C1/C2/C4/C5 are wired up so far")

    record["synth"] = synth

    if not synth.get("ok"):
        record["wer"] = None
        record["transcript"] = None
        return record

    stt = transcribe(audio_path)
    record["stt"] = stt

    if "error" in stt:
        record["wer"] = None
    else:
        record["transcript"] = stt.get("transcript", "")
        record["wer"] = word_error_rate(text, record["transcript"])

    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, choices=["C1", "C2", "C4", "C5"])
    parser.add_argument("--kokoro-variant", choices=["int8", "fp16"], default="int8",
                         help="only used when --config C5")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--limit", type=int, default=None, help="cap item count, for a quick smoke test")
    args = parser.parse_args()

    AUDIO_DIR.mkdir(exist_ok=True)
    corpus = json.loads((HERE / "cycle60_corpus.json").read_text())

    if args.config == "C1":
        items = [c for c in corpus if c["in_c1_subsample"]]
    else:
        items = corpus

    if args.limit:
        items = items[: args.limit]

    print(f"config={args.config} variant={args.kokoro_variant if args.config == 'C5' else 'n/a'} "
          f"items={len(items)} runs={args.runs} total_operations={len(items) * args.runs}", flush=True)

    done = 0
    with open(RESULTS_PATH, "a") as f:
        for item in items:
            for run_idx in range(args.runs):
                record = run_one(item, args.config, run_idx, kokoro_variant=args.kokoro_variant)
                f.write(json.dumps(record) + "\n")
                f.flush()
                done += 1
                wer_str = f"{record['wer']['wer']:.3f}" if record.get("wer") else "N/A"
                print(f"[{done}/{len(items) * args.runs}] {item['id']} run{run_idx} "
                      f"ok={record['synth'].get('ok')} wer={wer_str}", flush=True)

    print(f"DONE. Results appended to {RESULTS_PATH}")


if __name__ == "__main__":
    main()

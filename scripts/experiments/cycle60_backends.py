"""Cycle 60 TTS backend adapters (docs/cycle-60-tts-backend-evaluation.md §3).

Diagnostic scaffolding, not shipped product surface. Each function synthesizes `text` to a
WAV file and returns timing. Backends implemented so far: C1 (say, Compact) and C4 (Kokoro
fp32, CoreML EP). C2/C3a/C3b need the still-pending Apple Enhanced-voice download; C5 needs
the int8/fp16 model files.

Real, load-bearing finding baked into this file, not incidental: `say -o` on whitespace-only
text produces a genuinely empty (0 audio frames) file, and feeding that to SpeechAnalyzer
hangs indefinitely rather than erroring -- confirmed live during harness construction
(2026-08-15). Every backend here checks for empty output before handing off to STT.

Requires the Python 3.12 ML venv (kokoro-onnx/soundfile), not kage's main project venv --
run via that interpreter explicitly (cycle60_harness.py does this), not bare `python3`.
IDE type-checker errors on `kokoro_onnx`/`soundfile` imports are expected and not a bug:
the checker resolves against the main project's .venv (Python 3.14), which never has these
ML dependencies installed on purpose -- they don't belong in kage's shipped dependency tree.
"""

import subprocess
import time
import wave
from pathlib import Path

KOKORO_MODEL = None  # lazy-loaded singleton, set by _get_kokoro()
ESPEAK_LIBRARY = "/opt/homebrew/Cellar/espeak-ng/1.52.0/lib/libespeak-ng.dylib"


def wav_has_audio(path: Path) -> bool:
    """True if the WAV file has at least one audio frame. Guards against the documented
    empty-output hang (say -o on whitespace-only text -> 0 frames -> STT hangs forever)."""
    try:
        with wave.open(str(path), "rb") as w:
            return w.getnframes() > 0
    except (wave.Error, EOFError, FileNotFoundError):
        return False


def synth_say(text: str, out_path: Path, voice: str, config_label: str) -> dict:
    """C1/C2 -- say CLI. Non-incremental (confirmed §6): file exists only atomically at
    process exit, so timing is total-time-to-usable-file, not TTFB.

    Real bug found live 2026-08-15: Class G8's control-character text (`\\x00\\x01...`)
    crashed the *entire harness process* with an uncaught `ValueError: embedded null byte`
    from subprocess.run -- silently discarding every remaining unmeasured item (60 ops lost
    on the first C2 run). synth_kokoro already guarded its call with `except BaseException`;
    this one didn't. Fixed to match, so a bad item fails gracefully instead of killing the run.
    """
    aiff_path = out_path.with_suffix(".aiff")
    t0 = time.time()
    try:
        result = subprocess.run(
            ["say", "-v", voice, "-o", str(aiff_path), text],
            capture_output=True, text=True, timeout=30,
        )
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        return {"config": config_label, "ok": False, "error": f"{type(e).__name__}: {e}",
                "total_s": time.time() - t0}
    total_s = time.time() - t0

    if result.returncode != 0 or not aiff_path.exists() or aiff_path.stat().st_size == 0:
        return {"config": config_label, "ok": False, "error": result.stderr or "empty output", "total_s": total_s}

    subprocess.run(
        ["ffmpeg", "-y", "-i", str(aiff_path), "-ar", "48000", "-ac", "1", str(out_path)],
        capture_output=True, timeout=15,
    )
    aiff_path.unlink(missing_ok=True)

    has_audio = wav_has_audio(out_path)
    return {"config": config_label, "ok": has_audio, "total_s": total_s, "empty_output": not has_audio}


def synth_say_compact(text: str, out_path: Path, voice: str = "Samantha") -> dict:
    """C1 -- say CLI, Compact voice."""
    return synth_say(text, out_path, voice, "C1")


def synth_say_premium(text: str, out_path: Path, voice: str = "Ava (Premium)") -> dict:
    """C2 -- say CLI, Premium voice (the only tier Chirag downloaded -- Ava, not Samantha;
    D10 names Premium specifically as kage's locked fallback tier, see docs §1)."""
    return synth_say(text, out_path, voice, "C2")


KOKORO_MODEL_FILES = {
    "fp32": "kokoro-v1.0.onnx",
    "fp16": "kokoro-v1.0.fp16.onnx",
    "int8": "kokoro-v1.0.int8.onnx",
}
# fp32 is C4 (mechanism-proof config); fp16/int8 are C5 (the RAM/quality tradeoff variants).
KOKORO_CONFIG_LABEL = {"fp32": "C4", "fp16": "C5", "int8": "C5"}


def synth_kokoro(text: str, out_path: Path, kokoro_dir: Path, voice: str = "af_bella",
                 variant: str = "fp32") -> dict:
    """C4/C5 -- Kokoro. Requires PHONEMIZER_ESPEAK_LIBRARY set (the real fix, not just
    `brew install espeak-ng` alone -- see docs §2)."""
    import os
    os.environ["PHONEMIZER_ESPEAK_LIBRARY"] = ESPEAK_LIBRARY
    from kokoro_onnx import Kokoro
    import soundfile as sf

    config_label = f"{KOKORO_CONFIG_LABEL[variant]}/{variant}"
    model_file = kokoro_dir / KOKORO_MODEL_FILES[variant]
    voices_file = kokoro_dir / "voices-v1.0.bin"

    if not text.strip():
        # Kokoro itself may raise or return zero-length output on empty input --
        # handled explicitly rather than discovered as a hang, per the say-CLI lesson above.
        return {"config": config_label, "ok": False, "empty_input": True, "total_s": 0.0}

    t0 = time.time()
    try:
        kokoro = Kokoro(str(model_file), str(voices_file))
        samples, sr = kokoro.create(text, voice=voice, speed=1.0, lang="en-us")
    except BaseException as e:
        return {"config": config_label, "ok": False, "error": f"{type(e).__name__}: {e}",
                "total_s": time.time() - t0}
    total_s = time.time() - t0

    if len(samples) == 0:
        return {"config": config_label, "ok": False, "empty_output": True, "total_s": total_s}

    sf.write(str(out_path), samples, sr)
    return {
        "config": config_label, "ok": True, "total_s": total_s,
        "audio_duration_s": len(samples) / sr, "sample_rate": sr,
        "rtf": (len(samples) / sr) / total_s if total_s > 0 else None,
    }


BACKENDS = {
    "C1": lambda text, out_path, **kw: synth_say_compact(text, out_path),
    "C2": lambda text, out_path, **kw: synth_say_premium(text, out_path),
    "C4": lambda text, out_path, kokoro_dir, **kw: synth_kokoro(text, out_path, kokoro_dir, variant="fp32"),
}

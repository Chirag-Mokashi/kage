"""Slice 0 spike (Cycle 61, decision 3): AX-only vs AX+OCR wall-clock, per app.

Throwaway -- deliverable is a timing answer that decides Slice 2's default, not shipped code.
Reuses kage's real capture primitives directly (observe._read_ax_focused, observe._enable_
electron_ax, vision.ocr_window) rather than reimplementing them, per the pitch's own
composition-not-reinvention design.

v2 (2026-08-18): corrected against two real bugs found while running v1 --
1. v1 never called _enable_electron_ax() before reading AX, unlike kage's real production
   path (observe.py's app-switch handler always calls it first for Electron bundles). Every
   Electron app in v1 showed empty AX as a result -- fixed here, called for any app flagged
   is_electron below.
2. vision.ocr_window() was silently broken on this machine the whole time (CoreImage import
   bug, fixed separately in src/kage/_vision_ocr.py, logged in docs/backlog.md) -- v1's OCR
   numbers were all fast-fail no-ops, not real OCR timing. Fixed at the source; this script
   needed no change for that one.
3. v1's app list (VS Code/Brave/Notion/Slack/Discord) assumed a generic dev machine -- none
   of those five are installed here (checked via `mdfind` 2026-08-18). Replaced with what's
   actually installed, including WhatsApp -- a real Electron app NOT in kage's own
   _ELECTRON_BUNDLES set, a useful edge case.

Launches each target app via `open -a` (real app activation, not synthetic input) and measures
whatever ends up focused after a short settle -- this is a LAUNCH-STATE measurement, not a
deep-interactive-use one; see the caveat printed in the summary.

Run: uv run python scripts/experiments/cycle61_slice0_ocr_latency.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from kage.observe import _ELECTRON_BUNDLES, _enable_electron_ax, _read_ax_focused  # noqa: E402
from kage import vision  # noqa: E402

try:
    from AppKit import NSWorkspace as _NSWorkspace
except ImportError:
    _NSWorkspace = None

RUNS = 3
SETTLE_S = 2.0
BETWEEN_RUNS_S = 0.3

# (display name, launch arg for `open -a`, bundle id, is_electron_for_this_spike)
# is_electron_for_this_spike controls whether _enable_electron_ax() is called first --
# deliberately broader than kage's own _ELECTRON_BUNDLES (WhatsApp isn't in that set).
APPS = [
    ("Safari", "Safari", "com.apple.Safari", False),
    ("Terminal", "Terminal", "com.apple.Terminal", False),
    ("Antigravity", "Antigravity", "com.google.Antigravity", True),
    ("Google Chrome", "Google Chrome", "com.google.Chrome", True),
    ("WhatsApp", "WhatsApp", "com.whatsapp.WhatsApp", True),
]


def _frontmost_pid() -> int | None:
    if _NSWorkspace is None:
        return None
    try:
        return _NSWorkspace.sharedWorkspace().frontmostApplication().processIdentifier()
    except Exception:
        return None


def measure(display_name: str, open_arg: str, bundle: str, is_electron: bool) -> dict:
    result = {
        "app": display_name,
        "bundle": bundle,
        "in_kage_electron_bundles": bundle in _ELECTRON_BUNDLES,
        "treated_as_electron_this_run": is_electron,
        "launch_ok": False,
        "runs": [],
    }
    try:
        subprocess.run(["open", "-a", open_arg], check=True, timeout=5, capture_output=True)
        result["launch_ok"] = True
    except Exception as e:
        result["launch_error"] = f"{type(e).__name__}: {e}"
        return result

    time.sleep(SETTLE_S)
    pid = _frontmost_pid()
    result["frontmost_pid_at_measure"] = pid

    if is_electron and pid is not None:
        _enable_electron_ax(pid)

    for i in range(RUNS):
        t0 = time.time()
        ax_text, window_title, ax_doc = _read_ax_focused()
        ax_s = time.time() - t0

        ocr_s = None
        ocr_len = 0
        ocr_sample = ""
        if pid is not None:
            t1 = time.time()
            ocr_text = vision.ocr_window(pid, budget_ms=3000)
            ocr_s = time.time() - t1
            ocr_len = len(ocr_text)
            ocr_sample = ocr_text[:60]  # short sample only, not full capture -- avoid
            # persisting more real screen content than needed to sanity-check the run

        result["runs"].append({
            "run": i,
            "ax_time_s": round(ax_s, 4),
            "ax_text_len": len(ax_text),
            "ax_text_nonempty": bool(ax_text.strip()),
            "window_title_len": len(window_title),
            "ocr_time_s": round(ocr_s, 4) if ocr_s is not None else None,
            "ocr_text_len": ocr_len,
            "ocr_text_nonempty": bool(ocr_sample.strip()),
        })
        time.sleep(BETWEEN_RUNS_S)
    return result


def summarize(all_results: list[dict]) -> dict:
    rows = []
    for r in all_results:
        if not r["runs"]:
            rows.append({"app": r["app"], "status": "launch_failed", "error": r.get("launch_error")})
            continue
        ax_times = [run["ax_time_s"] for run in r["runs"]]
        ocr_times = [run["ocr_time_s"] for run in r["runs"] if run["ocr_time_s"] is not None]
        ax_nonempty = [run["ax_text_nonempty"] for run in r["runs"]]
        ocr_nonempty = [run["ocr_text_nonempty"] for run in r["runs"]]
        rows.append({
            "app": r["app"],
            "in_kage_electron_bundles": r["in_kage_electron_bundles"],
            "ax_nonempty_any_run": any(ax_nonempty),
            "ax_nonempty_all_runs": all(ax_nonempty),
            "ocr_nonempty_any_run": any(ocr_nonempty),
            "ocr_nonempty_all_runs": all(ocr_nonempty),
            "ax_time_s_min": min(ax_times),
            "ax_time_s_max": max(ax_times),
            "ax_time_s_disagreement": round(max(ax_times) - min(ax_times), 4),
            "ocr_time_s_min": min(ocr_times) if ocr_times else None,
            "ocr_time_s_max": max(ocr_times) if ocr_times else None,
            "ocr_time_s_disagreement": round(max(ocr_times) - min(ocr_times), 4) if ocr_times else None,
        })
    return {"rows": rows}


def main() -> None:
    all_results = []
    for display_name, open_arg, bundle, is_electron in APPS:
        print(f"-- measuring {display_name} --", flush=True)
        r = measure(display_name, open_arg, bundle, is_electron)
        all_results.append(r)
        print(json.dumps(r, indent=2), flush=True)

    summary = summarize(all_results)
    out = {"apps": all_results, "summary": summary}

    out_dir = Path(__file__).resolve().parent / "_results"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / "cycle61_slice0_ocr_latency.json"
    out_path.write_text(json.dumps(out, indent=2))

    print("\n=== SUMMARY ===")
    for row in summary["rows"]:
        print(json.dumps(row))
    print(f"\nSaved to {out_path}")
    print(
        "\nCAVEAT: this measures LAUNCH-STATE focus (whatever's focused ~2s after `open -a`), "
        "not deep interactive use -- an app that focuses nothing meaningful on launch may show "
        "empty AX text here even if it would return real text mid-use. Read *_nonempty_any_run "
        "with that in mind, not as a final verdict on any single app."
    )


if __name__ == "__main__":
    main()

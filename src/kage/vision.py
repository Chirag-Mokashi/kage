"""kage vision — Vision OCR caller. Subprocess-isolated per MF-1 memory-leak invariant."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path


def ocr_window(pid: int, budget_ms: int = 3000) -> str:
    """Return OCR text for frontmost layer-0 window of `pid`. Returns '' on any failure."""
    try:
        from Quartz import (
            CGWindowListCopyWindowInfo,
            kCGNullWindowID,
            kCGWindowLayer,
            kCGWindowListOptionAll,
            kCGWindowNumber,
            kCGWindowOwnerPID,
        )
        windows = CGWindowListCopyWindowInfo(kCGWindowListOptionAll, kCGNullWindowID) or []
        best_wid = None
        max_area = 0
        for w in windows:
            if w.get(kCGWindowOwnerPID) != pid or w.get(kCGWindowLayer, 1) != 0:
                continue
            bounds = w.get("kCGWindowBounds", {})
            area = bounds.get("Width", 0) * bounds.get("Height", 0)
            if area > max_area:
                max_area = area
                best_wid = w.get(kCGWindowNumber)
        if best_wid is None:
            return ""
    except Exception:
        return ""

    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    tmp_path = tmp.name
    tmp.close()

    try:
        capture = subprocess.run(
            ["screencapture", "-l", str(best_wid), "-o", "-x", "-t", "png", tmp_path],
            capture_output=True,
            timeout=5,
        )
        if capture.returncode != 0 or not Path(tmp_path).exists():
            return ""
        result = subprocess.run(
            [sys.executable, "-m", "kage._vision_ocr", tmp_path],
            capture_output=True,
            timeout=budget_ms / 1000,
        )
        return result.stdout.decode("utf-8", errors="replace").strip() if result.returncode == 0 else ""
    except Exception:
        return ""
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

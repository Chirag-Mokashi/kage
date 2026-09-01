#!/usr/bin/env python3
"""Isolated single-call cloud dispatch subprocess -- exists so
self_correcting_pipeline.py can enforce a HARD timeout via subprocess.run's
guaranteed SIGKILL, after an in-process call hung 58+ minutes past its stated
120s timeout with zero visible network connection (2026-08-15, consistent with
a DNS-layer hang that a socket-level timeout doesn't reliably bound)."""
import sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent / "src"))
from kage import cloud as _cloud

req = json.loads(sys.stdin.read())
try:
    text = _cloud._call_cloud(
        req["provider"], req["system"], req["user_msg"], req["cfg"],
        response_format=req.get("response_format"),
    )
    print(json.dumps({"ok": True, "text": text}))
except Exception as e:
    print(json.dumps({"ok": False, "error": str(e)}))

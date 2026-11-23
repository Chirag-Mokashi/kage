#!/usr/bin/env python3
"""What does a failing local-model HTTP call actually raise?

WHY THIS EXISTS
---------------
Cycle 89 slice A fixed `kage ask`'s local-model handler, which caught only
`urllib.error.URLError` and let every other failure escape as a traceback.  The first fix
plan listed exception *types* to add and would have covered 2 of at least 5 real shapes.
The third shape was handed to us by accident: `kage ask` crashed with
`http.client.RemoteDisconnected` at the very line being fixed, while dispatching slice A's
own spec to local Qwen3.

That is why the shipped handler catches `(OSError, http.client.HTTPException)` and then
classifies, rather than enumerating subclasses.  This probe keeps both halves of that
evidence runnable: the live behaviour of `_post_json`, and the class hierarchy that makes
the two base classes the right pair.

Each live case carries its own control, so an empty or surprising result is distinguishable
from a broken probe.

USAGE
    uv run python scripts/probes/probe_ollama_timeout_shapes.py
    uv run python scripts/probes/probe_ollama_timeout_shapes.py --json
Exit 0 = every case behaved as the shipped handler assumes; 1 = a mismatch; 2 = probe broke.

CEILING
-------
`ponytail:` `_classify` below is a hand-maintained MIRROR of the branch order in
`src/kage/cli/commands/ask.py`.  Nothing enforces that they stay in step, so editing the
handler without editing this probe makes the probe assert the old behaviour while still
printing OK.  Upgrade path when that bites: drive the real CLI through `CliRunner` and
assert on its stderr instead of re-implementing the branches -- that is what
`tests/test_cli.py`'s four `test_ask_local_*` cases already do, which is why this probe is
evidence for the *shapes*, not the guard for the *handler*.
"""
import argparse
import http.client
import json
import socket
import sys
import threading
import time
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from kage import http as _http  # noqa: E402

# what the shipped handler in src/kage/cli/commands/ask.py must say for each shape
TIMED_OUT, DROPPED, UNREACHABLE = "timed out", "dropped", "unreachable"


def _classify(exc: BaseException) -> str:
    """Mirror of the shipped handler's branch order. Kept in step by hand -- see ceiling."""
    if isinstance(exc, TimeoutError) or (
        isinstance(exc, urllib.error.URLError) and isinstance(exc.reason, TimeoutError)
    ):
        return TIMED_OUT
    if isinstance(exc, (http.client.HTTPException, ConnectionError)):
        return DROPPED
    return UNREACHABLE


def _stalling_server() -> int:
    """ARRANGE: accepts, reads, never answers -> provokes a READ timeout."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]

    def stall():
        try:
            conn, _ = srv.accept()
            conn.recv(65535)
            time.sleep(10)
            conn.close()
        except Exception:
            pass

    threading.Thread(target=stall, daemon=True).start()
    return port


def _hangup_server() -> int:
    """ARRANGE: accepts, reads, then closes with no response -> RemoteDisconnected."""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]

    def hangup():
        try:
            conn, _ = srv.accept()
            conn.recv(65535)
            conn.close()
        except Exception:
            pass

    threading.Thread(target=hangup, daemon=True).start()
    return port


def _raised_by(url: str, timeout: int) -> BaseException | None:
    try:
        _http._post_json(url, {"a": 1}, timeout=timeout)
        return None
    except BaseException as exc:  # noqa: BLE001 -- classifying it IS the probe
        return exc


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    cases = []

    # --- ACT: live failures through the real _post_json
    live = [
        ("read timeout (accepted, never answered)", f"http://127.0.0.1:{_stalling_server()}/x", 1, TIMED_OUT),
        ("hangup mid-request (accepted, then closed)", f"http://127.0.0.1:{_hangup_server()}/x", 5, DROPPED),
        ("connection refused (nothing listening)", "http://127.0.0.1:1/x", 1, UNREACHABLE),
        ("connect timeout (blackhole address)", "http://10.255.255.1:11434/x", 2, TIMED_OUT),
    ]
    for label, url, timeout, expect in live:
        exc = _raised_by(url, timeout)
        if exc is None:
            cases.append({"case": label, "kind": "live", "ok": False,
                          "note": "no exception raised -- probe target answered unexpectedly"})
            continue
        got = _classify(exc)
        cases.append({
            "case": label, "kind": "live", "exception": type(exc).__name__,
            "reason": type(getattr(exc, "reason", None)).__name__ if isinstance(exc, urllib.error.URLError) else None,
            "classified": got, "expected": expect, "ok": got == expect,
        })

    # --- ACT: the hierarchy that justifies catching those two base classes
    for name, cls in [
        ("urllib.error.URLError", urllib.error.URLError),
        ("TimeoutError", TimeoutError),
        ("http.client.RemoteDisconnected", http.client.RemoteDisconnected),
        ("http.client.IncompleteRead", http.client.IncompleteRead),
        ("http.client.BadStatusLine", http.client.BadStatusLine),
    ]:
        caught = issubclass(cls, (OSError, http.client.HTTPException))
        cases.append({
            "case": f"hierarchy: {name}", "kind": "hierarchy",
            "is_OSError": issubclass(cls, OSError),
            "is_HTTPException": issubclass(cls, http.client.HTTPException),
            "caught_by_shipped_handler": caught, "ok": caught,
        })

    # --- ASSERT
    failures = [c for c in cases if not c["ok"]]
    if args.json:
        print(json.dumps({"cases": cases, "failures": len(failures), "ok": not failures}, indent=2))
    else:
        for c in cases:
            mark = "OK  " if c["ok"] else "FAIL"
            if c["kind"] == "live":
                print(f"  {mark} {c['case']:<44} {c.get('exception','-'):<22} "
                      f"reason={str(c.get('reason')):<22} -> {c.get('classified')} "
                      f"(expected {c.get('expected')})")
            else:
                print(f"  {mark} {c['case']:<44} OSError={c['is_OSError']!s:<6} "
                      f"HTTPException={c['is_HTTPException']!s:<6} caught={c['caught_by_shipped_handler']}")
        print(f"\n  {len(cases) - len(failures)}/{len(cases)} as the shipped handler assumes")
        if failures:
            print("  MISMATCH -- the handler in ask.py and this probe disagree; read both")
    return 1 if failures else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: the probe itself broke, this is not a finding: {exc}", file=sys.stderr)
        sys.exit(2)

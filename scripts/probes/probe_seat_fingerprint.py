#!/usr/bin/env python3
"""Identify every Claude seat on this machine by the only instrument that cannot lie.

WHY THIS EXISTS: folder names and `claude-pool`'s labels have BOTH been exactly
inverted in production -- on 2026-09-29 `claude-pool status` printed
`UNI <- EXHAUSTED` while the exhausted pool was Pro, and reported the
university seat's comfortable headroom under `PRO`. It labels by folder name,
so it cannot detect a swap and reads as healthy while pointing at the wrong
seat. The authoritative fingerprint is the usage response's own limit kinds:

    weekly_all present          ->  Pro seat
    weekly_scoped, no weekly_all ->  university seat

(Pro also carries a weekly_scoped, model-scoped limit, so the first weekly
kind seen is not the seat; measured 2026-11-16.)

Run this BEFORE and AFTER any seat change, and compare. Verifying a switch by
folder name is how this project has been fooled five times.

SECURITY: reads OAuth tokens from the keychain in order to call the usage
endpoint, and NEVER prints, logs or writes token material. Only the derived
seat, the limit kinds and the percentages are shown. It makes one HTTPS request
per usable seat to api.anthropic.com and writes nothing.

Reuses kage's committed helpers rather than re-deriving them -- webapi._claude_slot
is the vendor-matching slot derivation (raw value, NFC-normalised, nothing
stripped; two spellings of one directory give two different slots) and
webapi._seat is the fingerprint. Re-deriving either by hand is how Cycle 83
revision 2 ended up with a rule that would read a different account's credential.

    uv run python scripts/probes/probe_seat_fingerprint.py
    uv run python scripts/probes/probe_seat_fingerprint.py --selfcheck
"""

import argparse
import json
import pathlib
import subprocess
import urllib.error
import urllib.request

from kage import webapi

HOME = pathlib.Path.home()
USAGE_URL = "https://api.anthropic.com/api/oauth/usage"

# config_dir None means "leave CLAUDE_CONFIG_DIR unset", which is NOT the same as
# setting it to ~/.claude: the slot for an explicit ~/.claude is -42f967c7, which
# has never existed on this machine, and Claude Code then reports "not logged in".
SEATS: list[tuple[str, str | None]] = [
    ("default (var unset)", None),
    ("~/.claude-pro", str(HOME / ".claude-pro")),
    ("~/.claude-university", str(HOME / ".claude-university")),
]


def token_state(slot: str) -> tuple[str, str | None]:
    """Distinguish ABSENT from BLANK. claude-pool conflates them and reports
    'no keychain entry' for a present-but-emptied credential, which is false and
    sends a debugger to the wrong place."""
    r = subprocess.run(
        ["security", "find-generic-password", "-s", slot, "-w"],
        capture_output=True, text=True,
    )
    if r.returncode != 0:
        return "ABSENT", None
    try:
        payload = json.loads(r.stdout)["claudeAiOauth"]
    except (ValueError, KeyError):
        return "UNPARSEABLE", None
    tok = payload.get("accessToken") or ""
    if not tok:
        # The entry exists and its expiry metadata may read LIVE while holding
        # nothing. Anything keyed on expiry rather than content calls this usable.
        return "BLANK (husk)", None
    return "USABLE", tok


def fetch_usage(token: str) -> dict:
    req = urllib.request.Request(
        USAGE_URL,
        headers={"Authorization": f"Bearer {token}",
                 "anthropic-beta": "oauth-2025-04-20"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        return {"error": f"HTTP {e.code}"}
    except Exception as e:  # noqa: BLE001 - any transport failure is one honest seam
        return {"error": type(e).__name__}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selfcheck", action="store_true")
    args = ap.parse_args()
    if args.selfcheck:
        return selfcheck()

    print(f"{'config dir':24} {'keychain slot':40} {'credential':14} {'seat':8} limits")
    print("-" * 110)
    seen: dict[str, str] = {}
    for label, cfg in SEATS:
        slot = webapi._claude_slot(cfg)
        state, tok = token_state(slot)
        if tok is None:
            print(f"{label:24} {slot:40} {state:14} {'-':8} -")
            continue
        raw = fetch_usage(tok)
        if "error" in raw:
            print(f"{label:24} {slot:40} {state:14} {'?':8} {raw['error']}")
            continue
        seat = webapi._seat(raw)
        kinds = [e.get("kind") for e in raw.get("limits", []) if isinstance(e, dict)]
        pcts = {e.get("kind"): e.get("percent") for e in raw.get("limits", []) if isinstance(e, dict)}
        print(f"{label:24} {slot:40} {state:14} {seat:8} {kinds}")
        for k, v in pcts.items():
            print(f"{'':24} {'':40} {'':14} {'':8}   {k} = {v}%")
        seen[label] = seat

    print()
    distinct = set(seen.values()) - {"unknown"}
    if len(seen) > 1 and len(distinct) == 1:
        print(f"VERDICT: every readable seat fingerprints as '{distinct.pop()}' -- "
              "there is ONE account behind these folders, so there is no second quota pool.")
    elif distinct:
        print(f"VERDICT: distinct seats present: {sorted(distinct)}")
    else:
        print("VERDICT: no seat could be fingerprinted (no usable credential).")
    print("Compare this output before and after any switch. Folder names are not evidence.")
    return 0


def selfcheck() -> int:
    """Pin the fingerprint logic and the ABSENT/BLANK distinction."""
    assert webapi._seat({"limits": [{"kind": "weekly_scoped"}]}) == "uni"
    assert webapi._seat({"limits": [{"kind": "weekly_all"}]}) == "pro"
    assert webapi._seat({"limits": [{"kind": "session"}]}) == "unknown"
    assert webapi._seat({}) == "unknown"
    # the hint says dict, but the guard exists precisely for callers that ignore it
    assert webapi._seat(None) == "unknown"  # type: ignore[arg-type]
    # session appears alongside the weekly kind; it must not mask the verdict
    assert webapi._seat({"limits": [{"kind": "session"}, {"kind": "weekly_all"}]}) == "pro"
    assert webapi._seat({"limits": [{"kind": "session"}, {"kind": "weekly_scoped"}]}) == "uni"
    # a malformed limits value must not raise
    assert webapi._seat({"limits": "nope"}) == "unknown"

    # the slot rule: raw value, nothing stripped -- a trailing slash is a DIFFERENT slot
    assert webapi._claude_slot(None) == "Claude Code-credentials"
    assert webapi._claude_slot("") == "Claude Code-credentials"
    a = webapi._claude_slot("/Users/mokashi/.claude-pro")
    b = webapi._claude_slot("/Users/mokashi/.claude-pro/")
    assert a != b, "a trailing slash must give a different slot -- do not strip it"
    assert a == "Claude Code-credentials-d1cbf149", a
    assert webapi._claude_slot("/Users/mokashi/.claude-university") == "Claude Code-credentials-43017753"
    assert webapi._claude_slot("/Users/mokashi/.claude") == "Claude Code-credentials-42f967c7"
    # a ~ is not expanded by the vendor, so it must fail closed rather than reach a real slot
    assert webapi._claude_slot("~/.claude-pro") == "Claude Code-credentials-invalid"
    assert webapi._claude_slot(123) == "Claude Code-credentials-invalid"  # type: ignore[arg-type]

    # Deliberately no count. The first version printed a hardcoded "17/17" above
    # sixteen asserts -- the exact hardcoded-verdict defect this repo already
    # records against claude-pool's own `9/9 OK`, shipped in the same commit as
    # the doc that names it. A number nothing computes is a claim, not a result.
    print("selfcheck: all assertions passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

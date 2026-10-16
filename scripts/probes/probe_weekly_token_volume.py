#!/usr/bin/env python3
"""Bucket Claude Code token usage by ISO week, straight from the transcripts.

Written for Cycle 83 §0, which needed the one quantity the pitch had never
measured: does desk work ever push a seat's weekly usage near its ceiling?

READ-ONLY. Deliberately does NOT import kage.claude_usage -- that module
persists an incremental cursor, and running a measurement should not mutate
state. This streams each file and keeps nothing.

LIMITATION, stated because it bounds what this probe can answer:
  ~/.claude-university/projects is a SYMLINK to ~/.claude/projects, so both
  seats write one tree and no record carries a seat field. This yields TOTAL
  volume per week, never per-seat. Do not quote its output as a per-seat
  figure. (claude_usage._claude_dir() is hardcoded to the same single tree and
  has the same blindness.)

CALIBRATION, if you want percentages rather than raw tokens: read the live
percentage from ~/.kage/state/pool-cache.json, note which rolling 7-day window
it covers, and scale. As of 2026-10-15 that sample read 21% weekly over a
window of roughly 4.8M output tokens, implying ~23M output tokens ~= 100%.
That is an ESTIMATE with assumptions -- the real limit is probably weighted by
model and cache class, and cache-read volume dwarfs output volume by ~170x.

  uv run python scripts/probes/probe_weekly_token_volume.py
  uv run python scripts/probes/probe_weekly_token_volume.py --since 2026-09-01
"""

import argparse
import json
import pathlib
from collections import defaultdict
from datetime import datetime

ROOT = pathlib.Path.home() / ".claude" / "projects"


def scan(root: pathlib.Path, since: str):
    weeks: dict = defaultdict(
        lambda: {"out": 0, "in": 0, "cache_r": 0, "cache_w": 0, "turns": 0}
    )
    models: dict = defaultdict(int)
    files = skipped = 0

    for f in root.rglob("*.jsonl"):
        try:
            if datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d") < since:
                continue
        except OSError:
            continue
        files += 1
        try:
            with f.open("r", errors="replace") as fh:
                for line in fh:
                    # cheap prefilter: most lines in a big transcript are not usage records
                    if '"usage"' not in line:
                        continue
                    try:
                        rec = json.loads(line)
                    except ValueError:
                        skipped += 1
                        continue
                    msg = rec.get("message")
                    if not isinstance(msg, dict):
                        continue
                    u = msg.get("usage")
                    if not isinstance(u, dict):
                        continue
                    ts = rec.get("timestamp")
                    if not ts:
                        continue
                    try:
                        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
                    except ValueError:
                        continue
                    y, w, _ = dt.isocalendar()
                    b = weeks[f"{y}-W{w:02d}"]
                    b["out"] += u.get("output_tokens") or 0
                    b["in"] += u.get("input_tokens") or 0
                    b["cache_r"] += u.get("cache_read_input_tokens") or 0
                    b["cache_w"] += u.get("cache_creation_input_tokens") or 0
                    b["turns"] += 1
                    if msg.get("model"):
                        models[msg["model"]] += u.get("output_tokens") or 0
        except OSError:
            continue
    return weeks, models, files, skipped


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-08-01", help="skip files older than this (YYYY-MM-DD)")
    ap.add_argument("--selfcheck", action="store_true")
    args = ap.parse_args()

    if args.selfcheck:
        return selfcheck()

    if not ROOT.is_dir():
        print(f"no transcript tree at {ROOT} -- Claude Code not installed here?")
        return 1

    weeks, models, files, skipped = scan(ROOT, args.since)
    print(f"scanned {files} files modified since {args.since}; {skipped} unparseable lines")
    print("TOTAL across all seats -- this tree is shared, see the module docstring\n")

    hdr = f"{'week':10} {'turns':>7} {'output':>12} {'input':>10} {'cache_read':>14}"
    print(hdr)
    print("-" * len(hdr))
    for k in sorted(weeks):
        b = weeks[k]
        print(f"{k:10} {b['turns']:>7} {b['out']:>12,} {b['in']:>10,} {b['cache_r']:>14,}")

    if weeks:
        peak = max(weeks.items(), key=lambda kv: kv[1]["out"])
        cur = sorted(weeks)[-1]
        lo = min(weeks.items(), key=lambda kv: kv[1]["out"])
        print(f"\npeak output week : {peak[0]}  {peak[1]['out']:,} output tokens, {peak[1]['turns']:,} turns")
        print(f"quietest week    : {lo[0]}  {lo[1]['out']:,}")
        if lo[1]["out"]:
            print(f"swing            : {peak[1]['out'] / lo[1]['out']:.0f}x")
        print(f"current week     : {cur}  {weeks[cur]['out']:,} (may be partial)")
        print("\nA single cached percentage sample taken in a quiet week will understate")
        print("pressure by roughly that swing factor. That error is why this probe exists.")

    if models:
        print("\noutput tokens by model:")
        for m, n in sorted(models.items(), key=lambda kv: -kv[1]):
            print(f"  {m:40} {n:>12,}")
    return 0


def selfcheck() -> int:
    """Smoke test on a synthetic tree. Proves bucketing and the prefilter, not much more."""
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        d = root / "proj"
        d.mkdir()
        rows = [
            # two records in the same ISO week, one in another
            {"timestamp": "2026-09-28T10:00:00Z", "message": {"role": "assistant", "model": "m1",
             "usage": {"output_tokens": 10, "input_tokens": 1, "cache_read_input_tokens": 100}}},
            {"timestamp": "2026-09-29T10:00:00Z", "message": {"role": "assistant", "model": "m1",
             "usage": {"output_tokens": 5, "input_tokens": 2, "cache_read_input_tokens": 0}}},
            {"timestamp": "2026-10-06T10:00:00Z", "message": {"role": "assistant", "model": "m2",
             "usage": {"output_tokens": 7, "input_tokens": 0, "cache_read_input_tokens": 0}}},
            # must be ignored: no usage key at all
            {"timestamp": "2026-10-06T11:00:00Z", "message": {"role": "user", "content": "hi"}},
            # must be ignored: unparseable
        ]
        with (d / "s.jsonl").open("w") as fh:
            for r in rows:
                fh.write(json.dumps(r) + "\n")
            fh.write("{not json\n")

        weeks, models, files, skipped = scan(root, "2026-01-01")
        assert files == 1, files
        assert set(weeks) == {"2026-W40", "2026-W41"}, dict(weeks)
        assert weeks["2026-W40"]["out"] == 15, weeks["2026-W40"]
        assert weeks["2026-W40"]["turns"] == 2, weeks["2026-W40"]
        assert weeks["2026-W40"]["cache_r"] == 100, weeks["2026-W40"]
        assert weeks["2026-W41"]["out"] == 7, weeks["2026-W41"]
        assert models == {"m1": 15, "m2": 7}, dict(models)
        # the user record carries no "usage", so it must not create a turn
        assert sum(b["turns"] for b in weeks.values()) == 3
        # the malformed line is prefiltered out before json.loads, so it is not counted
        assert skipped == 0, skipped

        # a record whose usage is present but not a dict must not crash or count
        with (d / "t.jsonl").open("w") as fh:
            fh.write(json.dumps({"timestamp": "2026-10-06T12:00:00Z",
                                 "message": {"role": "assistant", "usage": "nope"}}) + "\n")
        w2, _, _, _ = scan(root, "2026-01-01")
        assert w2["2026-W41"]["turns"] == 1, w2["2026-W41"]

    print("selfcheck: all assertions passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

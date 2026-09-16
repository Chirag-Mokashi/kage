#!/usr/bin/env python3
"""Pull the most recent Chat-mode assistant answer straight out of kage's own
session_turns table and save it to a file -- no copy-paste, no new server
endpoint or UI needed, since `kage serve` already persists the full response
text for cockpit's own history redraw on reload.

Usage:
    uv run python scripts/probes/save_last_response.py scripts/probes/probe_new_thing.py
    uv run python scripts/probes/save_last_response.py scripts/experiments/experiment_x.py --session-id <id>

Picks the most recently active session by default -- matches cockpit's normal
single-tab usage (the session you were just looking at IS the most recent one).
Always prints a preview; check it before trusting the save, since anything
else chatted in the meantime (a different tab, a follow-up question) would
also land here as "most recent."
"""
import argparse
import pathlib
import re
import sqlite3
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent / "src"))
from kage.cli import DB_PATH

REPO = pathlib.Path(__file__).resolve().parent.parent.parent


def _extract_code(text: str) -> str:
    """First fenced code block if present, else the whole text stripped --
    chat answers often wrap code in prose + a single ```python ... ``` fence
    rather than being pure code top-to-bottom."""
    m = re.search(r"```(?:python)?\n(.*?)```", text, re.DOTALL)
    if m:
        return m.group(1).rstrip() + "\n"
    return text.strip()


def latest_assistant_content(conn: sqlite3.Connection, session_id: str | None) -> tuple[str, str]:
    if session_id is None:
        row = conn.execute(
            "SELECT session_id FROM session_turns WHERE role='assistant' AND deleted=0 ORDER BY ts DESC LIMIT 1"
        ).fetchone()
        if not row:
            raise SystemExit("no assistant turns found in session_turns")
        session_id = row[0]
    row = conn.execute(
        "SELECT content FROM session_turns WHERE session_id=? AND role='assistant' AND deleted=0 ORDER BY idx DESC LIMIT 1",
        (session_id,),
    ).fetchone()
    if not row:
        raise SystemExit(f"no assistant turns found for session {session_id}")
    return session_id, row[0]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", help="Target file path, relative to repo root")
    parser.add_argument("--session-id", default=None, help="Specific session to pull from (default: most recently active)")
    args = parser.parse_args()

    conn = sqlite3.connect(str(DB_PATH))
    session_id, content = latest_assistant_content(conn, args.session_id)
    conn.close()

    script = _extract_code(content)
    target_path = REPO / args.target
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(script)

    print(f"saved {len(script)} chars to {args.target} (session {session_id})")
    print("--- first 5 lines ---")
    print("\n".join(script.splitlines()[:5]))


if __name__ == "__main__":
    main()

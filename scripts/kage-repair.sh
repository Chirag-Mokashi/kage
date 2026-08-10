#!/bin/bash
# kage-repair.sh — kills and restarts `kage serve`.
#
# Fixes the confirmed 502 bug (Cycle 51 triage, 2026-08-05): kage serve is a
# long-lived process, and ChromaDB caches its client per-process. Any write
# from another process (kage remember/forget/reindex, a Librarian approval)
# desyncs the server's cached view, and every chat call after that throws
# ChromaDB's own "Error finding id", surfaced as an unconditional 502.
# Restarting the server is a confirmed, 100% workaround (3/3 clean 200s
# post-restart on a request that 502'd every time before). This script does
# that from the terminal, independent of the cockpit — the whole point, since
# the cockpit itself is what's broken when this happens.
#
# The bearer token does NOT change on restart (serve.py reads serve_token
# from ~/.kage/config.json rather than regenerating it), so your cockpit tab
# keeps working without a refresh.
#
# Usage: ./scripts/kage-repair.sh

set -e

KAGE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG_FILE="$HOME/.kage/serve.log"

echo "Looking for a running kage serve process..."
PIDS=$(pgrep -f "kage serve" || true)

if [ -n "$PIDS" ]; then
    echo "Stopping existing kage serve (PID(s): $PIDS)..."
    kill $PIDS 2>/dev/null || true
    sleep 2
    STILL=$(pgrep -f "kage serve" || true)
    if [ -n "$STILL" ]; then
        echo "Still running, force-killing..."
        kill -9 $STILL 2>/dev/null || true
        sleep 1
    fi
else
    echo "No running kage serve found."
fi

echo "Starting kage serve from $KAGE_DIR..."
cd "$KAGE_DIR"
PYTHONUNBUFFERED=1 nohup uv run kage serve > "$LOG_FILE" 2>&1 &
disown
sleep 3

NEW_PID=$(pgrep -f "kage serve" | head -1 || true)
if [ -z "$NEW_PID" ]; then
    echo "FAILED: kage serve did not start. Check $LOG_FILE"
    exit 1
fi

PORT=$(python3 -c "import json; print(json.load(open('$HOME/.kage/config.json')).get('serve_port', 11435))" 2>/dev/null || echo 11435)
TOKEN=$(python3 -c "import json; print(json.load(open('$HOME/.kage/config.json'))['serve_token'])" 2>/dev/null || echo "")

HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $TOKEN" "http://localhost:$PORT/kage/status" || echo "000")

if [ "$HTTP_CODE" = "200" ]; then
    echo "kage serve is back up and responding (PID $NEW_PID, http $HTTP_CODE)."
    echo "Your cockpit tab does not need a token refresh."
else
    echo "kage serve process started (PID $NEW_PID) but /kage/status returned $HTTP_CODE."
    echo "Check $LOG_FILE for details."
    exit 1
fi

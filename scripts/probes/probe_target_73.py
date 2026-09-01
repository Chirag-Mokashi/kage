import subprocess, json, sys, os

# Ensure kage is on PATH via the harness sandbox
os.environ["PATH"] = os.environ.get("PATH", "")

# Try to schedule a calendar event via propose, then verify it appears in the queue.
# We will NOT automate approve; we will only verify the proposal exists.

try:
    # Propose a calendar event
    propose = subprocess.run(
        ["kage", "calendar", "propose", "--title", "Test Event", "--start", "2026-07-09T14:00:00", "--end", "2026-07-09T15:00:00", "--why", "Automated test"],
        capture_output=True,
        text=True,
        timeout=30,
        input="y\n",
    )
    if propose.returncode != 0:
        raise RuntimeError(f"kage calendar propose failed: {propose.stderr}")

    # Retrieve the proposal queue to verify the proposal exists
    queue = subprocess.run(
        ["kage", "calendar", "queue"],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if queue.returncode != 0:
        raise RuntimeError(f"kage calendar queue failed: {queue.stderr}")

    # Look for the proposal in the queue output
    if "Test Event" not in queue.stdout:
        raise RuntimeError("Proposed event not found in queue output")

    # If we reach here, the proposal exists and was not approved; this is the expected behavior.
    verdict = {"status": "pass", "reason": "Proposal created and visible in queue; approval not automated"}
    print(json.dumps(verdict))
    sys.exit(0)

except Exception as e:
    verdict = {"status": "fail", "reason": str(e)}
    print(json.dumps(verdict))
    sys.exit(1)
import json, subprocess, sys, os, tempfile
from datetime import datetime, timedelta

# Create a temporary folder for kage to use
sandbox_home = os.environ.get("SANDBOX_HOME") or tempfile.mkdtemp(prefix="kage_cal_")
os.environ["HOME"] = sandbox_home

# Ensure kage is initialized
subprocess.run(["kage", "init"], input="y\n", text=True, timeout=60, check=True)

# Pick a future date/time (ensure it's in the future)
now = datetime.now()
future_start = (now + timedelta(days=1)).replace(hour=14, minute=0, second=0, microsecond=0)
future_end = future_start + timedelta(hours=1)

# Build the command with all required fields
cmd = [
    "kage", "calendar", "propose",
    "--title", "Test Meeting",
    "--start", future_start.isoformat(),
    "--end", future_end.isoformat(),
]

# Run the command and capture output
result = subprocess.run(
    cmd,
    input="y\n",
    text=True,
    timeout=60,
    capture_output=True,
)

# Determine verdict
if result.returncode != 0:
    verdict = {"status": "fail", "reason": "kage calendar propose exited non-zero"}
else:
    # Check that stdout contains a proposal id or similar confirmation
    if "proposal" in result.stdout.lower():
        verdict = {"status": "pass", "proposal_id": result.stdout.strip()}
    else:
        verdict = {"status": "fail", "reason": "no proposal confirmation in stdout"}

print(json.dumps(verdict))
sys.exit(0 if verdict["status"] == "pass" else 1)
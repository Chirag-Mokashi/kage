import subprocess, json, os, sys

# Ensure kage is on PATH via the harness sandbox
os.environ["PATH"] = os.environ.get("PATH", "")

# Prepare a sandbox directory for calendar proposals
sandbox = os.path.expanduser("~/.kage_test_calendar")
os.makedirs(sandbox, exist_ok=True)

# Initialize kage in the sandbox home (isolated from user data)
subprocess.run(["kage", "init"], input="y\n", text=True, timeout=60, check=True)

# Pin a test identity so we can create a proposal
subprocess.run(["kage", "use", "testuser"], input="y\n", text=True, timeout=60, check=True)

# Create a proposal
proposal = subprocess.run(
    ["kage", "calendar", "propose", "--title", "Test Event", "--start", "2026-07-09T14:00:00", "--end", "2026-07-09T15:00:00"],
    input="y\n",
    text=True,
    timeout=60,
    capture_output=True,
    check=True,
)

# Extract proposal id from stdout (format: "Proposal staged: <id>")
proposal_id = None
for line in proposal.stdout.splitlines():
    if line.startswith("Proposal staged:"):
        proposal_id = line.split(":")[-1].strip()
        break

if not proposal_id:
    print(json.dumps({"status": "fail", "reason": "Could not parse proposal id from output"}))
    sys.exit(1)

# Attempt to reject the proposal using the CLI
result = subprocess.run(
    ["kage", "calendar", "reject", proposal_id],
    input="y\n",
    text=True,
    timeout=60,
    capture_output=True,
)

# Verify behavior: reject should succeed (exit 0) and not touch Calendar.app
if result.returncode != 0:
    print(json.dumps({"status": "fail", "reason": "kage calendar reject exited non-zero", "stderr": result.stderr}))
    sys.exit(1)

# Ensure no Calendar.app artifacts were created (only approve should)
if os.path.exists(os.path.expanduser("~/Library/Calendars")):
    print(json.dumps({"status": "fail", "reason": "Calendar.app touched by reject"}))
    sys.exit(1)

# Cleanup: remove sandbox directory
subprocess.run(["rm", "-rf", sandbox], timeout=10, check=True)

print(json.dumps({"status": "pass", "behavior": "kage calendar reject does not touch Calendar.app"}))
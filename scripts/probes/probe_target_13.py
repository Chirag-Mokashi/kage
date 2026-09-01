import subprocess, json, os, sys

# Ensure isolated sandbox home is used
home = os.environ.get("HOME")
if not home or home == os.path.expanduser("~"):
    sys.exit(1)

# Initialize kage to ensure a clean state
subprocess.run(["kage", "init"], input="y\n", text=True, timeout=60)

# Set a test identity so --auto routing is deterministic
subprocess.run(["kage", "use", "test-auto-provider", "--yes"], input="y\n", text=True, timeout=60)

# Save a note so --auto has something to route
subprocess.run(["kage", "remember", "Test note for auto provider routing"], input="y\n", text=True, timeout=60)

# Attempt to run `kage ask --auto --provider X` where X is a non-existent provider
# Expected: kage should reject this mutually-exclusive combination and exit non-zero
proc = subprocess.run(
    ["kage", "ask", "--auto", "--provider", "nonexistent-provider-xyz", "What is this?"],
    input="y\n",
    text=True,
    timeout=60,
    capture_output=True,
)

# Determine verdict
if proc.returncode != 0 and ("mutually-exclusive" in proc.stderr.lower() or "cannot specify both" in proc.stderr.lower()):
    verdict = {"status": "pass", "reason": "kage correctly rejected mutually-exclusive --auto and --provider flags"}
else:
    verdict = {
        "status": "fail",
        "returncode": proc.returncode,
        "stderr": proc.stderr,
        "reason": "kage did not reject mutually-exclusive --auto and --provider flags as expected",
    }

print(json.dumps(verdict))
sys.exit(0 if verdict["status"] == "pass" else 1)
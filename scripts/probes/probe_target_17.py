import json, subprocess, sys, os

# Ensure we have a clean kage instance in the sandbox home
os.environ["HOME"] = os.environ.get("SANDBOX_HOME", os.path.expanduser("~/.kage-sandbox"))

# Initialize kage in the sandbox
subprocess.run(["kage", "init"], timeout=60, check=True)

# Create a test note so there is something to search
subprocess.run(
    ["kage", "remember", "--yes", "This is a test note about Python programming"],
    timeout=60,
    check=True,
)

# Run kage ask with a non-existent project
result = subprocess.run(
    ["kage", "ask", "--project", "nonexistent-project", "test"],
    timeout=60,
    capture_output=True,
    text=True,
)

# Determine verdict
if result.returncode != 0:
    verdict = {"status": "fail", "reason": "kage ask exited non-zero unexpectedly"}
else:
    # Check that the response is reasonable for an empty result set
    stdout = result.stdout.lower()
    if "no notes found" in stdout or "no memories" in stdout or "no matches" in stdout:
        verdict = {"status": "pass", "reason": "kage handled empty result set correctly"}
    else:
        verdict = {
            "status": "fail",
            "reason": "kage did not indicate empty result set clearly in stdout",
        }

print(json.dumps(verdict))
sys.exit(0 if verdict["status"] == "pass" else 1)
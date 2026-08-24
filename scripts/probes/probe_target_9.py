import subprocess, json, sys, os

# Ensure we have a clean kage instance in the sandbox
subprocess.run(["kage", "init"], input="y\n", text=True, timeout=60)

# Attempt to ask a question using cloud provider when none is configured
result = subprocess.run(
    ["kage", "ask", "--cloud", "What is the meaning of life?"],
    input="y\n",
    text=True,
    timeout=60,
    capture_output=True,
)

# Determine verdict
if result.returncode != 0 and (
    "cloud_provider" in result.stderr.lower()
    or "no cloud provider configured" in result.stderr.lower()
):
    verdict = {"status": "pass", "message": "kage correctly rejects --cloud when no provider is configured"}
else:
    verdict = {
        "status": "fail",
        "message": "kage did not reject --cloud without a configured provider",
        "returncode": result.returncode,
        "stderr": result.stderr,
    }

print(json.dumps(verdict))
sys.exit(0 if verdict["status"] == "pass" else 1)
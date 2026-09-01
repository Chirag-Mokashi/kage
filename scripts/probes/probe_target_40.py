import subprocess, json, os, sys

# Initialize kage in the sandbox home
subprocess.run(["kage", "init"], timeout=60, text=True, input="y\n", capture_output=True)

# Remember a test note
remember = subprocess.run(
    ["kage", "remember", "wall-test-a", "--project", "kage-wall-test-a", "--yes"],
    timeout=60,
    text=True,
    input="y\n",
    capture_output=True,
)

# Ask about the note using the same project context
ask = subprocess.run(
    ["kage", "ask", "--project", "kage-wall-test-a", "wall-test-a"],
    timeout=60,
    text=True,
    input="y\n",
    capture_output=True,
)

# Determine verdict
if ask.returncode != 0:
    verdict = {"status": "fail", "reason": "ask failed", "stderr": ask.stderr}
    print(json.dumps(verdict))
    sys.exit(1)

if "wall-test-a" not in ask.stdout:
    verdict = {"status": "fail", "reason": "answer does not contain expected text", "stdout": ask.stdout}
    print(json.dumps(verdict))
    sys.exit(1)

verdict = {"status": "pass"}
print(json.dumps(verdict))
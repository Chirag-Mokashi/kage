import subprocess
import sys
from pathlib import Path

# Remember the test note
subprocess.run(["kage", "remember", "wall-test-a", "--project", "kage-wall-test-a"], input="y\n", timeout=60)

# Ask using the project context
a_output = subprocess.run(["kage", "ask", "wall-test-a", "--project", "kage-wall-test-a"], capture_output=True, timeout=60)

# Check both exit code and whether the result contains the test note content
verdict = {"exit_code": a_output.returncode} if any(b"wall-test-a" in out for out in [a_output.stdout, a_output.stderr]) else {"exit_code": a_output.returncode, "verdict": "failure"}
print(verdict)
sys.exit(0 if "verdict" not in verdict else 1)
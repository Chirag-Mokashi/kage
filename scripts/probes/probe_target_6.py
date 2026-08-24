import subprocess, json, sys

try:
    result = subprocess.run(
        ["kage", "ask", ""],
        input="y\n",
        text=True,
        timeout=60,
        capture_output=True,
    )
except subprocess.TimeoutExpired:
    print(json.dumps({"verdict": "fail", "reason": "kage ask timed out"}))
    sys.exit(1)

if result.returncode == 0:
    print(json.dumps({"verdict": "fail", "reason": "kage accepted empty question without error"}))
    sys.exit(1)

if "Question cannot be empty" in result.stderr or "empty" in result.stderr.lower():
    print(json.dumps({"verdict": "pass", "reason": "kage correctly rejected empty question"}))
    sys.exit(0)

print(json.dumps({"verdict": "fail", "reason": "kage rejected empty question with unexpected message", "stderr": result.stderr}))
sys.exit(1)
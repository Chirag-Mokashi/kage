import subprocess, sys, json

try:
    result = subprocess.run(
        ["kage", "ask", ""],
        input="y\n",
        timeout=60,
        capture_output=True,
        text=True,
    )
except subprocess.TimeoutExpired:
    print(json.dumps({"verdict": "fail", "reason": "kage ask timed out"}))
    sys.exit(1)

if result.returncode == 0:
    print(json.dumps({"verdict": "fail", "reason": "kage accepted empty question"}))
    sys.exit(1)

if "Usage:" in result.stdout or "Usage:" in result.stderr:
    print(json.dumps({"verdict": "fail", "reason": "kage printed usage instead of error"}))
    sys.exit(1)

if "Error" in result.stderr or "error" in result.stderr.lower():
    print(json.dumps({"verdict": "pass", "reason": "kage correctly rejected empty question"}))
    sys.exit(0)

print(json.dumps({"verdict": "fail", "reason": "kage did not produce a clear error for empty question"}))
sys.exit(1)
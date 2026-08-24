import subprocess, sys, json

try:
    result = subprocess.run(
        ["kage", "ask", "--cloud", "--provider", "gemini-3-5-flash", "what is 2+2"],
        input="y\n",
        timeout=60,
        capture_output=True,
        text=True,
    )
except Exception as e:
    print(json.dumps({"code": "E_SUBPROCESS", "message": str(e)}))
    sys.exit(1)

if result.returncode == 0:
    print(json.dumps({"verdict": "fail", "reason": "Command unexpectedly succeeded"}))
    sys.exit(1)

if "Unreachable provider" in result.stderr or "gemini-3-5-flash" in result.stderr:
    print(json.dumps({"verdict": "pass", "reason": "kage correctly rejects unreachable provider"}))
    sys.exit(0)

print(json.dumps({"verdict": "fail", "reason": "Unexpected error or missing expected message"}))
print(result.stderr, file=sys.stderr)
sys.exit(1)
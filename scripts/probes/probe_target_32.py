import subprocess, json, sys

try:
    result = subprocess.run(
        ["kage", "ask", "--cloud", "--provider", "openrouter-claude", "what is 2+2"],
        input="y\n",
        text=True,
        capture_output=True,
        timeout=60,
    )
except Exception as e:
    print(json.dumps({"verdict": "fail", "reason": f"subprocess failed: {e}"}))
    sys.exit(1)

if result.returncode == 0:
    print(json.dumps({"verdict": "fail", "reason": "kage accepted an unreachable provider and returned success"}))
    sys.exit(1)

if "unreachable" in result.stderr.lower() or "unknown provider" in result.stderr.lower() or "no such option" in result.stderr.lower():
    print(json.dumps({"verdict": "pass", "reason": "kage correctly rejected the unreachable provider with an error message"}))
else:
    print(json.dumps({"verdict": "fail", "reason": "kage returned non-zero but did not emit a recognizable error about the provider being unreachable"}))
    sys.exit(1)
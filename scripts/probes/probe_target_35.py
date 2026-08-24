import subprocess, sys, json

try:
    result = subprocess.run(
        ["kage", "ask", "--cloud", "--provider", "claude", "what is 2+2"],
        input="y\n",
        text=True,
        timeout=60,
        capture_output=True,
    )
except Exception as e:
    print(json.dumps({"verdict": "fail", "reason": f"CLI invocation crashed: {e}"}), flush=True)
    sys.exit(1)

if result.returncode != 0:
    print(json.dumps({"verdict": "pass", "reason": "kage correctly rejected invalid provider name"}), flush=True)
    sys.exit(0)

output = result.stdout + result.stderr
if "claude-sonnet" in output.lower() or "unknown provider" in output.lower():
    print(json.dumps({"verdict": "pass", "reason": "kage rejected the malformed provider name"}), flush=True)
    sys.exit(0)

print(json.dumps({"verdict": "fail", "reason": "kage accepted invalid provider name without error"}), flush=True)
sys.exit(1)
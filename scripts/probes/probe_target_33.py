import subprocess, sys, json

try:
    result = subprocess.run(
        ["kage", "ask", "--cloud", "--provider", "openrouter-qwen3", "what is 2+2"],
        timeout=60,
        input="y\n",
        text=True,
        capture_output=True,
    )
except Exception as e:
    print(json.dumps({"verdict": "fail", "reason": f"CLI invocation failed: {e}"}))
    sys.exit(1)

if result.returncode != 0:
    print(json.dumps({"verdict": "fail", "reason": "kage exited non-zero unexpectedly"}))
    sys.exit(1)

output = result.stdout.lower()
if "2+2" in output and "4" in output:
    print(json.dumps({"verdict": "pass", "reason": "kage responded correctly to cloud ask with openrouter-qwen3"}))
else:
    print(json.dumps({"verdict": "fail", "reason": "kage output did not contain expected answer for 2+2"}))
    sys.exit(1)
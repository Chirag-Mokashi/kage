import subprocess, json, sys

try:
    r = subprocess.run(
        ["kage", "ask", "--cloud", "--provider", "openrouter-qwen3", "what is 2+2"],
        input="y\n",
        timeout=60,
        capture_output=True,
        text=True,
    )
except Exception as e:
    print(json.dumps({"code": 1, "message": f"subprocess failed: {e}"}))
    sys.exit(1)

if r.returncode != 0:
    print(json.dumps({"code": 0, "message": "kage correctly rejected the unreachable provider"}))
    sys.exit(0)

print(json.dumps({"code": 1, "message": "kage accepted an unreachable provider"}))
sys.exit(1)
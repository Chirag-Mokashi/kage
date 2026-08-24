import subprocess, sys, json

try:
    r = subprocess.run(
        ["kage", "ask", "--auto", "--provider", "openai"],
        input="y\n",
        timeout=60,
        capture_output=True,
        text=True,
    )
except Exception as e:
    print(json.dumps({"verdict": "fail", "reason": f"subprocess error: {e}"}))
    sys.exit(1)

if r.returncode != 0:
    print(json.dumps({"verdict": "pass", "reason": "kage correctly rejected mutually exclusive --auto and --provider flags"}))
    sys.exit(0)
else:
    print(json.dumps({"verdict": "fail", "reason": "kage accepted mutually exclusive flags without error"}))
    sys.exit(1)
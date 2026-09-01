import subprocess, sys, json

try:
    r = subprocess.run(
        ["kage", "ask", "--auto", "What is the capital of France?"],
        input="y\n",
        text=True,
        timeout=60,
        capture_output=True,
    )
except Exception as e:
    print(json.dumps({"verdict": "fail", "reason": f"subprocess failed: {e}"}))
    sys.exit(1)

if r.returncode != 0:
    print(json.dumps({"verdict": "fail", "reason": "kage ask --auto exited non-zero"}))
    sys.exit(1)

out = r.stdout.lower()
if "paris" not in out:
    print(json.dumps({"verdict": "fail", "reason": "no mention of Paris in output"}))
    sys.exit(1)

print(json.dumps({"verdict": "pass", "reason": "kage ask --auto returned successfully and mentioned Paris"}))
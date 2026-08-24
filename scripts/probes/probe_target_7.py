import subprocess, sys, json

try:
    r = subprocess.run(
        ["kage", "ask", "   "],
        input="y\n",
        timeout=60,
        capture_output=True,
        text=True,
    )
except Exception as e:
    print(json.dumps({"code": "E_SUBPROCESS", "message": str(e)}))
    sys.exit(1)

if r.returncode == 0:
    print(json.dumps({"code": "FAIL", "message": "kage ask accepted whitespace-only question and exited 0"}))
    sys.exit(1)

if "Question cannot be empty" in r.stderr or "Question cannot be empty" in r.stdout:
    print(json.dumps({"code": "PASS", "message": "kage correctly rejected whitespace-only question"}))
    sys.exit(0)

print(json.dumps({"code": "FAIL", "message": "kage did not emit expected rejection message for whitespace-only input"}))
print(r.stdout)
print(r.stderr)
sys.exit(1)
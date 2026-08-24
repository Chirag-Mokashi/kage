import subprocess, json, sys

try:
    r = subprocess.run(
        ["kage", "ask", "--auto", "--cloud", "anything"],
        input="y\n",
        timeout=60,
        capture_output=True,
        text=True,
    )
except Exception as e:
    print(json.dumps({"verdict": "fail", "reason": f"subprocess failed: {e}"}))
    sys.exit(1)

if r.returncode == 0:
    print(json.dumps({"verdict": "fail", "reason": "kage ask --auto --cloud should reject mutually-exclusive flags"}))
    sys.exit(1)

if "mutually-exclusive" not in r.stderr and "mutually-exclusive" not in r.stdout:
    print(json.dumps({"verdict": "fail", "reason": "kage did not emit a mutually-exclusive error message"}))
    sys.exit(1)

print(json.dumps({"verdict": "pass", "reason": "kage correctly rejected mutually-exclusive flags"}))
import subprocess, sys, json

try:
    p = subprocess.run(
        ["kage", "ask", "--auto", "--cloud", "anything"],
        input="y\n",
        text=True,
        timeout=60,
        capture_output=True,
    )
except subprocess.TimeoutExpired:
    print(json.dumps({"code":"TIMEOUT","message":"kage ask --auto --cloud timed out"}))
    sys.exit(1)

if p.returncode == 0:
    print(json.dumps({"code":"UNEXPECTED_SUCCESS","message":"kage ask --auto --cloud succeeded when it should have failed"}))
    sys.exit(1)

out = p.stdout + p.stderr
if "mutually exclusive" in out.lower():
    verdict = {"code":"PASS","message":"kage correctly rejected mutually exclusive flags --auto and --cloud"}
    print(json.dumps(verdict))
    sys.exit(0)
else:
    print(json.dumps({"code":"WRONG_ERROR","message":"kage rejected --auto --cloud but did not mention mutual exclusivity"}))
    sys.exit(1)
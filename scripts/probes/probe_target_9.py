import subprocess, sys, json

try:
    r = subprocess.run(
        ["kage", "ask", "--cloud", "--no-sources", "dummy"],
        input="y\n",
        timeout=60,
        capture_output=True,
        text=True,
    )
except Exception as e:
    print(json.dumps({"verdict": "fail", "reason": f"subprocess failed: {e}"}))
    sys.exit(1)

if r.returncode == 0:
    print(json.dumps({"verdict": "fail", "reason": "kage ask --cloud succeeded unexpectedly"}))
    sys.exit(1)

if "--provider" not in r.stderr and "cloud_provider" not in r.stderr:
    print(json.dumps({"verdict": "fail", "reason": "kage did not mention --provider or cloud_provider in error"}))
    sys.exit(1)

print(json.dumps({"verdict": "pass", "reason": "kage correctly rejected missing cloud_provider"}))
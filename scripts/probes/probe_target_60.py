import subprocess, sys, json

try:
    result = subprocess.run(
        ["kage", "sensitive", "scan"],
        capture_output=True,
        text=True,
        input="",
        timeout=30,
    )
except Exception as e:
    print(json.dumps({"code": 3, "message": f"subprocess failed: {e}"}))
    sys.exit(1)

if result.returncode == 0 and "Usage:" not in result.stdout and "Usage:" not in result.stderr:
    verdict = {
        "code": 0,
        "message": "kage sensitive scan accepted no arguments as expected",
    }
    print(json.dumps(verdict))
    sys.exit(0)
else:
    verdict = {
        "code": 2,
        "message": "kage sensitive scan did not accept no arguments correctly",
    }
    print(json.dumps(verdict))
    sys.exit(2)
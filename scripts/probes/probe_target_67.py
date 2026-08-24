import json
import subprocess
import sys

def test_calendar_propose_invalid_date():
    cmd = ["kage", "calendar", "propose", "garbage"]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        print(json.dumps({"status": "error", "reason": "timeout"}))
        sys.exit(1)

    if result.returncode != 0:
        print(json.dumps({"status": "pass", "reason": "CLI rejected invalid date with non-zero exit"}))
        sys.exit(0)
    else:
        print(json.dumps({"status": "fail", "reason": "CLI accepted invalid date with zero exit", "stdout": result.stdout, "stderr": result.stderr}))
        sys.exit(1)

test_calendar_propose_invalid_date()
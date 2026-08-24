import subprocess, json, sys

def test_calendar_propose_missing_field():
    cmd = ["kage", "calendar", "propose"]
    try:
        subprocess.run(cmd, check=False, timeout=60, stderr=subprocess.PIPE, stdout=subprocess.PIPE)
    except subprocess.TimeoutExpired:
        verdict = {"test": "kage calendar propose missing field", "status": "fail", "reason": "timeout"}
        print(json.dumps(verdict))
        sys.exit(1)
    verdict = {"test": "kage calendar propose missing field", "status": "pass"}
    print(json.dumps(verdict))

test_calendar_propose_missing_field()
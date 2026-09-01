import subprocess, json, sys
def test():
    cmd = ["kage", "calendar", "propose", "--title", "Test", "--start", "not-a-date", "--end", "2026-07-09T15:00:00"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except Exception as e:
        print(json.dumps({"verdict": "FAIL", "msg": f"subprocess error: {e}"}))
        sys.exit(1)
    if r.returncode == 0:
        print(json.dumps({"verdict": "FAIL", "msg": "accepted garbage start date (exit 0)"}))
        sys.exit(1)
    stderr = r.stderr or ""
    combined = (r.stdout + "\n" + stderr).lower()
    if "date" in combined or "format" in combined or "invalid" in combined or "parse" in combined:
        print(json.dumps({"verdict": "PASS", "msg": f"kage rejected invalid start date with error. stderr: {stderr[:200]}"}))
    else:
        print(json.dumps({"verdict": "FAIL", "msg": f"No clear error about date format. stderr: {stderr[:200]}"}))
        sys.exit(1)
if __name__ == "__main__":
    test()
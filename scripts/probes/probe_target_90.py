import subprocess, json, sys

def test_kage_status():
    cmd = ["kage", "status"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except Exception as e:
        return {"status": "error", "message": str(e)}
    if proc.returncode != 0:
        return {"status": "error", "message": proc.stderr}
    lines = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
    if not lines:
        return {"status": "error", "message": "no output"}
    return {"status": "ok", "output_lines": lines}

verdict = test_kage_status()
print(json.dumps(verdict))
sys.exit(0 if verdict["status"] == "ok" else 1)
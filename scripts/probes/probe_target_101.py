import subprocess, json, sys

def run_kage_arm_auth():
    try:
        p = subprocess.run(["kage", "arm", "auth"], timeout=60, capture_output=True, text=True)
    except Exception as e:
        return {"status": "error", "exception": str(e)}
    return {"status": "ok", "returncode": p.returncode, "stdout": p.stdout, "stderr": p.stderr}

v = run_kage_arm_auth()
print(json.dumps(v))
sys.exit(0 if v["status"] == "ok" else 1)
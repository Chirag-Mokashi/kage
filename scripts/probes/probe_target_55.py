import subprocess, json, sys

def run_kage_doctor():
    try:
        res = subprocess.run(["kage", "doctor"], capture_output=True, text=True, timeout=60)
    except Exception as e:
        return {"status": "fail", "reason": f"subprocess failed: {e}"}
    lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
    checks = []
    for ln in lines:
        if "..." in ln:
            name = ln.split("...")[0].strip()
            status = ln.split("...")[-1].strip()
            if status == "PASS":
                checks.append({"name": name, "status": "pass"})
            elif status == "FAIL":
                reason = ln.split("FAIL:")[-1].strip()
                checks.append({"name": name, "status": "fail", "reason": reason})
            else:
                checks.append({"name": name, "status": "unknown"})
    return {"status": "pass" if all(c["status"] == "pass" for c in checks) else "fail", "checks": checks}

if __name__ == "__main__":
    verdict = run_kage_doctor()
    print(json.dumps(verdict))
    sys.exit(0 if verdict["status"] == "pass" else 1)
import subprocess, json, sys

r = lambda cmd, **kw: subprocess.run(["kage"] + cmd, input="y\n", timeout=60, capture_output=True, text=True, **kw)
v = {"pass": True, "steps": []}

try:
    a = r(["use", "test_identity/project"])
    v["steps"].append({"cmd": "kage use test_identity/project", "stdout": a.stdout, "stderr": a.stderr, "rc": a.returncode})
    if a.returncode != 0:
        raise Exception("use failed")

    b = r(["where"])
    v["steps"].append({"cmd": "kage where", "stdout": b.stdout, "stderr": b.stderr, "rc": b.returncode})
    if b.returncode != 0:
        raise Exception("where failed")

    if "test_identity/project" not in b.stdout:
        raise Exception("context not shown in output")

except Exception as e:
    v["pass"] = False
    v["error"] = str(e)

print(json.dumps(v))
sys.exit(0 if v["pass"] else 1)
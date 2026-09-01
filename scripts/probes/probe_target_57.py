import subprocess, json, sys
r = subprocess.run(["kage", "status"], capture_output=True, text=True, input="y\n", timeout=60)
out = r.stdout + r.stderr
labels = ["Identity", "Project", "Notes", "Index"]
found = {l: (l.lower() in out.lower()) for l in labels}
present = [l for l, v in found.items() if v]
verdict = "PASS" if r.returncode == 0 and len(present) >= 2 else "FAIL"
result = {"target": 57, "command": "kage status", "exit_code": r.returncode, "labels_checked": labels, "labels_found": found, "present_count": len(present), "verdict": verdict}
print(json.dumps(result, indent=2))
sys.exit(0 if verdict == "PASS" else 1)
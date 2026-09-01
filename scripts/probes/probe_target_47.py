import subprocess, json, sys

result = subprocess.run(["kage", "identity", "list"], capture_output=True, text=True, timeout=60)
lines = result.stdout.strip().splitlines()
entries = []
for line in lines[1:]:
    parts = line.split(maxsplit=3)
    if len(parts) < 4:
        continue
    id_, name, active, proj = parts
    try:
        entries.append({"id": id_, "name": name, "active": active == "true", "project_count": int(proj)})
    except ValueError:
        entries.append({"id": id_, "name": name, "active": active == "true", "project_count": None})

verdict = {"entries": entries, "ok": all(e["project_count"] is not None for e in entries)}
print(json.dumps(verdict))
sys.exit(0 if verdict["ok"] else 1)
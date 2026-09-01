import subprocess, json, re, uuid

label = "t63_" + uuid.uuid4().hex[:8]
value = "roundtrip_" + uuid.uuid4().hex[:8]
obs = {}

def kg(args):
    return subprocess.run(["kage"] + args, input="y\n", capture_output=True, text=True, timeout=60)

before = kg(["allow", "list"])
obs["before_has_value"] = value in before.stdout

add = kg(["allow", "add", label, value])
obs["add_rc"] = add.returncode

after_add = kg(["allow", "list"])
obs["after_add_has_value"] = value in after_add.stdout

entry_id = None
for line in after_add.stdout.splitlines():
    if value in line:
        m = re.search(r'\b([0-9a-fA-F-]{4,})\b', line)
        if m:
            entry_id = m.group(1)
        break
obs["entry_id"] = entry_id

removed_rc = None
if entry_id:
    rm = kg(["allow", "remove", entry_id])
    removed_rc = rm.returncode
obs["remove_rc"] = removed_rc

after_rm = kg(["allow", "list"])
obs["after_remove_has_value"] = value in after_rm.stdout

ok = (
    add.returncode == 0
    and not obs["before_has_value"]
    and obs["after_add_has_value"]
    and entry_id is not None
    and removed_rc == 0
    and not obs["after_remove_has_value"]
)

if obs["after_remove_has_value"] and entry_id:
    kg(["allow", "remove", entry_id])

verdict = {"target": 63, "verdict": "PASS" if ok else "FAIL", "label": label, "value": value, "observations": obs}
print(json.dumps(verdict, indent=2))
raise SystemExit(0 if ok else 1)
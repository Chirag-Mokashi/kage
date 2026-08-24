import subprocess, json, uuid

fake_id = "note-" + uuid.uuid4().hex[:12]

def forget(nid):
    return subprocess.run(["kage", "forget", nid], capture_output=True, text=True, input="y\n", timeout=60)

r1 = forget(fake_id)
r2 = forget(fake_id)

out1 = (r1.stdout + r1.stderr).strip()
out2 = (r2.stdout + r2.stderr).strip()

idempotent = (r1.returncode == r2.returncode) and (out1 == out2)
mentions_id = fake_id in out1 or "not found" in out1.lower() or "no note" in out1.lower() or "unknown" in out1.lower()
no_traceback = "Traceback" not in out1 and "Traceback" not in out2

verdict = {
    "target": 49,
    "fake_id": fake_id,
    "first_returncode": r1.returncode,
    "second_returncode": r2.returncode,
    "first_output": out1[:400],
    "second_output": out2[:400],
    "idempotent_same_result": idempotent,
    "error_references_id_or_missing": mentions_id,
    "no_unhandled_traceback": no_traceback,
    "pass": idempotent and no_traceback,
}
print(json.dumps(verdict, indent=2))
raise SystemExit(0 if verdict["pass"] else 1)
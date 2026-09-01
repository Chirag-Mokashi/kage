import subprocess, json, os, sqlite3, sys, time

MARK = f"roundtrip-test-{int(time.time())}"
DB = os.path.expanduser("~/.kage/indexes/kage.db")

def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60, **kw)

result = {"marker": MARK, "steps": {}, "verdict": "FAIL"}

r1 = run(["kage", "remember", MARK, "-y"], input="y\n")
result["steps"]["remember_rc"] = r1.returncode

note_id = None
try:
    con = sqlite3.connect(DB)
    for mid, cp in con.execute("SELECT id, content_path FROM memories ORDER BY created_at DESC LIMIT 20"):
        p = os.path.join(os.path.expanduser("~/.kage"), cp)
        try:
            if MARK in open(p, encoding="utf-8").read():
                note_id = mid
                break
        except OSError:
            continue
    con.close()
except Exception as e:
    result["steps"]["db_error"] = str(e)
result["steps"]["note_id"] = note_id

r2 = run(["kage", "recall", MARK], input="y\n")
found_before = MARK in r2.stdout
result["steps"]["found_before"] = found_before

if note_id:
    r3 = run(["kage", "forget", note_id, "-y"], input="y\n")
    result["steps"]["forget_rc"] = r3.returncode

r4 = run(["kage", "recall", MARK], input="y\n")
found_after = MARK in r4.stdout
result["steps"]["found_after"] = found_after

if note_id and found_before and not found_after:
    result["verdict"] = "PASS"

print(json.dumps(result, indent=2))
sys.exit(0 if result["verdict"] == "PASS" else 1)

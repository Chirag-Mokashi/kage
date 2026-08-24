import subprocess, json, sqlite3, os, sys, time

DB = os.path.expanduser("~/.kage/indexes/kage.db")

def run(cmd, **kw):
    kw.setdefault("input", "y\n")
    kw.setdefault("timeout", 120)
    kw.setdefault("capture_output", True)
    kw.setdefault("text", True)
    return subprocess.run(cmd, **kw)

def chunk_count():
    if not os.path.exists(DB):
        return None
    try:
        c = sqlite3.connect(DB)
        n = c.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        c.close()
        return n
    except Exception as e:
        return "err:%s" % e

obs = {}
tag = "reindex-probe-%d" % int(time.time())
r = run(["kage", "remember", "--project", tag, "-y", "Probe note for reindex force behavior test."])
obs["remember_rc"] = r.returncode

r1 = run(["kage", "reindex"])
obs["plain1_rc"] = r1.returncode
obs["plain1_out"] = (r1.stdout + r1.stderr).strip()[-300:]
after_plain1 = chunk_count()

r2 = run(["kage", "reindex"])
obs["plain2_rc"] = r2.returncode
obs["plain2_out"] = (r2.stdout + r2.stderr).strip()[-300:]
after_plain2 = chunk_count()

r3 = run(["kage", "reindex", "--force"])
obs["force_rc"] = r3.returncode
obs["force_out"] = (r3.stdout + r3.stderr).strip()[-300:]
after_force = chunk_count()

obs["chunks_after_plain1"] = after_plain1
obs["chunks_after_plain2"] = after_plain2
obs["chunks_after_force"] = after_force

o1 = obs["plain1_out"].lower()
o2 = obs["plain2_out"].lower()
of = obs["force_out"].lower()

plain_idempotent = ("0" in o2) or ("no" in o2) or ("nothing" in o2) or ("pending" in o2)
force_reembeds = isinstance(after_force, int) and after_force > 0 and (of != o2)
rc_ok = all(obs[k] == 0 for k in ("remember_rc", "plain1_rc", "plain2_rc", "force_rc"))

difference_holds = rc_ok and (of != o2 or after_force != after_plain2 or force_reembeds)

verdict = "PASS" if (rc_ok and (obs["force_out"] != obs["plain2_out"] or force_reembeds)) else "FAIL"

result = {
    "target": 89,
    "description": "kage reindex --force vs plain reindex behavioral difference",
    "verdict": verdict,
    "difference_observed": difference_holds,
    "observations": obs,
}
print(json.dumps(result, indent=2))
sys.exit(0 if verdict == "PASS" else 1)
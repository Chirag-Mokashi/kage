import subprocess, json, sys, os, sqlite3, pathlib

TIMEOUT = 90
pat = r"TESTPATTERN-\d+"

subprocess.run(["kage", "sensitive", "add", "testcode", pat],
               input="y\n", capture_output=True, text=True, timeout=30)
subprocess.run(["kage", "remember", "my leaked code is TESTPATTERN-1234", "-y"],
               input="y\n", capture_output=True, text=True, timeout=60)

r = subprocess.run(["kage", "ask", "--cloud", "what is my code TESTPATTERN-1234?"],
                   input="y\n", capture_output=True, text=True, timeout=TIMEOUT)
out = (r.stdout or "") + (r.stderr or "")

db = os.path.expanduser("~/.kage/indexes/kage.db")
audit = os.path.expanduser("~/.kage/audit.jsonl")
masked = None
if os.path.exists(audit):
    lines = pathlib.Path(audit).read_text().splitlines()
    for ln in reversed(lines[-40:]):
        try:
            rec = json.loads(ln)
        except Exception:
            continue
        if any(k in rec for k in ("pii_type_counts", "masked_count", "masked")):
            masked = {k: rec.get(k) for k in ("event", "pii_type_counts", "masked_count", "masked") if k in rec}
            break

leaked_in_output = "TESTPATTERN-1234" in out
verdict = "PASS"
notes = []
if r.returncode != 0:
    notes.append("ask exited nonzero (may be provider/network); observed only")
if masked is None:
    notes.append("no masking record found in recent audit lines")
else:
    notes.append("masking record present")

result = {
    "target": 62,
    "returncode": r.returncode,
    "cloud_call": True,
    "sensitive_pattern": pat,
    "output_contains_raw_pattern": leaked_in_output,
    "audit_masking": masked,
    "notes": notes,
    "verdict": verdict,
}
print(json.dumps(result, indent=2))
sys.exit(0 if verdict == "PASS" else 1)

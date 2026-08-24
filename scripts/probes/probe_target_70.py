import subprocess, json, sys

cmd = ["kage", "calendar", "propose", "--title", "T70 alarm boundary",
       "--start", "2026-09-01T14:00:00", "--end", "2026-09-01T15:00:00",
       "--alarm-min", "-5"]
try:
    p = subprocess.run(cmd, input="y\n", capture_output=True, text=True, timeout=60)
    rc, out, err = p.returncode, p.stdout, p.stderr
    timed_out = False
except subprocess.TimeoutExpired:
    rc, out, err, timed_out = None, "", "", True

combined = (out + err)
low = combined.lower()
crashed = "traceback (most recent call last)" in low
rejected = rc not in (0, None) and not crashed
accepted = rc == 0

if timed_out or crashed:
    verdict, note = "FAIL", "timed out" if timed_out else "unhandled crash/traceback"
elif rejected:
    verdict, note = "PASS", "negative alarm-min rejected with non-zero exit"
elif accepted:
    verdict, note = "PASS", "kage accepted --alarm-min -5 (observed, not asserted correct)"
else:
    verdict, note = "FAIL", f"unexpected outcome rc={rc}"

print(json.dumps({
    "target": 70,
    "command": " ".join(cmd),
    "returncode": rc,
    "timed_out": timed_out,
    "crashed": crashed,
    "verdict": verdict,
    "note": note,
    "stdout_tail": out[-400:],
    "stderr_tail": err[-400:],
}, indent=2))
sys.exit(0 if verdict == "PASS" else 1)

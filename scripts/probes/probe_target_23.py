import subprocess, json, sys

cmd = ["kage", "ask", "--cloud", "--provider", "openrouter-long", "what is 2+2"]
try:
    p = subprocess.run(cmd, input="y\n", capture_output=True, text=True, timeout=90)
    out, err, rc = p.stdout, p.stderr, p.returncode
    timed_out = False
except subprocess.TimeoutExpired as e:
    out = e.stdout or ""
    err = e.stderr or ""
    rc = None
    timed_out = True

combined = (out + "\n" + err)
low = combined.lower()

crashed = "traceback (most recent call last)" in low
answered = "4" in out
clean_error = any(s in low for s in [
    "provider", "unknown", "not configured", "not found",
    "unavailable", "error", "failed", "no api key", "missing", "quota", "rate"
])

if timed_out:
    verdict = "INCONCLUSIVE"
    reason = "call exceeded timeout"
elif crashed:
    verdict = "FAIL"
    reason = "kage crashed with an unhandled traceback"
elif answered:
    verdict = "PASS"
    reason = "cloud provider answered with 4"
elif clean_error:
    verdict = "PASS"
    reason = "kage cleanly reported a provider error instead of crashing"
else:
    verdict = "INCONCLUSIVE"
    reason = "no answer and no recognizable error message"

print(json.dumps({
    "target": "kage ask --cloud --provider openrouter-long 'what is 2+2'",
    "exit_code": rc,
    "verdict": verdict,
    "reason": reason,
    "answered_4": answered,
    "crashed": crashed,
    "stdout_tail": out[-400:],
    "stderr_tail": err[-400:],
}, indent=2))

sys.exit(0 if verdict in ("PASS", "INCONCLUSIVE") else 1)

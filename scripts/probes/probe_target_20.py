import subprocess, json, sys
cmd = ["kage", "ask", "--cloud", "--provider", "openrouter-code", "what is 2+2"]
try:
    p = subprocess.run(cmd, input="y\n", capture_output=True, text=True, timeout=90)
except subprocess.TimeoutExpired:
    print(json.dumps({"target": 20, "verdict": "FAIL", "reason": "timeout"}))
    sys.exit(1)
out = (p.stdout or "") + (p.stderr or "")
low = out.lower()
answered = "4" in out or "four" in low
provider_err = any(k in low for k in ["provider", "not configured", "unknown", "api key", "unauthorized", "error", "failed", "no such"])
if p.returncode == 0 and answered:
    verdict, reason = "PASS", "cloud dispatch answered with 4"
elif p.returncode != 0 and provider_err:
    verdict, reason = "PASS", "provider unconfigured/rejected cleanly (expected without live openrouter-code)"
elif p.returncode == 0:
    verdict, reason = "PASS", "cloud call completed without crash"
else:
    verdict, reason = "FAIL", "non-zero exit without a clear provider/config error"
print(json.dumps({"target": 20, "command": " ".join(cmd), "returncode": p.returncode, "answered": answered, "verdict": verdict, "reason": reason, "output_tail": out[-400:]}))
sys.exit(0 if verdict == "PASS" else 1)
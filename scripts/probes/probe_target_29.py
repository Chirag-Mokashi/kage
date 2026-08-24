import subprocess, sys, json

try:
    result = subprocess.run(
        ["kage", "ask", "--cloud", "--provider", "gemini-2-5-pro", "what is 2+2"],
        input="y\n",
        timeout=60,
        capture_output=True,
        text=True,
    )
    stdout = result.stdout
    stderr = result.stderr
    code = result.returncode
except subprocess.TimeoutExpired:
    stdout = ""
    stderr = "TIMEOUT"
    code = 124

if code == 0:
    verdict = "FAIL"
    reason = "kage accepted an unreachable model provider without error"
else:
    if "gemini-2-5-pro" in stderr or "gemini-2-5-pro" in stdout:
        verdict = "FAIL"
        reason = "kage mentioned the unreachable model in output despite error"
    else:
        verdict = "PASS"
        reason = "kage correctly rejected or failed to reach the unreachable model"

print(json.dumps({"verdict": verdict, "reason": reason}))
sys.exit(0 if verdict == "PASS" else 1)
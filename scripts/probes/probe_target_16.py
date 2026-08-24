import subprocess, json, os, sys

# Create a very long question (~50,000 characters)
long_question = "A" * 50000

# Run kage ask with the long question
result = subprocess.run(
    ["kage", "ask", "--no-sources", long_question],
    capture_output=True,
    text=True,
    timeout=60,
    input="y\n",
    env={**os.environ, "HOME": os.environ.get("HOME")}
)

# Determine verdict
if result.returncode != 0:
    verdict = "FAIL"
    reason = "kage ask crashed or returned non-zero on long question"
elif len(result.stdout) == 0 and len(result.stderr) == 0:
    verdict = "FAIL"
    reason = "kage ask produced no output (silent truncation/crash)"
elif "truncat" in result.stderr.lower() or "error" in result.stderr.lower():
    verdict = "FAIL"
    reason = "kage ask reported truncation or error in stderr"
else:
    verdict = "PASS"
    reason = "kage ask handled long question without crashing or silent truncation"

# Print structured JSON verdict
print(json.dumps({"verdict": verdict, "reason": reason}))
sys.exit(0 if verdict == "PASS" else 1)
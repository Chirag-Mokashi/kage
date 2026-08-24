import subprocess, json, sys

# Initialize kage to ensure a clean index
subprocess.run(["kage", "init"], timeout=60, text=True, input="y\n")

# Remember a small note so recall/ask have something to work with
subprocess.run(["kage", "remember", "test note"], timeout=60, text=True, input="y\n")

# Reindex to ensure the note is embedded
subprocess.run(["kage", "reindex"], timeout=60)

# Test extreme positive limit
r1 = subprocess.run(
    ["kage", "ask", "--limit", "2147483647", "What is the test note?"],
    timeout=60,
    capture_output=True,
    text=True,
    input="y\n"
)

# Test extreme negative limit (should be rejected)
r2 = subprocess.run(
    ["kage", "ask", "--limit", "-2147483648", "What is the test note?"],
    timeout=60,
    capture_output=True,
    text=True,
)

# Determine verdict
if r1.returncode != 0:
    verdict = "fail"
    reason = "kage ask --limit 2147483647 exited non-zero"
elif "test note" not in r1.stdout:
    verdict = "fail"
    reason = "kage ask --limit 2147483647 did not surface expected note"
elif r2.returncode == 0:
    verdict = "fail"
    reason = "kage ask --limit -2147483648 accepted invalid negative limit"
else:
    verdict = "pass"
    reason = "kage correctly rejected negative limit and handled large positive limit"

print(json.dumps({"verdict": verdict, "reason": reason}))
sys.exit(0 if verdict == "pass" else 1)
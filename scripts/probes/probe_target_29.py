import subprocess, json, sys

# Run the command and expect it to fail because the provider is unreachable
result = subprocess.run(
    ["kage", "ask", "--cloud", "--provider", "gemini-2-5-pro", "what is 2+2"],
    input="y\n",
    timeout=60,
    capture_output=True,
    text=True
)

# Determine the verdict based on observable behavior
if result.returncode != 0:
    # Expected failure: provider unreachable or invalid
    verdict = {
        "outcome": "PASS",
        "reason": "kage correctly rejected or failed to reach the unreachable provider gemini-2-5-pro"
    }
else:
    # Unexpected success: provider responded despite being marked unreachable
    verdict = {
        "outcome": "FAIL",
        "reason": "kage unexpectedly succeeded with provider gemini-2-5-pro which is known to be unreachable"
    }

print(json.dumps(verdict))
sys.exit(0 if verdict["outcome"] == "PASS" else 1)
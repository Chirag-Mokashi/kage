import subprocess, json, os, sys

# Ensure kage is initialized in the sandbox home
subprocess.run(["kage", "init"], timeout=60, text=True, input="y\n")

# Create a temporary note to query
subprocess.run(["kage", "remember", "--yes", "-y", "This is a test note about Python."], timeout=60, text=True)

# Perform an ask with --always-ask and --cloud; expect a re-prompt
p = subprocess.run(
    ["kage", "ask", "--cloud", "--always-ask", "What is Python?"],
    timeout=60,
    text=True,
    input="y\n",
    capture_output=True,
)

# If kage re-prompts before dispatching to cloud, the output will contain the prompt string
re_prompted = "Proceed with partial context?" in p.stdout or "Proceed with partial context?" in p.stderr

# If kage did NOT re-prompt and proceeded directly, it would have exited non-zero due to missing cloud config
# Since we expect a re-prompt and got one, the behavior is correct
if re_prompted:
    verdict = {
        "outcome": "PASS",
        "reason": "kage --always-ask re-prompts before cloud dispatch as expected"
    }
    print(json.dumps(verdict))
    sys.exit(0)
else:
    verdict = {
        "outcome": "FAIL",
        "reason": "kage --always-ask did not re-prompt before cloud dispatch; session approval was used instead"
    }
    print(json.dumps(verdict))
    sys.exit(1)
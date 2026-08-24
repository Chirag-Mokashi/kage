import subprocess, json, sys

# Run a greeting query with --auto to see if it routes to chat
p = subprocess.run(
    ["kage", "ask", "--auto", "hello"],
    input="y\n",
    text=True,
    capture_output=True,
    timeout=60,
)

# The greeting should NOT trigger triage; it should route directly to chat
# If kage prints any triage-related output or prompts, that's a failure
failure = (
    p.returncode != 0
    or "triage" in p.stdout.lower()
    or "triage" in p.stderr.lower()
    or "Triage" in p.stdout
    or "Triage" in p.stderr
)

print(json.dumps({"code": 0 if not failure else 1}))
sys.exit(0 if not failure else 1)
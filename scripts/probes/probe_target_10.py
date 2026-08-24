import subprocess, json, os, sys

# Ensure kage is initialized in the sandbox home
subprocess.run(["kage", "init"], input="y\n", timeout=60)

# Create a temporary markdown note with the exact phrase that should trigger code routing
note_path = os.path.expanduser("~/.kage/memory/20260818T164632-debug-this-function.md")
with open(note_path, "w") as f:
    f.write("# Debug this function\n\nThe function is broken.\n")

# Reindex to ensure the note is embedded
subprocess.run(["kage", "reindex"], input="y\n", timeout=60)

# Ask with --auto and capture output
result = subprocess.run(
    ["kage", "ask", "--auto", "debug this function"],
    input="y\n",
    timeout=60,
    capture_output=True,
    text=True
)

# Determine if the response indicates a code routing decision
behavior_ok = "code" in result.stdout.lower()

# Cleanup the test note
subprocess.run(["kage", "forget", "debug-this-function"], input="y\n", timeout=60)

# Emit structured verdict
verdict = {
    "behavior_asserted": "kage ask --auto classifies 'debug this function' as code routing",
    "routing_decision_observed": "code" if behavior_ok else "not code"
}
print(json.dumps(verdict))
sys.exit(0 if behavior_ok else 1)
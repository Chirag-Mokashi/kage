import subprocess, json, os, sys

# Initialize kage in the sandbox home
home = os.path.expanduser("~")
kage_dir = os.path.join(home, ".kage")
if os.path.exists(kage_dir):
    subprocess.run(["kage", "init"], input="y\n", text=True, timeout=60)
else:
    subprocess.run(["kage", "init"], input="y\n", text=True, timeout=60)

# Save a note that should trigger code classification
note_text = "debug this function"
subprocess.run(
    ["kage", "remember", note_text],
    input="y\n",
    text=True,
    timeout=60,
)

# Reindex to ensure the note is embedded
subprocess.run(["kage", "reindex"], input="y\n", text=True, timeout=60)

# Ask with --auto to trigger classification
result = subprocess.run(
    ["kage", "ask", "--auto", "debug this function"],
    input="y\n",
    text=True,
    timeout=60,
    capture_output=True,
)

# Determine verdict: PASS if the response mentions "code" routing
routing_ok = "code" in result.stdout.lower()

# Build JSON verdict
verdict = {
    "routing_as_code": routing_ok,
    "exit_code": result.returncode,
    "stdout_contains_code": "code" in result.stdout.lower(),
    "stderr": result.stderr,
}

print(json.dumps(verdict))
sys.exit(0 if routing_ok else 1)
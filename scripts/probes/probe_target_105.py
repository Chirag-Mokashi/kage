import subprocess, json, sys

# Initialize kage to ensure a clean state
subprocess.run(["kage", "init"], timeout=60, text=True, input="y\n")

# Create a temporary folder to act as a browser workspace
import tempfile, os
folder = tempfile.mkdtemp(prefix="kage_browser_test_")

# Use the browser identity and project (simulate a real browser arm context)
subprocess.run(["kage", "use", "browser"], timeout=60, text=True, input="y\n")

# Remember a note about the browser workspace to ensure context exists
subprocess.run(["kage", "remember", "This is a browser workspace for testing the browser arm."], timeout=60, text=True, input="y\n")

# Reindex to ensure the note is embedded
subprocess.run(["kage", "reindex"], timeout=60, text=True)

# Attempt to launch Antigravity on the folder bound to the browser identity+project
result = subprocess.run(
    ["kage", "code", folder],
    timeout=60,
    text=True,
    input="y\n",
    capture_output=True
)

# Cleanup: remove the temporary folder
os.rmdir(folder)

# Determine verdict
if result.returncode == 0:
    verdict = {"status": "pass", "reason": "kage code command succeeded with browser context"}
else:
    verdict = {
        "status": "fail",
        "reason": "kage code command failed",
        "stdout": result.stdout,
        "stderr": result.stderr,
        "returncode": result.returncode
    }

print(json.dumps(verdict))
sys.exit(0 if verdict["status"] == "pass" else 1)
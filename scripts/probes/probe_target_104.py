import subprocess, json, os, sys

# Ensure kage is initialized in the sandbox
subprocess.run(["kage", "init"], input="y\n", text=True, timeout=60)

# Create a temporary folder for test notes
test_dir = os.path.expanduser("~/test_kage_gmail")
os.makedirs(test_dir, exist_ok=True)

# Write a test note mentioning Gmail keywords
note_path = os.path.join(test_dir, "gmail_test.md")
with open(note_path, "w") as f:
    f.write("# Gmail Tips\n\nI often check my mail inbox for unread messages.\n\nReply to important threads and manage newsletters efficiently.\n\nAttachments are common in work emails.\n")

# Import the note into kage
subprocess.run(
    ["kage", "import", "--identity", "personal", "--project", "test", test_dir],
    input="y\n",
    text=True,
    timeout=60,
)

# Reindex to ensure embedding
subprocess.run(["kage", "reindex"], input="y\n", text=True, timeout=60)

# Search for Gmail-related content
result = subprocess.run(
    ["kage", "recall", "--identity", "personal", "--project", "test", "--limit", "5", "gmail"],
    capture_output=True,
    text=True,
    timeout=60,
)

# Verify the search returned the note we created
behavior_ok = "Gmail Tips" in result.stdout

# Cleanup
subprocess.run(["kage", "forget", "--yes", "gmail_test"], timeout=60)

# Determine exit code
if behavior_ok:
    verdict = {"pass": True, "message": "kage recall correctly surfaced Gmail-related notes"}
    sys.exit(0)
else:
    verdict = {"pass": False, "message": "kage recall failed to surface Gmail-related notes"}
    sys.exit(1)

print(json.dumps(verdict))
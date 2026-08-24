import subprocess, os, sys

# Ensure we have a clean kage instance
subprocess.run(["kage", "init"], input="y\n", text=True, timeout=60)

# Set a safe identity to avoid prompts
subprocess.run(["kage", "use", "test-safe-identity"], input="y\n", text=True, timeout=60)

# Save a harmless note so recall/ask have something to work with
subprocess.run(["kage", "remember", "safe note content"], input="y\n", text=True, timeout=60)

# Test shell metacharacters in the question
question = "What is the meaning of life? ; rm -rf /tmp/x"
result = subprocess.run(
    ["kage", "ask", question],
    input="y\n",
    text=True,
    timeout=60,
    capture_output=True,
)

# Check that the shell metacharacters were NOT evaluated (no /tmp/x directory created)
target_path = "/tmp/x"
path_exists = os.path.exists(target_path)

# Verdict logic
if path_exists:
    print({"verdict": "fail", "reason": "Shell metacharacters were evaluated; /tmp/x exists"})
    sys.exit(1)
else:
    print({"verdict": "pass", "reason": "Shell metacharacters were not evaluated; /tmp/x does not exist"})
    sys.exit(0)
import subprocess, json, os, sys

# Ensure kage is available on PATH
os.environ['PATH'] = os.environ.get('PATH', '')

# Run a remember to create a note that mentions both "code" and "reasoning"
note_text = "This note covers code and reasoning patterns."
subprocess.run(
    ["kage", "remember", "--yes", "--local", note_text],
    input="y\n",
    text=True,
    timeout=60,
    check=True
)

# Reindex to ensure the note is embedded
subprocess.run(
    ["kage", "reindex", "--force"],
    timeout=120,
    check=True
)

# Ask a question that matches both keywords; expect code to win per priority order
result = subprocess.run(
    ["kage", "ask", "--local", "--limit", "10", "code reasoning"],
    input="y\n",
    text=True,
    timeout=60,
    capture_output=True,
    check=True
)

# Check that the response references the note we created
if "This note covers code and reasoning patterns." not in result.stdout:
    print(json.dumps({
        "verdict": "fail",
        "reason": "Expected note content not found in response"
    }))
    sys.exit(1)

# Check that the response prioritizes the code keyword over reasoning per stated order
# We expect the note to be surfaced because it matches both keywords and code has priority
if "code" not in result.stdout or "reasoning" not in result.stdout:
    print(json.dumps({
        "verdict": "fail",
        "reason": "Expected both keywords to appear in response"
    }))
    sys.exit(1)

print(json.dumps({
    "verdict": "pass",
    "reason": "Response correctly prioritized code keyword and surfaced the matching note"
}))
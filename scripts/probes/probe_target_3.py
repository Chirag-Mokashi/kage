import subprocess, sys, os

# Setup a fresh kage instance
subprocess.run(["kage", "init"], input="y\n", timeout=60)

# Save a test note so we have something to ask about
subprocess.run(["kage", "remember", "Test note content"], input="y\n", timeout=60)

# Reindex to ensure the note is embedded
subprocess.run(["kage", "reindex"], input="y\n", timeout=60)

# Ask a question that will match the note
r1 = subprocess.run(
    ["kage", "ask", "--no-sources", "What is the test note content?"],
    input="y\n",
    timeout=60,
    capture_output=True,
    text=True,
)

# Ask the same question without --no-sources to see the default Sources block
r2 = subprocess.run(
    ["kage", "ask", "What is the test note content?"],
    input="y\n",
    timeout=60,
    capture_output=True,
    text=True,
)

# Determine verdict
no_sources_has_sources = "Sources:" in r1.stdout
sources_has_sources = "Sources:" in r2.stdout

if no_sources_has_sources:
    print({"verdict": "fail", "reason": "kage ask --no-sources included a Sources block"})
    sys.exit(1)
elif not sources_has_sources:
    print({"verdict": "fail", "reason": "kage ask default did not include a Sources block"})
    sys.exit(1)
else:
    print({"verdict": "pass", "reason": "kage ask --no-sources correctly omitted Sources block while default included it"})
    sys.exit(0)
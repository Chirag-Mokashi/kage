import subprocess, sys, json

def run_kage(args, input=None):
    return subprocess.run(
        ["kage"] + args,
        input=input,
        timeout=60,
        capture_output=True,
        text=True,
    )

# Setup: ensure kage is initialized
setup = run_kage(["init"], input="y\n")
if setup.returncode != 0:
    print(json.dumps({"result": "fail", "reason": "kage init failed"}))
    sys.exit(1)

# Remember a note with a URL so we have something to ask about
remember = run_kage(["remember", "https://example.com is a great site."], input="y\n")
if remember.returncode != 0:
    print(json.dumps({"result": "fail", "reason": "kage remember failed"}))
    sys.exit(1)

# Reindex to ensure the note is embedded
reindex = run_kage(["reindex"], input="y\n")
if reindex.returncode != 0:
    print(json.dumps({"result": "fail", "reason": "kage reindex failed"}))
    sys.exit(1)

# Ask a question containing only a bare URL
ask = run_kage(["ask", "--cloud", "https://example.com"], input="y\n")

# Behavior asserted: kage routes bare-URL questions to browser (not websearch)
# Failure mode: kage dispatches to websearch (e.g., prints "websearch" in output)
if "websearch" in ask.stdout.lower() or "websearch" in ask.stderr.lower():
    verdict = {"result": "fail", "reason": "kage dispatched to websearch for bare URL"}
    print(json.dumps(verdict))
    sys.exit(1)

verdict = {"result": "pass", "reason": "kage did not route bare URL to websearch"}
print(json.dumps(verdict))
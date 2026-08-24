import subprocess, json, sys, tempfile, os

def run_kage(args, input=None):
    cmd = ["kage"] + args
    return subprocess.run(
        cmd,
        input=input,
        text=True,
        timeout=60,
        capture_output=True,
    )

# Initialize a fresh kage instance in the sandbox
init = run_kage(["init"])
if init.returncode != 0:
    print(json.dumps({"status": "failed", "reason": "kage init failed"}))
    sys.exit(1)

# Remember a note so recall/ask have something to work with
remember = run_kage(["remember", "--yes", "-y", "This is a test note about Python and JSON."])
if remember.returncode != 0:
    print(json.dumps({"status": "failed", "reason": "kage remember failed"}))
    sys.exit(1)

# Reindex to ensure the note is indexed
reindex = run_kage(["reindex"])
if reindex.returncode != 0:
    print(json.dumps({"status": "failed", "reason": "kage reindex failed"}))
    sys.exit(1)

# Run recall with the same query as ask
query = "Python JSON"
recall = run_kage(["recall", query])
if recall.returncode != 0:
    print(json.dumps({"status": "failed", "reason": "kage recall failed"}))
    sys.exit(1)

ask = run_kage(["ask", query])
if ask.returncode != 0:
    print(json.dumps({"status": "failed", "reason": "kage ask failed"}))
    sys.exit(1)

# Extract note IDs from recall output (one per line, id only)
recall_ids = set()
for line in recall.stdout.splitlines():
    if line.strip():
        recall_ids.add(line.strip().split()[0])

# Extract note IDs from ask output (look for "Sources:" block)
ask_ids = set()
lines = ask.stdout.splitlines()
in_sources = False
for line in lines:
    if line.strip().startswith("Sources:"):
        in_sources = True
        continue
    if in_sources:
        if line.strip() == "":
            break
        parts = line.strip().split()
        if parts:
            ask_ids.add(parts[0])

# Compare result sets
if recall_ids == ask_ids:
    print(json.dumps({"status": "passed", "reason": "recall and ask returned the same set of notes"}))
    sys.exit(0)
else:
    print(json.dumps({
        "status": "failed",
        "reason": "recall and ask returned different sets of notes",
        "recall_ids": sorted(recall_ids),
        "ask_ids": sorted(ask_ids),
    }))
    sys.exit(1)
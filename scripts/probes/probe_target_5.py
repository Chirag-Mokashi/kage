import subprocess, sys, json, time

# Measure latency delta between kage ask (default) and kage ask --think
# We expect --think to be slower; if it exceeds 60s while default does not, we fail.

def run_kage(args, input_text="y\n"):
    cmd = ["kage"] + args
    start = time.time()
    try:
        proc = subprocess.run(cmd, input=input_text, text=True, timeout=60, capture_output=True)
        elapsed = time.time() - start
        return proc.returncode, elapsed, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return -1, 61.0, "", "timeout"

# Ensure kage is initialized in the sandbox
init_ret, init_elapsed, init_out, init_err = run_kage(["init"])
if init_ret != 0:
    print(json.dumps({"verdict": "fail", "reason": "kage init failed"}))
    sys.exit(1)

# Save a short note so ask has something to recall
remember_ret, remember_elapsed, remember_out, remember_err = run_kage(["remember", "--yes", "-y", "The quick brown fox jumps over the lazy dog."])
if remember_ret != 0:
    print(json.dumps({"verdict": "fail", "reason": "kage remember failed"}))
    sys.exit(1)

# Run default ask (local model, no think)
default_ret, default_elapsed, default_out, default_err = run_kage(["ask", "--yes", "-y", "What did the quick brown fox do?"])

# Run ask with --think
think_ret, think_elapsed, think_out, think_err = run_kage(["ask", "--yes", "-y", "--think", "What did the quick brown fox do?"])

# Determine verdict
if default_ret != 0 and think_ret != 0:
    print(json.dumps({"verdict": "fail", "reason": "both ask calls failed"}))
    sys.exit(1)
elif default_ret != 0:
    print(json.dumps({"verdict": "fail", "reason": "default ask failed while --think succeeded"}))
    sys.exit(1)
elif think_ret != 0:
    print(json.dumps({"verdict": "fail", "reason": "--think ask failed while default succeeded"}))
    sys.exit(1)
else:
    # Both succeeded; check latency delta
    if think_elapsed > 60.0 and default_elapsed <= 60.0:
        print(json.dumps({"verdict": "fail", "reason": "--think exceeded 60s while default did not"}))
        sys.exit(1)
    else:
        print(json.dumps({"verdict": "pass", "default_elapsed": default_elapsed, "think_elapsed": think_elapsed}))
        sys.exit(0)
import subprocess, sys, json, time

# Measure latency delta between `kage ask` with and without --think
base_args = ["kage", "ask", "--yes", "--limit", "0", "--no-sources"]
think_args = base_args + ["--think"]

# Warm-up run to avoid cold-start skew
try:
    subprocess.run(["kage", "init"], timeout=60, capture_output=True, text=True)
except Exception:
    pass

# Baseline without --think
start = time.time()
rc = subprocess.run(base_args + ["What is the capital of France?"], timeout=60, capture_output=True, text=True)
base_elapsed = time.time() - start

# With --think
start = time.time()
rc_think = subprocess.run(think_args + ["What is the capital of France?"], timeout=60, capture_output=True, text=True)
think_elapsed = time.time() - start

# Determine verdict
if rc.returncode != 0 or rc_think.returncode != 0:
    verdict = "failure"
    failure_mode = "one or both invocations failed"
elif think_elapsed > base_elapsed * 2.0:
    verdict = "failure"
    failure_mode = "--think incurred >2x latency vs default"
else:
    verdict = "success"
    failure_mode = None

print(json.dumps({"verdict": verdict, "failure_mode": failure_mode, "base_elapsed": base_elapsed, "think_elapsed": think_elapsed}))
sys.exit(0 if verdict == "success" else 1)
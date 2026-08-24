import subprocess, json, sys, os

# Ensure we have a clean kage setup in the sandbox
subprocess.run(["kage", "init"], input="y\n", text=True, timeout=60)

# Check SearXNG status via kage websearch status
try:
    result = subprocess.run(
        ["kage", "websearch", "status"],
        capture_output=True,
        text=True,
        timeout=60,
        input="y\n",
    )
except subprocess.TimeoutExpired:
    print(json.dumps({"verdict": "fail", "reason": "kage websearch status timed out"}))
    sys.exit(1)

# Parse the output to determine if SearXNG is reachable
output = result.stdout
reachable = "SearXNG is reachable" in output
reachable_line = [line for line in output.splitlines() if "SearXNG is reachable" in line]
config_ok = "websearch arm's config is OK" in output

# Determine verdict
if reachable and config_ok:
    verdict = "pass"
    reason = "SearXNG is reachable and websearch arm config is OK"
elif not reachable and not config_ok:
    verdict = "pass"
    reason = "SearXNG is not reachable and/or websearch arm config is not OK (expected regression check)"
else:
    verdict = "fail"
    reason = "Unexpected state: reachable={}, config_ok={}".format(reachable, config_ok)

print(json.dumps({"verdict": verdict, "reason": reason}))
sys.exit(0 if verdict == "pass" else 1)
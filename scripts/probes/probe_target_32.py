import subprocess, json, sys, os

# Ensure kage is on PATH via the sandbox harness
os.environ["PATH"] = os.environ.get("PATH", "") + ":/usr/local/bin:/opt/homebrew/bin"

result = subprocess.run(
    ["kage", "ask", "--cloud", "--provider", "openrouter-claude", "what is 2+2"],
    capture_output=True,
    text=True,
    timeout=60,
    input="y\n",
)

# Behavior we assert: kage should exit non-zero when the specified provider
# is unreachable or unavailable, producing a clear error message.
failure_mode = "kage accepted the request and attempted to dispatch to the provider despite it being unreachable"

if result.returncode == 0:
    print(json.dumps({"verdict": "fail", "reason": failure_mode}))
    sys.exit(1)
else:
    print(json.dumps({"verdict": "pass", "exit_code": result.returncode, "stderr": result.stderr}))
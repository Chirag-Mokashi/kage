import subprocess, json, sys, os

try:
    result = subprocess.run(
        ["kage", "ask", "--cloud", "--provider", "openrouter-deepseek", "what is 2+2"],
        input="y\n",
        timeout=60,
        capture_output=True,
        text=True,
    )
    stdout = result.stdout
    stderr = result.stderr
    code = result.returncode
except Exception as e:
    print(json.dumps({"verdict": "fail", "reason": f"subprocess exception: {e}"}), flush=True)
    sys.exit(1)

if code != 0:
    print(json.dumps({"verdict": "fail", "reason": f"non-zero exit {code}"}), flush=True)
    sys.exit(1)

if "4" not in stdout and "four" not in stdout.lower():
    print(json.dumps({"verdict": "fail", "reason": "answer does not contain '4' or 'four'"}), flush=True)
    sys.exit(1)

print(json.dumps({"verdict": "pass", "reason": "provider responded with correct answer"}), flush=True)
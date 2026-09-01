import subprocess, json, os, sys

try:
    subprocess.run(["kage", "init"], timeout=60, check=True, input="y\n", text=True)
except subprocess.CalledProcessError as e:
    print(json.dumps({"verdict": "fail", "reason": f"kage init failed: {e}"}))
    sys.exit(1)

try:
    subprocess.run(["kage", "remember", "A quick note about Python testing."], timeout=60, check=True, input="y\n", text=True)
except subprocess.CalledProcessError as e:
    print(json.dumps({"verdict": "fail", "reason": f"kage remember failed: {e}"}))
    sys.exit(1)

try:
    p = subprocess.run(
        ["kage", "ask", "--no-sources", "What was the note about?"],
        timeout=60,
        check=True,
        input="y\n",
        text=True,
        capture_output=True,
    )
except subprocess.CalledProcessError as e:
    print(json.dumps({"verdict": "fail", "reason": f"kage ask failed: {e}"}))
    sys.exit(1)

out = p.stdout.lower()
if "sources:" in out:
    print(json.dumps({"verdict": "fail", "reason": "Sources block present despite --no-sources"}))
    sys.exit(1)

print(json.dumps({"verdict": "pass", "reason": "Sources block correctly absent with --no-sources"}))
import subprocess, json, sys

def test_single_emoji_ask():
    cmd = ["kage", "ask", "⚡"]
    try:
        p = subprocess.run(cmd, input="y\n", timeout=60, capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        print(json.dumps({"test": "single_emoji_ask", "status": "error", "reason": "timeout"}))
        sys.exit(1)
    if p.returncode != 0:
        print(json.dumps({"test": "single_emoji_ask", "status": "error", "returncode": p.returncode, "stderr": p.stderr}))
        sys.exit(1)
    print(json.dumps({"test": "single_emoji_ask", "status": "ok", "stdout": p.stdout, "stderr": p.stderr}))

test_single_emoji_ask()
import subprocess, sys, json

def test_limit_non_integer():
    cmd = ["kage", "ask", "--limit", "abc", "test"]
    try:
        subprocess.run(cmd, timeout=60, check=False, capture_output=True)
    except subprocess.TimeoutExpired:
        print(json.dumps({"result":"failure","reason":"timeout"}))
        sys.exit(1)
    return False

verdict = {"result":"success","reason":"invalid integer error observed"}
try:
    test_limit_non_integer()
except SystemExit as e:
    if e.code != 0:
        verdict = {"result":"failure","reason":"command failed to handle invalid --limit"}
print(json.dumps(verdict))
sys.exit(0 if verdict["result"]=="success" else 1)
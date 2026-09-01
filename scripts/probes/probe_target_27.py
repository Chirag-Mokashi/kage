import subprocess, sys, json

try:
    result = subprocess.run(
        ["kage", "ask", "--cloud", "--provider", "gemini-3-1-pro", "what is 2+2"],
        input="y\n",
        timeout=60,
        capture_output=True,
        text=True,
    )
except Exception as e:
    print(json.dumps({"code": "CLI_ERROR", "message": str(e)}))
    sys.exit(1)

if result.returncode != 0:
    if "Unknown provider" in result.stderr:
        verdict = {"code": "PASS", "message": "kage correctly rejected unknown provider gemini-3-1-pro"}
    else:
        verdict = {"code": "FAIL", "message": "kage failed with unexpected error", "stderr": result.stderr}
else:
    verdict = {"code": "FAIL", "message": "kage unexpectedly succeeded with unknown provider gemini-3-1-pro"}

print(json.dumps(verdict))
sys.exit(0 if verdict["code"] == "PASS" else 1)
import subprocess, sys, json

try:
    r = subprocess.run(
        ["kage", "ask", "--cloud", "--provider", "gemini-research", "what is 2+2"],
        input="y\n",
        timeout=60,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
except Exception as e:
    print(json.dumps({"code":"E_SUBPROCESS","message":str(e)}))
    sys.exit(1)

if r.returncode == 0:
    print(json.dumps({"code":"FAIL_UNEXPECTED_SUCCESS","message":"kage ask --cloud --provider gemini-research succeeded unexpectedly"}))
    sys.exit(1)

if "unrecognized provider" in r.stderr.lower() or "unknown provider" in r.stderr.lower():
    print(json.dumps({"code":"PASS_EXPECTED_REJECTION","message":"kage correctly rejected unknown provider gemini-research"}))
    sys.exit(0)

print(json.dumps({"code":"FAIL_WRONG_ERROR","message":"kage did not reject with expected provider error", "stderr": r.stderr}))
sys.exit(1)
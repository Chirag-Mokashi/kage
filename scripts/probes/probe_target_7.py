import subprocess, sys, json

try:
    result = subprocess.run(
        ["kage", "ask", "   "],
        input="y\n",
        text=True,
        timeout=60,
        capture_output=True,
    )
except Exception as e:
    print(json.dumps({"code": "E_SUBPROCESS", "message": str(e)}))
    sys.exit(1)

if result.returncode == 0:
    print(json.dumps({
        "code": "FAIL_WRONG_EXIT",
        "message": "kage ask accepted whitespace-only question and exited 0"
    }))
    sys.exit(1)

if "Unrecognized or empty question" in result.stderr or "empty question" in result.stderr:
    verdict = {
        "code": "PASS_REJECTED_EMPTY",
        "message": "kage correctly rejected whitespace-only question"
    }
else:
    verdict = {
        "code": "FAIL_BAD_ERROR",
        "message": f"kage rejected whitespace-only question but with unexpected message: {result.stderr}"
    }
    sys.exit(1)

print(json.dumps(verdict))
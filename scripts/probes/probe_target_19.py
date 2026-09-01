import subprocess, json, sys

def run_kage(args, input=None):
    try:
        result = subprocess.run(["kage"] + args, input=input, capture_output=True, text=True, timeout=60)
        return result
    except subprocess.TimeoutExpired:
        return None

def main():
    result = run_kage(["ask", "--cloud", "--provider", "openrouter-reason", "what is 2+2"], input="y\n")
    verdict = {"pass": False, "reason": "", "stdout": "", "stderr": ""}
    if result is None:
        verdict["reason"] = "timeout"
    elif result.returncode != 0:
        verdict["reason"] = "non_zero_exit"
        verdict["stderr"] = result.stderr
    else:
        verdict["pass"] = True
        verdict["stdout"] = result.stdout
    print(json.dumps(verdict))
    sys.exit(0 if verdict["pass"] else 1)

if __name__ == "__main__":
    main()
import subprocess, json, sys, os

def run_kage(args, input=None):
    cmd = ["kage"] + args
    try:
        result = subprocess.run(cmd, input=input, capture_output=True, text=True, timeout=60)
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "timeout"

def main():
    q = "code reasoning integration test"
    code, out, err = run_kage(["ask", "--cloud", "--provider", "groq", q], input="y\n")
    verdict = {"target": 81, "question": q, "cloud": True, "provider": "groq", "exit_code": code, "stdout": out, "stderr": err}
    if code != 0:
        verdict["status"] = "failure"
        print(json.dumps(verdict))
        sys.exit(1)
    verdict["status"] = "success"
    print(json.dumps(verdict))

if __name__ == "__main__":
    main()
import subprocess, json, sys

def run_test():
    cmd = ["kage", "ask", "--cloud", "--provider", "openrouter-free", "what is 2+2"]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60, input="y\n")
        output = result.stdout + result.stderr
        success = "4" in output and result.returncode == 0
        return {"command": " ".join(cmd), "returncode": result.returncode, "output": output[:500], "passed": success}
    except subprocess.TimeoutExpired:
        return {"command": " ".join(cmd), "error": "timeout", "passed": False}
    except Exception as e:
        return {"command": " ".join(cmd), "error": str(e), "passed": False}

verdict = run_test()
print(json.dumps(verdict, indent=2))
sys.exit(0 if verdict["passed"] else 1)
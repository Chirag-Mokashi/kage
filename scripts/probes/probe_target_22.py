import subprocess, json, sys

def run_kage_ask_cloud_provider_openrouter():
    cmd = ["kage", "ask", "--cloud", "--provider", "openrouter-general", "what is 2+2"]
    try:
        proc = subprocess.run(cmd, input="y\n", timeout=60, capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        return {"status": "failure", "reason": "timeout"}
    except Exception as e:
        return {"status": "failure", "reason": str(e)}
    return {
        "status": "success",
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr
    }

result = run_kage_ask_cloud_provider_openrouter()
print(json.dumps(result))
sys.exit(0 if result["status"] == "success" else 1)

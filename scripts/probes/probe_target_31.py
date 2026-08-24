import subprocess, json, sys

def run_kage_ask_cloud_provider_openrouter_deepseek():
    cmd = ["kage", "ask", "--cloud", "--provider", "openrouter-deepseek", "what is 2+2"]
    try:
        res = subprocess.run(cmd, input="y\n", capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return {"status": "failure", "reason": "timeout"}
    except Exception as e:
        return {"status": "failure", "reason": f"exception: {e}"}
    return {
        "status": "success",
        "returncode": res.returncode,
        "stdout": res.stdout,
        "stderr": res.stderr
    }

v = run_kage_ask_cloud_provider_openrouter_deepseek()
print(json.dumps(v))
sys.exit(0 if v["status"] == "success" else 1)
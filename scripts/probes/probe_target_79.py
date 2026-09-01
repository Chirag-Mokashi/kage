import subprocess
import json
import sys

def run_monitor_last():
    try:
        proc = subprocess.run(
            ["kage", "monitor", "last"],
            capture_output=True,
            text=True,
            timeout=30
        )
        if proc.returncode != 0:
            return {
                "result": "fail",
                "reason": f"Exit code {proc.returncode}, stderr: {proc.stderr[:200]}"
            }
        return {"result": "pass"}
    except subprocess.TimeoutExpired:
        return {"result": "fail", "reason": "Command timed out"}
    except Exception as e:
        return {"result": "fail", "reason": str(e)}

verdict = run_monitor_last()
print(json.dumps(verdict))
sys.exit(0 if verdict["result"] == "pass" else 1)
import subprocess
import json
import sys

def run_kage_command(args, timeout=60):
    try:
        result = subprocess.run(
            ["kage"] + args,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        return {
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr
        }
    except subprocess.TimeoutExpired as e:
        return {
            "returncode": -1,
            "stdout": "",
            "stderr": f"Command timed out after {timeout}s"
        }

def test_kage_sensitive_list():
    verdict = {
        "test": "kage sensitive list baseline structural check",
        "status": "pass",
        "details": {}
    }

    cmd_result = run_kage_command(["sensitive", "list"])

    verdict["details"]["command"] = {
        "args": ["kage", "sensitive", "list"],
        "returncode": cmd_result["returncode"],
        "timeout": 60
    }

    if cmd_result["returncode"] != 0:
        verdict["status"] = "fail"
        verdict["details"]["error"] = {
            "message": "Command failed",
            "stderr": cmd_result["stderr"]
        }
        return verdict

    if not cmd_result["stdout"].strip():
        verdict["status"] = "fail"
        verdict["details"]["error"] = {
            "message": "No output produced"
        }
        return verdict

    verdict["details"]["output_length"] = len(cmd_result["stdout"])
    verdict["details"]["has_content"] = bool(cmd_result["stdout"].strip())

    return verdict

if __name__ == "__main__":
    verdict = test_kage_sensitive_list()
    print(json.dumps(verdict, indent=2))
    if verdict["status"] != "pass":
        sys.exit(1)

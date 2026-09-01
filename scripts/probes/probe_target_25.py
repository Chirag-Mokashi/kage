import json
import subprocess
import sys
import os

def run_kage_ask():
    """Run kage ask with fireworks provider and return result."""
    cmd = ["kage", "ask", "--cloud", "--provider", "fireworks", "what is 2+2"]
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60,
            input="y\n"  # in case any confirmation prompt appears
        )
        return {
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "timed_out": False
        }
    except subprocess.TimeoutExpired as e:
        return {
            "returncode": -1,
            "stdout": e.stdout.decode() if e.stdout else "",
            "stderr": e.stderr.decode() if e.stderr else "timeout after 60s",
            "timed_out": True
        }
    except FileNotFoundError:
        return {
            "returncode": -1,
            "stdout": "",
            "stderr": "kage command not found on PATH",
            "timed_out": False
        }
    except Exception as e:
        return {
            "returncode": -1,
            "stdout": "",
            "stderr": f"unexpected error: {e}",
            "timed_out": False
        }

def main():
    print("Testing: kage ask --cloud --provider fireworks \"what is 2+2\"")
    result = run_kage_ask()
    
    # Analyze result
    success = False
    reason = ""
    
    if result["timed_out"]:
        success = False
        reason = "Command timed out after 60 seconds"
    elif result["returncode"] != 0:
        success = False
        reason = f"Command failed with return code {result['returncode']}: {result['stderr']}"
    else:
        # Check if we got a reasonable answer
        stdout = result["stdout"].strip()
        if not stdout:
            success = False
            reason = "Command succeeded but produced no output"
        elif "4" in stdout or "four" in stdout.lower():
            success = True
            reason = "Received expected answer (contains '4' or 'four')"
        else:
            # Got some output but not the expected answer
            success = False
            reason = f"Command succeeded but answer unexpected: {stdout[:200]}"
    
    verdict = {
        "test": "kage ask --cloud --provider fireworks \"what is 2+2\"",
        "success": success,
        "reason": reason,
        "details": {
            "returncode": result["returncode"],
            "timed_out": result["timed_out"],
            "stdout_preview": result["stdout"][:500],
            "stderr_preview": result["stderr"][:500]
        }
    }
    
    print(json.dumps(verdict, indent=2))
    
    if not success:
        sys.exit(1)
    sys
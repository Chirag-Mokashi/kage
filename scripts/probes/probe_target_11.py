import subprocess
import json
import sys
import os

def run_kage_command(command, timeout=60, input_data=None):
    """
    Runs a kage command and returns stdout, stderr, and return code.
    """
    try:
        process = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            input=input_data,
            check=False  # Do not raise CalledProcessError
        )
        return {
            "stdout": process.stdout,
            "stderr": process.stderr,
            "return_code": process.returncode
        }
    except subprocess.TimeoutExpired:
        return {
            "stdout": "",
            "stderr": f"Command timed out after {timeout} seconds.",
            "return_code": -1
        }
    except FileNotFoundError:
        return {
            "stdout": "",
            "stderr": "Error: 'kage' command not found. Ensure kage is installed and in your PATH.",
            "return_code": -2
        }
    except Exception as e:
        return {
            "stdout": "",
            "stderr": f"An unexpected error occurred: {e}",
            "return_code": -3
        }

def test_kage_ask_auto_greeting_routing():
    test_name = "kage ask --auto 'hello' classification: does a plain greeting route as chat (never touches triage)?"
    
    question = "hello"
    command = ["kage", "ask", "--auto", question]
    
    # Execute the command
    result = run_kage_command(command, timeout=60)
    
    stdout = result["stdout"]
    stderr = result["stderr"]
    return_code = result["return_code"]
    
    success = False
    message = ""
    
    if return_code != 0:
        message = f"kage command failed with exit code {return_code}. Stderr: {stderr}"
        
        # Heuristic: If kage is not set up, it might output a specific error
        # "kage doctor" output can be helpful, but we're not running it here.
        # Just report the raw error.
    else:
        # We expect a greeting like "hello" to be classified as 'chat'
        # and therefore bypass 'triage'. So, 'triage' should NOT appear in stderr.
        triage_keyword_found = "triage" in stderr.lower()
        
        if triage_keyword_found:
            message = "FAILURE: 'triage' keyword found in stderr, indicating the greeting was incorrectly routed through triage."
        else:
            success = True
            message = "SUCCESS: 'triage' keyword not found in stderr, indicating the greeting was correctly routed without triage."

    verdict = {
        "test_name": test_name,
        "success": success,
        "message": message,
        "stdout": stdout,
        "stderr": stderr,
        "return_code": return_code,
        "command_executed": " ".join(command)
    }

    print(json.dumps(verdict, indent=2))
    
    if not success:
        sys.exit(1)

if __name__ == "__main__":
    test_kage_ask_auto_greeting_routing()
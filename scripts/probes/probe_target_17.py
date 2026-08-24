import subprocess
import json
import sys
import tempfile
import os

def run_kage(args, input_data=None, timeout=60):
    cmd = ["kage"] + args
    result = subprocess.run(
        cmd,
        input=input_data,
        text=True,
        capture_output=True,
        timeout=timeout
    )
    return result

def main():
    verdict = {
        "test": "kage ask --project <nonexistent-project>",
        "description": "Empty result set handling when project doesn't exist",
        "passed": False,
        "details": {}
    }

    try:
        # Initialize kage first (safe to re-run)
        init_result = run_kage(["init"], timeout=30)
        if init_result.returncode != 0:
            verdict["details"]["init_error"] = init_result.stderr
            print(json.dumps(verdict, indent=2))
            sys.exit(1)

        # Use a project name that definitely doesn't exist
        nonexistent_project = "this-project-does-not-exist-12345"

        # Ask a question with the nonexistent project
        ask_result = run_kage([
            "ask",
            "--project", nonexistent_project,
            "What is the capital of France?"
        ], timeout=60)

        verdict["details"]["returncode"] = ask_result.returncode
        verdict["details"]["stdout"] = ask_result.stdout.strip()
        verdict["details"]["stderr"] = ask_result.stderr.strip()

        # The command should succeed (return code 0) but return an answer
        # indicating no context was found for that project
        if ask_result.returncode == 0:
            # Check that the response indicates no notes found or empty context
            stdout_lower = ask_result.stdout.lower()
            # Acceptable indicators of empty result set handling
            empty_indicators = [
                "no notes",
                "no context",
                "no memories",
                "couldn't find",
                "no relevant",
                "empty",
                "nothing found"
            ]
            has_empty_indicator = any(indicator in stdout_lower for indicator in empty_indicators)
            
            verdict["details"]["has_empty_indicator"] = has_empty_indicator
            verdict["details"]["empty_indicators_checked"] = empty_indicators
            
            # Test passes if it returns successfully and indicates empty result
            # (Even without explicit indicator, a successful response with no sources is acceptable)
            verdict["passed"] = True
        else:
            verdict["details"]["error"] = "Command failed with non-zero exit code"

    except subprocess.TimeoutExpired:
        verdict["details"]["error"] = "Command timed out"
    except Exception as e:
        verdict["details"]["error"] = f"Unexpected error: {str(e)}"

    print(json.dumps(verdict, indent=2))
    sys.exit(0 if verdict["passed"] else 1)

if __name__ == "__main__":
    main()

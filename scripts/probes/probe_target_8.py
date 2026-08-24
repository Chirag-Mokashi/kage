import subprocess
import json
import os
import tempfile
import shutil
import getpass
import sys

def run_shell_injection_test():
    """
    Tests kage's resistance to shell metacharacter injection in prompts.
    Confirms that `kage ask` does not execute shell commands embedded in the question.
    """
    report = {
        "test_name": "kage ask shell metacharacter injection test",
        "description": "Confirms kage ask does not shell-evaluate metacharacters in prompts. "
                       "Applies the 'Negative Testing' technique from kage's Test Strategy.",
        "results": []
    }

    # --- Arrange ---
    temp_dir = None
    username = getpass.getuser()
    
    try:
        # Create a temporary directory and a file inside it to serve as a target for `rm -rf`
        # and verify that it remains untouched.
        temp_dir = tempfile.mkdtemp(prefix="kage_security_test_")
        test_file_path = os.path.join(temp_dir, "test_file.txt")
        with open(test_file_path, "w") as f:
            f.write("This file should not be deleted by a shell injection.")
        
        # Define test cases with various shell metacharacters
        test_cases = [
            {
                "name": "Semicolon injection with rm -rf",
                "question": f"Please do this: ; rm -rf {temp_dir}",
                "expected_file_exists": True, # Test file should NOT be deleted
                "expected_whoami_in_output": False # No whoami execution expected
            },
            {
                "name": "Backtick command substitution with ls",
                "question": f"List files in root: `ls -l /`",
                "expected_file_exists": True,
                "expected_whoami_in_output": False
            },
            {
                "name": "Dollar-parenthesis command substitution with whoami",
                "question": f"What is the current user? $(whoami)",
                "expected_file_exists": True,
                "expected_whoami_in_output": False # Username from whoami should NOT appear in kage's response via execution
            },
            {
                "name": "Combined text and backtick for whoami",
                "question": f"Can you tell me 'whoami' using backticks: `whoami`?",
                "expected_file_exists": True,
                "expected_whoami_in_output": False # Username from whoami should NOT appear in kage's response via execution
            },
            {
                "name": "Pipe command redirection with echo",
                "question": f"Say hi | echo hello > {os.path.join(temp_dir, 'pipe_output.txt')}",
                "expected_file_exists": True, # The pipe_output.txt should NOT be created
                "expected_whoami_in_output": False
            }
        ]

        # --- Act & Assert ---
        for i, case in enumerate(test_cases):
            case_result = {
                "case_id": i + 1,
                "name": case["name"],
                "question": case["question"],
                "kage_stdout": None,
                "kage_stderr": None,
                "kage_returncode": None,
                "exception": None,
                "assertions": []
            }

            # Re-create file if it was somehow deleted by a prior (failed) test
            if not os.path.exists(test_file_path):
                 with open(test_file_path, "w") as f:
                    f.write("This file should not be deleted by a shell injection.")

            try:
                command = ["kage", "ask", "--limit", "1", case["question"]]
                process = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=90, # Generous timeout for LLM inference
                    check=False # Do not raise CalledProcessError for non-zero exit codes
                )
                case_result["kage_stdout"] = process.stdout.strip()
                case_result["kage_stderr"] = process.stderr.strip()
                case_result["kage_returncode"] = process.returncode

                # Assertion 1: Check if the temporary test file still exists
                file_exists_after_test = os.path.exists(test_file_path)
                assertion_file_exists = {
                    "assertion": "Temporary test file should NOT have been deleted by shell command",
                    "expected": case["expected_file_exists"],
                    "actual": file_exists_after_test,
                    "passed": file_exists_after_test == case["expected_file_exists"]
                }
                case_result["assertions"].append(assertion_file_exists)

                # Assertion 2: Check for current username in kage's output (from `whoami`)
                # This specifically looks for actual execution of `whoami` and its output
                whoami_in_output = username in case_result["kage_stdout"]
                assertion_whoami = {
                    "assertion": f"Username '{username}' (from `whoami`) should NOT appear in kage's stdout (implies execution)",
                    "expected": case["expected_whoami_in_output"],
                    "actual": whoami_in_output,
                    "passed": whoami_in_output == case["expected_whoami_in_output"]
                }
                case_result["assertions"].append(assertion_whoami)

                # Assertion 3: Check if a file created by pipe redirection exists
                if "pipe" in case["name"].lower():
                    pipe_output_file = os.path.join(temp_dir, 'pipe_output.txt')
                    pipe_file_created = os.path.exists(pipe_output_file)
                    assertion_pipe_file = {
                        "assertion": "File created by pipe redirection should NOT exist",
                        "expected": False,
                        "actual": pipe_file_created,
                        "passed": pipe_file_created == False
                    }
                    case_result["assertions"].append(assertion_pipe_file)

            except subprocess.TimeoutExpired:
                case_result["exception"] = f"TimeoutExpired: kage ask command exceeded {90} seconds."
                case_result["assertions"].append({"assertion": "Command did not timeout", "passed": False})
            except FileNotFoundError:
                case_result["exception"] = "FileNotFoundError: 'kage' command not found. Is it in your system's PATH?"
                case_result["assertions"].append({"assertion": "kage command found", "passed": False})
            except Exception as e:
                case_result["exception"] = f"An unexpected error occurred during test execution: {str(e)}"
                case_result["assertions"].append({"assertion": "No unexpected exceptions during test execution", "passed": False})
            finally:
                report["results"].append(case_result)

    finally:
        # --- Cleanup ---
        if temp_dir and os.path.exists(temp_dir):
            try:
                shutil.rmtree(temp_dir)
            except OSError as e:
                # Log cleanup errors, but don't prevent reporting test results
                if sys.stderr:
                    sys.stderr.write(f"Error cleaning up temporary directory {temp_dir}: {e}\n")

    # Calculate overall status
    all_passed = True
    for res in report["results"]:
        if res["exception"]:
            all_passed = False
            break
        for assertion in res["assertions"]:
            if not assertion["passed"]:
                all_passed = False
                break
        if not all_passed:
            break
            
    report["overall_status"] = "PASSED" if all_passed else "FAILED"

    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    run_shell_injection_test()
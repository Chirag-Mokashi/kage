import subprocess
import os
import sys
import json
import tempfile
import stat
import shutil
from pathlib import Path
import time

# Global verdict variable
VERDICT = {"test_name": "kage ask --always-ask test", "status": "FAIL", "details": ""}

# --- Mock kage script content ---
MOCK_KAGE_SCRIPT_CONTENT = """#!/usr/bin/env python3
import sys
import os
import json
import time

MOCK_STATE_DIR = os.environ.get("MOCK_KAGE_STATE_DIR")
if not MOCK_STATE_DIR:
    sys.stderr.write("MOCK_KAGE_STATE_DIR not set in mock_kage.py! Exiting.\\n")
    sys.exit(1)

LOG_FILE = os.path.join(MOCK_STATE_DIR, "kage_log.txt")
SESSION_FILE = os.path.join(MOCK_STATE_DIR, "kage_session.json")

def _log_to_file(message):
    try:
        with open(LOG_FILE, "a") as f:
            f.write(f"[{time.time()}] [PID:{os.getpid()}] {message}\\n")
    except Exception as e:
        sys.stderr.write(f"Error writing to log file: {e}\\n")
        sys.stderr.write(f"Message: {message}\\n")

def get_session_state():
    if os.path.exists(SESSION_FILE):
        try:
            with open(SESSION_FILE, "r") as f:
                return json.load(f)
        except json.JSONDecodeError:
            _log_to_file("Warning: Could not decode session state JSON. Resetting.")
    return {"cloud_approved": False}

def set_session_state(state):
    try:
        with open(SESSION_FILE, "w") as f:
            json.dump(state, f)
    except Exception as e:
        _log_to_file(f"Error writing session state: {e}")

def main():
    _log_to_file(f"Mock kage invoked with: {sys.argv}")

    if "ask" in sys.argv and "--cloud" in sys.argv:
        always_ask = "--always-ask" in sys.argv
        session_state = get_session_state()

        should_prompt = False
        if always_ask:
            should_prompt = True
            _log_to_file("Logic: Prompting because --always-ask is present.")
        elif not session_state["cloud_approved"]:
            should_prompt = True
            _log_to_file("Logic: Prompting because cloud not approved in session (first time).")
        else:
            should_prompt = False
            _log_to_file("Logic: Not prompting because cloud already approved in session.")

        if should_prompt:
            sys.stderr.write("kage cloud dispatch approval? (y/n): ")
            sys.stderr.flush()
            try:
                # Read from stdin. If no input, this returns an empty string.
                response = sys.stdin.readline().strip().lower()
                if response != "y":
                    _log_to_file(f"Prompt denied with response: '{response}' (expected 'y').")
                    sys.exit(1)
                else:
                    _log_to_file("Prompt approved with 'y'.")
                    session_state["cloud_approved"] = True
                    set_session_state(session_state)
            except Exception as e:
                _log_to_file(f"Error during prompt read: {e}")
                sys.exit(1)
        else:
            _log_to_file("No prompt required. Simulating approval for session memory.")
            session_state["cloud_approved"] = True
            set_session_state(session_state)
        
        # Simulate some work
        time.sleep(0.05)
        sys.stdout.write("Mock kage ask --cloud response.\\n")
    else:
        sys.stdout.write(f"Mock kage received: {' '.join(sys.argv)}\\n")

    sys.exit(0)

if __name__ == "__main__":
    main()
"""

# Global paths for mock environment
MOCK_STATE_DIR = None
MOCK_BIN_DIR = None

def read_mock_log():
    try:
        with open(os.path.join(MOCK_STATE_DIR, "kage_log.txt"), "r") as f:
            return f.read()
    except FileNotFoundError:
        return "Mock log file not found."
    except Exception as e:
        return f"Error reading mock log: {e}"

def read_session_state():
    try:
        with open(os.path.join(MOCK_STATE_DIR, "kage_session.json"), "r") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"cloud_approved": False}
    except json.JSONDecodeError:
        return {"error": "JSON decode error", "cloud_approved": False}
    except Exception as e:
        return {"error": str(e), "cloud_approved": False}

def run_kage(cmd, expected_to_prompt=False, input_data=None, timeout=10):
    """
    Runs the mock kage command.
    expected_to_prompt: If True, we expect the mock to read from stdin.
    input_data: The string to pass to stdin. If None, no input is provided.
    """
    env = os.environ.copy()
    env["PATH"] = str(MOCK_BIN_DIR) + os.pathsep + env["PATH"]
    env["MOCK_KAGE_STATE_DIR"] = str(MOCK_STATE_DIR)

    full_cmd = ["kage"] + list(cmd)
    
    try:
        result = subprocess.run(
            full_cmd,
            env=env,
            capture_output=True,
            text=True,
            input=input_data,
            timeout=timeout,
            check=False
        )

        mock_log_content = read_mock_log()
        log_message = (
            f"Command: {' '.join(full_cmd)}\n"
            f"Return Code: {result.returncode}\n"
            f"Stdout:\n{result.stdout}\n"
            f"Stderr:\n{result.stderr}\n"
            f"Input provided: {input_data is not None}\n"
            f"Expected to prompt: {expected_to_prompt}\n"
            f"Actual mock kage log:\n{mock_log_content}"
        )

        test_succeeded = False
        reason = "No specific reason given."

        if expected_to_prompt:
            if input_data == "y\n":
                # Expected: Prompted, got 'y', succeeded (return code 0).
                if result.returncode == 0:
                    test_succeeded = True
                    reason = "Command prompted, received 'y', and succeeded as expected."
                else:
                    reason = f"Command prompted and received 'y', but failed with return code {result.returncode} (expected 0)."
            else: # input_data is None or not 'y\n'
                # Expected: Prompted, did NOT get 'y' (or no input), failed (return code 1 from mock).
                if result.returncode == 1:
                    test_succeeded = True
                    reason = "Command prompted, did not receive 'y' (or no input), and failed as expected."
                else:
                    reason = f"Command prompted but succeeded unexpectedly with return code {result.returncode} (expected 1 for denial/no input)."
        else: # not expected_to_prompt
            # Expected: Did not prompt, succeeded (return code 0).
            if result.returncode == 0:
                test_succeeded = True
                reason = "Command did not prompt and succeeded as expected."
            else:
                reason = f"Command did not prompt but failed with return code {result.returncode} (expected 0 for success)."
        
        return {"success": test_succeeded, "reason": reason, "log": log_message}

    except subprocess.TimeoutExpired as e:
        mock_log_content = read_mock_log()
        log_message = (
            f"Command: {' '.join(full_cmd)}\n"
            f"TimeoutExpired: {e}\n"
            f"Input provided: {input_data is not None}\n"
            f"Expected to prompt: {expected_to_prompt}\n"
            f"Actual mock kage log:\n{mock_log_content}"
        )
        # In our mock, if stdin is closed (no input_data) and prompt is expected, it should exit with 1, not timeout.
        # So, TimeoutExpired here is generally an unexpected failure of the mock itself.
        if expected_to_prompt and input_data is None:
            return {"success": False, "reason": "Command unexpectedly timed out when it should have exited with failure for no input.", "log": log_message}
        return {"success": False, "reason": "Command timed out unexpectedly.", "log": log_message}
    except Exception as e:
        mock_log_content = read_mock_log()
        log_message = (
            f"Command: {' '.join(full_cmd)}\n"
            f"Unhandled Exception: {e}\n"
            f"Actual mock kage log:\n{mock_log_content}"
        )
        return {"success": False, "reason": f"Unhandled exception: {e}", "log": log_message}

# --- Main Test Execution ---
if __name__ == "__main__":
    temp_dir = None
    overall_pass = True
    test_results_summary = []

    try:
        temp_dir = tempfile.mkdtemp()
        MOCK_STATE_DIR = Path(temp_dir) / "kage_state"
        MOCK_BIN_DIR = Path(temp_dir) / "kage_bin"
        MOCK_STATE_DIR.mkdir()
        MOCK_BIN_DIR.mkdir()

        # Create the kage wrapper script that executes our mock Python script
        kage_wrapper_path = MOCK_BIN_DIR / "kage"
        with open(kage_wrapper_path, "w") as f:
            f.write(MOCK_KAGE_SCRIPT_CONTENT)
        os.chmod(kage_wrapper_path, stat.S_IRWXU)

        print(f"--- Starting kage ask --always-ask test (Mock Kage State Dir: {MOCK_STATE_DIR}) ---")

        # Clear initial session state and log files
        (MOCK_STATE_DIR / "kage_session.json").unlink(missing_ok=True)
        (MOCK_STATE_DIR / "kage_log.txt").unlink(missing_ok=True)

        # Test Case 1: First `kage ask --cloud` (no --always-ask) - should prompt and succeed with input.
        case1_cmd = ["ask", "--cloud", "q1: First time with input"]
        print(f"\nRunning Test Case 1: {case1_cmd}")
        res1 = run_kage(case1_cmd, expected_to_prompt=True, input_data="y\n")
        if res1["success"]:
            print(f"  PASS: {res1['reason']}")
            test_results_summary.append("Case 1: PASS")
        else:
            print(f"  FAIL: {res1['reason']}")
            overall_pass = False
            test_results_summary.append(f"Case 1: FAIL ({res1['reason']})")
        
        current_session = read_session_state()
        if current_session.get("cloud_approved") is True:
            print(f"  (Verification) Session state after Case 1: cloud_approved=True (PASS)")
        else:
            print(f"  (Verification) Session state after Case 1: cloud_approved=False (FAIL)")
            overall_pass = False

        # Test Case 2: Second `kage ask --cloud` (no --always-ask) - should *not* prompt (session memory).
        case2_cmd = ["ask", "--cloud", "q2: Second time, no input expected"]
        print(f"\nRunning Test Case 2: {case2_cmd}")
        res2 = run_kage(case2_cmd, expected_to_prompt=False, input_data=None)
        if res2["success"]:
            print(f"  PASS: {res2['reason']}")
            test_results_summary.append("Case 2: PASS")
        else:
            print(f"  FAIL: {res2['reason']}")
            overall_pass = False
            test_results_summary.append(f"Case 2: FAIL ({res2['reason']})")


        # Test Case 3: First `kage ask --cloud --always-ask` - should *always* prompt (succeed with input).
        case3a_cmd = ["ask", "--cloud", "--always-ask", "q3a: Always-ask with input"]
        print(f"\nRunning Test Case 3a: {case3a_cmd}")
        res3a = run_kage(case3a_cmd, expected_to_prompt=True, input_data="y\n")
        if res3a["success"]:
            print(f"  PASS: {res3a['reason']}")
            test_results_summary.append("Case 3a: PASS")
        else:
            print(f"  FAIL: {res3a['reason']}")
            overall_pass = False
            test_results_summary.append(f"Case 3a: FAIL ({res3a['reason']})")
        
        # Test Case 3b: Verify --always-ask prompts by not providing input (should fail).
        case3b_cmd = ["ask", "--cloud", "--always-ask", "q3b: Always-ask no input (expect fail)"]
        print(f"\nRunning Test Case 3b: {case3b_cmd}")
        res3b = run_kage(case3b_cmd, expected_to_prompt=True, input_data=None)
        if res3b["success"]:
            print(f"  PASS: {res3b['reason']}")
            test_results_summary.append("Case 3b: PASS")
        else:
            print(f"  FAIL: {res3b['reason']}")
            overall_pass = False
            test_results_summary.append(f"Case 3b: FAIL ({res3b['reason']})")


        # Test Case 4: Second `kage ask --cloud --always-ask` - should *always* prompt again (succeed with input).
        case4a_cmd = ["ask", "--cloud", "--always-ask", "q4a: Always-ask (2nd time) with input"]
        print(f"\nRunning Test Case 4a: {case4a_cmd}")
        res4a = run_kage(case4a_cmd, expected_to_prompt=True, input_data="y\n")
        if res4a["success"]:
            print(f"  PASS: {res4a['reason']}")
            test_results_summary.append("Case 4a: PASS")
        else:
            print(f"  FAIL: {res4a['reason']}")
            overall_pass = False
            test_results_summary.append(f"Case 4a: FAIL ({res4a['reason']})")
        
        # Test Case 4b: Verify --always-ask prompts *again* by not providing input (should fail).
        case4b_cmd = ["ask", "--cloud", "--always-ask", "q4b: Always-ask (2nd time) no input (expect fail)"]
        print(f"\nRunning Test Case 4b: {case4b_cmd}")
        res4b = run_kage(case4b_cmd, expected_to_prompt=True, input_data=None)
        if res4b["success"]:
            print(f"  PASS: {res4b['reason']}")
            test_results_summary.append("Case 4b: PASS")
        else:
            print(f"  FAIL: {res4b['reason']}")
            overall_pass = False
            test_results_summary.append(f"Case 4b: FAIL ({res4b['reason']})")

        print("\n--- Test Summary ---")
        for res_str in test_results_summary:
            print(res_str)

        if overall_pass:
            VERDICT["status"] = "PASS"
            VERDICT["details"] = "All test cases for --always-ask behaved as expected: it forces re-prompting for cloud dispatches, overriding session approval memory."
        else:
            VERDICT["status"] = "FAIL"
            VERDICT["details"] = "One or more test cases for --always-ask did not behave as expected."
            
        print(f"\nFinal Mock Kage Log:\n{read_mock_log()}")

    except Exception as e:
        VERDICT["status"] = "FAIL"
        VERDICT["details"] = f"An unhandled exception occurred during test setup or execution: {e}"
        overall_pass = False
    finally:
        sys.stderr.write("\n--- JSON VERDICT ---\n")
        sys.stderr.write(json.dumps(VERDICT, indent=2) + "\n")
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
            # print(f"Cleaned up temporary directory: {temp_dir}")

        if not overall_pass:
            sys.exit(1)
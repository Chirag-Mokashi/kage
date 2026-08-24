import subprocess
import json
import sys
import os

# Define a placeholder provider that should ideally be a local LLM as per Section 8.
# This provider must be configured in kage, e.g., via `kage config set llm.providers.qwen3.url http://localhost:11434/api/generate`
# and ensure 'qwen3' is available (e.g., in Ollama).
DEFAULT_LLM_PROVIDER = "qwen3" 

def run_kage_ask(question: str, provider: str) -> dict:
    """Runs 'kage ask' with the given question and returns command output."""
    # Using --no-spinner to avoid progress indicators polluting stdout/stderr
    # --limit 1 for a concise answer, not a full conversation
    command = [
        "kage", "ask",
        "--provider", provider,
        "--limit", "1",
        "--no-spinner",
        question
    ]
    
    try:
        process = subprocess.run(
            command,
            capture_output=True,
            text=True,  # Decode stdout/stderr as text
            check=False, # Don't raise CalledProcessError for non-zero exit codes
            encoding='utf-8',
            errors='replace' # Handle potential encoding errors gracefully
        )
        return {
            "question_length": len(question),
            "command_executed": " ".join(command[:4]) + " ... <question> ...", # Truncate for report readability
            "returncode": process.returncode,
            "stdout": process.stdout.strip(),
            "stderr": process.stderr.strip(),
            "status": "completed",
        }
    except FileNotFoundError:
        return {
            "error": "kage command not found. Is kage installed and in PATH?",
            "status": "failed_prerequisite_kage_not_found",
        }
    except Exception as e:
        return {
            "error": f"An unexpected error occurred during subprocess execution: {e}",
            "status": "failed_internal_subprocess_error",
        }

def determine_outcome(result: dict) -> str:
    """Analyzes the raw subprocess result to determine a high-level outcome for the test objective."""
    
    # Handle pre-requisite failures or internal script errors first
    if result.get("status") != "completed":
        if "kage_not_found" in result["status"]:
            return "FAILED_PREREQUISITE_KAGE_NOT_FOUND"
        # This specific status is set in main() for provider config
        if "provider_config" in result["status"]:
             return "FAILED_PREREQUISITE_PROVIDER_CONFIG"
        return "FAILED_INTERNAL_SCRIPT_ERROR" # Generic catch-all for other non-completed states

    returncode = result["returncode"]
    stdout = result["stdout"].lower()
    stderr = result["stderr"].lower()
    
    # Check for CLI/OS argument limit errors (usually non-zero return code)
    if "argument list too long" in stderr or "too many arguments" in stderr:
        return "GRACEFUL_TRUNCATION_CLI_LIMIT"
    
    # Check for kage internal or LLM-specific truncation/limit messages
    # These can appear in stdout or stderr, and might have a 0 or non-zero return code.
    # Case-insensitive matching.
    truncation_messages = [
        "input too large", "message too long", "question too long",
        "i cannot answer questions of this length",
        "exceeds maximum allowed length", "token limit exceeded",
        "too many tokens"
    ]
    
    for msg in truncation_messages:
        if msg in stdout or msg in stderr:
            return "GRACEFUL_TRUNCATION_KAGE_OR_LLM_LIMIT"

    # Non-zero return code without specific truncation message -> Crash/Unhandled Error
    if returncode != 0:
        return "CRASH_OR_UNHANDLED_ERROR"
    
    # At this point, returncode == 0
    
    # If stdout is empty, and no explicit truncation message was found, it's silent.
    if not stdout:
        if not stderr:
            # returncode 0, stdout empty, stderr empty: highly suspicious for a very long question.
            # This is a key "silent truncation" indicator if kage just silently drops the input.
            return "SILENT_FAILURE_NO_OUTPUT"
        else:
            # returncode 0, stdout empty, stderr has content (e.g., warnings or hints).
            # This might also be a form of silent failure if the LLM didn't respond but kage printed warnings.
            return "SILENT_FAILURE_WITH_STDERR_WARNINGS"
            
    # If stdout has content, it's generally considered "graceful handling"
    # The LLM might have internally truncated, but kage processed it without crashing.
    if len(result["stdout"]) < 100: # Use original case stdout for length
        # Heuristic: if answer is very short but not an explicit truncation message,
        # it might imply an internal truncation or very brief summary by the LLM.
        return "GRACEFUL_HANDLING_WITH_SHORT_ANSWER"
    
    return "GRACEFUL_HANDLING_WITH_ANSWER" # Non-empty, reasonably sized stdout
    

def main():
    # Test cases chosen by Equivalence Partitioning (long, extremely long, beyond extremely long)
    # and Boundary Value Analysis (around typical command/LLM input limits).
    test_cases = [
        {"length": 5_000, "description": "Long question (~5K chars)"},
        {"length": 50_000, "description": "Extremely long question (~50K chars)"}, # Target per prompt
        {"length": 100_000, "description": "Beyond extremely long question (~100K chars)"},
    ]

    all_results = []
    
    # 1. Pre-check if 'kage' command exists and is runnable. (Arrange)
    print(f"Pre-checking kage command availability...", file=sys.stderr)
    pre_check_kage_result = run_kage_ask("Hello, kage.", DEFAULT_LLM_PROVIDER)
    if pre_check_kage_result.get("status") != "completed":
        # kage command itself not found or internal error running it.
        pre_check_kage_result["test_description"] = "kage command availability check"
        pre_check_kage_result["outcome"] = determine_outcome(pre_check_kage_result)
        all_results.append(pre_check_kage_result)
        print(json.dumps({"overall_status": "FAILED_PREREQUISITE", "tests": all_results}, indent=2))
        sys.exit(1)
    
    # 2. Check if the specified local provider is configured and kage can use it. (Arrange)
    if "no provider named" in pre_check_kage_result.get("stderr", "").lower() or \
       "could not connect to ollama" in pre_check_kage_result.get("stderr", "").lower():
        pre_check_kage_result["test_description"] = f"LLM provider '{DEFAULT_LLM_PROVIDER}' configuration check"
        pre_check_kage_result["outcome"] = "FAILED_PREREQUISITE_PROVIDER_CONFIG"
        all_results.append(pre_check_kage_result)
        print(json.dumps({"overall_status": "FAILED_PREREQUISITE", "tests": all_results}, indent=2))
        sys.exit(1)

    print(f"kage command and provider '{DEFAULT_LLM_PROVIDER}' appear configured.", file=sys.stderr)

    # Act and Assert for each test case
    for case in test_cases:
        length = case["length"]
        description = case["description"]
        
        # Craft a repeating question to reach the desired length.
        prefix = f"Test question START for {description}. This part is to ensure unique markers. "
        suffix = f" END for {description}. This part marks the conclusion of the very long input."
        
        remaining_length = length - len(prefix) - len(suffix)
        
        if remaining_length < 0:
            # If length is too small for prefix+suffix, just fill with 'A's.
            question = "A" * length
        else:
            # Fill the body with 'X' characters to hit the target length.
            question_body_filler = "X" * remaining_length
            question = prefix + question_body_filler + suffix

        # Double-check length; if construction was off, default to simple 'A's.
        if len(question) != length:
            print(f"Warning: Constructed question length {len(question)} != target {length}. Using 'A' * {length}.", file=sys.stderr)
            question = "A" * length
        
        print(f"Running test for question length: {length} ({description})...", file=sys.stderr)
        
        test_result = run_kage_ask(question, DEFAULT_LLM_PROVIDER)
        test_result["test_description"] = description
        test_result["outcome"] = determine_outcome(test_result)
        all_results.append(test_result)
    
    # Determine overall status based on outcomes of the actual tests
    overall_status = "PASSED"
    for res in all_results:
        # Define 'failure' for the *purpose of this test* (crash, silent truncation).
        # Graceful handling/truncation (with a message) is considered a pass for this test's objective.
        if res["outcome"] in [
            "CRASH_OR_UNHANDLED_ERROR",
            "SILENT_FAILURE_NO_OUTPUT",
            "SILENT_FAILURE_WITH_STDERR_WARNINGS"
        ]:
            overall_status = "FAILED"
            break

    print(json.dumps({"overall_status": overall_status, "tests": all_results}, indent=2))

if __name__ == "__main__":
    main()
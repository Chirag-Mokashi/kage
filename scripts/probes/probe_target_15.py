import subprocess
import json
import sys
import urllib.parse

def run_kage_ask(prompt: str) -> str:
    """Runs kage ask with a specific prompt and returns its stdout."""
    # Using --provider qwen3 and --limit 1 as per Test Strategy, Section 8
    cmd = ["kage", "ask", "--provider", "qwen3", "--limit", "1", prompt]
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True,  # Raise an exception for non-zero exit codes
            encoding='utf-8' # Ensure proper decoding
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        return f"ERROR: 'kage ask' failed with exit code {e.returncode}. Stderr: {e.stderr}"
    except FileNotFoundError:
        return "ERROR: 'kage' command not found. Is kage installed and in your PATH?"

def check_url_parameters(test_name: str, url: str, expected_params: dict) -> dict:
    """
    Runs kage ask with a URL and checks if the model's response contains
    all expected parameters and their (decoded) values.
    """
    # Arrange: Formulate a prompt to make the model list parameters
    prompt_text = f"Analyze this URL and list all its query parameters and their values: {url}"
    
    report = {
        "test_name": test_name,
        "url": url,
        "prompt": prompt_text,
        "status": "FAIL",
        "details": "",
        "expected_params": expected_params,
        "found_params": {},
        "missing_params": [],
        "kage_output": ""
    }

    # Act: Run kage ask
    kage_output = run_kage_ask(prompt_text)
    report["kage_output"] = kage_output

    if kage_output.startswith("ERROR:"):
        report["status"] = "ERROR"
        report["details"] = kage_output
        return report

    # Assert: Check if all expected parameters are present in the output
    all_expected_found = True
    for key, val in expected_params.items():
        param_present = False
        
        # Look for common LLM output formats for key-value pairs
        # The expected values are already URL-decoded
        search_strings = [
            f"{key}={val}",      # e.g., "id=123"
            f"{key}: {val}",     # e.g., "id: 123"
            f'"{key}": "{val}"', # e.g., JSON-like output
            f"'{key}': '{val}'", # e.g., Python dict-like output
        ]

        # If value is empty, specifically check for key presence without a value
        if val == "":
            search_strings.extend([
                f"{key}=",      # e.g., "key1="
                f"{key}:",      # e.g., "key1:"
                f"{key} is empty",
                f"{key} (no value)",
            ])
            # Also check for just the key if the LLM simply lists it
            if key in kage_output:
                # This is a weak signal, but better than nothing for empty values
                param_present = True
                report["found_params"][key] = val


        for s_str in search_strings:
            if s_str in kage_output:
                param_present = True
                report["found_params"][key] = val
                break # Found one match, move to next parameter

        if not param_present:
            all_expected_found = False
            report["missing_params"].append(f"{key}={val}")
        
    if all_expected_found and not report["missing_params"]:
        report["status"] = "PASS"
        report["details"] = "All expected parameters and their values were clearly identified in kage's output."
    else:
        report["status"] = "FAIL"
        report["details"] = "Some expected parameters or their values were missing or not clearly identified in kage's output."
    
    return report

def main():
    test_cases = [
        {
            "name": "Equivalence Partitioning: Single Parameter",
            "url": "https://example.com/page?query=test",
            "params": {"query": "test"}
        },
        {
            "name": "Boundary Value Analysis: Two Parameters",
            "url": "https://example.com/data?id=123&type=report",
            "params": {"id": "123", "type": "report"}
        },
        {
            "name": "Equivalence Partitioning: Three Parameters",
            "url": "https://example.com/api?user=alice&status=active&limit=10",
            "params": {"user": "alice", "status": "active", "limit": "10"}
        },
        {
            "name": "Negative Testing: URL-encoded Parameters",
            "url": "https://example.com/search?q=hello%20world&tag=python%26docs",
            "params": {"q": "hello world", "tag": "python&docs"} # Expected decoded values
        },
        {
            "name": "Negative Testing: Parameters with Empty Values",
            "url": "https://example.com/empty?key1=&key2=value&key3=",
            "params": {"key1": "", "key2": "value", "key3": ""}
        }
    ]

    all_results = []
    for case in test_cases:
        result = check_url_parameters(case["name"], case["url"], case["params"])
        all_results.append(result)

    # Print the structured JSON report
    print(json.dumps(all_results, indent=2))

if __name__ == "__main__":
    main()
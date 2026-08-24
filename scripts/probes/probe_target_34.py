import json
import subprocess
import sys

def run_kage_ask_cloud_provider_openrouter():
    cmd = [
        "kage", "ask", "--cloud", "--provider", "openrouter-gemini-flash",
        "what is 2+2"
    ]
    try:
        result = subprocess.run(
            cmd,
            input="y\n",
            capture_output=True,
            text=True,
            timeout=60
        )
    except subprocess.TimeoutExpired:
        return {
            "status": "failure",
            "reason": "command timed out after 60 seconds"
        }
    except Exception as e:
        return {
            "status": "failure",
            "reason": f"unexpected exception: {str(e)}"
        }

    return {
        "status": "success",
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr
    }

def main():
    verdict = run_kage_ask_cloud_provider_openrouter()
    print(json.dumps(verdict, indent=2))
    if verdict["status"] != "success":
        sys.exit(1)

if __name__ == "__main__":
    main()
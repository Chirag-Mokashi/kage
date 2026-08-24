import json
import subprocess
import sys

def run_kage_ask_cloud_mistral():
    cmd = [
        "kage", "ask",
        "--cloud",
        "--provider", "mistral",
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
        return result
    except subprocess.TimeoutExpired as e:
        return e
    except Exception as e:
        raise

def main():
    result = run_kage_ask_cloud_mistral()

    verdict = {
        "command": "kage ask --cloud --provider mistral 'what is 2+2'",
        "returncode": result.returncode if isinstance(result, subprocess.CompletedProcess) else -1,
        "stdout": result.stdout if isinstance(result, subprocess.CompletedProcess) else "",
        "stderr": result.stderr if isinstance(result, subprocess.CompletedProcess) else str(result),
        "timeout": isinstance(result, subprocess.TimeoutExpired),
        "success": isinstance(result, subprocess.CompletedProcess) and result.returncode == 0
    }

    print(json.dumps(verdict, indent=2))

    if not verdict["success"]:
        sys.exit(1)

if __name__ == "__main__":
    main()
import json
import subprocess
import sys

def main():
    proc = subprocess.run(
        ["kage", "ask", "--auto", "What is 2+2?"],
        input="y\n",
        timeout=60,
        capture_output=True,
        text=True,
    )
    verdict = {
        "exit_code": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }
    print(json.dumps(verdict))
    sys.exit(0 if proc.returncode == 0 else 1)

if __name__ == "__main__":
    main()
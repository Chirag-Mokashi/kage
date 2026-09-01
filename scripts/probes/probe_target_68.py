import json
import subprocess
import sys

def main():
    proc = subprocess.run(
        ["kage", "calendar", "propose", "--title", "Test All-Day", "--start", "2025-01-01T00:00:00", "--end", "2025-01-01T23:59:59", "--all-day"],
        input="y\n",
        timeout=60,
        capture_output=True,
        text=True
    )
    verdict = {
        "command": "kage calendar propose --all-day",
        "exit_code": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr
    }
    if proc.returncode != 0:
        verdict["verdict"] = "fail"
        verdict["reason"] = "Non-zero exit code"
    else:
        verdict["verdict"] = "pass"
        verdict["reason"] = "Command succeeded"
    print(json.dumps(verdict, indent=2))
    sys.exit(0 if verdict["verdict"] == "pass" else 1)

if __name__ == "__main__":
    main()
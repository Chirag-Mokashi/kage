import json
import subprocess
from datetime import datetime, timedelta

def main():
    future = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S")
    cmd = [
        "kage", "calendar", "propose",
        "--title", "Test Event",
        "--start", future,
        "--end", (datetime.now() + timedelta(days=1, hours=1)).strftime("%Y-%m-%dT%H:%M:%S"),
        "--why", "Automated test",
        "--notes", "This is a test event created by a script."
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    verdict = {
        "command": cmd,
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr
    }
    print(json.dumps(verdict, indent=2))
    exit(1 if proc.returncode != 0 else 0)

if __name__ == "__main__":
    main()
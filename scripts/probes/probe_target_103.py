import json
import os
import subprocess
import sys

def run(cmd, input=None):
    return subprocess.run(cmd, input=input, timeout=60, capture_output=True, text=True)

def main():
    try:
        os.makedirs(os.path.expanduser("~/.kage"), exist_ok=True)
        run(["kage", "init"], input="y\n")
        run(["kage", "use", "testuser"], input="y\n")
        run(["kage", "remember", "Meeting with Alice at 2025-06-20T10:00:00Z"], input="y\n")
        run(["kage", "remember", "Team sync scheduled for tomorrow at 14:00"], input="y\n")
        run(["kage", "remember", "Dentist appointment this week"], input="y\n")

        r1 = run(["kage", "calendar", "propose", "--title", "Test Event", "--start", "2025-06-20T09:00:00Z", "--end", "2025-06-20T10:00:00Z"], input="y\n")
        if r1.returncode != 0:
            print(json.dumps({"verdict": "fail", "reason": "propose failed", "stdout": r1.stdout, "stderr": r1.stderr}))
            sys.exit(1)

        r2 = run(["kage", "calendar", "queue"])
        if r2.returncode != 0:
            print(json.dumps({"verdict": "fail", "reason": "queue failed", "stdout": r2.stdout, "stderr": r2.stderr}))
            sys.exit(1)

        proposal_id = None
        for line in r2.stdout.splitlines():
            if "Proposal id:" in line:
                proposal_id = line.split("Proposal id:")[1].strip()
                break
        if not proposal_id:
            print(json.dumps({"verdict": "fail", "reason": "no proposal id found in queue output"}))
            sys.exit(1)

        r3 = run(["kage", "calendar", "approve", proposal_id])
        if r3.returncode != 0:
            print(json.dumps({"verdict": "fail", "reason": "approve failed", "stdout": r3.stdout, "stderr": r3.stderr}))
            sys.exit(1)

        r4 = run(["kage", "list"])
        if r4.returncode != 0:
            print(json.dumps({"verdict": "fail", "reason": "list failed", "stdout": r4.stdout, "stderr": r4.stderr}))
            sys.exit(1)

        r5 = run(["kage", "calendar", "queue"])
        if r5.returncode != 0:
            print(json.dumps({"verdict": "fail", "reason": "queue after approve failed", "stdout": r5.stdout, "stderr": r5.stderr}))
            sys.exit(1)

        print(json.dumps({"verdict": "pass"}))
    except Exception as e:
        print(json.dumps({"verdict": "fail", "reason": str(e)}))
        sys.exit(1)

if __name__ == "__main__":
    main()
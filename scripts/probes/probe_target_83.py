import subprocess, json, os, sys

def run(cmd, input=None):
    return subprocess.run(cmd, input=input, text=True, capture_output=True, timeout=60)

def main():
    r = run(["kage", "init"], input="y\n")
    if r.returncode != 0:
        print(json.dumps({"verdict": "fail", "reason": "init failed", "stdout": r.stdout, "stderr": r.stderr}))
        return 1

    r = run(["kage", "use", "testproj"], input="y\n")
    if r.returncode != 0:
        print(json.dumps({"verdict": "fail", "reason": "use failed", "stdout": r.stdout, "stderr": r.stderr}))
        return 1

    r = run(["kage", "remember", "This is a test note about superseded memories.", "-p", "testproj", "-y"])
    if r.returncode != 0:
        print(json.dumps({"verdict": "fail", "reason": "remember failed", "stdout": r.stdout, "stderr": r.stderr}))
        return 1

    r = run(["kage", "remember", "This note supersedes the previous one.", "-p", "testproj", "-y"])
    if r.returncode != 0:
        print(json.dumps({"verdict": "fail", "reason": "second remember failed", "stdout": r.stdout, "stderr": r.stderr}))
        return 1

    r = run(["kage", "reindex", "--force"])
    if r.returncode != 0:
        print(json.dumps({"verdict": "fail", "reason": "reindex failed", "stdout": r.stdout, "stderr": r.stderr}))
        return 1

    r = run(["kage", "recall", "superseded memories"])
    if r.returncode != 0:
        print(json.dumps({"verdict": "fail", "reason": "recall failed", "stdout": r.stdout, "stderr": r.stderr}))
        return 1

    if "This note supersedes the previous one." not in r.stdout:
        print(json.dumps({"verdict": "fail", "reason": "superseded note not recalled", "stdout": r.stdout}))
        return 1

    if "This is a test note about superseded memories." in r.stdout:
        print(json.dumps({"verdict": "fail", "reason": "superseded note still present", "stdout": r.stdout}))
        return 1

    print(json.dumps({"verdict": "pass"}))
    return 0

if __name__ == "__main__":
    sys.exit(main())
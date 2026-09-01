import subprocess, json, sys, os, tempfile, textwrap
from pathlib import Path

def run_kage(args, input=None, timeout=60):
    cmd = ["kage"] + args
    return subprocess.run(
        cmd,
        input=input,
        text=True,
        timeout=timeout,
        capture_output=True,
        check=False,
    )

def main():
    with tempfile.TemporaryDirectory() as td:
        sandbox = Path(td)
        home = sandbox / "home"
        home.mkdir()
        os.environ["HOME"] = str(home)

        # init
        r = run_kage(["init"], input="y\n", timeout=60)
        if r.returncode != 0:
            print(json.dumps({"verdict": "fail", "reason": "kage init failed"}))
            sys.exit(1)

        # propose a simple event
        r = run_kage(
            ["calendar", "propose", "--title", "Test Meeting", "--start", "2026-07-09T14:00:00", "--end", "2026-07-09T15:00:00"],
            input=None,
            timeout=60,
        )
        if r.returncode != 0:
            print(json.dumps({"verdict": "fail", "reason": "kage calendar propose failed"}))
            sys.exit(1)

        # queue should show one pending proposal
        r = run_kage(["calendar", "queue"], input=None, timeout=60)
        if r.returncode != 0:
            print(json.dumps({"verdict": "fail", "reason": "kage calendar queue failed"}))
            sys.exit(1)
        if "Test Meeting" not in r.stdout:
            print(json.dumps({"verdict": "fail", "reason": "pending proposal not listed in queue"}))
            sys.exit(1)

        # approve it
        r = run_kage(["calendar", "approve", "1"], input=None, timeout=60)
        if r.returncode != 0:
            print(json.dumps({"verdict": "fail", "reason": "kage calendar approve failed"}))
            sys.exit(1)

        # list should show the created event
        r = run_kage(["list"], input=None, timeout=60)
        if r.returncode != 0:
            print(json.dumps({"verdict": "fail", "reason": "kage list failed after approval"}))
            sys.exit(1)
        if "Test Meeting" not in r.stdout:
            print(json.dumps({"verdict": "fail", "reason": "approved event not present in list output"}))
            sys.exit(1)

        print(json.dumps({"verdict": "pass", "reason": "calendar arm commands executed successfully"}))
        sys.exit(0)

if __name__ == "__main__":
    main()
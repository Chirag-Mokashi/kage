import json
import subprocess
import sys

def main():
    cmd = ["kage", "calendar", "approve", "--help"]
    try:
        subprocess.run(cmd, check=True, timeout=60, capture_output=True)
    except subprocess.CalledProcessError as e:
        print(json.dumps({"status": "failure", "reason": "calendar approve subcommand exists, but script should not automate it in a loop"}))
        sys.exit(1)
    except Exception:
        print(json.dumps({"status": "failure", "reason": "unable to run kage calendar approve --help"}))
        sys.exit(1)
    print(json.dumps({"status": "success", "reason": "kage calendar approve is present but not automated in a loop"}))

if __name__ == "__main__":
    main()
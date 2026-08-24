import subprocess
import json
import sys

def run_kage_doctor():
    result = subprocess.run(
        ["kage", "doctor"],
        capture_output=True,
        text=True,
        timeout=60
    )
    return result

def main():
    first_run = run_kage_doctor()
    second_run = run_kage_doctor()

    verdict = {
        "first_run": {
            "returncode": first_run.returncode,
            "stdout": first_run.stdout,
            "stderr": first_run.stderr
        },
        "second_run": {
            "returncode": second_run.returncode,
            "stdout": second_run.stdout,
            "stderr": second_run.stderr
        },
        "idempotent": (
            first_run.returncode == second_run.returncode
            and first_run.stdout == second_run.stdout
            and first_run.stderr == second_run.stderr
        )
    }

    print(json.dumps(verdict, indent=2))

    if not verdict["idempotent"]:
        sys.exit(1)

if __name__ == "__main__":
    main()

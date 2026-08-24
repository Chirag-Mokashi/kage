import json
import os
import shutil
import subprocess
import sys

def main():
    KAGE_HOME = "/tmp/kage-test-home"
    os.environ["KAGE_HOME"] = KAGE_HOME

    # Clean slate
    if os.path.exists(KAGE_HOME):
        shutil.rmtree(KAGE_HOME)

    # Ensure parent dir exists
    os.makedirs(KAGE_HOME, exist_ok=True)

    # Create a dummy indexes dir so we can delete the db file
    indexes_dir = os.path.join(KAGE_HOME, "indexes")
    os.makedirs(indexes_dir, exist_ok=True)

    # Create a dummy kage.db so we can delete it
    db_path = os.path.join(indexes_dir, "kage.db")
    open(db_path, "w").close()

    # Delete the index file to simulate corruption/missing index
    os.remove(db_path)

    # Run kage doctor and capture output
    try:
        result = subprocess.run(
            ["kage", "doctor"],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except subprocess.TimeoutExpired:
        verdict = {
            "test": "kage_doctor_missing_index",
            "status": "failure",
            "reason": "command timed out",
        }
        print(json.dumps(verdict))
        sys.exit(1)

    # Determine verdict
    if result.returncode != 0:
        verdict = {
            "test": "kage_doctor_missing_index",
            "status": "success",
            "reason": "command failed as expected",
            "stderr": result.stderr,
            "stdout": result.stdout,
        }
    else:
        verdict = {
            "test": "kage_doctor_missing_index",
            "status": "failure",
            "reason": "command succeeded unexpectedly",
            "stdout": result.stdout,
            "stderr": result.stderr,
        }

    print(json.dumps(verdict))
    sys.exit(0 if verdict["status"] == "success" else 1)

if __name__ == "__main__":
    main()
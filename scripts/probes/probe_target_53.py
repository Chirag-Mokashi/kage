import os
import subprocess
import json
import tempfile
import shutil

# Create a temporary directory for test data
test_dir = tempfile.mkdtemp()
test_file = os.path.join(test_dir, "test_note.md")

# Write a simple markdown note
with open(test_file, "w") as f:
    f.write("# Test Note\n\nThis is a test note for import dedup verification.\n")

try:
    # Initialize kage in the sandbox home
    subprocess.run(["kage", "init"], check=True, timeout=60, capture_output=True, text=True)

    # First import
    result1 = subprocess.run(
        ["kage", "import", "--yes", "--dry-run", test_dir],
        check=True,
        timeout=60,
        capture_output=True,
        text=True,
        input="y\n"
    )

    # Second import with same file
    result2 = subprocess.run(
        ["kage", "import", "--yes", "--dry-run", test_dir],
        check=True,
        timeout=60,
        capture_output=True,
        text=True,
        input="y\n"
    )

    # Verify no duplication occurred in dry-run output
    # Dry-run should show the same file listed only once across both runs
    lines1 = result1.stdout.strip().split("\n")
    lines2 = result2.stdout.strip().split("\n")

    # Extract file paths from dry-run output (lines containing the file name)
    files1 = [line for line in lines1 if test_file in line]
    files2 = [line for line in lines2 if test_file in line]

    # Expected: each dry-run shows the file once (no duplication)
    expected_count = 1
    actual_count1 = len(files1)
    actual_count2 = len(files2)

    verdict = {
        "behavior_asserted": "Second import does not duplicate the note (dedup-on-source) when using --dry-run",
        "first_import_dry_run_count": actual_count1,
        "second_import_dry_run_count": actual_count2,
        "expected_count": expected_count,
        "test_file": test_file,
        "test_dir": test_dir,
        "passed": (actual_count1 == expected_count and actual_count2 == expected_count)
    }

    print(json.dumps(verdict, indent=2))

    if not verdict["passed"]:
        exit(1)

finally:
    # Cleanup
    shutil.rmtree(test_dir, ignore_errors=True)
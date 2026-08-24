import os
import subprocess
import sys
import tempfile
import shutil
from pathlib import Path

def main():
    sandbox = Path(tempfile.mkdtemp(prefix="kage_test_"))
    os.environ["HOME"] = str(sandbox)
    kage_home = sandbox / ".kage"

    # Initialize kage
    subprocess.run(["kage", "init"], timeout=60, check=True, capture_output=True)

    # Create a temporary note file to import
    note_dir = sandbox / "notes"
    note_dir.mkdir()
    note_file = note_dir / "test.md"
    note_file.write_text("This is a test note for race condition check.")

    # Import the note
    subprocess.run(["kage", "import", str(note_dir)], timeout=60, check=True, capture_output=True)

    # Reindex to ensure embedding is triggered
    subprocess.run(["kage", "reindex"], timeout=60, check=True, capture_output=True)

    # Immediately ask a question that should use the embedded note
    result = subprocess.run(
        ["kage", "ask", "What is the content of the test note?"],
        timeout=60,
        capture_output=True,
        text=True,
        input="y\n"
    )

    # Check that the answer contains the expected text
    if "test note for race condition check" not in result.stdout.lower():
        print({"verdict": "fail", "reason": "kage ask did not return expected content from the note"})
        sys.exit(1)

    print({"verdict": "pass", "reason": "kage remember->ask pipeline completed without race condition"})

if __name__ == "__main__":
    main()
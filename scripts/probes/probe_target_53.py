import json
import os
import subprocess
import tempfile
import shutil

def main():
    with tempfile.TemporaryDirectory() as tmpdir:
        md_file = os.path.join(tmpdir, "test.md")
        with open(md_file, "w") as f:
            f.write("# Test Note\nThis is a test note for import dedup.\n")

        kage_dir = os.path.expanduser("~/.kage")
        if os.path.exists(kage_dir):
            shutil.rmtree(kage_dir)

        r0 = subprocess.run(["kage", "init"], input="y\n", timeout=60)
        if r0.returncode != 0:
            print(json.dumps({"verdict": "fail", "reason": "init failed", "stderr": r0.stderr.decode()}))
            return

        r1 = subprocess.run(["kage", "import", md_file], input="y\n", timeout=60)
        if r1.returncode != 0:
            print(json.dumps({"verdict": "fail", "reason": "first import failed", "stderr": r1.stderr.decode()}))
            return

        r2 = subprocess.run(["kage", "import", md_file], input="y\n", timeout=60)
        if r2.returncode != 0:
            print(json.dumps({"verdict": "fail", "reason": "second import failed", "stderr": r2.stderr.decode()}))
            return

        r3 = subprocess.run(["kage", "list", "--limit", "10"], timeout=60, capture_output=True, text=True)
        if r3.returncode != 0:
            print(json.dumps({"verdict": "fail", "reason": "list failed", "stderr": r3.stderr}))
            return

        lines = [l for l in r3.stdout.splitlines() if l.strip()]
        if len(lines) != 1:
            print(json.dumps({"verdict": "fail", "reason": "duplicate import detected", "output": r3.stdout}))
            return

        print(json.dumps({"verdict": "pass"}))

if __name__ == "__main__":
    main()
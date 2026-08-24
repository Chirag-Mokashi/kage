import subprocess, json, tempfile, os, sys

def main():
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
        f.write("# Test note for Target 54\nThis is a test note to verify default project inference.")
        note_path = f.name

    try:
        result = subprocess.run(
            ["kage", "remember", note_path],
            input="y\n",
            timeout=60,
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            print(json.dumps({"status":"fail","reason":"kage remember failed","stderr":result.stderr}))
            sys.exit(1)

        status = subprocess.run(["kage", "status"], timeout=60, capture_output=True, text=True)
        if status.returncode != 0:
            print(json.dumps({"status":"fail","reason":"kage status failed","stderr":status.stderr}))
            sys.exit(1)

        if "[test-data]" in status.stdout:
            print(json.dumps({"status":"fail","reason":"note landed in [test-data] instead of default project"}))
            sys.exit(1)

        print(json.dumps({"status":"pass","reason":"note landed in default project"}))
    finally:
        os.unlink(note_path)

if __name__ == "__main__":
    main()
import subprocess, json, sys, os, tempfile, shutil

def run_kage(args, input=None, timeout=60):
    cmd = ["kage"] + args
    try:
        result = subprocess.run(cmd, input=input, capture_output=True, text=True, timeout=timeout)
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "timeout"

def main():
    tmpdir = tempfile.mkdtemp()
    try:
        note_path = os.path.join(tmpdir, "note.md")
        with open(note_path, "w") as f:
            f.write("# Test Note\nThis is a test note for kage remember and ask.")

        code, out, err = run_kage(["remember", note_path], input="y\n", timeout=60)
        if code != 0:
            print(json.dumps({"status":"fail","reason":"remember_failed","returncode":code,"stderr":err}))
            sys.exit(1)

        code, out, err = run_kage(["ask", "--project", "test", "--limit", "1", "What is in the test note?"], timeout=60)
        if code != 0:
            print(json.dumps({"status":"fail","reason":"ask_failed","returncode":code,"stderr":err}))
            sys.exit(1)

        print(json.dumps({"status":"pass","remember_output":out,"ask_output":out}))
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

if __name__ == "__main__":
    main()
import subprocess, json, os, tempfile, shutil

def run_kage(args, input=None):
    return subprocess.run(["kage"] + args, input=input, capture_output=True, text=True, timeout=60)

def main():
    with tempfile.TemporaryDirectory() as td:
        os.chdir(td)
        run_kage(["init"])
        with open("note.md", "w") as f:
            f.write("# Test\nContent here.")
        run_kage(["remember", "note.md"])
        run_kage(["reindex"])
        r1 = run_kage(["reindex"])
        r2 = run_kage(["reindex"])
        verdict = {"reindex_idempotence": r1.returncode == 0 and r2.returncode == 0}
        print(json.dumps(verdict))
        exit(0 if verdict["reindex_idempotence"] else 1)
main()
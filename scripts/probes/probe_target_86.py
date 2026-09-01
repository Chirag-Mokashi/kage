import subprocess, json, sys, os, tempfile

def main():
    with tempfile.TemporaryDirectory() as td:
        os.environ['KAGE_DIR'] = td
        cmd = ["kage", "ask", "--limit", "1", "What is the capital of France?"]
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=60)
        out, err = p.stdout, p.stderr
        verdict = {
            "exit_code": p.returncode,
            "stdout": out,
            "stderr": err,
            "audit_record_created": "cloud-dispatch" in err or "cloud-dispatch" in out
        }
        print(json.dumps(verdict))
        sys.exit(1 if verdict["audit_record_created"] else 0)

if __name__ == "__main__":
    main()
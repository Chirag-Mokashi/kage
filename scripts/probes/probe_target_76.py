import subprocess, json, sys

def main():
    cmd = ["kage", "librarian", "queue"]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except Exception as e:
        print(json.dumps({"status":"error","message":str(e)}))
        sys.exit(1)
    data = {"status":"ok","command":cmd,"exit_code":res.returncode,"stdout":res.stdout,"stderr":res.stderr}
    print(json.dumps(data))
    sys.exit(0 if res.returncode == 0 else 1)

if __name__ == "__main__":
    main()
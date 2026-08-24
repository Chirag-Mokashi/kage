import json, subprocess, sys

def main():
    cmd = ["kage", "websearch", "status"]
    try:
        r = subprocess.run(cmd, timeout=60, capture_output=True, text=True)
    except Exception as e:
        print(json.dumps({"status":"error","message":str(e)}))
        sys.exit(1)
    ok = r.returncode == 0
    out = r.stdout.strip()
    print(json.dumps({"status":"ok" if ok else "fail","stdout":out,"stderr":r.stderr.strip()}))
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
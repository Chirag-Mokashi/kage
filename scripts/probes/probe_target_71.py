import subprocess, json, sys

def main():
    cmd = ["kage", "calendar", "queue"]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except Exception as e:
        print(json.dumps({"status":"error","reason":str(e)}))
        sys.exit(1)

    out = res.stdout.strip()
    err = res.stderr.strip()

    if res.returncode != 0:
        print(json.dumps({"status":"error","returncode":res.returncode,"stderr":err}))
        sys.exit(1)

    if not out:
        print(json.dumps({"status":"fail","reason":"empty queue output"}))
        sys.exit(1)

    print(json.dumps({"status":"pass","queue":out}))

if __name__ == "__main__":
    main()
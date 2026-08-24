import subprocess, json, sys

def run_kage():
    cmd = ["kage", "ask", "--cloud", "--provider", "", "what is 2+2"]
    try:
        result = subprocess.run(
            cmd,
            input="y\n",
            capture_output=True,
            text=True,
            timeout=60
        )
    except Exception as e:
        verdict = {"status":"fail","reason":"exception", "error":str(e)}
        print(json.dumps(verdict))
        sys.exit(1)
    return result

def main():
    res = run_kage()
    if res.returncode != 0:
        verdict = {"status":"fail","reason":"nonzero return","returncode":res.returncode,"stdout":res.stdout,"stderr":res.stderr}
        print(json.dumps(verdict))
        sys.exit(1)
    out = res.stdout.lower()
    if "4" in out or "2+2" in out:
        verdict = {"status":"pass","returncode":res.returncode,"stdout":res.stdout}
        print(json.dumps(verdict))
    else:
        verdict = {"status":"fail","reason":"unexpected output","stdout":res.stdout}
        print(json.dumps(verdict))
        sys.exit(1)

if __name__ == "__main__":
    main()
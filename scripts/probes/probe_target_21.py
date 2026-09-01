import subprocess, json, sys
def main():
    r=subprocess.run(["kage","ask","--cloud","--provider","openrouter-fast","what is 2+2"],input="y\n",text=True,timeout=60,capture_output=True)
    v={"status":"success","output":r.stdout.strip()}
    if r.returncode!=0 or "4" not in r.stdout:
        v={"status":"failure","error":r.stderr.strip()}
        sys.exit(1)
    print(json.dumps(v))
if __name__=="__main__":
    main()
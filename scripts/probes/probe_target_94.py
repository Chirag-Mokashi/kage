import subprocess, json, sys

def run_kage_ask(question, **kw):
    cmd = ["kage", "ask", question]
    if kw.get("project"):
        cmd += ["--project", kw["project"]]
    if kw.get("cloud"):
        cmd.append("--cloud")
    if kw.get("provider"):
        cmd += ["--provider", kw["provider"]]
    if kw.get("think"):
        cmd.append("--think")
    if "limit" in kw:
        cmd += ["--limit", str(kw["limit"])]
    if kw.get("no_sources"):
        cmd.append("--no-sources")
    if kw.get("always_ask"):
        cmd.append("--always-ask")
    if kw.get("identity"):
        cmd += ["--identity", kw["identity"]]
    if kw.get("auto"):
        cmd.append("--auto")
    try:
        res = subprocess.run(cmd, input="y\n", timeout=60, capture_output=True, text=True)
        return res.returncode, res.stdout, res.stderr
    except subprocess.TimeoutExpired as e:
        return -1, "", str(e)

def main():
    code, out, err = run_kage_ask("¿Cómo se dice 'hola mundo' en Python?")
    verdict = {"status": "passed" if code == 0 else "failed", "returncode": code, "stdout": out, "stderr": err}
    print(json.dumps(verdict))
    sys.exit(0 if code == 0 else 1)

if __name__ == "__main__":
    main()
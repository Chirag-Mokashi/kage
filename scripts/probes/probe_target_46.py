import subprocess, json, sys, os

def run_kage(args, input=None):
    cmd = ["kage"] + args
    try:
        result = subprocess.run(cmd, input=input, text=True, capture_output=True, timeout=60)
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "timeout"

def main():
    verdict = {"canonical_show": None, "alias_show": None, "match": None, "error": None}

    # Detect a canonical identity name from the registry
    code, out, err = run_kage(["identity", "list"])
    if code != 0:
        verdict["error"] = f"identity list failed: {err}"
        print(json.dumps(verdict))
        sys.exit(1)

    identities = [line.strip() for line in out.splitlines() if line.strip()]
    if not identities:
        verdict["error"] = "no identities found"
        print(json.dumps(verdict))
        sys.exit(1)

    canonical = identities[0]
    alias = None
    for line in out.splitlines():
        if " -> " in line:
            alias = line.split(" -> ")[0].strip()
            break

    # Show canonical
    code, out1, err1 = run_kage(["identity", "show", canonical])
    verdict["canonical_show"] = {"code": code, "stdout": out1, "stderr": err1}

    # Show alias if exists
    if alias:
        code, out2, err2 = run_kage(["identity", "show", alias])
        verdict["alias_show"] = {"code": code, "stdout": out2, "stderr": err2}
        verdict["match"] = out1 == out2
    else:
        verdict["alias_show"] = None
        verdict["match"] = True

    print(json.dumps(verdict))
    sys.exit(0 if verdict["match"] else 1)

if __name__ == "__main__":
    main()
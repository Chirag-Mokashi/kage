import subprocess, json, sys

def run(cmd, timeout=10):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return out.returncode, out.stdout, out.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "timeout"

def check_help(cmd):
    code, out, err = run(cmd + ["--help"])
    if code != 0:
        return False, f"non-zero exit for {cmd}"
    if "Usage:" not in out:
        return False, f"missing Usage in {cmd}"
    return True, ""

def main():
    verdicts = {}
    base = ["kage"]
    ok, msg = check_help(base)
    verdicts["kage --help"] = {"ok": ok, "msg": msg}
    if not ok:
        print(json.dumps(verdicts)); sys.exit(1)

    subcommands = [
        "init", "use", "where", "remember", "import", "reindex", "list", "recall",
        "ask", "forget", "status", "doctor", "migrate", "chat", "serve", "code",
        "learn", "mcp", "arm", "scout", "librarian", "monitor", "sensitive",
        "calendar", "allow", "privacy", "identity", "websearch"
    ]

    for sub in subcommands:
        ok, msg = check_help(base + [sub])
        verdicts[f"kage {sub} --help"] = {"ok": ok, "msg": msg}
        if not ok:
            print(json.dumps(verdicts)); sys.exit(1)

    print(json.dumps(verdicts))

if __name__ == "__main__":
    main()
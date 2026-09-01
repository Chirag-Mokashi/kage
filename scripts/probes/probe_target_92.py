import subprocess, json, sys

def main():
    r0 = subprocess.run(["kage", "ask", "--cloud", "--limit", "1", "local_only"], input="y\n", timeout=60, capture_output=True, text=True)
    has_sources = "Sources" in r0.stdout
    verdict = {"test": "Target 92", "withheld": not has_sources, "stdout": r0.stdout, "stderr": r0.stderr}
    print(json.dumps(verdict))
    sys.exit(0 if not has_sources else 1)

if __name__ == "__main__":
    main()
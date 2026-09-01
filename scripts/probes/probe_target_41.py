import json
import subprocess
import sys

def run_kage_ask(question, project=None, cloud=False, provider=None, think=False, limit=None, no_sources=False, always_ask=False, identity=None, auto=False):
    cmd = ["kage", "ask"]
    if project:
        cmd.extend(["--project", project])
    if cloud:
        cmd.append("--cloud")
    if provider:
        cmd.extend(["--provider", provider])
    if think:
        cmd.append("--think")
    if limit is not None:
        cmd.extend(["--limit", str(limit)])
    if no_sources:
        cmd.append("--no-sources")
    if always_ask:
        cmd.append("--always-ask")
    if identity:
        cmd.extend(["--identity", identity])
    if auto:
        cmd.append("--auto")
    cmd.append(question)
    return subprocess.run(cmd, input="y\n", capture_output=True, text=True, timeout=60)

def main():
    result = run_kage_ask("wall-test-a", project="kage-wall-test-b")
    verdict = {
        "test": "Target 41: Same note, kage ask --project kage-wall-test-b 'wall-test-a' — NOT visible (the actual wall check) [test-data]",
        "question": "wall-test-a",
        "project": "kage-wall-test-b",
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "visible": "wall-test-a" not in result.stdout
    }
    print(json.dumps(verdict, indent=2))
    sys.exit(0 if verdict["visible"] else 1)

if __name__ == "__main__":
    main()
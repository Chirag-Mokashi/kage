import json
import subprocess
import threading
from typing import List, Tuple

def run_kage_ask_auto(identity: str, project: str, question: str) -> Tuple[str, int]:
    cmd = ["kage", "ask", "--auto", "--identity", identity, "--project", project, question]
    proc = subprocess.run(cmd, input="y\n", capture_output=True, text=True, timeout=60)
    return proc.stdout, proc.returncode

def main() -> int:
    verdict = {
        "test": "Two concurrent kage ask --auto calls (safe)",
        "threads": [],
        "outcomes": [],
        "passed": True
    }

    def worker(idx: int) -> None:
        identity = f"test_id_{idx}"
        project = f"test_proj_{idx}"
        question = f"Concurrent test question {idx}"
        out, code = run_kage_ask_auto(identity, project, question)
        verdict["threads"].append({"identity": identity, "project": project, "question": question})
        verdict["outcomes"].append({"thread": idx, "returncode": code, "output": out})

    threads: List[threading.Thread] = []
    for i in range(2):
        t = threading.Thread(target=worker, args=(i,))
        threads.append(t)
        t.start()

    for t in threads:
        t.join()

    for outcome in verdict["outcomes"]:
        if outcome["returncode"] != 0:
            verdict["passed"] = False

    print(json.dumps(verdict, indent=2))
    return 0 if verdict["passed"] else 1

if __name__ == "__main__":
    exit(main())
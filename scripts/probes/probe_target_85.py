import json
import subprocess
import sys
import tempfile
from pathlib import Path

def run_kage_ask_cloud(question: str) -> str:
    cmd = ["kage", "ask", "--cloud", question]
    result = subprocess.run(
        cmd,
        input="y\n",
        capture_output=True,
        text=True,
        timeout=60,
    )
    return result.stdout + result.stderr

def count_audit_records(audit_path: Path) -> int:
    if not audit_path.exists():
        return 0
    with open(audit_path, "r") as f:
        lines = f.readlines()
    return len([ln for ln in lines if ln.strip()])

def main():
    audit_path = Path.home() / ".kage" / "audit.jsonl"
    initial_count = count_audit_records(audit_path)

    questions = [
        "What is the capital of France?",
        "Explain quantum computing in simple terms.",
        "How do I install Python on Ubuntu?",
        "What are the symptoms of COVID-19?",
        "Describe the process of photosynthesis.",
    ]

    for q in questions:
        run_kage_ask_cloud(q)

    final_count = count_audit_records(audit_path)
    delta = final_count - initial_count

    verdict = {
        "initial_count": initial_count,
        "final_count": final_count,
        "delta": delta,
        "expected_delta": 5,
        "success": delta == 5,
    }

    print(json.dumps(verdict))
    sys.exit(0 if verdict["success"] else 1)

if __name__ == "__main__":
    main()
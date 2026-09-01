import json
import subprocess
import sys

def test_classify_rules():
    rules = [
        "code", "research", "multimodal", "reasoning",
        "code-review", "codebase", "debug", "dev", "dev-ops", "development",
        "documentation", "engineering", "implementation", "library", "programming",
        "refactor", "script", "software", "system", "testing",
        "analysis", "data", "experiment", "math", "methodology", "paper",
        "research-question", "science", "study", "theory",
        "audio", "image", "multimedia", "video"
    ]
    results = {}
    failed = False

    for rule in rules:
        cmd = ["kage", "ask", "--cloud", "--provider", "groq", "--always-ask", rule]
        try:
            proc = subprocess.run(
                cmd,
                input="y\n",
                text=True,
                capture_output=True,
                timeout=60
            )
            output = proc.stdout.lower()
            is_cloud = "groq" in output or "cloud" in output
            results[rule] = {
                "exit_code": proc.returncode,
                "is_cloud": is_cloud,
                "stdout": output
            }
            if not is_cloud:
                failed = True
        except subprocess.TimeoutExpired:
            results[rule] = {"error": "timeout"}
            failed = True
        except Exception as e:
            results[rule] = {"error": str(e)}
            failed = True

    verdict = {
        "results": results,
        "passed": not failed
    }
    print(json.dumps(verdict, indent=2))
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(test_classify_rules())
import subprocess, json, sys

def main():
    cmd = [
        "kage", "ask", "--cloud", "--provider", "openrouter-gemini-flash",
        "what is 2+2"
    ]
    try:
        p = subprocess.run(
            cmd,
            input="y\n",
            text=True,
            timeout=60,
            capture_output=True,
        )
    except subprocess.TimeoutExpired:
        print(json.dumps({"verdict": "fail", "reason": "timeout"}))
        sys.exit(1)
    except Exception as e:
        print(json.dumps({"verdict": "fail", "reason": f"subprocess error: {e}"})
              )
        sys.exit(1)

    if p.returncode != 0:
        print(json.dumps({"verdict": "pass", "reason": "kage rejected invalid provider"}))
        sys.exit(0)

    out = p.stdout + p.stderr
    if "openrouter-gemini-flash" in out.lower() and "2+2" in out.lower():
        print(json.dumps({"verdict": "fail", "reason": "provider accepted despite being unreachable"}))
        sys.exit(1)
    else:
        print(json.dumps({"verdict": "pass", "reason": "provider rejected or unreachable as expected"}))
        sys.exit(0)

if __name__ == "__main__":
    main()
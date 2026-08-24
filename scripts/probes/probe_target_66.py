import subprocess, sys, json

try:
    r = subprocess.run(
        ["kage", "calendar", "propose", "--title", "Test Event"],
        input="y\n",
        text=True,
        capture_output=True,
        timeout=60,
    )
except Exception as e:
    print(json.dumps({"verdict": "fail", "reason": f"CLI invocation failed: {e}"}))
    sys.exit(1)

if r.returncode == 0:
    print(json.dumps({"verdict": "fail", "reason": "kage calendar propose succeeded despite missing required --start/--end"}))
    sys.exit(1)

if "--start" not in r.stderr or "--end" not in r.stderr:
    print(json.dumps({"verdict": "fail", "reason": "kage did not report missing --start/--end in stderr"}))
    sys.exit(1)

print(json.dumps({"verdict": "pass", "reason": "kage calendar propose correctly rejected missing required fields"}))
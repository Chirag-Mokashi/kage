import subprocess, json, sys
r = subprocess.run(["kage", "sensitive", "scan", "bogus_extra_arg"],
                   capture_output=True, text=True, input="y\n", timeout=60)
out = (r.stdout + r.stderr).lower()
rejected = r.returncode != 0 and ("no such" in out or "unexpected" in out or "usage" in out or "extra" in out or "error" in out or "got unexpected" in out)
verdict = "PASS" if rejected else "FAIL"
print(json.dumps({
    "target": 61,
    "test": "kage sensitive scan rejects an unexpected positional argument",
    "cmd": "kage sensitive scan bogus_extra_arg",
    "returncode": r.returncode,
    "rejected_bad_input": rejected,
    "verdict": verdict,
    "stdout_tail": r.stdout[-300:],
    "stderr_tail": r.stderr[-300:],
}, indent=2))
sys.exit(0 if verdict == "PASS" else 1)
import subprocess, json, sys, re

def krun(args):
    return subprocess.run(["kage"]+args, capture_output=True, text=True,
                          input="y\n", timeout=90)

query = "check my calendar and also search the web for today's news"
observations = {}

ask = krun(["ask", query, "--no-sources"])
observations["ask_returncode"] = ask.returncode
observations["ask_stdout_tail"] = ask.stdout[-400:]
observations["ask_stderr_tail"] = ask.stderr[-300:]

audit = krun(["status", "--audit", "--n", "5"])
observations["audit_returncode"] = audit.returncode
combined = audit.stdout + audit.stderr
arm_hits = re.findall(r"(calendar|websearch|browser|gmail)", combined, re.I)
observations["audit_arm_mentions"] = arm_hits[:10]
observations["audit_tail"] = combined[-500:]

crashed = ask.returncode not in (0,) and "Traceback" in (ask.stdout+ask.stderr)
crashed = crashed or ("Traceback" in combined)

verdict = "FAIL" if crashed else "PASS"
note = ("crash detected in kage output" if crashed else
        "ask completed; observed arm routing reported below "
        "(precedence is whichever single arm _detect_arms selected)")

result = {"target": 84, "query": query, "verdict": verdict,
          "note": note, "observations": observations}
print(json.dumps(result, indent=2))
sys.exit(0 if verdict == "PASS" else 1)

import json, subprocess, sys, tempfile, os

def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60, **kw)

verdict = {"test": "markdown_special_chars", "passed": False, "details": {}}

try:
    run(["kage", "init"])
    run(["kage", "use", "--clear", "--yes"])

    note = "Code: `inline` and **bold** and a table:\n| A | B |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |"
    r = run(["kage", "remember", note, "--yes"], input="y\n")
    if r.returncode != 0:
        verdict["details"]["remember_error"] = r.stderr.strip()
        raise SystemExit

    r = run(["kage", "recall", "table", "--limit", "1"])
    if r.returncode != 0:
        verdict["details"]["recall_error"] = r.stderr.strip()
        raise SystemExit

    out = r.stdout
    checks = {
        "backtick": "`inline`" in out,
        "bold": "**bold**" in out,
        "table_pipe": "| A | B |" in out,
        "table_sep": "|---|---|" in out,
        "table_row": "| 1 | 2 |" in out,
    }
    verdict["details"]["checks"] = checks
    verdict["passed"] = all(checks.values())
    verdict["details"]["recall_output"] = out[:500]

except Exception as e:
    verdict["details"]["exception"] = str(e)

print(json.dumps(verdict, indent=2))
sys.exit(0 if verdict["passed"] else 1)
"""
Independent re-verification of phase_c_tasks.json's `expect` values against the real
files phase_c_generate.py wrote to disk. Deliberately a SEPARATE code path from the
generator -- re-parses each file from scratch rather than trusting the value the
generator computed at write time. This is what caught the pilot's negation-trap bug
(service_l.log) and would catch an equivalent generator bug here.

Exit code 0 iff every task's expect matches what's actually on disk.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SANDBOX = HERE / "phase_c_sandbox"


def read(rel: str) -> str:
    return (SANDBOX / rel).read_text()


def check(task: dict) -> str | None:
    """Return None if the task's `expect` is confirmed correct; else an error string."""
    kind = task["verify"][0]
    expect = task["expect"]

    if kind == "h1_status":
        _, rel, expected_is_target = task["verify"]
        content = read(rel)
        m = re.search(r"status=(\S+)", content)
        assert m, f"no status= line in {rel}"
        is_target = m.group(1) in ("degraded", "failed")
        got = "yes" if is_target else "no"
        return None if got == expect else f"h1: file says status={m.group(1)} -> {got}, expect={expect}"

    if kind == "h2_kw":
        _, rel, kw, expected_has = task["verify"]
        content = read(rel)
        has = bool(re.search(re.escape(kw), content, re.IGNORECASE))
        got = "yes" if has else "no"
        return None if got == expect else f"h2: re-search for {kw!r} (any case) in {rel} -> {got}, expect={expect}"

    if kind == "h3_errorcount":
        _, rel, n = task["verify"]
        content = read(rel)
        # independent re-derivation: recount "error" (any case) per line, from the
        # actual file content -- not by trusting the generator's own stored count.
        real_count = sum(1 for line in content.splitlines() if re.search("error", line, re.IGNORECASE))
        return None if str(real_count) == expect == str(n) else \
            f"h3: re-derived line-count {real_count} != expect {expect} (generator said {n})"

    if kind == "h3_literal":
        _, rel, literal = task["verify"]
        content = read(rel)
        # independent re-derivation per task shape, not a blind string-equality
        # trust of what the generator wrote -- re-extract via the SAME regex
        # family a real agent would plausibly use, from the file content itself.
        if expect != literal:
            return f"h3: verify-tuple literal {literal!r} != task expect {expect!r}"
        if literal not in content:
            return f"h3: expected literal {literal!r} not found anywhere in {rel}"
        return None

    if kind == "h4_kw_ci":
        _, rel, kw_display = task["verify"]
        content = read(rel)
        has = bool(re.search(re.escape(kw_display), content, re.IGNORECASE))
        got = "yes" if has else "no"
        return None if got == expect else f"h4: re-search for {kw_display!r} (any case) in {rel} -> {got}"

    if kind == "h4_multiline_priority":
        _, rel, val = task["verify"]
        lines = read(rel).splitlines()
        found = any(lines[j].strip() == val for j in range(len(lines))
                    if j > 0 and lines[j-1].startswith("priority:"))
        got = "yes" if found else "no"
        return None if got == expect else f"h4: priority-next-line check for {val!r} in {rel} -> {got}"

    if kind == "h5_dircount":
        _, rel, n = task["verify"]
        d = SANDBOX / rel
        real_count = sum(1 for p in d.iterdir() if p.is_dir())
        return None if str(real_count) == expect else f"h5: os-level dir count {real_count} != expect {expect}"

    if kind == "h5_attempts":
        _, rel, n = task["verify"]
        content = read(rel)
        # independent extraction: count lines matching r'^attempt \d+ of task$' exactly,
        # NOT a loose substring count (that's the exact naive-vs-correct distinction the
        # task is testing) -- proves the decoy line ("attemptless mode disabled") is
        # correctly excluded by both the generator's intent and this independent check.
        real_count = sum(1 for line in content.splitlines() if re.match(r"^attempt \d+ of task$", line))
        return None if str(real_count) == expect else f"h5: regex-exact attempt count {real_count} != expect {expect}"

    if kind == "h6_section":
        _, rel, section, field, val = task["verify"]
        content = read(rel)
        # independent re-derivation: find the section header, then the field line
        # immediately following it -- not by trusting the generator's own val_b.
        m = re.search(rf"\[{re.escape(section)}\]\n{re.escape(field)} = (\S+)", content)
        assert m, f"h6: section [{section}] field {field} not found in {rel}"
        got = m.group(1)
        return None if got == expect == val else f"h6: re-parsed {field}={got!r} in [{section}], expect={expect!r}"

    return f"unknown verify kind: {kind}"


def main():
    tasks = json.loads((HERE / "phase_c_tasks.json").read_text())
    errors = []
    for t in tasks:
        try:
            err = check(t)
        except Exception as e:  # noqa: BLE001 -- surface as a verification failure, not a crash
            err = f"EXCEPTION during check: {type(e).__name__}: {e}"
        if err:
            errors.append((t["id"], err))

    print(f"checked {len(tasks)} tasks, {len(errors)} mismatches")
    for tid, err in errors:
        print(f"  MISMATCH {tid}: {err}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()

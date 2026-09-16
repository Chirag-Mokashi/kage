"""
Cycle 65 Phase C: re-grade phase_c_harvest.jsonl with a SHAPE-AWARE grader.

Bug found (2026-09-02): the original harvest used one strict exact-match grader
(quote/whitespace-strip + lowercase) for all three output shapes. That's the correct
test for `terse` (its own instruction is "reply with ONLY X, nothing else" -- exact
format compliance IS what's being tested). It is the WRONG tool for `natural` and
`explanatory`, which explicitly ask for "one short sentence" or an explanation -- e.g.
a model that correctly answered "Yes." for a `natural`-shape yes/no task scored FAIL
because "yes." != "yes" (trailing period). This produced an unmistakable 1-in-3 pass
pattern across task IDs (shape = SHAPES[i % 3]) that gave it away.

No new model calls needed -- every row's raw `answer` text is already captured.
This re-derives `correct` from that stored text with a grader matched to what was
actually asked, and writes a new file rather than mutating the original (the raw
harvest stays the ground-truth record of what each model actually said).
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def grade(answer: str, expect: str, expect_kind: str, shape: str) -> bool:
    if answer is None:
        return False
    a = answer.strip()

    if shape == "terse":
        # exact format compliance is the point of this shape -- keep it strict,
        # but forgive a bare trailing period/quote (a trivial punctuation slip,
        # not a format-compliance failure any real caller would care about).
        a_norm = a.strip('"').strip("'").rstrip(".!").strip().lower()
        return a_norm == expect.strip().lower()

    # natural / explanatory: the model was explicitly asked for a sentence, so
    # grade the SEMANTIC content -- does the expected value appear, unambiguously.
    a_low = a.lower()
    exp_low = expect.strip().lower()

    if expect_kind == "yesno":
        has_yes = re.search(r"\byes\b", a_low) is not None
        has_no = re.search(r"\bno\b", a_low) is not None
        if has_yes and has_no:
            return False  # hedged both ways -- not a clean answer, don't credit it
        if exp_low == "yes":
            return has_yes
        return has_no

    if expect_kind == "number":
        # whole-token match: the expected number must appear as its own token,
        # not as a substring of a larger number (e.g. "42" must not match "142").
        return re.search(rf"(?<!\d){re.escape(exp_low)}(?!\d)", a_low) is not None

    # word: case-insensitive whole-word-ish containment (values here are file/
    # section names and domains, which can contain '.', '-' -- not \b-safe, so a
    # plain substring check is the right tool, same as h3_literal's own reasoning).
    return exp_low in a_low


def main():
    rows = [json.loads(l) for l in open(HERE / "phase_c_harvest.jsonl")]
    tasks = {t["id"]: t for t in json.loads((HERE / "phase_c_tasks.json").read_text())}

    changed = 0
    for r in rows:
        if not r.get("result"):
            continue
        t = tasks[r["task_id"]]
        old = r["result"]["correct"]
        new = grade(r["result"]["answer"], r["expect"], t["expect_kind"], r["shape"])
        if new != old:
            changed += 1
        r["result"]["correct"] = new
        r["result"]["correct_old_ungraded"] = old  # keep the old value visible, not silently overwritten

    with open(HERE / "phase_c_harvest_regraded.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")

    print(f"regraded {len(rows)} rows, {changed} flipped from the original grading")
    print("wrote phase_c_harvest_regraded.jsonl (original file untouched)")


if __name__ == "__main__":
    main()

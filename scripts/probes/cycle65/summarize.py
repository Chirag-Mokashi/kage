"""
Cycle 65 Phase A summarizer. Evaluates results.jsonl against Gate 1's
pre-registered threshold (docs/cycle-65-local-model-finetuning-evaluation.md
§4.6), written before this script was, and not touched to fit the outcome.

"Task passed" per category is defined ONCE, here, mechanically -- not eyeballed
per row:
  A1  class_correct
  A2  structural AND content   (two-level grade, cold review v3 -- both required)
  A3  constraint AND content   (a right answer via a broken constraint is a fail)
  A4  content_correct
  A5  (triage shape) class_correct AND format_ok
      (agent shape)  format AND content
"""
import json
import collections
from pathlib import Path

HERE = Path(__file__).resolve().parent


def task_passed(row: dict) -> bool:
    g = row["grade"]
    if g is None:
        return False
    cat = row["category"]
    if cat == "A1":
        return bool(g["class_correct"])
    if cat == "A2":
        return bool(g["structural"]) and bool(g["content"])
    if cat == "A3":
        return bool(g["constraint"]) and bool(g["content"])
    if cat == "A4":
        return bool(g["content_correct"])
    if cat == "A5":
        if "class_correct" in g:  # triage shape
            return bool(g["class_correct"]) and bool(g["format_ok"])
        return bool(g["format"]) and bool(g["content"])  # agent shape
    raise ValueError(cat)


def main():
    rows = [json.loads(line) for line in open(HERE / "results.jsonl")]

    # per (model, category): pass rate across all trials of all tasks in that category
    cat_stats = collections.defaultdict(lambda: [0, 0])  # (pass, total)
    # per (model, task_id): for spotting individual weak tasks within a passing category
    task_stats = collections.defaultdict(lambda: [0, 0])

    for r in rows:
        p = task_passed(r)
        cat_stats[(r["model"], r["category"])][0] += p
        cat_stats[(r["model"], r["category"])][1] += 1
        task_stats[(r["model"], r["task_id"])][0] += p
        task_stats[(r["model"], r["task_id"])][1] += 1

    print("=" * 78)
    print("Cycle 65 Phase A -- pass@5 by category")
    print("=" * 78)
    models = sorted({r["model"] for r in rows})
    cats = ["A1", "A2", "A3", "A4", "A5"]
    header = f"{'category':10}" + "".join(f"{m:>20}" for m in models)
    print(header)
    gate1_candidates = []  # (model, category, pass_rate) where pass_rate < 90%
    for cat in cats:
        line = f"{cat:10}"
        for m in models:
            p, t = cat_stats[(m, cat)]
            rate = 100 * p / t if t else float("nan")
            line += f"{p:>4}/{t:<4} {rate:5.1f}%".rjust(20)
            if rate < 90:
                gate1_candidates.append((m, cat, rate, p, t))
        print(line)
    print()

    # overall
    total_pass = sum(p for p, t in cat_stats.values())
    total_n = sum(t for p, t in cat_stats.values())
    print(f"OVERALL: {total_pass}/{total_n} = {100*total_pass/total_n:.1f}%")
    print()

    print("=" * 78)
    print("GATE 1 evaluation (docs/cycle-65-local-model-finetuning-evaluation.md §4.6)")
    print("  PROCEED  if any category < 70% pass (>30% fail) on a real dependency")
    print("  STOP     if every category >= 90% pass")
    print("  AMBIGUOUS BAND (70-90% pass, inclusive) -> STOP, record as backlog item")
    print("=" * 78)
    if not gate1_candidates:
        print("Every (model, category) pair scored >=90% pass. GATE 1: STOP.")
        print("The local tier is already at its ceiling for kage's real job.")
    else:
        proceed = [c for c in gate1_candidates if c[2] < 70]
        ambiguous = [c for c in gate1_candidates if 70 <= c[2] < 90]
        if proceed:
            print(f"PROCEED past Gate 1 -- {len(proceed)} (model, category) pair(s) below 70%:")
            for m, cat, rate, p, t in sorted(proceed, key=lambda x: x[2]):
                print(f"  {m:20} {cat}  {p}/{t} = {rate:.1f}%")
        if ambiguous:
            print(f"\nAmbiguous band (70-90%), {len(ambiguous)} pair(s) -- Gate 1 says STOP for "
                  f"these, record as backlog:")
            for m, cat, rate, p, t in sorted(ambiguous, key=lambda x: x[2]):
                print(f"  {m:20} {cat}  {p}/{t} = {rate:.1f}%")
        if not proceed:
            print("\nNo category is below 70% for either model. GATE 1: STOP (with backlog "
                  "note(s) above, if any).")

    # weakest individual tasks, for the backlog note regardless of gate outcome
    print()
    print("=" * 78)
    print("Weakest individual tasks (pass < 5/5), for the record")
    print("=" * 78)
    weak = [(k, v) for k, v in task_stats.items() if v[0] < v[1]]
    for (model, tid), (p, t) in sorted(weak, key=lambda x: (x[1][0], x[0])):
        print(f"  {model:20} {tid:8} {p}/{t}")
    if not weak:
        print("  (none -- every task scored 5/5 on both models)")


if __name__ == "__main__":
    main()

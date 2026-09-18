"""
Cycle 65 Phase C0 summarizer. Same pass/fail definition as summarize.py's
task_passed() -- deliberately re-imported rather than re-implemented, so a C0
number and a Phase A number are always computed the same way.

Usage:
  python3 c0_summarize.py results_c0_baseline.jsonl [results_c0_variant.jsonl ...]
"""
import collections
import json
import sys
from pathlib import Path

from summarize import task_passed

HERE = Path(__file__).resolve().parent

# A5-05 / A5-08 are triage-shape tasks whose "simple" label is contested: the
# questions are genuinely conventional-answer questions ("how many continents",
# "is a tomato a fruit"). Reported separately so a headline number never quietly
# depends on whether we accept those labels. NOT dropped -- surfaced.
DISPUTED = {"A5-05", "A5-08"}
# Which prompt each A5 shape actually goes through -- the agent-prompt variant
# cannot possibly move a triage-shape task, and vice versa.
TRIAGE = {f"A5-{i:02d}" for i in range(1, 9)}


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in open(path)]


def report(label: str, rows: list[dict]) -> None:
    per_task = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        k = (r["model"], r["task_id"])
        per_task[k][0] += task_passed(r)
        per_task[k][1] += 1

    models = sorted({r["model"] for r in rows})
    print("=" * 78)
    print(f"{label}   ({len(rows)} rows)")
    print("=" * 78)
    for m in models:
        tasks = sorted(t for (mm, t) in per_task if mm == m)
        tri = [t for t in tasks if t in TRIAGE]
        agent = [t for t in tasks if t not in TRIAGE]

        def agg(ts):
            p = sum(per_task[(m, t)][0] for t in ts)
            n = sum(per_task[(m, t)][1] for t in ts)
            return p, n, (100 * p / n if n else float("nan"))

        ap, an, arate = agg(tasks)
        tp, tn, trate = agg(tri)
        gp, gn, grate = agg(agent)
        up, un, urate = agg([t for t in tasks if t not in DISPUTED])
        print(f"\n  {m}")
        print(f"    A5 overall            {ap:3}/{an:<3} {arate:5.1f}%")
        print(f"      triage half         {tp:3}/{tn:<3} {trate:5.1f}%   (_triage_simple prompt)")
        print(f"      agent half          {gp:3}/{gn:<3} {grate:5.1f}%   (_AGENT_SYSTEM prompt)")
        print(f"    excl. disputed labels {up:3}/{un:<3} {urate:5.1f}%   (drops {sorted(DISPUTED)})")
        failing = [(t, per_task[(m, t)]) for t in tasks if per_task[(m, t)][0] < per_task[(m, t)][1]]
        if failing:
            print("    failing tasks:")
            for t, (p, n) in sorted(failing, key=lambda x: x[1][0]):
                note = "  [disputed label]" if t in DISPUTED else ""
                half = "triage" if t in TRIAGE else "agent "
                print(f"      {t}  {half}  {p}/{n}{note}")
        else:
            print("    failing tasks: none")
    print()


def main():
    paths = sys.argv[1:] or ["results_c0_baseline.jsonl"]
    for p in paths:
        path = Path(p)
        if not path.is_absolute():
            path = HERE / path
        report(path.name, load(path))


if __name__ == "__main__":
    main()

"""
Cycle 65 Phase C: build the frozen training/dev/held-out split from the corrected
harvest (phase_c_harvest_regraded.jsonl -- the original grading bug's fix, §6.3/§8).

Selection per task, same rule as the pilot (§6.3 step 5): prefer qwen3:14b's own
verified-correct trajectory; fall back to qwen3.5:9b-mlx's, tagged with its true origin.
One trajectory per task with >=1 correct trial; residue tasks (0 correct from either
model) are listed separately for hand-authoring, never silently dropped.
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from kage import engine as _engine  # noqa: E402

random.seed(650)


def build_messages(row: dict, task: dict) -> dict:
    steps = row["result"]["steps"]
    answer = row["result"]["answer"]
    system_prompt = _engine._AGENT_SYSTEM.format(
        cwd=str(HERE / "phase_c_sandbox"),
        kage_src=str(REPO_ROOT / "src" / "kage"),
        kage_home=str(Path.home() / ".kage"),
        serve_port=11435,
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": row["task"]},
    ]
    for s in steps:
        messages.append({"role": "assistant", "content": "",
                          "tool_calls": [{"type": "function",
                                          "function": {"name": "bash", "arguments": {"command": s["cmd"]}}}]})
        messages.append({"role": "tool", "content": s["output"]})
    messages.append({"role": "assistant", "content": answer})
    return {"messages": messages, "tools": [_engine._BASH_TOOL],
            "task_id": row["task_id"], "habit": row["habit"], "shape": row["shape"],
            "origin_model": row["model"]}


def main():
    rows = [json.loads(l) for l in open(HERE / "phase_c_harvest_regraded.jsonl")]
    tasks = {t["id"]: t for t in json.loads((HERE / "phase_c_tasks.json").read_text())}
    correct = [r for r in rows if (r["result"] or {}).get("correct")]

    chosen: dict[str, dict] = {}
    for r in correct:  # pass 1: prefer qwen3:14b's own
        if r["model"] == "qwen3:14b" and r["task_id"] not in chosen:
            chosen[r["task_id"]] = r
    for r in correct:  # pass 2: fill from qwen3.5:9b-mlx
        if r["task_id"] not in chosen:
            chosen[r["task_id"]] = r

    residue = sorted(set(tasks) - set(chosen))
    examples = [build_messages(r, tasks[r["task_id"]]) for r in chosen.values()]
    examples.sort(key=lambda e: e["task_id"])

    origin_counts: dict[str, int] = {}
    habit_counts: dict[str, int] = {}
    shape_counts: dict[str, int] = {}
    for e in examples:
        origin_counts[e["origin_model"]] = origin_counts.get(e["origin_model"], 0) + 1
        habit_counts[e["habit"]] = habit_counts.get(e["habit"], 0) + 1
        shape_counts[e["shape"]] = shape_counts.get(e["shape"], 0) + 1

    print(f"built {len(examples)} training examples ({len(residue)} residue: {residue})")
    print("origin:", origin_counts)
    print("habit:", habit_counts)
    print("shape:", shape_counts)

    with open(HERE / "phase_c_dataset.jsonl", "w") as f:
        for e in examples:
            f.write(json.dumps(e) + "\n")

    random.shuffle(examples)
    n_test = 55
    n_valid = 20
    test, valid, train = examples[:n_test], examples[n_test:n_test+n_valid], examples[n_test+n_valid:]
    d = HERE / "phase_c_data"
    d.mkdir(exist_ok=True)
    for name, split in [("train", train), ("valid", valid), ("test", test)]:
        with open(d / f"{name}.jsonl", "w") as f:
            for e in split:
                f.write(json.dumps({"messages": e["messages"], "tools": e["tools"]}) + "\n")
        print(name, len(split))

    with open(HERE / "phase_c_residue.json", "w") as f:
        json.dump([{"id": tid, "task": tasks[tid]["task"], "habit": tasks[tid]["habit"],
                     "expect": tasks[tid]["expect"]} for tid in residue], f, indent=2)
    print(f"wrote phase_c_residue.json ({len(residue)} tasks for hand-authoring)")


if __name__ == "__main__":
    main()

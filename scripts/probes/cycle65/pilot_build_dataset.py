"""
Cycle 65 Phase C pilot: convert harvested verified-correct trajectories
(pilot_harvest.jsonl) into MLX's {"messages": [...], "tools": [...]} chat format,
matching the real _AGENT_SYSTEM system prompt and the real bash-tool schema so the
distribution the tune sees matches the distribution run_agent actually produces
(engine.py's _AGENT_SYSTEM / _BASH_TOOL, imported directly -- not hand-copied, so this
can't silently drift from what ships).

Selection per task, §6.3 step 5: prefer qwen3:14b's own trajectory when it has a
verified-correct one; fall back to qwen3.5:9b-mlx's, tagged with its true origin model.
One trajectory per task -- 40 tasks in, 40 training examples out (a "pilot" pass@1 harvest,
not pass@k averaging).
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from kage import engine as _engine  # noqa: E402


def build_messages(row: dict) -> dict:
    task = row["task"]
    steps = row["result"]["steps"]
    answer = row["result"]["answer"]

    system_prompt = _engine._AGENT_SYSTEM.format(
        cwd=str(HERE / "pilot_sandbox"),
        kage_src=str(REPO_ROOT / "src" / "kage"),
        kage_home=str(Path.home() / ".kage"),
        serve_port=11435,
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": task},
    ]
    for s in steps:
        messages.append({
            "role": "assistant", "content": "",
            "tool_calls": [{"type": "function",
                             "function": {"name": "bash", "arguments": {"command": s["cmd"]}}}],
        })
        messages.append({"role": "tool", "content": s["output"]})
    messages.append({"role": "assistant", "content": answer})

    return {
        "messages": messages,
        "tools": [_engine._BASH_TOOL],
        "task_id": row["task_id"], "habit": row["habit"], "origin_model": row["model"],
    }


def main():
    rows = [json.loads(l) for l in open(HERE / "pilot_harvest.jsonl")]
    correct = [r for r in rows if (r["result"] or {}).get("correct")]

    chosen: dict[str, dict] = {}
    # pass 1: prefer qwen3:14b's own correct trajectory
    for r in correct:
        if r["model"] == "qwen3:14b" and r["task_id"] not in chosen:
            chosen[r["task_id"]] = r
    # pass 2: fill gaps from qwen3.5:9b-mlx, tagged
    for r in correct:
        if r["task_id"] not in chosen:
            chosen[r["task_id"]] = r

    examples = [build_messages(r) for r in chosen.values()]
    examples.sort(key=lambda e: e["task_id"])

    origin_counts: dict[str, int] = {}
    for e in examples:
        origin_counts[e["origin_model"]] = origin_counts.get(e["origin_model"], 0) + 1

    print(f"built {len(examples)} training examples from {len(chosen)} tasks")
    print("origin model breakdown:", origin_counts)
    with open(HERE / "pilot_dataset.jsonl", "w") as f:
        for e in examples:
            f.write(json.dumps(e) + "\n")
    print("wrote pilot_dataset.jsonl")


if __name__ == "__main__":
    main()

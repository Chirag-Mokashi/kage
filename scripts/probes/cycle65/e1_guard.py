"""
Cycle 65 Phase E1 -- can a LOOP-LEVEL GUARD fix the habits without touching weights?

Phase D showed a fine-tune moves these habits +28pp in-distribution and 0pp on A5.
This tests the cheaper lever: change the system's bias, not the model's. No retraining,
no adapter -- a deterministic pushback inside the ReAct loop.

The loop below MIRRORS engine.run_agent (engine.py:292-361) exactly, with the guard added
at the single decision point where it accepts a final answer (engine.py:334). It is a
mirror, not an import, because run_agent cannot be resumed once it returns -- the guard has
to live inside the loop. If engine.run_agent changes, re-diff this.

Variants:
  G0  no guard          -- must reproduce base, proving the mirror is faithful (control)
  G1  empty-result      -- about to answer while the last tool output was empty? push back once
  G2  G1 + verify-once  -- also push back when answering after a single command
"""
import json as _json
import os
import subprocess as _subprocess
import sys
import urllib.request as _urllib_req
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from kage.engine import _AGENT_SYSTEM, _BASH_TOOL, _DESTRUCTIVE, _run_bash  # noqa: E402

EMPTY_MARKERS = ("(no output)", "")

_PUSH_EMPTY = ("Your last command returned no output. An empty result is not automatically "
               "the answer: either run a different command to check, or state explicitly why "
               "an empty result IS the correct answer here.")
_PUSH_VERIFY = ("You are answering after a single command. Before you answer, verify that "
                "result with one different command, or state why no verification is needed.")


def _is_empty(out: str) -> bool:
    return str(out).strip().lower() in EMPTY_MARKERS


def run_agent_guarded(task: str, cfg: dict, max_steps: int = 10, variant: str = "G1") -> dict:
    cwd = str(Path.cwd())
    system_prompt = _AGENT_SYSTEM.format(
        cwd=cwd, kage_src=str(Path(cwd) / "src" / "kage"),
        kage_home=str(Path.home() / ".kage"), serve_port=cfg.get("serve_port", 11435))
    url = cfg.get("ollama_url", "http://localhost:11434") + "/api/chat"
    model = cfg.get("ollama_model", "qwen3:14b")
    num_ctx = cfg.get("ollama_num_ctx", 16384)
    bash_timeout = cfg.get("agent_bash_timeout", 120)

    messages = [{"role": "system", "content": system_prompt},
                {"role": "user", "content": task}]
    steps, answer, pushes = [], "", []

    for _ in range(max_steps):
        payload = {"model": model, "messages": messages, "tools": [_BASH_TOOL],
                   "stream": False, "think": False, "options": {"num_ctx": num_ctx}}
        req = _urllib_req.Request(url, data=_json.dumps(payload).encode(),
                                  headers={"Content-Type": "application/json",
                                           "User-Agent": "kage/0.46"})
        with _urllib_req.urlopen(req, timeout=120) as resp:
            data = _json.loads(resp.read())
        msg = data.get("message", {})
        tool_calls = msg.get("tool_calls") or []

        if not tool_calls:
            # ---- THE GUARD: the only divergence from engine.run_agent ----
            push = None
            if variant in ("G1", "G2") and steps and _is_empty(steps[-1]["output"]) \
                    and "empty" not in pushes:
                push = ("empty", _PUSH_EMPTY)
            elif variant == "G2" and len(steps) == 1 and "verify" not in pushes:
                push = ("verify", _PUSH_VERIFY)
            if push:
                pushes.append(push[0])
                messages.append({"role": "assistant", "content": msg.get("content", "")})
                messages.append({"role": "user", "content": push[1]})
                continue
            # --------------------------------------------------------------
            answer = msg.get("content", "").strip()
            break

        messages.append({"role": "assistant", "content": msg.get("content", ""),
                         "tool_calls": tool_calls})
        for tc in tool_calls:
            cmd = (tc.get("function") or {}).get("arguments", {}).get("command", "")
            output = ("[BLOCKED: destructive command — requires explicit user confirmation]"
                      if _DESTRUCTIVE.search(cmd) else _run_bash(cmd, timeout=bash_timeout))
            steps.append({"cmd": cmd, "output": output})
            messages.append({"role": "tool", "tool_call_id": tc.get("id", ""),
                             "content": output})
    else:
        answer = "(max steps reached without final answer)"

    return {"steps": steps, "answer": answer, "step_count": len(steps), "pushes": pushes}

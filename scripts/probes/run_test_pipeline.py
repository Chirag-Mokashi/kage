#!/usr/bin/env python3
"""Reusable triage -> non-Claude-cloud-generate -> local-execute pipeline for building
probes/live_checks/experiments, per .claude/skills/test-strategy/SKILL.md.

Proven live, 2026-08-13 (4 pilot runs, see docs/backlog.md): local alone fails to extract
guidance from the full skill document (gets derailed) but succeeds cleanly when handed
already-written code to materialize + run. A non-Claude cloud provider given the SAME full
document correctly named and applied the right technique unprompted. So: the full skill
goes to GENERATION (cloud), never to EXECUTION (local) -- that split is load-bearing, not
a style choice, and reversing it reproduces pilot 3's failure.

ponytail: no fallback across providers yet (see docs/backlog.md's "Shared cloud-provider
fallback utility" item, deferred to next quota reset) -- one provider, one attempt. No
progress streaming (see the /v1/agent timeout backlog item) -- this blocks until done.

Usage:
    uv run python scripts/probes/run_test_pipeline.py \\
        "<one-paragraph task: what to test and why>" \\
        <target-file-relative-to-repo-root> \\
        [--provider openrouter-reason] [--force-cloud] [--force-local]
"""
import argparse
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent / "src"))
from kage import cli as _cli
from kage import cloud as _cloud
from kage import engine

REPO = pathlib.Path(__file__).resolve().parent.parent.parent
SKILL_PATH = REPO / ".claude" / "skills" / "test-strategy" / "SKILL.md"

_GEN_SYSTEM = (
    "You are a precise Python test-script author. Output ONLY raw Python source code -- "
    "no markdown fences, no prose, no explanation before or after."
)

_EXEC_TASK_TEMPLATE = """Save the following Python script EXACTLY as given (byte for byte,
do not modify it) to {target} using a bash heredoc (`cat <<'EOF' > {target}` ... `EOF`),
then run it with `python3 {target}`. Do not describe what you are about to do -- every step
must be a real bash tool call. Your final answer must contain the real output from running
the script.

Use ONLY the heredoc method above to write the file. Do NOT use `python3 -c` with
`sys.stdin.read()` or any other approach that reads from stdin -- nothing pipes this
script's content into a command's stdin, so that approach silently writes an empty file.
After writing the file, verify it is non-trivial in size before running it (e.g. `wc -c
{target}` should report a size close to the script's real length, not a handful of bytes)
-- if it's suspiciously small, the heredoc failed and must be retried, not run anyway.

--- SCRIPT TO SAVE ---
{script}
--- END SCRIPT ---"""


def _strip_fences(text: str) -> str:
    gen = text.strip()
    if gen.startswith("```"):
        gen = gen.split("\n", 1)[1] if "\n" in gen else gen
        if gen.rstrip().endswith("```"):
            gen = gen.rstrip()[:-3]
    return gen


def run_pipeline(task: str, target: str, cfg: dict, provider: str, force_cloud: bool, force_local: bool) -> dict:
    log: dict = {"task": task, "target": target, "provider": provider}
    t0 = time.time()

    # ---- STAGE 1: triage ----
    is_simple = _triage(task, cfg, force_cloud, force_local, log)

    # ---- STAGE 2: generation ----
    if is_simple:
        script = _generate_local_direct(task, target, cfg, log)
    else:
        script = _generate_cloud(task, provider, cfg, log)
    if script is None:
        log["error"] = "generation produced no script"
        log["elapsed_s"] = round(time.time() - t0, 1)
        return log

    # Cache immediately -- a failed execute stage must not lose paid-for cloud generation.
    cache_path = REPO / (target + ".generated")
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(script)
    log["generated_cached_to"] = str(cache_path.relative_to(REPO))

    # ---- STAGE 3: local materializes + executes ----
    exec_task = _EXEC_TASK_TEMPLATE.format(target=target, script=script)
    t_exec = time.time()
    result = engine.run_agent(exec_task, cfg, max_steps=6)
    log["execute"] = {
        "elapsed_s": round(time.time() - t_exec, 1),
        "step_count": result.get("step_count"),
        "answer": result.get("answer"),
        "steps": result.get("steps"),
    }
    log["elapsed_s"] = round(time.time() - t0, 1)

    target_path = REPO / target
    ok, target_size = _verify_target_written(target_path, len(script))
    log["target_size_bytes"] = target_size
    log["expected_size_bytes"] = len(script)
    log["saved_to"] = target if ok else None
    if ok:
        # execution wrote real content -- the cache served its purpose, drop it.
        cache_path.unlink(missing_ok=True)
    else:
        log["warning"] = (
            f"target file is missing, empty, or suspiciously small ({target_size}b vs "
            f"{len(script)}b expected) despite execute stage completing -- the generated "
            f"script survives at {log['generated_cached_to']}, retry execution from that "
            f"cache (--retry-execute) instead of regenerating"
        )
    return log


def _verify_target_written(target_path: pathlib.Path, expected_len: int) -> tuple[bool, int]:
    """A file existing (or having a stray byte or two) is not evidence the heredoc actually
    worked -- require the written size to be in the right ballpark of what was meant to be
    written. Threshold is deliberately loose (50%) since trailing-newline/encoding deltas
    are normal; anything below that means the write essentially failed."""
    if not target_path.exists():
        return False, 0
    size = target_path.stat().st_size
    return size >= max(expected_len * 0.5, 10), size


def _triage(task: str, cfg: dict, force_cloud: bool, force_local: bool, log: dict) -> bool:
    if force_cloud:
        log["triage"] = {"forced": "complex"}
        return False
    if force_local:
        log["triage"] = {"forced": "simple"}
        return True
    t = time.time()
    is_simple = _cli._triage_simple(task, cfg)
    log["triage"] = {"elapsed_s": round(time.time() - t, 1), "verdict": "simple" if is_simple else "complex"}
    return is_simple


def _generate_cloud(task: str, provider: str, cfg: dict, log: dict) -> str | None:
    skill_text = SKILL_PATH.read_text()
    user_msg = f"""Reference document (kage's testing-strategy skill):

{skill_text}

Task: {task}

Using section 2 of the reference document, pick the correct test-design technique, apply
it to choose concrete values/cases, and write a complete Python script implementing it.
Prefer zero-LLM-cost checks (grep/subprocess/file reads) per section 8's conventions, and
print a structured JSON report at the end. Output only the Python source code."""
    t = time.time()
    try:
        generated = _cloud._call_cloud(provider, _GEN_SYSTEM, user_msg, cfg)
    except Exception as e:
        log["generate"] = {"stage": "cloud", "elapsed_s": round(time.time() - t, 1), "error": f"{type(e).__name__}: {e}"}
        return None
    script = _strip_fences(generated)
    log["generate"] = {"stage": "cloud", "provider": provider, "elapsed_s": round(time.time() - t, 1), "chars": len(script)}
    return script


def _generate_local_direct(task: str, target: str, cfg: dict, log: dict) -> str | None:
    """Simple-rated tasks skip cloud generation -- local both designs and writes the
    script directly in one run_agent call, without the full skill document (proven to
    derail local; see module docstring)."""
    task_full = (
        f"{task}\n\nWrite a Python script implementing this and save it to {target} "
        f"using a bash heredoc, exactly as you design it -- do not run it yet, a later "
        f"step will. Do not describe what you will do -- call the bash tool."
    )
    t = time.time()
    result = engine.run_agent(task_full, cfg, max_steps=6)
    log["generate"] = {"stage": "local_direct", "elapsed_s": round(time.time() - t, 1), "step_count": result.get("step_count")}
    path = REPO / target
    return path.read_text() if path.exists() else None


def retry_execute_from_cache(target: str, cfg: dict) -> dict:
    """Re-run only the execute stage from a previously-cached generation -- for when
    execution failed (e.g. an empty target file) but generation itself already succeeded
    and shouldn't be paid for again."""
    cache_path = REPO / (target + ".generated")
    if not cache_path.exists():
        return {"error": f"no cache at {cache_path.relative_to(REPO)} -- nothing to retry"}
    script = cache_path.read_text()
    log: dict = {"target": target, "retried_from_cache": str(cache_path.relative_to(REPO))}
    exec_task = _EXEC_TASK_TEMPLATE.format(target=target, script=script)
    t_exec = time.time()
    result = engine.run_agent(exec_task, cfg, max_steps=6)
    log["execute"] = {
        "elapsed_s": round(time.time() - t_exec, 1),
        "step_count": result.get("step_count"),
        "answer": result.get("answer"),
        "steps": result.get("steps"),
    }
    target_path = REPO / target
    ok, target_size = _verify_target_written(target_path, len(script))
    log["target_size_bytes"] = target_size
    log["expected_size_bytes"] = len(script)
    log["saved_to"] = target if ok else None
    if ok:
        cache_path.unlink(missing_ok=True)
    return log


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("task", help="One-paragraph description of what to test and why (ignored with --retry-execute)")
    parser.add_argument("target", help="Target file path, relative to repo root (e.g. scripts/probes/probe_foo.py)")
    parser.add_argument("--provider", default="openrouter-reason", help="Non-Claude cloud provider for the generation stage")
    parser.add_argument("--force-cloud", action="store_true", help="Skip triage, always route generation to cloud")
    parser.add_argument("--force-local", action="store_true", help="Skip triage, always generate locally")
    parser.add_argument("--retry-execute", action="store_true", help="Skip triage+generation; re-run execution from target+'.generated' cache")
    args = parser.parse_args()

    cfg_path = pathlib.Path.home() / ".kage" / "config.json"
    cfg = json.loads(cfg_path.read_text()) if cfg_path.exists() else {}

    if args.retry_execute:
        result = retry_execute_from_cache(args.target, cfg)
    else:
        result = run_pipeline(args.task, args.target, cfg, args.provider, args.force_cloud, args.force_local)
    print(json.dumps(result, indent=2, default=str))

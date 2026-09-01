from __future__ import annotations

import json
import os

import typer

from kage import cloud as _cloud
from kage import runtime


def learn(
    task_class: str = typer.Option(None, "--class", help="Task class (code/research/reasoning/multimodal/chat)"),
    librarian: bool = typer.Option(False, "--librarian", help="Run learning pass for Librarian EPM corrections"),
    accept: bool = typer.Option(False, "--accept", help="Accept and save pending generated prompts"),
    status: bool = typer.Option(False, "--status", help="Show current active prompts per class"),
    rollback: str = typer.Option(None, "--rollback", help="Roll back named class to previous version"),
) -> None:
    """Improve local model quality by learning from kage-corrections."""
    from kage.learn import (
        ALL_CLASSES,
        _count_corrections,
        _count_total_corrections,
        accept_pending,
        run_learning_pass,
        run_librarian_learning_pass,
    )
    from kage.learn import (
        rollback as _learn_rollback,
    )

    cfg = runtime.config.data
    pending_path = runtime.config.home / "pending_learned.json"
    learned_path = runtime.config.home / "learned_prompts.json"

    if accept:
        result = accept_pending(task_class, home=runtime.config.home)
        if not result["ok"]:
            if result["reason"] == "no_pending":
                typer.echo("[kage] No pending learned prompts. Run 'kage learn' first.")
                raise typer.Exit(code=0)
            elif result["reason"] == "corrupted":
                typer.echo("[kage] Corrupted pending_learned.json.")
                raise typer.Exit(code=1)
            elif result["reason"] == "class_not_pending":
                typer.echo(f"[kage] No pending prompt for class '{result['task_class']}'.")
                raise typer.Exit(code=0)
        else:
            for item in result["accepted"]:
                typer.echo(f"[kage] Saved {item['task_class']} rules → {item['version']} ({item['correction_count']} corrections)")

    elif status:
        if not learned_path.exists():
            typer.echo("No learned prompts yet.")
            raise typer.Exit(code=0)
        try:
            data = json.loads(learned_path.read_text())
        except (OSError, ValueError):
            typer.echo("[kage] Corrupted learned_prompts.json.")
            raise typer.Exit(code=1)
        for cls in ALL_CLASSES:
            if cls in data and data[cls].get("active"):
                active = data[cls]["active"]
                entry = data[cls]["versions"][active]
                rule_count = len([ln for ln in entry["prompt"].splitlines() if ln.strip().startswith("- ")])
                typer.echo(f"  {cls:<12} {active}  {entry['date']}  {entry['correction_count']} corrections  {rule_count} rules")
            else:
                typer.echo(f"  {cls:<12} (no learned prompt)")
        for key in ["librarian"]:
            if key in data and data[key].get("active"):
                active = data[key]["active"]
                entry = data[key]["versions"][active]
                rule_count = len([ln for ln in entry["prompt"].splitlines() if ln.strip().startswith("- ")])
                typer.echo(f"  {key:<12} {active}  {entry['date']}  {entry['correction_count']} corrections  {rule_count} rules")
            else:
                typer.echo(f"  {'librarian':<12} (no learned prompt)")
        try:
            from kage.learn import _count_corrections
            ctm_count = _count_corrections("kage-ctm-librarian", home=runtime.config.home)
            typer.echo(f"  {'ctm':<12} {ctm_count} approved precedents")
        except Exception:
            pass

    elif rollback:
        result = _learn_rollback(rollback, home=runtime.config.home)
        if not result["ok"]:
            if result["reason"] == "nothing":
                typer.echo(f"[kage] Nothing to roll back for '{rollback}'.")
                raise typer.Exit(code=0)
            elif result["reason"] == "corrupted":
                typer.echo("[kage] Corrupted learned_prompts.json.")
                raise typer.Exit(code=1)
            elif result["reason"] == "already_oldest":
                typer.echo(f"[kage] {result['task_class']}: already at oldest version ({result['current']}).")
                raise typer.Exit(code=0)
        else:
            typer.echo(f"[kage] {result['task_class']}: rolled back from {result['from']} → {result['to']}")

    else:
        if librarian:
            try:
                pending = json.loads(pending_path.read_text()) if pending_path.exists() else {}
            except (OSError, ValueError):
                pending = {}
            total = _count_corrections("kage-corrections-librarian", home=runtime.config.home)
            prompt, trace, ids = run_librarian_learning_pass("kage-corrections-librarian", _cloud._call_cloud, cfg, home=runtime.config.home)
            if not prompt:
                typer.echo("[kage] No Librarian corrections found — skipping")
            else:
                typer.echo("\n--- librarian rules (pending) ---")
                typer.echo(prompt)
                pending["librarian"] = {
                    "prompt": prompt, "trace": trace,
                    "source_note_ids": ids, "correction_count": total,
                }
                tmp = pending_path.with_suffix(".json.tmp")
                tmp.write_text(json.dumps(pending, indent=2) + "\n")
                os.replace(tmp, pending_path)
                typer.echo("\nReview the rules above, then run `kage learn --accept` to save.")
            return
        targets = [task_class] if task_class else ALL_CLASSES
        try:
            pending = json.loads(pending_path.read_text()) if pending_path.exists() else {}
        except (OSError, ValueError):
            pending = {}
        total = _count_total_corrections(home=runtime.config.home)
        for cls in targets:
            prompt, trace, ids = run_learning_pass(cls, _cloud._call_cloud, cfg, home=runtime.config.home)
            if not prompt:
                typer.echo(f"[kage] No matching corrections for {cls} — skipping")
                continue
            typer.echo(f"\n--- {cls} rules (pending) ---")
            typer.echo(prompt)
            pending[cls] = {
                "prompt": prompt, "trace": trace,
                "source_note_ids": ids, "correction_count": total,
            }
        if pending:
            tmp = pending_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(pending, indent=2) + "\n")
            os.replace(tmp, pending_path)
            typer.echo("\nReview the rules above, then run `kage learn --accept` to save.")

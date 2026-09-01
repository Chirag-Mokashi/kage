from __future__ import annotations

import typer

_privacy_app = typer.Typer(help="Privacy gate commands.")


@_privacy_app.command("review")
def privacy_review() -> None:
    """Review pending privacy queue items: [v]ault / [a]llow / [s]kip."""
    import re as _re

    from kage import gate
    from kage.sensitive import add_pattern
    entries = gate.load_queue()
    pending = [e for e in entries if e.get("status") == "pending"]
    if not pending:
        typer.echo("No pending items in the privacy queue.")
        return
    typer.echo(f"{len(pending)} item(s) pending review.\n")
    changed = False
    for entry in entries:
        if entry.get("status") != "pending":
            continue
        typer.echo(f"  Value  : {entry['value']}")
        typer.echo(f"  Type   : {entry['type']}")
        typer.echo(f"  Source : {entry.get('source', '?')}")
        typer.echo(f"  Seen   : {entry.get('ts', '?')}")
        choice = typer.prompt("[v]ault / [a]llow / [s]kip", default="s").strip().lower()
        if choice == "v":
            lbl = f"review-{entry['type'].lower()}"
            add_pattern(lbl, _re.escape(entry["value"]))
            entry["status"] = "vaulted"
            changed = True
            typer.echo(f"  → Added to vault as '{lbl}'\n")
        elif choice == "a":
            gate.add_allow(f"review-{entry['type'].lower()}", entry["value"])
            entry["status"] = "allowed"
            changed = True
            typer.echo("  → Added to allowlist\n")
        else:
            typer.echo("  → Skipped\n")
    if changed:
        gate.save_queue(entries)
        typer.echo("Queue updated.")

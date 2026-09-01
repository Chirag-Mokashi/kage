from __future__ import annotations

import typer

_allow_app = typer.Typer(help="Allowlist commands.")


@_allow_app.command("list")
def allow_list() -> None:
    """List allowlisted values (never redacted by the privacy gate)."""
    from kage import gate
    entries = gate.load_allowlist().get("values", [])
    if not entries:
        typer.echo("Allowlist is empty. Use: kage allow add <label> <value>")
    else:
        for e in entries:
            typer.echo(f"[{e['id']}]  {e['label']}  →  {e['value']}  (added {e['added_at']})")


@_allow_app.command("add")
def allow_add(
    label: str = typer.Argument(..., help="Short label for this value"),
    value: str = typer.Argument(..., help="Exact value to allowlist (never redacted)"),
) -> None:
    """Add a value to the allowlist (never redacted by the gate)."""
    from kage import gate
    try:
        gate.add_allow(label, value)
    except ValueError as e:
        typer.echo(f"[kage] error: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"Allowlisted: {label}  →  {value}")


@_allow_app.command("remove")
def allow_remove(
    entry_id: str = typer.Argument(..., help="ID shown by 'kage allow list'"),
) -> None:
    """Remove an entry from the allowlist by ID."""
    from kage import gate
    if gate.remove_allow(entry_id):
        typer.echo(f"Removed entry {entry_id}.")
    else:
        typer.echo(f"No entry with ID {entry_id} found.", err=True)
        raise typer.Exit(code=1)

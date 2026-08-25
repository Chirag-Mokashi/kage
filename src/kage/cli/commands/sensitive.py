from __future__ import annotations

import typer

from kage import runtime

_sensitive_app = typer.Typer(help="Sensitive vault commands.")


@_sensitive_app.command("list")
def sensitive_list() -> None:
    """List all user-defined sensitive patterns in the vault."""
    from kage.sensitive import load_vault
    vault = load_vault()
    patterns = vault.get("patterns", [])
    if not patterns:
        typer.echo("No patterns in vault. Use: kage sensitive add <label> <pattern>")
    else:
        for p in patterns:
            typer.echo(f"[{p['id']}]  {p['label']}  →  {p['pattern']}")


@_sensitive_app.command("add")
def sensitive_add(label: str = typer.Argument(..., help="Short label for this pattern"),
                  pattern: str = typer.Argument(..., help="Regex or literal string")) -> None:
    """Add a sensitive pattern to the vault."""
    import re as _re

    from kage.sensitive import add_pattern
    try:
        add_pattern(label, pattern)
        typer.echo(f"Added: {label}  →  {pattern}")
    except _re.error as exc:
        typer.echo(f"Error: invalid regex — {exc}", err=True)
        raise typer.Exit(code=1)


@_sensitive_app.command("scan")
def sensitive_scan() -> None:
    """Scan memory notes for built-in PII and vault pattern hits."""
    from kage.sensitive import bootstrap
    results = bootstrap(runtime.config.memory_dir)
    if not results:
        typer.echo("No sensitive patterns found in memory.")
    else:
        for item in results:
            typer.echo(f"{item['path']}")
            for h in item["hits"]:
                typer.echo(f"  · {h}")

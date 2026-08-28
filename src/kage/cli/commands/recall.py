from __future__ import annotations

import subprocess

import typer

from kage import notes as _notes
from kage import retrieval as _retrieval
from kage import runtime
from kage.context import _resolve_context


def recall(
    query: str = typer.Argument(..., help="What to search for."),
    project: str = typer.Option(None, "--project", "-p", help="Limit to a project (the partition wall)."),
    limit: int = typer.Option(5, "--limit", "-n", help="Max results."),
    pipe: bool = typer.Option(False, "--pipe", help="Copy the matched notes to the clipboard (paste into your AI)."),
    identity: str = typer.Option(None, "--identity", "-i", help="Identity scope (default: personal)."),
) -> None:
    """Search your memory (full-text) and surface the best matches."""
    from kage import cli as _cli
    _cli._require_init()
    identity, project, _source = _resolve_context(identity, project)

    if not query.split():
        typer.echo("Empty query.", err=True)
        raise typer.Exit(code=1)
    rows = _retrieval._search(query, project, limit, identity=identity)

    if not rows:
        typer.echo("No matches." + (f"  (project: {project})" if project else ""))
        raise typer.Exit()

    if pipe:
        blocks = [
            f"## [{proj or 'no-project'}] {created}\n{_notes._read_body(path)}"
            for _id, proj, created, path, _snip, *_ in rows
        ]
        payload = f'# Context from kage (query: "{query}")\n\n' + "\n\n".join(blocks) + "\n"
        try:
            subprocess.run(["pbcopy"], input=payload.encode(), check=True)
            typer.echo(
                f"✓ copied {len(rows)} note(s) to clipboard ({len(payload)} chars). "
                "Paste into your AI, then add your question."
            )
        except (FileNotFoundError, subprocess.CalledProcessError):
            typer.echo(payload)  # no pbcopy available — print it so you can copy manually
        raise typer.Exit()

    typer.echo(f"\n{len(rows)} match(es):\n")
    for mem_id, proj, created, path, snip, *_ in rows:
        typer.echo(f"  • [{proj or 'no-project'}] {snip}")
        typer.echo(f"    {created}   {_cli._disp(runtime.config.home / path)}   [{mem_id}]\n")

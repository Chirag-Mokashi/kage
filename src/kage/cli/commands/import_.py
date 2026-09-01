from __future__ import annotations

from pathlib import Path

import typer

from kage import notes as _notes
from kage.context import _resolve_context


def import_(
    folder: Path = typer.Argument(..., help="Folder of .md/.txt files to bulk-add (recursive)."),  # noqa: B008 -- Typer's own idiom, not a real mutable-default bug
    project: str = typer.Option(None, "--project", "-p", help="Tag all imported notes (default: the folder name)."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be imported; write nothing."),
    identity: str = typer.Option(None, "--identity", "-i", help="Identity for all imported notes (default: personal)."),
) -> None:
    """Bulk-add the .md/.txt files in a folder (curated by which folder you point at)."""
    from kage import cli as _cli
    _cli._require_init()
    identity, project, _source = _resolve_context(identity, project)
    from kage import identity as _id
    if _id.active_class(identity) == 'read-only':
        typer.echo("[kage] read-only identity cannot write to memory.", err=True)
        raise typer.Exit(code=1)
    group = _id.active_group(identity)

    folder = folder.expanduser()
    if not folder.is_dir():
        typer.echo(f"Not a folder: {folder}", err=True)
        raise typer.Exit(code=1)

    files = sorted(
        p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in {".md", ".txt"}
    )
    proj = project or folder.name

    if dry_run:
        typer.echo(f"\nDry run — would import {len(files)} file(s) into project '{proj}':")
        for p in files:
            typer.echo(f"  • {p.relative_to(folder)}")
        typer.echo("\n(no changes made)")
        raise typer.Exit()

    if not files:
        typer.echo(f"No .md/.txt files found in {folder}")
        raise typer.Exit()

    imported = 0
    for p in files:
        body = p.read_text(errors="replace").strip()
        if not body:
            continue
        _notes._save(body, proj, source=str(p), embed=False, identities=[group])
        imported += 1

    typer.echo(f"  ✓ imported {imported} note(s) into project '{proj}'   (local)")
    typer.echo("  → run: kage reindex to enable semantic search")

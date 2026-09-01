from __future__ import annotations

import typer

from kage import notes as _notes
from kage import runtime
from kage.context import _resolve_context


def list_(
    project: str = typer.Option(None, "--project", "-p", help="Limit to a project."),
    limit: int = typer.Option(20, "--limit", "-n", help="Max to show."),
    identity: str = typer.Option(None, "--identity", "-i", help="Identity scope (default: personal)."),
) -> None:
    """List what kage has saved (most recent first) — so you can see before you search."""
    from kage import cli as _cli
    _cli._require_init()
    identity, project, _source = _resolve_context(identity, project)

    from kage import identity as _id
    allowed = _id.allowed_note_ids(identity, project)
    if not allowed:
        typer.echo(f'Nothing saved yet. (identity: {identity})   Add one:  kage remember "..."')
        raise typer.Exit()

    placeholders = ",".join("?" * len(allowed))
    sql = f"SELECT id, project, created_at, content_path FROM memories WHERE id IN ({placeholders}) ORDER BY created_at DESC LIMIT ?"
    params: list = [*allowed, limit]

    conn = runtime.store.connect()
    try:
        rows = conn.execute(sql, params).fetchall()
        total = conn.execute(f"SELECT count(*) FROM memories WHERE id IN ({placeholders})", list(allowed)).fetchone()[0]
    finally:
        conn.close()

    if not rows:
        where = f"  (project: {project})" if project else ""
        typer.echo(f'Nothing saved yet.{where}   Add one:  kage remember "..."')
        raise typer.Exit()

    shown = f" (showing {len(rows)} of {total})" if len(rows) < total else ""
    typer.echo(f"\n{total} note(s){shown}:\n")
    for mem_id, proj, created, path in rows:
        preview = _notes._read_body(path).replace("\n", " ")
        if len(preview) > 70:
            preview = preview[:70] + "…"
        typer.echo(f"  [{proj or 'no-project'}]  {preview}")
        typer.echo(f"     {created[:16].replace('T', ' ')}   {mem_id}\n")

from __future__ import annotations

import typer

from kage import notes as _notes
from kage import runtime
from kage.embed import OllamaUnavailable


def forget(
    ident: str = typer.Argument(..., help="The note's id or a unique prefix (see `kage list`)."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the confirm prompt."),
) -> None:
    """Delete a saved note — its markdown file and its index rows. Asks first."""
    from kage import cli as _cli
    _cli._require_init()

    conn = runtime.store.connect()
    try:
        matches = conn.execute(
            "SELECT id, project, content_path FROM memories WHERE id = ? OR id LIKE ?",
            (ident, ident + "%"),
        ).fetchall()

        if not matches:
            typer.echo(f"No note matches '{ident}'.  (see: kage list)", err=True)
            raise typer.Exit(code=1)
        if len(matches) > 1:
            typer.echo(f"'{ident}' matches {len(matches)} notes — be more specific:", err=True)
            for mid, proj, _ in matches:
                typer.echo(f"  {mid}  [{proj or 'no-project'}]")
            raise typer.Exit(code=1)

        mem_id, proj, path = matches[0]
        try:
            body = _notes._read_body(path)
        except OSError:
            body = "(markdown file missing)"
        preview = (body[:70] + "…") if len(body) > 70 else body
        typer.echo(f'\n  [{proj or "no-project"}] {preview}')
        typer.echo(f"  {mem_id}")
        if not yes and not typer.confirm("Forget this note? This permanently deletes it.", default=False):
            typer.echo("Kept — nothing deleted.")
            raise typer.Exit()

        chunk_ids = [row[0] for row in conn.execute(
            "SELECT id FROM chunks WHERE note_id = ?", (mem_id,)
        ).fetchall()]
        conn.execute("DELETE FROM chunks WHERE note_id = ?", (mem_id,))
        conn.execute("DELETE FROM memories WHERE id = ?", (mem_id,))
        conn.execute("DELETE FROM memory_fts WHERE id = ?", (mem_id,))  # and the index
        conn.execute("DELETE FROM memory_projects WHERE mem_id = ?", (mem_id,))
        conn.execute("DELETE FROM memory_identities WHERE mem_id = ?", (mem_id,))
        conn.execute("DELETE FROM approval_queue WHERE note_id = ? AND decision IS NULL", (mem_id,))
        # session_turns.note_ids is deliberately NOT cleaned: it is conversation history -- a record
        # of what was actually retrieved at the time -- not a live reference. Rewriting it to hide
        # that a since-deleted note was once used would falsify that history. (Cycle 49.)
        conn.commit()
        (runtime.config.home / path).unlink(missing_ok=True)  # remove the source of truth
    finally:
        conn.close()

    if chunk_ids:
        try:
            _cli._get_chroma().delete(ids=chunk_ids)
        except OllamaUnavailable:
            typer.echo("  ⚠ vector index not updated — run: kage reindex", err=True)

    typer.echo(f"  ✓ forgotten   [{mem_id}]")

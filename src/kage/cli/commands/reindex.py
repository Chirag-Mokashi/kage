from __future__ import annotations

import typer

from kage.index import _reindex_run


def reindex(
    force: bool = typer.Option(False, "--force", help="Rechunk and re-embed all notes from scratch."),
) -> None:
    """Embed pending chunks (or rechunk + re-embed everything with --force)."""
    from kage import cli as _cli
    _cli._require_init()
    result = _reindex_run(force=force)
    for line in result["lines"]:
        typer.echo(line)
    if not result["ok"] and result["reason"] == "ollama_down":
        raise typer.Exit(code=1)

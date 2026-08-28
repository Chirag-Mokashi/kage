from __future__ import annotations

import typer

from kage.context import _resolve_context


def where() -> None:
    """Show the resolved active context and where it came from."""
    from kage import cli as _cli
    _cli._require_init()
    identity, project, source = _resolve_context(None, None)
    proj_display = f"/{project}" if project else "  (no project)"
    typer.echo(f"\n  identity : {identity}")
    typer.echo(f"  project  : {project or '(none)'}")
    typer.echo(f"  source   : {source}")
    typer.echo(f"\n  resolved → {identity}{proj_display}  [{source}]\n")

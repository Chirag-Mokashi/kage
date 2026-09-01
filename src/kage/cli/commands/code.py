from __future__ import annotations

import subprocess
from pathlib import Path

import typer


def code(
    folder: str = typer.Argument(..., help="Workspace folder to open in Antigravity."),
    identity: str = typer.Option(None, "--identity", help="Bind this workspace to a kage identity (skips the interactive prompt)."),
    project: str = typer.Option(None, "--project", help="Bind this workspace to a kage project (skips the interactive prompt)."),
) -> None:
    """Launch Antigravity on <folder>, bound to a kage identity+project via the launcher registry."""
    from kage import cli as _cli
    _cli._require_init()
    folder_path = Path(folder).expanduser().resolve()
    from kage import launcher as _launcher
    try:
        _launcher.run(folder_path, identity, project)
    except subprocess.CalledProcessError as e:
        typer.echo(f"Antigravity launch failed: {e}", err=True)
        raise typer.Exit(code=1)
    except FileNotFoundError as e:
        typer.echo(f"antigravity-ide not found on PATH -- is Antigravity installed? ({e})", err=True)
        raise typer.Exit(code=1)
    except RuntimeError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(code=1)

from __future__ import annotations

import typer

from kage import runtime

_scout_app = typer.Typer(help="Scout agent commands.")


@_scout_app.command("run")
def scout_run(yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt")) -> None:
    """Fetch all sources, run both ADK stages, write morning report, update cache."""
    from kage import scout as _scout
    if not yes:
        typer.echo("Scout will run now. This uses cloud tokens (~5 min, OpenRouter).")
        answer = typer.prompt("Proceed? [y/N]", default="N")
        if answer.strip().lower() not in ("y", "yes"):
            typer.echo("Aborted.")
            raise typer.Exit(code=0)
    try:
        _scout.run("run")
    except RuntimeError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(code=1)


@_scout_app.command("dry-run")
def scout_dry_run() -> None:
    """Fetch + broad stage only; print output, write no report or cache."""
    from kage import scout as _scout
    result = _scout.run("dry-run")
    typer.echo(result or "(no output)")


@_scout_app.command("bootstrap")
def scout_bootstrap() -> None:
    """One-time setup: fetch + broad stage, write bootstrap.md, seed seen-cache."""
    from kage import scout as _scout
    _scout.run("bootstrap")


@_scout_app.command("status")
def scout_status() -> None:
    """Show last run date, cache size, and enabled state."""
    from kage import scout as _scout
    cfg = runtime.config.data
    scout_cfg = cfg.get("scout", {})
    enabled = scout_cfg.get("enabled", False)
    cache = _scout._load_seen_cache()
    home = runtime.config.home
    reports = sorted((home / "scout").glob("????-??-??.md")) if (home / "scout").exists() else []
    last = reports[-1].stem if reports else "never"
    typer.echo(f"enabled: {enabled}")
    typer.echo(f"last run: {last}")
    typer.echo(f"cache size: {len(cache)} items")

from __future__ import annotations

from pathlib import Path

import typer

from kage import runtime

_websearch_app = typer.Typer(help="Websearch arm (SearXNG) commands.")


@_websearch_app.command("install")
def websearch_install() -> None:
    """Patch SearXNG's settings for JSON output and install a launchd LaunchAgent
    so it survives reboots. Assumes `simplexng` is on PATH and has been run once
    manually (uv tool install simplexng; simplexng --open) to generate its settings."""
    import os as _os
    import shutil as _shutil
    import subprocess as _sp

    from kage import websearch as _ws
    simplexng_path = _shutil.which("simplexng")
    if not simplexng_path:
        typer.echo("Error: simplexng not found on PATH. Install first: uv tool install simplexng", err=True)
        raise typer.Exit(1)
    settings_path = _ws.SETTINGS_PATH
    if not settings_path.exists():
        typer.echo(f"Error: {settings_path} not found. Run `simplexng` once manually first to generate it.", err=True)
        raise typer.Exit(1)
    try:
        changed = _ws.ensure_json_format(settings_path)
        _ws.ensure_localhost_bind(settings_path)
    except RuntimeError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1)
    if changed:
        typer.echo(f"Patched {settings_path} to allow JSON output.")
    home = str(Path.home())
    log_dir = Path.home() / ".kage" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    uid = f"gui/{_os.getuid()}"
    plist_path = Path.home() / "Library" / "LaunchAgents" / "dev.kage.websearch.plist"
    plist_path.parent.mkdir(parents=True, exist_ok=True)
    plist_path.write_text(_ws.generate_websearch_plist(simplexng_path, home))
    _sp.run(["launchctl", "bootout", uid, str(plist_path)], check=False)
    _sp.run(["launchctl", "bootstrap", uid, str(plist_path)], check=True)
    typer.echo(f"Websearch (SearXNG) installed. Logs: {log_dir}")


@_websearch_app.command("uninstall")
def websearch_uninstall() -> None:
    """Unload the websearch LaunchAgent and remove its plist."""
    import os as _os
    import subprocess as _sp
    uid = f"gui/{_os.getuid()}"
    plist_path = Path.home() / "Library" / "LaunchAgents" / "dev.kage.websearch.plist"
    _sp.run(["launchctl", "bootout", uid, str(plist_path)], check=False)
    plist_path.unlink(missing_ok=True)
    typer.echo("Websearch uninstalled.")


@_websearch_app.command("status")
def websearch_status() -> None:
    """Show whether SearXNG is reachable and the websearch arm's config."""
    import asyncio as _asyncio

    from kage import arms as _arms
    from kage import websearch as _ws
    cfg = runtime.config.data.get("arms", {}).get("websearch", {})
    if not cfg:
        typer.echo("websearch arm not configured in config.json.")
        raise typer.Exit(1)
    url = cfg.get("url", _ws.DEFAULT_URL)
    reachable = _asyncio.run(_arms._check_arm_health("websearch"))
    functional = _ws.check_functional(url) if reachable else False
    typer.echo(f"url:        {url}")
    typer.echo(f"reachable:  {'yes' if reachable else 'no'}")
    typer.echo(f"functional: {'yes' if functional else ('no' if reachable else 'unknown (unreachable)')}")

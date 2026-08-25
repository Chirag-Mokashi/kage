from __future__ import annotations

import json
from pathlib import Path

import typer

from kage import runtime

_monitor_app = typer.Typer(help="Monitor agent commands.")


@_monitor_app.command("run")
def monitor_run() -> None:
    """Run one Monitor pass — observe (local) then digest (cloud)."""
    from kage import monitor as _mon
    cfg = runtime.config.data
    typer.echo("Monitor: observing…")
    try:
        _mon._observe_impl(cfg)
    except Exception as e:
        typer.echo(f"observe error: {e}", err=True)
        return
    typer.echo("Monitor: digesting…")
    try:
        _mon._digest_impl(cfg)
    except Exception as e:
        typer.echo(f"digest error: {e}", err=True)
        return
    typer.echo("Monitor: done.")


@_monitor_app.command("ax-daemon")
def monitor_ax_daemon() -> None:
    """Run AX event capture daemon (blocks — managed by launchd)."""
    from kage import observe as _obs
    _obs.start_observer()


@_monitor_app.command("observe")
def monitor_observe() -> None:
    """Run one MonitorObserve pass (local Qwen3 only)."""
    from kage import monitor as _mon
    try:
        _mon._observe_impl(runtime.config.data)
    except Exception as e:
        typer.echo(f"observe error: {e}", err=True)


@_monitor_app.command("digest")
def monitor_digest() -> None:
    """Run MonitorDigest on today's accumulated observations (cloud)."""
    from kage import monitor as _mon
    try:
        _mon._digest_impl(runtime.config.data)
    except Exception as e:
        typer.echo(f"digest error: {e}", err=True)


@_monitor_app.command("last")
def monitor_last() -> None:
    """Print the most recent Monitor digest."""
    monitor_dir = runtime.config.home / "monitor"
    mds = sorted(monitor_dir.glob("*.md"), reverse=True) if monitor_dir.exists() else []
    if not mds:
        typer.echo("No Monitor digests found. Run: kage monitor run")
        return
    typer.echo(mds[0].read_text())


@_monitor_app.command("status")
def monitor_status() -> None:
    """Print Monitor state.json summary: health, queue, alerts, active model."""
    from kage import monitor as _mon
    home = Path.home()
    if _mon.is_installed(home):
        typer.echo(f"watching:      {'yes' if _mon.is_running(home) else 'no (paused)'}")
    else:
        typer.echo("watching:      not installed")
    state_path = runtime.config.home / "monitor" / "state.json"
    if not state_path.exists():
        typer.echo("No Monitor state found. Run: kage monitor run")
        return
    try:
        state = json.loads(state_path.read_text())
        typer.echo(f"last updated:  {state.get('last_updated', '?')}")
        if state.get("digest_preview"):
            typer.echo(f"digest:        {state['digest_preview'][:120]}…")
        alerts = state.get("alerts", [])
        if alerts:
            typer.echo(f"alerts:        {len(alerts)} active")
            for a in alerts[:3]:
                typer.echo(f"  [{a.get('level','?')}] {a.get('msg','')}")
    except (OSError, ValueError) as e:
        typer.echo(f"Error reading state.json: {e}")


@_monitor_app.command("install")
def monitor_install() -> None:
    """Generate launchd plists and install Monitor observe (5 min) + digest (07:00 daily)."""
    import os as _os
    import shutil as _shutil
    import subprocess as _sp

    from kage import monitor as _mon
    from kage.arms import _resolve_repo_root
    uv_path = _shutil.which("uv")
    if not uv_path:
        typer.echo("Error: uv not found on PATH. Install uv first.", err=True)
        raise typer.Exit(1)
    project_root = _resolve_repo_root()
    home = str(Path.home())
    log_dir = Path.home() / ".kage" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    uid = f"gui/{_os.getuid()}"
    for label, gen_fn in _mon.MONITOR_JOBS.items():
        plist_path = Path.home() / ".config" / "kage" / f"{label}.plist"
        plist_path.parent.mkdir(parents=True, exist_ok=True)
        plist_path.write_text(gen_fn(uv_path, project_root, home))
        _sp.run(["launchctl", "bootout", uid, str(plist_path)], check=False)
        _sp.run(["launchctl", "bootstrap", uid, str(plist_path)], check=True)
    old = Path.home() / ".config" / "kage" / "dev.kage.monitor.plist"
    if old.exists():
        _sp.run(["launchctl", "bootout", uid, str(old)], check=False)
    typer.echo(f"Monitor installed (ax-daemon + observe + digest). Logs: {log_dir}")


@_monitor_app.command("uninstall")
def monitor_uninstall() -> None:
    """Unload Monitor from launchd and remove both plists."""
    import os as _os
    import subprocess as _sp

    from kage import monitor as _mon
    uid = f"gui/{_os.getuid()}"
    for label in _mon.MONITOR_LABELS:
        plist_path = Path.home() / ".config" / "kage" / f"{label}.plist"
        _sp.run(["launchctl", "bootout", uid, str(plist_path)], check=False)
        plist_path.unlink(missing_ok=True)
    typer.echo("Monitor uninstalled.")


@_monitor_app.command("pause")
def monitor_pause() -> None:
    """Stop Monitor watching (unload launchd jobs; plists kept)."""
    from kage import monitor as _mon
    home = Path.home()
    if not _mon.is_installed(home):
        typer.echo("Monitor is not installed. Run: kage monitor install", err=True)
        raise typer.Exit(1)
    if not _mon.pause(home):
        typer.echo("Warning: Monitor may still be running — launchctl bootout did not stop it.", err=True)
        raise typer.Exit(1)
    typer.echo("Monitor paused — not watching. Resume: kage monitor resume")


@_monitor_app.command("resume")
def monitor_resume() -> None:
    """Resume Monitor watching (reload the installed launchd jobs)."""
    from kage import monitor as _mon
    home = Path.home()
    if not _mon.is_installed(home):
        typer.echo("Monitor is not installed. Run: kage monitor install", err=True)
        raise typer.Exit(1)
    _mon.resume(home)
    typer.echo("Monitor resumed — watching.")

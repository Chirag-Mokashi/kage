from __future__ import annotations

import datetime as _dt

import typer

_mcp_app = typer.Typer(help="MCP server commands.")


@_mcp_app.command("serve")
def mcp_serve(identity: str = typer.Option(None, "--identity", help="Bind this MCP server process to a single identity -- never inferred, only ever this exact value for the process lifetime."), project: str = typer.Option(None, "--project", help="Bind this MCP server process to a single project scope (optional; requires --identity).")) -> None:
    """Start the kage MCP server (stdio transport — for Claude Code, Antigravity 2.0, etc.)."""
    from kage import cli as _cli
    _cli._require_init()
    if project is not None and identity is None:
        typer.echo("--project requires --identity — a project-only bind is ambiguous.", err=True)
        raise typer.Exit(code=1)
    if identity is not None:
        from kage import context as _context
        _context._set_server_bind(identity, project)
        _cli._write_audit({"ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"), "type": "mcp_serve_launched", "identity": identity, "project": project})
    try:
        from kage.mcp_server import mcp as _mcp
    except ImportError:
        typer.echo("MCP not installed — run: pip install 'mcp[cli]'", err=True)
        raise typer.Exit(code=1)
    _mcp.run(transport="stdio")

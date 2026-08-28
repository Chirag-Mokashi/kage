from __future__ import annotations

import typer

from kage import notes as _notes
from kage.context import _read_active, _write_active


def use_(
    context: str | None = typer.Argument(None, help="Identity or identity/project. Use --clear to reset."),
    clear: bool = typer.Option(False, "--clear", help="Reset active context to fallback (personal / no project)."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the unknown-identity confirm prompt (for scripts/tests)."),
) -> None:
    """Set the active identity and project so you don't have to pass --identity/--project on every call."""
    from kage import cli as _cli
    _cli._require_init()
    if clear:
        _write_active({})
        typer.echo("  ✓ active context cleared  (fallback: personal / no project)")
        return
    if not context:
        typer.echo("Provide an identity (e.g. kage use neu  or  kage use neu/project).", err=True)
        raise typer.Exit(code=1)
    parts = context.split("/", 1)
    if len(parts) == 2 and "/" in parts[1]:
        typer.echo("Project name cannot contain '/'. Use: kage use identity/project", err=True)
        raise typer.Exit(code=1)
    identity = parts[0].strip()
    project = parts[1].strip() if len(parts) == 2 else None
    if not identity:
        typer.echo("Identity cannot be empty.", err=True)
        raise typer.Exit(code=1)
    from kage import identity as _id
    try:
        known = _id.get_identity(identity) is not None
    except _id.RegistryCorruptError as e:
        typer.echo(f"[kage] identities.json is corrupt: {e}", err=True)
        raise typer.Exit(code=1)
    if not known and not yes and not typer.confirm(
        f"'{identity}' is not in the identity registry (see: kage identity list). "
        "3a will treat it as its own trusted write partition once you switch to it. "
        "Continue anyway?",
        default=False,
    ):
        typer.echo("  aborted — no change made.")
        raise typer.Exit(code=1)
    active = _read_active()
    if active.pop("_project_inferred_pending", False):
        active["_project_inference_misses"] = active.get("_project_inference_misses", 0) + 1
        _notes._save(
            f"3a miss: kage use overrode an inferred project resolution "
            f"(new identity={identity}, new project={project or '(none)'})",
            "kage-corrections",
            identities=["personal"],
            state="baseline",
        )
    active["identity"] = identity
    if project is not None:
        active["project"] = project
    else:
        active.pop("project", None)
    _write_active(active)
    proj_display = f"/{project}" if project else ""
    typer.echo(f"  ✓ active context → {identity}{proj_display}")

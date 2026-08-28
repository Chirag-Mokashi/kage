from __future__ import annotations

import typer

from kage import notes as _notes
from kage import runtime
from kage.context import _resolve_context


def remember(
    text: str = typer.Argument(..., help="The note to remember."),
    project: str = typer.Option(None, "--project", "-p", help="Tag this memory to a project."),
    local: bool = typer.Option(False, "--local", help="Mark note local-only — never sent to cloud providers."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the confirm prompt (for scripts/tests)."),
    identity: str = typer.Option(None, "--identity", "-i", help="Identity this note belongs to (default: personal)."),
    state: str = typer.Option(None, "--state", help="State: scoped, baseline, or pending. Inferred if omitted."),
) -> None:
    """Save a note to memory (markdown + index). Confirms before writing (the wall, #16)."""
    from kage import cli as _cli
    _cli._require_init()
    cfg = runtime.config.data
    _project_inferred = False
    if cfg.get("warm_context", False):
        from kage.context import _mark_project_inferred, _resolve_context_rich
        _resolution = _resolve_context_rich(identity, project)
        identity, project = _resolution.identity.value, _resolution.project.value
        _project_inferred = _resolution.project.confidence == "inferred"
        _mark_project_inferred(_project_inferred)
    else:
        identity, project, _source = _resolve_context(identity, project)
    from kage import identity as _id
    if _id.active_class(identity) == 'read-only':
        typer.echo("[kage] read-only identity cannot write to memory.", err=True)
        raise typer.Exit(code=1)

    # The wall (#16): show it and confirm BEFORE anything is written.
    typer.echo(f'\n  "{text}"')
    _project_note = "  (inferred from .kage)" if _project_inferred else ""
    typer.echo(f"  project: {project or '(none)'}{_project_note}")
    typer.echo(f"  identity: {identity}")
    if local:
        typer.echo("  local-only: yes (will not be sent to cloud)")
    if not yes and not typer.confirm("Save this to memory?", default=True):
        typer.echo("Discarded — nothing saved.")
        raise typer.Exit()

    mem_id = _notes._save(text, project, local_only=local, identities=[_id.active_group(identity)], state=state)
    suffix = "  [local-only]" if local else ""
    typer.echo(f"  ✓ saved   {_cli._disp(runtime.config.home / f'memory/{mem_id}.md')}   [{mem_id}]   (local){suffix}")

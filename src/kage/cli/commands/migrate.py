from __future__ import annotations

import typer


def migrate(
    dry_run: bool = typer.Option(False, "--dry-run", "-n", help="Show what would change without writing."),
) -> None:
    from kage import identity as _id

    if not dry_run:
        typer.echo("This will update frontmatter for all notes in ~/.kage/memory and populate the identity axis join tables.")
        typer.echo("Back up ~/.kage before proceeding.")
        if not typer.confirm("Continue?", default=False):
            raise typer.Exit()
    stats = _id.migrate_identity_axis(dry_run=dry_run)
    prefix = "[DRY RUN] " if dry_run else ""
    typer.echo(f"{prefix}Migration complete:")
    typer.echo(f"  notes found:          {stats['notes']}")
    typer.echo(f"  identities added:     {stats['identities_added']}")
    typer.echo(f"  projects added:       {stats['projects_added']}")
    typer.echo(f"  frontmatter updated:  {stats['frontmatter_updated']}")

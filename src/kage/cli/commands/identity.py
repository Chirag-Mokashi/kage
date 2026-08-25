from __future__ import annotations

import typer

_identity_app = typer.Typer(help="Identity registry commands.")


@_identity_app.command("list")
def identity_list():
    """List all registered identities and their classes."""
    from kage import identity as _id
    try:
        entries = _id.load_identities().get("identities", [])
    except _id.RegistryCorruptError as e:
        typer.echo(f"[kage] identities.json is corrupt: {e}", err=True)
        raise typer.Exit(1)
    if not entries:
        typer.echo("[kage] no identities registered. Run: kage identity bootstrap")
        return
    for e in entries:
        accounts = ", ".join(e.get("accounts", []))
        typer.echo(f"  {e['label']}  [{e.get('class', 'normal')}]  {accounts}")


@_identity_app.command("show")
def identity_show(label: str = typer.Argument(..., help="Identity label")):
    """Show details for one identity."""
    from kage import identity as _id
    try:
        entry = _id.get_identity(label)
    except _id.RegistryCorruptError as e:
        typer.echo(f"[kage] identities.json is corrupt: {e}", err=True)
        raise typer.Exit(1)
    if entry is None:
        typer.echo(f"[kage] identity '{label}' not found.", err=True)
        raise typer.Exit(1)
    typer.echo(f"label:    {entry['label']}")
    typer.echo(f"class:    {entry.get('class', 'normal')}")
    typer.echo(f"accounts: {', '.join(entry.get('accounts', []))}")
    overrides = entry.get("arm_overrides", {})
    if overrides:
        typer.echo("arm_overrides:")
        for arm, params in overrides.items():
            typer.echo(f"  {arm}: {params}")


@_identity_app.command("set-class")
def identity_set_class(
    label: str = typer.Argument(..., help="Identity label"),
    new_class: str = typer.Argument(..., help="New class: normal or read-only"),
):
    """Set the class of an identity (normal or read-only)."""
    from kage import identity as _id
    try:
        _id.set_class(label, new_class)
    except ValueError as e:
        typer.echo(f"[kage] error: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"[kage] {label} → class: {new_class}")


@_identity_app.command("add-account")
def identity_add_account(
    label: str = typer.Argument(..., help="Identity label"),
    account: str = typer.Argument(..., help="Email address to add"),
):
    """Add an email account to an identity."""
    from kage import identity as _id
    try:
        _id.add_account(label, account)
    except ValueError as e:
        typer.echo(f"[kage] error: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"[kage] added {account} to {label}")


@_identity_app.command("bootstrap")
def identity_bootstrap():
    """Seed identities.json with personal/school/family/burner labels, then seed each identity's accounts from the PII vault (EMAIL1/2→personal, EMAIL3→school, EMAIL4→family, EMAIL5→burner). Safe to re-run -- both labels and accounts are added idempotently."""
    from kage import identity as _id
    DEFAULT_LABELS = [
        {"label": "personal", "class": "normal",    "accounts": [], "arm_overrides": {"gmail": {}, "calendar": {}}},
        {"label": "school",   "class": "normal",    "accounts": [], "arm_overrides": {"gmail": {}}},
        {"label": "family",   "class": "read-only", "accounts": [], "arm_overrides": {"gmail": {}}},
        {"label": "burner",   "class": "read-only", "accounts": [], "arm_overrides": {}},
    ]
    data = _id.load_identities()
    existing = {e["label"] for e in data["identities"]}
    added = []
    for entry in DEFAULT_LABELS:
        if entry["label"] not in existing:
            data["identities"].append(entry)
            added.append(entry["label"])
    _id.save_identities(data)
    from kage import sensitive as _sensitive
    vault_map = {"EMAIL1": "personal", "EMAIL2": "personal", "EMAIL3": "school", "EMAIL4": "family", "EMAIL5": "burner"}
    vault = _sensitive.load_vault()
    data = _id.load_identities()
    accounts_added = []
    for pattern in vault.get("patterns", []):
        if pattern["label"] in vault_map:
            target_label = vault_map[pattern["label"]]
            # ponytail: naive unescape -- only handles literal "\." (the shape
            # every real vault email pattern has today, e.g. re.escape()'d).
            # An email containing another regex-special char (e.g. "+") would
            # round-trip wrong. Upgrade path if that ever happens: store the
            # plain email alongside the pattern in sensitive.json instead of
            # re-deriving it here.
            email = pattern["pattern"].replace("\\.", ".")
            for entry in data["identities"]:
                if entry["label"] == target_label:
                    if email not in entry["accounts"]:
                        entry["accounts"].append(email)
                        accounts_added.append(f"{target_label}: {email}")
                    break
    _id.save_identities(data)
    if added:
        typer.echo(f"[kage] bootstrapped: {', '.join(added)}")
    else:
        typer.echo("[kage] all default identities already present")
    if accounts_added:
        typer.echo(f"[kage] accounts seeded: {', '.join(accounts_added)}")
    else:
        typer.echo("[kage] no new accounts to seed from vault")


@_identity_app.command("repair")
def identity_repair(dry_run: bool = typer.Option(False, "--dry-run", "-n", help="Show what would change without writing.")):
    """Migrate orphaned identity tags (label used instead of canonical group) to their canonical group, in both DB and note frontmatter."""
    from kage import identity as _id
    try:
        result = _id.repair_identity_tags(dry_run=dry_run)
    except _id.RegistryCorruptError as e:
        typer.echo(f"[kage] identities.json is corrupt: {e}", err=True)
        raise typer.Exit(1)
    if not result["orphan_tags"]:
        message = "[DRY RUN] No orphaned identity tags found." if dry_run else "No orphaned identity tags found."
        typer.echo(message)
        return
    for tag, count in result["orphan_tags"].items():
        typer.echo(f"  {tag}: {count} note(s)")
    summary = (
        f"\n{result['notes_to_repair']} note(s) would be repaired. Run without --dry-run to apply."
        if dry_run
        else f"\n{result['notes_repaired']} note(s) repaired."
    )
    typer.echo(summary)

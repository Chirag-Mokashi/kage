"""Registry CRUD for ~/.kage/identities.json (Cycle 28), plus the identity-axis
data migrations that back-fill/repair it (migrate_identity_axis,
repair_identity_tags — moved here from cli.py, Cycle 38 Phase 1 Step 9)."""

from __future__ import annotations

import json
import re
from pathlib import Path


class RegistryCorruptError(Exception):
    """Raised when identities.json exists but cannot be parsed (bad JSON, permission
    error, etc.). Distinct from 'file simply doesn't exist' (FileNotFoundError case,
    which stays fail-open — a fresh install legitimately has no registry yet)."""


class ReadOnlyIdentityError(ValueError):
    """Raised when a write is attempted as a read-only identity."""


def _stores_dir() -> Path:
    # lazy import to avoid circular deps
    from kage import runtime
    return Path(runtime.config.home)


def load_identities() -> dict:
    try:
        with open(_stores_dir() / "identities.json") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"identities": []}
    except Exception as e:
        raise RegistryCorruptError(f"identities.json unreadable: {e}") from e


def save_identities(data: dict) -> None:
    path = _stores_dir() / "identities.json"
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    from kage import runtime
    runtime._chmod600(path)


def get_identity(label: str) -> dict | None:
    for entry in load_identities()["identities"]:
        if entry["label"] == label:
            return entry
    return None


def active_class(label: str) -> str:
    try:
        entry = get_identity(label)
    except RegistryCorruptError:
        return "read-only"
    if entry is None:
        return "normal"
    return entry.get("class", "normal")


def identity_arm_overrides(label: str, arm_name: str) -> dict:
    try:
        entry = get_identity(label)
    except RegistryCorruptError:
        return {}
    if entry is None:
        return {}
    return entry.get("arm_overrides", {}).get(arm_name, {})


def set_class(label: str, new_class: str) -> None:
    if new_class not in {"normal", "read-only"}:
        raise ValueError(f"Invalid class '{new_class}'. Must be 'normal' or 'read-only'.")
    data = load_identities()
    for entry in data["identities"]:
        if entry["label"] == label:
            entry["class"] = new_class
            save_identities(data)
            return
    raise ValueError(f"Identity '{label}' not found in registry.")


def add_account(label: str, account: str) -> None:
    data = load_identities()
    for entry in data["identities"]:
        if entry["label"] == label:
            if account not in entry.get("accounts", []):
                entry.setdefault("accounts", []).append(account)
                save_identities(data)
            return
    raise ValueError(f"Identity '{label}' not found in registry.")


def active_group(label: str) -> str:
    try:
        entry = get_identity(label)
    except RegistryCorruptError:
        return label
    if entry is None:
        return label
    return entry.get("group", label)


def allowed_note_ids(label: str, project: str | None) -> set[str]:
    from kage import runtime
    return runtime.store.allowed_note_ids(active_group(label), project)


def resolve_write_identity(label: str) -> str:
    """Group-resolve a label for tagging a memory write; raise if read-only.
    EVERY writer to memory_identities MUST route its tag through this function.
    Built on get_identity() directly (NOT active_class/active_group) so that a
    RegistryCorruptError propagates AS ITSELF, uncaught — callers must be able to
    distinguish 'you may not write' (ReadOnlyIdentityError) from 'the registry is
    currently unreadable' (RegistryCorruptError) and handle them differently.
    """
    entry = get_identity(label) or {}
    if entry.get("class", "normal") == "read-only":
        raise ReadOnlyIdentityError(f"read-only identity '{label}' cannot write to memory")
    return entry.get("group", label)


def migrate_identity_axis(dry_run: bool = False) -> dict:
    from kage import runtime

    conn = runtime.store.connect()
    try:
        if not dry_run:
            cur1 = conn.execute("INSERT OR IGNORE INTO memory_identities(mem_id, identity) SELECT id, 'personal' FROM memories WHERE NOT EXISTS (SELECT 1 FROM memory_identities mi WHERE mi.mem_id = id)")
            identities_added = cur1.rowcount
            cur2 = conn.execute("INSERT OR IGNORE INTO memory_projects(mem_id, project) SELECT id, project FROM memories WHERE project IS NOT NULL AND project != ''")
            projects_added = cur2.rowcount
            conn.execute("UPDATE memories SET state = 'baseline' WHERE (project IS NULL OR project = '') AND state = 'scoped'")
            conn.commit()
        else:
            identities_added = conn.execute("SELECT COUNT(*) FROM memories m WHERE NOT EXISTS (SELECT 1 FROM memory_identities mi WHERE mi.mem_id = m.id)").fetchone()[0]
            projects_added = conn.execute("SELECT COUNT(*) FROM memories m WHERE m.project IS NOT NULL AND m.project != '' AND NOT EXISTS (SELECT 1 FROM memory_projects mp WHERE mp.mem_id = m.id AND mp.project = m.project)").fetchone()[0]
    finally:
        conn.close()

    frontmatter_updated = 0
    md_files = sorted(runtime.config.memory_dir.glob("*.md"))
    for md_path in md_files:
        text = md_path.read_text()
        parts = text.split("---\n", 2)
        if len(parts) < 3:
            continue
        front = parts[1]
        if "identities:" in front:
            continue
        project_val = ""
        for line in front.splitlines():
            if line.startswith("project:"):
                project_val = line[len("project:"):].strip()
                break
        state_val = "scoped" if project_val else "baseline"
        new_front = front.rstrip("\n") + f"\nidentities:\n  - personal\nstate: {state_val}\n"
        if not dry_run:
            md_path.write_text("---\n" + new_front + "---\n" + parts[2])
        frontmatter_updated += 1

    return {
        "notes": len(md_files),
        "identities_added": identities_added,
        "projects_added": projects_added,
        "frontmatter_updated": frontmatter_updated,
    }


def repair_identity_tags(dry_run: bool = False) -> dict:
    """Migrate orphaned identity tags (a label used instead of its canonical
    group — e.g. 'personal-us' instead of 'personal') to the canonical group,
    in both memory_identities and note frontmatter. See Cycle 28.1."""
    from kage import runtime

    conn = runtime.store.connect()
    try:
        identities = [row[0] for row in conn.execute(
            "SELECT DISTINCT identity FROM memory_identities"
        ).fetchall()]

        orphans = {}
        for identity in identities:
            entry = get_identity(identity)
            canonical = entry.get("group", identity) if entry else identity
            if canonical != identity:
                orphans[identity] = canonical

        orphan_tags = {}
        mem_id_paths = {}  # mem_id -> content_path, deduped across all orphan tags
        for identity in orphans:
            rows = conn.execute(
                "SELECT mi.mem_id, m.content_path FROM memory_identities mi "
                "JOIN memories m ON m.id = mi.mem_id WHERE mi.identity = ?",
                (identity,),
            ).fetchall()
            orphan_tags[identity] = len(rows)
            for mem_id, content_path in rows:
                mem_id_paths[mem_id] = content_path

        if not dry_run:
            for identity, canonical in orphans.items():
                conn.execute(
                    "INSERT OR IGNORE INTO memory_identities(mem_id, identity) "
                    "SELECT mem_id, ? FROM memory_identities WHERE identity = ?",
                    (canonical, identity),
                )
                conn.execute("DELETE FROM memory_identities WHERE identity = ?", (identity,))
            conn.commit()
    finally:
        conn.close()

    notes_repaired = 0
    notes_to_repair = 0
    ident_block_re = re.compile(r"identities:\n((?:  - .+\n)+)")

    for mem_id, content_path in mem_id_paths.items():
        file_path = runtime.config.home / content_path
        try:
            text = file_path.read_text()
        except OSError:
            continue

        m = ident_block_re.search(text)
        if not m:
            continue

        labels = [line[4:].strip() for line in m.group(1).splitlines()]
        canonical_labels = []
        for label in labels:
            resolved = orphans.get(label, label)
            if resolved not in canonical_labels:
                canonical_labels.append(resolved)
        new_block = "identities:\n" + "".join(f"  - {c}\n" for c in canonical_labels)

        if new_block == m.group(0):
            continue  # already canonical/deduped, nothing to change

        if dry_run:
            notes_to_repair += 1
        else:
            new_text = text[:m.start()] + new_block + text[m.end():]
            file_path.write_text(new_text)
            notes_repaired += 1

    return {
        "orphan_tags": orphan_tags,
        "notes_repaired": notes_repaired,
        "notes_to_repair": notes_to_repair,
    }

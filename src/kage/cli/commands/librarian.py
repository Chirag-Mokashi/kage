from __future__ import annotations

import json

import typer

from kage import runtime

_librarian_app = typer.Typer(help="Librarian agent commands.")


@_librarian_app.command("run")
def librarian_run() -> None:
    """Process staging queue — distill, judge, and request approval for each item."""
    from kage import librarian as _lib
    cfg = runtime.config.data
    result = _lib.run(cfg)
    typer.echo(result)
    pending = _lib.list_pending_approvals()
    if not pending:
        return
    typer.echo(f"\n--- {len(pending)} item(s) awaiting your approval ---")
    for item in pending:
        try:
            note = json.loads(item["note_json"])
        except (json.JSONDecodeError, TypeError):
            note = {}
        title = note.get("title", "") or item.get("sanitized_preview", "")[:60]
        body = (note.get("body", "") or "")[:100]
        typer.echo(f"\n  [{item['id'][:8]}] {item['action']} -- \"{title}\"")
        typer.echo(f"  Reason: {item['reason']}")
        typer.echo(f"  Body:   {body}")
        answer = typer.prompt("  [a]pprove / [r]eject / [s]kip", default="s")
        choice = answer.strip().lower()
        if choice in ("a", "approve"):
            ok = _lib.approve(item["id"])
            if ok:
                if item['action'] == 'delete':
                    typer.echo("  approved and deleted.")
                else:
                    typer.echo("  approved and written.")
            else:
                typer.echo("  write failed.")
        elif choice in ("r", "reject"):
            _lib.reject_approval(item["id"], "")
            typer.echo("  rejected.")


@_librarian_app.command("approve")
def librarian_approve(approval_id: str) -> None:
    """Write a staged note to permanent memory (post-approval)."""
    from kage import librarian as _lib
    action = None
    conn = None
    try:
        conn = runtime.store.connect()
        cursor = conn.cursor()
        cursor.execute("SELECT action FROM approval_queue WHERE id = ? OR id LIKE ?", (approval_id, approval_id + "%"))
        row = cursor.fetchone()
        if row:
            action = row[0]
    finally:
        if conn:
            conn.close()
    ok = _lib.approve(approval_id)
    if ok:
        typer.echo(f"approved and deleted: {approval_id}" if action == "delete" else f"approved and written: {approval_id}")
    else:
        typer.echo(f"approval not found: {approval_id}", err=True)
        raise typer.Exit(code=1)


@_librarian_app.command("reject")
def librarian_reject(
    approval_id: str,
    reason: str = typer.Option("", "--reason", "-r", help="Optional rejection reason"),
) -> None:
    """Reject a pending approval request."""
    from kage import librarian as _lib
    ok = _lib.reject_approval(approval_id, reason)
    if ok:
        typer.echo(f"rejected: {approval_id}")
    else:
        typer.echo(f"approval not found: {approval_id}", err=True)
        raise typer.Exit(code=1)


@_librarian_app.command("queue")
def librarian_queue() -> None:
    """Show pending approvals (full detail) and staging backlog (counts by source)."""
    from kage import librarian as _lib
    approvals = _lib.list_pending_approvals()
    typer.echo(f"=== Awaiting your approval ({len(approvals)} items) ===")
    for item in approvals:
        try:
            note = json.loads(item["note_json"])
        except (json.JSONDecodeError, TypeError):
            note = {}
        title = note.get("title", "") or item.get("sanitized_preview", "")[:60]
        body = (note.get("body", "") or "")[:200]
        typer.echo(f"\n  [{item['id'][:8]}]")
        typer.echo(f"  Title:   {title}")
        typer.echo(f"  Body:    {body}")
        typer.echo(f"  Reason:  {item['reason']}")
        typer.echo(f"  Source:  {item.get('source', '?'):<10}  Action: {item['action']}")
        typer.echo(f"  Created: {item['created_at']}")
        typer.echo(f"  -> kage librarian approve {item['id'][:8]}")
        typer.echo(f"  -> kage librarian reject  {item['id'][:8]}")
    staging = _lib.get_staging_queue(status="pending")
    counts: dict[str, int] = {}
    for s in staging:
        counts[s["source"]] = counts.get(s["source"], 0) + 1
    counts_str = "  ".join(f"{k}: {v}" for k, v in sorted(counts.items())) or "empty"
    typer.echo(f"\n=== Staging backlog ({len(staging)} pending items) ===")
    typer.echo(f"  {counts_str}")


@_librarian_app.command("locate")
def librarian_locate(query: str) -> None:
    """Metadata lookup — where is this topic in memory? (no bodies, paths only)"""
    from kage import librarian as _lib
    results = _lib.locate_memory(query)
    if not results:
        typer.echo("no matches")
        return
    for r in results:
        typer.echo(f"  {r['content_path']}  recalled={r['recalled_count']}  source={r.get('source', '')}")


@_librarian_app.command("scan")
def librarian_scan() -> None:
    """Run a staleness scan on the full memory catalog (on-demand)."""
    # ponytail: currently delegates to run() — the agent's _LIBRARIAN_INSTRUCTION already
    # includes staleness annotation. Upgrade path: add a dedicated scan-only LlmAgent prompt
    # that skips the PROMOTE/HOLD/DISCARD routing and only annotates stale notes.
    from kage import librarian as _lib
    cfg = runtime.config.data
    result = _lib.run(cfg)
    typer.echo(result)


@_librarian_app.command("status")
def librarian_status() -> None:
    """Catalog stats: note count, queue depth, last run, notes by source."""
    from kage import librarian as _lib
    stats = _lib.get_catalog_stats()
    typer.echo(f"notes:      {stats['note_count']}")
    typer.echo(f"queue:      {stats['queue_depth']} pending")
    typer.echo(f"last run:   {stats.get('last_run', 'never')}")
    if stats.get("notes_by_source"):
        typer.echo("by source:")
        for src, count in stats["notes_by_source"].items():
            typer.echo(f"  {src:<12} {count}")

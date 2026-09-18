from __future__ import annotations

import datetime as _dt

from kage import runtime
from kage.embed import OllamaUnavailable


def _read_body(rel_path: str) -> str:
    """Read a memory body from its markdown file, stripping frontmatter."""
    text = (runtime.config.home / rel_path).read_text()
    if text.startswith("---"):
        close = text.find("\n---", 3)
        if close != -1:
            text = text[close + 4:]
    return text.strip()


def _read_section(content_path: str, char_start: int, char_end: int) -> str:
    """Return body slice [char_start:char_end]; empty string on read error."""
    try:
        body = _read_body(content_path)
        return body[char_start:char_end]
    except OSError:
        return ""


def _save(
    text: str,
    project: str | None,
    source: str | None = None,
    embed: bool = True,
    local_only: bool = False,
    identities: list[str] | None = None,
    state: str | None = None,
) -> str:
    """Write a memory (markdown source-of-truth #70) + index it (#71). Returns its id."""
    from kage import identity as _identity_mod
    from kage import session as _session

    cfg = runtime.config.data
    if not local_only and project and project in cfg.get("local_only_projects", []):
        local_only = True
    if state is None:
        state = "scoped" if project else "baseline"
    identities = [_identity_mod.resolve_write_identity(i) for i in (identities or ["personal"])]

    mem_id = _session._new_id()
    created = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    rel_path = f"memory/{mem_id}.md"
    front = f"---\nid: {mem_id}\nproject: {project or ''}\ncreated_at: {created}\n"
    if source:
        front += f"source: {source}\n"
    if local_only:
        front += "local_only: true\n"
    if project == "kage-corrections":
        from kage import claude_usage as _claude_usage
        try:
            model = _claude_usage.get_active_model().get("model", "")
        except Exception:
            model = ""
        if model and model != "unknown":
            front += f"cloud_model: {model}\n"
    front += "identities:\n"
    for ident in identities:
        front += f"  - {ident}\n"
    front += f"state: {state}\n"
    (runtime.config.home / rel_path).write_text(front + "---\n\n" + text.rstrip() + "\n")

    body = text.strip()
    from kage import cli as _cli
    chunks = _cli._chunk_note(body)
    chunk_ids = [f"{mem_id}_c{i}" for i in range(len(chunks))]

    conn = runtime.store.connect()
    try:
        conn.execute(
            "INSERT INTO memories (id, content_path, project, created_at, local_only, state)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (mem_id, rel_path, project, created, int(local_only), state),
        )
        for ident in identities:
            conn.execute(
                "INSERT OR IGNORE INTO memory_identities(mem_id, identity) VALUES (?, ?)",
                (mem_id, ident),
            )
        if project:
            conn.execute(
                "INSERT OR IGNORE INTO memory_projects(mem_id, project) VALUES (?, ?)",
                (mem_id, project),
            )
        conn.execute("INSERT INTO memory_fts (id, body) VALUES (?, ?)", (mem_id, text))
        for i, chunk in enumerate(chunks):
            conn.execute(
                "INSERT INTO chunks (id, note_id, section_title, char_start, char_end, needs_embed) "
                "VALUES (?, ?, ?, ?, ?, 1)",
                (chunk_ids[i], mem_id, chunk["title"], chunk["char_start"], chunk["char_end"]),
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    if embed:
        for i, chunk in enumerate(chunks):
            chunk_id = chunk_ids[i]
            chunk_text = body[chunk["char_start"]:chunk["char_end"]]
            try:
                vec = _cli._embed(chunk_text)
                coll = _cli._get_chroma()
                coll.add(
                    ids=[chunk_id],
                    embeddings=[vec],
                    metadatas=[{
                        "note_id": mem_id,
                        "project": project or "",
                        "created_at": created,
                        "content_path": rel_path,
                        "section_title": chunk["title"],
                        "char_start": chunk["char_start"],
                        "char_end": chunk["char_end"],
                    }],
                )
                conn2 = runtime.store.connect()
                try:
                    conn2.execute("UPDATE chunks SET needs_embed=0 WHERE id=?", (chunk_id,))
                    conn2.commit()
                finally:
                    conn2.close()
            except OllamaUnavailable:
                pass  # needs_embed=1 stays — kage reindex will pick it up

    return mem_id

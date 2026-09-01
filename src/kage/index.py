"""Reindex — chunk + embed notes into the ChromaDB vector index (Cycle 8 recursive
chunking, Cycle 38 Phase 1 Step 10). _get_chroma/_embed/_chunk_note stay in cli.py
(not part of this move -- see retrieval.py's identical reasoning for _get_chroma),
so this module reaches back into cli.py lazily at call time, same pattern as
retrieval.py's _search_vec/_search.
"""

from __future__ import annotations

from kage import notes as _notes
from kage import runtime
from kage.embed import OllamaUnavailable


def _reindex_force() -> dict:
    from kage import cli as _cli

    lines = []
    import chromadb as _chromadb
    client = _chromadb.PersistentClient(path=str(runtime.config.chroma_dir))
    try:
        client.delete_collection("chunks")
    except Exception:
        pass

    conn = runtime.store.connect()
    try:
        conn.execute("DELETE FROM chunks")
        conn.commit()
        note_rows = conn.execute(
            "SELECT id, content_path, project, created_at FROM memories"
        ).fetchall()
    finally:
        conn.close()

    total = len(note_rows)
    if total == 0:
        lines.append("  ✓ nothing to reindex")
        return {"ok": True, "reason": "nothing", "count": 0, "lines": lines}

    try:
        coll = _cli._get_chroma()
    except OllamaUnavailable:
        lines.append("  ✗ start Ollama first: ollama serve")
        return {"ok": False, "reason": "ollama_down", "lines": lines}

    for n, (mem_id, rel_path, project, created_at) in enumerate(note_rows, 1):
        lines.append(f"  [{n}/{total}] {mem_id}")
        try:
            body = _notes._read_body(rel_path)
        except OSError:
            lines.append(f"  ⚠ missing file, skipping: {rel_path}")
            continue

        chunks = _cli._chunk_note(body)
        chunk_ids = [f"{mem_id}_c{i}" for i in range(len(chunks))]

        conn = runtime.store.connect()
        try:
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

        for i, chunk in enumerate(chunks):
            chunk_text = body[chunk["char_start"]:chunk["char_end"]]
            try:
                vec = _cli._embed(chunk_text)
            except OllamaUnavailable:
                lines.append("  ✗ start Ollama first: ollama serve")
                return {"ok": False, "reason": "ollama_down", "lines": lines}
            coll.add(
                ids=[chunk_ids[i]],
                embeddings=[vec],
                metadatas=[{
                    "note_id": mem_id,
                    "project": project or "",
                    "created_at": created_at or "",
                    "content_path": rel_path,
                    "section_title": chunk["title"],
                    "char_start": chunk["char_start"],
                    "char_end": chunk["char_end"],
                }],
            )
            conn2 = runtime.store.connect()
            try:
                conn2.execute("UPDATE chunks SET needs_embed=0 WHERE id=?", (chunk_ids[i],))
                conn2.commit()
            finally:
                conn2.close()

    lines.append(f"  ✓ reindexed {total} note(s)")
    return {"ok": True, "count": total, "lines": lines}


def _reindex_pending() -> dict:
    from kage import cli as _cli

    lines = []
    conn = runtime.store.connect()
    try:
        pending = conn.execute(
            "SELECT c.id, c.note_id, c.char_start, c.char_end, "
            "m.content_path, m.project, m.created_at, c.section_title "
            "FROM chunks c JOIN memories m ON m.id = c.note_id "
            "WHERE c.needs_embed = 1"
        ).fetchall()
    finally:
        conn.close()

    total = len(pending)
    if total == 0:
        lines.append("  ✓ nothing to reindex")
        return {"ok": True, "reason": "nothing", "count": 0, "lines": lines}

    try:
        coll = _cli._get_chroma()
    except OllamaUnavailable:
        lines.append("  ✗ start Ollama first: ollama serve")
        return {"ok": False, "reason": "ollama_down", "lines": lines}

    for n, (chunk_id, note_id, char_start, char_end, rel_path, project, created_at, section_title) in enumerate(pending, 1):
        lines.append(f"  [{n}/{total}] {chunk_id}")
        chunk_text = _notes._read_section(rel_path, char_start, char_end)
        if not chunk_text:
            lines.append(f"  ⚠ empty section, skipping: {rel_path}")
            continue
        try:
            vec = _cli._embed(chunk_text)
        except OllamaUnavailable:
            lines.append("  ✗ start Ollama first: ollama serve")
            return {"ok": False, "reason": "ollama_down", "lines": lines}
        coll.add(
            ids=[chunk_id],
            embeddings=[vec],
            metadatas=[{
                "note_id": note_id,
                "project": project or "",
                "created_at": created_at or "",
                "content_path": rel_path,
                "section_title": section_title or "",
                "char_start": char_start,
                "char_end": char_end,
            }],
        )
        conn2 = runtime.store.connect()
        try:
            conn2.execute("UPDATE chunks SET needs_embed=0 WHERE id=?", (chunk_id,))
            conn2.commit()
        finally:
            conn2.close()

    lines.append(f"  ✓ reindexed {total} chunk(s)")
    return {"ok": True, "count": total, "lines": lines}


def _reindex_run(force: bool = False) -> dict:
    return _reindex_force() if force else _reindex_pending()

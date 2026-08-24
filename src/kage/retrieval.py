from __future__ import annotations

from kage import identity as _identity
from kage import notes as _notes
from kage import runtime

_RERANK_POOL = 25
_reranker_cache: list = [False, None]  # [loaded_flag, instance_or_None]


def _search_fts(query: str, project: str | None, limit: int, any_terms: bool = False, identity: str = "personal"):
    """Full-text search within the partition wall (#99). Rows: (id, project, created_at, content_path, snippet).

    any_terms=True ORs the terms (lenient — for natural-language questions in `ask`);
    default ANDs them (precise keyword search — for `recall`).
    """
    terms = [t for t in query.split() if t]
    if not terms:
        return []
    joiner = " OR " if any_terms else " "
    match = joiner.join('"' + t.replace('"', '""') + '"' for t in terms)
    sql = (
        "SELECT m.id, m.project, m.created_at, m.content_path, "
        "snippet(memory_fts, 1, '[', ']', ' … ', 12) AS snip "
        "FROM memory_fts JOIN memories m ON m.id = memory_fts.id "
        "WHERE memory_fts MATCH ? "
    )
    allowed = _identity.allowed_note_ids(identity, project)
    if not allowed:
        return []
    placeholders = ",".join("?" * len(allowed))
    sql += f"AND m.id IN ({placeholders}) "
    params: list = [match, *allowed]
    sql += "ORDER BY rank LIMIT ?"
    params.append(limit)
    conn = runtime.store.connect()
    try:
        return conn.execute(sql, params).fetchall()
    finally:
        conn.close()


def _search_vec(query_vec: list[float], project: str | None, limit: int, identity: str = "personal") -> list:
    allowed = _identity.allowed_note_ids(identity, project)
    if not allowed:
        return []
    # cli._get_chroma() stays in cli.py (not part of this move -- it has 6 other
    # internal callers and 73 test-patch sites of its own, a separate migration).
    # Lazy import here avoids a circular import: cli.py imports retrieval at
    # module level, so retrieval can only reach back into cli lazily, at call time.
    from kage import cli as _cli
    collection = _cli._get_chroma()
    where = {"note_id": {"$in": list(allowed)}}
    count = len(collection.get(where=where, include=[])["ids"])
    if count == 0:
        return []
    n_results = min(limit, count)
    results = collection.query(
        query_embeddings=[query_vec],
        n_results=n_results,
        where=where,
        include=["metadatas", "distances"],
    )
    ids = results["ids"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    # Deduplicate by note_id; keep best chunk (lowest distance = highest similarity) per note
    note_best: dict[str, tuple] = {}
    for mid, meta, dist in zip(ids, metadatas, distances):
        note_id = meta.get("note_id")
        if note_id not in note_best or dist < note_best[note_id][0]:
            note_best[note_id] = (dist, meta)

    return [
        (
            note_id,
            meta.get("project"),
            meta.get("created_at"),
            meta.get("content_path"),
            dist,
            meta.get("section_title"),
            meta.get("char_start"),
            meta.get("char_end"),
        )
        for note_id, (dist, meta) in note_best.items()
    ]


def _rrf_fuse(fts_rows: list, vec_rows: list, k: int = 60) -> list:
    """Merge FTS5 and vector candidates via Reciprocal Rank Fusion; caller slices to limit."""
    fts_n, vec_n = len(fts_rows), len(vec_rows)
    fts_rank = {row[0]: i for i, row in enumerate(fts_rows)}
    vec_rank = {row[0]: i for i, row in enumerate(vec_rows)}
    rows_by_id = {row[0]: row for row in (*vec_rows, *fts_rows)}  # fts last → fts row wins for shared IDs

    scores: dict[str, float] = {}
    for mem_id in rows_by_id:
        r_fts = fts_rank.get(mem_id, fts_n)   # missing → large rank penalty
        r_vec = vec_rank.get(mem_id, vec_n)
        scores[mem_id] = 1.0 / (k + r_fts) + 1.0 / (k + r_vec)

    return [rows_by_id[mid] for mid in sorted(scores, key=scores.__getitem__, reverse=True)]


def _get_reranker():
    """Lazy-load bge-reranker-v2-m3; return None if sentence-transformers not installed."""
    if _reranker_cache[0]:
        return _reranker_cache[1]
    _reranker_cache[0] = True
    try:
        from sentence_transformers import CrossEncoder
        _reranker_cache[1] = CrossEncoder("BAAI/bge-reranker-v2-m3")
    except Exception:
        _reranker_cache[1] = None
    return _reranker_cache[1]


def _rerank(rows: list, query: str, top_n: int) -> list:
    reranker = _get_reranker()
    if reranker is None or not rows:
        return rows[:top_n]
    texts: list[str] = []
    # ponytail: 1 file read per candidate (≤ _RERANK_POOL=25). Same file read once
    # per chunk even when multiple chunks from the same note are in candidates.
    # Upgrade: group by note_path, read once, slice all chunks.
    for row in rows:
        char_start, char_end = row[6], row[7]
        if char_start is not None and char_end is not None:
            try:
                body = _notes._read_body(row[3])
                text = body[char_start:char_end][:512]
            except OSError:
                text = row[4] or ""
        else:
            text = row[4] or ""
        texts.append(text)
    pairs = [(query, t) for t in texts]
    scores = reranker.predict(pairs).tolist()  # type: ignore[arg-type]
    ranked = sorted(zip(scores, rows), key=lambda x: x[0], reverse=True)
    return [r for _, r in ranked[:top_n]]

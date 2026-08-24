"""kage CLI — v0.1 thin slice.

One headless engine, surfaced as a CLI (blueprint #91). v0.1 commands are
one-shot. Everything kage stores is local: plain markdown is the source of
truth (#70), SQLite is a derived index (#71).
"""

from __future__ import annotations

import asyncio
import datetime as _dt
import json
import os
import shutil
import sqlite3
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import typer

from kage import arms as _arms
from kage import fm as _fm
from kage import notes as _notes
from kage import privacy as _privacy
from kage import retrieval as _retrieval
from kage import runtime
from kage import session as _session

# CloudError + DEFAULT_PROVIDERS now live in kage.cloud (Cycle 12 Slice 1); re-export so
# cli.CloudError / cli.DEFAULT_PROVIDERS stay the public/test surface.
from kage.cloud import DEFAULT_PROVIDERS, CloudError
from kage.context import _read_active, _resolve_context, _write_active
from kage.embed import OllamaUnavailable  # re-export; tests use cli.OllamaUnavailable
from kage.router import _candidates, _classify, _local_eligible

app = typer.Typer(
    help="kage — your local context broker. Your notes, surfaced into your AI, on your machine.",
    add_completion=False,
    no_args_is_help=True,
)

_mcp_app = typer.Typer(help="MCP server commands.")
app.add_typer(_mcp_app, name="mcp")

_arm_app = typer.Typer(help="Arm (MCP client) commands.")
app.add_typer(_arm_app, name="arm")
_scout_app = typer.Typer(help="Scout agent commands.")
app.add_typer(_scout_app, name="scout")
_librarian_app = typer.Typer(help="Librarian agent commands.")
app.add_typer(_librarian_app, name="librarian")
_monitor_app = typer.Typer(help="Monitor agent commands.")
app.add_typer(_monitor_app, name="monitor")
_sensitive_app = typer.Typer(help="Sensitive vault commands.")
app.add_typer(_sensitive_app, name="sensitive")
_calendar_app = typer.Typer(help="Calendar write commands.")
app.add_typer(_calendar_app, name="calendar")
_allow_app = typer.Typer(help="Allowlist commands.")
app.add_typer(_allow_app, name="allow")
_privacy_app = typer.Typer(help="Privacy gate commands.")
app.add_typer(_privacy_app, name="privacy")
_identity_app = typer.Typer(help="Identity registry commands.")
app.add_typer(_identity_app, name="identity")
_websearch_app = typer.Typer(help="Websearch arm (SearXNG) commands.")
app.add_typer(_websearch_app, name="websearch")

# ── Layout ────────────────────────────────────────────────────────────────
# KAGE_HOME/MEMORY_DIR/INDEX_DIR/DB_PATH/CONFIG_PATH/CHROMA_DIR now live on
# runtime.config (Cycle 38 Phase 1 Step 1) -- see the module __getattr__
# below for the external back-compat shim. Internal code reads
# runtime.config.<x> directly since __getattr__ never fires for a module's
# own bare-name lookups (PEP 562 only intercepts external attribute access).

_PATH_ATTRS = {
    "KAGE_HOME": lambda: runtime.config.home,
    "MEMORY_DIR": lambda: runtime.config.memory_dir,
    "INDEX_DIR": lambda: runtime.config.index_dir,
    "DB_PATH": lambda: runtime.config.db_path,
    "CONFIG_PATH": lambda: runtime.config.config_path,
    "CHROMA_DIR": lambda: runtime.config.chroma_dir,
}


def __getattr__(name: str):
    """PEP 562 back-compat shim (Cycle 38 Phase 1 Step 1). Any external reader
    of cli.KAGE_HOME etc. still gets a live value tracking runtime.config.
    monkeypatch.setattr(cli, "KAGE_HOME", val) still works too -- it creates a
    real module attribute, which normal lookup finds before __getattr__ ever
    runs -- but that override no longer reaches cli.py's OWN internal code,
    which reads runtime.config directly; patch runtime.config instead to
    affect cli.py's real behavior.

    Test-suite gotcha (confirmed, zero production impact): pytest's
    monkeypatch.setattr/undo restores an attribute to a SNAPSHOTTED VALUE, not
    a delattr -- because hasattr(cli, "KAGE_HOME") is True here even before
    anything patches it, monkeypatch believes the attribute already existed.
    So the FIRST test in a session that does
    monkeypatch.setattr(cli, "KAGE_HOME", val) leaves a permanent, stale
    cli.__dict__["KAGE_HOME"] entry behind after its own teardown, silently
    defeating this shim's live-tracking for every later test that reads the
    name without repatching it. Never happens in real usage -- nothing in
    real kage ever monkeypatches itself -- but a test that needs to observe
    genuinely live __getattr__ behavior must first clear any inherited
    poisoning with monkeypatch.delattr(cli, name, raising=False); see
    tests/test_cli_surface_guard.py's
    test_path_attrs_getattr_shim_tracks_runtime_config for the confirmed repro.
    """
    try:
        return _PATH_ATTRS[name]()
    except KeyError:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from None

# ── Arm routing forwarders ────────────────────────────────────────────────
async def _call_arm(*a, **kw): return await _arms._call_arm(*a, **kw)
def _detect_arms(*a, **kw): return _arms._detect_arms(*a, **kw)
async def _check_arm_health(*a, **kw): return await _arms._check_arm_health(*a, **kw)


def _disp(p: Path) -> str:
    """Show a path relative to home, e.g. ~/.kage/memory."""
    try:
        return "~/" + str(p.relative_to(Path.home()))
    except ValueError:
        return str(p)



@app.callback()
def main() -> None:
    """kage — your local context broker. Run a subcommand (e.g. `kage init`)."""


@app.command()
def init() -> None:
    """Set up ~/.kage/ (config, memory store, index). Safe to re-run."""
    typer.echo("kage init — setting up your local context store\n")

    created: list[Path] = []
    existed: list[Path] = []

    for d in (runtime.config.home, runtime.config.memory_dir, runtime.config.index_dir, runtime.config.chroma_dir):
        if d.exists():
            existed.append(d)
        else:
            d.mkdir(parents=True, exist_ok=True)
            created.append(d)

    if runtime.config.config_path.exists():
        existed.append(runtime.config.config_path)
    else:
        runtime.config.config_path.write_text(
            json.dumps(
                {
                    "version": "0.1.0",
                    "created_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                    "memory_dir": "memory",
                    "db_path": "indexes/kage.db",
                    "embeddings": True,
                    "embed_model": "nomic-embed-text",
                },
                indent=2,
            )
            + "\n"
        )
        created.append(runtime.config.config_path)

    db_is_new = not runtime.config.db_path.exists()
    runtime.store.init_schema()
    (created if db_is_new else existed).append(runtime.config.db_path)

    for p in created:
        typer.echo(f"  ✓ created   {_disp(p)}   (local)")
    for p in existed:
        typer.echo(f"  • exists    {_disp(p)}")

    typer.echo(
        f"\n✓ kage is ready. Everything lives in {_disp(runtime.config.home)} — "
        "100% on your Mac, nothing has left it."
    )
    typer.echo('  next:  kage remember "..."   ·   kage recall "..."   ·   kage status')


def _require_init() -> None:
    """Bail with a friendly message if kage hasn't been set up."""
    if not runtime.config.db_path.exists():
        typer.echo("kage isn't set up yet. Run:  kage init", err=True)
        raise typer.Exit(code=1)


_LEADING_PRONOUNS = _session._LEADING_PRONOUNS  # re-export

def _session_create(identity: str, project: str | None, destination: str) -> str:
    return _session._session_create(identity, project, destination)

def _session_load(session_id: str) -> dict | None:
    return _session._session_load(session_id)

def _session_append(session_id, role, content, note_ids, destination, model, reason, tokens):
    return _session._session_append(session_id, role, content, note_ids, destination, model, reason, tokens)

def _session_turns(session_id: str, token_budget: int = 4000) -> list[dict]:
    return _session._session_turns(session_id, token_budget)

def _condense_query(history: list[dict], question: str) -> str:
    return _session._condense_query(history, question)

def _new_id() -> str:
    return _session._new_id()


def _read_body(rel_path: str) -> str:
    return _notes._read_body(rel_path)


# Chunking lives in kage.chunk (audit WI-4). Re-exported here so cli.* stays the
# test/patch surface and in-module callers (_save, reindex) remain patchable.
from kage.chunk import (  # noqa: E402,F401  (re-export shim — used via cli.* in tests)
    _CHUNK_MIN,
    _CHUNK_OVERLAP,
    _CHUNK_TARGET,
    _chunk_note,
    _hard_windows,
    _split_on_headers,
    _window_by_pieces,
)

_RERANK_POOL: int = _retrieval._RERANK_POOL        # re-export (read-only alias)
_reranker_cache: list = _retrieval._reranker_cache  # same list object — tests mutate [0]/[1] in-place


def _read_section(content_path: str, char_start: int, char_end: int) -> str:
    return _notes._read_section(content_path, char_start, char_end)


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
    cfg = runtime.config.data
    if not local_only and project and project in cfg.get("local_only_projects", []):
        local_only = True
    if state is None:
        state = "scoped" if project else "baseline"
    identities = [_identity_mod.resolve_write_identity(i) for i in (identities or ["personal"])]

    mem_id = _new_id()
    created = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    rel_path = f"memory/{mem_id}.md"
    front = f"---\nid: {mem_id}\nproject: {project or ''}\ncreated_at: {created}\n"
    if source:
        front += f"source: {source}\n"
    if local_only:
        front += "local_only: true\n"
    front += "identities:\n"
    for ident in identities:
        front += f"  - {ident}\n"
    front += f"state: {state}\n"
    (runtime.config.home / rel_path).write_text(front + "---\n\n" + text.rstrip() + "\n")

    body = text.strip()
    chunks = _chunk_note(body)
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
                vec = _embed(chunk_text)
                coll = _get_chroma()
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


def _allowed_note_ids(identity: str, project: str | None) -> set[str]:
    from kage import identity as _id
    return runtime.store.allowed_note_ids(_id.active_group(identity), project)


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
    allowed = _allowed_note_ids(identity, project)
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


def _search(query: str, project: str | None, limit: int, any_terms: bool = False, identity: str = "personal"):
    """Hybrid FTS5 + vector search; falls back to FTS5 when embeddings are off or Ollama is down."""
    if not query or not query.strip():
        return []
    cfg = runtime.config.data
    use_rerank = cfg.get("rerank", False)
    pool = max(limit * 2, _RERANK_POOL) if use_rerank else limit * 2
    if not cfg.get("embeddings", True):
        rows = [(*row, None, None, None) for row in _search_fts(query, project, limit, any_terms, identity)]
        return _rerank(rows, query, limit) if use_rerank else rows
    def run_fts(): return _search_fts(query, project, pool, any_terms, identity)
    def run_vec(): return _search_vec(_embed(query), project, pool, identity)
    with ThreadPoolExecutor(max_workers=2) as executor:
        fts_future = executor.submit(run_fts)
        vec_future = executor.submit(run_vec)
        fts_rows = fts_future.result()
        try:
            vec_rows = vec_future.result()
        except OllamaUnavailable:
            rows = [(*row, None, None, None) for row in fts_rows[:limit]]
            return _rerank(rows, query, limit) if use_rerank else rows
    candidate_limit = _RERANK_POOL if use_rerank else limit
    fused = _rrf_fuse(fts_rows, vec_rows)[:candidate_limit]
    fts_ids = {row[0] for row in fts_rows}
    vec_by_id = {row[0]: row for row in vec_rows}
    result = []
    for row in fused:
        if row[0] not in fts_ids:
            try:
                body = _read_body(row[3]).replace("\n", " ")
                excerpt = (body[:70] + "…") if len(body) > 70 else body
            except OSError:
                excerpt = ""
            row = (row[0], row[1], row[2], row[3], excerpt, row[5], row[6], row[7])
        else:
            vec_row = vec_by_id.get(row[0])
            section = (vec_row[5], vec_row[6], vec_row[7]) if vec_row else (None, None, None)
            row = (*row, *section)
        result.append(row)
    return _rerank(result, query, limit) if use_rerank else result


# _post_json lives in kage.http (Cycle 12 Slice 1). Call-time forwarder so in-cli
# callers and the ~39 cli._post_json test patches keep working during transition.
from kage import http as _http  # noqa: E402


def _post_json(url: str, payload: dict, headers: dict | None = None, timeout: int = 120) -> dict:
    return _http._post_json(url, payload, headers, timeout)


# Cloud dispatch lives in kage.cloud.CloudClient (Cycle 12 Slice 1). These call-time
# forwarders route to runtime.cloud — the swappable egress sink (RecordingCloud in tests) —
# while existing cli._call_cloud / cli._call_cloud_chat patches keep working unchanged.


def _call_cloud(provider_name: str, system: str, user_msg: str, cfg: dict, *, response_format: dict | None = None) -> str:
    """Single-message dispatch — thin wrapper over _call_cloud_chat."""
    return _call_cloud_chat(provider_name, system, [{"role": "user", "content": user_msg}], cfg, response_format=response_format)


def _call_cloud_chat(provider_name: str, system: str, messages: list[dict], cfg: dict, *, response_format: dict | None = None) -> str:
    """Multi-turn chat dispatch → the cloud egress sink (runtime.cloud.complete)."""
    if response_format is not None:
        return runtime.cloud.complete(provider_name, system, messages, cfg, response_format=response_format)
    return runtime.cloud.complete(provider_name, system, messages, cfg)


_LOCAL_SYSTEM_PROMPT = (
    "You are kage, a local context broker. Answer the user question using the provided context. "
    "Be concise and accurate. If the context does not contain relevant information, say so."
)

_CHAT_SYSTEM_PROMPT = (
    "You are kage, the user's personal AI assistant. Answer helpfully and conversationally.\n"
    "For GENERAL or creative questions (facts, explanations, ideas, writing, code), answer directly "
    "from your own knowledge -- do not refuse just because your notes do not cover it.\n"
    "For questions about the USER'S OWN data -- their calendar, email, notes, schedule, contacts, "
    "files, or anything a connected tool would supply -- you may ONLY use the CONTEXT and live tool "
    "data provided below. If that data is empty, missing, or a tool failed, say so plainly (e.g. "
    "'your calendar shows no events today' or 'I couldn't reach your email'). NEVER invent, guess, or "
    "fabricate personal data such as calendar events, emails, names, or appointments -- a made-up "
    "answer about the user's life is worse than admitting you don't have it.\n"
    "When the user EXPLICITLY asks you to use a tool -- search or look something up on the web, browse "
    "a site, check email or calendar -- your answer MUST come from that tool's returned data in the "
    "ARM DATA section below. If ARM DATA shows an error, block, CAPTCHA, an HTTP error such as 429, or "
    "no results, tell the user plainly that the tool could not return results. Do NOT answer from your "
    "own knowledge instead, and NEVER present remembered or guessed facts as if the tool returned them "
    "-- for example, do not invent search results, news headlines, article text, prices, or links."
)


def _ollama_chat_payload(messages: list[dict], cfg: dict, stream: bool, system_prompt: str | None = None) -> dict:
    """Shared /api/chat payload for _answer (buffered) and engine._stream_local (streaming)
    -- one source of truth for model, system prompt, options budget, and the think flag."""
    from kage import budget
    system_prompt = system_prompt or _LOCAL_SYSTEM_PROMPT
    _num_ctx = cfg.get("ollama_num_ctx", 16384)
    _reserved = cfg.get("reserved_output", budget.DEFAULT_RESERVED_OUTPUT)
    payload: dict = {
        "model": cfg.get("ollama_model", "qwen3:14b"),
        "messages": [{"role": "system", "content": system_prompt}] + messages,
        "stream": stream,
        "options": {"num_ctx": _num_ctx, "num_predict": budget.num_predict_for(_num_ctx, _reserved)},
    }
    think = cfg.get("ollama_think", False)
    if think is not None:
        payload["think"] = think
    return payload


def _answer(
    question: str,
    history: list[dict],
    context: str,
    destination: str,
    cfg: dict,
    system_prompt: str | None = None,
) -> Iterator[str]:
    system_prompt = system_prompt or _LOCAL_SYSTEM_PROMPT
    user_content = f"Context:\n{context}\n\nQuestion: {question}" if context else question
    messages = [
        {"role": t["role"], "content": t["content"]} for t in history
    ] + [{"role": "user", "content": user_content}]

    if destination == "ollama":
        ollama_url = cfg.get("ollama_url", "http://localhost:11434") + "/api/chat"
        payload = _ollama_chat_payload(messages, cfg, False, system_prompt)
        try:
            out = _post_json(ollama_url, payload)
            _num_ctx = payload["options"]["num_ctx"]
            _peval = out.get("prompt_eval_count")
            if _peval is not None and _peval >= _num_ctx - 8:
                typer.echo(
                    "[kage] ⚠ prompt filled the context window — output may be missing context",
                    err=True,
                )
                _write_audit({
                    "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                    "type": "context_window_filled",
                    "prompt_eval_count": _peval, "num_ctx": _num_ctx,
                })
            yield out["message"]["content"].strip()
        except (urllib.error.URLError, KeyError, TimeoutError) as exc:
            raise OllamaUnavailable(str(exc)) from exc
    else:
        yield _call_cloud_chat(destination, system_prompt, messages, cfg)


# ── Privacy gate (Layer 3e) ────────────────────────────────────────────────

# PII detection table + scanner live in kage.pii (audit WI-4). Re-exported so
# cli._PII_PATTERNS / cli._pii_scan stay the test surface (unit tests call them directly).
from kage.pii import _PII_PATTERNS, _pii_scan  # noqa: F401


def _write_audit(record: dict) -> None:
    _privacy._write_audit(record)


_session_approvals: dict[str, bool] = {}


def _disclosure_gate(rows: list, cfg: dict, identity: str = "personal", project: str | None = None) -> tuple[list, list[dict], dict[str, list[str]]]:
    return _privacy._disclosure_gate(rows, cfg, identity, project)


def _gate_conversation(
    turns: list[dict],
    cfg: dict,
    identity: str,
    project: str | None,
) -> tuple[list[dict], list[dict]]:
    return _privacy._gate_conversation(turns, cfg, identity, project)


def _session_switch(session_id, new_destination, cfg, identity, project):
    return _session._session_switch(session_id, new_destination, cfg, identity, project)


def _rrf_fuse(fts_rows: list, vec_rows: list, k: int = 60) -> list:
    return _retrieval._rrf_fuse(fts_rows, vec_rows, k)


def _embed(text: str) -> list[float]:
    """Embed text via Ollama /api/embed; raises OllamaUnavailable on failure."""
    return runtime.embed.embed(text, runtime.config.data)


def _get_chroma():
    cfg = runtime.config.data
    return runtime.vector.collection(runtime.config.chroma_dir, cfg.get("embed_model", "nomic-embed-text"))


def _get_reranker():
    return _retrieval._get_reranker()


def _rerank(rows: list, query: str, top_n: int) -> list:
    return _retrieval._rerank(rows, query, top_n)


def _search_vec(query_vec: list[float], project: str | None, limit: int, identity: str = "personal") -> list:
    allowed = _allowed_note_ids(identity, project)
    if not allowed:
        return []
    collection = _get_chroma()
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


def _ollama_status(cfg: dict, model: str) -> tuple[bool, str]:
    """Is Ollama reachable and the model pulled? (advisory — only `ask` needs it)."""
    return runtime.embed.status(cfg, model)


@app.command(name="use")
def use_(
    context: str | None = typer.Argument(None, help="Identity or identity/project. Use --clear to reset."),
    clear: bool = typer.Option(False, "--clear", help="Reset active context to fallback (personal / no project)."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the unknown-identity confirm prompt (for scripts/tests)."),
) -> None:
    """Set the active identity and project so you don't have to pass --identity/--project on every call."""
    _require_init()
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
        _save(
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


@app.command()
def where() -> None:
    """Show the resolved active context and where it came from."""
    _require_init()
    identity, project, source = _resolve_context(None, None)
    proj_display = f"/{project}" if project else "  (no project)"
    typer.echo(f"\n  identity : {identity}")
    typer.echo(f"  project  : {project or '(none)'}")
    typer.echo(f"  source   : {source}")
    typer.echo(f"\n  resolved → {identity}{proj_display}  [{source}]\n")


@app.command()
def remember(
    text: str = typer.Argument(..., help="The note to remember."),
    project: str = typer.Option(None, "--project", "-p", help="Tag this memory to a project."),
    local: bool = typer.Option(False, "--local", help="Mark note local-only — never sent to cloud providers."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the confirm prompt (for scripts/tests)."),
    identity: str = typer.Option(None, "--identity", "-i", help="Identity this note belongs to (default: personal)."),
    state: str = typer.Option(None, "--state", help="State: scoped, baseline, or pending. Inferred if omitted."),
) -> None:
    """Save a note to memory (markdown + index). Confirms before writing (the wall, #16)."""
    _require_init()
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

    mem_id = _save(text, project, local_only=local, identities=[_id.active_group(identity)], state=state)
    suffix = "  [local-only]" if local else ""
    typer.echo(f"  ✓ saved   {_disp(runtime.config.home / f'memory/{mem_id}.md')}   [{mem_id}]   (local){suffix}")


@app.command(name="import")
def import_(
    folder: Path = typer.Argument(..., help="Folder of .md/.txt files to bulk-add (recursive)."),  # noqa: B008 -- Typer's own idiom, not a real mutable-default bug
    project: str = typer.Option(None, "--project", "-p", help="Tag all imported notes (default: the folder name)."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Show what would be imported; write nothing."),
    identity: str = typer.Option(None, "--identity", "-i", help="Identity for all imported notes (default: personal)."),
) -> None:
    """Bulk-add the .md/.txt files in a folder (curated by which folder you point at)."""
    _require_init()
    identity, project, _source = _resolve_context(identity, project)
    from kage import identity as _id
    if _id.active_class(identity) == 'read-only':
        typer.echo("[kage] read-only identity cannot write to memory.", err=True)
        raise typer.Exit(code=1)
    group = _id.active_group(identity)

    folder = folder.expanduser()
    if not folder.is_dir():
        typer.echo(f"Not a folder: {folder}", err=True)
        raise typer.Exit(code=1)

    files = sorted(
        p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in {".md", ".txt"}
    )
    proj = project or folder.name

    if dry_run:
        typer.echo(f"\nDry run — would import {len(files)} file(s) into project '{proj}':")
        for p in files:
            typer.echo(f"  • {p.relative_to(folder)}")
        typer.echo("\n(no changes made)")
        raise typer.Exit()

    if not files:
        typer.echo(f"No .md/.txt files found in {folder}")
        raise typer.Exit()

    imported = 0
    for p in files:
        body = p.read_text(errors="replace").strip()
        if not body:
            continue
        _save(body, proj, source=str(p), embed=False, identities=[group])
        imported += 1

    typer.echo(f"  ✓ imported {imported} note(s) into project '{proj}'   (local)")
    typer.echo("  → run: kage reindex to enable semantic search")


def _reindex_force() -> dict:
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
        coll = _get_chroma()
    except OllamaUnavailable:
        lines.append("  ✗ start Ollama first: ollama serve")
        return {"ok": False, "reason": "ollama_down", "lines": lines}

    for n, (mem_id, rel_path, project, created_at) in enumerate(note_rows, 1):
        lines.append(f"  [{n}/{total}] {mem_id}")
        try:
            body = _read_body(rel_path)
        except OSError:
            lines.append(f"  ⚠ missing file, skipping: {rel_path}")
            continue

        chunks = _chunk_note(body)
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
                vec = _embed(chunk_text)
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
        coll = _get_chroma()
    except OllamaUnavailable:
        lines.append("  ✗ start Ollama first: ollama serve")
        return {"ok": False, "reason": "ollama_down", "lines": lines}

    for n, (chunk_id, note_id, char_start, char_end, rel_path, project, created_at, section_title) in enumerate(pending, 1):
        lines.append(f"  [{n}/{total}] {chunk_id}")
        chunk_text = _read_section(rel_path, char_start, char_end)
        if not chunk_text:
            lines.append(f"  ⚠ empty section, skipping: {rel_path}")
            continue
        try:
            vec = _embed(chunk_text)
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


@app.command()
def reindex(
    force: bool = typer.Option(False, "--force", help="Rechunk and re-embed all notes from scratch."),
) -> None:
    """Embed pending chunks (or rechunk + re-embed everything with --force)."""
    _require_init()
    result = _reindex_run(force=force)
    for line in result["lines"]:
        typer.echo(line)
    if not result["ok"] and result["reason"] == "ollama_down":
        raise typer.Exit(code=1)


@app.command(name="list")
def list_(
    project: str = typer.Option(None, "--project", "-p", help="Limit to a project."),
    limit: int = typer.Option(20, "--limit", "-n", help="Max to show."),
    identity: str = typer.Option(None, "--identity", "-i", help="Identity scope (default: personal)."),
) -> None:
    """List what kage has saved (most recent first) — so you can see before you search."""
    _require_init()
    identity, project, _source = _resolve_context(identity, project)

    allowed = _allowed_note_ids(identity, project)
    if not allowed:
        typer.echo(f'Nothing saved yet. (identity: {identity})   Add one:  kage remember "..."')
        raise typer.Exit()

    placeholders = ",".join("?" * len(allowed))
    sql = f"SELECT id, project, created_at, content_path FROM memories WHERE id IN ({placeholders}) ORDER BY created_at DESC LIMIT ?"
    params: list = [*allowed, limit]

    conn = runtime.store.connect()
    try:
        rows = conn.execute(sql, params).fetchall()
        total = conn.execute(f"SELECT count(*) FROM memories WHERE id IN ({placeholders})", list(allowed)).fetchone()[0]
    finally:
        conn.close()

    if not rows:
        where = f"  (project: {project})" if project else ""
        typer.echo(f'Nothing saved yet.{where}   Add one:  kage remember "..."')
        raise typer.Exit()

    shown = f" (showing {len(rows)} of {total})" if len(rows) < total else ""
    typer.echo(f"\n{total} note(s){shown}:\n")
    for mem_id, proj, created, path in rows:
        preview = _read_body(path).replace("\n", " ")
        if len(preview) > 70:
            preview = preview[:70] + "…"
        typer.echo(f"  [{proj or 'no-project'}]  {preview}")
        typer.echo(f"     {created[:16].replace('T', ' ')}   {mem_id}\n")


@app.command()
def recall(
    query: str = typer.Argument(..., help="What to search for."),
    project: str = typer.Option(None, "--project", "-p", help="Limit to a project (the partition wall)."),
    limit: int = typer.Option(5, "--limit", "-n", help="Max results."),
    pipe: bool = typer.Option(False, "--pipe", help="Copy the matched notes to the clipboard (paste into your AI)."),
    identity: str = typer.Option(None, "--identity", "-i", help="Identity scope (default: personal)."),
) -> None:
    """Search your memory (full-text) and surface the best matches."""
    _require_init()
    identity, project, _source = _resolve_context(identity, project)

    if not query.split():
        typer.echo("Empty query.", err=True)
        raise typer.Exit(code=1)
    rows = _search(query, project, limit, identity=identity)

    if not rows:
        typer.echo("No matches." + (f"  (project: {project})" if project else ""))
        raise typer.Exit()

    if pipe:
        blocks = [
            f"## [{proj or 'no-project'}] {created}\n{_read_body(path)}"
            for _id, proj, created, path, _snip, *_ in rows
        ]
        payload = f'# Context from kage (query: "{query}")\n\n' + "\n\n".join(blocks) + "\n"
        try:
            subprocess.run(["pbcopy"], input=payload.encode(), check=True)
            typer.echo(
                f"✓ copied {len(rows)} note(s) to clipboard ({len(payload)} chars). "
                "Paste into your AI, then add your question."
            )
        except (FileNotFoundError, subprocess.CalledProcessError):
            typer.echo(payload)  # no pbcopy available — print it so you can copy manually
        raise typer.Exit()

    typer.echo(f"\n{len(rows)} match(es):\n")
    for mem_id, proj, created, path, snip, *_ in rows:
        typer.echo(f"  • [{proj or 'no-project'}] {snip}")
        typer.echo(f"    {created}   {_disp(runtime.config.home / path)}   [{mem_id}]\n")


# DORMANT (Cycle 11) — see arms._get_google_token banner. Inert until a refresh_token exists.
@_arm_app.command("auth")
def arm_auth() -> None:
    """One-time Google OAuth consent flow — stores refresh token in config."""
    cfg = runtime.config.data
    oauth = cfg.get("google_oauth", {})
    client_id = oauth.get("client_id", "")
    client_secret = oauth.get("client_secret", "")
    if not client_id or not client_secret:
        typer.echo(
            "✗ google_oauth.client_id and google_oauth.client_secret must be set in config.json first.\n"
            "  1. Google Cloud Console → APIs & Services → Credentials\n"
            "  2. Create OAuth client ID (type: Desktop app)\n"
            "  3. Add client_id and client_secret to ~/.kage/config.json under 'google_oauth'"
        )
        raise typer.Exit(code=1)
    scopes = "https://www.googleapis.com/auth/calendar.readonly https://www.googleapis.com/auth/gmail.readonly"
    auth_url = (
        "https://accounts.google.com/o/oauth2/v2/auth"
        f"?client_id={client_id}"
        "&redirect_uri=urn:ietf:wg:oauth:2.0:oob"
        "&response_type=code"
        f"&scope={urllib.parse.quote(scopes)}"
        "&access_type=offline"
        "&prompt=consent"
    )
    typer.echo(f"\nOpen this URL in your browser:\n\n  {auth_url}\n")
    code = typer.prompt("Paste the authorization code here")
    payload = {
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": "urn:ietf:wg:oauth:2.0:oob",
        "grant_type": "authorization_code",
    }
    data = urllib.parse.urlencode(payload).encode()
    req = urllib.request.Request(
        "https://oauth2.googleapis.com/token",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            tokens = json.loads(resp.read())
    except Exception as exc:
        typer.echo(f"✗ Token exchange failed: {exc}")
        raise typer.Exit(code=1)
    refresh_token = tokens.get("refresh_token")
    if not refresh_token:
        typer.echo("✗ No refresh_token in response — ensure prompt=consent in the auth URL.")
        raise typer.Exit(code=1)
    cfg.setdefault("google_oauth", {})
    cfg["google_oauth"]["refresh_token"] = refresh_token
    runtime.config.config_path.write_text(json.dumps(cfg, indent=2) + "\n")
    typer.echo("✓ Refresh token saved to config.json — Google arms are ready.")


def _triage_simple(question: str, cfg: dict) -> bool:
    """Local model rates query difficulty 1-5; True = simple enough to answer locally
    instead of cloud (Cycle 30.1). Fail-closed: any error, timeout, or unparseable
    reply routes to cloud (today's behavior) rather than risk a bad local answer or
    a hang -- Ollama can hang past a configured timeout with no exception ever
    raised (see kage-corrections memory, 2026-07-07), so a short timeout here is a
    mitigation, not a guarantee; the except clause is the real safety net.
    Backend is config-selectable (Cycle 34): "qwen3" (default, unchanged) or
    "foundation_models" (opt-in, macOS 27+ only, see fm.py)."""
    max_simple = cfg.get("auto_triage_max_simple", 2)
    timeout = cfg.get("auto_triage_timeout", 15)
    prompt = (
        "Rate this question's difficulty from 1 to 5 "
        "(1=trivial/factual, 5=deep multi-step reasoning). "
        "Reply with only the digit, nothing else.\n\n"
        f"Q: {question}"
    )
    backend = cfg.get("auto_triage_backend", "qwen3")
    try:
        if backend == "foundation_models":
            response = _fm._call_fm(prompt, timeout)
        else:
            model = cfg.get("model", "qwen3:14b")
            url = cfg.get("ollama_url", "http://localhost:11434") + "/api/generate"
            out = _post_json(
                url,
                {"model": model, "prompt": prompt, "stream": False, "think": False},
                timeout=timeout,
            )
            response = out.get("response", "").strip()
        for ch in response:
            if ch.isdigit():
                return int(ch) <= max_simple
        return False
    except Exception:
        return False


def _resolve_chat_destination(model: str, question: str, cfg: dict, default_destination: str) -> str:
    """Interpret the OpenAI-compat 'model' field from a /v1/chat/completions request
    as an engine-override for kage serve. 'kage' (or empty/missing) = the server's
    configured default destination, unchanged. 'auto' = classify + triage exactly
    like `kage ask --auto` (Cycle 30.1) to pick local vs the first cloud candidate.
    Any other value = used directly IF it matches a configured provider name or
    'ollama'; otherwise falls back to default_destination (never let a bogus
    client-supplied model string silently misroute or crash)."""
    if not isinstance(model, str):
        return default_destination
    if not model or model == "kage":
        return default_destination
    if model == "auto":
        if not isinstance(question, str):
            question = ""
        task_class = _classify(question)
        candidates = _candidates(task_class, cfg)
        if candidates and not (_local_eligible(task_class) and _triage_simple(question, cfg)):
            return candidates[0]
        else:
            return "ollama"
    if model == "ollama" or model in cfg.get("providers", {}):
        return model
    return default_destination


@app.command()
def ask(
    question: str = typer.Argument(..., help="Your question."),
    project: str = typer.Option(None, "--project", "-p", help="Limit context to a project."),
    cloud: bool = typer.Option(False, "--cloud", help="Use a cloud provider instead of the local model."),
    provider: str = typer.Option(None, "--provider", help="Cloud provider name (e.g. openai, groq, gemini). Overrides config cloud_provider."),
    think: bool = typer.Option(False, "--think", help="Let the local model reason first (slower, deeper)."),
    limit: int = typer.Option(5, "--limit", "-n", help="How many notes to pull as context."),
    no_sources: bool = typer.Option(False, "--no-sources", help="Suppress the Sources block."),
    always_ask: bool = typer.Option(False, "--always-ask", help="Re-prompt before each cloud dispatch (overrides session approval memory)."),
    identity: str = typer.Option(None, "--identity", "-i", help="Identity scope (default: personal)."),
    auto: bool = typer.Option(False, "--auto", help="Classify query and auto-route to the best model."),
) -> None:
    """Answer a question using your recalled notes — local model by default, --cloud to use a cloud provider."""
    _require_init()
    cfg = runtime.config.data
    _warm_on = cfg.get("warm_context", False)
    if _warm_on:
        from kage.context import _mark_project_inferred, _resolve_context_rich
        _resolution = _resolve_context_rich(identity, project)
        identity, project = _resolution.identity.value, _resolution.project.value
        _project_inferred = _resolution.project.confidence == "inferred"
        _mark_project_inferred(_project_inferred)
    else:
        identity, project, _source = _resolve_context(identity, project)
        _project_inferred = False

    rows = _search(question, project, limit, any_terms=True, identity=identity)
    candidates: list[str] = []
    task_class: str = _classify(question)

    if auto:
        if cloud or provider:
            typer.echo("[kage] --auto is mutually exclusive with --cloud / --provider.", err=True)
            raise typer.Exit(code=1)
        candidates = _candidates(task_class, cfg)
        if candidates and not (_local_eligible(task_class) and _triage_simple(question, cfg)):
            cloud = True
            provider = candidates[0]
        elif candidates:
            typer.echo("[kage] Answering locally to conserve cloud — re-run with --cloud if the answer falls short.\n")
            _write_audit({
                "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                "provider": "", "project": project,
                "notes_retrieved": len(rows), "notes_withheld": 0,
                "withheld_reasons": [], "pii_detected": [],
                "user_approved": None, "outcome": "auto_downrouted_local",
                "substitution_count": 0, "placeholder_labels": [],
            })

    # 3e disclosure gate — runs before context assembly, cloud path only
    provider_name: str = ""
    if cloud:
        provider_name = provider or cfg.get("cloud_provider", "claude")
        allowed_rows, withheld, pii_map = _disclosure_gate(rows, cfg, identity=identity, project=project)
        withheld_reasons = [w["reason"] for w in withheld]
        pii_hits = [p for ps in pii_map.values() for p in ps]

        if withheld and not allowed_rows:
            # Case 2: all notes withheld → silent Ollama fallback
            typer.echo("[kage] All retrieved context is local-only.")
            for w in withheld[:3]:
                typer.echo(f"  · withheld: {w['note_id'][:16]}  ({w['reason']})")
            typer.echo("  · Answering with local Ollama only (no cloud call).\n")
            _write_audit({
                "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                "provider": provider_name, "project": project,
                "notes_retrieved": len(rows), "notes_withheld": len(withheld),
                "withheld_reasons": withheld_reasons, "pii_detected": pii_hits,
                "user_approved": None, "outcome": "blocked_all_local",
                "substitution_count": 0, "placeholder_labels": [],
            })
            cloud = False
        else:
            user_approved = True
            require_approval = cfg.get("require_approval", True)
            session_remember = cfg.get("session_remember_approval", True)
            need_prompt = (
                require_approval
                and withheld
                and (always_ask or not session_remember or provider_name not in _session_approvals)
            )
            if need_prompt:
                # ponytail: pii_withheld is always [] since Cycle 21 — PII notes pass through
                # (values are substituted at dispatch). Branch kept for future policy modes.
                pii_withheld = [w for w in withheld if w.get("pii_patterns")]
                if pii_withheld:
                    typer.echo(
                        f"\n[kage] PII detected in {len(pii_withheld)} note(s) before dispatch to {provider_name}."
                    )
                else:
                    typer.echo(f"\n[kage] Preparing to send context to {provider_name}.")
                typer.echo(f"  · {len(allowed_rows) + len(withheld)} note(s) matched")
                for w in withheld:
                    pii_str = (
                        f" ({', '.join(w['pii_patterns'][:2])})" if w["pii_patterns"] else ""
                    )
                    typer.echo(f"  · withheld: {w['note_id'][:16]}  {w['reason']}{pii_str}")
                typer.echo(f"  · {len(allowed_rows)} note(s) will be included")
                user_approved = typer.confirm("\nProceed with partial context?", default=True)
            elif withheld:
                # already approved this session — notify but don't re-ask
                typer.echo(
                    f"[kage] {len(withheld)} note(s) withheld before dispatch to {provider_name}."
                )

            if not user_approved:
                typer.echo("[kage] Denied — falling back to local Ollama.\n")
                _write_audit({
                    "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                    "provider": provider_name, "project": project,
                    "notes_retrieved": len(rows), "notes_withheld": len(withheld),
                    "withheld_reasons": withheld_reasons, "pii_detected": pii_hits,
                    "user_approved": False, "outcome": "denied_by_user",
                    "substitution_count": 0, "placeholder_labels": [],
                })
                cloud = False
            else:
                if withheld and session_remember:
                    _session_approvals[provider_name] = True
                _write_audit({
                    "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                    "provider": provider_name, "project": project,
                    "notes_retrieved": len(rows), "notes_withheld": len(withheld),
                    "withheld_reasons": withheld_reasons, "pii_detected": pii_hits,
                    "user_approved": None if (withheld and not require_approval) else True,
                    "outcome": "dispatched",
                    # ponytail: substitution_count/labels are 0/[] here because substitution
                    # runs after this approval gate. The dispatched_fallback record (auto path)
                    # is written post-substitution and carries the real counts.
                    "substitution_count": 0, "placeholder_labels": [],
                })
                rows = allowed_rows

    context_parts = []
    sources = []
    for note_id, proj, created, path, snip, section_title, char_start, char_end in rows:
        if char_start is not None and char_end is not None:
            text = _read_section(path, char_start, char_end)
        else:
            try:
                text = _read_body(path)
            except OSError:
                text = ""
        if text:
            context_parts.append(f"[{note_id}] {text}")
            sources.append((note_id, path, section_title))

    if not cloud:
        from kage import budget
        _num_ctx = cfg.get("ollama_num_ctx", 16384)
        _reserved = cfg.get("reserved_output", budget.DEFAULT_RESERVED_OUTPUT)
        # ponytail: fixed_estimate is a rough allowance for system+bar+question
        # -- the real system prompt isn't assembled until later, so this is a
        # trim decision, not an exact accounting. The 29.1 tripwire still
        # catches an actual overflow if this estimate runs short.
        _fixed_estimate = budget.estimate_tokens(question) + 500
        _trimmed = budget.trim_notes_to_budget(context_parts, _fixed_estimate, _num_ctx, _reserved)
        sources = sources[:len(_trimmed)]
        context_parts = _trimmed

    context = "\n\n".join(context_parts) or "(no relevant notes found)"

    context_bar = ""
    if _warm_on:
        from kage import warm, warm_producers
        # ponytail: refresh_kernel blocks on a genuine page-fault (~1-3s,
        # calendar arm) but most invocations hit warm facts before TTL and
        # pay ~0ms. Ceiling: a cold-fault still blocks this answer. Upgrade:
        # background refresh once kage runs as a daemon, not a one-shot CLI.
        try:
            asyncio.run(warm_producers.refresh_kernel(
                runtime.config.warm_path, identity, keys=warm_producers._BAR_KEYS,
            ))
        except Exception:
            pass
        _facts = {
            f.key: f.value for f in warm.active_facts(runtime.config.warm_path, identity)
            if f.value
        }
        context_bar = warm_producers.render_s(identity, project, _project_inferred, _facts)
        typer.echo(f"〔{context_bar}〕")

    # ── Arm calls (Cycle 11) ──────────────────────────────────────────────
    arm_names = _detect_arms(question, identity)
    arm_results: list[str] = []
    if arm_names:
        async def _arm_flow() -> None:
            for _arm_name in arm_names:
                _result = await _call_arm(_arm_name, question, identity)
                if _result:
                    arm_results.append(f"[{_arm_name}]\n{_result}")
        asyncio.run(_arm_flow())
    arm_context = "\n\n".join(arm_results) if arm_results else ""

    if arm_context:
        from kage import guard
        arm_context, _inbound_findings = guard.neutralize(arm_context, source="ask")
        if _inbound_findings:
            _write_audit({
                "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                "type": "inbound_injection_flagged",
                "source": "ask",
                "count": len(_inbound_findings),
                "patterns": [f["pattern"] for f in _inbound_findings],
            })
            typer.echo(
                "[kage] ⚠ possible prompt-injection in fetched content — "
                "treated as data, not an instruction. The answer may be influenced. (logged)"
            )

    sub_mapping: dict[str, str] = {}
    masked_question = question
    masked_context_bar = context_bar
    if cloud:
        from kage import gate
        context, sub_mapping = gate.two_pass_gate(context, source="ask", existing_mapping=sub_mapping)
        if arm_context:
            arm_context, sub_mapping = gate.two_pass_gate(arm_context, source="ask", existing_mapping=sub_mapping)
        masked_question, sub_mapping = gate.two_pass_gate(question, source="ask", existing_mapping=sub_mapping)
        if context_bar:
            masked_context_bar, sub_mapping = gate.two_pass_gate(context_bar, source="ask", existing_mapping=sub_mapping)
        if sub_mapping:
            _sub_types = sorted({k.rsplit("_", 1)[0].lstrip("[") for k in sub_mapping})
            typer.echo(f"[kage] {len(sub_mapping)} PII span(s) substituted before dispatch "
                       f"({', '.join(_sub_types[:3])}{'…' if len(_sub_types) > 3 else ''})")

    if arm_context:
        system = (
            "You are kage, the user's personal context broker.\n\n"
            f"MEMORY (user's saved notes):\n{context}\n\n"
            f"ARM DATA (live data from connected services):\n{arm_context}\n\n"
            "Answer using MEMORY and ARM DATA. Clearly distinguish:\n"
            "- facts from saved notes (cite 'from your notes')\n"
            "- live data from a connected service (cite 'from your calendar' or 'from your email')\n"
            "If neither contains the answer, say so explicitly.\n"
            "If ARM DATA is empty, shows an error/block/CAPTCHA/HTTP error (e.g. 429), or a "
            "'no results'/'unavailable' marker, tell the user plainly the tool returned nothing "
            "-- do NOT answer from your own knowledge, and NEVER invent search results, "
            "headlines, article text, prices, or links."
        )
        effective_context = ""
    else:
        system = (
            "You are kage, the user's personal memory assistant. "
            "Answer ONLY using the CONTEXT below — the user's own saved notes. "
            "If the answer is not in the context, say exactly: "
            "'I don't know — nothing in your notes covers this.' "
            "Do not use general knowledge. Be concise."
        )
        effective_context = context
    thinking = ""

    answer = ""
    if cloud:
        _bar_line = f"[{masked_context_bar}]\n" if masked_context_bar else ""
        user_msg = (
            f"{_bar_line}{masked_question}" if arm_context
            else f"CONTEXT:\n{effective_context}\n\n{_bar_line}QUESTION: {masked_question}"
        )
        if auto and candidates:
            for pname in candidates:
                _pcfg = {**DEFAULT_PROVIDERS.get(pname, {}), **cfg.get("providers", {}).get(pname, {})}
                _model = _pcfg.get("model", pname)
                if task_class == "multimodal" and pname == candidates[0]:
                    typer.echo("[kage] Multimodal route: no attachment provided — answering from notes only.")
                typer.echo(f"· asking {_model} via {pname} ({len(rows)} note(s) as context)…\n")
                try:
                    answer = _call_cloud(pname, system, user_msg, cfg)
                    if pname != candidates[0]:
                        _write_audit({"ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"), "provider": pname, "project": project, "notes_retrieved": len(rows), "notes_withheld": 0, "withheld_reasons": [], "pii_detected": [], "user_approved": True, "outcome": "dispatched_fallback", "substitution_count": len(sub_mapping), "pii_type_counts": {t: sum(1 for k in sub_mapping if k.lstrip("[").rsplit("_", 1)[0] == t) for t in sorted({k.lstrip("[").rsplit("_", 1)[0] for k in sub_mapping})}})
                    break
                except CloudError:
                    if pname != candidates[-1]:
                        for p in candidates:
                            _session_approvals[p] = True
                        typer.echo(f"[kage] {pname} failed, trying fallback…")
                    else:
                        if task_class == "research":
                            typer.echo("[kage] Web search unavailable. Answering from notes only.")
                        cloud = False
        else:
            default_pcfg = DEFAULT_PROVIDERS.get(provider_name, {})
            user_pcfg = cfg.get("providers", {}).get(provider_name, {})
            pcfg = {**default_pcfg, **user_pcfg}
            model = pcfg.get("model", provider_name)
            typer.echo(f"· asking {model} via {provider_name} ({len(rows)} note(s) as context)…\n")
            try:
                answer = _call_cloud(provider_name, system, user_msg, cfg)
            except CloudError as e:
                typer.echo(str(e), err=True)
                raise typer.Exit(code=1)
    if not cloud:
        model = cfg.get("model", "qwen3:14b")
        url = cfg.get("ollama_url", "http://localhost:11434") + "/api/generate"
        typer.echo(f"· asking {model} ({len(rows)} note(s) as context)…\n")
        from kage.learn import load_learned_prompt as _load_lp
        _learned = _load_lp(task_class, home=runtime.config.home)
        if _learned:
            system = system + f"\n\n[kage learned rules — {task_class}]\n{_learned}"
        _bar_line = f"[{context_bar}]\n" if context_bar else ""
        if effective_context:
            prompt = f"{system}\n\nCONTEXT (the user's notes):\n{effective_context}\n\n{_bar_line}QUESTION: {question}"
        else:
            prompt = f"{system}\n\n{_bar_line}QUESTION: {question}"
        try:
            from kage import budget
            _num_predict = budget.num_predict_for(
                cfg.get("ollama_num_ctx", 16384),
                cfg.get("reserved_output", budget.DEFAULT_RESERVED_OUTPUT),
            )
            out = _post_json(url, {"model": model, "prompt": prompt, "stream": False, "think": think, "options": {"num_ctx": cfg.get("ollama_num_ctx", 16384), "num_predict": _num_predict}}, timeout=300)
        except urllib.error.URLError:
            typer.echo("Can't reach the local model. Is Ollama running? (`ollama serve`) — or use --cloud.", err=True)
            raise typer.Exit(code=1)
        _num_ctx = cfg.get("ollama_num_ctx", 16384)
        _peval = out.get("prompt_eval_count")
        if _peval is not None and _peval >= _num_ctx - 8:
            typer.echo(
                "[kage] ⚠ prompt filled the context window — output may be missing context",
                err=True,
            )
            _write_audit({
                "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                "type": "context_window_filled",
                "prompt_eval_count": _peval, "num_ctx": _num_ctx,
            })
        answer = out.get("response", "").strip()
        thinking = out.get("thinking", "").strip() if think else ""

    if cloud and sub_mapping and answer:
        from kage.redact import restore as _restore
        answer = _restore(answer, sub_mapping)

    if thinking:
        typer.echo(f"[thinking]\n{thinking}\n")
    typer.echo(answer or "(no answer returned)")

    if arm_context:
        typer.echo(f"\nSources: {', '.join(arm_names)} (live arm)")
    elif not no_sources and sources:
        typer.echo("\nSources:")
        for note_id, path, section_title in sources:
            label = f"§ {section_title}" if section_title else _disp(runtime.config.home / path)
            typer.echo(f"  • {note_id}  {label}")


@app.command()
def forget(
    ident: str = typer.Argument(..., help="The note's id or a unique prefix (see `kage list`)."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the confirm prompt."),
) -> None:
    """Delete a saved note — its markdown file and its index rows. Asks first."""
    _require_init()

    conn = runtime.store.connect()
    try:
        matches = conn.execute(
            "SELECT id, project, content_path FROM memories WHERE id = ? OR id LIKE ?",
            (ident, ident + "%"),
        ).fetchall()

        if not matches:
            typer.echo(f"No note matches '{ident}'.  (see: kage list)", err=True)
            raise typer.Exit(code=1)
        if len(matches) > 1:
            typer.echo(f"'{ident}' matches {len(matches)} notes — be more specific:", err=True)
            for mid, proj, _ in matches:
                typer.echo(f"  {mid}  [{proj or 'no-project'}]")
            raise typer.Exit(code=1)

        mem_id, proj, path = matches[0]
        try:
            body = _read_body(path)
        except OSError:
            body = "(markdown file missing)"
        preview = (body[:70] + "…") if len(body) > 70 else body
        typer.echo(f'\n  [{proj or "no-project"}] {preview}')
        typer.echo(f"  {mem_id}")
        if not yes and not typer.confirm("Forget this note? This permanently deletes it.", default=False):
            typer.echo("Kept — nothing deleted.")
            raise typer.Exit()

        chunk_ids = [row[0] for row in conn.execute(
            "SELECT id FROM chunks WHERE note_id = ?", (mem_id,)
        ).fetchall()]
        conn.execute("DELETE FROM chunks WHERE note_id = ?", (mem_id,))
        conn.execute("DELETE FROM memories WHERE id = ?", (mem_id,))
        conn.execute("DELETE FROM memory_fts WHERE id = ?", (mem_id,))  # and the index
        conn.execute("DELETE FROM memory_projects WHERE mem_id = ?", (mem_id,))
        conn.execute("DELETE FROM memory_identities WHERE mem_id = ?", (mem_id,))
        conn.execute("DELETE FROM approval_queue WHERE note_id = ? AND decision IS NULL", (mem_id,))
        # session_turns.note_ids is deliberately NOT cleaned: it is conversation history -- a record
        # of what was actually retrieved at the time -- not a live reference. Rewriting it to hide
        # that a since-deleted note was once used would falsify that history. (Cycle 49.)
        conn.commit()
        (runtime.config.home / path).unlink(missing_ok=True)  # remove the source of truth
    finally:
        conn.close()

    if chunk_ids:
        try:
            _get_chroma().delete(ids=chunk_ids)
        except OllamaUnavailable:
            typer.echo("  ⚠ vector index not updated — run: kage reindex", err=True)

    typer.echo(f"  ✓ forgotten   [{mem_id}]")


@app.command()
def status(
    audit: bool = typer.Option(False, "--audit", help="Show last N dispatch records from the audit log."),
    audit_n: int = typer.Option(10, "--n", help="Number of audit records to show (with --audit)."),
) -> None:
    """Show what kage holds and where it lives."""
    _require_init()

    _audit_path = runtime.config.home / "audit.jsonl"
    if audit:
        if not _audit_path.exists():
            typer.echo(f"  no audit log yet — {_disp(_audit_path)}")
            return
        try:
            lines = _audit_path.read_text().strip().splitlines()
            records = [json.loads(line) for line in lines if line.strip()]
            last = records[-audit_n:]
            typer.echo(f"\n  Audit log ({len(last)} of {len(records)} record(s)):\n")
            for r in last:
                ts = r.get("ts", "")[:16].replace("T", " ")
                prov = r.get("provider", "?")
                retrieved = r.get("notes_retrieved", 0)
                wh = r.get("notes_withheld", 0)
                outcome = r.get("outcome", "?")
                typer.echo(
                    f"    {ts}  {prov:<12}  {retrieved} retrieved  {wh} withheld  [{outcome}]"
                )
            typer.echo("")
        except (OSError, ValueError):
            typer.echo("  ⚠ audit log unreadable")
        return

    conn = runtime.store.connect()
    try:
        total = conn.execute("SELECT count(*) FROM memories").fetchone()[0]
        local_only_total = conn.execute(
            "SELECT count(*) FROM memories WHERE local_only = 1"
        ).fetchone()[0]
        by_proj = conn.execute(
            "SELECT COALESCE(project, '(no project)') AS p, count(*) AS c "
            "FROM memories GROUP BY p ORDER BY c DESC, p"
        ).fetchall()
    finally:
        conn.close()

    try:
        version = json.loads(runtime.config.config_path.read_text()).get("version", "?")
    except (OSError, ValueError):
        version = "?"
    db_kb = runtime.config.db_path.stat().st_size / 1024 if runtime.config.db_path.exists() else 0.0
    lo_suffix = f"  ({local_only_total} local-only)" if local_only_total else ""

    _ac_identity, _ac_project, _ac_source = _resolve_context(None, None)
    _ac_display = f"{_ac_identity}" + (f"/{_ac_project}" if _ac_project else "")

    typer.echo("\nkage status")
    typer.echo(f"  context  {_ac_display}  [{_ac_source}]")
    _active_raw = _read_active()
    _inf_total = _active_raw.get("_project_inference_total", 0)
    if _inf_total > 0:
        _inf_misses = _active_raw.get("_project_inference_misses", 0)
        _hit_rate = round(100 * (_inf_total - _inf_misses) / _inf_total)
        typer.echo(
            f"  3a       {_hit_rate}% project-inference hit-rate  "
            f"({_inf_total - _inf_misses}/{_inf_total} kept)"
        )
    typer.echo(f"  store    {_disp(runtime.config.home)}   (config v{version})")
    typer.echo(f"  memory   {total} note(s) across {len(by_proj)} project(s){lo_suffix}")
    for p, c in by_proj:
        typer.echo(f"             {c:>4}  {p}")
    typer.echo(f"  index    {_disp(runtime.config.db_path)}   ({db_kb:.0f} KB)")
    _cfg = runtime.config.data
    provider_name = _cfg.get("cloud_provider", "claude")
    _default_pcfg = DEFAULT_PROVIDERS.get(provider_name, {})
    _user_pcfg = _cfg.get("providers", {}).get(provider_name, {})
    _pcfg = {**_default_pcfg, **_user_pcfg}
    cloud_model = _pcfg.get("model", provider_name)
    typer.echo(f"  model    {_cfg.get('model', 'qwen3:14b')} local · {cloud_model} via {provider_name} (--cloud)")
    free_gb = shutil.disk_usage(runtime.config.home).free / 1e9
    typer.echo(f"  disk     {free_gb:.0f} GB free")
    arms_cfg = _cfg.get("arms", {})
    if arms_cfg:
        typer.echo("  arms")
        for arm_name, arm in arms_cfg.items():
            enabled = arm.get("enabled", False)
            transport = arm.get("transport", "stdio")
            permission = arm.get("permission", "read")
            mark = "✓" if enabled else "·"
            typer.echo(f"    {mark} {arm_name:<12}  {transport:<5}  {permission}")
    typer.echo("  ✓ everything local — nothing has left this Mac")
    # Active Monitor alerts (silent when none)
    try:
        _alert_conn = runtime.store.connect()
        _alerts = _alert_conn.execute(
            "SELECT level, msg, created_at FROM monitor_alerts WHERE resolved=0 ORDER BY created_at DESC LIMIT 5"
        ).fetchall()
        _alert_conn.close()
        if _alerts:
            typer.echo("\n  alerts")
            for _level, _msg, _at in _alerts:
                _at_short = _at[:16].replace("T", " ") if _at else ""
                typer.echo(f"    [{_level}]  {_at_short}  {_msg}")
    except Exception:
        pass
    typer.echo("")


@app.command()
def doctor() -> None:
    """Check kage's setup and flag anything broken (with how to fix it)."""
    checks: list[tuple[bool, str, str]] = []  # (ok, label, fix-hint)

    store_ok = runtime.config.home.exists() and runtime.config.memory_dir.exists() and runtime.config.index_dir.exists()
    checks.append((store_ok, "store layout (~/.kage)", "run: kage init"))

    try:
        json.loads(runtime.config.config_path.read_text())
        cfg_ok = True
    except (OSError, ValueError):
        cfg_ok = False
    checks.append((cfg_ok, "config.json readable", "run: kage init"))

    db_ok, idx_count = False, 0
    if runtime.config.db_path.exists():
        try:
            conn = runtime.store.connect()
            tables = {r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view')"
            )}
            db_ok = {"memories", "memory_fts"} <= tables
            if db_ok:
                idx_count = conn.execute("SELECT count(*) FROM memories").fetchone()[0]
            conn.close()
        except sqlite3.Error:
            db_ok = False
    checks.append((db_ok, "database + schema", "run: kage init"))

    md_count = len(list(runtime.config.memory_dir.glob("*.md"))) if runtime.config.memory_dir.exists() else 0
    consistent = db_ok and md_count == idx_count
    checks.append((
        consistent,
        f"markdown ↔ index consistent ({md_count} files / {idx_count} rows)",
        "index drifted from the markdown — a `kage reindex` is the planned fix",
    ))

    from kage import identity as _id

    if db_ok:
        try:
            conn = runtime.store.connect()
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT identity FROM memory_identities")
            tags = [row[0] for row in cursor.fetchall()]
            conn.close()
            orphans = []
            for tag in tags:
                entry = _id.get_identity(tag)
                if entry is None:
                    canonical = tag
                else:
                    canonical = entry.get("group", tag)
                if tag != canonical:
                    orphans.append(tag)
            if orphans:
                identity_ok = False
                fix_message = f"Found {len(orphans)} orphan tags: {', '.join(orphans)}. Run 'kage identity repair'."
            else:
                identity_ok = True
                fix_message = ""
        except _id.RegistryCorruptError as e:
            identity_ok = False
            fix_message = f"Registry is corrupt: {e}. Fix this before proceeding."
        except sqlite3.Error:
            identity_ok = True
            fix_message = ""
    else:
        identity_ok = True
        fix_message = ""
    checks.append((identity_ok, "identity tags canonical", fix_message))

    free_gb = shutil.disk_usage(runtime.config.home if runtime.config.home.exists() else Path.home()).free / 1e9
    checks.append((free_gb >= 1.0, f"disk space ({free_gb:.1f} GB free)", "low disk — free up space"))

    typer.echo("\nkage doctor — checking your setup\n")
    all_ok = True
    for ok, label, fix in checks:
        typer.echo(f"  {'✓' if ok else '✗'} {label}")
        if not ok:
            typer.echo(f"      → {fix}")
        all_ok = all_ok and ok

    # Advisory — unembedded chunks (⚠ warning, not a hard failure).
    if db_ok:
        try:
            conn = runtime.store.connect()
            pending = conn.execute("SELECT COUNT(*) FROM chunks WHERE needs_embed=1").fetchone()[0]
            conn.close()
            if pending > 0:
                typer.echo(f"  ⚠ {pending} chunk(s) not yet embedded → run: kage reindex")
        except sqlite3.Error:
            pass

    # Advisory — embedding model mismatch between config and ChromaDB collection.
    cfg = runtime.config.data
    config_model = cfg.get("embed_model", "nomic-embed-text")
    try:
        coll = _get_chroma()
        stored_model = (coll.metadata or {}).get("embed_model")
        stored_schema = (coll.metadata or {}).get("schema_version", "?")
        typer.echo(f"  ✓ vector index  schema v{stored_schema}  embed model: {stored_model or config_model}")
        if stored_model is not None and stored_model != config_model:
            typer.echo(f"  ✗ embedding model changed ({stored_model} → {config_model}) → run: kage reindex --force")
    except OllamaUnavailable:
        pass  # _get_chroma raises on mismatch — warning already printed by _get_chroma

    # Advisory — Ollama is needed only for `kage ask` (local); NOT a hard failure.
    model = cfg.get("model", "qwen3:14b")
    ok_ollama, detail = _ollama_status(cfg, model)
    typer.echo(f"  {'✓' if ok_ollama else '⚠'} local model: {detail}")
    if not ok_ollama:
        typer.echo(f"      → for `kage ask`: start Ollama (`ollama serve`) + `ollama pull {model}`")

    # Advisory — local context window: configured ollama_num_ctx vs. model's native
    # context length, plus a headroom warning against the session token budget.
    if ok_ollama:
        num_ctx = cfg.get("ollama_num_ctx", 16384)
        ollama_url = cfg.get("ollama_url", "http://localhost:11434")
        try:
            resp = _post_json(ollama_url + "/api/show", {"model": model})
            native_ctx = None
            for key, value in resp.get("model_info", {}).items():
                if key.endswith(".context_length"):
                    native_ctx = value
                    break
            if native_ctx is not None and num_ctx > native_ctx:
                typer.echo(f"  ✗ configured ollama_num_ctx ({num_ctx}) exceeds model's native context ({native_ctx})")
                typer.echo("      → lower ollama_num_ctx in ~/.kage/config.json")
            from kage import budget
            reserved_output = cfg.get("reserved_output", budget.DEFAULT_RESERVED_OUTPUT)
            # ponytail: 4500 is a ballpark for system + warm bar + retrieved
            # context + history combined, not an exact accounting -- same
            # estimate ceiling as budget.estimate_tokens (len/4, not a real
            # tokenizer). Good enough for an advisory, not a hard gate.
            if reserved_output + 4500 > num_ctx:
                typer.echo(f"  ⚠ ollama_num_ctx ({num_ctx}) may be too small for long chat sessions")
                typer.echo("      → consider raising ollama_num_ctx in ~/.kage/config.json")
        except Exception:
            pass

    # Advisory — cloud provider key status
    user_providers = cfg.get("providers", {})
    all_provider_names = list(DEFAULT_PROVIDERS.keys())
    for name in user_providers:
        if name not in all_provider_names:
            all_provider_names.append(name)
    typer.echo("\n  Cloud providers:")
    for name in all_provider_names:
        default_pcfg = DEFAULT_PROVIDERS.get(name, {})
        user_pcfg = user_providers.get(name, {})
        pcfg = {**default_pcfg, **user_pcfg}
        env_var = pcfg.get("api_key_env", "")
        key_set = bool(os.environ.get(env_var, ""))
        mark = "✓" if key_set else "·"
        status_word = "set" if key_set else "not set"
        typer.echo(f"    {mark} {name:<12}  {env_var:<24}  {status_word}")

    # Advisory — MCP server package importable.
    try:
        import mcp as _mcp_pkg  # noqa: F401
        mcp_ok = True
    except ImportError:
        mcp_ok = False
    typer.echo(f"  {'✓' if mcp_ok else '⚠'} MCP server (mcp[cli]){'' if mcp_ok else ' — not installed'}")
    if not mcp_ok:
        typer.echo("      → pip install 'mcp[cli]'")

    # Advisory — privacy gate (Layer 3e) config
    local_only_projects = cfg.get("local_only_projects", [])
    if local_only_projects:
        typer.echo(f"  ✓ privacy gate  {len(local_only_projects)} local-only project(s) configured")
    else:
        typer.echo("  · privacy gate  no local_only_projects set (--local flag still works per note)")

    # Advisory — audit log writable
    audit_ok = True
    try:
        with open(runtime.config.home / "audit.jsonl", "a"):
            pass
    except OSError:
        audit_ok = False
    typer.echo(f"  {'✓' if audit_ok else '⚠'} audit log  {_disp(runtime.config.home / 'audit.jsonl')}")
    if not audit_ok:
        typer.echo("      → check write permissions on ~/.kage")

    # Advisory — Accessibility TCC (needed by observe.py)
    try:
        from ApplicationServices import AXIsProcessTrusted  # type: ignore
        ax_ok = AXIsProcessTrusted()
        typer.echo(f"  {'✓' if ax_ok else '·'} Accessibility TCC{'' if ax_ok else ' — grant in System Settings → Privacy → Accessibility → add Terminal (or the uv binary for launchd)'}")
    except ImportError:
        typer.echo("  · Accessibility TCC — pyobjc-framework-ApplicationServices not installed (optional, needed by kage monitor)")

    # Advisory — arm health
    arms_cfg = cfg.get("arms", {})
    if arms_cfg:
        typer.echo("\n  Arms:")
        for arm_name, arm in arms_cfg.items():
            if not arm.get("enabled", False):
                typer.echo(f"    · {arm_name:<12}  disabled")
                continue
            ok = asyncio.run(_check_arm_health(arm_name))
            if ok:
                typer.echo(f"    ✓ {arm_name:<12}  reachable")
            else:
                arm_transport = arm.get("transport", "stdio")
                if arm_transport == "sse" and not cfg.get("google_oauth", {}).get("refresh_token"):
                    typer.echo(f"    ✗ {arm_name:<12}  missing google_oauth credentials (run: kage arm auth)")
                else:
                    typer.echo(f"    ✗ {arm_name:<12}  unreachable")

    if all_ok:
        typer.echo("\n✓ kage looks healthy.\n")
    else:
        typer.echo("\n✗ some checks failed — see fixes above.\n")
        raise typer.Exit(code=1)


def _migrate_identity_axis(dry_run: bool = False) -> dict:
    conn = runtime.store.connect()
    try:
        if not dry_run:
            cur1 = conn.execute("INSERT OR IGNORE INTO memory_identities(mem_id, identity) SELECT id, 'personal' FROM memories")
            identities_added = cur1.rowcount
            cur2 = conn.execute("INSERT OR IGNORE INTO memory_projects(mem_id, project) SELECT id, project FROM memories WHERE project IS NOT NULL AND project != ''")
            projects_added = cur2.rowcount
            conn.execute("UPDATE memories SET state = 'baseline' WHERE (project IS NULL OR project = '') AND state = 'scoped'")
            conn.commit()
        else:
            identities_added = conn.execute("SELECT COUNT(*) FROM memories m WHERE NOT EXISTS (SELECT 1 FROM memory_identities mi WHERE mi.mem_id = m.id AND mi.identity = 'personal')").fetchone()[0]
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


@app.command()
def migrate(
    dry_run: bool = typer.Option(False, "--dry-run", "-n", help="Show what would change without writing."),
) -> None:
    if not dry_run:
        typer.echo("This will update frontmatter for all notes in ~/.kage/memory and populate the identity axis join tables.")
        typer.echo("Back up ~/.kage before proceeding.")
        if not typer.confirm("Continue?", default=False):
            raise typer.Exit()
    stats = _migrate_identity_axis(dry_run=dry_run)
    prefix = "[DRY RUN] " if dry_run else ""
    typer.echo(f"{prefix}Migration complete:")
    typer.echo(f"  notes found:          {stats['notes']}")
    typer.echo(f"  identities added:     {stats['identities_added']}")
    typer.echo(f"  projects added:       {stats['projects_added']}")
    typer.echo(f"  frontmatter updated:  {stats['frontmatter_updated']}")


def _repair_identity_tags(dry_run: bool = False) -> dict:
    """Migrate orphaned identity tags (a label used instead of its canonical
    group — e.g. 'personal-us' instead of 'personal') to the canonical group,
    in both memory_identities and note frontmatter. See Cycle 28.1."""
    import re

    from kage import identity as _id

    conn = runtime.store.connect()
    try:
        identities = [row[0] for row in conn.execute(
            "SELECT DISTINCT identity FROM memory_identities"
        ).fetchall()]

        orphans = {}
        for identity in identities:
            entry = _id.get_identity(identity)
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


@app.command()
def chat(
    project: str = typer.Option(None, "--project", "-p", help="Pin context to a project."),
    identity: str = typer.Option("personal", "--identity", "-i", help="Identity scope (pinned for session lifetime)."),
    provider: str = typer.Option(None, "--provider", help="Starting destination: provider name or leave blank for ollama."),
    limit: int = typer.Option(5, "--limit", "-n", help="Notes per turn."),
) -> None:
    """Dev/debug cockpit: stateful conversation with kage. Identity and project are pinned; destination is switchable via /use."""
    _require_init()
    cfg = runtime.config.data
    _warm_on = cfg.get("warm_context", False)
    _project_inferred = False
    if _warm_on:
        from kage.context import _mark_project_inferred, _resolve_context_rich
        _resolution = _resolve_context_rich(identity, project)
        project = _resolution.project.value
        _project_inferred = _resolution.project.confidence == "inferred"
        _mark_project_inferred(_project_inferred)
    destination = provider or "ollama"
    session_id = _session_create(identity, project, destination)
    _last_sources: list = []
    typer.echo(f"kage chat  [{identity} · {project or 'all'} · {destination}]  /help for commands")
    typer.echo("-" * 60)
    while True:
        try:
            raw = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            typer.echo("\n[kage] bye.")
            break
        if not raw:
            continue
        if raw.startswith("/"):
            parts = raw.split(maxsplit=1)
            cmd = parts[0].lower()
            arg = parts[1] if len(parts) > 1 else ""
            if cmd == "/exit":
                typer.echo("[kage] bye.")
                break
            elif cmd == "/help":
                typer.echo("/help     show this")
                typer.echo("/exit     quit")
                typer.echo("/new      start a fresh session (identity+project stay pinned)")
                typer.echo("/use <p>  switch destination to provider p (or ollama)")
                typer.echo("/clear    clear screen")
                typer.echo("/scope    show current session scope")
                typer.echo("/sources  show sources from last turn")
                typer.echo("/history  show turn history")
            elif cmd == "/new":
                session_id = _session_create(identity, project, destination)
                _last_sources = []
                typer.echo(f"[kage] New session: {session_id[:8]}")
            elif cmd == "/use":
                if not arg:
                    typer.echo("[kage] Usage: /use <provider>  (e.g. /use claude, /use ollama)")
                    continue
                try:
                    new_dest, safe_turns, withheld = _session_switch(session_id, arg.strip(), cfg, identity, project)
                    destination = new_dest
                    typer.echo(f"[kage] Switched to {destination}.")
                    if withheld:
                        typer.echo(f"  · {len(withheld)} turn(s) withheld from new destination (privacy gate).")
                except ValueError as e:
                    typer.echo(f"[kage] Error: {e}")
            elif cmd == "/clear":
                typer.echo("\033[2J\033[H", nl=False)
            elif cmd == "/scope":
                session = _session_load(session_id)
                if session:
                    typer.echo(f"  identity   {identity}")
                    typer.echo(f"  project    {project or '(all)'}")
                    typer.echo(f"  dest       {destination}")
                    typer.echo(f"  session    {session_id[:8]}…")
            elif cmd == "/sources":
                if not _last_sources:
                    typer.echo("[kage] No sources from last turn.")
                else:
                    typer.echo("Sources (last turn):")
                    for note_id, path, section_title in _last_sources:
                        label = f"§ {section_title}" if section_title else _disp(runtime.config.home / path)
                        typer.echo(f"  • {note_id}  {label}")
            elif cmd == "/history":
                turns = _session_turns(session_id, token_budget=10_000_000)
                if not turns:
                    typer.echo("[kage] No history yet.")
                for turn in turns:
                    content = turn["content"]
                    content_short = content[:60].replace(chr(10), " ")
                    typer.echo(f"  [{turn['idx']}] {turn['role']:9s} {content_short}{'…' if len(content) > 60 else ''}")
            else:
                typer.echo(f"[kage] Unknown command: {cmd}  (type /help)")
            continue
        history = _session_turns(session_id)
        condensed = _condense_query(history, raw)
        rows = _search(condensed, project, limit, any_terms=True, identity=identity)
        if destination != "ollama":
            all_turns = _session_turns(session_id, token_budget=10_000_000)
            safe_turns, withheld_turns = _gate_conversation(all_turns, cfg, identity, project)
            if withheld_turns:
                typer.echo(f"[kage] {len(withheld_turns)} turn(s) withheld from {destination} (privacy gate).")
            rows, _, _repl_pii_map = _disclosure_gate(rows, cfg, identity=identity, project=project)
            history_for_answer = safe_turns
        else:
            history_for_answer = history
        context_parts = []
        _last_sources = []
        note_ids_this_turn: list[str] = []
        for note_id, proj, created, path, snip, section_title, char_start, char_end in rows:
            if char_start is not None and char_end is not None:
                text = _read_section(path, char_start, char_end)
            else:
                try:
                    text = _read_body(path)
                except OSError:
                    text = ""
            if text:
                context_parts.append(f"[{note_id}] {text}")
                _last_sources.append((note_id, path, section_title))
                note_ids_this_turn.append(note_id)

        if destination == "ollama":
            from kage import budget
            _num_ctx = cfg.get("ollama_num_ctx", 16384)
            _reserved = cfg.get("reserved_output", budget.DEFAULT_RESERVED_OUTPUT)
            _fixed_estimate = budget.estimate_tokens(condensed) + 500
            _trimmed = budget.trim_notes_to_budget(context_parts, _fixed_estimate, _num_ctx, _reserved)
            _last_sources = _last_sources[:len(_trimmed)]
            note_ids_this_turn = note_ids_this_turn[:len(_trimmed)]
            context_parts = _trimmed

        context = "\n\n".join(context_parts)
        context_bar = ""
        if _warm_on:
            from kage import warm, warm_producers
            try:
                asyncio.run(warm_producers.refresh_kernel(
                    runtime.config.warm_path, identity, keys=warm_producers._BAR_KEYS,
                ))
            except Exception:
                pass
            _facts = {
                f.key: f.value for f in warm.active_facts(runtime.config.warm_path, identity)
                if f.value
            }
            context_bar = warm_producers.render_s(identity, project, _project_inferred, _facts)
            typer.echo(f"〔{context_bar}〕")
        condensed_for_answer = f"[{context_bar}]\n{condensed}" if context_bar else condensed
        _req_map: dict[str, str] = {}
        if destination != "ollama":
            from kage import gate
            # per-request mapping: one shared map so the same real value gets one placeholder;
            # discarded after restore (never accumulated across turns).
            condensed_for_answer, _req_map = gate.two_pass_gate(condensed_for_answer, source="chat", existing_mapping=_req_map)
            masked_history: list[dict] = []
            for _t in history_for_answer:
                _mc, _req_map = gate.two_pass_gate(_t["content"], source="chat", existing_mapping=_req_map)
                masked_history.append({**_t, "content": _mc})
            history_for_answer = masked_history
            context, _req_map = gate.two_pass_gate(context, source="chat", existing_mapping=_req_map)
        try:
            answer = next(iter(_answer(condensed_for_answer, history_for_answer, context, destination, cfg)))
        except OllamaUnavailable as e:
            typer.echo(f"[kage] Ollama unavailable: {e}", err=True)
            continue
        except CloudError as e:
            typer.echo(f"[kage] Cloud error: {e}", err=True)
            continue
        if destination != "ollama" and _req_map and answer:
            from kage.redact import restore as _rst
            answer = _rst(answer, _req_map)
        if destination == "ollama":
            model_name = cfg.get("ollama_model", "qwen3:14b")
        else:
            default_pcfg = DEFAULT_PROVIDERS.get(destination, {})
            user_pcfg = cfg.get("providers", {}).get(destination, {})
            pcfg = {**default_pcfg, **user_pcfg}
            model_name = pcfg.get("model", destination)
        est_tokens = len(answer) // 4
        _session_append(session_id, "user", raw, note_ids_this_turn, destination, model_name, None, None)
        # ponytail: real answer stored (not placeholder form). Cloud echoes of a [LABEL_N]
        # placeholder appear verbatim to the user if the cloud doesn't reformat them (verbatim
        # echo only; non-verbatim reformatting is a known ceiling, not a full round-trip guarantee).
        _session_append(session_id, "assistant", answer, [], destination, model_name, None, est_tokens)
        typer.echo(answer)
        typer.echo(f"\n[{model_name} · {destination} · ~{est_tokens}tok]")


@app.command()
def serve() -> None:
    """Start the local OpenAI-compatible chat endpoint (kage's face). Localhost-only, token-gated."""
    _require_init()
    from kage import serve as _serve
    _serve.run(runtime.config.data)


@_mcp_app.command("serve")
def mcp_serve(identity: str = typer.Option(None, "--identity", help="Bind this MCP server process to a single identity -- never inferred, only ever this exact value for the process lifetime."), project: str = typer.Option(None, "--project", help="Bind this MCP server process to a single project scope (optional; requires --identity).")) -> None:
    """Start the kage MCP server (stdio transport — for Claude Code, Antigravity 2.0, etc.)."""
    _require_init()
    if project is not None and identity is None:
        typer.echo("--project requires --identity — a project-only bind is ambiguous.", err=True)
        raise typer.Exit(code=1)
    if identity is not None:
        from kage import context as _context
        _context._set_server_bind(identity, project)
        _write_audit({"ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"), "type": "mcp_serve_launched", "identity": identity, "project": project})
    try:
        from kage.mcp_server import mcp as _mcp
    except ImportError:
        typer.echo("MCP not installed — run: pip install 'mcp[cli]'", err=True)
        raise typer.Exit(code=1)
    _mcp.run(transport="stdio")


@app.command("code")
def code(
    folder: str = typer.Argument(..., help="Workspace folder to open in Antigravity."),
    identity: str = typer.Option(None, "--identity", help="Bind this workspace to a kage identity (skips the interactive prompt)."),
    project: str = typer.Option(None, "--project", help="Bind this workspace to a kage project (skips the interactive prompt)."),
) -> None:
    """Launch Antigravity on <folder>, bound to a kage identity+project via the launcher registry."""
    _require_init()
    folder_path = Path(folder).expanduser().resolve()
    from kage import launcher as _launcher
    try:
        _launcher.run(folder_path, identity, project)
    except subprocess.CalledProcessError as e:
        typer.echo(f"Antigravity launch failed: {e}", err=True)
        raise typer.Exit(code=1)
    except FileNotFoundError as e:
        typer.echo(f"antigravity-ide not found on PATH -- is Antigravity installed? ({e})", err=True)
        raise typer.Exit(code=1)
    except RuntimeError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(code=1)


@_scout_app.command("run")
def scout_run(yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt")) -> None:
    """Fetch all sources, run both ADK stages, write morning report, update cache."""
    from kage import scout as _scout
    if not yes:
        typer.echo("Scout will run now. This uses cloud tokens (~5 min, OpenRouter).")
        answer = typer.prompt("Proceed? [y/N]", default="N")
        if answer.strip().lower() not in ("y", "yes"):
            typer.echo("Aborted.")
            raise typer.Exit(code=0)
    try:
        _scout.run("run")
    except RuntimeError as e:
        typer.echo(str(e), err=True)
        raise typer.Exit(code=1)


@_scout_app.command("dry-run")
def scout_dry_run() -> None:
    """Fetch + broad stage only; print output, write no report or cache."""
    from kage import scout as _scout
    result = _scout.run("dry-run")
    typer.echo(result or "(no output)")


@_scout_app.command("bootstrap")
def scout_bootstrap() -> None:
    """One-time setup: fetch + broad stage, write bootstrap.md, seed seen-cache."""
    from kage import scout as _scout
    _scout.run("bootstrap")


@_scout_app.command("status")
def scout_status() -> None:
    """Show last run date, cache size, and enabled state."""
    from kage import scout as _scout
    cfg = runtime.config.data
    scout_cfg = cfg.get("scout", {})
    enabled = scout_cfg.get("enabled", False)
    cache = _scout._load_seen_cache()
    home = runtime.config.home
    reports = sorted((home / "scout").glob("????-??-??.md")) if (home / "scout").exists() else []
    last = reports[-1].stem if reports else "never"
    typer.echo(f"enabled: {enabled}")
    typer.echo(f"last run: {last}")
    typer.echo(f"cache size: {len(cache)} items")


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


@_monitor_app.command("run")
def monitor_run() -> None:
    """Run one Monitor pass — observe (local) then digest (cloud)."""
    from kage import monitor as _mon
    cfg = runtime.config.data
    typer.echo("Monitor: observing…")
    try:
        _mon._observe_impl(cfg)
    except Exception as e:
        typer.echo(f"observe error: {e}", err=True)
        return
    typer.echo("Monitor: digesting…")
    try:
        _mon._digest_impl(cfg)
    except Exception as e:
        typer.echo(f"digest error: {e}", err=True)
        return
    typer.echo("Monitor: done.")


@_monitor_app.command("ax-daemon")
def monitor_ax_daemon() -> None:
    """Run AX event capture daemon (blocks — managed by launchd)."""
    from kage import observe as _obs
    _obs.start_observer()


@_monitor_app.command("observe")
def monitor_observe() -> None:
    """Run one MonitorObserve pass (local Qwen3 only)."""
    from kage import monitor as _mon
    try:
        _mon._observe_impl(runtime.config.data)
    except Exception as e:
        typer.echo(f"observe error: {e}", err=True)


@_monitor_app.command("digest")
def monitor_digest() -> None:
    """Run MonitorDigest on today's accumulated observations (cloud)."""
    from kage import monitor as _mon
    try:
        _mon._digest_impl(runtime.config.data)
    except Exception as e:
        typer.echo(f"digest error: {e}", err=True)


@_monitor_app.command("last")
def monitor_last() -> None:
    """Print the most recent Monitor digest."""
    monitor_dir = runtime.config.home / "monitor"
    mds = sorted(monitor_dir.glob("*.md"), reverse=True) if monitor_dir.exists() else []
    if not mds:
        typer.echo("No Monitor digests found. Run: kage monitor run")
        return
    typer.echo(mds[0].read_text())


@_monitor_app.command("status")
def monitor_status() -> None:
    """Print Monitor state.json summary: health, queue, alerts, active model."""
    from kage import monitor as _mon
    home = Path.home()
    if _mon.is_installed(home):
        typer.echo(f"watching:      {'yes' if _mon.is_running(home) else 'no (paused)'}")
    else:
        typer.echo("watching:      not installed")
    state_path = runtime.config.home / "monitor" / "state.json"
    if not state_path.exists():
        typer.echo("No Monitor state found. Run: kage monitor run")
        return
    try:
        state = json.loads(state_path.read_text())
        typer.echo(f"last updated:  {state.get('last_updated', '?')}")
        if state.get("digest_preview"):
            typer.echo(f"digest:        {state['digest_preview'][:120]}…")
        alerts = state.get("alerts", [])
        if alerts:
            typer.echo(f"alerts:        {len(alerts)} active")
            for a in alerts[:3]:
                typer.echo(f"  [{a.get('level','?')}] {a.get('msg','')}")
    except (OSError, ValueError) as e:
        typer.echo(f"Error reading state.json: {e}")


@_monitor_app.command("install")
def monitor_install() -> None:
    """Generate launchd plists and install Monitor observe (5 min) + digest (07:00 daily)."""
    import os as _os
    import shutil as _shutil
    import subprocess as _sp

    from kage import monitor as _mon
    from kage.arms import _resolve_repo_root
    uv_path = _shutil.which("uv")
    if not uv_path:
        typer.echo("Error: uv not found on PATH. Install uv first.", err=True)
        raise typer.Exit(1)
    project_root = _resolve_repo_root()
    home = str(Path.home())
    log_dir = Path.home() / ".kage" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    uid = f"gui/{_os.getuid()}"
    for label, gen_fn in _mon.MONITOR_JOBS.items():
        plist_path = Path.home() / ".config" / "kage" / f"{label}.plist"
        plist_path.parent.mkdir(parents=True, exist_ok=True)
        plist_path.write_text(gen_fn(uv_path, project_root, home))
        _sp.run(["launchctl", "bootout", uid, str(plist_path)], check=False)
        _sp.run(["launchctl", "bootstrap", uid, str(plist_path)], check=True)
    old = Path.home() / ".config" / "kage" / "dev.kage.monitor.plist"
    if old.exists():
        _sp.run(["launchctl", "bootout", uid, str(old)], check=False)
    typer.echo(f"Monitor installed (ax-daemon + observe + digest). Logs: {log_dir}")


@_monitor_app.command("uninstall")
def monitor_uninstall() -> None:
    """Unload Monitor from launchd and remove both plists."""
    import os as _os
    import subprocess as _sp

    from kage import monitor as _mon
    uid = f"gui/{_os.getuid()}"
    for label in _mon.MONITOR_LABELS:
        plist_path = Path.home() / ".config" / "kage" / f"{label}.plist"
        _sp.run(["launchctl", "bootout", uid, str(plist_path)], check=False)
        plist_path.unlink(missing_ok=True)
    typer.echo("Monitor uninstalled.")


@_monitor_app.command("pause")
def monitor_pause() -> None:
    """Stop Monitor watching (unload launchd jobs; plists kept)."""
    from kage import monitor as _mon
    home = Path.home()
    if not _mon.is_installed(home):
        typer.echo("Monitor is not installed. Run: kage monitor install", err=True)
        raise typer.Exit(1)
    if not _mon.pause(home):
        typer.echo("Warning: Monitor may still be running — launchctl bootout did not stop it.", err=True)
        raise typer.Exit(1)
    typer.echo("Monitor paused — not watching. Resume: kage monitor resume")


@_monitor_app.command("resume")
def monitor_resume() -> None:
    """Resume Monitor watching (reload the installed launchd jobs)."""
    from kage import monitor as _mon
    home = Path.home()
    if not _mon.is_installed(home):
        typer.echo("Monitor is not installed. Run: kage monitor install", err=True)
        raise typer.Exit(1)
    _mon.resume(home)
    typer.echo("Monitor resumed — watching.")


@_websearch_app.command("install")
def websearch_install() -> None:
    """Patch SearXNG's settings for JSON output and install a launchd LaunchAgent
    so it survives reboots. Assumes `simplexng` is on PATH and has been run once
    manually (uv tool install simplexng; simplexng --open) to generate its settings."""
    import os as _os
    import shutil as _shutil
    import subprocess as _sp

    from kage import websearch as _ws
    simplexng_path = _shutil.which("simplexng")
    if not simplexng_path:
        typer.echo("Error: simplexng not found on PATH. Install first: uv tool install simplexng", err=True)
        raise typer.Exit(1)
    settings_path = _ws.SETTINGS_PATH
    if not settings_path.exists():
        typer.echo(f"Error: {settings_path} not found. Run `simplexng` once manually first to generate it.", err=True)
        raise typer.Exit(1)
    try:
        changed = _ws.ensure_json_format(settings_path)
        _ws.ensure_localhost_bind(settings_path)
    except RuntimeError as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(1)
    if changed:
        typer.echo(f"Patched {settings_path} to allow JSON output.")
    home = str(Path.home())
    log_dir = Path.home() / ".kage" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    uid = f"gui/{_os.getuid()}"
    plist_path = Path.home() / ".config" / "kage" / "dev.kage.websearch.plist"
    plist_path.parent.mkdir(parents=True, exist_ok=True)
    plist_path.write_text(_ws.generate_websearch_plist(simplexng_path, home))
    _sp.run(["launchctl", "bootout", uid, str(plist_path)], check=False)
    _sp.run(["launchctl", "bootstrap", uid, str(plist_path)], check=True)
    typer.echo(f"Websearch (SearXNG) installed. Logs: {log_dir}")


@_websearch_app.command("uninstall")
def websearch_uninstall() -> None:
    """Unload the websearch LaunchAgent and remove its plist."""
    import os as _os
    import subprocess as _sp
    uid = f"gui/{_os.getuid()}"
    plist_path = Path.home() / ".config" / "kage" / "dev.kage.websearch.plist"
    _sp.run(["launchctl", "bootout", uid, str(plist_path)], check=False)
    plist_path.unlink(missing_ok=True)
    typer.echo("Websearch uninstalled.")


@_websearch_app.command("status")
def websearch_status() -> None:
    """Show whether SearXNG is reachable and the websearch arm's config."""
    import asyncio as _asyncio

    from kage import arms as _arms
    from kage import websearch as _ws
    cfg = runtime.config.data.get("arms", {}).get("websearch", {})
    if not cfg:
        typer.echo("websearch arm not configured in config.json.")
        raise typer.Exit(1)
    url = cfg.get("url", _ws.DEFAULT_URL)
    reachable = _asyncio.run(_arms._check_arm_health("websearch"))
    typer.echo(f"url:       {url}")
    typer.echo(f"reachable: {'yes' if reachable else 'no'}")


@_sensitive_app.command("list")
def sensitive_list() -> None:
    """List all user-defined sensitive patterns in the vault."""
    from kage.sensitive import load_vault
    vault = load_vault()
    patterns = vault.get("patterns", [])
    if not patterns:
        typer.echo("No patterns in vault. Use: kage sensitive add <label> <pattern>")
    else:
        for p in patterns:
            typer.echo(f"[{p['id']}]  {p['label']}  →  {p['pattern']}")


@_sensitive_app.command("add")
def sensitive_add(label: str = typer.Argument(..., help="Short label for this pattern"),
                  pattern: str = typer.Argument(..., help="Regex or literal string")) -> None:
    """Add a sensitive pattern to the vault."""
    import re as _re

    from kage.sensitive import add_pattern
    try:
        add_pattern(label, pattern)
        typer.echo(f"Added: {label}  →  {pattern}")
    except _re.error as exc:
        typer.echo(f"Error: invalid regex — {exc}", err=True)
        raise typer.Exit(code=1)


@_sensitive_app.command("scan")
def sensitive_scan() -> None:
    """Scan memory notes for built-in PII and vault pattern hits."""
    from kage.sensitive import bootstrap
    results = bootstrap(runtime.config.memory_dir)
    if not results:
        typer.echo("No sensitive patterns found in memory.")
    else:
        for item in results:
            typer.echo(f"{item['path']}")
            for h in item["hits"]:
                typer.echo(f"  · {h}")


# ── Cycle 27 — allowlist + privacy review commands ─────────────────────────

@_allow_app.command("list")
def allow_list() -> None:
    """List allowlisted values (never redacted by the privacy gate)."""
    from kage import gate
    entries = gate.load_allowlist().get("values", [])
    if not entries:
        typer.echo("Allowlist is empty. Use: kage allow add <label> <value>")
    else:
        for e in entries:
            typer.echo(f"[{e['id']}]  {e['label']}  →  {e['value']}  (added {e['added_at']})")


@_allow_app.command("add")
def allow_add(
    label: str = typer.Argument(..., help="Short label for this value"),
    value: str = typer.Argument(..., help="Exact value to allowlist (never redacted)"),
) -> None:
    """Add a value to the allowlist (never redacted by the gate)."""
    from kage import gate
    try:
        gate.add_allow(label, value)
    except ValueError as e:
        typer.echo(f"[kage] error: {e}", err=True)
        raise typer.Exit(1)
    typer.echo(f"Allowlisted: {label}  →  {value}")


@_allow_app.command("remove")
def allow_remove(
    entry_id: str = typer.Argument(..., help="ID shown by 'kage allow list'"),
) -> None:
    """Remove an entry from the allowlist by ID."""
    from kage import gate
    if gate.remove_allow(entry_id):
        typer.echo(f"Removed entry {entry_id}.")
    else:
        typer.echo(f"No entry with ID {entry_id} found.", err=True)
        raise typer.Exit(code=1)


@_privacy_app.command("review")
def privacy_review() -> None:
    """Review pending privacy queue items: [v]ault / [a]llow / [s]kip."""
    import re as _re

    from kage import gate
    from kage.sensitive import add_pattern
    entries = gate.load_queue()
    pending = [e for e in entries if e.get("status") == "pending"]
    if not pending:
        typer.echo("No pending items in the privacy queue.")
        return
    typer.echo(f"{len(pending)} item(s) pending review.\n")
    changed = False
    for entry in entries:
        if entry.get("status") != "pending":
            continue
        typer.echo(f"  Value  : {entry['value']}")
        typer.echo(f"  Type   : {entry['type']}")
        typer.echo(f"  Source : {entry.get('source', '?')}")
        typer.echo(f"  Seen   : {entry.get('ts', '?')}")
        choice = typer.prompt("[v]ault / [a]llow / [s]kip", default="s").strip().lower()
        if choice == "v":
            lbl = f"review-{entry['type'].lower()}"
            add_pattern(lbl, _re.escape(entry["value"]))
            entry["status"] = "vaulted"
            changed = True
            typer.echo(f"  → Added to vault as '{lbl}'\n")
        elif choice == "a":
            gate.add_allow(f"review-{entry['type'].lower()}", entry["value"])
            entry["status"] = "allowed"
            changed = True
            typer.echo("  → Added to allowlist\n")
        else:
            typer.echo("  → Skipped\n")
    if changed:
        gate.save_queue(entries)
        typer.echo("Queue updated.")


@_calendar_app.command("propose")
def calendar_propose(
    title: str = typer.Option(..., help="Event title"),
    start: str = typer.Option(..., help="ISO start e.g. 2026-07-09T14:00:00"),
    end: str = typer.Option(..., help="ISO end e.g. 2026-07-09T15:00:00"),
    cal: str = typer.Option(None, help="Calendar name"),
    why: str = typer.Option("", help="Reason for the event"),
    all_day: bool = typer.Option(False, "--all-day", help="All-day event"),
    availability: str = typer.Option(
        "busy", "--availability", help="busy|free|tentative|unavailable"
    ),
    alarm_min: int = typer.Option(
        None, "--alarm-min", help="Alarm N minutes before start (omit for none; 0 = at start)"
    ),
    notes: str = typer.Option("", "--notes", help="Event notes/body (single line, <=1000 chars)"),
) -> None:
    """Stage a calendar-event create proposal (writes nothing until approved)."""
    from kage import calendar_write
    try:
        pid = calendar_write.propose_create(
            title=title, start=start, end=end,
            calendar=cal, why=why,
            all_day=all_day, availability=availability,
            alarm_minutes_before=alarm_min, notes=notes,
        )
        typer.echo(f"Staged proposal {pid}. Review with: kage calendar queue")
    except Exception as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1)


@_calendar_app.command("queue")
def calendar_queue() -> None:
    """Show pending calendar-write proposals."""
    from kage import calendar_write
    q = calendar_write.get_queue()
    if not q:
        typer.echo("No pending proposals.")
        return
    for p in q:
        typer.echo(f"[{p['id']}]  {p.get('title','')}")
        typer.echo(f"    {p.get('start','')} - {p.get('end','')} · calendar: {p.get('calendar') or '(default)'}")
        if p.get('why'):
            typer.echo(f"    why: {p['why']}")


@_calendar_app.command("approve")
def calendar_approve(
    proposal_id: str = typer.Argument(..., help="Proposal id from `kage calendar queue`")
) -> None:
    """Approve a proposal — creates the calendar event."""
    from kage import calendar_write
    try:
        p = calendar_write.approve(proposal_id)
        typer.echo(f"Created: {p.get('title','')} (event {p.get('event_identifier','')})")
    except Exception as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1)


@_calendar_app.command("reject")
def calendar_reject(
    proposal_id: str = typer.Argument(..., help="Proposal id from `kage calendar queue`")
) -> None:
    """Reject a pending proposal."""
    from kage import calendar_write
    try:
        calendar_write.reject(proposal_id)
        typer.echo(f"Rejected {proposal_id}.")
    except Exception as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1)


@app.command()
def learn(
    task_class: str = typer.Option(None, "--class", help="Task class (code/research/reasoning/multimodal/chat)"),
    librarian: bool = typer.Option(False, "--librarian", help="Run learning pass for Librarian EPM corrections"),
    accept: bool = typer.Option(False, "--accept", help="Accept and save pending generated prompts"),
    status: bool = typer.Option(False, "--status", help="Show current active prompts per class"),
    rollback: str = typer.Option(None, "--rollback", help="Roll back named class to previous version"),
) -> None:
    """Improve local model quality by learning from kage-corrections."""
    from kage.learn import (
        ALL_CLASSES,
        _count_corrections,
        _count_total_corrections,
        accept_pending,
        run_learning_pass,
        run_librarian_learning_pass,
    )
    from kage.learn import (
        rollback as _learn_rollback,
    )

    cfg = runtime.config.data
    pending_path = runtime.config.home / "pending_learned.json"
    learned_path = runtime.config.home / "learned_prompts.json"

    if accept:
        result = accept_pending(task_class, home=runtime.config.home)
        if not result["ok"]:
            if result["reason"] == "no_pending":
                typer.echo("[kage] No pending learned prompts. Run 'kage learn' first.")
                raise typer.Exit(code=0)
            elif result["reason"] == "corrupted":
                typer.echo("[kage] Corrupted pending_learned.json.")
                raise typer.Exit(code=1)
            elif result["reason"] == "class_not_pending":
                typer.echo(f"[kage] No pending prompt for class '{result['task_class']}'.")
                raise typer.Exit(code=0)
        else:
            for item in result["accepted"]:
                typer.echo(f"[kage] Saved {item['task_class']} rules → {item['version']} ({item['correction_count']} corrections)")

    elif status:
        if not learned_path.exists():
            typer.echo("No learned prompts yet.")
            raise typer.Exit(code=0)
        try:
            data = json.loads(learned_path.read_text())
        except (OSError, ValueError):
            typer.echo("[kage] Corrupted learned_prompts.json.")
            raise typer.Exit(code=1)
        for cls in ALL_CLASSES:
            if cls in data and data[cls].get("active"):
                active = data[cls]["active"]
                entry = data[cls]["versions"][active]
                rule_count = len([ln for ln in entry["prompt"].splitlines() if ln.strip().startswith("- ")])
                typer.echo(f"  {cls:<12} {active}  {entry['date']}  {entry['correction_count']} corrections  {rule_count} rules")
            else:
                typer.echo(f"  {cls:<12} (no learned prompt)")
        for key in ["librarian"]:
            if key in data and data[key].get("active"):
                active = data[key]["active"]
                entry = data[key]["versions"][active]
                rule_count = len([ln for ln in entry["prompt"].splitlines() if ln.strip().startswith("- ")])
                typer.echo(f"  {key:<12} {active}  {entry['date']}  {entry['correction_count']} corrections  {rule_count} rules")
            else:
                typer.echo(f"  {'librarian':<12} (no learned prompt)")
        try:
            from kage.learn import _count_corrections
            ctm_count = _count_corrections("kage-ctm-librarian", home=runtime.config.home)
            typer.echo(f"  {'ctm':<12} {ctm_count} approved precedents")
        except Exception:
            pass

    elif rollback:
        result = _learn_rollback(rollback, home=runtime.config.home)
        if not result["ok"]:
            if result["reason"] == "nothing":
                typer.echo(f"[kage] Nothing to roll back for '{rollback}'.")
                raise typer.Exit(code=0)
            elif result["reason"] == "corrupted":
                typer.echo("[kage] Corrupted learned_prompts.json.")
                raise typer.Exit(code=1)
            elif result["reason"] == "already_oldest":
                typer.echo(f"[kage] {result['task_class']}: already at oldest version ({result['current']}).")
                raise typer.Exit(code=0)
        else:
            typer.echo(f"[kage] {result['task_class']}: rolled back from {result['from']} → {result['to']}")

    else:
        if librarian:
            try:
                pending = json.loads(pending_path.read_text()) if pending_path.exists() else {}
            except (OSError, ValueError):
                pending = {}
            total = _count_corrections("kage-corrections-librarian", home=runtime.config.home)
            prompt, trace, ids = run_librarian_learning_pass("kage-corrections-librarian", _call_cloud, cfg, home=runtime.config.home)
            if not prompt:
                typer.echo("[kage] No Librarian corrections found — skipping")
            else:
                typer.echo("\n--- librarian rules (pending) ---")
                typer.echo(prompt)
                pending["librarian"] = {
                    "prompt": prompt, "trace": trace,
                    "source_note_ids": ids, "correction_count": total,
                }
                tmp = pending_path.with_suffix(".json.tmp")
                tmp.write_text(json.dumps(pending, indent=2) + "\n")
                os.replace(tmp, pending_path)
                typer.echo("\nReview the rules above, then run `kage learn --accept` to save.")
            return
        targets = [task_class] if task_class else ALL_CLASSES
        try:
            pending = json.loads(pending_path.read_text()) if pending_path.exists() else {}
        except (OSError, ValueError):
            pending = {}
        total = _count_total_corrections(home=runtime.config.home)
        for cls in targets:
            prompt, trace, ids = run_learning_pass(cls, _call_cloud, cfg, home=runtime.config.home)
            if not prompt:
                typer.echo(f"[kage] No matching corrections for {cls} — skipping")
                continue
            typer.echo(f"\n--- {cls} rules (pending) ---")
            typer.echo(prompt)
            pending[cls] = {
                "prompt": prompt, "trace": trace,
                "source_note_ids": ids, "correction_count": total,
            }
        if pending:
            tmp = pending_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(pending, indent=2) + "\n")
            os.replace(tmp, pending_path)
            typer.echo("\nReview the rules above, then run `kage learn --accept` to save.")


# ── Cycle 28: identity registry ──────────────────────────────────────────────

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
        result = _repair_identity_tags(dry_run=dry_run)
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


if __name__ == "__main__":  # pragma: no cover
    app()

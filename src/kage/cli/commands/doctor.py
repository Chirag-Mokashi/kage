from __future__ import annotations

import asyncio
import json
import os
import shutil
import sqlite3
from pathlib import Path

import typer

from kage import http as _http
from kage import runtime
from kage.cloud import DEFAULT_PROVIDERS
from kage.embed import OllamaUnavailable


def doctor() -> None:
    """Check kage's setup and flag anything broken (with how to fix it)."""
    from kage import cli as _cli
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

    # Only checked when the stage is switched on: most machines have no FM licence and this
    # would read as a failure on a feature they are not using.
    _name_cfg = runtime.config.data
    if isinstance(_name_cfg, dict) and _name_cfg.get("gate_name_detection", False):
        from kage import fm as _fm
        fm_ok, fm_detail = _fm.license_status()
        checks.append((fm_ok, f"FM name detection licence ({fm_detail})", "run: fm license   -- the name stage is ON and will fail open without it"))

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
        coll = _cli._get_chroma()
        stored_model = (coll.metadata or {}).get("embed_model")
        stored_schema = (coll.metadata or {}).get("schema_version", "?")
        typer.echo(f"  ✓ vector index  schema v{stored_schema}  embed model: {stored_model or config_model}")
        if stored_model is not None and stored_model != config_model:
            typer.echo(f"  ✗ embedding model changed ({stored_model} → {config_model}) → run: kage reindex --force")
    except OllamaUnavailable:
        pass  # _get_chroma raises on mismatch — warning already printed by _get_chroma

    # Advisory — Ollama is needed only for `kage ask` (local); NOT a hard failure.
    model = cfg.get("model", "qwen3:14b")
    ok_ollama, detail = _cli._ollama_status(cfg, model)
    typer.echo(f"  {'✓' if ok_ollama else '⚠'} local model: {detail}")
    if not ok_ollama:
        typer.echo(f"      → for `kage ask`: start Ollama (`ollama serve`) + `ollama pull {model}`")

    # Advisory — local context window: configured ollama_num_ctx vs. model's native
    # context length, plus a headroom warning against the session token budget.
    if ok_ollama:
        num_ctx = cfg.get("ollama_num_ctx", 16384)
        ollama_url = cfg.get("ollama_url", "http://localhost:11434")
        try:
            resp = _http._post_json(ollama_url + "/api/show", {"model": model})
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
    typer.echo(f"  {'✓' if audit_ok else '⚠'} audit log  {_cli._disp(runtime.config.home / 'audit.jsonl')}")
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
            ok = asyncio.run(_cli._check_arm_health(arm_name))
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

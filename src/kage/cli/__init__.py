"""kage CLI — v0.1 thin slice.

One headless engine, surfaced as a CLI (blueprint #91). v0.1 commands are
one-shot. Everything kage stores is local: plain markdown is the source of
truth (#70), SQLite is a derived index (#71).
"""

from __future__ import annotations

import subprocess  # noqa: F401  (re-export; tests reach cli.subprocess as a shared-module patch handle)
from pathlib import Path

import typer

from kage import arms as _arms
from kage import privacy as _privacy
from kage import runtime
from kage import session as _session

# CloudError + DEFAULT_PROVIDERS now live in kage.cloud (Cycle 12 Slice 1); re-export so
# cli.CloudError / cli.DEFAULT_PROVIDERS stay the public/test surface.
from kage.cli.commands import allow as _allow_cmds
from kage.cli.commands import arm as _arm_cmds
from kage.cli.commands import ask as _ask_cmds
from kage.cli.commands import calendar as _calendar_cmds
from kage.cli.commands import chat as _chat_cmds
from kage.cli.commands import code as _code_cmds
from kage.cli.commands import doctor as _doctor_cmds
from kage.cli.commands import forget as _forget_cmds
from kage.cli.commands import franky as _franky_cmds
from kage.cli.commands import identity as _identity_cmds
from kage.cli.commands import import_ as _import_cmds
from kage.cli.commands import init as _init_cmds
from kage.cli.commands import learn as _learn_cmds
from kage.cli.commands import librarian as _librarian_cmds
from kage.cli.commands import list as _list_cmds
from kage.cli.commands import mcp as _mcp_cmds
from kage.cli.commands import migrate as _migrate_cmds
from kage.cli.commands import monitor as _monitor_cmds
from kage.cli.commands import privacy as _privacy_cmds
from kage.cli.commands import recall as _recall_cmds
from kage.cli.commands import reindex as _reindex_cmds
from kage.cli.commands import remember as _remember_cmds
from kage.cli.commands import scout as _scout_cmds
from kage.cli.commands import sensitive as _sensitive_cmds
from kage.cli.commands import serve as _serve_cmds
from kage.cli.commands import status as _status_cmds
from kage.cli.commands import use as _use_cmds
from kage.cli.commands import websearch as _websearch_cmds
from kage.cli.commands import where as _where_cmds
from kage.cloud import DEFAULT_PROVIDERS, CloudError  # noqa: F401

# _write_active: re-export -- tests call cli._write_active directly.
from kage.context import (  # noqa: F401
    _read_active,
    _resolve_context,
    _write_active,
)
from kage.embed import OllamaUnavailable  # noqa: F401 (tests use cli.OllamaUnavailable)
from kage.router import _candidates, _classify, _local_eligible, _triage_simple

app = typer.Typer(
    help="kage — your local context broker. Your notes, surfaced into your AI, on your machine.",
    add_completion=False,
    no_args_is_help=True,
)

app.add_typer(_mcp_cmds._mcp_app, name="mcp")

app.add_typer(_arm_cmds._arm_app, name="arm")
app.add_typer(_scout_cmds._scout_app, name="scout")
app.add_typer(_librarian_cmds._librarian_app, name="librarian")
app.add_typer(_monitor_cmds._monitor_app, name="monitor")
app.add_typer(_sensitive_cmds._sensitive_app, name="sensitive")
app.add_typer(_calendar_cmds._calendar_app, name="calendar")
app.add_typer(_allow_cmds._allow_app, name="allow")
app.add_typer(_privacy_cmds._privacy_app, name="privacy")
app.add_typer(_identity_cmds._identity_app, name="identity")
app.add_typer(_websearch_cmds._websearch_app, name="websearch")
app.add_typer(_franky_cmds._franky_app, name="franky")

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


app.command()(_init_cmds.init)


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

# _http: re-export -- tests reach cli._http as a shared-module patch handle.
from kage import http as _http  # noqa: E402,F401

# Chunking lives in kage.chunk (audit WI-4). Re-exported here so cli.* stays the
# test/patch surface -- notes._save and index._reindex_force/_reindex_pending
# (Cycle 38 Phase 1 Steps 10-11) reach _chunk_note via a lazy call-back into
# this module specifically so cli._chunk_note stays their live patch point.
from kage.chunk import (  # noqa: E402,F401  (re-export shim — used via cli.* in tests)
    _CHUNK_MIN,
    _CHUNK_OVERLAP,
    _CHUNK_TARGET,
    _chunk_note,
    _hard_windows,
    _split_on_headers,
    _window_by_pieces,
)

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


def _embed(text: str) -> list[float]:
    """Embed text via Ollama /api/embed; raises OllamaUnavailable on failure."""
    return runtime.embed.embed(text, runtime.config.data)


def _get_chroma():
    cfg = runtime.config.data
    return runtime.vector.collection(runtime.config.chroma_dir, cfg.get("embed_model", "nomic-embed-text"))


def _ollama_status(cfg: dict, model: str) -> tuple[bool, str]:
    """Is Ollama reachable and the model pulled? (advisory — only `ask` needs it)."""
    return runtime.embed.status(cfg, model)


app.command(name="use")(_use_cmds.use_)


app.command()(_where_cmds.where)


app.command()(_remember_cmds.remember)


app.command(name="import")(_import_cmds.import_)


app.command()(_reindex_cmds.reindex)


app.command(name="list")(_list_cmds.list_)


app.command()(_recall_cmds.recall)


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


app.command()(_ask_cmds.ask)
# Re-exported so `from kage.cli import ask` / `cli.ask` (test surface, e.g.
# inspect.getsource(cli.ask)) keeps resolving after the move to
# cli/commands/ask.py.
ask = _ask_cmds.ask


app.command()(_forget_cmds.forget)


app.command()(_status_cmds.status)


app.command()(_doctor_cmds.doctor)


app.command()(_migrate_cmds.migrate)


app.command()(_chat_cmds.chat)


app.command()(_serve_cmds.serve)


app.command("code")(_code_cmds.code)


# Re-exported so `from kage.cli import monitor_run/monitor_install` (test surface)
# keeps resolving after Cycle 38 Phase 2a Step 11 moved the real bodies to
# cli/commands/monitor.py.
monitor_run = _monitor_cmds.monitor_run
monitor_install = _monitor_cmds.monitor_install


# Re-exported so `from kage.cli import websearch_install/uninstall/status` (test surface)
# keeps resolving after Cycle 38 Phase 2a Step 7 moved the real bodies to
# cli/commands/websearch.py.
websearch_install = _websearch_cmds.websearch_install
websearch_uninstall = _websearch_cmds.websearch_uninstall
websearch_status = _websearch_cmds.websearch_status


app.command()(_learn_cmds.learn)



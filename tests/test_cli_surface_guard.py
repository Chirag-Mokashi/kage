"""Cycle 38 Phase 0 safety-net tests (see docs/cycle-38-codebase-refactor.md
section B7.3). Written BEFORE any code in the cli.py split moves, per the
7-step dev-workflow gate. Two failure modes get closed here:

1. Existence drift -- the 26-symbol `_cli.X` union that engine.py/mcp_server.py/
   serve.py import, plus the narrower subsets scout.py and webapi.py import
   directly, must keep existing on the cli module through every future step.
2. Effectiveness rot (cold-review BLOCKER 2 from the pitch doc) -- a re-export
   shim always satisfies hasattr() even after the real implementation and the
   effective monkeypatch point have moved to another module. An existence
   check alone would stay green through that kind of silent breakage, so this
   file also patches a seam and proves a downstream caller in cli.py actually
   observes the fake.
"""
from __future__ import annotations

from typer.testing import CliRunner

from kage import cli, runtime
from kage.config import Config
from kage.store import Store

from fakes import _FakeChromaCollection


def _patch_home(monkeypatch, home) -> None:
    db_path = home / "indexes" / "kage.db"
    for attr, val in {
        "KAGE_HOME": home, "MEMORY_DIR": home / "memory",
        "INDEX_DIR": home / "indexes", "DB_PATH": db_path,
        "CONFIG_PATH": home / "config.json", "CHROMA_DIR": home / "chroma",
    }.items():
        monkeypatch.setattr(cli, attr, val)
    monkeypatch.setattr(runtime, "config", Config(home))
    monkeypatch.setattr(runtime, "store", Store(db_path))


def _mp_home(monkeypatch, tmp_path):
    h = tmp_path / ".kage"
    _patch_home(monkeypatch, h)
    CliRunner().invoke(cli.app, ["init"])
    return h


# -- B6: the 26-symbol `_cli.X` union engine.py/mcp_server.py/serve.py import --
# Frozen here (B7.3 step 3) so drift is visible in code review. Any future
# split step that moves one of these must update this list in the same commit.
CLI_X_SYMBOLS = [
    "CloudError", "DEFAULT_PROVIDERS", "KAGE_HOME", "OllamaUnavailable",
    "_CHAT_SYSTEM_PROMPT", "_answer", "_call_arm", "_call_cloud",
    "_condense_query", "_config", "_connect", "_detect_arms",
    "_disclosure_gate", "_gate_conversation", "_ollama_chat_payload",
    "_post_json", "_read_body", "_read_section", "_resolve_chat_destination",
    "_resolve_context", "_save", "_search", "_session_append",
    "_session_load", "_session_turns", "_write_audit",
]

# scout.py's narrower direct import: `from kage.cli import _search, _disclosure_gate`
SCOUT_IMPORTS = ["_search", "_disclosure_gate"]

# webapi.py's narrower direct import (Cycle 36)
WEBAPI_IMPORTS = [
    "_connect", "_reindex_run", "KAGE_HOME", "MEMORY_DIR", "INDEX_DIR",
    "DB_PATH", "CONFIG_PATH",
]


def test_cli_x_symbol_union_present():
    assert len(CLI_X_SYMBOLS) == 26
    missing = [s for s in CLI_X_SYMBOLS if not hasattr(cli, s)]
    assert missing == [], f"B6 union symbols missing from cli: {missing}"


def test_scout_import_surface_present():
    missing = [s for s in SCOUT_IMPORTS if not hasattr(cli, s)]
    assert missing == [], f"scout.py's direct cli imports missing: {missing}"


def test_webapi_import_surface_present():
    missing = [s for s in WEBAPI_IMPORTS if not hasattr(cli, s)]
    assert missing == [], f"webapi.py's direct cli imports missing: {missing}"


def test_embed_patch_reaches_search(monkeypatch, tmp_path):
    """cli._search calls cli._embed(query) internally via a nested closure
    (run_vec, cli.py). Patching cli._embed must be observed by cli._search --
    proving the patch point is live. If cli._search ever moves to another
    module (Step 6 in the pitch), this test starts failing the moment the
    move happens without also migrating the patch target, which is exactly
    the silent-break class cold-review BLOCKER 2 was written to catch.
    """
    _mp_home(monkeypatch, tmp_path)

    seed_calls: list[str] = []

    def seed_embed(text):
        seed_calls.append(text)
        return [1.0, 0.0]

    monkeypatch.setattr(cli, "_embed", seed_embed)
    fake_coll = _FakeChromaCollection()
    monkeypatch.setattr(cli, "_get_chroma", lambda: fake_coll)

    cli._save("a note about the guarded vector path", "guardproj")
    assert seed_calls, "setup failed: cli._save never called the patched cli._embed"

    search_calls: list[str] = []

    def search_embed(text):
        search_calls.append(text)
        return [1.0, 0.0]

    monkeypatch.setattr(cli, "_embed", search_embed)

    cli._search("guarded vector query", "guardproj", 5)

    assert search_calls == ["guarded vector query"], (
        "cli._search did not call the patched cli._embed -- the monkeypatch "
        "point cli._embed no longer reaches cli._search's vector-search path"
    )


def test_allowed_note_ids_patch_reaches_search_vec(monkeypatch, tmp_path):
    """cli._search_vec calls cli._allowed_note_ids(identity, project) directly
    at module scope. Patching cli._allowed_note_ids to an empty set must
    short-circuit cli._search_vec to []; patching it to include a seeded
    note's id must let that note come back -- two different fake return
    values must produce two different real outcomes, proving the patch is
    genuinely observed rather than merely present as an attribute.
    """
    _mp_home(monkeypatch, tmp_path)

    monkeypatch.setattr(cli, "_embed", lambda text: [1.0, 0.0])
    fake_coll = _FakeChromaCollection()
    monkeypatch.setattr(cli, "_get_chroma", lambda: fake_coll)
    mem_id = cli._save("a note reachable only via the guarded allow-set", "guardproj")

    monkeypatch.setattr(cli, "_allowed_note_ids", lambda identity, project: set())
    blocked = cli._search_vec([1.0, 0.0], "guardproj", 5)
    assert blocked == [], (
        "cli._search_vec returned results even though cli._allowed_note_ids "
        "was patched to deny everything -- the patch point is dead"
    )

    monkeypatch.setattr(cli, "_allowed_note_ids", lambda identity, project: {mem_id})
    allowed = cli._search_vec([1.0, 0.0], "guardproj", 5)
    assert any(row[0] == mem_id for row in allowed), (
        "cli._search_vec did not return the seeded note even though "
        "cli._allowed_note_ids was patched to allow it -- the patch point "
        "did not reach cli._search_vec"
    )

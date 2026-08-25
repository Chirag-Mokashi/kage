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

from kage import cli, identity, index, notes, retrieval, runtime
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
# _connect retired from cli.py entirely by Cycle 38 Phase 1 Step 2 -- every
# caller (cli.py's own internals, webapi.py, mcp_server.py) now calls
# runtime.store.connect() / _runtime.store.connect() directly, so it is no
# longer part of the preserved external surface. 26 -> 25.
# _config retired from cli.py entirely by Cycle 38 Phase 1 Step 3 -- every
# caller (cli.py's own internals, mcp_server.py) now reads
# runtime.config.data / _runtime.config.data directly. 25 -> 24.
# _post_json retired from cli.py entirely by Cycle 38 Phase 1 Step 4 -- every
# caller (cli.py's own internals, mcp_server.py) now calls
# _http._post_json() directly (webapi.py already did). 24 -> 23.
# _read_body/_read_section retired from cli.py entirely by Cycle 38 Phase 1
# Step 5 -- every caller (cli.py's own internals, engine.py, mcp_server.py)
# now calls _notes._read_body()/_notes._read_section() directly (privacy.py
# and retrieval.py already did). 23 -> 21. _new_id also retired this step
# (cli.py's own internals now call _session._new_id() directly) but was never
# part of this preserved external surface -- no count change from it.
# _search retired from cli.py entirely by Cycle 38 Phase 1 Step 6e (the last
# of the _search cluster sub-steps, 6a-6e) -- every caller (cli.py's own
# internals, engine.py, mcp_server.py, and scout.py's import-time binding,
# now `from kage.retrieval import _search`) calls retrieval._search()
# directly. 21 -> 20.
# _CHAT_SYSTEM_PROMPT/_answer/_ollama_chat_payload retired from cli.py entirely
# by Cycle 38 Phase 1 Step 7 -- _answer/_ollama_chat_payload/_LOCAL_SYSTEM_PROMPT/
# _CHAT_SYSTEM_PROMPT moved to a new kage.answer module; _call_cloud/
# _call_cloud_chat moved to kage.cloud (which already held CloudClient). Every
# caller (cli.py's own internals, engine.py, mcp_server.py) now reads these
# from answer.py/cloud.py directly. 20 -> 16.
# _triage_simple moved to kage.router by Cycle 38 Phase 1 Step 8, joining its
# already-router-resident siblings _classify/_candidates/_local_eligible --
# cli.py still binds all four via `from kage.router import ...` (unchanged
# since Cycle 18/30.1), so cli._triage_simple stays a real, live attribute and
# was never part of this preserved-external-surface list to begin with (zero
# external readers: only cli.py's own 2 internal call sites + a probes
# script). No count change.
# _save retired from cli.py entirely by Cycle 38 Phase 1 Step 11 (the last
# real-logic move of Phase 1) -- its one real external reader, mcp_server.py,
# already imported `notes` directly (`from kage import notes as _notes`) for
# unrelated reasons, so its `_cli._save(...)` call site was simply repointed
# to `_notes._save(...)` in the same commit. Deliberately no new tracked list
# here (unlike SCOUT_RETRIEVAL_IMPORTS/WEBAPI_INDEX_IMPORTS above): those
# exist because scout.py/webapi.py have narrow, single-purpose import
# subsets worth isolating; mcp_server.py is one of the three broad importers
# CLI_X_SYMBOLS already exists to cover and already imports 7 modules
# broadly, so one relocated symbol doesn't warrant its own list. Coverage
# for this reach-back is effectiveness-tested anyway by
# test_mcp_remember_write_gate_on, which calls mcp_server.kage_remember for
# real and would surface an AttributeError if notes._save broke. cli.py's
# own 3 internal call sites now read
# `_notes._save(...)` too. 16 -> 15.
CLI_X_SYMBOLS = [
    "CloudError", "DEFAULT_PROVIDERS", "KAGE_HOME", "OllamaUnavailable",
    "_call_arm",
    "_condense_query", "_detect_arms",
    "_disclosure_gate", "_gate_conversation",
    "_resolve_chat_destination",
    "_resolve_context", "_session_append",
    "_session_load", "_session_turns", "_write_audit",
]

# scout.py's narrower direct import: `from kage.cli import _disclosure_gate`
# _search dropped from this list, Step 6e -- scout.py now imports it as
# `from kage.retrieval import _search` instead (its import-time binding
# updated in the same commit that retired _search from cli.py).
SCOUT_IMPORTS = ["_disclosure_gate"]

# scout.py's narrower direct import from retrieval.py, new as of Step 6e:
# `from kage.retrieval import _search`
SCOUT_RETRIEVAL_IMPORTS = ["_search"]

# WEBAPI_IMPORTS (KAGE_HOME/MEMORY_DIR/INDEX_DIR/DB_PATH/CONFIG_PATH) retired
# by Cycle 38 Phase 2a's final commit -- webapi.py imports NOTHING from
# kage.cli any more (confirmed via `grep -n "from kage.cli import" src/kage/webapi.py`,
# zero hits). It never did import these five path constants directly either;
# the list only ever asserted `hasattr(cli, s)` against cli's own PEP 562
# `__getattr__` shim, which passes regardless of whether webapi.py uses
# them -- a guard protecting nothing, not a real webapi.py import surface.
# See WEBAPI_INDEX_IMPORTS below for webapi.py's one real direct import
# (from kage.index, since Step 10).

# webapi.py's narrower direct import from the new index.py, new as of Step 10:
# `from kage.index import _reindex_run`
WEBAPI_INDEX_IMPORTS = ["_reindex_run"]


def test_cli_x_symbol_union_present():
    assert len(CLI_X_SYMBOLS) == 15
    missing = [s for s in CLI_X_SYMBOLS if not hasattr(cli, s)]
    assert missing == [], f"B6 union symbols missing from cli: {missing}"


def test_scout_import_surface_present():
    missing = [s for s in SCOUT_IMPORTS if not hasattr(cli, s)]
    assert missing == [], f"scout.py's direct cli imports missing: {missing}"


def test_scout_retrieval_import_surface_present():
    missing = [s for s in SCOUT_RETRIEVAL_IMPORTS if not hasattr(retrieval, s)]
    assert missing == [], f"scout.py's direct retrieval imports missing: {missing}"


def test_webapi_index_import_surface_present():
    missing = [s for s in WEBAPI_INDEX_IMPORTS if not hasattr(index, s)]
    assert missing == [], f"webapi.py's direct index imports missing: {missing}"


def test_embed_patch_reaches_search(monkeypatch, tmp_path):
    """retrieval._search (moved from cli.py, Cycle 38 Phase 1 Step 6e) calls
    cli._embed(query) internally via a nested closure (run_vec, retrieval.py) --
    cli._embed itself did NOT move (3 other internal callers, 93 test-patch
    sites of its own, the same reasoning as cli._get_chroma in Step 6d), so
    retrieval._search reaches it via a lazy `from kage import cli` import at
    call time. Patching cli._embed must be observed by retrieval._search --
    proving that lazy call-back point is live, not merely present. This test's
    own docstring predicted this exact move ("If cli._search ever moves to
    another module (Step 6 in the pitch), this test starts failing the moment
    the move happens without also migrating the patch target") -- it did move,
    and updating cli._search(...) below to retrieval._search(...) is that
    migration, while the cli._embed/cli._get_chroma patches deliberately stay
    on cli since neither of those moved.
    """
    _mp_home(monkeypatch, tmp_path)

    seed_calls: list[str] = []

    def seed_embed(text):
        seed_calls.append(text)
        return [1.0, 0.0]

    monkeypatch.setattr(cli, "_embed", seed_embed)
    fake_coll = _FakeChromaCollection()
    monkeypatch.setattr(cli, "_get_chroma", lambda: fake_coll)

    notes._save("a note about the guarded vector path", "guardproj")
    assert seed_calls, "setup failed: notes._save never called the patched cli._embed"

    search_calls: list[str] = []

    def search_embed(text):
        search_calls.append(text)
        return [1.0, 0.0]

    monkeypatch.setattr(cli, "_embed", search_embed)

    retrieval._search("guarded vector query", "guardproj", 5)

    assert search_calls == ["guarded vector query"], (
        "retrieval._search did not call the patched cli._embed -- the monkeypatch "
        "point cli._embed no longer reaches retrieval._search's vector-search path"
    )


def test_allowed_note_ids_patch_reaches_search_vec(monkeypatch, tmp_path):
    """retrieval._search_vec (moved from cli.py, Cycle 38 Phase 1 Step 6d) calls
    identity.allowed_note_ids(identity, project) directly (identity.py is
    imported at retrieval.py's module level, Step 6b/6c). Patching
    identity.allowed_note_ids to an empty set must short-circuit
    retrieval._search_vec to []; patching it to include a seeded note's id must
    let that note come back -- two different fake return values must produce
    two different real outcomes, proving the patch is genuinely observed
    rather than merely present as an attribute. cli._get_chroma stays patched
    on `cli` itself (it wasn't moved -- retrieval._search_vec reaches it via a
    lazy `from kage import cli` import at call time, the same module object
    `cli` here refers to), proving that lazy-import call-back path is also
    genuinely live, not merely present.
    """
    _mp_home(monkeypatch, tmp_path)

    monkeypatch.setattr(cli, "_embed", lambda text: [1.0, 0.0])
    fake_coll = _FakeChromaCollection()
    monkeypatch.setattr(cli, "_get_chroma", lambda: fake_coll)
    mem_id = notes._save("a note reachable only via the guarded allow-set", "guardproj")

    monkeypatch.setattr(identity, "allowed_note_ids", lambda identity, project: set())
    blocked = retrieval._search_vec([1.0, 0.0], "guardproj", 5)
    assert blocked == [], (
        "retrieval._search_vec returned results even though identity.allowed_note_ids "
        "was patched to deny everything -- the patch point is dead"
    )

    monkeypatch.setattr(identity, "allowed_note_ids", lambda identity, project: {mem_id})
    allowed = retrieval._search_vec([1.0, 0.0], "guardproj", 5)
    assert any(row[0] == mem_id for row in allowed), (
        "retrieval._search_vec did not return the seeded note even though "
        "identity.allowed_note_ids was patched to allow it -- the patch point "
        "did not reach retrieval._search_vec"
    )


def test_path_attrs_getattr_shim_tracks_runtime_config(monkeypatch, tmp_path):
    """cli.KAGE_HOME/etc are no longer static module attributes -- they resolve
    live from runtime.config via a PEP 562 module __getattr__ (Cycle 38 Phase 1
    Step 1). Confirms the shim tracks runtime.config live across TWO separate
    swaps in the same test (not a one-time snapshot), and that a direct
    monkeypatch.setattr(cli, "KAGE_HOME", ...) still shadows it afterward.

    Starts with an explicit monkeypatch.delattr(cli, name, raising=False) for
    every name: a real, confirmed pytest quirk means any EARLIER test in this
    session that did monkeypatch.setattr(cli, "KAGE_HOME", val) leaves a
    permanent, stale cli.__dict__["KAGE_HOME"] entry behind after teardown --
    pytest's own revert restores the attribute to a snapshotted VALUE, not a
    delattr back to "no attribute, fall through to __getattr__", because
    hasattr(cli, "KAGE_HOME") is True (via __getattr__) even before anything
    ever patches it, so monkeypatch believes the attribute already existed.
    Confirmed with a standalone repro against _pytest.monkeypatch.MonkeyPatch
    directly. Zero production impact -- nothing in real kage usage ever
    monkeypatches itself -- but it means this specific test must clear any
    inherited poisoning before it can observe live __getattr__ behavior.
    """
    for name in ("KAGE_HOME", "MEMORY_DIR", "INDEX_DIR", "DB_PATH", "CONFIG_PATH", "CHROMA_DIR"):
        monkeypatch.delattr(cli, name, raising=False)

    home_a = tmp_path / "a"
    monkeypatch.setattr(runtime, "config", Config(home_a))
    assert cli.KAGE_HOME == home_a
    assert cli.MEMORY_DIR == home_a / "memory"
    assert cli.CHROMA_DIR == home_a / "chroma"

    home_b = tmp_path / "b"
    monkeypatch.setattr(runtime, "config", Config(home_b))
    assert cli.KAGE_HOME == home_b   # tracks the SECOND swap too, not a one-time snapshot

    override = tmp_path / "explicit-override"
    monkeypatch.setattr(cli, "KAGE_HOME", override)
    assert cli.KAGE_HOME == override
    assert cli.KAGE_HOME != runtime.config.home

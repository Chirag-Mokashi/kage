from __future__ import annotations

import json
import sqlite3

from kage import arms as _arms
from kage import cloud as _cloud
from kage.config import Config
from kage.store import Store


def test_config_paths(tmp_path):
    cfg = Config(tmp_path)
    assert cfg.db_path == tmp_path / "indexes" / "kage.db"
    assert cfg.chroma_dir == tmp_path / "chroma"


def test_config_data_missing_returns_empty(tmp_path):
    cfg = Config(tmp_path)
    assert cfg.data == {}


def test_config_data_rereads_disk(tmp_path):
    cfg = Config(tmp_path)
    (tmp_path / "config.json").write_text(json.dumps({"k": 1}))
    assert cfg.data["k"] == 1
    (tmp_path / "config.json").write_text(json.dumps({"k": 2}))
    assert cfg.data["k"] == 2


def test_store_connect_wal(tmp_path):
    db_path = tmp_path / "test.db"
    store = Store(db_path)
    conn = store.connect()
    mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    conn.close()
    assert mode == "wal"


def test_store_init_schema_creates_tables(tmp_path):
    db_path = tmp_path / "test.db"
    Store(db_path).init_schema()
    conn = sqlite3.connect(str(db_path))
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert {"memories", "chunks", "memory_projects", "memory_identities", "sessions", "session_turns"}.issubset(tables)


def test_store_init_schema_idempotent(tmp_path):
    db_path = tmp_path / "test.db"
    store = Store(db_path)
    store.init_schema()
    store.init_schema()  # must not raise


def test_store_allowed_note_ids_wall(tmp_path):
    db_path = tmp_path / "test.db"
    store = Store(db_path)
    store.init_schema()

    conn = sqlite3.connect(str(db_path))
    # m1: scoped, personal, project=kage
    # m2: baseline, personal+neu, no project (visible to both identities across any project)
    # m3: scoped, neu, project=quantum
    # m4: pending, personal — must never be returned
    conn.executemany(
        "INSERT INTO memories (id, content_path, created_at, state) VALUES (?,?,?,?)",
        [("m1","m1.md","now","scoped"), ("m2","m2.md","now","baseline"),
         ("m3","m3.md","now","scoped"), ("m4","m4.md","now","pending")],
    )
    conn.executemany(
        "INSERT INTO memory_identities (mem_id, identity) VALUES (?,?)",
        [("m1","personal"), ("m2","personal"), ("m2","neu"), ("m3","neu"), ("m4","personal")],
    )
    conn.executemany(
        "INSERT INTO memory_projects (mem_id, project) VALUES (?,?)",
        [("m1","kage"), ("m3","quantum")],
    )
    conn.commit()
    conn.close()

    assert store.allowed_note_ids("personal", "kage") == {"m1", "m2"}
    assert store.allowed_note_ids("personal", None) == {"m1", "m2"}
    assert "m3" not in store.allowed_note_ids("personal", None)   # wrong identity
    assert "m4" not in store.allowed_note_ids("personal", None)   # pending never returned
    assert "m2" in store.allowed_note_ids("neu", "quantum")       # baseline visible cross-project


# ── Slice 5: ProviderRegistry ────────────────────────────────────────────────

def test_builtin_provider_types_registered():
    for ptype in ("claude", "openai", "openai-compat", "gemini"):
        assert ptype in _cloud._PROVIDER_REGISTRY


def test_register_provider_type_custom(monkeypatch):
    calls = []
    def fake_dispatch(_pcfg, key, _system, _messages):
        calls.append(key)
        return "custom-response"
    monkeypatch.setenv("KAGE_TEST_KEY", "my-key")
    _cloud.register_provider_type("custom-type-test", fake_dispatch)
    try:
        result = _cloud.CloudClient().complete(
            "custom-provider-test",
            "sys",
            [{"role": "user", "content": "q"}],
            {"providers": {"custom-provider-test": {"type": "custom-type-test", "api_key_env": "KAGE_TEST_KEY"}}},
        )
        assert result == "custom-response"
        assert calls[0] == "my-key"
    finally:
        del _cloud._PROVIDER_REGISTRY["custom-type-test"]


# ── Slice 5: ArmRegistry ─────────────────────────────────────────────────────

def test_builtin_arms_registered_keywords():
    assert "calendar" in _arms.ARM_KEYWORDS
    assert "gmail" in _arms.ARM_KEYWORDS
    assert "calendar" in _arms.ARM_KEYWORDS["calendar"]
    assert "email" in _arms.ARM_KEYWORDS["gmail"]


def test_builtin_transport_handlers_registered():
    for transport in ("shell", "stdio", "sse"):
        assert transport in _arms._TRANSPORT_HANDLERS


def test_browser_keywords_tightened_no_bare_terms():
    # 2026-07-11: bare 'search'/'web'/'news'/'article'/'browse' false-fired a ~100s
    # web crawl on generation & local-memory queries. They must stay gone; explicit
    # web intent must still trigger. Cycle 33: search phrases moved to `websearch`.
    kws = _arms.ARM_KEYWORDS["browser"] + _arms.ARM_KEYWORDS["websearch"]
    for bare in ("search", "web", "news", "article", "browse"):
        assert bare not in kws
    assert "browser" in _arms.ARM_KEYWORDS["browser"]
    assert "search the web" in _arms.ARM_KEYWORDS["websearch"]


def test_browser_and_websearch_do_not_fire_on_non_web_queries():
    kws = _arms.ARM_KEYWORDS["browser"] + _arms.ARM_KEYWORDS["websearch"]
    for q in ["write a short article about friendship",
              "search your memory for my notes",
              "summarize this news article i pasted",
              "help me browse laptop options"]:
        assert not any(k in q.lower() for k in kws), q


def test_browser_fires_on_url_fetch_queries():
    kws = _arms.ARM_KEYWORDS["browser"]
    assert any(k in "use browser arm to get top animes".lower() for k in kws)


def test_websearch_fires_on_explicit_web_queries():
    kws = _arms.ARM_KEYWORDS["websearch"]
    for q in ["search the web for nasa news", "look up online the weather"]:
        assert any(k in q.lower() for k in kws), q


def test_websearch_does_not_fire_on_google_product_mentions():
    # cold review (Cycle 33): bare 'google ' over-triggered on any mention of a
    # Google product, not just search requests.
    kws = _arms.ARM_KEYWORDS['websearch']
    for q in ["what is my google calendar password", "set up google drive sync"]:
        assert not any(kw in q.lower() for kw in kws), q


def test_blocked_page_detected_and_clean_page_passes():
    # A Brave 429 / CAPTCHA snapshot must be flagged so the arm returns a failure
    # marker instead of a page the model can fabricate "results" from (live-test 2026-07-11).
    blocked = "### Page\n- Page URL: https://search.brave.com/\n- HTTP status: 429\n- links..."
    captcha = "Please verify you are human. Complete the CAPTCHA to continue."
    clean   = "### Page\n- HTTP status: 200\n- Results: 1. Foo 2. Bar 3. Baz"
    assert _arms._is_blocked_page(blocked)
    assert _arms._is_blocked_page(captcha)
    assert not _arms._is_blocked_page(clean)
    assert not _arms._is_blocked_page(None)


def test_is_blocked_page_200_status_overrides_phrase_match():
    # cold review (Cycle 33): an explicit success status is authoritative -- a real
    # 200 page whose content merely discusses "too many requests" must not be
    # misclassified as blocked.
    clean_but_mentions_phrase = "### Page\n- HTTP status: 200\n- Title: Why You're Seeing Too Many Requests Errors\n"
    assert not _arms._is_blocked_page(clean_but_mentions_phrase)


def test_register_arm_adds_keywords():
    async def _stub(_n, _c, _q, _i, _t): return None
    _arms.register_arm("test-arm-kw", ["zyx-unique-kw"], "test-transport-kw", _stub)
    try:
        assert _arms.ARM_KEYWORDS["test-arm-kw"] == ["zyx-unique-kw"]
        assert _arms._TRANSPORT_HANDLERS["test-transport-kw"] is _stub
    finally:
        del _arms.ARM_KEYWORDS["test-arm-kw"]
        del _arms._TRANSPORT_HANDLERS["test-transport-kw"]


def test_websearch_transport_and_arm_registered():
    assert "http" in _arms._TRANSPORT_HANDLERS
    assert "websearch" in _arms.ARM_KEYWORDS


def test_detect_arms_url_selects_browser_not_websearch(monkeypatch, tmp_path):
    from kage import runtime
    from kage.config import Config
    monkeypatch.setattr(runtime, 'config', Config(tmp_path))
    (tmp_path / "config.json").write_text(json.dumps({'arms': {
        'browser': {'transport': 'browser', 'enabled': True, 'identity': 'personal'},
        'websearch': {'transport': 'http', 'enabled': True, 'identity': 'personal'},
    }}))
    assert _arms._detect_arms('search the web about https://example.com', 'personal') == ['browser']
    assert _arms._detect_arms('search the web for nasa news', 'personal') == ['websearch']
    assert _arms._detect_arms('check out https://example.com please', 'personal') == ['browser']


def test_register_arm_custom_transport():
    calls = []
    async def fake_handler(arm_name, _arm_cfg, _question, _identity, _timeout):
        calls.append(arm_name)
        return "fake"
    _arms.register_arm("test-arm2", ["zyx2"], "test-transport", fake_handler)
    assert _arms.ARM_KEYWORDS["test-arm2"] == ["zyx2"]
    assert _arms._TRANSPORT_HANDLERS["test-transport"] is fake_handler
    del _arms.ARM_KEYWORDS["test-arm2"]
    del _arms._TRANSPORT_HANDLERS["test-transport"]


def test_complete_refuses_a_key_that_cannot_be_a_header(monkeypatch):
    # the raw key used to reach an uncaught ValueError, which serve.py then wrote to audit.jsonl and returned in the 502 body
    calls = []
    def fake_dispatch(_pcfg, key, _system, _messages):
        calls.append(key)
        return "ok"
    monkeypatch.setenv("KAGE_TEST_KEY", "sk-FAKE-PLACEHOLDER" + chr(10) + " X-Injected: yes")
    _cloud.register_provider_type("guard-type-test", fake_dispatch)
    try:
        err = None
        try:
            _cloud.CloudClient().complete("guard-provider-test", "sys", [{"role": "user", "content": "q"}], {"providers": {"guard-provider-test": {"type": "guard-type-test", "api_key_env": "KAGE_TEST_KEY"}}})
        except _cloud.CloudError as exc:
            err = str(exc)
        assert err is not None
        assert "not a usable header value" in err
        assert "sk-FAKE-PLACEHOLDER" not in err
        assert calls == []
    finally:
        del _cloud._PROVIDER_REGISTRY["guard-type-test"]


def test_complete_still_accepts_an_ordinary_key(monkeypatch):
    # the guard must not reject a normal credential
    calls = []
    def fake_dispatch(_pcfg, key, _system, _messages):
        calls.append(key)
        return "ok"
    monkeypatch.setenv("KAGE_TEST_KEY", "sk-or-v1-ORDINARY-KEY")
    _cloud.register_provider_type("ok-type-test", fake_dispatch)
    try:
        result = _cloud.CloudClient().complete("ok-provider-test", "sys", [{"role": "user", "content": "q"}], {"providers": {"ok-provider-test": {"type": "ok-type-test", "api_key_env": "KAGE_TEST_KEY"}}})
        assert result == "ok"
        assert calls == ["sk-or-v1-ORDINARY-KEY"]
    finally:
        del _cloud._PROVIDER_REGISTRY["ok-type-test"]


def test_complete_still_works_for_a_provider_with_no_key():
    # a provider with no api_key_env legitimately sends no credential, and the guard must not break it
    calls = []
    def fake_dispatch(_pcfg, key, _system, _messages):
        calls.append(key)
        return "ok"
    _cloud.register_provider_type("nokey-type-test", fake_dispatch)
    try:
        result = _cloud.CloudClient().complete("nokey-provider-test", "sys", [{"role": "user", "content": "q"}], {"providers": {"nokey-provider-test": {"type": "nokey-type-test"}}})
        assert result == "ok"
        assert calls == [""]
    finally:
        del _cloud._PROVIDER_REGISTRY["nokey-type-test"]

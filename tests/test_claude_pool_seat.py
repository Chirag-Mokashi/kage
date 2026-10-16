"""These tests cover the seat-identity and quota-parsing helpers in scripts/claude-pool.
The file is loaded by path because its name has no .py extension.
Every test must be pure, with no network, no subprocess and no keychain."""
import importlib.machinery
import importlib.util
import json
from pathlib import Path

import pytest

CP_PATH = Path(__file__).resolve().parent.parent / "scripts" / "claude-pool"


def _load(home: Path):
    """The module is re-executed per test so no state leaks between tests.
    HOME is redirected because the real one holds live credentials and this suite must never read them."""
    loader = importlib.machinery.SourceFileLoader("claude_pool_under_test", str(CP_PATH))
    spec = importlib.util.spec_from_file_location("claude_pool_under_test", CP_PATH, loader=loader)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.HOME = home
    mod.STATE = home / ".kage" / "state"
    mod.CACHE = mod.STATE / "pool-cache.json"
    return mod


@pytest.fixture
def cp(tmp_path):
    """A freshly loaded module whose HOME is an empty temporary directory."""
    return _load(tmp_path)


def _write_seats(home: Path, body: str):
    (home / ".kage" / "accounts").mkdir(parents=True, exist_ok=True)
    (home / ".kage" / "accounts" / "seats.json").write_text(body)


def test_seat_map_reads_a_valid_ledger(cp, tmp_path):
    _write_seats(tmp_path, '{"seats": {"pro": {"accountUuid": "uuid-pro"}, "uni": {"accountUuid": "uuid-uni"}}}')
    assert cp._seat_map() == {"uuid-pro": "pro", "uuid-uni": "uni"}


def test_seat_map_missing_file_is_empty(cp):
    assert cp._seat_map() == {}


def test_seat_map_unparseable_is_empty(cp, tmp_path):
    _write_seats(tmp_path, "not json at all")
    assert cp._seat_map() == {}


@pytest.mark.parametrize("body", ["[]", "null", "\"hello\"", "123", "true"])
def test_seat_map_non_dict_top_level_is_empty(cp, tmp_path, body):
    _write_seats(tmp_path, body)
    assert cp._seat_map() == {}


@pytest.mark.parametrize("body", ["{\"seats\": [1, 2]}", "{\"seats\": \"x\"}"])
def test_seat_map_bad_seats_value_is_empty(cp, tmp_path, body):
    _write_seats(tmp_path, body)
    assert cp._seat_map() == {}


def test_seat_map_skips_unusable_entries(cp, tmp_path):
    _write_seats(tmp_path, '{"seats": {"a": "x", "b": {"accountUuid": null}, "c": {"accountUuid": ""}, "good": {"accountUuid": "uuid-good"}}}')
    assert cp._seat_map() == {"uuid-good": "good"}


def _write_account(home: Path, body: str):
    (home / ".claude.json").write_text(body)


def test_account_from_disk_reads_all_fields(cp, tmp_path):
    _write_account(tmp_path, '{"oauthAccount": {"accountUuid": "u1", "emailAddress": "e@x", "organizationName": "Org", "organizationType": "t", "organizationRole": "r"}}')
    assert cp._account_from_disk(None) == {"uuid": "u1", "email": "e@x", "org": "Org", "plan": "t", "role": "r"}


def test_account_from_disk_missing_file_is_empty(cp):
    assert cp._account_from_disk(None) == {}


def test_account_from_disk_unparseable_is_empty(cp, tmp_path):
    _write_account(tmp_path, 'not json')
    assert cp._account_from_disk(None) == {}


@pytest.mark.parametrize("body", ["[]", "null", '"x"', "123", "true"])
def test_account_from_disk_non_dict_top_level_is_empty(cp, tmp_path, body):
    _write_account(tmp_path, body)
    assert cp._account_from_disk(None) == {}


def test_account_from_disk_non_dict_oauth_account_is_empty(cp, tmp_path):
    _write_account(tmp_path, '{"oauthAccount": 5}')
    assert cp._account_from_disk(None) == {}


def test_account_from_disk_absent_oauth_account_gives_defaults(cp, tmp_path):
    _write_account(tmp_path, '{"other": 1}')
    assert cp._account_from_disk(None) == {"uuid": None, "email": "?", "org": "?", "plan": "?", "role": "?"}


def test_account_from_disk_honours_an_explicit_config_dir(cp, tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    _write_account(other, '{"oauthAccount": {"accountUuid": "u2"}}')
    assert cp._account_from_disk(str(other))["uuid"] == "u2"


def test_current_seat_resolves_a_known_uuid(cp, tmp_path, monkeypatch):
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    _write_seats(tmp_path, '{"seats": {"pro": {"accountUuid": "u1"}}}')
    _write_account(tmp_path, '{"oauthAccount": {"accountUuid": "u1"}}')
    assert cp.current_seat() == "pro"


def test_current_seat_unknown_uuid_is_unknown(cp, tmp_path, monkeypatch):
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    _write_seats(tmp_path, '{"seats": {"pro": {"accountUuid": "u1"}}}')
    _write_account(tmp_path, '{"oauthAccount": {"accountUuid": "nope"}}')
    assert cp.current_seat() == "unknown"


def test_current_seat_no_uuid_is_unknown(cp, tmp_path, monkeypatch):
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    _write_seats(tmp_path, '{"seats": {"pro": {"accountUuid": "u1"}}}')
    _write_account(tmp_path, '{"other": 1}')
    assert cp.current_seat() == "unknown"


def test_current_seat_without_a_ledger_is_unknown(cp, tmp_path, monkeypatch):
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    _write_account(tmp_path, '{"oauthAccount": {"accountUuid": "u1"}}')
    assert cp.current_seat() == "unknown"


def test_current_seat_follows_claude_config_dir(cp, tmp_path, monkeypatch):
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    _write_seats(tmp_path, '{"seats": {"uni": {"accountUuid": "u2"}}}')
    other = tmp_path / "other"
    other.mkdir()
    _write_account(other, '{"oauthAccount": {"accountUuid": "u2"}}')
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(other))
    assert cp.current_seat() == "uni"


def test_current_seat_non_string_uuid_is_unknown(cp, tmp_path, monkeypatch):
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    _write_seats(tmp_path, '{"seats": {"pro": {"accountUuid": "u1"}}}')
    _write_account(tmp_path, '{"oauthAccount": {"accountUuid": 5}}')
    assert cp.current_seat() == "unknown"


@pytest.mark.xfail(strict=True, reason="current_seat uses the uuid as a dict key without checking it is hashable; a list or dict accountUuid raises TypeError and tracebacks the SessionStart hook")
@pytest.mark.parametrize("body", ['{"oauthAccount": {"accountUuid": []}}', '{"oauthAccount": {"accountUuid": {}}}'])
def test_current_seat_unhashable_uuid_is_unknown(cp, tmp_path, monkeypatch, body):
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    _write_seats(tmp_path, '{"seats": {"pro": {"accountUuid": "u1"}}}')
    _write_account(tmp_path, body)
    assert cp.current_seat() == "unknown"


class _FakeResponse:
    def __init__(self, payload):
        self._data = json.dumps(payload).encode()

    def read(self, *args):
        return self._data


def _stub_usage(cp, monkeypatch, payload):
    monkeypatch.setattr(cp, "_token", lambda slot: "fake-token")
    monkeypatch.setattr(cp.urllib.request, "urlopen", lambda *a, **k: _FakeResponse(payload))


def _stub_http_error(cp, monkeypatch, code):
    monkeypatch.setattr(cp, "_token", lambda slot: "fake-token")

    def raise_error(*a, **k):
        raise cp.urllib.error.HTTPError(url="u", code=code, msg="m", hdrs=None, fp=None)

    monkeypatch.setattr(cp.urllib.request, "urlopen", raise_error)


def test_pct_reads_a_number(cp):
    assert cp._pct({"s": {"percent": 48}}, "s") == 48


def test_pct_coerces_a_numeric_string(cp):
    assert cp._pct({"s": {"percent": "47"}}, "s") == 47


def test_pct_none_is_zero(cp):
    assert cp._pct({"s": {"percent": None}}, "s") == 0


def test_pct_missing_kind_is_zero(cp):
    assert cp._pct({}, "s") == 0


def test_pct_non_dict_entry_is_zero(cp):
    assert cp._pct({"s": "x"}, "s") == 0


def test_pct_garbage_string_is_zero(cp):
    assert cp._pct({"s": {"percent": "zz"}}, "s") == 0


@pytest.mark.xfail(strict=True, reason="_pct subscripts v['percent'] after checking only the type, so a dict entry without a percent key raises KeyError")
def test_pct_missing_percent_key_is_zero(cp):
    assert cp._pct({"s": {"resets_at": None}}, "s") == 0


@pytest.mark.xfail(strict=True, reason="_pct catches only TypeError and ValueError; float() on a very large int raises OverflowError, which webapi._normalize_quota does catch")
def test_pct_huge_int_is_zero(cp):
    huge_int = int("9" * 400)
    assert cp._pct({"s": {"percent": huge_int}}, "s") == 0


@pytest.mark.xfail(strict=True, reason="a NaN percent returns NaN, and every comparison against it is False, so a seat with a NaN usage reading reads as available")
def test_pct_nan_is_zero(cp):
    assert cp._pct({"s": {"percent": float("nan")}}, "s") == 0


def test_exhausted_empty_is_false(cp):
    assert cp.exhausted({}) is False


def test_exhausted_error_is_true(cp):
    assert cp.exhausted({"error": "x"}) is True


def test_exhausted_session_at_100(cp):
    assert cp.exhausted({"session": {"percent": 100}}) is True


def test_exhausted_weekly_all_at_100(cp):
    assert cp.exhausted({"weekly_all": {"percent": 100}}) is True


def test_exhausted_weekly_scoped_at_100(cp):
    assert cp.exhausted({"weekly_scoped": {"percent": 100}}) is True


def test_exhausted_below_limit_is_false(cp):
    assert cp.exhausted({"session": {"percent": 99}, "weekly_all": {"percent": 99}}) is False


def test_quota_parses_limits(cp, monkeypatch):
    _stub_usage(cp, monkeypatch, {"limits": [{"kind": "weekly_all", "percent": 48, "resets_at": "T"}]})
    assert cp.quota("slot", None) == {"weekly_all": {"percent": 48, "resets_at": "T"}}


def test_quota_keeps_valid_entries_among_junk(cp, monkeypatch):
    _stub_usage(cp, monkeypatch, {"limits": ["junk", {"kind": "session", "percent": 5, "resets_at": None}]})
    assert cp.quota("slot", None) == {"session": {"percent": 5, "resets_at": None}}


@pytest.mark.parametrize("payload", [{"foo": 1}, {"limits": {"a": 1}}, {"limits": "x"}, {"limits": []}, {"limits": ["a", "b"]}, {"type": "error", "error": {"message": "nope"}}])
def test_quota_unusable_response_is_an_error(cp, monkeypatch, payload):
    _stub_usage(cp, monkeypatch, payload)
    result = cp.quota("slot", None)
    assert "error" in result
    assert cp.exhausted(result) is True


def test_quota_401_is_a_credential_error(cp, monkeypatch):
    _stub_http_error(cp, monkeypatch, 401)
    result = cp.quota("slot", None)
    assert "401" in result["error"]
    assert cp.exhausted(result) is True


def test_quota_other_http_error(cp, monkeypatch):
    _stub_http_error(cp, monkeypatch, 500)
    result = cp.quota("slot", None)
    assert result == {"error": "HTTP 500"}


def test_quota_no_token_is_an_error(cp, monkeypatch):
    monkeypatch.setattr(cp, "_token", lambda slot: None)
    result = cp.quota("slot", None)
    assert result == {"error": "no keychain entry"}
    assert cp.exhausted(result) is True

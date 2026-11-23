import json
import re
from pathlib import Path

import pytest

from kage import franky as F
from kage import serve, webapi

SERVE_SRC = Path(serve.__file__).read_text()
_STATE = ("token", "cfg", "allowed_hosts", "start_time")


def _state():
    return {k: getattr(serve._Handler, k) for k in _STATE}


def test_every_allowed_endpoint_is_a_real_route():
    """Each FRANKY_ENDPOINTS entry is an exact GET route in serve.py."""
    routes = set(re.findall(r'path == "(/kage/[^"]+)"', SERVE_SRC))
    assert set(F.FRANKY_ENDPOINTS) <= routes, set(F.FRANKY_ENDPOINTS) - routes


@pytest.mark.parametrize("ep", ["/kage/claude-quota", "/kage/gemini-quota", "/kage/today",
                                "/kage/doctor", "/kage/audit", "/kage/monitor/digest"])
def test_excluded_endpoints_stay_out(ep):
    """Endpoints that reach the keychain, the network, an arm or a check are never allowed."""
    assert ep not in F.FRANKY_ENDPOINTS
    with pytest.raises(ValueError):
        F.shape(ep)


def test_shape_carries_no_values():
    """Strings become a length, numbers a type; no value survives."""
    sh = F.shape_of({"name": "claude-opus-secret", "n": 41, "ok": True, "x": None})
    text = json.dumps(sh)
    assert "claude-opus-secret" not in text and "41" not in text
    assert sh["keys"]["name"] == {"type": "string", "len": 18}
    assert sh["keys"]["ok"] == {"type": "bool"}


def test_same_shaped_dict_hides_its_keys():
    """A dict of two or more same-shaped values collapses to `*`; a one-key dict does not."""
    sh = F.shape_of({"by_model": {"opus-x": {"r": 1}, "sonnet-y": {"r": 2}}})
    inner = sh["keys"]["by_model"]
    assert inner == {"type": "dict", "*": {"type": "dict", "keys": {"r": {"type": "number"}}}, "n": 2}
    assert "opus-x" not in json.dumps(sh)
    assert "solo" in json.dumps(F.shape_of({"solo": 1}))


def test_mixed_list_items_are_listed_once_each():
    """A list of differently shaped items keeps one shape per kind, without lengths."""
    sh = F.shape_of(["ab", "cde", 3])
    assert sh == {"type": "list", "len": 3, "items": [{"type": "string"}, {"type": "number"}]}


def test_shape_reads_the_real_route_and_restores_handler_state(monkeypatch):
    """shape() goes through serve._Handler, sees no planted value, and leaves the class as it was."""
    monkeypatch.setattr(webapi, "get_limits", lambda: [{"provider": "secret-provider", "calls": 3}])
    before = _state()
    sh, latency = F.shape("/kage/limits")
    assert _state() == before
    assert latency >= 0
    assert sh["items"]["keys"]["provider"] == {"type": "string"}
    assert "secret-provider" not in json.dumps(sh)


def test_handler_state_restored_when_the_route_fails(monkeypatch):
    """A route that raises still leaves serve._Handler's class state untouched."""
    def boom():
        raise RuntimeError("route broke")
    monkeypatch.setattr(webapi, "get_limits", boom)
    monkeypatch.setattr(serve._Handler, "_log_serve_failure", lambda *a, **k: None)
    before = _state()
    with pytest.raises(Exception):
        F.shape("/kage/limits")
    assert _state() == before


LIMITS = F.shape_of([{"provider": "a", "models": [{"m": "x", "week": 1}]},
                     {"provider": "b", "models": []}])
STATUS = F.shape_of({"identity": "personal", "project": None, "counts": {"a": 1, "b": 2}})
WARM = F.shape_of({"facts": []})


def _shaper(ep):
    return {"/kage/limits": LIMITS, "/kage/status": STATUS, "/kage/warm": WARM}[ep], 0.01


def _verdict(contract):
    ok, lines, _ = F.feasible(contract, shaper=_shaper)
    return ok, [v for v, _ in lines]


def test_feasible_on_a_valid_contract():
    """A contract whose fields all exist with the right types is POSSIBLE."""
    ok, verdicts = _verdict({"endpoint": "/kage/limits", "fields": [
        {"path": "[].provider", "type": "string"},
        {"path": "[].models.[].m", "type": "string"},
        {"path": "[].models.[].week", "type": "number"}]})
    assert ok and set(verdicts) == {"PASS"}


@pytest.mark.parametrize("contract", [
    {"endpoint": "/kage/doctor", "fields": [{"path": "x", "type": "string"}]},
    {"endpoint": "/kage/limits?all=1", "fields": [{"path": "[].provider", "type": "string"}]},
    {"endpoint": "/kage/limits", "fields": [{"path": "[].nope", "type": "string"}]},
    {"endpoint": "/kage/limits", "fields": [{"path": "[].provider", "type": "number"}]},
    {"endpoint": "/kage/limits", "fields": [{"path": "[].provider", "type": "text"}]},
    {"endpoint": "/kage/limits", "fields": []},
    {"endpoint": "/kage/status", "fields": [{"path": "project", "type": "string", "nullable": True}]},
    {"endpoint": "/kage/status", "fields": [{"path": "project", "type": "string", "may_be_empty": True}]},
    {"endpoint": "/kage/warm", "fields": [{"path": "facts.[].text", "type": "string"}]},
], ids=["outside list", "query", "missing field", "type mismatch", "unknown type", "no fields",
        "null not may_be_empty", "null not nullable", "empty list"])
def test_feasible_refuses(contract):
    """Each failing claim makes the contract NOT POSSIBLE, with a FAIL line."""
    ok, verdicts = _verdict(contract)
    assert not ok and "FAIL" in verdicts


@pytest.mark.parametrize("ep", ["/kage/doctor", "/kage/limits?all=1", "/kage/today", ""])
def test_disallowed_endpoint_is_never_read(ep):
    """feasible() refuses before calling the shaper, even one that would answer anything."""
    calls = []
    def anything(e):
        calls.append(e)
        return LIMITS, 0.01
    ok, lines, _ = F.feasible({"endpoint": ep, "fields": [{"path": "[].provider", "type": "string"}]},
                              shaper=anything)
    assert not ok and calls == [] and lines[0][0] == "FAIL"


def test_unknown_field_type_is_named():
    """A type outside FIELD_TYPES fails with a line that says so, not a vaguer mismatch."""
    ok, lines, _ = F.feasible({"endpoint": "/kage/limits",
                               "fields": [{"path": "[].provider", "type": "text"}]}, shaper=_shaper)
    assert not ok and "is not one of" in lines[-1][1]


def test_feasible_allows_declared_emptiness():
    """A field marked may_be_empty passes on an empty list, and nullable+may_be_empty on null."""
    assert _verdict({"endpoint": "/kage/warm",
                     "fields": [{"path": "facts.[].text", "type": "string", "may_be_empty": True}]})[0]
    assert _verdict({"endpoint": "/kage/status", "fields": [
        {"path": "project", "type": "string", "nullable": True, "may_be_empty": True}]})[0]


def test_collapsed_dict_matches_any_key():
    """A path segment matches a collapsed `*` dict whatever its name."""
    assert _verdict({"endpoint": "/kage/status",
                     "fields": [{"path": "counts.anything", "type": "number"}]})[0]


def test_feasible_reports_an_endpoint_that_does_not_answer():
    """A shaper that raises is one FAIL line, not a crash."""
    def dead(ep):
        raise TimeoutError("slow")
    ok, lines, latency = F.feasible({"endpoint": "/kage/limits",
                                     "fields": [{"path": "x", "type": "string"}]}, shaper=dead)
    assert not ok and latency is None and "TimeoutError" in lines[-1][1]


def test_estimate_matches_the_pitch_example():
    """12 variants at the pitch's starting numbers comes to about an hour, as §2.1 says."""
    assert F.estimate(12).startswith("12 variants ≈ 59–74 min")


def test_fixture_masks_each_leaf_string():
    """PII in any leaf string is replaced; numbers and keys are kept."""
    body = {"rows": [{"note": "mail school@example.com or call 617-555-0134", "n": 3}]}
    fx = F.fixture("/kage/limits", reader=lambda ep: (body, 0.0))
    text = json.dumps(fx)
    assert "school@example.com" not in text and "617-555-0134" not in text
    assert fx["data"]["body"]["rows"][0]["n"] == 3
    assert fx["empty"] == {"status": 200, "body": {}}
    assert fx["failed"]["status"] == 500


def test_sessions_fixture_content_is_synthetic():
    """Every /kage/sessions `content` string is replaced, at any depth."""
    body = {"turns": [{"role": "user", "content": "Priya Raman said hi"},
                      {"role": "assistant", "content": "hello", "nested": {"content": "Iyer"}}]}
    fx = F.fixture("/kage/sessions", reader=lambda ep: (body, 0.0))
    text = json.dumps(fx)
    assert "Priya" not in text and "Iyer" not in text and "hello" not in text
    assert fx["empty"]["body"] == {}

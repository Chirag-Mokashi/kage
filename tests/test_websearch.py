import pytest
from kage import websearch as ws


def test_ensure_json_format_adds_json_when_missing(tmp_path):
    settings_path = tmp_path / "settings.yml"
    settings_path.write_text("search:\n  autocomplete: duckduckgo\n  formats:\n  - html\n  safe_search: 0\n")
    changed = ws.ensure_json_format(settings_path)
    assert changed is True
    text = settings_path.read_text()
    assert "- html" in text and "- json" in text


def test_ensure_json_format_idempotent_when_already_present(tmp_path):
    settings_path = tmp_path / "settings.yml"
    original = "search:\n  formats:\n  - html\n  - json\n  safe_search: 0\n"
    settings_path.write_text(original)
    changed = ws.ensure_json_format(settings_path)
    assert changed is False
    assert settings_path.read_text() == original


def test_ensure_json_format_raises_on_unexpected_shape(tmp_path):
    settings_path = tmp_path / "settings.yml"
    settings_path.write_text("this file does not look like a searxng settings.yml at all\n")
    with pytest.raises(RuntimeError):
        ws.ensure_json_format(settings_path)


def test_generate_websearch_plist_has_expected_fields():
    plist = ws.generate_websearch_plist("/usr/local/bin/simplexng", "/Users/x")
    assert "<string>/usr/local/bin/simplexng</string>" in plist
    assert "dev.kage.websearch" in plist
    assert "<key>KeepAlive</key><true/>" in plist
    assert "<string>/Users/x</string>" in plist
    assert "--settings" not in plist

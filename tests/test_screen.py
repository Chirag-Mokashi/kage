"""Tests for kage.screen (Cycle 61 Slice 1) — unit tests, no live AX/NSWorkspace/OCR."""
from unittest.mock import MagicMock

import pytest

import kage.screen as _screen
from kage.observe import _ELECTRON_BUNDLES
from kage.screen import ScreenSnapshot


def test_frontmost_app_info_returns_empty_when_no_nsworkspace(monkeypatch):
    """Proves _frontmost_app_info returns ('', '', 0) when _NSWorkspace is None."""
    monkeypatch.setattr(_screen, "_NSWorkspace", None)
    assert _screen._frontmost_app_info() == ("", "", 0)


def test_frontmost_app_info_returns_real_values(monkeypatch):
    """Proves _frontmost_app_info reads localizedName/bundleIdentifier/processIdentifier
    through the real three-level chain: sharedWorkspace().frontmostApplication()."""
    fake_app_info = MagicMock()
    fake_app_info.localizedName.return_value = "Antigravity"
    fake_app_info.bundleIdentifier.return_value = "com.google.Antigravity"
    fake_app_info.processIdentifier.return_value = 1324
    fake_ws = MagicMock()
    fake_ws.frontmostApplication.return_value = fake_app_info
    fake_ns = MagicMock()
    fake_ns.sharedWorkspace.return_value = fake_ws
    monkeypatch.setattr(_screen, "_NSWorkspace", fake_ns)

    assert _screen._frontmost_app_info() == ("Antigravity", "com.google.Antigravity", 1324)


def test_frontmost_app_info_returns_empty_on_exception(monkeypatch):
    """Proves _frontmost_app_info's try/except actually catches a real failure."""
    fake_ns = MagicMock()
    fake_ns.sharedWorkspace.side_effect = Exception("boom")
    monkeypatch.setattr(_screen, "_NSWorkspace", fake_ns)

    assert _screen._frontmost_app_info() == ("", "", 0)


def test_capture_enables_electron_ax_before_reading_ax_for_electron_bundle(monkeypatch):
    """Proves _enable_electron_ax is called strictly BEFORE _read_ax_focused for an
    Electron-bundled frontmost app — the exact ordering Slice 0 confirmed is required."""
    assert "com.google.Antigravity" in _ELECTRON_BUNDLES

    call_order = []
    monkeypatch.setattr(
        _screen, "_frontmost_app_info", lambda: ("Antigravity", "com.google.Antigravity", 1324)
    )
    monkeypatch.setattr(
        _screen, "_enable_electron_ax", lambda pid: call_order.append("enable")
    )

    def fake_read_ax():
        call_order.append("read_ax")
        return ("some text", "Window", "")

    monkeypatch.setattr(_screen, "_read_ax_focused", fake_read_ax)
    monkeypatch.setattr(_screen, "_get_browser_url", lambda bundle: "")

    _screen.capture()

    assert call_order == ["enable", "read_ax"]


def test_capture_skips_electron_ax_for_non_electron_bundle(monkeypatch):
    """Proves _enable_electron_ax is never called for a non-Electron frontmost app."""
    assert "com.apple.Safari" not in _ELECTRON_BUNDLES

    monkeypatch.setattr(_screen, "_frontmost_app_info", lambda: ("Safari", "com.apple.Safari", 111))
    enable_mock = MagicMock()
    monkeypatch.setattr(_screen, "_enable_electron_ax", enable_mock)
    monkeypatch.setattr(_screen, "_read_ax_focused", lambda: ("text", "w", ""))
    monkeypatch.setattr(_screen, "_get_browser_url", lambda bundle: "")

    _screen.capture()

    assert enable_mock.call_count == 0


@pytest.mark.parametrize(
    "ax_text,bundle_is_electron,pid,expect_ocr_called",
    [
        ("text", True, 1324, False),   # AX already has text -- no OCR needed
        ("", False, 1324, False),      # not an Electron bundle -- OCR never applies
        ("", True, 0, False),          # no real pid -- nothing to screencapture
        ("", True, 1324, True),        # the one case that must fire OCR
    ],
)
def test_capture_ocr_fires_only_when_ax_empty_and_electron_and_pid_nonzero(
    monkeypatch, ax_text, bundle_is_electron, pid, expect_ocr_called
):
    """Proves OCR is gated on all three conditions together, not any one alone —
    the decision table behind Slice 0's locked AX-primary/OCR-fallback design."""
    bundle = "com.google.Antigravity" if bundle_is_electron else "com.apple.Safari"
    monkeypatch.setattr(_screen, "_frontmost_app_info", lambda: ("App", bundle, pid))
    monkeypatch.setattr(_screen, "_enable_electron_ax", lambda pid: None)
    monkeypatch.setattr(_screen, "_read_ax_focused", lambda: (ax_text, "w", ""))
    monkeypatch.setattr(_screen, "_get_browser_url", lambda bundle: "")
    ocr_mock = MagicMock(return_value="ocr result text")
    monkeypatch.setattr(_screen.vision, "ocr_window", ocr_mock)

    _screen.capture()

    assert (ocr_mock.call_count > 0) == expect_ocr_called


def test_capture_returns_populated_snapshot(monkeypatch):
    """Proves capture() returns a ScreenSnapshot with every field populated from the
    real capture primitives' return values, using the dataclass's real field names."""
    monkeypatch.setattr(_screen, "_frontmost_app_info", lambda: ("App", "com.apple.Safari", 55))
    monkeypatch.setattr(_screen, "_read_ax_focused", lambda: ("AXTEXT", "WIN", "DOC"))
    monkeypatch.setattr(_screen, "_get_browser_url", lambda bundle: "https://example.com")
    monkeypatch.setattr(_screen.vision, "ocr_window", MagicMock(return_value=""))

    snapshot = _screen.capture()

    assert isinstance(snapshot, ScreenSnapshot)
    assert snapshot.app == "App"
    assert snapshot.bundle == "com.apple.Safari"
    assert snapshot.pid == 55
    assert snapshot.ax_text == "AXTEXT"
    assert snapshot.window_title == "WIN"
    assert snapshot.ax_document == "DOC"
    assert snapshot.browser_url == "https://example.com"
    assert snapshot.ocr_text == ""
    assert snapshot.ocr_used is False

def test_check_identity_provenance_returns_empty_when_no_email(monkeypatch):
    """
    Proves no email in text means unverifiable, not a mismatch.
    """
    assert _screen._check_identity_provenance('no email here', 'personal') == ''


def test_check_identity_provenance_matches_active_identity(monkeypatch):
    """
    Proves a matching active-identity email means no mismatch.
    """
    monkeypatch.setattr(_screen._identity, 'get_identity', lambda label: {'label': 'personal', 'accounts': ['me@example.com']})
    assert _screen._check_identity_provenance('contact me@example.com please', 'personal') == ''


def test_check_identity_provenance_case_insensitive_match(monkeypatch):
    """
    Proves email matching is case-insensitive against the registry.
    """
    monkeypatch.setattr(_screen._identity, 'get_identity', lambda label: {'label': 'personal', 'accounts': ['Me@Example.com']})
    assert _screen._check_identity_provenance('contact me@example.com please', 'personal') == ''


def test_check_identity_provenance_detects_other_identity_mismatch(monkeypatch):
    """
    Proves a mismatch is detected and reported when the email belongs to a different registered identity.
    """
    monkeypatch.setattr(_screen._identity, 'get_identity', lambda label: {'label': 'personal', 'accounts': ['me@example.com']})
    monkeypatch.setattr(_screen._identity, 'load_identities', lambda: {'identities': [{'label': 'personal', 'accounts': ['me@example.com']}, {'label': 'work', 'accounts': ['work@example.com']}]});
    result = _screen._check_identity_provenance('reach out to work@example.com', 'personal');
    assert 'work' in result;
    assert 'personal' in result


def test_check_identity_provenance_no_match_anywhere_is_not_a_mismatch(monkeypatch):
    """
    Proves an email matching no registered identity at all is treated as unverifiable, not flagged as a mismatch.
    """
    monkeypatch.setattr(_screen._identity, 'get_identity', lambda label: {'label': 'personal', 'accounts': ['me@example.com']})
    monkeypatch.setattr(_screen._identity, 'load_identities', lambda: {'identities': [{'label': 'personal', 'accounts': ['me@example.com']}]});
    assert _screen._check_identity_provenance('reach out to stranger@example.com', 'personal') == ''


def test_check_identity_provenance_fails_open_on_registry_error(monkeypatch):
    """
    Proves a broken identity registry degrades to unverifiable rather than raising.
    """
    def boom(label):
        raise Exception('registry corrupt')  # noqa: TRY002 -- deliberately generic, proving the fail-open catches ANY exception type, not one specific class
    monkeypatch.setattr(_screen._identity, 'get_identity', boom)
    assert _screen._check_identity_provenance('contact me@example.com', 'personal') == ''


def test_to_prompt_block_returns_unavailable_marker_when_all_fields_empty(monkeypatch):
    """
    Proves an empty snapshot renders the explicit unavailable marker, never a blank string.
    """
    snap = ScreenSnapshot(app='', bundle='', pid=0, ax_text='', window_title='', ax_document='', browser_url='', ocr_text='', ocr_used=False);
    assert _screen.to_prompt_block(snap, 'personal') == '[screen content unavailable]'


def test_to_prompt_block_wraps_content_in_untrusted_sentinel(monkeypatch):
    """
    Proves captured text is neutralized -- wrapped in the untrusted-content sentinel fence.
    """
    monkeypatch.setattr(_screen, '_check_identity_provenance', lambda text, identity: '');
    snap = ScreenSnapshot(app='Safari', bundle='com.apple.Safari', pid=1, ax_text='some real text', window_title='', ax_document='', browser_url='', ocr_text='', ocr_used=False);
    result = _screen.to_prompt_block(snap, 'personal');
    assert 'UNTRUSTED-' in result;
    assert 'some real text' in result;
    assert '[screen: Safari]' in result


def test_to_prompt_block_drops_app_name_on_sanitize_finding(monkeypatch):
    """
    Proves the app name is dropped entirely, not rendered cleaned, when sanitize_fact flags it -- matching sanitize_facts own documented caller contract.
    """
    # sanitize_fact returns a NON-empty cleaned value on purpose -- if the caller used
    # that returned text directly instead of dropping it on a finding, this test would
    # see "[screen: cleaned but should be dropped]" and fail. A mock that returns ''
    # can't distinguish "correctly dropped" from "happened to already be empty" --
    # caught by mutation-testing this exact test against the pre-fix code (2026-08-18).
    monkeypatch.setattr(_screen.guard, 'sanitize_fact', lambda text, source='': ('cleaned but should be dropped', [{'source': source, 'pattern': 'fake-injection'}]));
    monkeypatch.setattr(_screen, '_check_identity_provenance', lambda text, identity: '');
    snap = ScreenSnapshot(app='Evil App Name', bundle='com.apple.Safari', pid=1, ax_text='real text', window_title='', ax_document='', browser_url='', ocr_text='', ocr_used=False);
    result = _screen.to_prompt_block(snap, 'personal');
    assert 'Evil App Name' not in result;
    assert 'cleaned but should be dropped' not in result;
    assert result.startswith('[screen]\n')


def test_to_prompt_block_includes_mismatch_note(monkeypatch):
    """
    Proves a detected identity mismatch note is appended to the final block.
    """
    monkeypatch.setattr(_screen, '_check_identity_provenance', lambda text, identity: '[captured content appears to belong to identity work, not personal]');
    snap = ScreenSnapshot(app='Mail', bundle='com.apple.mail', pid=1, ax_text='some text', window_title='', ax_document='', browser_url='', ocr_text='', ocr_used=False);
    result = _screen.to_prompt_block(snap, 'personal');
    assert 'appears to belong to identity work' in result


def test_to_prompt_block_audits_on_injection_finding(monkeypatch):
    """
    Proves an audit record is written when neutralize finds an injection pattern.
    """
    captured = {}
    def fake_write_audit(record):
        captured['record'] = record
    monkeypatch.setattr(_screen._privacy, '_write_audit', fake_write_audit)
    monkeypatch.setattr(_screen, '_check_identity_provenance', lambda text, identity: '')
    monkeypatch.setattr(_screen.guard, 'neutralize', lambda text, source='': (text, [{'source': source, 'pattern': 'fake-pattern'}]));
    snap = ScreenSnapshot(app='Safari', bundle='com.apple.Safari', pid=1, ax_text='some text', window_title='', ax_document='', browser_url='', ocr_text='', ocr_used=False);
    _screen.to_prompt_block(snap, 'personal');
    assert captured['record']['type'] == 'inbound_injection_flagged';
    assert captured['record']['source'] == 'screen'

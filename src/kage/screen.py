"""
kage screen -- on-demand live screen capture, composed from existing Monitor primitives. No callers yet (Cycle 61 Slice 1).
"""
from __future__ import annotations

import datetime as _dt
import re
from dataclasses import dataclass

from kage import guard, vision
from kage import identity as _identity
from kage import privacy as _privacy
from kage.observe import (
    _ELECTRON_BUNDLES,
    _enable_electron_ax,
    _get_browser_url,
    _read_ax_focused,
)
from kage.pii import _PII_PATTERNS

try:
    from AppKit import NSWorkspace as _NSWorkspace
except ImportError:
    _NSWorkspace = None

_EMAIL_PATTERN = re.compile(next(p['pattern'] for p in _PII_PATTERNS if p['name'] == 'Email'))


@dataclass(frozen=True)
class ScreenSnapshot:
    app: str
    bundle: str
    pid: int
    ax_text: str
    window_title: str
    ax_document: str
    browser_url: str
    ocr_text: str
    ocr_used: bool


def _frontmost_app_info() -> tuple[str, str, int]:
    if _NSWorkspace is None:
        return ('', '', 0)
    try:
        fi = _NSWorkspace.sharedWorkspace().frontmostApplication()
        return (fi.localizedName() or '', fi.bundleIdentifier() or '', fi.processIdentifier())
    except Exception:
        return ('', '', 0)


def capture() -> ScreenSnapshot:
    app, bundle, pid = _frontmost_app_info()
    if bundle in _ELECTRON_BUNDLES and pid != 0:
        _enable_electron_ax(pid)
    ax_text, window_title, ax_document = _read_ax_focused()
    browser_url = _get_browser_url(bundle)
    ocr_text = ''
    ocr_used = False
    if not ax_text and bundle in _ELECTRON_BUNDLES and pid != 0:
        ocr_text = vision.ocr_window(pid, budget_ms=3000)
        ocr_used = bool(ocr_text)
    return ScreenSnapshot(
        app=app,
        bundle=bundle,
        pid=pid,
        ax_text=ax_text,
        window_title=window_title,
        ax_document=ax_document,
        browser_url=browser_url,
        ocr_text=ocr_text,
        ocr_used=ocr_used
    )


def _check_identity_provenance(text: str, active_identity: str) -> str:
    try:
        emails = {e.lower() for e in _EMAIL_PATTERN.findall(text)}
        if not emails:
            return ''

        active_entry = _identity.get_identity(active_identity)
        active_accounts = {a.lower() for a in (active_entry or {}).get('accounts', [])}

        if emails.intersection(active_accounts):
            return ''

        data = _identity.load_identities()
        for entry in data.get('identities', []):
            if entry.get('label') == active_identity:
                continue

            other_accounts = {a.lower() for a in entry.get('accounts', [])}
            if emails.intersection(other_accounts):
                return f"[captured content appears to belong to identity '{entry['label']}', not the active '{active_identity}' thread]"

        return ''
    except Exception:
        return ''


def to_prompt_block(snapshot: ScreenSnapshot, identity: str) -> str:
    parts = [
        snapshot.ax_text,
        snapshot.window_title,
        snapshot.ax_document,
        snapshot.browser_url,
        snapshot.ocr_text
    ]
    combined = '\n'.join(p for p in parts if p and p.strip())

    if not combined.strip():
        return '[screen content unavailable]'

    mismatch_note = _check_identity_provenance(combined, identity)

    neutralized, findings = guard.neutralize(combined, source='screen')

    # snapshot.app (the frontmost app's localizedName) is attacker-influenceable
    # the same way captured window text is -- sanitize_fact's own contract is to
    # DROP the value entirely on a finding, not render a cleaned version of it.
    safe_app, app_findings = guard.sanitize_fact(snapshot.app, source='screen-app')
    if app_findings:
        safe_app = ''

    all_findings = findings + app_findings
    if all_findings:
        _privacy._write_audit({
            'ts': _dt.datetime.now().astimezone().isoformat(timespec='seconds'),
            'type': 'inbound_injection_flagged',
            'source': 'screen',
            'count': len(all_findings),
            'patterns': [f['pattern'] for f in all_findings]
        })

    label = f"[screen: {safe_app}]" if safe_app else "[screen]"
    block = f"{label}\n{neutralized}"

    if mismatch_note:
        block += f"\n{mismatch_note}"

    return block

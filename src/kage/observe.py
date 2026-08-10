from __future__ import annotations

import json
import logging
import subprocess
import threading
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path

try:
    from AppKit import NSWorkspace as _NSWorkspace
except ImportError:
    _NSWorkspace = None

logger = logging.getLogger(__name__)

_AFK_THRESHOLD = 180.0
_PULSE_TIME    = 30.0
_POLL_INTERVAL = 10.0
_MIN_GAP       = 0.5
_ELECTRON_BUNDLES = frozenset({
    "com.microsoft.VSCode",
    "com.google.Antigravity",
    "com.tinyspeck.slackmacgap",
    "com.hnc.Discord",
    "com.google.Chrome",
    "com.brave.Browser",
    "notion.id",
})
_BROWSER_BUNDLES_JXA = {
    "com.google.Chrome": "Google Chrome",
    "com.google.Chrome.canary": "Google Chrome Canary",
    "com.brave.Browser": "Brave Browser",
    "com.kagi.kagimacOS": "Kagi",
}
_last_event: dict | None = None

class CaptureTrigger(str, Enum):
    APP_SWITCH    = "app_switch"
    WINDOW_FOCUS  = "window_focus"
    TYPING_PAUSE  = "typing_pause"
    SCROLL_STOP   = "scroll_stop"
    VISUAL_CHANGE = "visual_change"
    IDLE          = "idle"


@dataclass
class ObserveEvent:
    ts: float
    app: str
    bundle: str
    window: str
    ax_text: str
    trigger: str
    duration: float
    project: str
    identity: str
    ax_document: str = ""
    url: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _active_context() -> tuple[str, str]:
    """(identity, project) from kage's active-context state — NOT the
    sessions table (that lookup never worked; see Cycle 28.1)."""
    from kage.context import _resolve_context
    identity, project, _ = _resolve_context(None, None)
    return (identity, project or "")


def _pii_strip(text: str) -> str:
    from kage.pii import _gate_text
    return _gate_text(text)


def _heartbeat_merge(last: dict, new: dict, pulsetime: float) -> bool:
    if (
        last.get("app") == new.get("app")
        and last.get("window") == new.get("window")
        and new["ts"] <= last["ts"] + last["duration"] + pulsetime
    ):
        new_dur = (new["ts"] - last["ts"]) + new["duration"]
        last["duration"] = max(last["duration"], new_dur)
        return True
    return False


def _seconds_since_input() -> float:
    try:
        from Quartz.CoreGraphics import (
            CGEventSourceSecondsSinceLastEventType,
            kCGAnyInputEventType,
            kCGEventSourceStateHIDSystemState,
        )
        return CGEventSourceSecondsSinceLastEventType(
            kCGEventSourceStateHIDSystemState, kCGAnyInputEventType)
    except Exception:
        return float("inf")


def _enable_electron_ax(pid: int) -> None:
    try:
        from ApplicationServices import (
            AXUIElementCreateApplication,
            AXUIElementSetAttributeValue,
        )
        AXUIElementSetAttributeValue(AXUIElementCreateApplication(pid), "AXEnhancedUserInterface", True)
        time.sleep(0.2)
    except Exception:
        pass


def _read_ax_focused() -> tuple[str, str, str]:
    try:
        from ApplicationServices import (
            AXUIElementCopyAttributeValue,
            AXUIElementCreateSystemWide,
            kAXDocumentAttribute,
            kAXFocusedUIElementAttribute,
            kAXRoleAttribute,
            kAXRoleDescriptionAttribute,
            kAXTitleAttribute,
            kAXValueAttribute,
            kAXWindowAttribute,
        )
        ax_system = AXUIElementCreateSystemWide()
        err, focused = AXUIElementCopyAttributeValue(ax_system, kAXFocusedUIElementAttribute, None)
        if err != 0 or focused is None:
            return ("", "", "")
        _, role = AXUIElementCopyAttributeValue(focused, kAXRoleAttribute, None)
        _, role_desc = AXUIElementCopyAttributeValue(focused, kAXRoleDescriptionAttribute, None)
        if (role or "") == "AXSecureTextField" or "secure" in (role_desc or "").lower():
            return ("", "", "")
        _, ax_text = AXUIElementCopyAttributeValue(focused, kAXValueAttribute, None)
        _, window_title = AXUIElementCopyAttributeValue(focused, kAXTitleAttribute, None)
        _, ax_doc = AXUIElementCopyAttributeValue(focused, kAXDocumentAttribute, None)
        if not ax_doc:
            _, win_elem = AXUIElementCopyAttributeValue(focused, kAXWindowAttribute, None)
            if win_elem is not None:
                _, ax_doc = AXUIElementCopyAttributeValue(win_elem, kAXDocumentAttribute, None)
        return (ax_text or "", window_title or "", ax_doc or "")
    except Exception:
        return ("", "", "")


def _get_browser_url(bundle: str) -> str:
    if bundle == "com.apple.Safari":
        script = "Application('Safari').windows[0].currentTab.url()"
    elif bundle in _BROWSER_BUNDLES_JXA:
        name = _BROWSER_BUNDLES_JXA[bundle]
        script = f"Application('{name}').windows[0].activeTab.url()"
    else:
        return ""
    try:
        result = subprocess.run(
            ["osascript", "-l", "JavaScript", "-e", script],
            capture_output=True, timeout=1, check=False,
        )
        return result.stdout.decode("utf-8", errors="replace").strip() if result.returncode == 0 else ""
    except Exception:
        return ""


def _write_event(event: ObserveEvent) -> None:
    global _last_event
    new_dict = event.to_dict()
    try:
        today = datetime.now().strftime("%Y-%m-%d")
        kage_dir = Path.home() / ".kage" / "observe"
        kage_dir.mkdir(parents=True, exist_ok=True)
        file_path = kage_dir / f"{today}.jsonl"
        existed = file_path.exists()
        if existed:
            lines = file_path.read_text().splitlines(keepends=True)
            if lines:
                try:
                    last_line = json.loads(lines[-1])
                    if _heartbeat_merge(last_line, new_dict, _PULSE_TIME):
                        lines[-1] = json.dumps(last_line) + "\n"
                        file_path.write_text("".join(lines))
                        _last_event = last_line
                        return
                except Exception:
                    pass
        with open(file_path, "a") as f:
            f.write(json.dumps(new_dict) + "\n")
        _last_event = new_dict
        if not existed:
            from kage import runtime
            runtime._chmod600(file_path)
    except Exception as e:
        logger.error(f"observe _write_event: {e}")


def _observe_loop() -> None:
    while True:
        time.sleep(_POLL_INTERVAL)
        if _seconds_since_input() > _AFK_THRESHOLD:
            continue
        ax_text, window, ax_document = _read_ax_focused()
        identity, project = _active_context()
        try:
            fi = _NSWorkspace.sharedWorkspace().frontmostApplication()
            app_name = fi.localizedName() or ""
            bundle   = fi.bundleIdentifier() or ""
            pid = fi.processIdentifier()
        except Exception:
            app_name, bundle, pid = "", "", 0
        if not ax_text and bundle in _ELECTRON_BUNDLES and pid != 0:
            try:
                from kage import runtime as _rt
                if _rt.config.data.get("observe_vision_enabled", False):
                    from kage import guard as _guard
                    from kage import vision as _vision
                    raw_ocr = _vision.ocr_window(pid, budget_ms=3000)
                    ax_text, _ocr_findings = _guard.sanitize_fact(raw_ocr, source="observe:vision")
                    ax_text = ax_text[:500]
                    if _ocr_findings:
                        from kage import privacy as _privacy_obs
                        _privacy_obs._write_audit({
                            "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
                            "type": "inbound_injection_flagged",
                            "source": "observe:vision",
                            "count": len(_ocr_findings),
                            "patterns": [f["pattern"] for f in _ocr_findings],
                        })
            except Exception as _e:
                logger.debug("observe:vision OCR failed: %s", _e)
        ev = ObserveEvent(
            ts=time.time(), app=app_name, bundle=bundle,
            window=_pii_strip(window), ax_text=_pii_strip(ax_text),
            ax_document=_pii_strip(ax_document), url="",  # ponytail: poll events skip JXA URL capture; only app-switch events call _get_browser_url
            trigger=CaptureTrigger.IDLE.value, duration=0.0,
            project=project, identity=identity,
        )
        _write_event(ev)


def read_observe_log(hours: float = 1.0) -> list[dict]:
    try:
        cutoff = time.time() - hours * 3600
        kage_dir = Path.home() / ".kage" / "observe"
        days_back = int(hours / 24) + 1
        files = [
            kage_dir / f"{(datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')}.jsonl"
            for i in range(days_back)
        ]
        result = []
        for fp in files:
            if not fp.exists():
                continue
            for line in fp.read_text().splitlines():
                try:
                    event = json.loads(line)
                    if event.get("ts", 0) >= cutoff:
                        result.append(event)
                except Exception:
                    continue
        return result
    except Exception:
        return []


def start_observer() -> None:
    try:
        from AppKit import (
            NSObject,
            NSWorkspace,
            NSWorkspaceApplicationKey,
            NSWorkspaceDidActivateApplicationNotification,
        )
        from ApplicationServices import AXIsProcessTrusted
        from PyObjCTools import AppHelper
    except ImportError as e:
        logger.error(f"kage observe: PyObjC not installed — {e}")
        return

    if not AXIsProcessTrusted():
        logger.warning("kage observe: Accessibility permission not granted. App-switch events only.")

    class _AppSwitchObserver(NSObject):
        def handle_(self, notification):
            try:
                app_info = notification.userInfo()[NSWorkspaceApplicationKey]
                name = app_info.localizedName() or ""
                bundle = app_info.bundleIdentifier() or ""
                pid = app_info.processIdentifier()
                if "electron" in bundle.lower() or name in ("Code", "Notion", "Slack", "Antigravity"):
                    _enable_electron_ax(pid)
                ax_text, window, ax_document = _read_ax_focused()
                if not ax_text and not window:
                    window = name
                if not ax_text and bundle in _ELECTRON_BUNDLES and pid != 0:
                    try:
                        from kage import runtime as _rt
                        if _rt.config.data.get("observe_vision_enabled", False):
                            from kage import guard as _guard
                            from kage import vision as _vision
                            raw_ocr = _vision.ocr_window(pid, budget_ms=3000)
                            ax_text, _ocr_findings = _guard.sanitize_fact(raw_ocr, source="observe:vision")
                            ax_text = ax_text[:500]
                            if _ocr_findings:
                                from kage import privacy as _privacy_obs
                                _privacy_obs._write_audit({
                                    "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
                                    "type": "inbound_injection_flagged",
                                    "source": "observe:vision",
                                    "count": len(_ocr_findings),
                                    "patterns": [f["pattern"] for f in _ocr_findings],
                                })
                    except Exception as _e:
                        logger.debug("observe:vision OCR failed: %s", _e)
                url = _get_browser_url(bundle)
                identity, project = _active_context()
                ev = ObserveEvent(
                    ts=time.time(), app=name, bundle=bundle,
                    window=_pii_strip(window), ax_text=_pii_strip(ax_text),
                    ax_document=_pii_strip(ax_document), url=_pii_strip(url),
                    trigger=CaptureTrigger.APP_SWITCH.value, duration=0.0,
                    project=project, identity=identity,
                )
                _write_event(ev)
            except Exception as e:
                logger.error(f"AppSwitchObserver error: {e}")

    center = NSWorkspace.sharedWorkspace().notificationCenter()
    obs = _AppSwitchObserver.new()
    center.addObserver_selector_name_object_(
        obs, "handle:", NSWorkspaceDidActivateApplicationNotification, None
    )
    threading.Thread(target=_observe_loop, daemon=True).start()
    AppHelper.runConsoleEventLoop(installInterrupt=True)

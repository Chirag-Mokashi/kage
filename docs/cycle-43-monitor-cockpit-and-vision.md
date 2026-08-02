# Cycle 43 — Monitor cockpit wiring + Vision augmentation

*Status: **SHIPPED** — Slice A as `1c2a79d` (2026-07-25), Slice B as `a9bce5a` (2026-08-02); released as v0.43.0; pushed to `origin/main` 2026-08-02. Pitch v4, cold-reviewed 2026-07-25. Authored 2026-07-23. v2 incorporated live-test + web-research findings. v3 folded in first cold-review fixes (B-1 to B-3, M-1 to M-3, L-1, L-2, JXA TCC probe, line-number drift). v4 folds in second cold-review fixes (C-1 digest path, C-2 PII strip location, C-3 pid capture, M-1 subprocess inconsistency, M-2 mdfind shell, L-1 early returns, L-2 identity param).*
*Discipline: 7-step dev-workflow gate. Cloud plans + reviews; local (Qwen3 via `kage ask`) writes code/tests; local runs tests. **Cold review required before execution.***

---

## Live testing results (2026-07-25) — what changed from the draft

Two probe sessions run before finalizing (session 1: prior compaction; session 2: fm diagnosis + latency benchmarks). Web research run after both probe sessions surfaced two must-fix issues and three additive signals — all incorporated into this v2.

### What was corrected from the draft

- **`VNRecognizeDocumentsRequest` is NOT usable from PyObjC.** `initWithCompletionHandler:` is NS_UNAVAILABLE — Swift async-only. Drop entirely. `VNRecognizeTextRequest` is the sole OCR path.
- **Window IDs must come from Quartz `CGWindowListCopyWindowInfo`**, not AppleScript System Events (which can't enumerate Electron/Chrome window IDs). Process name in Quartz: "Antigravity IDE", not "Electron".

### VNRecognizeTextRequest — confirmed production-ready (quality + latency)

- Works on ALL apps, native and Electron alike — real content returned from every app tested.
  - Antigravity IDE: 2886 chars (actual chat conversation text, file names being reviewed) in 0.27–1.1s
  - Calendar: 429 chars (correct event names: "Kaggle Capstone...", "<event>", "<event>") in 0.09–0.57s
- Deterministic — same image → same correct result every run.
- **Pipeline latency (steady-state, 3-run benchmark):**
  - Quartz window ID: ~1.5ms
  - screencapture (window-bounded): ~85–130ms
  - VNRecognizeTextRequest: ~85–155ms (first call ~450ms — Vision framework init)
  - **Total: ~170–265ms** — well within 3s budget.
- Window-bounded capture working: `screencapture -l <wid>` produces 288–860 KB vs 2–3 MB full-screen; OCR quality equivalent.

### Qwen3 over OCR — pipeline works end-to-end

- Activity extraction: Qwen3 correctly identified files being reviewed in Antigravity IDE including current session context read from the Claude chat OCR.
- Activity classification: "planning" / 1-sentence summary correct.
- Production pipeline: Quartz → screencapture → VNRecognizeTextRequest → `ax_text` in observe.jsonl → Qwen3 analysis in Monitor digest.

### fm (FoundationModels) — zero role, diagnosis complete

fm is a multimodal LLM, NOT a dedicated OCR engine. It pattern-matches against training data rather than reading. Stochastic hallucinations on same image+prompt: "Kaggle Capstone" → "Kringle Captions..." (Run 1) vs "Moggle Captions..." (Run 2). Antigravity app ID: "Slack" (Run 3) vs "VS Code" (Run 4). `NEVER use fm respond --image` for this path. `VNRecognizeTextRequest` is the correct tool.

---

## MUST-FIX issues from web research (incorporated into v2 design)

### MF-1 — VNRecognizeTextRequest in-process memory leak (critical, architecture change)

**Source:** pyobjc issue #591; Apple Developer Forums.

Every in-process call to `VNRecognizeTextRequest` permanently grows the host process memory by 3–15 MB — never released even after `dealloc()` and `objc.autorelease_pool()`. Repeated calls in a loop cause random segfaults. For the Monitor daemon polling every 10 seconds on an Electron-heavy workflow: ~2,880 OCR calls over 8 hours = 8–43 GB of permanent growth. The daemon would be OOM-killed.

**Fix (mandatory): subprocess isolation.** Same pattern as `fm.py` (Cycle 34). `vision.py` stays as the caller but runs OCR in a short-lived subprocess (`python -m kage._vision_ocr <tmpfile>`) that exits after each call — all Vision framework memory fully reclaimed on exit. A crashed subprocess never kills the daemon.

This adds one new file to Slice B's scope: `src/kage/_vision_ocr.py` (~30 lines).

### MF-2 — `screencapture` TCC permission not inherited by launchd agents on Tahoe

**Source:** openclaw issue #14138; Apple Developer Forums #807323; screenify.studio.

On macOS Tahoe, TCC evaluates Screen Recording permission against the **responsible process**. When the kage launchd agent calls `subprocess.run(["screencapture", ...])`, the responsible process may be `screencapture` (the child), not the Python daemon. Additionally, macOS 26.1 no longer shows plain Unix executables in the Screen Recording UI — a regression from 26.0.1. Users must grant permission via the "+" button to the specific Python/uv binary.

**Fix (manageable):** default-OFF config knob is correct. The `kage doctor` Screen Recording probe must run `subprocess.run(["screencapture", ...])` exactly as vision.py does — from the daemon's process context, not just checking binary existence. On failure, display: "grant Screen Recording permission to `<sys.executable>` in System Settings → Privacy → Screen & System Audio Recording (use + button)."

Note: the "screencapture shows only desktop" issue reported in trycua/cua #870 is VM-specific (Apple Virtualization Framework compositor bug) — does not affect physical Macs. Our M5 Pro probe confirmed `screencapture -l <wid>` produces real window content.

---

## What this is (one line)

Two related, independently valuable extensions to the Monitor agent: **(A)** expose Monitor's already-produced observation stream and daily digest through the cockpit (`/kage/monitor/*` rails + widget), and **(B)** close the Electron blind spot in `observe.py` by adding a `VNRecognizeTextRequest` OCR path plus three lightweight AX-signal enrichments for the ~30% of apps where `_read_ax_focused` returns empty.

Not a new agent, not a new pipeline. Cycle 36 shipped the cockpit rails pattern; this extends the pattern to Monitor. Cycle 16 shipped observe.py's AX path; this fills its known Electron gap and enriches the native-app signal.

## Why now

- **Monitor is Chirag's least-visible agent.** Scout writes digests to memory (visible in `kage recall`), Librarian writes with HITL prompts. Monitor only exposes an on/off toggle + 5 unresolved alerts in the cockpit — its actual output (daily digest, per-app minutes, activity heatmap) is invisible unless you read `~/.kage/observe/*.jsonl` by hand.
- **The Electron gap is measured, not theoretical.** AX enumeration returns only 4 elements (OS shell chrome) for an Electron window. Monitor already fails silently on the apps Chirag lives inside most: Antigravity, VS Code, Slack, Discord, Chrome, Notion. `observe.py:_read_ax_focused` returns `("", "")` for these and the event records only the window title, not any content.
- **VNRecognizeTextRequest closes this gap, live-verified.** Antigravity IDE returned 2886 chars of real content in 0.27s. First-party macOS on-device OCR; zero cloud egress.
- **Three additive enrichment signals cost near-zero.** `kAXDocumentAttribute` (file path for native apps), JXA browser URL, and `mdfind kMDItemLastUsedDate` (cross-app files worked on) each add 5–10 lines to existing call sites with no new deps. Together they fill the native-app signal gap that Vision fills for Electron apps.
- **No new dependency category.** `pyobjc-framework-Vision` is the same family as `pyobjc-framework-ApplicationServices` and `pyobjc-framework-Cocoa` already in pyproject.toml. Already installed.

## Prerequisite state (verified 2026-07-25)

- Cockpit rails pattern from Cycle 36 is live and shipped. `webapi.py` exposes `get_status` (returns `monitor_running: bool`), `post_monitor_pause`, `post_monitor_resume`, and reads 5 rows from `monitor_alerts`. `serve.py:do_GET` has `/kage/claude-quota` and `/kage/gemini-quota` as the last entries before the 404 fallback — Slice A inserts the three new routes here.
- `src/kage/observe.py` (240 lines) writes `~/.kage/observe/YYYY-MM-DD.jsonl` with `{ts, app, bundle, window, ax_text, trigger, duration, project, identity}`. `read_observe_log(hours)` already exists at line 171 — Slice A's `get_monitor_activity` calls it directly.
- `screencapture` CLI works headless — verified window-bounded on M5 Pro (288–718 KB per window, <1s, no permission dialog from Terminal context).
- `pyobjc-framework-Vision` 12.2.1 in `pyproject.toml` (added 2026-07-25).
- No `_read_ax_focused` fallback path exists today for the empty-return case.
- Cycle 42 (OAuth quota) is IN the working tree (`webapi.py` already contains `get_claude_quota`, `get_gemini_quota`, `_cached`). Cycle 38 (refactor) is proposed-not-started. Cycle 43 does not conflict with either.

## Gap corrections from code review (v1 → v2)

**(G1) `serve.py` was missing from Slice A's scope.** The 3 new GET routes need to be wired in `serve.py:do_GET()` between the gemini-quota block (line ~135) and the 404 fallback. Modified files for Slice A: `webapi.py`, `serve.py`, `cockpit.html`.

**(G2) Slice B also touches `webapi.py`** (the `kage doctor` Screen Recording probe lives in `get_doctor()` in `webapi.py`). Slice B modified files: `vision.py` (new), `_vision_ocr.py` (new, see MF-1), `observe.py`, `webapi.py`.

**(G3) Invariant (a) line numbers are stale.** Cycle 42 code added ~160 lines at the top of `webapi.py`; actual lines are 202, 355, 488, 496 (independently re-verified in cold review). The COUNT of 4 Monitor sites is correct.

**(G4) `ocr_window` signature resolved.** B.1 and B.2 were inconsistent (owner_name vs pid). Resolved: `ocr_window(pid: int, budget_ms: int = 3000) -> str`. Both call sites in `observe.py` have pid available (`fi.processIdentifier()` in `_observe_loop`; `app_info.processIdentifier()` in `handle_()`). Quartz filters by `kCGWindowOwnerPID` — more precise than owner name, no lookup table needed.

**(G5) `_observe_loop` insert point clarified.** Line 154 is the `_read_ax_focused()` call but `bundle` isn't known until line 159 (`bundle = fi.bundleIdentifier() or ""`). The Vision fallback gates on `bundle`, so the insert point is **after line 159**, before `ObserveEvent(...)` construction. In `handle_()` the bundle is already known before the AX read (line 216), so the insert there is immediately after line 220 (after `ax_text, window = _read_ax_focused()`).

**(G6 — cold-review v3) `_get_browser_url` stub already exists at [observe.py:113](src/kage/observe.py#L113)** as `def _get_browser_url(app_name: str) -> Optional[str]: return None` with a `ponytail:` marker. Never called anywhere. B.0.2 fills this stub (does not add a new function) and changes the signature to `_get_browser_url(bundle: str) -> str` to match the allowlist filter and the `url: str = ""` schema default.

**(G7 — cold-review v3) `monitor.py` added to Slice B scope** — B.0.3 (`mdfind`) is a monitor.py digest-generation edit that was missing from the Scope section.

**(G8 — cold-review v3, corrected in v4) PII stripping on new fields.** `_write_event` calls `asdict()` verbatim — it does not strip anything itself. The actual strip pattern is at ObserveEvent construction (lines 164 and 226). `ax_document` (file paths — `~/Documents/tax-return-2025.pdf`) and `url` (query params — `?access_token=...`) must be passed through `_pii_strip` at both ObserveEvent construction sites, matching `window` and `ax_text`. See B.3 for the corrected instruction.

---

## Invariant enumerations (must be re-verified pre-execution by cold reviewer)

**(a) All Monitor sites in `webapi.py` (re-verified in cold review 2026-07-25):**
```
$ grep -n "_monitor\.\|monitor_alerts\|monitor_running" src/kage/webapi.py
202   monitor_running = _monitor.is_running(Path.home())
355   cursor.execute("SELECT level, msg, created_at FROM monitor_alerts ...")
488   def post_monitor_pause()
496   def post_monitor_resume()
```
Count = 4 sites. Slice A ADDS 3 new functions; does not modify these 4.

**(b) All `guard.neutralize()` call sites (cold reviewer must re-run grep and confirm new OCR path added):**
```
$ grep -n "guard.neutralize\|neutralize(" src/kage/*.py | grep -v "^.*/guard.py"
engine.py:51   guard.neutralize(arm_context, source="serve")
cli.py:1320    guard.neutralize(arm_context, source="ask")
mcp_server.py:259  guard.neutralize(arm_context, source="mcp")
scout.py:505   guard.neutralize(fetched, source=f"scout:...")
```
Currently 4 sites. Slice B ADDS a 5th: `guard.neutralize(raw_ocr, source="observe:vision")` in `observe.py`.

**(c) Egress: cockpit endpoints remain localhost-only.** No `_disclosure_gate` on `/kage/*` (Cycle 36 pattern). Slice A preserves this. No new cloud egress.

**(d) `ObserveEvent` schema additions are backward-compatible.** Adding `ax_document: str = ""` and `url: str = ""` as default-empty fields to the dataclass. Old JSONL records without these fields are read safely via `.get("ax_document", "")` — no migration needed.

---

## Slice A — Monitor cockpit widget (independently ships)

### A.1 `webapi.py` — three new read endpoints

- `get_monitor_digest(days_back: int = 0) -> dict` — reads `~/.kage/monitor/YYYY-MM-DD.md` (verified: `monitor.py:_digest_impl` line 785 writes `(monitor_dir / f"{today}.md").write_text(digest)` where `monitor_dir = Path(runtime.config.home) / "monitor"` = `~/.kage/monitor/`). Returns `{date, markdown, wc}`. Identity-filtered via `identity` query param.
- `get_monitor_activity(hours: float = 24) -> dict` — calls `observe.read_observe_log(hours)` (reads `~/.kage/observe/YYYY-MM-DD.jsonl`), aggregates per-app minutes with heartbeat-collapse (same 30s merge rule as `_write_event`), returns `{apps: [{name, bundle, minutes, last_seen}], total_active_minutes, afk_gap_count}`. Identity-filtered via `identity` query param.
- `get_monitor_observations(hours: float = 1, limit: int = 50) -> dict` — recent-events feed from `observe.read_observe_log`, PII-safe (already stripped at write time by `_pii_strip`). Identity-filtered via `identity` query param.

All three: accept `?identity=<id>` query param (matching existing `/kage/warm` and `/kage/today` pattern — serve.py extracts `q.get("identity", "personal")`); do NOT go through `_disclosure_gate` (localhost-only Cycle 36 pattern); return < 20 KB JSON.

### A.2 `serve.py` — three new GET routes

Insert before the `else: 404` block at line ~138:
```python
elif path == "/kage/monitor/digest":
    q = self._query()
    days_back = int(q.get("days_back", 0))
    identity = q.get("identity", "personal")
    self._send_json(200, webapi.get_monitor_digest(days_back=days_back, identity=identity))
    return
elif path == "/kage/monitor/activity":
    q = self._query()
    hours = float(q.get("hours", 24))
    identity = q.get("identity", "personal")
    self._send_json(200, webapi.get_monitor_activity(hours=hours, identity=identity))
    return
elif path == "/kage/monitor/observations":
    q = self._query()
    hours = float(q.get("hours", 1))
    limit = int(q.get("limit", 50))
    identity = q.get("identity", "personal")
    self._send_json(200, webapi.get_monitor_observations(hours=hours, limit=limit, identity=identity))
    return
```

### A.3 `cockpit.html` — Monitor card upgrade

Extend the existing `#monitor-card` (line 749; currently just switch + name):
- **Digest preview strip** — first ~80 chars of today's digest + "read more" drawer (full markdown).
- **Activity ring** — top-3 apps by minutes today as horizontal SVG rects (%). No chart library.
- **Observation ticker** — collapsed by default; expands to 20-line scrollable list of last hour's app-switches with relative timestamps.
- **Alert bell** stays as-is.

Reads poll on the same 5s cadence as the rest of the cockpit. No auto-refresh on open drawers.

---

## Slice B — Vision OCR + signal enrichment for the Electron blind spot

### B.0 Three lightweight signal enrichments (additive, same call sites as OCR)

These fit naturally at the same insertion points as the Vision fallback. Zero new deps — all use frameworks already loaded by `observe.py`.

**B.0.1 — `kAXDocumentAttribute`: open file path for native apps**

In `_read_ax_focused()`, extend the existing `from ApplicationServices import ...` block to include `kAXDocumentAttribute`. Alongside reading `kAXValueAttribute` from the focused element, also read `kAXDocumentAttribute` from the focused element (some apps expose it there) and fall back to reading it from the element's parent window. Returns a `file://...` URL string or empty. Stored as `ax_document: str = ""` in `ObserveEvent`.

**Secure-field posture:** the existing `AXSecureTextField` guard at [line 104](src/kage/observe.py#L104) is deliberately element-level — it blocks reading VALUE from password fields. The new `kAXDocumentAttribute` read is deliberately window-level (the document a password field lives in is not itself secret) and is applied AFTER the existing guard returns for secure roles, so a secure element still short-circuits both reads.

Works on: Xcode, TextEdit, BBEdit, Pages, Terminal tabs, etc. Returns empty for Electron (Vision OCR covers those). Digest impact: "45 min in Xcode" → "45 min editing `observe.py`."

**B.0.2 — JXA browser URL: active tab URL for browser bundles**

There is already a `_get_browser_url(app_name)` stub at [observe.py:113](src/kage/observe.py#L113) marked with a `ponytail:` note; it returns `None` and is never called. B.0.2 **fills the stub** (does not add a new function) and **changes the signature** to match the allowlist filter and the schema default:

```python
def _get_browser_url(bundle: str) -> str:
    ...
    return url or ""
```

Body: when `bundle` matches a browser allowlist (`com.google.Chrome`, `com.apple.Safari`, `com.brave.Browser`, `com.kagi.kagimacOS`, `com.google.Chrome.canary`), invoke `osascript -l JavaScript` with the app-specific tab expression (Chrome/Brave: `Application("...").windows[0].activeTab.url()`; Safari: `Application("Safari").windows[0].currentTab.url()`). Use `subprocess.run([...], capture_output=True, timeout=1, check=False)`; decode `stdout` and strip. Empty string on any exception or non-zero returncode.

Wired into `_AppSwitchObserver.handle_()` (after line 220) — fires only when `bundle` is in the browser allowlist, stored as `url: str = ""` in `ObserveEvent`. Same osascript pattern as the existing calendar arm.

**TCC caveat:** the first JXA call to Chrome/Safari triggers a **one-time Automation permission prompt** (System Settings → Privacy & Security → Automation). If denied, the URL will silently return empty forever. `kage doctor` gains a JXA Automation probe (see B.5) so this fails loudly at install time rather than silently swallowing every URL.

Digest impact: "34 min Chrome" → "20 min claude.ai, 14 min github.com/kage/..." ActivityWatch does exactly this — proven pattern.

**B.0.3 — `mdfind kMDItemLastUsedDate`: files worked on, cross-app**

In `monitor.py`'s digest generation (07:00 daily), call:
```python
subprocess.run(
    ["mdfind", "-onlyin", str(Path.home()), "kMDItemLastUsedDate >= $time.today()"],
    capture_output=True, timeout=30, check=False
)
```
`$time.today()` is a Spotlight query token (not a shell variable) — valid inside the predicate string without `shell=True`. Use `str(Path.home())` not `$HOME` to avoid needing `shell=True`. Filter to relevant extensions (`.py`, `.md`, `.js`, `.ts`, `.txt`, `.swift`), take top 50 by recency. Append "files opened today" section to the daily digest. Updated by LaunchServices with ~15–30s lag — fine for a daily digest. Zero new deps.

Digest impact: cross-app file session summary without reading any app's content — "worked on: `observe.py`, `cycle-43.md`, `cockpit.html`, `test_observe.py`" — works even when AX and OCR both return nothing.

### B.1 New module: `src/kage/vision.py` (~60 lines, thin caller)

Single responsibility: given a `pid`, produce OCR text for the frontmost window of that process.

**Architecture (subprocess isolation — required by MF-1):**

1. Quartz `CGWindowListCopyWindowInfo` filtered by `kCGWindowOwnerPID == pid` and `kCGWindowLayer == 0`; take largest-area window; get `kCGWindowNumber` (window ID). In-process; Quartz already loaded by `observe.py`. ~1.5ms.
2. `screencapture -l <wid> -o -x -t png <tmpfile>` — already a subprocess. 85–130ms.
3. `subprocess.run([sys.executable, "-m", "kage._vision_ocr", tmpfile], timeout=budget_ms/1000, capture_output=True)` — new isolated subprocess that loads VNRecognizeTextRequest, prints OCR text to stdout, exits. All Vision framework memory reclaimed on process exit. 85–155ms.
4. Parse stdout, delete tempfile in `finally`, return text (or `""` on any failure).

**Temp file management:** `tempfile.NamedTemporaryFile(suffix=".png", delete=False)` — file must stay alive until subprocess exits. Caller deletes in `finally` block.

**Signature:** `ocr_window(pid: int, budget_ms: int = 3000) -> str`

Key rules:
- NEVER use `fm respond --image` (hallucinates stochastically on all apps — MF-1 probe).
- `recognitionLevel = VNRequestTextRecognitionLevelAccurate` (level 0) — at these latencies, accurate is the right default.
- Full Quartz import list (required for pid filter + window-ID read): `from Quartz import CGWindowListCopyWindowInfo, kCGWindowListOptionAll, kCGNullWindowID, kCGWindowOwnerPID, kCGWindowNumber, kCGWindowLayer`. Quartz is already a transitive dep.

### B.2 New module: `src/kage/_vision_ocr.py` (~30 lines, subprocess target)

Called as `python -m kage._vision_ocr <image_path>`. Loads VNRecognizeTextRequest, runs OCR on the given image path via CIImage, prints recognized text to stdout, exits. All Vision framework memory is freed on process exit — this is the entire point of isolation.

**CIImage pattern (from yasoob.me + Apple docs):**
```python
input_url = NSURL.fileURLWithPath_(img_path)       # img_path from sys.argv[1]
input_image = CIImage.imageWithContentsOfURL_(input_url)
handler = VNImageRequestHandler.alloc().initWithCIImage_options_(input_image, None)
request = VNRecognizeTextRequest.alloc().initWithCompletionHandler_(callback)
request.setRecognitionLevel_(0)   # accurate
handler.performRequests_error_([request], None)
# callback prints text to stdout; process exits
```

### B.3 `observe.py` — two call site changes

**`_read_ax_focused()` (line 91):** extend return type to `tuple[str, str, str]` — add `ax_document` as third element (see B.0.1). All 3 return points need updating: the two early-exit `return ("", "")` at lines 101 and 105 become `return ("", "", "")`, and the normal path at line 108 becomes `return (ax_text or "", window_title or "", ax_doc or "")`. Existing callers destructure `ax_text, window = _read_ax_focused()` — change to `ax_text, window, ax_document = _read_ax_focused()`.

**After bundle fetch in `_observe_loop` (after line 159) and in `handle_()` (after line 220):**

`_observe_loop` captures `fi` inside a try/except block (lines 156-161). **`pid` must be captured inside the try block** (`pid = fi.processIdentifier()`) with `pid = 0` as the except default — `fi` does not exist in the outer scope when the except fires, so `fi.processIdentifier()` after the block would raise NameError. Use:
```python
try:
    fi = _NSWorkspace.sharedWorkspace().frontmostApplication()
    app_name = fi.localizedName() or ""
    bundle   = fi.bundleIdentifier() or ""
    pid      = fi.processIdentifier()       # ← add here
except Exception:
    app_name, bundle, pid = "", "", 0       # ← update here
```
After the try/except, when `ax_text` is empty AND `bundle` is in Electron allowlist AND `observe_vision_enabled` AND `pid != 0`:
- `raw_ocr = vision.ocr_window(pid, budget_ms=3000)`
- `ax_text, _ = guard.neutralize(raw_ocr, source="observe:vision")`
- `ax_text = ax_text[:500]`

In `handle_()`, `app_info.processIdentifier()` is at line 217 — already available before the AX read. No change needed there.

For `handle_()` with browser bundles: call `_get_browser_url(bundle)` (filled stub from B.0.2), store in `url`.

**`ObserveEvent` dataclass:** add `ax_document: str = ""` and `url: str = ""` fields with defaults. JSONL backward-compatible (old records missing fields read safely via `.get()`).

**PII strip for new fields (G8, corrected):** `_write_event` calls `event.to_dict()` which is `asdict()` — it writes whatever is already in the dataclass fields verbatim; it does NOT apply any stripping itself. The existing pattern is stripping at **ObserveEvent construction** (lines 164 and 226: `window=_pii_strip(window), ax_text=_pii_strip(ax_text)`). Apply the same pattern to the new fields at both ObserveEvent construction sites:
```python
ax_document=_pii_strip(ax_document), url=_pii_strip(url),
```
Do NOT modify `_write_event` — adding strip logic there would be dead code against the existing architecture.

**Electron allowlist (initial):** `com.microsoft.VSCode`, `com.google.Antigravity`, `com.tinyspeck.slackmacgap`, `com.hnc.Discord`, `com.google.Chrome`, `com.brave.Browser`, `notion.id`

### B.4 One new config knob

`observe_vision_enabled: bool = False` in `~/.kage/config.json`. **Default OFF.** Chirag opts in explicitly. Screen-content ingestion requires user consent per install.

### B.5 Cost & TCC posture

- Vision OCR runs entirely on-device. No cloud egress. Zero token cost.
- `screencapture` requires Screen Recording TCC permission. On macOS Tahoe 26.1, plain Unix executables no longer appear in the Screen Recording UI (regression from 26.0.1) — permission must be granted via "+" button to the specific Python/uv binary (see MF-2). `kage doctor` gains two probes:
  1. **Screen Recording probe** — skips if `observe_vision_enabled` is OFF. Otherwise runs `subprocess.run(["screencapture", "-x", "-R", "0,0,1,1", tmpfile], timeout=3)` from the daemon's process context (not just checking binary existence). On failure: "grant Screen Recording to `<sys.executable>` via System Settings → Privacy → Screen & System Audio Recording (use + button)".
  2. **JXA Automation probe (for B.0.2)** — runs `osascript -l JavaScript -e 'Application("System Events").name()'` with `timeout=2`. On failure (Automation denied or first-run prompt): "grant Automation permission to `<sys.executable>` for Google Chrome / Safari / Brave via System Settings → Privacy & Security → Automation (browser URL enrichment will be empty until granted)."
- Monthly re-approval nag on Tahoe documented in screenify.studio — doctor probe surfaces it early rather than silently degrading.
- `CGWindowListCopyWindowInfo` (window *metadata*) is NOT deprecated — only `CGWindowListCreateImage` (pixel capture) was obsoleted in macOS 15. Quartz metadata path unaffected.

---

## Scope

**In:**
- Slice A: `webapi.py` (3 new endpoints), `serve.py` (3 new routes), `cockpit.html` (Monitor card upgrade). No new tables, no new files, no new deps.
- Slice B: `vision.py` (new), `_vision_ocr.py` (new), `observe.py` (2 call site changes + schema addition + 3 signal enrichments + fill `_get_browser_url` stub + `_pii_strip` on new fields at ObserveEvent construction sites), `monitor.py` (B.0.3 `mdfind` block in daily-digest generation), `webapi.py` (2 doctor probes — Screen Recording + JXA Automation), `pyobjc-framework-Vision` (already installed).

**Out (explicitly):**
- No new agent, no new pipeline stage.
- No full-desktop capture (window-bounded only).
- No storing OCR images (temp file, deleted after subprocess exits).
- No cloud path for OCR (on-device always).
- No `fm respond --image` anywhere in this cycle.
- No CDP for Electron DOM (requires launcher-arm integration — different cycle).
- No FSEvents/watchdog (overkill for 10s polling cadence; `mdfind` serves the digest use case).
- No ScreenCaptureKit (known PyObjC SIGTRAP on async completion handlers — pyobjc #609).
- No changes to Cycle 40 usage widget, identity-scoping, or gate coverage.

---

## Test plan

**Slice A:**
- `test_webapi_get_monitor_digest_returns_todays_markdown` — write fixture digest at `~/.kage/monitor/YYYY-MM-DD.md` (matching the actual monitor.py write path), assert endpoint returns content + wc.
- `test_webapi_get_monitor_activity_aggregates_events` — seed 3 observe events across 2 apps, assert per-app minutes correct within ±5%.
- `test_webapi_get_monitor_observations_identity_scoped` — seed events for identity A + B, assert only A's returned when active = A.
- `test_serve_monitor_routes_registered` — assert GET `/kage/monitor/digest`, `/kage/monitor/activity`, `/kage/monitor/observations` return 200 (not 404).

**Slice B:**
- `test_vision_ocr_window_returns_text_for_test_image` — hand-crafted 800×600 PNG with known text; assert OCR subprocess returns correct substring. **REAL-SCHEMA TEST: uses actual pyobjc-Vision, not a mock.**
- `test_vision_ocr_respects_budget_timeout` — inject a slow-sleep into the OCR subprocess path; assert `ocr_window` returns `""` after timeout, does not hang.
- `test_vision_subprocess_isolation` — measure caller RSS before, run `N=20` calls to `ocr_window` against a fixture PNG, measure RSS after. Expected delta < 15 MB (subprocess exits after each call; only caller-side import overhead persists). Contrast baseline: in-process VNRecognizeTextRequest per MF-1 would grow 3–15 MB × 20 = 60–300 MB, so a passing test at < 15 MB deterministically distinguishes the subprocess path from the in-process path.
- `test_observe_falls_back_to_ocr_on_empty_ax_for_electron_bundles` — mock `_read_ax_focused` returning empty + mock `vision.ocr_window` returning text; assert stored `ax_text` starts with OCR text (post-`guard.neutralize`).
- `test_observe_skips_ocr_for_non_electron_bundles` — bundle_id = `com.apple.Terminal`; assert `vision.ocr_window` NOT called.
- `test_observe_ocr_output_passes_through_guard_neutralize` — OCR returns string containing bidi-override char + prompt-injection marker; assert stored `ax_text` is sanitized.
- `test_observe_ax_document_returned_by_read_ax_focused` — mock AXUIElement returning a `kAXDocumentAttribute` value; assert third return element is the document URL.
- `test_observe_jxa_url_stored_for_browser_bundles` — mock `subprocess.run` for osascript JXA call (returning a `CompletedProcess` with `stdout=b"https://claude.ai/\n"`, `returncode=0`); assert `url` field stored in ObserveEvent equals `"https://claude.ai/"`. Use `mock.patch("kage.observe.subprocess.run")`.
- `test_observe_event_schema_backward_compatible` — load a JSONL line missing `ax_document` and `url` fields; assert `.get()` reads return empty strings without KeyError.
- `test_observe_strips_pii_on_new_fields_at_construction` (G8, corrected) — call the observe loop logic that constructs an ObserveEvent with a synthetic `ax_document` containing an SSN-shaped string and a `url` containing `?access_token=deadbeef`; assert the ObserveEvent's `ax_document` and `url` fields are redacted BEFORE the event is written (strip happens at construction, not in `_write_event`). Verify by reading back the JSONL line that `_write_event` emits.
- `test_get_browser_url_stub_filled_for_chrome_bundle` (G6) — mock `subprocess.run` returning `CompletedProcess(stdout=b"https://claude.ai/\n", returncode=0)`; call `_get_browser_url("com.google.Chrome")`; assert return equals `"https://claude.ai/"`. Call with `"com.apple.Terminal"` (not in allowlist); assert empty string without invoking subprocess at all.
- `test_monitor_digest_includes_mdfind_files_today` (B.0.3) — mock `subprocess.check_output` for `mdfind` returning 3 filtered paths (one `.py`, one `.md`, one `.txt`); assert the digest markdown contains a "files opened today" section with those three basenames.

---

## Cold review checklist

**v3 cold-review pass (2026-07-25):** grep (a) count 4 verified with real line numbers (202/355/488/496), grep (b) count 4 verified (warm_producers uses `sanitize_fact`, not `neutralize`), B-1 import list fixed in §B.1, B-2 monitor.py added to Scope, B-3 `_get_browser_url` stub acknowledged and repurposed (G6), G7/G8 folded in, JXA TCC probe added to B.5, M-3 test threshold concretized, L-1 `kAXDocumentAttribute` import specified, L-2 secure-field posture documented.

**v4 cold-review pass (2026-07-25):** Three blockers caught by reading real monitor.py against the pitch:
- **C-1 (BLOCKER) Digest path wrong** — pitch said `~/.kage/state/monitor-digest-YYYY-MM-DD.md`; actual is `~/.kage/monitor/YYYY-MM-DD.md` (confirmed: `monitor.py:785`). Fixed in A.1, A.2 route pseudocode, and test plan.
- **C-2 (BLOCKER) PII strip location wrong** — G8 said to modify `_write_event`; real pattern strips at ObserveEvent construction (lines 164/226). `_write_event` uses `asdict()` verbatim. Fixed in B.3 — strip applied at construction, not in `_write_event`.
- **C-3 (BLOCKER) `fi.processIdentifier()` outside try scope** — in `_observe_loop`, `fi` is defined inside a try/except. The OCR insert point is after the block, where `fi` may not exist. Fixed in B.3: `pid` captured inside the try block with `pid = 0` as the except default.
- **M-1 subprocess inconsistency** — B.0.2 body said `subprocess.run`; test mocked `subprocess.check_output`. Unified to `subprocess.run` everywhere. Fixed in B.0.2 and test plan.
- **M-2 mdfind $HOME** — `$HOME` needs `shell=True`; switched to `str(Path.home())`. Fixed in B.0.3.
- **L-1 `_read_ax_focused` early returns** — 3 return points need updating from `("", "")` to `("", "", "")`. Enumerated in B.3.
- **L-2 identity query param** — "identity-filtered" was ambiguous. Clarified: endpoints take `?identity=` param matching `/kage/warm` pattern; serve.py route pseudocode updated.

**Deferred to implementation-time verification (non-blocking for go/no-go):**

1. **`sys.executable` vs uv Python in launchd context** — recommend `sys.executable` (Cycle 34 `fm.py` precedent in-repo). Confirm during Slice B step-2 that the launchd plist Python matches.
2. **TCC probe interactive-vs-daemon parity** — `kage doctor` runs interactively; the daemon runs under launchd. Screen Recording probe from doctor is a good approximation. Acceptable risk.
3. **`_vision_ocr.py` as module** — leading underscore fine for `python -m`. Confirm with smoke test in Slice B step 7.

Second subagent pass required AFTER Slice B code is written (new untrusted-input ingress site is security-critical) + consolidated subagent review of the whole feature before PR.

---

## Slice ordering

**Slice A first.** No external framework risk, ships value immediately (Monitor visible in cockpit), does not gate on Vision/TCC readiness. Slice B follows in a separate commit — independently revertable if Vision or TCC surprises us during live testing.

## Explicit non-decisions (Chirag confirms before execution)

1. **Slice B config knob default** — pitch says OFF. Confirm.
2. **Electron allowlist initial contents** — pitch lists 7 bundle IDs. Add/remove?
3. **Browser URL allowlist** — pitch lists Chrome, Safari, Brave, Kagi. Add Arc, Firefox?
4. **Digest preview length in cockpit strip** — pitch says ~80 chars. Adjust?
5. **Slice A ships alone vs waits for Slice B** — pitch recommends ship-A-first-independently.
6. **`mdfind` extension filter** — pitch says `.py .md .js .ts .txt .swift`. Add `.go`, `.rs`, `.json`?
7. **`ocr_window` uses `sys.executable` vs `uv run`** — in the daemon context, `sys.executable` is the correct Python; `uv run` would work from CLI. Cold reviewer should confirm which is right for the launchd plist context.

---

## Prior art / linked memories

- [[reference_golden_gate_surface]] — 2026-07-14 live probe. FM = coprocessor below Qwen3; local vision confirmed working but hallucinates on complex UIs. `VNRecognizeDocumentsRequest` NS_UNAVAILABLE from PyObjC.
- [[project_gui_arm_screen_observation_principle]] — 2026-07-19. AX for native / OCR for Electron. **2026-07-25 update:** fm hallucinates on ALL apps. VNRecognizeTextRequest is the sole production OCR path.
- [[feedback_local_screen_observation_for_probes]] — same principle, dev-side.
- Cycle 16 / Cycle 20 / Cycle 28 — Monitor + observe.py foundation.
- Cycle 34 (`fm-triage-backend`) — subprocess isolation pattern (`fm.py`). `_vision_ocr.py` is the same pattern.
- Cycle 36 (`cockpit-wiring`) — cockpit rails pattern Slice A extends.
- Cycle 39 (`antigravity-launcher-arm`) — identity-binding pattern; Slice A reuses `_resolve_context` chokepoint.

---

## Web research sources (2026-07-25)

- [pyobjc issue #591 — VNRecognizeTextRequest segfault + memory growth](https://github.com/ronaldoussoren/pyobjc/issues/591)
- [Apple Developer Forums — VNRecognizeTextRequest memory growth (3-15 MB/call)](https://developer.apple.com/forums/thread/815812)
- [openclaw issue #14138 — screencapture TCC not inherited by LaunchAgent on Tahoe](https://github.com/openclaw/openclaw/issues/14138)
- [Apple Developer Forums #807323 — Unix executables missing from Screen Recording UI on Tahoe 26.1](https://developer.apple.com/forums/thread/807323)
- [trycua/cua #870 — screencapture shows desktop only (VM-specific, not physical Mac)](https://github.com/trycua/cua/issues/870)
- [yasoob.me — VNRecognizeTextRequest PyObjC pattern (CIImage, initWithCIImage_options_)](https://yasoob.me/posts/how-to-use-vision-framework-via-pyobjc/)
- [macOS Screen Recording Permissions guide — screenify.studio](https://www.screenify.studio/blog/2026-04-23-macos-screen-recording-permissions)
- [Apple AX kAXDocumentAttribute forums thread](https://developer.apple.com/forums/thread/121114)
- [vitorgalvao JXA gist — browser URL via osascript for Chrome/Safari/etc.](https://gist.github.com/vitorgalvao/5392178)
- [JXA-Cookbook — Safari and Chrome](https://github.com/JXA-Cookbook/JXA-Cookbook/wiki/Safari-and-Chrome)
- [ActivityWatch aw-watcher-window — hybrid polling + JXA URL pattern](https://github.com/ActivityWatch/aw-watcher-window)
- [kMDItemLastUsedDate Apple docs](https://developer.apple.com/documentation/coreservices/kmditemlastuseddate)
- [pyobjc ScreenCaptureKit SIGTRAP threading issue — pyobjc #609](https://github.com/ronaldoussoren/pyobjc/issues/609)

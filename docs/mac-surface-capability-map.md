# macOS surface capability map — what kage can reach, how, and what's still unknown

*Status: REFERENCE (not a cycle pitch — no code proposed here). Drafted 2026-08-05 under tight
weekly-quota constraints (97%), so this is synthesis from the existing codebase, not fresh
live exploration. The "unknown" column is a bounded task list for **local** (Qwen3, via
`kage ask` or cockpit Agent mode) to fill in — this document exists so cloud tokens don't get
spent re-discovering what's already proven, and so local's probing has a clear checklist
instead of open-ended wandering.*

---

## Confirmed working (proven in shipped code, cite the source)

| Surface | Access path | Where | Notes |
|---|---|---|---|
| Calendar | `osascript` against Calendar.app | `arms.py` `calendar` arm, `calendar_write.py` | Read (Cycle 11) + create-only write (Cycle 26). `icalbuddy` was tried first, broken on macOS 16. |
| Mail | `osascript` against Mail.app | `arms.py` `gmail` arm | Read-only. `launch`=headless vs `activate`=foreground distinction matters (see [[reference_mail_app_control]]). Disk paths are FDA-blocked — must go through the app, not the filesystem. |
| Browser (any site) | Playwright MCP, headless + stealth script | `arms.py` `browser` arm | `--isolated`, custom user-agent, `stealth.js` init script. Not JXA/osascript — a real headless Chromium. |
| Browser URL (active tab) | JXA against Safari/Chrome/Brave/Canary | `observe.py::_get_browser_url` | Cycle 43. Real per-browser JXA, not a stub. |
| Any app's on-screen text | Accessibility API (`kAXFocusedUIElement` etc.) | `observe.py::_read_ax_focused` | The Monitor AX daemon's core mechanism. |
| Electron apps' text (VS Code, Slack, Discord, Antigravity) | Vision-OCR fallback (`VNRecognizeTextRequest`) | `vision.py` / `_vision_ocr.py` | Cycle 43 Slice B. Subprocess-isolated per the MF-1 memory-leak invariant — AX tree returns nothing for these apps, OCR is the only path. |
| On-device vision/reasoning | macOS 27 beta's `fm` CLI | `fm.py` | Cycle 34. `check=True` on the subprocess call is load-bearing (fail-closed guarantee). Opt-in, not default. |
| Files opened today | `mdfind` (Spotlight) | Monitor's daily digest | Cycle 43. |
| OAuth token storage | macOS Keychain | `webapi.get_claude_quota()` | Cycle 42, reads `Claude Code-credentials`. |
| Scheduled/recurring local jobs | `launchd` plists | `monitor.py` | Cadence-split: `StartInterval` (observe) vs `StartCalendarInterval` (digest). Pause/resume via bootout/bootstrap, not deleting plists. |
| Web search (self-hosted) | SearXNG over direct JSON HTTP | `websearch.py` | Cycle 33, no Docker, launchd-managed. |
| Local shell / arbitrary commands | `subprocess.run(["bash","-c",...])` | `engine.py::_run_bash` | Agent mode's only tool. Regex-denylist guard (`_DESTRUCTIVE`), not a sandbox. 15s timeout. |

## Unknown / never probed — bounded task list for local

Each row is phrased as a concrete, runnable probe. **This is local's job** (dispatch via
`kage ask` for reasoning-light checks, or cockpit Agent mode for anything needing a live bash
command) — not something to spend cloud tokens re-deriving. Record every result as a
`kage remember --project mac-surface-map` note so it becomes durable and retrievable, the same
pattern already proven by the cockpit live-test harness ([[project_cockpit_live_test_harness]]).

| Surface | Plausible access path | Why it might matter to kage | Probe |
|---|---|---|---|
| Notes.app | `osascript`/JXA, has a real AppleScript dictionary | A second local "memory-adjacent" surface — could Notes ever be a source or an export target? | `osascript -e 'tell application "Notes" to get name of every note'` — does it return real data without a permission prompt loop? |
| Reminders.app | `osascript`/JXA, has a dictionary | Task/todo surface — potential future arm alongside Calendar | Same shape as Calendar's existing arm; check if `osascript` reads reminders without FDA |
| Messages.app | `osascript`, dictionary exists but historically flaky/sandboxed | Lower priority — likely heavily sandboxed on modern macOS, probably not worth building on | One read-only probe (`osascript -e 'tell application "Messages" to get name of every chat'`) — expect this to fail or need heavy permissions; record the actual error, don't assume |
| Contacts.app | `osascript`/JXA, has a dictionary | Could resolve names in Calendar/Mail arm output to richer context | `osascript -e 'tell application "Contacts" to get name of every person'` |
| Finder / file operations beyond `mdfind` | `osascript` against Finder, or plain shell (`find`, `mv`, `cp`) | Already have plain shell via Agent mode — is a Finder-specific AppleScript path ever *better* (e.g., moving to Trash safely vs `rm`)? | Compare `osascript -e 'tell application "Finder" to delete POSIX file "..."'` (moves to Trash) vs `rm` (permanent) — relevant to Agent mode's destructive-command guard design |
| Shortcuts.app | `shortcuts run "<name>"` CLI (real, built into macOS) | Could let kage trigger user-authored Shortcuts as a generic "do X" escape hatch without building N custom arms | `shortcuts list` then `shortcuts run <one that exists>` — check exit code, output capture, whether it needs the Shortcuts app open |
| System Settings toggles (Wi-Fi, Focus/DND, etc.) | `defaults`, or private `osascript` calls, mostly undocumented/fragile | Low priority, high fragility — Apple actively breaks these across OS versions | Not worth probing now; note as explicitly deprioritized rather than silently forgotten |
| Print/CUPS | `lp`/`lpstat` CLI | Named in [[project_device_layer]] brainstorm, never probed | `lpstat -p` — does it see real printers, any without extra permissions |
| Photos.app, Music.app | `osascript`, dictionaries exist | Out of scope for kage's mission (personal context broker, not media management) — **do not build**, listed only so it isn't silently "forgotten" vs "deliberately excluded" | No probe needed — this is a scope decision, not a capability gap |

## What "done" looks like for this map

Each unknown row gets one real probe result (not a guess), recorded as a memory note under
`mac-surface-map`, with three outcomes possible: **works cleanly**, **works but needs a
permission grant** (record the exact prompt/setting), or **doesn't work / too fragile to
build on** (record the real error, not an assumption). This is exactly the same discipline as
the cockpit live-test harness — mechanical oracle, no self-graded local output.

**Explicitly not in scope for this pass:** deciding whether to *build* an arm for any of these
— that's a Q-type decision (same shape as Cycle 51's Phase 4), not a probe result. This
document only answers "can we reach it and how," not "should we."

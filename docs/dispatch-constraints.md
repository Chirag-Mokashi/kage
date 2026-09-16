# Dispatch constraints

Prepend this to every `kage ask` implementation dispatch that touches shell scripts,
the away-mode scripts, or the Pixel widget:

```
uv run kage ask "$(cat docs/dispatch-constraints.md spec.txt)" \
  --limit 1 --no-sources --identity scratch
```

Every rule below cost a real, debugged failure. Each carries the date it was learned so a
stale one can be retired instead of inherited forever. Nothing speculative belongs here —
if it has not bitten us, it does not go in this file.

---

## A. This machine

macOS 27 (Darwin 27), **bash 3.2** at `/bin/bash`, zsh as the login shell.

| Rule | Learned |
|---|---|
| There is **no `timeout`** command. Bound a command with a background watchdog: run it with `&`, capture `$!`, start `( sleep N; kill -9 "$pid" ) &`, then `wait "$pid"`. | 2026-09-15 |
| There is **no `setsid`**. Use `nohup ... &` to detach. | 2026-09-15 |
| There is **no `mapfile`/`readarray`** (bash 3.2). Fill an array with `while IFS= read -r x; do arr+=("$x"); done < <(cmd)`. | 2026-09-15 |
| `find ... \| while read` runs the loop in a **subshell**, so arrays and counters set inside it are lost. Always use process substitution `< <(...)` instead of a pipe. | 2026-09-15 |
| Under `set -o pipefail`, `grep -q` exits early and can break the pipeline. Write `grep ... > /dev/null` instead. | 2026-09-12 |
| Under `set -u`, declare with `local x` first and read optional values as `"${VAR:-}"`. | 2026-09-12 |
| In-place sed needs an empty backup argument: `sed -i '' ...`. | 2026-09-12 |
| A timing test must not include the input producer inside the timed region — a pipe makes the producer part of the measurement. Use process substitution. | 2026-09-15 |
| `[ "$x" = PARTLY ON ]` is a syntax error and `STATE=PARTLY ON` runs a command named `ON`. Always quote multi-word values, and prefer `if/elif` with `[[ "$x" == "PARTLY ON" ]]` over a `case` pattern containing a space. | 2026-09-15 |
| Send both streams to one file with `> f 2>&1`, never `> f 2> f` — two separate redirections open the file twice with independent offsets, so the streams overwrite each other. | 2026-09-15 |

## B. Commands that lie about their own result

**Never trust the exit code or the printed output of these. Assert on observable state.**

| Command | The lie | Assert on instead |
|---|---|---|
| `networksetup -setairportnetwork en0 <ssid>` | Prints `Failed to join network … Error: -3900 … tmpErr` and **exits 0 while actually joining**. It also cannot switch *back* to another network. | The interface address changed **and** a real HTTPS request answers |
| Termux `RUN_COMMAND` result bundle | `err == -1` is **success** (`Activity.RESULT_OK`); `err == 0` is **failure** (`RESULT_CANCELED`). The intuitive reading is inverted. | `err == -1`, then `exitCode` |
| `Context.startForegroundService(intent)` | Returns **`null`** instead of throwing when the target package is absent. Neither `SecurityException` nor `RuntimeException` fires. | A non-null return value |
| `launchctl bootout` in the away scripts | Its status is currently discarded with `2>/dev/null \|\| true`, so a failure is invisible. | Re-check with `launchctl print` |
| `networksetup -getairportnetwork en0` | Says "not associated" on macOS 27 even while `en0` holds a real address (Location-Services gating). The `com.apple.wifi` log subsystem is also empty. | `ipconfig getifaddr en0`, or `ipconfig getsummary en0` for the SSID |

## C. Android and Termux

| Rule | Learned |
|---|---|
| Widget taps need Termux's **Draw-Over-Apps** appop, or the session runs hidden and nothing appears: `appops set com.termux SYSTEM_ALERT_WINDOW allow`. | 2026-09-15 |
| `RUN_COMMAND` needs global `allow-external-apps=true` **and** the `com.termux.permission.RUN_COMMAND` permission (protectionLevel `dangerous`, so it must be granted, not just declared). | 2026-09-15 |
| `RunCommandService` calls `startForeground`, so callers must use `startForegroundService`, never `startService`. | 2026-09-15 |
| RemoteViews supports only an allowlisted set of view classes. A bare `<View>` throws at inflate time — use `FrameLayout` for a spacer. There is **no** backdrop blur; fake frosted glass with a translucent fill plus a hairline stroke. | 2026-09-15 |
| Termux:Widget tiles cannot be restyled — they show script names only, with no state and no colour. A live-state tile requires its own app. | 2026-09-15 |
| An immutable click `PendingIntent` ignores fill-in extras. A result intent must be `FLAG_ONE_SHOT \| FLAG_MUTABLE` with an explicit component and action, so the other app can only add extras. | 2026-09-15 |

## D. File map — edit exactly one per dispatch

| Path | Runs on | Is |
|---|---|---|
| `scripts/away-mode.sh` | the Mac | the away-mode CLI and its launchd watchdog |
| `scripts/away-mode-selfcheck.sh` | the Mac | its test suite (64 checks) |
| `scripts/phone-check.sh` | the Mac | adb reachability probe for both phones |
| `scripts/phone-check-selfcheck.sh` | the Mac | its test suite (12 checks) |
| `scripts/pixel/kage-away.sh` | the **phone**, inside Termux | the phone-side control script |
| `scripts/pixel/kage-away-selfcheck.sh` | the Mac | its test suite (15 checks, fakes `ssh` on `PATH`) |
| `scripts/pixel/build-widget.sh` | the Mac | Gradle-free APK build; runs the Java parser test **before** packaging |
| `scripts/pixel/widget/src/dev/kage/away/*.java` | the **phone** | the home-screen tile app (`dev.kage.away`) |
| `scripts/pixel/widget/test/dev/kage/away/WidgetStateCheck.java` | the Mac | the parser test (19 checks) |

A spec names one target file and one insertion point. If a change needs two files, it is
two dispatches.

---

## Ceiling

`ponytail:` this file improves instruction-following only. It does **not** address the
mechanical limits that cause most rework, and no spec should assume otherwise:

- A single completion truncates at **~140-150 output lines** regardless of prompt size. The
  ceiling is on output tokens, so trimming the prompt does not help. Chunk the work so each
  piece expects **≤110 lines**, split at a natural boundary (one function, one test).
- Output arrives **wrapped in markdown fences** perhaps half the time, even when the spec
  says not to. Strip fences on apply rather than trusting the instruction.
- **Leading indentation is dropped** from the whole block, not just line 1, when the code
  belongs inside a function. State the exact column and re-indent on apply.
- When a spec lists several assertions, the **label of the first is copy-pasted onto the
  rest**. Say explicitly that each label text is used exactly once.
- A **prose** description of test setup ("record the seconds before and after") reliably
  produces a block that skips the setup entirely and asserts nothing. An explicitly
  **numbered statement sequence** naming each variable ("1. assign `t0` the current epoch
  seconds using `date +%s`") produced correct output first try, twice. Numbering is
  specification, not transcription — use it for every test dispatch.
- A **stray closing brace** may be appended, which truncates the enclosing function. Check
  the last line as well as the first.
- The **first line** of a completion is frequently corrupted — a capitalised keyword
  (`While` for `while`), or lost leading indentation. Always check line 1 by eye before
  applying.

Upgrade path if this file stops paying for itself: fold the A/B tables into the
`dev-workflow` skill's step-1 template so they travel with the dispatch automatically
instead of needing a `cat`.

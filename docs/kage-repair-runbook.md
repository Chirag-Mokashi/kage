# kage repair runbook

A copy-paste reference for fixing kage from the terminal when something breaks
and the cockpit itself isn't a reliable way to fix it. Every command below was
run for real against this machine on 2026-08-08 to confirm its actual output —
nothing here is copied from docs without checking.

**Always start here, regardless of symptom:**

```
cd ~/Projects/kage
uv run kage doctor
```

This is the single "what's actually wrong" check — index consistency, arm
reachability, provider config, local model status, MCP server. Read its
output before running anything else below; it tells you which of the
following sections actually applies.

---

## 1. Cockpit shows repeated 502 errors on chat

**What you'll see:** chat requests in the cockpit fail with "something went
wrong" / HTTP 500 / connection errors, especially after you've just used
`kage remember`, `kage forget`, `kage reindex`, or approved something in the
Librarian queue from a different terminal or session.

**Why:** `kage serve` is a long-lived process. ChromaDB caches its client
*per process* — once anything else writes to the same index (any of the
commands above), the server's cached view goes stale, and every chat call
after that throws ChromaDB's own internal error, surfaced as a 502.
Confirmed root cause, Cycle 51 triage, 2026-08-05.

**Fix:**

```
cd ~/Projects/kage
./scripts/kage-repair.sh
```

Or double-click `scripts/kage-repair.command` in Finder — same script, no
terminal typing needed. Kills and restarts `kage serve`, verifies with a real
HTTP check before telling you it's done. Your cockpit tab's token stays
valid — no refresh needed, no re-login.

**This is a workaround, not a root-cause fix** — the underlying bug (kage
serve doesn't self-heal from a stale ChromaDB cache) is still open. Run the
script again if it happens again; it's safe to run any time, whether or not
`kage serve` is actually stuck.

---

## 2. `kage doctor` shows `✗ markdown ↔ index consistent`

**What you'll see:** `kage doctor` reports something like
`markdown ↔ index consistent (334 files / 336 rows)` with a ✗.

**Why — two different directions, two different fixes.** Live-verified
2026-08-09 that these are NOT interchangeable:

**Rows < files** (new/edited markdown not yet embedded):

```
cd ~/Projects/kage
uv run kage reindex
```

Safe — only rebuilds the *derived* index from markdown, never touches the
markdown itself. Add `--force` only if a plain `reindex` doesn't clear the
drift (`--force` rechunks and re-embeds everything from scratch, so it takes
longer):

```
uv run kage reindex --force
```

**Rows > files** (the more common case — a note's markdown file went
missing, e.g. deleted outside `kage forget`): **neither `reindex` nor
`reindex --force` fixes this.** Confirmed live: `reindex --force` completes
successfully, prints `⚠ missing file, skipping: memory/<id>.md` for each
orphaned row, and does NOT delete that row — the file/row mismatch survives
a full, successful, error-free reindex. Watch its output for those
`⚠ missing file` lines; each one names the exact orphaned note id. The real
fix is `kage forget <id> --yes` on each one — `forget` (Cycle 49) already
clears index rows and tolerates a missing markdown file, which is exactly
the gap `reindex` doesn't cover:

```
uv run kage forget <id> --yes
```

Repeat per orphaned id, then re-run `kage doctor` to confirm files == rows.

---

## 3. `kage doctor` shows an arm as unreachable

**What you'll see:** under the `Arms:` section, one of `calendar`, `gmail`,
`browser`, `websearch` shows ✗ instead of ✓.

**Fix depends on which arm:**

- **websearch** — check the backend directly first:
  ```
  uv run kage websearch status
  ```
  If it reports not reachable, reinstall the launchd job (assumes SearXNG
  itself is already set up):
  ```
  uv run kage websearch install
  ```
- **calendar** — usually a macOS permissions issue (Calendar.app access) or a
  slow response past the health-check timeout, not a crash. Re-run
  `kage doctor` once — a single slow check is common and not itself a bug.
- **gmail** — confirm Mail.app is open and signed in to the right account.
- **browser** — the Playwright MCP process may need restarting; there's no
  dedicated CLI command for this yet — re-running whatever action triggered
  it is usually enough, since it's started on demand.

---

## 4. Local model (Qwen3 / Ollama) not responding

**What you'll see:** `kage doctor`'s `local model` line shows anything other
than `✓ local model: Ollama up, qwen3:14b ready`, or `kage ask`/cockpit chat
hangs with no response at all.

**Fix:**

```
ollama list
```

If this itself hangs or errors, Ollama's background service isn't running —
restart it the way you normally start Ollama (menu-bar app relaunch, or
`brew services restart ollama` if installed via brew), then re-run
`kage doctor` to confirm `qwen3:14b ready`.

---

## 5. Monitor shows `watching: no` when you expect it to be on

**What you'll see:**

```
uv run kage monitor status
```

reports `watching: no (paused)`.

**Fix**, only if you actually want it running — pausing Monitor is often
intentional, not a bug:

```
uv run kage monitor resume
```

To deliberately stop it instead:

```
uv run kage monitor pause
```

---

## 6. `kage serve` isn't running at all (cockpit won't load / connection refused)

**Fix:** `scripts/kage-repair.sh` handles this case too — if it doesn't find
a running `kage serve`, it just skips the kill step and starts one fresh. Same
command as section 1:

```
cd ~/Projects/kage
./scripts/kage-repair.sh
```

---

## Order of operations, if you're not sure what's wrong

1. `uv run kage doctor` — always first, tells you which section above applies.
2. If doctor itself won't run or hangs — something's more fundamentally wrong
   than these sections cover; that's a real bug to report, not a known
   workaround.
3. Otherwise, match doctor's ✗ lines to the sections above and run the
   matching fix.
4. If chat is 502ing but `kage doctor` shows everything ✓ — that's section 1
   (the ChromaDB-staleness bug); `kage doctor` doesn't check for it directly
   since it's a live-server-state issue, not a config/setup issue.

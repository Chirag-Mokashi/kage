# Cycle 40 — Real usage tracking for Claude and OpenRouter

*Status: **SHIPPED** (commit `77d7c82`, 2026-07-20; released as v0.40.0; pushed to `origin/main` 2026-08-02). Pitch v3, two cold reviews, all fixes applied. Tier 1 shipped; Tier 2 (OAuth) blocked by Cloudflare and carried an honest seam note in the cockpit until Cycle 42 delivered real OAuth quota by another route.*

---

## Problem

The Model-limits cockpit widget currently shows `session: 0` for `claude-sonnet` even though we just used it — because "session" is scoped to the kage-serve process lifetime, and the counter resets on every restart. Meanwhile OpenRouter shows `no hard limit` for free tier, which is misleading — the free tier does have a **request-count** cap (50/day baseline, 1000/day if ≥ $10 purchased), plus platform-wide 20 req/min, and the daily/weekly/monthly `$` figures the OpenRouter API already returns for us are being thrown away.

Antigravity IDE extensions show real "% remaining" for Claude by intercepting API response headers. Browser extensions like [lugia19/Claude-Usage-Extension](https://github.com/lugia19/Claude-Usage-Extension) show 5-hour and 7-day Pro-plan quotas by hitting Claude.ai's internal `/api/organizations/{id}/usage` endpoint with a session cookie. Neither is a public Anthropic API — but both work.

We should stop showing zeros and start showing real numbers, from data that already exists on disk.

---

## Ground truth (measured on this machine, 2026-07-20)

- `~/.claude/projects/` — **739 MB across 362 `.jsonl` files.** Largest single file: **457 MB** (`a20142f0-...jsonl`, current kage session). Second largest: **173 MB**. Every other file: under 656 KB. The distribution is fat-headed — two active sessions carry ~85% of the bytes.
- Every assistant record in a `.jsonl` has `message.usage` with `input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`, `service_tier`, and an ephemeral-cache breakdown. `message.model` is the top-level model name.
- **Real model-name distribution** (grepped across the whole corpus): `claude-sonnet-4-6` (35,902), `claude-opus-4-8` (20,313), `claude-sonnet-5` (16,549), `claude-fable-5` (803), `claude-opus-4-7` (399), `claude-haiku-4-5-20251001` (195), `<synthetic>` (104), plus short-form entries `"opus"` and `"fable"` (small counts). The aggregator must be name-agnostic — the family-derivation rule (below) handles unknown names by folding them into `other`.
- **Timestamp source in the JSONL**: each record has `timestamp` at the TOP LEVEL (ISO 8601 string, e.g. `"2026-06-15T09:19:16.197Z"`), NOT inside `message`. The aggregator uses `d["timestamp"]` and parses with `datetime.fromisoformat(ts.replace("Z", "+00:00"))`. Records without `message.usage` (system operations, tool calls, sidechains) are skipped by presence-check on `message.usage`, NOT by line index or record type — this is the exact class of ambiguity `feedback_kage_ask_codegen_gotchas` warns about.
- `message.usage` does **NOT** carry `rate_limits.five_hour` / `.seven_day` (the Claude-Code status-line has them via stdin, but they aren't persisted to the transcript).
- Claude OAuth token is in macOS Keychain: `security find-generic-password -s "Claude Code-credentials"` — this is what the `claude` CLI uses; whether it works against Claude.ai's *internal* web endpoints is an open question for Tier 2.
- OpenRouter `/api/v1/key` already returns `usage_daily`, `usage_weekly`, `usage_monthly`, `is_free_tier` — we call this endpoint today via `webapi.get_openrouter_usage(cfg)` but we return only 5 of the 12 available fields.
- Free-tier per-model daily caps are **not** exposed in any OpenRouter API — only visible as `429 Too Many Requests` at call time. Platform-wide caps (50 req/day at $0 spent, 1000 at ≥ $10) are documented, not queryable — hardcoded reference values only.
- Current test count baseline (measured): **1226 tests** collected. (Note: `CLAUDE.md`'s footer says 1014 — footer is stale, real baseline is 1226.)

---

## Tier 1 — build now (all clean, all local, no scraping)

### 1A. Claude token-usage reader (with per-file incremental cache)

New module `src/kage/claude_usage.py`. One public function:

```python
def get_claude_usage(now: datetime | None = None) -> dict:
    """Sum message.usage across ~/.claude/projects/*/*.jsonl for four windows:
    5h (rolling), day, week, total. Returns None-typed dict if no transcripts."""
```

**Performance reality (measured):** 739 MB corpus with one 457 MB and one 173 MB file. A naive full scan every widget poll (10 s cadence) is a **1.5–5 s stall**, unacceptable. Incremental cursor is not a "later" optimization — it ships in v1.

**Cache design (v1):**

Cursor file at `~/.kage/state/claude_usage_cursor.json`:

```json
{
  "version": 1,
  "files": {
    "<absolute .jsonl path>": {
      "mtime_ns": 1721480244123456789,
      "size": 456782341,
      "offset": 456750000,
      "totals": {
        "windows": { "day": {"input": ..., "output": ..., "cache_read": ..., "requests": ...}, ... },
        "by_model": { "claude-sonnet-4-6": {...}, ... },
        "records": [ {"ts": 1721480200, "model": "claude-sonnet-4-6", "input": 4, "output": 587, "cache_read": 92000, "cache_creation": 1200}, ... ]
      }
    }
  }
}
```

Per-file logic on each read:
- If `mtime_ns` and `size` match cache: nothing to do, use cached totals.
- If `size` grew and `mtime_ns` advanced: `open(path); seek(offset); read to EOF; parse new lines; append to `records`; advance `offset`.
- If `size` shrank OR file missing: cache entry invalidated, re-scan the whole file (Claude Code's transcript rotation is rare but real).

The `records` array is the granular per-message data (needed to *re-bucket* into 5h/day/week without re-parsing the file, because the "5h rolling" window shifts on every call).

**90-day rollover semantics** (previously ambiguous, now explicit): on every cursor write, records with `ts < now - 90d` are summed into `pre_90d[model]` (a small per-model dict) and removed from the `records` array. The `total` window sums both `pre_90d[*]` and `records`. This keeps `records` size proportional to *recent* activity, not to session history. The rollover happens inline with the write — no separate maintenance path. **ponytail:** 90-day granular data, aggregate beyond; upgrade path is SQLite instead of JSON if cursor exceeds ~15 MB.

**Concurrent-write safety — reuse the existing kage convention.** kage already solves this in [`warm.py`](../src/kage/warm.py) (Cycle 31): `atomic_write_json(path, data)` writes via a per-writer `tempfile.mkstemp` + `os.replace`, and `fcntl.flock(lock_file, LOCK_EX)` guards the read-modify-write critical section. **Reuse both.** Do not invent a new atomic-write helper. Import `atomic_write_json` and mirror the `refresh()` pattern (warm.py:115). Rationale: `ThreadingHTTPServer` threads AND concurrent processes (`kage serve` + `kage mcp serve`) both call the same seam eventually; the existing convention already handles both. Research background including [python/cpython#143909](https://github.com/python/cpython/issues/143909) and Claude Code's own atomic-write bug [anthropics/claude-code#29051](https://github.com/anthropics/claude-code/issues/29051) confirms the flock+tempfile+replace pattern is the industry-standard-plus-defensive answer.

**Cursor schema migration:** on version mismatch (`cursor.get("version") != 1`), cursor is discarded and rebuilt from scratch. Fail-safe, not fail-loud — a stale cursor is not a security event.

**Cursor-file location convention:** `~/.kage/state/` is created on first use with `mkdir(parents=True, exist_ok=True)` (the same pattern warm.py already uses at line 121). Note: `~/.kage/state/warm.json` and its lockfile ARE at this location today per Cycle 31 — the directory is not empty when kage-mcp-serve has run, but `state/` did NOT exist yet in this test-fresh machine layout (verified 2026-07-20). Both `claude_usage_cursor.json` and its `.lock` sibling get created lazily.

**Fail-loud on JSON parse:** the cold review flagged the "silent skip" pattern. Corrected: on first `JSONDecodeError` for a given file, emit one `claude_usage_parse_error` audit line naming the file + line number. Subsequent errors in the same file are silent within that scan. A partial *last* line of a live-appended file is expected and stays silent (we detect it as "no newline at EOF, at exactly `size`" and don't count it). This matches the fail-loud memory rule.

**Return shape:**

```json
{
  "available": true,
  "windows": {
    "five_hour": {"input": 12345, "output": 6789, "cache_creation": 8000, "cache_read": 900000, "requests": 47},
    "day":       {...},
    "week":      {...},
    "total":     {...}
  },
  "by_model": {
    "claude-sonnet-4-6": {"input": ..., "output": ..., "requests": ..., "family": "sonnet"},
    "claude-opus-4-8":   {"input": ..., "output": ..., "requests": ..., "family": "opus"},
    "claude-haiku-4-5-20251001": {"input": ..., "output": ..., "requests": ..., "family": "haiku"},
    "<synthetic>":       {"input": 0, "output": 0, "requests": 104, "family": "other"}
  },
  "families": {"sonnet": {...}, "opus": {...}, "haiku": {...}, "other": {...}},
  "last_message_at": "2026-07-20T15:03:44+05:30",
  "transcript_count": 362,
  "cursor_bytes": 43521
}
```

Family derivation: `sonnet` if `"sonnet"` in name, `opus` if `"opus"`, `haiku` if `"haiku"`, else `other`. This keeps the widget UX to 3–4 rows (family collapse, expand to real model names — same pattern the existing provider-collapse widget already uses).

If `~/.claude/projects/` doesn't exist, return `{"available": False, "reason": "claude code not installed"}`.

### 1B. OpenRouter forward-all-fields

Expand `webapi.get_openrouter_usage(cfg)` to return the full set of numeric fields plus a computed request-count remaining (best-effort):

```json
{
  "available": true,
  "is_free_tier": true,
  "usage": 0.00162735,
  "usage_daily": 0,
  "usage_weekly": 0,
  "usage_monthly": 0.00114,
  "limit": null,
  "limit_remaining": null,
  "free_tier_req_cap_per_day": 50,
  "free_tier_req_used_today": <count from local audit log or session_turns>,
  "note": "per-model daily caps not exposed by OpenRouter API — hits show as 429 in audit log"
}
```

`free_tier_req_used_today` is computed locally from `session_turns` (destinations starting with `openrouter-`, restricted to today via `date(ts, 'localtime') = date('now', 'localtime')` — before writing this SQL we verify `session_turns.ts` shape with a real-schema test per Cycle 28.1's rule). The number `50` is a documented reference constant (a `dict` at the top of `webapi.py`, referenced not fabricated).

**Known undercount (honest-seam):** `session_turns` only records `kage chat` and `kage serve` turns — `kage ask --provider openrouter-*` calls burn the same free-tier cap but do NOT appear here. The `note` field surfaces this: `"per-model daily caps not exposed by OpenRouter API — hits show as 429 in audit log; `kage ask` calls not counted, see cycle 40.1"`. The widget subtitle mirrors it: `today ≥ N req · ask calls not counted`. Fixing the source (a canonical cloud-dispatch counter across all egress sites) is deferred to a follow-up sub-cycle — it touches all 11+ egress sites and is a scope creep for this widget cycle.

### 1C. `/kage/claude-usage` endpoint

New GET route in `serve.py`, same auth guard as the other `/kage/*` endpoints:

```python
elif path == "/kage/claude-usage":
    self._send_json(200, webapi.get_claude_usage_summary(self.cfg))
    return
```

`webapi.get_claude_usage_summary(cfg)` wraps `claude_usage.get_claude_usage()` and adds a shape hint for the widget.

### 1D. Cockpit widget rewrite

Change limits-widget default window from `session` → `week`. **This is NOT a one-line change** — the cold review corrected me. It's three coordinated edits, all in `cockpit.html`:
- Line ~759: `class="win active"` moves from the SESS button to the WEEK button.
- Line ~1345: `update('session')` → `update('week')` in the `requestAnimationFrame` initializer.
- Grep the file for any other `data-win="session"` implicit default; if found, sync it.

Skip any one of these and the widget ships broken (button visually active but data selected doesn't match). All three go in the same diff.

**Widget collision resolution (v3 fix — blocker from second cold review).** `webapi.get_limits()` already emits a `family=claude` row from `session_turns` — meaning "cloud calls kage-serve/kage-chat made to Claude", which is a rare event (typically 0-1 per week). The new transcript-based section measures a completely different thing (all Claude Code usage across every session, ~74k messages). **Keep both. Label them distinctly** to prevent confusion:

- Existing `family=claude` row inside `#provider-list` — relabel to `claude · via kage` in the widget subtitle. Same data source (`session_turns`), same behavior, just an honest label.
- New section under `.limits` (separate from `#provider-list`) — labeled `Claude Code · direct`, sourced from `~/.claude/` transcripts. Family-collapsed by default, expandable to raw model names.

Both sections stay visible. The widget cover-copy explains once: `two views: kage's own dispatches (top) and your total Claude Code activity (bottom).`

Below section — same collapse pattern the existing OpenRouter/Gemini rows already use:

```
CLAUDE                              [family bar]   ·   [n calls]
  ▸ sonnet                          [subtotal]     ·   [n calls]
      claude-sonnet-4-6  ..........                ·   [n calls]
      claude-sonnet-5    ..........                ·   [n calls]
  ▸ opus                            [subtotal]     ·   [n calls]
      claude-opus-4-8    ..........                ·   [n calls]
      claude-opus-4-7    ..........                ·   [n calls]
  ▸ haiku                           [subtotal]     ·   [n calls]
      claude-haiku-4-5-20251001 ...
5-hour rolling · Xk in / Yk out / Zk cache-read
```

Same window-picker (SESS / WEEK / TOTAL). No "% remaining" — Tier 2 territory, no fabrication.

Extend OpenRouter line (already added earlier this session) with daily/weekly/monthly and request-count-vs-cap. **Two branches on `is_free_tier`:**

- `is_free_tier: true` → `openrouter (free tier) · daily $0.00 · weekly $0.00 · monthly $0.0011 · today ≥ 3 / 50 req · ask calls not counted`
- `is_free_tier: false` → `openrouter (paid) · daily $0.12 · weekly $0.34 · monthly $2.15 · today ≥ N req · ask calls not counted` (no `/ 50 req` line — paid tier's request cap is 1000/day, and dollar cap is the real bind; if `limit` is set, show `%` of dollar limit)

The 50 req/day constant becomes a named `_FREE_TIER_REQ_CAP_PER_DAY = 50` in `webapi.py` referenced from the free-tier branch only. Never applied to paid.

Subtitle under the `Claude Code · direct` section: `counts from ~/.claude transcripts · Pro-plan quota not exposed by any Anthropic API`

### 1E. Doc rename & count invariant

The `.lim-seam` note today reads: `counts from cloud calls · gemini/mistral/fireworks/claude expose no quota API`. Update to: `counts from cloud calls · Pro-plan quota only via Tier 2 · see cycle 40`. Preserves the honest-seam pattern.

### Invariant enumeration for Tier 1

**Which files touch `session_turns` reads today?** (for the OpenRouter-req-count-today query, we're adding one more read.) Pitch enumerates — cold reviewer must independently re-grep:

```
$ grep -rn "session_turns" src/kage/ tests/
```

Expected reads:
- `src/kage/webapi.py` line 33 (`get_status`), line 224 (`get_flow_view`), line 493 (`get_limits`), line 545 (`get_moving_line`) — **4 read sites in webapi.py.**
- `src/kage/monitor.py` lines 134, 137 — **2 read sites in monitor.py, out of scope for this cycle** (Monitor's activity-aware digest reads them for its own purposes; we don't touch that surface).
- `src/kage/session.py` — write sites only.

Total: `webapi.py: 4 → 5` after this cycle. Monitor unchanged. The invariant we're touching is "webapi.py's read pattern of `session_turns`"; the enumeration is limited to webapi.py, not the whole codebase. Reviewer confirms both the count AND the scope.

---

## Tier 2 — Claude.ai internal quota % (fragile, open question first)

**The goal:** get `5-hour used %` and `7-day used %` for the Pro/Max plan — the ONLY numbers that answer "how much do I have left."

**The question we haven't answered:** does the OAuth token in Keychain (`Claude Code-credentials`) work against `https://claude.ai/api/organizations/{id}/usage`?

**Before writing any code**, a short experiment. Prints status + full body (not `[:500]`) for both `/bootstrap` and `/organizations/{id}/usage` so we distinguish "auth failed" from "auth OK but wrong endpoint":

```python
import subprocess, json, urllib.request, urllib.error
token = subprocess.check_output(
    ["security", "find-generic-password", "-s", "Claude Code-credentials", "-w"]
).decode().strip()
# treat token as opaque; also try the raw stored JSON in case it's {"access_token": ...}
try: token = json.loads(token).get("access_token", token)
except Exception: pass

for path in ["/api/bootstrap/", "/api/organizations"]:
    for auth_form in [{"Authorization": f"Bearer {token}"},
                      {"Cookie": f"sessionKey={token}"}]:  # both forms
        try:
            req = urllib.request.Request("https://claude.ai" + path, headers=auth_form)
            with urllib.request.urlopen(req, timeout=10) as r:
                print(path, list(auth_form)[0], "→", r.status, r.read().decode()[:2000])
        except urllib.error.HTTPError as e:
            print(path, list(auth_form)[0], "→", e.code, e.read().decode()[:2000])
        except Exception as e:
            print(path, list(auth_form)[0], "→", type(e).__name__, str(e))
```

**Four outcomes** (the cold review flagged that "three" was insufficient):

- **✅ Outcome 1: OAuth works end-to-end.** `/bootstrap` returns org info AND `/organizations/{id}/usage` returns quota %. → Tier 2 ships in this cycle: `claude_quota.py`, one HTTP call, TTL-cached.
- **⚠ Outcome 2: OAuth works for /bootstrap but 403/empty on /usage.** The token authenticates but is scoped for API use, not subscription-billing use. → Fall back to Outcome 3's cookie path (deferred sub-pitch), OR accept Outcome 4.
- **⚠ Outcome 3: Neither auth form works; browser cookie is the only path.** Extract Chrome cookie for `claude.ai` from `~/Library/Application Support/Google/Chrome/Default/Cookies` (SQLite, macOS-Keychain-encrypted). **Deferred to Cycle 40.1 — do not build in this cycle.**
- **❌ Outcome 4: Even cookie-based extensions have stopped working / Anthropic walled it off.** Ship Tier 1 only. Widget shows explicit honest-seam: `Pro plan quota — not exposed by any Anthropic surface as of 2026-07-20`. No fabrication.

**Guardrail:** if Tier 2 lands via the cookie path (outcome 2), the cockpit widget MUST show a subtitle `via claude.ai session · fragile scrape · can break on Anthropic changes` — the same honest-seam pattern we use everywhere else. No pretending it's an official API.

**Not in this pitch:** any cookie extraction, any scraping code. Tier 2 code is deferred to Cycle 40.1 if outcome (2) is what we get, or ships in this same cycle if outcome (1) is what we get.

---

## Test plan

Tier 1 tests (local writes them, cloud reviews):

- `test_get_claude_usage_returns_unavailable_when_no_projects_dir` — no `~/.claude/projects`, expect `{"available": False, "reason": ...}`
- `test_get_claude_usage_sums_across_windows` — write synthetic `.jsonl` fixtures with timestamps at `now - 1h`, `now - 12h`, `now - 3d`, `now - 30d`; assert 5h bucket ⊂ day ⊂ week ⊂ total
- `test_get_claude_usage_handles_broken_jsonl_line` — one garbage line in the middle; assert scan continues, valid lines still counted, AND audit line `claude_usage_parse_error` emitted **exactly once** for that file (fail-loud rule)
- `test_get_claude_usage_handles_partial_last_line` — last line has no trailing newline, at exactly `size` bytes → treated as in-progress, NOT counted, NO audit line (this is normal for a live-appended file)
- `test_get_claude_usage_family_grouping` — mix at least one `claude-sonnet-*`, `claude-opus-*`, `claude-haiku-*`, and one unknown name; assert `families` has 4 keys (`sonnet`, `opus`, `haiku`, `other`)
- `test_get_claude_usage_cursor_reuses_cached_totals` — call twice on same file, assert file is opened once (spy on `open`) and second call returns cached totals
- `test_get_claude_usage_cursor_appends_on_growth` — write file, call once; append more lines, call again; assert second call only parses the appended tail
- `test_get_claude_usage_cursor_reset_on_shrink` — write file, call once; truncate file, call again; assert full re-parse (cursor entry rebuilt)
- `test_get_openrouter_usage_forwards_daily_weekly_monthly` — monkeypatch `_http._get` to return full response, assert new fields flow through
- `test_get_openrouter_usage_computes_req_used_today_from_session_turns` — real-schema DB fixture (init_schema, not monkeypatched conn — per Cycle 28.1 rule; precedent: `tests/test_webapi.py:23` already uses `store.init_schema()`, follow that pattern); seed 3 openrouter-* assistant turns today + 5 yesterday + 2 non-openrouter today; assert `free_tier_req_used_today == 3`
- `test_get_openrouter_usage_hides_req_cap_when_paid_tier` — response with `is_free_tier: false`; assert `free_tier_req_cap_per_day` field is omitted (or None) and `free_tier_req_used_today` is None
- `test_get_claude_usage_uses_top_level_timestamp` — synthetic record with `timestamp` at top-level AND a different value inside `message.created_at`; assert the aggregator buckets by the top-level value (guards against local Qwen3 guessing the wrong field)
- `test_get_claude_usage_atomic_write_pattern` — spy on `os.replace`, confirm cursor writes go through it (never direct write to the final path); confirm `atomic_write_json` from warm.py is the helper actually called
- `test_get_claude_usage_pre_90d_rollover` — seed records at `now - 100d`, `now - 30d`, call twice; assert the 100d record moves from `records[]` into `pre_90d[model]` on second call, and `total` still reflects both
- `test_serve_claude_usage_route_returns_webapi_result` — new serve endpoint, auth-gated same as siblings
- `test_serve_claude_usage_requires_auth` — 401 without bearer

**Not Tier 2** — its tests can't be planned until we know which auth outcome we hit.

---

## Rollout order (for the split-role workflow)

1. PLAN (this doc, cloud) — done
2. Cold review the pitch (subagent) — needed before any code
3. WRITE Tier 1 (local via `kage ask`) — 1A → 1B → 1C → 1D → 1E in order
4. REVIEW Tier 1 code (cloud inline for 1B/1C/1E, subagent cold review for 1A because it's a new I/O-heavy module)
5. PLAN Tier 1 tests (cloud)
6. WRITE Tier 1 tests (local)
7. REVIEW tests (cloud)
8. RUN tests (local, must be 1226+ green)
9. Live-verify by reloading cockpit
10. **Then and only then:** run the Tier 2 experiment (5 lines of Python). Based on outcome, either ship Tier 2 in this cycle or split it to 40.1.
11. Consolidated subagent cold review before the (still-frozen, per Kaggle memory) commit.

---

## Out of scope

- **Anthropic Admin API** (`/v1/organizations/usage_report/messages`) — requires an org-level Admin key we don't have; kage's `claude-sonnet` / `claude-opus` providers are `shell_llm`, not API-key based. Not applicable.
- **Antigravity local proxy interception** — that's a mechanism to expose data from Antigravity's own traffic; kage's traffic doesn't route through Antigravity.
- **Cost-in-dollars for Claude** — the token counts are the truth; converting to USD needs a price table we'd have to maintain and revise. Show tokens, not fabricated dollars.
- **Per-project token attribution for Claude** — the `~/.claude/projects/<slug>/` directory structure gives us the split for free, but adding UI for it is beyond a limits widget. Keep the aggregate, defer the per-project drill-down.

---

## Cold-review checklist for this pitch (v2 — after one review)

- [ ] `~/.claude/projects/*/*.jsonl` schema — reviewer independently reads one line from the current session file (path enumerated in Ground Truth section) and confirms `message.usage` shape matches the sample
- [ ] Corpus-size claim (739 MB / 362 files / 457 MB largest) — reviewer runs `du -sh ~/.claude/projects/` themselves and confirms (pitch numbers taken 2026-07-20; if the number has doubled by the time this review runs, the cursor design still holds but performance estimates may need re-work)
- [ ] Model-name enumeration — reviewer greps model names across the corpus and confirms the pitch's list is complete (or notes what's new)
- [ ] `session_turns` read-site enumeration — reviewer independently re-runs `grep -rn "session_turns" src/kage/ tests/` and confirms: `webapi.py:4 → 5`, `monitor.py:2` (unchanged, out of scope), `session.py:writes only`
- [ ] Tier 2 experiment prints full body (not truncated at 500 chars) — a reviewer looking at the experiment code confirms it distinguishes all four outcomes
- [ ] Cursor design has a size ceiling — reviewer confirms the 90-day cap on `records` prevents unbounded growth
- [ ] Fail-loud on first JSON parse error per file — reviewer confirms the pitch does NOT say "skip silently"; there's a documented one-audit-line-per-file rule
- [ ] `kage ask` undercount is surfaced in the widget (not silently discarded) — reviewer confirms subtitle text says so
- [ ] Cockpit default-window flip is documented as three edits — reviewer confirms 1D doesn't say "one line"
- [ ] No dollar-value fabrication anywhere — token counts and OpenRouter's real `$` figures only
- [ ] Real-schema test rule (Cycle 28.1) applied to the new SQL — reviewer confirms `test_get_openrouter_usage_computes_req_used_today_from_session_turns` uses `init_schema()`, not a monkeypatched connection
- [ ] Test-count target (1226 → 1238) is realistic given the test list (12 tests listed, count matches)

---

## Acceptance criteria (Tier 1)

Cockpit shows, without any restart or mock data:

- Claude section: real token totals for 5h/day/week/total, grouped by family (sonnet/opus/haiku/other), expandable to raw model names
- OpenRouter row: `daily $ · weekly $ · monthly $ · today ≥ X / 50 req · ask calls not counted`
- Default window is `WEEK` (visually and data-wise consistent); SESS still works if clicked
- Claude subtitle honestly labels the Pro-plan-quota gap
- Cursor file (`~/.kage/state/claude_usage_cursor.json`) exists and is under 15 MB after one full scan of the current 739 MB corpus; subsequent scans read only appended bytes
- Concurrent poll safety: two simultaneous `/kage/claude-usage` requests can't corrupt the cursor (atomic-write via warm.py's `atomic_write_json`; flock around read-modify-write)
- **1226 → 1242 tests passing** (16 new tests per the test plan above)

If Tier 2 outcome 1 lands: Claude section also shows `5-hour: X% used · 7-day: Y% used · via Claude Code OAuth` — labeled honestly.
If Tier 2 outcome 2/3/4: honest-seam text as specified above. No fabrication.

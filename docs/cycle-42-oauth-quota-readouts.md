# Cycle 42 — OAuth quota readouts (Claude %, Gemini %, OpenRouter %)

*Status: **SHIPPED** (commit `3690d02`, 2026-07-25, together with Cycle 41; released as v0.42.0; pushed to `origin/main` 2026-08-02). Pitch v13, eleven cold reviews — v1–v11 findings applied, twelfth-round blocker J and Step 0 probe blockers K2/K3 applied 2026-07-23. Complements Cycle 40 (partial); retired Cycle 40's then-planned widget slot.*

---

## Problem

The Model-limits cockpit widget currently shows **call counts** (Cycle 41 wired them from `audit.jsonl`). What Chirag actually wants — as demonstrated by the Antigravity Panel extension he already runs (screenshot 2026-07-21: `Gemini Flash 98% · 2h 7m`, `Claude 100% · 5h 0m`) — is **percentage of plan quota consumed**, with a **countdown to reset**. When Claude hits 100%, no more Claude until reset. That's the number that shapes planning.

**Where Cycle 40 stands (verified 2026-07-21 by cold-review grep):** Cycle 40's *transcript-parsing* portion has already partially shipped — `src/kage/claude_usage.py` (216 lines), `webapi.get_claude_usage_summary()`, the `/kage/claude-usage` route ([`serve.py:100`](../src/kage/serve.py#L100)), and the OpenRouter free-tier req-count path (`_FREE_TIER_REQ_CAP_PER_DAY = 50` at [`webapi.py:25`](../src/kage/webapi.py#L25), `free_tier_req_used_today` computed at [`webapi.py:92`](../src/kage/webapi.py#L92)) all exist. What did *not* ship from Cycle 40 is the widget slot — the transcript path returns token totals from **Claude Code CLI sessions only** (misses Antigravity IDE and claude.ai web, which share the same Pro-plan quota) and has no `% remaining`.

There is a simpler path for the widget: **ask the vendor directly** with an OAuth token that's already on disk. Cycle 42 *complements* the shipped Cycle 40 transcript path (which stays for per-project token attribution) and *retires* Cycle 40's still-planned widget slot.

---

## What we know (research 2026-07-21)

Three provider endpoints give the real number:

**Claude** — undocumented but community-validated; used by Claude Code's own status line:
```
GET https://api.anthropic.com/api/oauth/usage
Authorization: Bearer <token from keychain: "Claude Code-credentials">
anthropic-beta: oauth-2025-04-20
User-Agent: claude-code/<version>

→ {"five_hour":       {"utilization": 7.0,  "resets_at": "2026-07-23T15:40:00+00:00", ...},
   "seven_day":       {"utilization": 98.0, "resets_at": "2026-07-25T08:00:00+00:00", ...},
   "seven_day_opus":  null,
   "seven_day_sonnet":null,
   "limits":          [...],
   "extra_usage":     {"is_enabled": false, ...},
   ...}
```

`utilization` is **0–100 percent consumed**. `resets_at` is ISO 8601 UTC. `seven_day` window actually resets on a **72h rolling** basis (confirmed quirk, not weekly).

**Step 0 probe findings (2026-07-23):**
- Keychain JSON structure: `{"claudeAiOauth": {"accessToken": "sk-ant-oat01-...", "refreshToken": ..., "expiresAt": ..., "scopes": ..., "subscriptionType": ..., "rateLimitTier": ...}, "organizationUuid": "...", "mcpOAuth": {...}}`. Token is at **`claudeAiOauth.accessToken`**, NOT at a top-level `accessToken` key.
- UA enforcement: wrong UA returned HTTP 200 (not 429) as of 2026-07-23 probe. The 429 behavior from earlier community reports may have been relaxed. We still send `claude-code/<version>` UA for honest identification and future-proofing — but it is no longer a 429 trigger today.
- Response has many additional fields beyond `five_hour`/`seven_day` (`limits`, `spend`, `member_dashboard_available`, etc.) — all handled safely by `data.get()`.

**This is the shared Pro-plan quota across Claude Code CLI + claude.ai web + Antigravity IDE.** The token comes from Claude Code's login, but the quota reading covers all Pro-plan usage regardless of surface.

Safe polling: ~180s. Cockpit fetches once on page load (existing convention, see F6 in cockpit spec) but the user may reload frequently → in-memory cache smooths this and also protects against any future poller / programmatic caller. (v9 correction — earlier pitch prose incorrectly claimed cockpit polls every ~10s; the openrouter-usage-line widget precedent is fetch-once.)

**Gemini** — Google's undocumented `v1internal`, used by Gemini CLI:
```
POST https://cloudcode-pa.googleapis.com/v1internal:retrieveUserQuota
Authorization: Bearer <token from ~/.gemini/oauth_creds.json>
Body: {}

→ {"quotas": [{"modelId": "gemini-2.0-flash",
              "tokenType": "REQUESTS",
              "remainingFraction": 0.82,
              "remainingAmount": 820,           ← OMITTED at 100% (known bug)
              "resetTime": "2026-07-22T00:00:00Z"}, ...]}
```

`remainingFraction` is **0.0–1.0 remaining** (invert for consumed). Known bug: `remainingAmount` absent at 100% — treat absence as full, NOT zero.

**Chirag's machine does not have `~/.gemini/oauth_creds.json` today** (no Gemini CLI installed). Cycle 42 wires the path *conditionally*: if the token file exists, use it; if not, show honest-seam `"install gemini cli to enable"`. No breakage either way.

**OpenRouter** — public documented API, already integrated in Cycle 41's `get_openrouter_usage()`:
```
GET https://openrouter.ai/api/v1/key
Authorization: Bearer <api key>

→ {"data": {"usage_daily": 0.00, "usage_weekly": 0.00, "usage_monthly": 0.00114,
            "limit": null, "limit_remaining": null,
            "is_free_tier": true, "usage": 0.00162}}
```

Free tier: **50 req/day** baseline, **200 req/day** if ≥ $10 credit purchased. We already count today's dispatches from audit.jsonl (Cycle 41's `_read_dispatch_turns()`). The gap in Cycle 41 was cosmetic — we return counts but the widget doesn't render a percentage bar. Cycle 42 closes that.

---

## Scope

**In:**
- `webapi.get_claude_quota()` — new; calls `/api/oauth/usage`; in-memory TTL cache (180s)
- `webapi.get_gemini_quota()` — new; conditional on `~/.gemini/oauth_creds.json`; honest-seam on absence
- Enhance `webapi.get_openrouter_usage()` to include a computed `pct_used*` field (backend-computed, so the widget doesn't have to redo the arithmetic)
- Two new routes: `GET /kage/claude-quota`, `GET /kage/gemini-quota`
- Cockpit widget: new `PLAN QUOTA` section with percentage bars + countdown timers (Antigravity-Panel-style layout); existing `Model limits` (Cycle 41) stays, kept visually distinct
- Fail-loud/honest-seam on every unavailable path — missing token, network error, 429, expired token

**No config surface (explicit).** Cycle 42 introduces NO new keys in `~/.kage/config.json`. TTLs (`_QUOTA_TTL_SEC_OK`, `_QUOTA_TTL_SEC_ERROR`) are module-level constants; `_CLAUDE_UA` is a module-level constant probed at build time; the widget cannot be disabled (its honest-seam handles all failure modes). Intentional — a config surface adds moving parts before we know what would ever need tuning. Upgrade path: if a user genuinely needs a knob (e.g. slower polling on metered networks), add it then, not preemptively.

**`kage status` intentionally untouched (v10 NN5).** Quota % does NOT surface in `kage status` output. Rationale: `kage status` is a lightweight snapshot for CLI use; the cockpit widget is the canonical quota-% surface. Adding it in two places is drift risk. If a user genuinely needs quota % from the CLI, wire it as a follow-up (e.g. `kage quota` command).

**`kage doctor` UA-staleness tripwire — deferred (v10 NN4).** A one-liner check (`kage doctor` verifies `_CLAUDE_UA` matches `claude --version` output) would catch silent 429s after a Claude Code auto-update. Named here for future cycle; NOT built in Cycle 42 to keep this cycle bounded. Meanwhile the ponytail on `_CLAUDE_UA` already documents the upgrade path (`~/.claude/version` runtime read).

**Out:**
- Parsing `~/.claude/projects/*.jsonl` transcripts (Cycle 40's approach — retired for this widget slot; still has independent value for per-project drill-down if we ever want that)
- Scraping claude.ai cookies from Chrome's SQLite (fragile, deferred)
- Anthropic Admin API (requires org-level admin key, not applicable to consumer plans)
- Antigravity Panel local gRPC integration (fragile, version-fragile schema; we get the same Claude number via OAuth without depending on the IDE running)
- Persistent quota history / time series (this is a live readout; time series is a separate cycle)
- Cost-in-dollars fabrication (only OpenRouter has real $, shown as-is from the API)
- Automatic Gemini token refresh (ponytail: on expiry we return honest-seam, user re-auths via gemini-cli)

**Step 0 — VERIFY BEFORE ANY CODE (5-minute probe, standalone script):**

Same discipline as Cycle 40's Tier 2. A tiny standalone script that:
1. Reads the `Claude Code-credentials` keychain entry via `security find-generic-password -w`
2. Tries both raw-string and JSON-envelope forms for the token
3. Calls `/api/oauth/usage` with each header combo (correct UA, wrong UA to confirm 429)
4. Prints **full response bodies** (NOT truncated) so we distinguish "auth failed" from "auth OK but wrong endpoint" from "endpoint moved"
5. If `~/.gemini/oauth_creds.json` exists (unlikely on Chirag's machine today — gemini-cli not installed), print the file **as-is** and confirm the unit of `expiry_date` (ms since epoch vs seconds vs ISO string) — the pitch currently assumes ms; a Gemini CLI version change could break this silently.
6. Print the installed Claude Code CLI version (e.g. `claude --version`). Pitch is pre-committed to `2.1.146` (probed 2026-07-23 on Chirag's machine). If the installed version has drifted since then, edit `_CLAUDE_UA` in `webapi.py` to `claude-code/<actual-version>` BEFORE writing code — wrong UA = 429. Output format is `X.Y.Z (Claude Code)`; if automating the parse, use `.split()[0]`.

Four outcomes:
- **✅ 200 with expected schema** → build Cycle 42 as designed.
- **⚠ 401/403** → token isn't valid for consumer usage endpoint; check for an alternate token shape or defer Claude to a follow-up.
- **⚠ 200 with different schema** → community docs are stale; adjust field mapping.
- **❌ Endpoint gone / 404** → Anthropic walled it off; ship OpenRouter + Gemini only, honest-seam for Claude.

The pitch itself does NOT commit to a specific outcome — code writing waits on the probe result.

---

## Design

### `webapi.get_claude_quota()`

```python
_QUOTA_CACHE: dict[str, tuple[float, dict]] = {}   # ponytail: in-memory,
    # lost on `kage serve` restart. Ceiling: cockpit shows "loading" for one
    # cycle after restart while first fetch runs. Upgrade path: persist to
    # ~/.kage/state/quota.json with the same TTL check.
    # ponytail: no lock — `serve.py` is ThreadingHTTPServer, so two cockpit
    # polls landing within the same millisecond on an empty cache BOTH fetch
    # Anthropic (double round trip, both results stored, last-write-wins).
    # Accepted ceiling: cost is one redundant fetch per ~180s worst case, and
    # only if two polls collide exactly at cache-miss. Upgrade path: wrap
    # `_cached` in a per-key `threading.Lock`, or use a `functools.lru_cache`
    # variant with built-in single-flight.
_QUOTA_TTL_SEC_OK = 180        # matches research-safe polling window for success
_QUOTA_TTL_SEC_ERROR = 30      # transient network glitch shouldn't lock cockpit
                               # into 3 min of "unavailable"; 30s covers a 429
                               # backoff or a wifi reconnect without hammering
_CLAUDE_UA = "claude-code/2.1.146"   # ponytail: pinned string, probed on
    # Chirag's machine 2026-07-23 via `claude --version` (installed = 2.1.146).
    # UA enforcement was relaxed as of 2026-07-23 probe (wrong UA returned 200);
    # we still send a correct UA for honest identification and future-proofing.
    # Ceiling: installed Claude Code CLI drifts and Anthropic re-enables UA
    # enforcement → silent failures. Upgrade path: read the actual installed
    # Claude Code version from `~/.claude/version` or similar and format the
    # UA at call time.

def _cached(key: str, compute):
    # ponytail: cache key is provider-only, not identity-scoped. Ceiling: after
    # `kage identity switch`, cockpit shows the PREVIOUS identity's quota for
    # up to TTL. Acceptable today (Chirag has one Claude account); upgrade
    # path: include the resolved identity id in the key, OR invalidate
    # _QUOTA_CACHE from identity.switch(). Split TTL (ok=180s, error=30s) means
    # a transient failure recovers ~6× faster than a success re-fetches — right
    # tradeoff because a stale success is safe (a number a bit old) but a
    # stale error is user-facing "broken" state.
    now = time.time()
    hit = _QUOTA_CACHE.get(key)
    if hit:
        ttl = _QUOTA_TTL_SEC_OK if hit[1].get("available") else _QUOTA_TTL_SEC_ERROR
        if now - hit[0] < ttl:
            return hit[1]
    value = compute()
    _QUOTA_CACHE[key] = (now, value)
    return value

def _claude_oauth_token() -> str | None:
    """Read the Claude Code OAuth token from macOS keychain. Never raises —
    cockpit fetches once on load; a missing token is a normal, expected state.

    ponytail: undocumented keychain item name and undocumented endpoint (see
    get_claude_quota). Ceiling: Anthropic renames the item or removes the
    endpoint → all callers return honest-seam. Upgrade path: watch for a public
    Anthropic quota API and swap the fetcher body.
    """
    try:
        raw = subprocess.check_output(
            ["security", "find-generic-password", "-s", "Claude Code-credentials", "-w"],
            stderr=subprocess.DEVNULL, timeout=3,
        ).decode().strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        return None
    # Step 0 probe (2026-07-23): actual structure is
    # {"claudeAiOauth": {"accessToken": "sk-ant-oat01-..."}, "organizationUuid": ..., "mcpOAuth": ...}
    # Fall-through chain handles flat {"accessToken"} / {"access_token"} if structure ever changes
    try:
        parsed = json.loads(raw)
        return (
            parsed.get("claudeAiOauth", {}).get("accessToken")
            or parsed.get("accessToken")
            or parsed.get("access_token")
            or raw
        )
    except (json.JSONDecodeError, TypeError):
        return raw

def get_claude_quota() -> dict:
    def _fetch():
        token = _claude_oauth_token()
        if not token:
            return {"available": False, "reason": "no Claude Code OAuth token (run: claude login)"}
        try:
            resp = _http._get(
                "https://api.anthropic.com/api/oauth/usage",
                headers={
                    "Authorization": f"Bearer {token}",
                    "anthropic-beta": "oauth-2025-04-20",
                    "User-Agent": _CLAUDE_UA,   # verified in Step 0
                },
                timeout=10,
            )
            data = json.loads(resp)
            result = {
                "available": True,
                "five_hour": data.get("five_hour"),
                "seven_day": data.get("seven_day"),
                "seven_day_opus": data.get("seven_day_opus"),
                "seven_day_sonnet": data.get("seven_day_sonnet"),
                "fetched_at": time.time(),
            }
            _write_audit({"type": "quota_check", "provider": "claude", "outcome": "ok", "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return result
        except HTTPError as exc:
            _write_audit({"type": "quota_check", "provider": "claude", "outcome": "error", "reason": f"HTTP {exc.code}", "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return {"available": False, "reason": f"HTTP {exc.code}"}
        except URLError as exc:
            _write_audit({"type": "quota_check", "provider": "claude", "outcome": "error", "reason": f"network: {exc.reason!s}", "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return {"available": False, "reason": f"network: {exc.reason!s}"}
        except Exception as exc:
            _write_audit({"type": "quota_check", "provider": "claude", "outcome": "error", "reason": str(exc), "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return {"available": False, "reason": str(exc)}
    return _cached("claude", _fetch)
```

`_CLAUDE_UA` is a module-level constant set from the probe result. Single source of truth. `_write_audit` is the existing helper — precedent set by [`claude_usage.py:7`](../src/kage/claude_usage.py#L7) which uses the canonical import `from kage.privacy import _write_audit`. Copy that exact line into `webapi.py`; do NOT invent a new writer.

### `webapi.get_gemini_quota()`

```python
def _gemini_oauth_token() -> tuple[str | None, str | None]:
    """Return (token, reason). Exactly one is non-None. Never raises.

    ponytail: `expiry_date` unit is ASSUMED to be milliseconds since epoch —
    Step 0 probe MUST verify the actual field type on Chirag's installed
    gemini-cli version before this ships. If it's seconds or an ISO string, the
    comparison below silently misfires. Upgrade path: probe once, then
    hard-code the unit; long-term, key on the observed type.
    """
    path = Path.home() / ".gemini" / "oauth_creds.json"
    if not path.exists():
        return None, "no Gemini CLI OAuth token — install gemini-cli and run `gemini-cli auth login`"
    try:
        raw = path.read_text()
    except PermissionError:
        return None, "cannot read ~/.gemini/oauth_creds.json (permission denied)"
    except OSError as exc:
        return None, f"cannot read ~/.gemini/oauth_creds.json ({exc})"
    try:
        creds = json.loads(raw)
    except json.JSONDecodeError:
        return None, "~/.gemini/oauth_creds.json is not valid JSON (re-auth with gemini-cli)"
    # ponytail: no refresh — expired token returns honest-seam, user re-auths
    # via `gemini-cli auth login`. Upgrade: refresh via Google OAuth using the
    # client credentials extracted from the Gemini CLI package.
    if creds.get("expiry_date", 0) < int(time.time() * 1000):
        return None, "Gemini CLI OAuth token expired (re-auth: `gemini-cli auth login`)"
    token = creds.get("access_token")
    if not token:
        return None, "~/.gemini/oauth_creds.json missing access_token field (schema drift?)"
    return token, None

def get_gemini_quota() -> dict:
    def _fetch():
        token, reason = _gemini_oauth_token()
        if not token:
            _write_audit({"type": "quota_check", "provider": "gemini", "outcome": "error", "reason": reason, "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return {"available": False, "reason": reason}
        try:
            resp = _http._post_json(
                "https://cloudcode-pa.googleapis.com/v1internal:retrieveUserQuota",
                payload={},
                headers={"Authorization": f"Bearer {token}"},
                timeout=10,
            )
            result = {
                "available": True,
                "quotas": resp.get("quotas", []),
                "fetched_at": time.time(),
            }
            _write_audit({"type": "quota_check", "provider": "gemini", "outcome": "ok", "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return result
        except HTTPError as exc:
            _write_audit({"type": "quota_check", "provider": "gemini", "outcome": "error", "reason": f"HTTP {exc.code}", "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return {"available": False, "reason": f"HTTP {exc.code}"}
        except URLError as exc:
            _write_audit({"type": "quota_check", "provider": "gemini", "outcome": "error", "reason": f"network: {exc.reason!s}", "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return {"available": False, "reason": f"network: {exc.reason!s}"}
        except Exception as exc:
            _write_audit({"type": "quota_check", "provider": "gemini", "outcome": "error", "reason": str(exc), "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return {"available": False, "reason": str(exc)}
    return _cached("gemini", _fetch)
```

Note: `kage.http._post_json` currently accepts a `timeout` arg (verified in [`http.py`](../src/kage/http.py)) — no signature change needed.

### `webapi.get_openrouter_usage()` — pct enhancement

Additive: keep existing fields, add computed pct where meaningful. `_FREE_TIER_REQ_CAP_PER_DAY` already exists at [`webapi.py:25`](../src/kage/webapi.py#L25) — **reuse it, do not redeclare**.

```python
# after building result{} in the existing function, before return:
if is_free_tier and _FREE_TIER_REQ_CAP_PER_DAY:
    result["pct_used_today"] = round(100 * req_today / _FREE_TIER_REQ_CAP_PER_DAY)
elif result.get("limit"):
    used = result["limit"] - (result.get("limit_remaining") or 0)
    result["pct_used"] = round(100 * used / result["limit"])
```

No other change. Cycle 41's tests continue to pass; new tests cover the two branches.

### `serve.py` routes

Two new `elif` clauses in `do_GET`, same auth guard as siblings ([`serve.py:90+`](../src/kage/serve.py#L90)):

```python
elif path == "/kage/claude-quota":
    self._send_json(200, webapi.get_claude_quota())
    return
elif path == "/kage/gemini-quota":
    self._send_json(200, webapi.get_gemini_quota())
    return
```

### `cockpit.html` widget

New section `PLAN QUOTA` placed **directly above** the existing `Model limits` section (real DOM label at [`cockpit.html:754`](../src/kage/static/cockpit.html#L754) — `<span class="lbl">Model limits</span>` with sub-labels "kage's own dispatches" + "your total Claude Code activity"). **Do not conflate.** `Model limits` numbers = call counts (Cycle 41 dispatch counts + Cycle 40 Claude Code transcript tallies). Cycle 42's numbers = plan quota consumed across ALL surfaces. Distinct semantics, distinct labels. (v10 NB1 correction — earlier pitch prose invented a "DISPATCH COUNTS" section name that doesn't exist in the DOM.)

**Fetch cadence: fetch-once-on-load, matching the existing `openrouter-usage-line` widget at [`cockpit.html:1361`](../src/kage/static/cockpit.html#L1361)** (which does NOT `setInterval`). The 180s in-memory cache in `webapi.py` handles the case where the user reloads the cockpit page frequently — a reload triggers a fetch, the cache returns instantly if warm. Manual refresh via reload is the intentional interaction model; do NOT add `setInterval(N)`. (v9 F6 — earlier prose in this pitch inaccurately claimed "cockpit polls every ~10s"; that was wrong.)

```
┌─ PLAN QUOTA ──────────────────────────────────┐
│  claude       [████████░░]  42%  · resets 4h 23m│
│  claude 7d    [█░░░░░░░░░]   7%  · resets 3d 5h │
│  gemini flash [███████░░░]  82%  · resets 14h   │
│  openrouter   [█░░░░░░░░░]   6% today  · 3/50 req│
└────────────────────────────────────────────────┘

┌─ Model limits ────────  SESS  WK  TOTAL ───┐
│  (Cycle 41, unchanged)                         │
└────────────────────────────────────────────────┘
```

**Graceful-degrade spec (concrete, not prose):** every provider row renders regardless of `available`. When `available: false`:
- Row DOM element gets class `quota-row quota-row--unavailable`. Note: this class does NOT exist in `cockpit.html` today (verified by grep 2026-07-21 during cold review — do NOT waste time searching). Add a new rule in the existing `<style>` block: `.quota-row--unavailable { opacity: 0.55; color: var(--muted); }`. The `--muted` CSS variable already exists (cockpit stylesheet, ~line 13) — reuse it.
- Bar is replaced by an em-dash placeholder (`—`), NOT a 0% bar (which would misread as "empty quota")
- Reason string is truncated client-side to 60 chars with `…` suffix if longer, then rendered in the countdown slot (where a countdown would otherwise go)
- Full untruncated reason goes in the `title=` attribute so hover shows it

Countdown formatting: `HHh MMm` under 24h, `Dd HHh` beyond. Recomputed client-side from `resets_at` on each render. `resets_at` is UTC ISO 8601; compute `delta = new Date(resets_at) - Date.now()` (delta is in ms, timezone-invariant). When `delta ≤ 0` OR `delta < 60000` (less than 1 minute), show `—` rather than `0h 0m` (v11 NN5). When `resets_at` is null, show `—` (never a negative duration, never "NaN").

Partial-availability layout: if Claude row is `available: true` and Gemini row is `available: false`, both rows still render at full width; the unavailable row's greyed-out styling makes the state visually distinct from the healthy row. The section is never collapsed or hidden — invisibility would be worse than an honest greyed row.

**OpenRouter co-existence (v11 NN4 — explicit):** The new PLAN QUOTA section adds an `openrouter` percentage-bar row showing req % of daily cap (free tier) or spend % of limit (paid). The existing `openrouter-usage-line` widget at `cockpit.html:1361` (inside `Model limits`) shows the raw req-count seam line and dollar spend text — it is **NOT retired** by Cycle 42. Both can coexist: PLAN QUOTA = at-a-glance %, `openrouter-usage-line` = raw numbers. Do NOT remove or stub out the existing `openrouter-usage-line` widget.

---

## Files changed

- [`src/kage/webapi.py`](../src/kage/webapi.py) — add imports (`import time`, `import subprocess`, `from pathlib import Path`, `from urllib.error import HTTPError, URLError`, `from kage.privacy import _write_audit` — verify each against current imports before writing, some may already be present); `_QUOTA_CACHE`, `_QUOTA_TTL_SEC_OK`, `_QUOTA_TTL_SEC_ERROR`, `_CLAUDE_UA`, `_cached()`, `_claude_oauth_token()`, `_gemini_oauth_token()`, `get_claude_quota()`, `get_gemini_quota()`; enhance `get_openrouter_usage()` with pct fields (reuse existing `_FREE_TIER_REQ_CAP_PER_DAY`)
- [`src/kage/serve.py`](../src/kage/serve.py) — two new `elif` routes in `do_GET`
- [`src/kage/static/cockpit.html`](../src/kage/static/cockpit.html) — (a) new `PLAN QUOTA` section rendering bars + countdowns from three endpoints, placed directly above the existing `Model limits` section at line 754; (b) **update the seam text at line 770** which currently reads `"counts from cloud calls · Pro-plan quota only via Tier 2 · see cycle 40"` (v10 NN3 — this line will directly contradict Cycle 42's PLAN QUOTA row; either delete the seam or reword to `"counts from cloud calls · plan-quota % now above · see cycle 42"`); (c) new `.quota-row--unavailable` CSS rule in the `<style>` block reusing `--muted` var
- [`tests/test_webapi.py`](../tests/test_webapi.py) — new tests for the three fetchers + cache behavior + pct enhancement
- [`tests/test_serve.py`](../tests/test_serve.py) — new route auth + payload passthrough tests
- [`tests/conftest.py`](../tests/conftest.py) — (a) new autouse fixture clearing `webapi._QUOTA_CACHE`; (b) **promote the full `webapi_home` fixture from `tests/test_webapi.py:25–47` to `conftest.py`** verbatim, adding only one line: `monkeypatch.setattr(webapi, "_write_audit", lambda r: None)` (v11 B2 — `_write_audit` uses `runtime.config.audit_path`, not `KAGE_HOME`); (c) add imports `import json`, `from kage import runtime, webapi`, `from kage.store import Store` at conftest module top (v12 J — the full fixture body needs these, unlike the stripped-down version the pitch previously spec'd). Correspondingly **remove** the `def webapi_home` block from `test_webapi.py` lines 24–47 — one definition, conftest auto-discovered by pytest. See the exact code block in the Tests section
- [`docs/cycle-40-real-usage-tracking.md`](cycle-40-real-usage-tracking.md) — banner: `[Widget slot RETIRED — replaced by cycle-42's OAuth path. Transcript-parsing code (claude_usage.py + get_claude_usage_summary + /kage/claude-usage) remains shipped; per-project drill-down would be a separate future cycle.]` **Apply in the SAME commit as the Cycle 42 code, not a follow-up — the retirement decision and the replacement must land atomically to avoid two competing pitches sitting in `docs/` at once.**
- [`README.md`](../README.md) — bump `Current state — v0.39.0` at line 22 → `v0.42.0`; update the Cycle 42 row at line 456 (currently `[proposed, not started]`) to shipped with a one-line summary; **also update the file-tree entries at lines 613 and 616** which carry the same `[proposed, not started]` status text (v9 F4); **also flip line 455's Cycle 40 row** from `IN PROGRESS — ... cockpit widget wiring pending` to `SHIPPED — transcript ingestion + /kage/claude-usage; widget slot retired to Cycle 42` (v10 NN2 — the widget wiring Cycle 40 originally planned is now Cycle 42's; leaving line 455 as-is contradicts the ship state)
- [`CLAUDE.md`](../CLAUDE.md) — bump last-updated line 5 header from "through Cycle 39" to "through Cycle 42" with dotted-hotfix chain updated; update the "Current implemented surface (through Cycle 34, v0.34.0)" bullet-list header at line 63 to "through Cycle 42, v0.42.0" and append Cycles 35–42 bullets. Precedent commit `d78bb5c` ("docs: sync README + CLAUDE.md through Cycle 34") explicitly touched CLAUDE.md alongside README — v9 blocker B1 caught the omission
- [`CHANGELOG.md`](../CHANGELOG.md) — **catch up 0.29 → 0.42 inline** (Chirag's call 2026-07-23). Last entry is `[0.29.0]`. Enumerate exact version→cycle mapping from `git log` + `docs/cycle-N-*.md` before writing. **Approximate expected set (verify at write time):** `[0.29.1]` num-ctx hotfix, `[0.30.1]` cost-aware routing, `[0.30.2]` injection guardrail, `[0.30.3]` scout→librarian fail-loud, `[0.31.0]` warm-context tier, `[0.32.0]` chat face, `[0.33.0]` websearch, `[0.33.1]` arm-trust hotfix, `[0.34.0]` FM triage, `[0.35.0]` monitor pause/resume, `[0.36.0]` cockpit wiring, `[0.37.0]` fail-loud cleanup, `[0.39.0]` Antigravity launcher, `[0.42.0]` this cycle. That's **~14 entries** (13 backfill + 0.42.0). Cycles 38 and 41 have no version bumps (38 is `[proposed, not started]` per README, 41 was inline non-doc work). Cycle 40 partial ship folded into 0.42.0 — no separate 0.40.0 entry
- [`pyproject.toml`](../pyproject.toml) — bump version `0.34.0` → `0.42.0` (single-string field)
- [`src/kage/__init__.py`](../src/kage/__init__.py) — bump `__version__ = "0.11.0"` → `"0.42.0"` (v8 blocker B3 + v9 F1; canonical Python version site, 25 versions stale)
- [`uv.lock`](../uv.lock) — regenerate via `uv lock` after pyproject bump; the kage package's `version = "0.34.0"` at ~line 2152 needs to update automatically (v8 blocker B4). Do NOT hand-edit; run `uv lock` (added to Rollout as an explicit step)
- [`src/kage/engine.py`](../src/kage/engine.py) — bump `User-Agent: "kage/0.32"` at line 126 → `"kage/0.42"` (v9 F2 — stale UA on an existing egress site; touch in same commit since we're already bumping version metadata)
- [`src/kage/http.py`](../src/kage/http.py) — bump `User-Agent: "kage/0.5"` at lines 19 and 30 → `"kage/0.42"` (v9 F2 — stale UA in the shared HTTP helper; Cycle 42's Gemini call egresses via this path with no header override, so this touch is de-facto required to avoid shipping stale UA to Google)

---

## Tests (planned before writing)

1. `test_get_claude_quota_unavailable_when_no_token` — patch `_claude_oauth_token` to return None → `{"available": False, "reason": ...}`
2. `test_get_claude_quota_parses_oauth_response` — patch `_http._get` to return canned JSON → 5h/7d fields flow through
3. `test_get_claude_quota_unwraps_json_envelope_token` — keychain returns `{"claudeAiOauth": {"accessToken": "..."}}` (actual structure, Step 0 probe 2026-07-23) → nested token extracted correctly; also test flat `{"accessToken": "..."}` fallback shape
4. `test_get_claude_quota_returns_reason_on_http_error` — patched `_http._get` raises `HTTPError` → `{"available": False, "reason": "HTTP 429"}`. Note: `urllib.error.HTTPError.__init__` requires five positional args `(url, code, msg, hdrs, fp)` — the test needs a small factory (e.g. `HTTPError("https://…", 429, "Too Many Requests", {}, None)`), NOT `HTTPError(429)`.
5. `test_get_claude_quota_caches_within_ttl` — call twice inside 180s → `_http._get` invoked exactly once
6. `test_get_claude_quota_refetches_after_ttl` — patch `time.time` to advance past 180s → second call re-invokes
7. `test_get_gemini_quota_unavailable_when_no_creds_file` — monkeypatch `Path.home()` to point at a tmp dir with no `.gemini/` subdir (signature-invariant — exercises the real `_gemini_oauth_token` function, so if its `(token, reason)` tuple shape changes again the test still holds). Do NOT patch `_gemini_oauth_token` directly — that would couple the test to the tuple shape and give false confidence.
8. `test_get_gemini_quota_unavailable_when_token_expired` — creds present, `expiry_date` in past → honest-seam
9. `test_get_gemini_quota_parses_retrieveUserQuota_response` — patched HTTP → `quotas` list flows through
10. `test_get_openrouter_usage_computes_pct_used_today_free_tier` — 25 dispatches today, cap=50 → `pct_used_today == 50`
11. `test_get_openrouter_usage_computes_pct_used_paid_tier` — limit=100, limit_remaining=25 → `pct_used == 75`
12. `test_get_openrouter_usage_omits_pct_when_no_limit_and_paid` — paid tier + `limit: None` → neither pct field present
13. `test_serve_claude_quota_route_returns_webapi_result`
14. `test_serve_claude_quota_requires_auth`
15. `test_serve_gemini_quota_route_returns_webapi_result`

Test count target: **1149 → ~1164** (+15 tests). Baseline verified 2026-07-21 via `grep -c "^def test_" tests/*.py`. (v1/v2/v3 quoted 1245/1249 respectively — both were wrong; v4 corrects to the actual count on this branch.)

**Time-patching convention (for tests #5, #6):** `test_webapi.py` has no existing time-patching pattern to copy. Use pytest's `monkeypatch`. **CRITICAL: every quota test (in both `test_webapi.py` and `test_serve.py`) must accept the `webapi_home` fixture** — without it, `_write_audit` writes to Chirag's real `~/.kage/audit.jsonl` and contaminates dev data. `webapi_home` is promoted to `conftest.py` in this cycle (v10 NB2) so both test files can consume it. **The promoted `webapi_home` fixture MUST include `monkeypatch.setattr(webapi, "_write_audit", lambda r: None)` — `_write_audit` from `kage.privacy` uses `runtime.config.audit_path`, which `KAGE_HOME` patching does NOT redirect; without this line the audit contamination bug persists regardless of `webapi_home` being used (v11 B2).** (v9 F8 + K):
```python
def test_get_claude_quota_caches_within_ttl(monkeypatch, webapi_home):  # webapi_home REQUIRED
    calls = []
    monkeypatch.setattr(webapi._http, "_get", lambda *a, **kw: (calls.append(1), '{"five_hour": {...}}')[1])
    fake_now = [1000.0]
    monkeypatch.setattr(webapi.time, "time", lambda: fake_now[0])
    # _QUOTA_CACHE cleared automatically by autouse _reset_quota_cache fixture (see conftest.py block below)
    webapi.get_claude_quota()
    fake_now[0] = 1100.0   # +100s, inside TTL
    webapi.get_claude_quota()
    assert len(calls) == 1
```
This monkeypatch target (`webapi.time`) requires the `import time` fix in Files-changed above; without it there is no `webapi.time` attribute to patch. **`webapi_home` handles on-disk state; `_reset_quota_cache` autouse fixture handles in-memory state — both are required.**

**Cache-hygiene fixture (required, add to `tests/conftest.py`):** the module-level `_QUOTA_CACHE` dict persists across tests otherwise. Mirror the existing `context._server_bind` reset precedent already in `conftest.py` — including its convention of importing at module top, not inside the fixture. The full conftest additions (v12 J fix — previous code block was a stripped-down fiction; actual body must match the real `test_webapi.py:25–47` fixture exactly):
```python
# at conftest.py module top — add these alongside the existing `import pytest` and `from kage import context`:
import json
from kage import runtime, webapi
from kage.store import Store

# alongside the existing `_server_bind` fixture:
@pytest.fixture(autouse=True)
def _reset_quota_cache():
    webapi._QUOTA_CACHE.clear()
    yield
    webapi._QUOTA_CACHE.clear()

# PROMOTED from test_webapi.py:25–47 (v10 NB2) — delete that definition from test_webapi.py after adding here
# Full body copied verbatim; only addition is the _write_audit patch (v11 B2)
@pytest.fixture
def webapi_home(tmp_path, monkeypatch):
    home = tmp_path / "kage_home"
    memory_dir = home / "memory"
    index_dir = home / "indexes"
    memory_dir.mkdir(parents=True)
    index_dir.mkdir(parents=True)
    db_path = index_dir / "kage.db"
    config_path = home / "config.json"
    config_path.write_text(json.dumps({}))
    store = Store(db_path)
    store.init_schema()
    monkeypatch.setattr(runtime, "store", store)
    monkeypatch.setattr(webapi, "KAGE_HOME", home)
    monkeypatch.setattr(webapi, "MEMORY_DIR", memory_dir)
    monkeypatch.setattr(webapi, "INDEX_DIR", index_dir)
    monkeypatch.setattr(webapi, "DB_PATH", db_path)
    monkeypatch.setattr(webapi, "CONFIG_PATH", config_path)
    monkeypatch.setattr(webapi, "_write_audit", lambda r: None)  # v11 B2: _write_audit uses runtime.config.audit_path, not KAGE_HOME
    return {
        "home": home,
        "memory_dir": memory_dir,
        "db_path": db_path,
        "store": store
    }
```
Pick `_reset_quota_cache` as autouse (not per-test `.clear()`) — one fixture avoids drift. Note: autouse runs for all ~1149 existing tests; `webapi_home` is opt-in per test. The `_write_audit` patch is load-bearing: without it, quota-test audit writes hit Chirag's real `~/.kage/audit.jsonl`.

---

## Egress & security

Two new outbound HTTP calls (OpenRouter already existed since Cycle 41), all sending only the user's own OAuth token / API key back to the vendor that issued it:

- `api.anthropic.com/api/oauth/usage` — token that Anthropic already knows *(NEW)*
- `cloudcode-pa.googleapis.com/v1internal:retrieveUserQuota` — token that Google already knows *(NEW)*
- `openrouter.ai/api/v1/key` — already existed (Cycle 41 unchanged; token-only egress, same exemption pattern)

**No user memory content, no prompts, no PII of any third party crosses these seams.** The two-pass privacy gate (Cycle 27) is legitimately not applicable — the gate exists to catch memory-content leakage; these calls carry no memory content. The pattern matches the existing OpenRouter site at [`webapi.py:86`](../src/kage/webapi.py#L86), which sends only an API key and has no `gate.two_pass_gate()` call — Cycle 42's two new sites follow that established precedent.

Egress observability still matters: emit one `audit.jsonl` line per quota fetch (`type: quota_check`, `provider`, `outcome: ok|error`, `ts`) via the existing `_write_audit` helper. Canonical import (copy verbatim from [`claude_usage.py:7`](../src/kage/claude_usage.py#L7)): `from kage.privacy import _write_audit`. Do NOT invent a new writer or schema.

Confirming this is legitimate gate exemption (per cold-review checklist): the *only* payload leaving the machine is a token the vendor issued. If the token were somehow tampered to include memory content, the tamper would be visible in the token string itself — which is not the threat model here (attacker with local file access already has everything).

**Anthropic ToS — accepted risk.** The Claude endpoint (`/api/oauth/usage`) is undocumented. Anthropic's ToS generally prohibit reverse-engineered API access. Cycle 42 accepts this risk on the following rationale: (a) the endpoint is the same one Claude Code CLI (a first-party Anthropic tool) calls; (b) we hit it with the same Pro-plan OAuth token that Claude Code was issued to Chirag's account; (c) we send a `claude-code/<version>` User-Agent that identifies the traffic honestly rather than impersonating a different client; (d) we observe safe polling cadence (180s cache). If Anthropic asks us to stop, we stop. Documented here so Chirag has the argument on hand.

**Audit-payload safety invariant.** The `reason` field in every `quota_check` audit line MUST be a short, sanitized string (HTTP status code, network reason text via `!s` formatting, or a curated `_gemini_oauth_token` reason). NEVER pass a raw `str(exc)` from an exception whose message could echo request context — the outer `except Exception` fallback branch is the risk site. Today, urllib exceptions don't include headers in their string form, but a future library change could. If a new exception type is added to the catch, verify its `str()` output before shipping.

---

## Invariant enumeration

**Egress site count.** Independent grep on 2026-07-21 established the true pre-Cycle-42 baseline (the "13" figure quoted in v1 of this pitch undercounted direct-urllib call sites — corrected here):

- **`_http._get` (10 sites):** [`arms.py:239`](../src/kage/arms.py#L239), [`arms.py:462`](../src/kage/arms.py#L462), [`scout.py:125`](../src/kage/scout.py#L125), [`scout.py:146`](../src/kage/scout.py#L146), [`scout.py:168`](../src/kage/scout.py#L168), [`scout.py:184`](../src/kage/scout.py#L184), [`scout.py:206`](../src/kage/scout.py#L206), [`scout.py:432`](../src/kage/scout.py#L432), [`scout.py:444`](../src/kage/scout.py#L444), [`webapi.py:86`](../src/kage/webapi.py#L86)
- **`_http._post_json` (2 sites):** [`cli.py:390`](../src/kage/cli.py#L390), [`guard.py:157`](../src/kage/guard.py#L157)
- **Direct `urllib.request.urlopen` (5 sites):** [`arms.py:57`](../src/kage/arms.py#L57), [`embed.py:38`](../src/kage/embed.py#L38), [`monitor.py:251`](../src/kage/monitor.py#L251), [`engine.py:128`](../src/kage/engine.py#L128), [`cli.py:1044`](../src/kage/cli.py#L1044) — of these, `monitor.py:251` and `engine.py:128` hit `localhost` (Ollama) and are legitimate local-only sites; the other three go to public destinations and should be verified per site during review.

**Pre-Cycle-42 baseline: 17 outbound HTTP call sites.**

**This pitch adds 2 more egress sites:**
- `webapi._http._get` → `api.anthropic.com/api/oauth/usage`
- `webapi._http._post_json` → `cloudcode-pa.googleapis.com/v1internal:retrieveUserQuota`
- (OpenRouter GET at `webapi.py:86` is not new — existed since Cycle 41)

**Total after Cycle 42: 17 → 19 egress call sites** (2 new; OpenRouter already counted).

Cold reviewer **MUST independently re-run** BOTH regexes (`_http\._(get|post_json)` AND `urllib\.request\.urlopen`) — do not skip the second one; the pre-v2 count did, and that's exactly the miss the Invariant Enumeration Rule (Cycle 28.1) exists to catch. The reviewer re-running the grep is the load-bearing step, not the pitch's own count.

**Neither new site routes user memory or prompt content** — confirmed by inspection of the function bodies above. If a future change adds any user data to these calls, that change MUST route through `gate.two_pass_gate()`. Load-bearing invariant.

---

## Rollout order

1. PLAN (this doc, cloud) — v13 drafted after 11 cold reviews; Step 0 probe findings applied
2. **Cold review this pitch (subagent)** — REQUIRED before Step 0; keep reviewing until Chirag explicitly says "start execution" (standing rule 2026-07-23) ✅ DONE (12 cold reviews total)
3. **Step 0 probe** ✅ DONE (2026-07-23) — keychain readable, HTTP 200 with correct schema, Gemini absent (honest-seam path confirmed). Two pitch fixes applied: token extraction (K2) + UA note (K3).
4. ~~If probe passes → proceed. If it fails → revise pitch, re-review.~~ ✅ Probe passed.
5. WRITE code (local via `kage ask`, one function at a time — **start by bumping `http.py` lines 19 and 30 from `kage/0.5` → `kage/0.42` and `engine.py` line 126 from `kage/0.32` → `kage/0.42`** (v11 B3 — the Gemini call egresses through `http.py`; leaving UA stale during code-writing means real calls use the wrong UA even though tests pass via monkeypatch), then `_cached`, `_claude_oauth_token`, `get_claude_quota`, then Gemini, then OpenRouter enhancement, then serve routes, then cockpit)
5a. **MISTAKE LOG** — record every cloud correction of local's Step 5 output via `kage remember --project kage-corrections` (CLAUDE.md HARD GATE, v9 F5)
6. REVIEW code (cloud inline for the small helpers + serve routes + cockpit; **subagent cold review** for the two quota-fetch functions since they're a new egress class)
7. PLAN tests (cloud)
8. WRITE tests (local)
8a. **MISTAKE LOG** — record every cloud correction of local's Step 8 output via `kage remember --project kage-corrections` (v9 F5)
9. REVIEW tests (cloud inline; subagent cold review of the test set as a whole)
10. RUN tests (local — must be all green, ~1164 total)
11. Live-verify: reload cockpit; Claude bar should show a percentage close to Antigravity Panel's; OpenRouter bar should show real % of 50 req/day; Gemini row should show honest-seam ("install gemini cli") since token not present
12. **Bump version metadata + regenerate lockfile:** update `pyproject.toml` (0.34.0 → 0.42.0), `src/kage/__init__.py` (0.11.0 → 0.42.0), then run `uv lock` to regenerate `uv.lock` (v8 blocker B4; do NOT hand-edit the lockfile)
13. **Consolidated subagent cold review** before commit
14. **Commit locally** — `git add` the **16 changed files**:
    - Code (5): `src/kage/webapi.py`, `src/kage/serve.py`, `src/kage/static/cockpit.html`, `src/kage/engine.py` (UA bump), `src/kage/http.py` (UA bump)
    - Version metadata (3): `pyproject.toml`, `src/kage/__init__.py`, `uv.lock`
    - Tests (3): `tests/test_webapi.py`, `tests/test_serve.py`, `tests/conftest.py`
    - Docs (5): `docs/cycle-40-real-usage-tracking.md`, `docs/cycle-42-oauth-quota-readouts.md`, `README.md`, `CHANGELOG.md`, `CLAUDE.md`

    One commit, not many. Message form matches immediate predecessors (Cycle 39, Cycle 40 `feat:` prefix + em-dash + `(Cycle N)`):

    `feat: OAuth quota readouts — Claude/Gemini/OpenRouter % (Cycle 42)`
15. Still no push per Kaggle post-deadline freeze memory

---

## Acceptance criteria

- Cockpit shows a `PLAN QUOTA` section, visually distinct from `Model limits`
- Claude row: `5h · X% · resets HHh MMm` AND `7d · Y% · resets Dd HHh`
- Gemini row: per-model bars (if token present), OR honest-seam "install gemini cli to enable" (if not) — both look intentional, neither looks broken
- OpenRouter row: `today N / 50 req (M% used)` for free tier, `$X.XX / $Y.YY (M% used)` for paid with limit set, `$X.XX today · no cap` for paid without limit
- Every "unavailable" state shows a specific reason string, never a spinner-forever, never a 0% bar
- Backend calls Anthropic/Google at most **once per 180s per provider** regardless of cockpit poll rate (in-memory cache)
- Each successful quota fetch emits one `audit.jsonl` line of `type: quota_check`
- 1149 → ~1164 tests, all green
- Cycle 40 doc has `[Widget slot RETIRED — replaced by cycle-42's OAuth path; transcript-parsing code stays shipped]` banner

---

## Cold-review checklist (for the subagent pass)

- [ ] Step 0 probe design covers all four outcomes (works / auth-fails / schema-changed / endpoint-gone); prints FULL response bodies, not truncated
- [ ] `_CLAUDE_UA` string is a documented single-source-of-truth constant; the 429 finding is referenced so a future reader knows *why* the UA matters
- [ ] `_QUOTA_TTL_SEC_OK = 180` and `_QUOTA_TTL_SEC_ERROR = 30` explicitly match the research's safe-polling recommendation; cockpit's fetch-once-on-load convention is preserved — no `setInterval` added; in-memory cache smooths manual page reloads (v11 NN1)
- [ ] Gemini path degrades honestly when `~/.gemini/` absent — no crash, no partial data, clear reason string
- [ ] Every new egress site sends ONLY the token to the vendor that issued it; two-pass gate exemption is documented, not silent
- [ ] Egress-site count grep independently re-run by reviewer; confirms +2 sites, not more, not fewer (Invariant Enumeration Rule)
- [ ] Audit-log line emitted per fetch — grep for existing `audit.jsonl` schemas first, don't invent a new one
- [ ] Widget cleanly separates PLAN QUOTA from Model limits — no visual collision, no ambiguity about what a number means
- [ ] `_gemini_oauth_token` documents the no-refresh ceiling with a `ponytail:` comment and names the upgrade path
- [ ] `get_openrouter_usage` enhancement is purely additive; Cycle 41's tests continue to pass; new tests cover both branches (free-tier req %, paid limit %) AND the "no pct field" case
- [ ] No dollar-value fabrication anywhere; OpenRouter's real `$` figures only
- [ ] Cycle 40 doc's widget slot marked RETIRED before Cycle 42 commits; shipped Cycle 40 transcript code (`claude_usage.py` + `get_claude_usage_summary` + `/kage/claude-usage`) left intact — do NOT delete or rewrite it
- [ ] `_FREE_TIER_REQ_CAP_PER_DAY` is REUSED from [`webapi.py:25`](../src/kage/webapi.py#L25), not redeclared
- [ ] `_write_audit` is REUSED (precedent: [`claude_usage.py:122`](../src/kage/claude_usage.py#L122)), not reinvented
- [ ] `from urllib.error import HTTPError` added to `webapi.py` imports (missing today; without it the `except HTTPError` clauses `NameError`)
- [ ] All four ponytail ceilings named (in-memory cache, pinned UA, split-TTL error caching, identity-insensitive cache key) with upgrade paths
- [ ] Split TTL implemented (`_QUOTA_TTL_SEC_OK=180`, `_QUOTA_TTL_SEC_ERROR=30`); `_cached` reads `hit[1].get("available")` (safe `.get`, not bracket access — an absent key should not raise `KeyError`) to choose TTL (v11 NN2)
- [ ] `_gemini_oauth_token` returns `(token, reason)` tuple — distinct reasons for missing / unreadable / corrupt / expired / schema-drift; NOT bare `except Exception`
- [ ] Time-patching tests monkey-patch `webapi.time.time` (requires `import time` at module level); `_QUOTA_CACHE` cleared automatically by the `_reset_quota_cache` autouse fixture in `conftest.py` — do NOT add per-test manual `.clear()` calls; the autouse fixture is the single point of cache hygiene (v11 NN3)
- [ ] Do NOT invent a `_now_iso()` helper (it doesn't exist in `webapi.py` today); inline `_dt.datetime.now().astimezone().isoformat(timespec="seconds")` at each audit call site (webapi already imports `datetime as _dt`)
- [ ] Cockpit unavailable rows: add NEW `.quota-row--unavailable` rule (does not exist today) reusing existing `--muted` var; em-dash placeholder + 60-char truncated reason + full-text `title=` attr; never a 0% bar, never a hidden row
- [ ] Anthropic ToS risk acknowledged in-pitch with rationale (same endpoint / same account / honest UA / safe cadence); Chirag has decided to accept
- [ ] `_QUOTA_CACHE` autouse fixture added to `tests/conftest.py` (do not rely on per-test manual `.clear()` calls)
- [ ] Test #7 patches `Path.home()` (signature-invariant), NOT `_gemini_oauth_token` directly
- [ ] Audit-payload safety invariant honored — no `str(exc)` in `reason` field where `exc` type could echo request context. (Note: `URLError.reason` uses `!s` in the code; `!s` is functionally a no-op equivalent to bare `{x}` — the actual safety comes from *not* passing bare `str(exc)` blindly, per the invariant paragraph in Egress & security)
- [ ] Audit `ts` uses `_dt.datetime.now().astimezone()` (local tz) — matches virtually every other `_write_audit` call site in the codebase (the sole exception is `monitor.py:796` using `timezone.utc`, itself a convention deviation and NOT one to emulate); do NOT use `_dt.timezone.utc` here — downstream parsers assume local tz
- [ ] Cycle 40 doc's RETIRED banner applied in the SAME commit as Cycle 42's code, not deferred
- [ ] Countdown-timer client-side math handles reset in the past (should show "resetting now" or 0), reset in the far future (formats `Dd HHh` correctly), and null `resets_at` (honest-seam, no crash)
- [ ] The Gemini "known bug" (remainingAmount omitted at 100%) is handled — widget uses `remainingFraction`, not `remainingAmount`, so absence at 100% doesn't cause a false zero

---

## Notes on Cycle 40

Cycle 40's transcript-parsing code has already partially shipped (see Problem section, verified by grep 2026-07-21). Cycle 42 **complements** the shipped code and **retires the still-planned widget slot**:

- **Kept (shipped Cycle 40 code, unchanged):** `src/kage/claude_usage.py`, `webapi.get_claude_usage_summary()`, `/kage/claude-usage` route, `_FREE_TIER_REQ_CAP_PER_DAY = 50`, `free_tier_req_used_today` computation. Independent value: per-project token attribution via `~/.claude/projects/<slug>/` layout.
- **Retired (still-planned Cycle 40 scope, replaced by Cycle 42):** the "% quota consumed" widget slot. Reasons Cycle 42's OAuth path wins for that slot:
  1. **Correctness across surfaces.** OAuth endpoint returns Pro-plan quota shared across Claude Code + claude.ai web + Antigravity IDE. Transcript parsing only sees CLI transcripts — misses Chirag's dominant Claude surface (Antigravity IDE).
  2. **Actual `% remaining`.** OAuth returns the number the widget needs directly. Transcript parsing returns token counts with no denominator.
  3. **~10× less code.** No incremental cursor, no 90-day rollover, no atomic-write dance, no 739 MB corpus scan.
  4. **No filesystem-scanning perf cliff.** 180s cached HTTP call vs a 1.5-5s first-scan stall.

Per-project or historical drill-down remains an independent future cycle if wanted — it would build on the shipped transcript path, not on Cycle 42's OAuth endpoint (which has no per-project split).

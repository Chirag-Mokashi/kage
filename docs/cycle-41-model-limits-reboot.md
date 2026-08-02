# Cycle 41: Model limits reboot — audit-sourced counts + full provider coverage

*Status: **SHIPPED** (commit `3690d02`, 2026-07-25, together with Cycle 42; released as part of v0.42.0 — no separate 0.41.0, since both cycles landed in one commit; pushed to `origin/main` 2026-08-02).*

## Context

The cockpit's "Model limits" widget showed 0 or 1 calls per provider. Root cause:
`get_limits()`, `get_openrouter_usage()`, `get_moving_line()`, and `get_cloud_sparkline()`
all read from `session_turns` (via `_read_assistant_turns()`), which only records
`kage serve`/OpenWebUI chat turns. The primary surface is `kage ask`, which
writes `outcome: dispatched` events to `audit.jsonl` but NEVER to `session_turns`.
Live data confirmed: 166 `claude` dispatches in `audit.jsonl`, 0 in `session_turns`.

Secondary issue: OpenRouter and Gemini providers didn't appear in the widget at all
because they also had 0 session_turns. Goal: visible even with 0 calls so the user
can gauge remaining quota.

### Audit event format — three distinct shapes

`kage ask` / `kage chat` REPL (cli.py):
```json
{"ts": "...", "provider": "claude", "outcome": "dispatched", ...}
{"ts": "...", "provider": "claude", "outcome": "dispatched_fallback", ...}
```

`kage serve` (engine.py):
```json
{"ts": "...", "type": "chat_dispatch", "destination": "claude", ...}
```

MCP `kage_ask` (mcp_server.py):
```json
{"ts": "...", "provider": "claude", "outcome": "dispatched_mcp", ...}
{"ts": "...", "provider": "claude", "outcome": "dispatched_mcp_session", ...}
```

The original pitch filtered only on `type == "chat_dispatch"`, missing all `kage ask`
and MCP dispatches. `_read_dispatch_turns()` handles all three shapes.

---

## Changes

### 1. `src/kage/webapi.py` — new `_read_dispatch_turns()` helper, delete dead code

Replaced `_read_assistant_turns()` (deleted — zero callers after this cycle) with
`_read_dispatch_turns()`, which reads from `audit.jsonl` and covers all three shapes:

```python
def _read_dispatch_turns() -> list[tuple[str, str]]:
    """(destination, ts) from all dispatch events in audit.jsonl.

    Three audit event shapes coexist:
      cli.py (kage ask / chat REPL): {"outcome": "dispatched"|"dispatched_fallback", "provider": ..., "ts": ...}
      engine.py (kage serve):        {"type": "chat_dispatch", "destination": ..., "ts": ...}
      MCP (kage_ask MCP server):     {"outcome": "dispatched_mcp"|"dispatched_mcp_session", "provider": ..., "ts": ...}
    """
```

### 2. `src/kage/webapi.py` — `get_limits()` two changes

**Change A**: Switch data source from `_read_assistant_turns()` to `_read_dispatch_turns()`.

**Change B**: Zero-fill all configured cloud providers from `CONFIG_PATH` so
OpenRouter/Gemini appear even with 0 calls:

```python
for provider_key in cfg_providers:
    if provider_key == "ollama":
        continue
    family = provider_key.split("-", 1)[0] if "-" in provider_key else provider_key
    model_label = provider_key.split("-", 1)[1] if "-" in provider_key else provider_key
    entry = families.setdefault(family, {"provider": family, "models": []})
    if not any(m["m"] == model_label for m in entry["models"]):
        entry["models"].append({"m": model_label, "configured": True, "session": 0, "week": 0, "total": 0})
```

Note: `daily_cap=1500` for Gemini was planned but dropped — Cycle 42 provides real
OAuth-sourced quota via `get_gemini_quota()`, making a hardcoded cap redundant.

### 3. `src/kage/webapi.py` — `get_openrouter_usage()` two fixes

- `req_today` switched from `_read_assistant_turns()` to `_read_dispatch_turns()`
- `pct_used` null guard: skip when `limit_remaining is None` (previously treated as 0,
  incorrectly showing 100% consumed)

### 4. `src/kage/webapi.py` — `get_moving_line()` and `get_cloud_sparkline()`

Both switched from `_read_assistant_turns()` to `_read_dispatch_turns()`.

### 5. `src/kage/static/cockpit.html` — seam line text

Removed `· ask calls not counted` note from the openrouter-usage seam line (counts
are now accurate from audit.jsonl).

### 6. `tests/test_webapi.py` — 4 rewrites + 3 new tests + 2 helpers

**New helpers**:
```python
def _write_dispatch(home, provider, ts):       # cli.py shape (outcome: dispatched)
def _write_serve_dispatch(home, destination, ts):  # engine.py shape (type: chat_dispatch)
```

**Rewrites** (use helpers instead of SQL inserts to session_turns):
- `test_get_limits_counts_cloud_destinations_by_window`
- `test_get_limits_excludes_local_destination`
- `test_get_limits_groups_by_vendor_family_and_flags_configured`
- `test_get_openrouter_usage_computes_req_used_today_from_audit_jsonl` (renamed)

**New tests**:
- `test_get_limits_counts_serve_dispatch_events` — covers `type: chat_dispatch` branch
- `test_get_limits_includes_configured_but_unused_providers` — zero-fill behaviour
- `test_get_limits_no_daily_cap_on_gemini` — asserts `daily_cap` absent (Cycle 42 owns quota)

### 7. `tests/conftest.py` — promoted fixture + autouse write_audit stub

`webapi_home` fixture promoted from `test_webapi.py` to `conftest.py` (shared with
Cycle 42 quota tests). Added autouse `_stub_write_audit` fixture so `_write_audit`
never touches the real `~/.kage/audit.jsonl` in any test.

---

## Files changed

- `src/kage/webapi.py`
- `src/kage/static/cockpit.html`
- `tests/test_webapi.py`
- `tests/conftest.py`

---

## Cold reviews completed

- Cold review 1 (2026-07-20): Found critical flaw — `chat_dispatch` only covers
  `engine.py` path; `kage ask` uses `outcome: dispatched` + `provider` field. Also
  found `get_moving_line()` and `get_cloud_sparkline()` were missed.
- Cold review 2 (2026-07-20): Clean. Known ceiling: plain-local `kage ask` (Ollama,
  no cloud) writes no success event to audit.jsonl, so `pct_local` in `get_moving_line()`
  still undercounts those calls. Not a regression; fix requires a new audit event in
  cli.py's Ollama path — out of scope.
- Cold review 3 (2026-07-25): Found MCP dispatch outcomes (`dispatched_mcp`,
  `dispatched_mcp_session`) excluded; `pct_used` null false-positive; `_write_audit`
  not stubbed in quota tests; stale `test_serve.py` monkeypatch. All fixed before commit.

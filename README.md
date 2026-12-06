# kage

**A local-first personal context broker.** kage sits between you and cloud AI providers:
it holds your notes locally, decides what a given question actually needs, and masks or
withholds anything private before a single byte reaches a vendor.

The design constraint that shapes everything else: **the default reasoning tier is a 14B
model running on the machine itself.** Cloud is an escalation, not a dependency.

## See it running

**[docs/screenshots/](docs/screenshots/)** — four captures from a real `kage serve` driven
by a real local model, with fabricated data from a throwaway `KAGE_HOME`. None are mockups.

Open these two side by side:
**[the answer](docs/screenshots/02-grounded-answer.png)** and
**[the refusal](docs/screenshots/03-identity-wall.png)**. Same question, two identities. The
note exists on disk; asked as one identity kage answers from it, asked as the other it says
it does not know — and the wall is enforced before retrieval, so the note never enters the
prompt at all.

Under every answer sits the provenance receipt: `local · qwen3:14b · 0 arms · 0 masked`,
then *"Stayed fully local on this machine — the device you're using isn't declared, so this
doesn't confirm nothing left it."* kage knows the request stayed here; it does not know
which device you are sitting at unless that device says so, and it refuses to claim more
than it can prove.

The other two are the full cockpit and the Orbit widget workbench.

## Current state — v0.76.0

Working CLI, HTTP server, OpenAI-compatible chat endpoint, MCP server, four agents, and a
browser cockpit. Built in numbered development cycles since May 2026 — 99 cycle
documents, numbered up to 90.

```
src/      78 Python files    19,368 lines
tests/    63 Python files    28,226 lines     2,187 tests in 60 test files
docs/    142 design docs
```

(2,187 tests total across 60 test files — `uv run pytest --collect-only -q`)

**1.46 lines of test per line of source.** Every non-trivial change ships with a test that
is verified to fail against the broken version first — a test that passes either way proves
nothing, and this repo has the scars to prove it.

## What's interesting here

**The privacy gate.** Every outbound request passes `two_pass_gate`: vault values are
redacted, generic PII is reversibly substituted with typed placeholders, and the response is
restored on the way back. Masking happens at dispatch, through one shared per-request map,
so the condensed query, the conversation history and the retrieved context cannot disagree
about what was hidden. A third pass detects person names via Apple's on-device model, behind
a flag that defaults off — and its output is treated as untrusted input, because a surname
masked ahead of a full name leaves the given name in cleartext while reporting success.

**The identity wall.** Memory is partitioned by identity x project. Every writer routes
through one chokepoint, so a note tagged for one identity is unreachable from another. The
wall is enforced in SQL, not convention, and `kage doctor` fails loudly if the tags drift.

**Streaming without leaking.** Local answers stream token-live. Cloud answers buffer, restore
the mask map, then emit once — an asymmetric invariant that makes it structurally impossible
for a masked token to escape mid-stream.

**Four agents.** Scout researches and files digests; Librarian is the sole memory writer and
learns from its own approvals and rejections; Monitor watches the desktop via macOS
Accessibility; Franky generates UI widgets, runs each candidate in a sandboxed null-origin
iframe, and tests it against a sealed spec before a human ever sees it.

**Deliberate limits, written down.** `docs/backlog.md` records what is known-broken and not
yet fixed. Several cycles ship with a Definition-of-Done box left unticked on purpose. A
cycle that diagnosed a problem and fixed nothing is still recorded as a cycle.

## Architecture

```
  CLI / cockpit / MCP client
            |
     context resolution  -- identity x project, declared not inferred
            |
     retrieval  -- SQLite FTS5 + ChromaDB vectors + bge reranker
            |
     router  -- task class -> provider candidates; local triage gates cloud
            |
     privacy gate  -- vault redaction, PII substitution, name detection
            |
     +------+------+
     |             |
  local Ollama   cloud providers      arms: calendar, mail, browser, search
```

## Running it

```bash
uv sync
uv run kage init
uv run kage remember "something worth keeping"
uv run kage ask "what do I know about X?"
uv run kage serve          # cockpit + OpenAI-compatible endpoint
uv run pytest -q
```

Requires Python 3.12+ and a local [Ollama](https://ollama.com). Cloud providers are optional
and configured per-identity.

**macOS only, in part.** The broker, memory, privacy gate, retrieval, HTTP server and CLI are
portable Python. The arms are not: calendar, mail, screen observation and the on-device name
detector are built on `osascript`, Accessibility and pyobjc, and are skipped elsewhere.

## Test surface

| File | Tests |
|---|---|
| `test_cli.py` | 647 |
| `test_webapi.py` | 175 |
| `test_serve.py` | 118 |
| `test_scout.py` | 101 |
| `test_monitor.py` | 73 |
| `test_librarian.py` | 70 |
| `test_franky_seal.py` | 64 |
| `test_gate.py` | 61 |
| `test_claude_pool_seat.py` | 58 |
| `test_widget_gate.py` | 49 |
| `test_claude_usage.py` | 40 |
| `test_franky.py` | 33 |
| `test_learn.py` | 33 |
| `test_agent.py` | 32 |
| `test_warm_producers.py` | 29 |
| `test_franky_loop.py` | 27 |
| `test_launcher.py` | 26 |
| `test_seams.py` | 25 |
| `test_calendar_write.py` | 24 |
| `test_cockpit_orbit_browser.py` | 24 |
| `test_context.py` | 23 |
| `test_router.py` | 23 |
| `test_franky_jobs.py` | 22 |
| `test_guard.py` | 22 |
| `test_engine.py` | 21 |
| `test_fm.py` | 21 |
| `test_franky_generate.py` | 21 |
| `test_screen.py` | 21 |
| `test_warm.py` | 20 |
| `test_webapi_claude_seats.py` | 19 |
| `test_franky_memory.py` | 16 |
| `test_cockpit_orbit.py` | 15 |
| `test_franky_uifirst.py` | 15 |
| `test_ask_pipeline_drift.py` | 14 |
| `test_franky_turn.py` | 14 |
| `test_monitor_control.py` | 14 |
| `test_cli_franky.py` | 13 |
| `test_franky_round.py` | 13 |
| `test_franky_spec.py` | 13 |
| `test_pii.py` | 13 |
| `test_observe.py` | 11 |
| `test_stream.py` | 11 |
| `test_websearch.py` | 11 |
| `test_budget.py` | 9 |
| `test_redact.py` | 9 |
| `test_turn_recording.py` | 9 |
| `test_cockpit_receipt.py` | 8 |
| `test_sensitive.py` | 8 |
| `test_cli_surface_guard.py` | 7 |
| `test_franky_reveal.py` | 6 |
| `test_webapi_franky.py` | 6 |
| `test_cockpit_agent_abort.py` | 5 |
| `test_cockpit_morning_brief.py` | 5 |
| `test_docs_current.py` | 4 |
| `test_vision.py` | 4 |
| `test_cockpit_scrollbars.py` | 3 |
| `test_conftest_isolation.py` | 3 |
| `test_http_redirect.py` | 3 |
| `test_cockpit_render.py` | 2 |
| `test_cockpit_identity_switch.py` | 1 |

## License

MIT. Extends [Odysseus](https://github.com/pewdiepie-archdaemon/odysseus) (AGPL-3.0) across
an MCP process boundary rather than by linking, which keeps this codebase independently
licensed.

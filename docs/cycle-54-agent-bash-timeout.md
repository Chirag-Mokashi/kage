# Cycle 54 — configurable `agent_bash_timeout` replaces the hardcoded 15s ceiling

*Status: SHIPPED, v0.53.0. Retroactive doc — the fix was live-tested and applied directly
during a 2026-08-06/07 cockpit session before this doc existed; written now, at commit time,
per the doc-naming rule that every shipped cycle gets a numbered doc.*
*Discipline: 7-step dev-workflow gate. Local (Qwen3, via cockpit's real `/v1/agent` endpoint)
wrote the code and tests; cloud planned, reviewed, and ran the suite.*

## The problem, found live

Cockpit Agent mode's bash tool (`engine.py::_run_bash`) had a hardcoded `timeout: int = 15`.
Confirmed via `ps aux` immediately after a real timeout: the child process doesn't just get
disconnected from, it is genuinely killed — `subprocess.run(..., timeout=15)` terminates it.
This silently broke any real local task that legitimately takes longer than 15 seconds —
`kage reindex` (embedding newly-imported docs) and `kage scout run` both died mid-run with
`[timed out after 15s]` and no partial-completion signal.

## The fix

New config key `agent_bash_timeout` (default **120**, mirrors the exact `ollama_num_ctx`
pattern from Cycle 29.1 — read inline via `cfg.get("agent_bash_timeout", 120)`, no central
defaults file, user-overridable in `~/.kage/config.json`). Threaded from `run_agent`'s `cfg`
into the existing `_run_bash(cmd, timeout=bash_timeout)` call — the `_run_bash` function
signature itself is unchanged.

120s was chosen over a longer default or an unbounded timeout deliberately: an unbounded local
subprocess inside a live HTTP request thread, with zero visibility and no way to interrupt it
from the cockpit UI, is a worse failure mode than a bounded one. 120s is generous for most
local commands while still bounding the worst case. For anything that legitimately needs
longer (a large `kage scout run`), the config key is the intended lever — proven live the same
day: `agent_bash_timeout` was bumped to 600 in `~/.kage/config.json` to let a real Scout run
attempt to complete.

## Tests

Two new tests in `tests/test_agent.py`:
- `test_run_agent_respects_configured_bash_timeout` — real-timing test (`sleep 5` +
  `{"agent_bash_timeout": 1}`) asserting the 1s override actually fires, not a mock.
- `test_run_agent_default_bash_timeout_is_120` — mocks `_run_bash` to capture the `timeout`
  kwarg it receives, confirming 120 flows through when `cfg` doesn't override it.

Full suite: 1394 passed (was 1392) at the time this landed.

## Verified live, not just via unit test

`kage serve` restarted to load the fix, then a real `sleep 20 && echo survived` command was
run through the actual `/v1/agent` endpoint — completed cleanly in 22.3s with `"survived"` in
the output. The identical command would have died with `[timed out after 15s]` before this fix.

## Not in scope

A background-dispatch-and-poll pattern (start a long command, return a handle, check back
later) was considered as an alternative to a longer synchronous timeout, but not built — the
config-key fix directly closed the reported problem (`kage reindex`/`kage scout run` dying),
and a polling mechanism is a larger, separate design decision not forced by this fix.

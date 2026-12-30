# kage

**A local-first personal context broker.** You have a work identity, a school identity, a
personal one — and a dozen AI tools that happily blend all of them into one context window.
kage sits in between: it holds your notes on your own disk, decides what a given question
actually needs, enforces which identity is allowed to see it, and masks or withholds
anything private before a single byte reaches a vendor.

The design constraint that shapes everything else: **the default reasoning tier is a 14B
model running on the machine itself.** Cloud is an escalation, decided by a router, not a
default path.

```
src/      78 Python files    19,368 lines
tests/    63 Python files    28,226 lines     2,187 tests in 60 test files
docs/    142 design docs
```
*(counted with `uv run pytest --collect-only -q`, not from memory)*

## Architecture

```
  MCP client (Claude Desktop, Antigravity, any MCP host)
            |
       kage_recall / kage_remember / kage_ask / kage_status      <- kage as an MCP SERVER
            |
     context resolution  -- identity x project, declared not inferred
            |
     retrieval  -- SQLite FTS5 + ChromaDB vectors + bge reranker
            |
     router  -- task class -> provider candidates; local triage gates cloud
            |
     privacy gate  -- vault redaction, PII substitution, name detection
            |
     +------+------+------------------------------------------+
     |             |                                           |
  local Ollama   cloud providers (claude/openai/gemini/...)   arms, each over its own
     |                                                          transport -- shell,
     +---------- kage as an MCP CLIENT -- stdio to an           stdio, sse, http:
                  external MCP server (e.g. @playwright/mcp)    calendar, mail, browser,
                                                                 search
```

kage is **both ends of MCP at once.** It is a server (`src/kage/mcp_server.py`, `FastMCP`,
4 tools exposed over stdio) that any MCP host can call into for grounded, identity-scoped
memory — and it is a client (`src/kage/arms.py`) that spawns its own MCP subprocesses (the
Playwright MCP server, for the browser arm) to reach outward. The same process plays both
roles depending on which direction the request is moving.

Markdown files on disk are the source of truth. SQLite and the vector index are derived and
rebuildable with `kage reindex`.

## Measured, not claimed

A project working with AI models long enough accumulates a specific kind of finding: a
component looked correct, got measured, and wasn't. Keeping those numbers rather than
quietly fixing and forgetting them is deliberate.

**The router's cloud candidates were dead, and nothing noticed for months.** `kage ask
--auto` classifies a query into a task class, then walks an ordered list of cloud providers
for that class before falling back to local. Measured directly against the live providers
(not inferred from config): of nine routing-table slots, eight named providers that exist
in no config anywhere, and five of the eight *configured* providers returned a bare
HTTP 404 on real dispatch. A hard `--auto` query was measured at **5.0s versus 1.0s** going
straight to local — everything still answered, but by failure cascade through four dead
endpoints, not by decision. The fix was one line of config, once the measurement found it;
code had nothing to do with the bug.

**The classifier that decides local-vs-cloud was benchmarked on a labeled set, not trusted
on vibes.** A 16-case probe (`scripts/probes/probe_router_routing.py`) scored the keyword
classifier at **13/16 (81.2%)**, with all three misses being the same failure shape — a
substring match firing on an unrelated sentence containing the trigger word. The two-stage
design (classify, then a second local pass rates difficulty 1–5) absorbs that error instead
of compounding it: all three misclassified queries still routed local, because the second
stage independently rated them trivial.

**A fine-tune that didn't transfer, reported as a failure instead of shipped anyway.** A
real 14B QLoRA trained on 291 harvested agent trajectories gained **+28.4 points** on its
own held-out eval (60.0% → 88.4%) and **zero** on the category the whole effort existed to
fix. The tune had learned the shape of the training generator, not the underlying skill —
recorded as a failed gate, not reframed as a partial win.

**A regex that was fast until it wasn't.** The cockpit's markdown renderer carried a fence
regex with measured **O(n²)** backtracking: 10.9ms at 5,000 adversarial characters, 448.7ms
at 40,000, extrapolating to a multi-second freeze on a plausible generation-glitch input.
Root cause was a middle `\s*` matching zero-width against an adjacent group. Dropping it
brought the same input to sub-millisecond at 160,000 characters, verified, with zero loss of
real-corpus coverage.

**A security gate that initially caught nothing.** `widget_gate.py` statically vets
AI-generated widget code before it ever reaches a browser. Its first working version
**accepted 14 of 14 adversarially-written broken widgets** — including a live XSS via
string-concatenated `innerHTML` and a working token exfiltrator — rejecting every one of
them for the same clerical reason (a missing registry row) rather than for what they
actually did. Four adversarial review rounds later it catches that class of defect; the
file's own header states its real threat model rather than overselling it: *this gate
detects accidents, not attacks, because its author (local Qwen3, writing from a spec) isn't
trying to get anything past it.*

**A quota widget that was blind to most of its own traffic.** `kage ask` dispatches never
reached the usage tracker at all — only `kage serve`/`chat` turns did. The audit log held
**166 real dispatch calls** that the live widget was reporting as zero.

**A feature request reversed by measuring the thing it was about.** The ask was "add more
audit-log categories, more types, more segregation." Measuring the real log first
(`~/.kage/audit.jsonl`, 3,459 records across 3.5 months) found the opposite problem: it
already defines **21** event types and has ever emitted **5** — 16 have never fired once.
73% of every record is one repeated string (`"no Gemini CLI OAuth token"`), while the field
that answers "whose data is this" is present on **0.4%** of records. Adding a 22nd type
would have made a longer list nobody reads; the real fix was a small set of orthogonal
dimensions, not more vocabulary.

**A test suite that passed while the renderer leaked — five times, in five different
places, before the test design itself was the thing that changed.** The cockpit's markdown
table renderer went through **8 independent cold-review rounds**. Each of the first several
found a live XSS the suite had missed — rotating through a header cell, then the last
header cell, then the last body cell, then interior columns — because the spec said "an
escape check: a table cell," singular, so the suite had positive evidence for exactly one
cell position and none for the rest. The fix wasn't another patch, it was turning that
sentence into an enumerated axis — `{header, body} × {first, middle, last} × {escape,
format}` — and generating cases from every cell in it. **99 cases now kill all 17 known-
wrong implementations**, one case per mutant, on a clean diagonal.

**A timezone test that checked against the real tz database, not hand-picked dates.**
Orbit's spring-latching layout has a day-boundary calculation that breaks under daylight
saving. The probe (`probe_orbit_dst_window.js`) extracts kage's actual date functions out
of the shipped file — not a retyped copy — discovers every real DST transition from the
system's own tz database, and checks 43 windows (~1,247 assertions) across 10 real time
zones, including `Australia/Lord_Howe`'s unusual 30-minute shift and `Pacific/Chatham` at
UTC+12:45. All clean. The positive control itself initially lied: it reported zero failures
in every eastern-hemisphere zone, which looked like success but was the bug under test
being structurally unreachable from that side of Greenwich — caught before it was trusted.

**A generated-code gate measured by its own proof of discrimination, not by running once.**
Franky — the agent that generates kage's UI widgets — seals each candidate against a test
built from the real spec *plus 15 deliberately broken mutants*. Measured: one sealed run
takes ≈1.9s; a full sealing pass is 19 runs in 1.5 minutes; all 4 known-good widgets pass
and all 15 mutants fail, each on its own named assertion. A test that can't be shown failing
first is the exact failure class this project keeps re-finding elsewhere, so the sealing
mechanism proves its own teeth before it's trusted to gate anything.

## The identity wall, end to end

```console
$ export KAGE_HOME=/tmp/kage-demo     # throwaway instance; nothing real is touched

$ kage remember --yes -i work -p atlas \
    "Atlas deploy window is Thursday 02:00-04:00 UTC; the migration must land before it closes."
  ✓ saved   /tmp/kage-demo/memory/20261230T005753-d8c3f6.md

$ kage remember --yes -i personal \
    "Renewed the apartment lease; the move-out deploy window for the storage unit is the 14th."
  ✓ saved   /tmp/kage-demo/memory/20261230T005754-517229.md

$ kage recall "deploy window" -i work

1 match(es):

  • [atlas] Atlas [deploy] [window] is Thursday 02:00-04:00 UTC; the migration …

$ kage recall "deploy window" -i personal

1 match(es):

  • [no-project] Renewed the apartment lease; the move-out [deploy] [window] for the storage …
```

Both notes contain the literal phrase. The wall is enforced **in SQL, before retrieval**,
so under the wrong identity a note never enters the prompt at all — `kage doctor` fails
loudly if the tags ever drift. The chat and cockpit surfaces show the same thing visually:
[the answer](docs/screenshots/02-grounded-answer.png) under one identity,
[the refusal](docs/screenshots/03-identity-wall.png) under another, for the exact same
question. The rest of the captures — the full cockpit and the Orbit widget workbench — are
in **[docs/screenshots/](docs/screenshots/)**, from a real `kage serve` driven by a real
local model, seeded with invented notes for a fictional person.

Under every answer sits a provenance receipt that refuses to overclaim:

```
local · qwen3:14b · 0 arms · 0 masked
Stayed fully local on this machine — the device you're using isn't declared,
so this doesn't confirm nothing left it.
```

kage knows the request stayed on this machine; it does not know which device you're sitting
at unless that device declares itself, and it says so rather than claiming the cleaner,
unverifiable sentence.

## What else is in there

**The privacy gate.** Every outbound request passes `two_pass_gate`: vault values are
redacted, generic PII is reversibly substituted with typed placeholders, and the response is
restored on the way back — through one shared per-request map, so the condensed query, the
conversation history, and the retrieved context can't disagree about what was hidden. A
third pass detects person names via Apple's on-device model, behind a flag that defaults
off, and its output is treated as untrusted input — a surname masked ahead of a full name
leaves the given name in cleartext while reporting success.

**Streaming without leaking.** Local answers stream token-live. Cloud answers buffer,
restore the mask map, then emit once — an asymmetric invariant that makes it structurally
impossible for a masked token to escape mid-stream.

**Four agents, built on Google's ADK.** Scout is a two-stage `Workflow`: a local `LlmAgent`
shortlists candidates from five live sources (HN, arXiv, GitHub, Reddit, RSS), a cloud
`LlmAgent` integrates them into a digest. Librarian is the sole memory writer and learns
from its own approvals and rejections. Monitor watches the desktop via macOS Accessibility.
Franky generates UI widgets with local Qwen3, runs each candidate in a sandboxed
null-origin `<iframe sandbox="allow-scripts">`, and proves it against a sealed test — one
built against four known-good widgets plus deliberate mutants — before a human ever sees it.

**Deliberate limits, written down.** `docs/backlog.md` records what is known-broken and not
yet fixed. Several cycles ship with a Definition-of-Done box left unticked on purpose. A
cycle that diagnosed a problem and fixed nothing is still recorded as a cycle.

## Running it

```bash
uv sync
uv run kage init
uv run kage remember "something worth keeping"
uv run kage ask "what do I know about X?"
uv run kage serve          # cockpit + OpenAI-compatible endpoint + MCP-reachable agent
uv run pytest -q
```

Requires Python 3.12+ and a local [Ollama](https://ollama.com). Cloud providers are optional
and configured per-identity.

**macOS only, in part.** The broker, memory, privacy gate, retrieval, HTTP server, MCP
server, and CLI are portable Python. The arms are not: calendar, mail, screen observation,
and the on-device name detector are built on `osascript`, Accessibility, and pyobjc, and are
skipped elsewhere.

## Current state — v0.76.0

Working CLI, HTTP server, OpenAI-compatible chat endpoint, MCP server, four agents, and a
browser cockpit. Built in numbered development cycles since May 2026 — 99 cycle documents,
numbered up to 90.

**1.46 lines of test per line of source.** Every non-trivial change ships with a test that
is verified to fail against the broken version first — a test that passes either way proves
nothing. The weight sits where the risk is: `test_cli.py` alone carries 647 tests, then the
HTTP surface (`test_webapi.py` 175, `test_serve.py` 118), the agents (`test_scout.py` 101,
`test_monitor.py` 73, `test_librarian.py` 70), and the privacy gate (`test_gate.py` 61).

## License

MIT. Extends [Odysseus](https://github.com/pewdiepie-archdaemon/odysseus) (AGPL-3.0) across
an MCP process boundary rather than by linking, which keeps this codebase independently
licensed.

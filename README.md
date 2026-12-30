# kage

**A local-first personal context broker.** You have notes, a work identity, a school
identity, a personal one — and a dozen AI tools that happily blend all of them into one
context window. kage sits in between: it holds the notes on your own disk, decides what a
given question actually needs, enforces which identity is allowed to see it, and masks or
withholds anything private before a single byte reaches a vendor.

The design constraint that shapes everything else: **the default reasoning tier is a 14B
model running on the machine itself.** Cloud is an escalation, not a dependency.

## The thing to look at first

<table>
<tr>
<td width="50%"><a href="docs/screenshots/02-grounded-answer.png"><img src="docs/screenshots/02-grounded-answer.png" alt="A grounded answer with its provenance receipt"></a></td>
<td width="50%"><a href="docs/screenshots/03-identity-wall.png"><img src="docs/screenshots/03-identity-wall.png" alt="The same question refused under a different identity"></a></td>
</tr>
<tr>
<td><b>Asked as <code>school</code></b> — answered from a seeded note.</td>
<td><b>The same question as <code>personal</code></b> — an honest "I don't have that".</td>
</tr>
</table>

The note exists on disk the whole time. The wall is enforced **before retrieval**, so under
the wrong identity the note never enters the prompt at all — this is a partition, not a
filter on the way out.

Under every answer sits the provenance receipt:

```
local · qwen3:14b · 0 arms · 0 masked
Stayed fully local on this machine — the device you're using isn't declared,
so this doesn't confirm nothing left it.
```

That second line is the part worth arguing about. kage knows the request stayed on this
machine; it does *not* know which device you are sitting at unless that device declares
itself. So it refuses to claim more than it can prove, even though the shorter, cleaner
sentence was right there.

### The same thing, in the terminal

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

Both notes contain the literal phrase. Each identity retrieves only its own, and neither
run can see the other's. *(Real output; file paths and timestamps trimmed for width.)*

The screenshots are from a real `kage serve` driven by a real local model — not mockups —
seeded with invented notes for a fictional person in a throwaway `KAGE_HOME`. The full set,
including the full cockpit, the Orbit widget workbench, how that isolation was enforced, and
the two panels in that build that still render placeholder copy, is in
**[docs/screenshots/](docs/screenshots/)**.

## What's interesting here

**The privacy gate.** Every outbound request passes `two_pass_gate`: vault values are
redacted, generic PII is reversibly substituted with typed placeholders, and the response is
restored on the way back. Masking happens at dispatch, through one shared per-request map, so
the condensed query, the conversation history and the retrieved context cannot disagree about
what was hidden. A third pass detects person names via Apple's on-device model, behind a flag
that defaults off — and its output is treated as untrusted input, because a surname masked
ahead of a full name leaves the given name in cleartext *while reporting success*.

**The identity wall.** Memory is partitioned by identity × project. Every writer routes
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

Markdown files on disk are the source of truth. The SQLite and vector indexes are derived and
can be rebuilt with `kage reindex`.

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

## Current state — v0.76.0

Working CLI, HTTP server, OpenAI-compatible chat endpoint, MCP server, four agents, and a
browser cockpit. Built in numbered development cycles since May 2026 — 99 cycle documents,
numbered up to 90.

```
src/      78 Python files    19,368 lines
tests/    63 Python files    28,226 lines     2,187 tests in 60 test files
docs/    142 design docs
```

Counted with `uv run pytest --collect-only -q`, not from memory.

**1.46 lines of test per line of source.** Every non-trivial change ships with a test that is
verified to fail against the broken version first — a test that passes either way proves
nothing, and this repo has the scars to prove it. The weight sits where the risk is:
`test_cli.py` alone carries 647 tests, then the HTTP surface (`test_webapi.py` 175,
`test_serve.py` 118), the agents (`test_scout.py` 101, `test_monitor.py` 73,
`test_librarian.py` 70), and the privacy gate (`test_gate.py` 61).

## License

MIT. Extends [Odysseus](https://github.com/pewdiepie-archdaemon/odysseus) (AGPL-3.0) across
an MCP process boundary rather than by linking, which keeps this codebase independently
licensed.

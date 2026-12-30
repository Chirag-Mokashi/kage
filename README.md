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

A question flows top to bottom through five stages:

```
  MCP host (Claude Desktop, Antigravity, any MCP client)
        |
        v   stdio (kage as MCP server)
  1. MCP server      4 tools: recall, remember, ask, status
        |
  2. Context         identity x project (declared, never inferred)
        |
  3. Retrieval       SQLite FTS5 + ChromaDB vectors + bge reranker
        |
  4. Router          local or cloud (local triage gates cloud)
        |
  5. Privacy gate    vault redaction, PII masking, name detection
        |
        +----------------+--------------------+
        |                |                    |
        v                v                    v
   local Ollama     cloud providers      arms (calendar, mail,
                    (Claude, OpenAI,     browser, search)
                     Gemini)                  |
                                              v  stdio (kage as MCP client)
                                         external MCP server
                                         (e.g. @playwright/mcp)
```

kage is **both ends of MCP at once**. As a server (`FastMCP`, stdio) any host can call it.
As a client it spawns an external MCP server, such as `@playwright/mcp` for the browser
arm, to reach outward.

Markdown files on disk are the source of truth. SQLite and the vector index are derived and
rebuildable with `kage reindex`.

## Quickstart

```bash
uv sync
uv run kage init
uv run kage remember "something worth keeping"
uv run kage ask "what do I know about X?"
uv run kage serve          # local server + cockpit + OpenAI-compatible endpoint
uv run pytest -q
```

Wire it into Claude Code or any stdio MCP host (`.mcp.json`):

```json
{
  "mcpServers": {
    "kage": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/kage", "kage", "mcp", "serve"]
    }
  }
}
```

Requires Python 3.12+ and a local [Ollama](https://ollama.com). Cloud providers are optional
and configured per identity.

**macOS only, in part.** The broker, memory, privacy gate, retrieval, HTTP server, MCP
server, and CLI are portable Python. The arms (`osascript`, Accessibility, `pyobjc` —
calendar, mail, screen observation, on-device name detection) are macOS-only and skipped
elsewhere.

## Measured, not claimed

A project working with AI models long enough accumulates a specific kind of finding: a
component looked correct, got measured, and wasn't. These are kept, not quietly fixed and
forgotten — each traces to a specific test or probe still in the repo.

| Assumed | Measured | Outcome |
|---|---|---|
| Cloud routing table pointed at live providers | 8 of 9 slots didn't exist in config; 5 of 8 configured ones returned HTTP 404 | `--auto` took 5.0s vs. 1.0s local — a failure cascade. Fixed with one config line |
| Local/cloud classifier routes correctly | **13/16 (81.2%)** on a labeled 16-case set | All 3 misses still stayed local; a second local pass rates difficulty and catches them |
| 14B fine-tune closes the agent skill gap | **+28.4pp** on its own eval, **0pp** on the target category | Reported as a failed gate — it learned the generator's shape, not the skill |
| Markdown fence regex was fast enough | O(n²): 10.9ms at 5K adversarial chars, 448.7ms at 40K | Dropped one redundant `\s*`; sub-ms at 160K chars, same coverage |
| `widget_gate.py` caught broken widgets | v1 **accepted 14 of 14** adversarial widgets (incl. XSS + token exfil) | 4 review rounds later it blocks that class; header now states the real threat model |
| Quota widget showed real usage | `kage ask` dispatches never reached the tracker | **166 real calls** were reported as zero |
| Audit log needed more event types | 21 types defined, **5** ever emitted; 73% of rows were one repeated string | Fixed with fewer, orthogonal fields — not more vocabulary |
| Table-renderer tests were secure | Live XSS passed **5 times**, rotating cell position each round | Spec said "a table cell" (singular); now exhaustive `{header,body}×{first,mid,last}` — 99 cases kill all 17 mutants |
| Orbit day math held across time zones | Checked 43 windows across 10 tzdb zones (incl. +05:30 and +12:45) | Clean — after fixing the positive control, which first false-cleared eastern zones |
| Franky's widget gate caught real defects | Sealed against 15 broken mutants plus 4 known-good widgets | All 15 fail, all 4 pass — proved to discriminate before trusting it |

Two lessons repeat across the table:
- **Ambiguous specs hide holes.** Saying "escape a table cell" without naming *which* cell let five reviewers each find a new XSS; an exhaustive rule closed the class.
- **Measure before adding.** Asking for *more* audit categories turned out, once measured, to need fewer, better ones.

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
loudly if the tags ever drift. (Older seeded UI captures are in
[docs/screenshots/](docs/screenshots/) if you want to see the surface.)

Under every answer is a provenance receipt that refuses to overclaim:

```
local · qwen3:14b · 0 arms · 0 masked
Stayed fully local on this machine — the device you're using isn't declared,
so this doesn't confirm nothing left it.
```

kage knows the request stayed on this machine. It does not know which device you are
sitting at unless that device declares itself, so it says exactly that.

## Agents & skills

**Four agents (built on Google's ADK):**

| Agent | Role |
|---|---|
| *Scout* | Local model shortlists from HN, arXiv, GitHub, Reddit, and RSS; cloud model writes the digest |
| *Librarian* | Sole writer of memory; learns from your approvals and rejections |
| *Monitor* | Watches the desktop via macOS Accessibility |
| *Franky* | Generates UI widgets with local Qwen3, runs each in a sandboxed iframe, and checks it against a sealed test (4 known-good widgets + deliberate mutants) before you see it |

**Reusable engineering skills (`.claude/skills/`):**

- *Portable:*
  - `research-verification` — checks claims against executable ground truth and primary sources before locking decisions.
  - `test-strategy` — test/probe design, mutation checks, and catching tests that cannot fail.
  - `render-alternates` — never ship one visual render; present labelled alternates on one named axis.
  - `dev-workflow` — 7-step split where cloud plans/reviews and a local 14B model writes and runs code/tests, logging every correction.
- *Repo-specific:* `cockpit-ui`, `pre-merge`, `release-ritual`.

## How the privacy boundary works

- **Privacy gate.** Every outbound request passes `two_pass_gate`. Vault values are
  redacted, other PII is swapped for typed placeholders, and the response is restored on the
  way back — all through one shared per-request map. An optional third pass detects person
  names with Apple's on-device model (off by default; output treated as untrusted).
- **Streaming without leaking.** Local answers stream live. Cloud answers are buffered,
  unmasked, then emitted once, so a masked token cannot escape mid-stream.
- **Limits, written down.** `docs/backlog.md` lists what is known broken. Some cycles ship
  with a Definition-of-Done box left unticked on purpose.

## Current state — v0.76.0

Working CLI, HTTP server, OpenAI-compatible chat endpoint, MCP server, four agents, and a
browser cockpit. Built in numbered development cycles since May 2026 — 99 cycle documents,
numbered up to 90.

**About 1.46 lines of test per line of source.** Every non-trivial change ships with a test
checked to fail against the broken version first. The weight sits where the risk is:

| Area | File(s) | Tests |
|---|---|---|
| CLI | `test_cli.py` | 647 |
| HTTP surface | `test_webapi.py`, `test_serve.py` | 175, 118 |
| Agents | `test_scout.py`, `test_monitor.py`, `test_librarian.py` | 101, 73, 70 |
| Privacy gate | `test_gate.py` | 61 |

## License

MIT. Extends [Odysseus](https://github.com/pewdiepie-archdaemon/odysseus) (AGPL-3.0) across
an MCP process boundary rather than by linking, which keeps this codebase independently
licensed.

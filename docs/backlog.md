# kage — open backlog & known issues

*Living tracker. Update this file in place — don't create a dated copy. When something
ships: either strike it through (`~~like this~~`) with the fix date/commit if the record is
worth keeping, or delete the line outright if the cycle doc that fixed it is record enough.
Your call each time.*

*Every item should carry a "confirmed" date. An item older than a couple weeks should be
re-verified live before it's trusted or acted on — code moves, and this file is a set of
point-in-time observations, not guaranteed-current state (same discipline as
[[project_skeptical_operating_value]]).*

---

## ~~A DB connection string with a HOSTNAME is allowlistable; only the IP form is protected~~ FIXED 2026-11-23 (found 2026-11-23)

**FIXED the same day, by option (a): `DB connection string` moved to immediately above `Email`
in `_PII_PATTERNS`.** All four forms now reach `DB_CONNECTION_STRING` and `add_allow` refuses
each. Regression tests in `tests/test_gate.py` pin both halves — the four connection-string
forms are refused, and `octocat@github.test` / `chirag@okaxis` still resolve to `EMAIL` /
`UPI_ID` and stay allowlistable, so the move did not over-correct. Mutation-verified: putting
the entry back where it was fails exactly the two hostname cases, while the IP and socket forms
keep passing, which is the defect's own shape.

**The reorder was measured before it was trusted**, since it changes labelling for every input:
`scripts/probes/probe_pii_reorder_differential.py` diffed the label multiset under both orders
over **393 real corpus documents plus 13 targeted fixture shapes — 3 changed, and none of them
was a corpus document.** Two are the fix itself. The third is a real false positive the fix
introduces: `https://example.com/mail?to=a:b@c.com` moves `EMAIL` -> `DB_CONNECTION_STRING`,
which fails **safe** — that URL becomes un-allowlistable rather than exposable, so the cost is
being refused an allowlist entry for a rare shape. `ssh://git@github.com/org/repo.git` is
unaffected, because the pattern needs `user:pass@` and `git@` has no colon.

Options (b) tightening the UPI pattern and (c) treating a span inside a larger match as
un-allowlistable were **not** taken. (c) remains the general fix for this whole class — this one
repaired a single ordering, and nothing stops the next pattern pair colliding the same way.

The original report follows.


`_UN_ALLOWLISTABLE` contains `DB_CONNECTION_STRING`, so `kage allow add` is supposed to refuse
one. It does — but only when the host is an IP address or a socket path. **Reproduced live
against `gate.add_allow` in an isolated home:**

```
ACCEPTED  postgres://user:pw@dbhost:5432/db
ACCEPTED  postgres://user:pw@db.example.com:5432/app
refused   postgres://user:pw@192.168.1.10:5432/app
```

Both accepted values were written into `allowlist.json` **with the password in cleartext**, and
an allowlisted value is un-redacted on egress by design — so the credential stops being masked.

**Why:** `substitute()` applies `_PII_PATTERNS` **in list order** and the first pattern to match
a span claims it. Two patterns sit far earlier than `DB connection string` and swallow the
`user:pass@host` span:

- **UPI ID** `\b[a-zA-Z0-9._-]{2,}@[a-zA-Z]{2,}\b(?!\.[a-zA-Z])` matches `pw@dbhost` -> `UPI_ID`
- **Email** `(?<!\[)[^\s@\[\]]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b` matches `pw@db.example.com` -> `EMAIL`

`UPI_ID` and `EMAIL` are both **allowlistable** (verified: neither is in `_UN_ALLOWLISTABLE`), so
the value is labelled as something the gate is happy to let through. An IP or socket host matches
neither (digits fail `[a-zA-Z]{2,}`, and an IP has no alphabetic TLD), which is the only reason
the third case is refused.

**This is a pattern-ORDER defect, not a missing pattern.** Candidate fixes, smallest first, none
applied: (a) move `DB connection string` above `UPI ID`/`Email` in `_PII_PATTERNS` — one-line, but
it changes labelling for every input and wants a differential run over the corpus before it is
trusted; (b) tighten the UPI pattern so a `scheme://` prefix disqualifies it; (c) treat a span
that is *inside* a larger match as un-allowlistable regardless of which pattern claimed it, which
is the general fix and the largest.

**The new parametrized test cannot catch this**, by construction — it necessarily uses the one
sample that *does* reach the label (`postgres://user:pw@192.168.1.10:5432/app`). A regression test
for this gap has to assert the *hostname* form is refused, which fails today. Not added, so that
the suite stays green; this entry is the record.

Found while probing which `_UN_ALLOWLISTABLE` members are reachable at all, for the parametrized
test in the entry below (`scripts/probes/probe_unallowlistable_reachable.py`). 14 of 15 members
were reachable with a hand-written sample on the first try; chasing the fifteenth is what
surfaced this.

---

## Mutation testing of `gate.py` and `guard.py`: 17 survivors, and a set whose members are individually unpinned (found 2026-11-23)

Measured, not estimated. 50 hand-written mutants (30 `gate.py`, 20 `guard.py`), each applied,
tested, then restored via `git show HEAD:`, run in a dedicated worktree on `uni/exec` so the
main checkout was never touched. Test set: the nine files that touch either module —
`test_gate test_guard test_engine test_stream test_cli test_observe test_scout test_screen
test_ask_pipeline_drift` = **882 passed + 5 xfailed in ~36s** on a clean tree. **17 of 50
mutants survive that entire set.** This is the campaign `.claude/skills/test-strategy` names
as "the largest real gap today" (its Ceiling, item c).

**Instrument notes, because a mutation result is only as good as its test command.** A first
pass used only `test_gate.py` + `test_guard.py` (61 tests, 0.06s) and then a six-file set that
omitted `test_cli.py` — which produced one false survivor, `add_allow`'s `_UN_ALLOWLISTABLE`
guard, genuinely killed by `tests/test_cli.py::test_allow_add_rejects_unallowlistable`
(line 7125). A narrow set inflates survivors, which is the safe direction, but it must be
corrected before the list is acted on. Two traps cost real time and will recur:
`tests/test_privacy.py` **does not exist** and pytest exits **4** on a missing path, refusing
to run even the valid files; and **zsh does not word-split an unquoted parameter expansion**,
so `FILES="a.py b.py"; pytest $FILES` passes one nonexistent path and silently collects
nothing *while looking like a clean run*. Pass literal arguments.

### The root cause worth fixing once instead of fifteen times

`_UN_ALLOWLISTABLE` has **15 members** (re-counted 2026-11-23) and the tests pin only a
subset, so **any single member can be deleted with nothing failing** — `CVV` and
`SECRET_TOKEN_IN_CONTEXT` both verified removable. That is the **INVARIANT ENUMERATION RULE
applied to set membership** rather than to call sites: the same shape as the four recurring
instances CLAUDE.md already records, on a new axis. One parametrized test over the set itself
closes all 15 at once and is the cheapest high-value item on this page. `_NEVER_QUEUED` wants
the same treatment.

### Survivors — a secret reaching disk or cloud

- **`gate.py:240`** — remove `if ph in pre_keys: continue` and vault placeholders fall into the
  queue loop; that loop's own `continue` covers only `_UN_ALLOWLISTABLE`/`_NEVER_QUEUED`
  prefixes, so a `REDACTED_*` placeholder reaches `privacy_queue.jsonl` **with its cleartext
  value**. No test asserts that a vault secret never reaches the queue after `two_pass_gate`.
  *Independently reproduced in a second session against the full 882.*
- **`gate.py:284`** — drop `re.escape(entry["value"])` in `vault_queue_entry` and a value
  containing `(` or `+` yields a pattern that never matches (or raises in `substitute`), so the
  secret silently stops being masked. No test vaults a value with regex metacharacters.
- **`gate.py:218`** — drop `existing_mapping=mapping` on the person pass and earlier
  EMAIL/PHONE placeholders leave the mapping, so the cloud response restores wrongly and emits
  raw `[EMAIL_1]` tokens. Reproducing it needs `gate_name_detection` on plus a found name, and
  calls the real `fm` (~97s).
- **`gate.py:26` / `gate.py:24`** — `CVV` and `SECRET_TOKEN_IN_CONTEXT` removable from
  `_UN_ALLOWLISTABLE`; each then becomes allowlistable *and* queueable. See the root cause above.

### Survivors — injection detection

- **`guard.py:68`** — NFKC changed to NFC in `neutralize`, so a fullwidth/compatibility-form
  phrase evades both `_INJECTION_PATTERNS` and the sentinel-breakout strip. No test uses a
  non-ASCII form of an injection phrase.
- **`guard.py:128`** — `sanitize_fact`'s `_INJECTION_PATTERNS` scan is deletable outright;
  warm-context facts containing "ignore previous instructions" stop being flagged, and the
  caller keeps them. The existing `sanitize_fact` tests cover only the control-char, bidi and
  tag paths.
- **`guard.py:78-81`** — `neutralize` keeps *stripping* bidi/control payloads but stops
  **reporting** them: silent sanitization with no audit finding. Those findings are asserted
  only through `sanitize_fact`, never through `neutralize`.
- **`guard.py:52` / `guard.py:50`** — the C1 upper bound (U+009F) and the tag-range lower bound
  (U+E0000) are each unpinned; shrinking either range by one codepoint is invisible.

### Survivors — correctness and availability

- **`gate.py:52`** — `json.JSONDecodeError` removable from `load_allowlist`'s except, so a
  corrupt `allowlist.json` raises on **every gated dispatch** instead of degrading to an empty
  list. No test writes a corrupt file and calls the gate.
- **`guard.py:157`** — the `_SCOUT_TRIAGE_CONTENT_CAP` slice is removable, sending unbounded
  fetched content to the local triage model (that mutant's run took 59s, against ~36s clean).
- **`gate.py:144` / `gate.py:262`** — queue normalization and `queued.add(norm)` both
  removable; two values differing only in case or spacing get queued twice.
- **`gate.py:236`** — `>=` to `>` in the stage-rank update, so a later error of *equal* rank no
  longer overwrites and provenance reports the first error rather than the latest.
- **`gate.py:248`** — `del mapping[ph]` removable after an allowlisted value is un-redacted, so
  `masked_count` and the cockpit receipt overstate what was actually masked.
- **`guard.py:34`** — `you are now\b` loses its `\b`. Only a precision regression ("you are
  nowhere" flags), but there is no negative test at all.

**Nothing in `src/` was changed.** Every mutant was restored and `git status --short` confirmed
clean after each one and at the end. 2026-11-23.

---

## Verification sweep 2026-11-20 — 11 pre-November entries re-run against live code

*Chirag asked for the cheapest clearing pass first: re-run each entry's own reproduction
rather than trust its age, per this file's header rule. **Result: 2 retired, 1 deduplicated,
8 confirmed still live with fresh evidence.** The headline is the uncomfortable one — this
backlog is NOT stale. September entries reproduce today, some down to exact call-site counts.
Entries below carry no "re-verified" stamp individually; this block is the stamp, so nobody
re-derives these in a month.*

| entry | verdict 2026-11-20 | evidence |
|---|---|---|
| W1 "nowhere to live" (09-27) | **RETIRED** | `WIDGET-w1-START` present in `orbit.html`; shipped Cycle 80 |
| ThreadPoolExecutor caution (09-05) | **RETIRED** | only `with` form is `retrieval.py:166`, has no timeout so defect cannot apply; both real deadline sites use `shutdown(wait=False)` |
| one test reads real `kage.db` (09-14) | **DUPLICATE** | same root cause as the 2026-11-13 `runtime.store` entry, which has the worse symptom |
| `config.data` non-dict (10-18) | still live | reproduced in a temp home: `"[]"` returns a `list`, `.get()` raises `AttributeError` |
| `_call_arm` `mask_map` (09-05) | still live, exact | 6 call sites, exactly 1 (`engine.py:57`) passes it; same five files omit |
| `get_correction_rates` cursor (09-14) | correctly deferred | 0 callers in `src/` — premise holds |
| `arm_reaches_network` fail-OPEN (09-28) | still live | executed: `arm_reaches_network('totally-unknown-arm','personal')` -> `False`, i.e. an arm absent from config reads as **local**. `_EGRESSING_TRANSPORTS = ('sse','browser','http')`, and the default for an unknown arm is `stdio` |
| no notification pipeline (10-17) | still live | 0 matches for any notification mechanism in `src/` or `scripts/` |
| gate not applied to observations (09-07) | still live | `two_pass_gate`/`_disclosure_gate` count in `observe.py` **0**, `monitor.py` **0** |
| todo widget has no pipeline (10-18) | still live, **worse** | no writer in `src/`; the rendered brief is 66 days stale — see that entry |
| `privacy review` `[v]ault` keystroke (10-17) | still live | `typer.prompt("[v]ault / [a]llow / [s]kip", default="s")` then immediate `add_pattern()`; **0** confirmation prompts in `privacy.py`. `[a]llow` is equally unconfirmed |

**Two instrument failures worth recording, both caught before they became verdicts.** A bare
grep for a db path matched five innocent test files; a grep for `gate` in `monitor.py` matched
a *comment about the dev-workflow gate*, not the privacy gate. A third badly-scoped grep pulled
a 2.6 MB model vocab file out of `scripts/experiments/`. **Treat any sweep verdict without a
quoted reproduction as unverified** — see [[feedback_validate_the_instrument_before_diagnosing]].

**Not swept:** ~14 pre-November entries are parked ideas, brainstorm pointers and explicit
deferrals. A verification sweep structurally cannot retire those — they have no reproduction
to re-run, only a decision to make., agent-to-agent feedback, and a gold-example corpus (not planned, needs brainstorming; parked by Chirag to clear backlog first)

*Chirag's framing: kage present everywhere, monitoring, holding local context, taking targeted
screenshots, managing the Mac — the MEDIATOR level. Three sessions of brainstorming converged
on the items below. **Parked deliberately**: clearing this backlog is the pressing matter.
The measurements are the reason this entry exists — they cost real time and will not survive
a compaction.*

### Measured 2026-11-20 — do not re-derive

```
scout.py reads of approval/rejection/outcome/feedback      0    deposits, never learns
agents importing each other (scout/librarian/monitor/franky) 0  no coupling; handoffs via files/DB
librarian.py feedback refs (EPM Cycle 24 + CTM Cycle 25)   7    the ONE agent that learns
observation records in ~/.kage/monitor/                    386  across 6 days
consumers of the observation stream                        1    monitor.py (07:00 digest only)
reads of observations in engine/answer/warm/retrieval       0    nothing at answer time
observation record keys                            findings, ts   NOT app/window/url
scripts/probes/ · scripts/experiments/ · live_checks/  151 · 55 · MISSING
docs/backlog.md open items                                 143
privacy queue pending (oldest 2026-08-22, ~90 days)         8
occurrences of "queue" in orbit.html (the active layout)    0   HITL has no surface in daily use
kage-corrections notes                                     245  unpaired: no reference answer
shortcuts defined on this Mac                                0   /usr/bin/shortcuts run EXISTS
serve_token pinned in config / API reachable          yes / 4-of-4 endpoints HTTP 200
```

### The findings those numbers support

1. **Scout's loop is open.** Its cards go into `approval_queue`, get decided, and Scout has
   never read a verdict. Librarian already learns from its own rejections and approvals
   (Cycles 24/25) — the mechanism shipped and was never generalised. Closing Scout's loop
   needs no new infrastructure: the decisions are already in the table.
2. **kage already senses more than it uses.** The AX daemon has logged since Cycle 16 and
   nothing in the answer path reads it, so kage cannot say what you were doing an hour ago.
   The bottleneck is attention, not perception — adding sensors first would be the wrong move.
   Note the record shape is `{findings, ts}`, **not** app/window/url, so a baseline for any
   prediction-error ("curiosity") detector would need the schema widened first.
3. **The HITL surface is missing in daily use**, not ignored. `cockpit_layout` is `orbit` and
   Orbit has zero queue mentions, which is why an item sat 90 days. Three of the 8 pending
   privacy items were generated by `kage learn` on 2026-11-19 — the producers work fine.
4. **Franky's loop is general.** `contract -> feasibility -> sealed test -> N local attempts
   -> gallery -> human pick -> diff, never commits` has nothing widget-specific in it. A
   backlog defect with a reproduction is an *easier* contract than a widget, because the seal
   writes itself (failing test passes, suite still green). 172 lines of this file carry a
   reproduction or a `file:line`.

### Decisions taken in the brainstorm

- **D1 LOCKED (Chirag, 2026-11-20): build a NEW research agent; do NOT repurpose Scout.**
  Repurposing in place would silently kill the Tier 1/Tier 2 news digest. Keeps both
  capabilities rather than trading one for the other.
- **D2 Chirag's direction: escalate to Claude first to produce a perfected version, so local
  learns from set examples.** This answers Cycle 65's own open question directly — that cycle
  got +28.4pp in-distribution and **flat on A5**, concluding the tune *"learned the task
  generator's distribution, not the underlying habits"*, and that **the open question is the
  training-data source, not the mechanism** (toolchain proven end to end). Note this
  *strengthens* the 7-step gate's learning-signal rationale rather than weakening it: today's
  245 correction notes are **unpaired** (no reference answer), whereas a gold version makes
  local's attempt at the same task yield a diff and a score. Precedent already locked: the
  AGENT-CODE EXCEPTION makes agent code cloud-authored with the check moved to execution.

### Open — belongs to Chirag, nothing locked

- What is the new research agent's scope? Candidate: gather and validate what's needed to
  build or verify a thing, feeding `scripts/live_checks/` (missing; the test-strategy skill
  calls a golden set *"the single biggest missing piece of kage's test surface"*).
- Gold-corpus scope: code and tests only, or pitches/reviews/cycle docs too?
- What certifies a gold example as trainable — the sealed test, or Chirag's explicit nod?
  (Same authority question as always; see [[feedback_authority_needs_a_replacing_check]].)
- Cost ceiling on "escalate everything" — unbounded by construction without one.
- Does the inbox interrupt, or is it glanced at? Decides Orbit widget vs menu bar vs
  notification. Unanswered across three sessions.
- "Skill list" in Chirag's four-list sketch (backlog / skills / agents / findings): kage's own
  capability registry, or the `.claude/skills/` files? The first is missing; the second exists
  and is merely invisible.

### Risk worth stating now

A gold corpus drawn only from this repo teaches local **kage**, not general competence. That
is correct for the purpose, but the eval must then be kage tasks, not a generic held-out set —
which is exactly the mistake Cycle 65 made the first time.

### jugaad routes found but not taken (cheap, measured available)

- **Shortcuts as a fifth arm transport.** `/usr/bin/shortcuts run` exists; every app shipping
  Shortcuts actions (Notes, Reminders, Messages, Music, Files, Safari) becomes reachable with
  **no OAuth and no osascript fragility**, and could retire some brittle osascript arms.
- **Siri -> kage for free.** One Shortcut with a Run Shell Script action is voice-addressable
  immediately ("Hey Siri, Kage Status"). No voice stack, no wake word, no TTS build.
- **macOS 27 Shortcuts triggers**: screenshot-taken and notification-received are new in 27;
  a Wi-Fi-change trigger would replace Travel Mode's 30s polling watchdog with an event.

## Idea 2026-11-17 — Slack as kage's announce surface, and the bigger question of kage running Slack (not planned, needs brainstorming)

*Not a cycle; nothing designed. Slack.app installed and Anthropic's Claude agent added to a
solo workspace ("Kage") the same day. **Amended 2026-11-18** with three inbound options and a
probe, a narrowed finding, and the always-on cost that moved the recommendation from a
persistent socket to a poll — the two blocking problems below are unchanged by all of it.*

**What prompted it.** The workspace is **just Chirag**. With no teammates there is no thread
to summarise and no decision to recover, so the Claude agent's usual case is empty, and for
"Claude on my phone" the Claude mobile app is the better client on the same Pro seat. The
direction worth something is the opposite one: a place **kage** posts to, reaching the phone
with no client to build — a channel per agent or per side project, so Franky and the others
report progress and he catches up by scrolling.

**Measured 2026-11-17 — do not re-derive:**
- No Slack MCP server configured (18 connectors, none Slack), no `slack` CLI, no Slack token
  in the environment. Any write path is new work. **Amended 2026-11-18:** nothing exists today
  still holds, but *how* kage would ever reach Slack is no longer an open question — see the
  three inbound options below.
- Synthetic keystrokes into Slack are **silently dropped**: `osascript ... keystroke` exited 0
  against the confirmed-frontmost `Claude (DM) - Kage - Slack` window and the composer stayed
  on its placeholder. A no-op that reports success.
- A bot-posted message is a different input class from a human DM and apps commonly ignore it,
  so driving the Claude agent from a script risks a **false negative**, not a test.
  **Narrowed 2026-11-18 — as first written this over-generalised.** It applies only to
  *driving the Claude agent*. It does not apply to kage having its own Slack app: a message
  or command Chirag types himself is human-initiated, so asking kage for Franky's status in a
  channel never meets the problem.
- `~/.kage/franky/ledger.jsonl` already is the event stream, and it splits cleanly: of 2,735
  events ~2,500 are machine chatter (`safety_check` 1771, `proc_end` 246, `proc_start` 187,
  `sealed_assert` 178, `state` 127) and ~100 are human-meaningful (`correction` 42,
  `variant_kept` 17, `job_created` 11, `feasibility` 11, `go` 9, `sealed` 9, `variant_failed`
  9, `rejected` 5, `picked` 2, `went_live` 1). Franky's whole history is ~70 postable messages.

**Measured 2026-11-18 — three ways in, C recommended, B rejected:**

- **A — a Slack app in Socket Mode.** Slack's own transport for apps that cannot
  accept inbound HTTP: the app opens an **outbound** WebSocket to Slack and receives events
  over it. No public URL, no tunnel, no inbound port, and nothing about `serve.py`'s localhost
  binding or its Host/Origin guards changes. Probed three ways rather than read off the docs,
  so a 404 could not be mistaken for a verdict:

  ```
  api.test                        {"ok":true,"args":{}}               <- reachable at all
  apps.connections.open           {"ok":false,"error":"not_authed"}   <- method exists
  apps.connections.nonsense_xyz   HTML 404 glitch page                <- absent looks different
  ```

  A structured `not_authed` where a nonexistent method returns HTML is the positive control:
  the endpoint is real, reachable from this machine, waiting only on an app token.

- **C — poll on a launchd interval. Added 2026-11-18, and it displaces A as the
  recommendation.** The announce direction never needed a connection at all (an incoming
  webhook is a one-shot POST), so the persistent socket only ever bought the *inbound* half.
  Polling `conversations.history` from a cadence job buys the same half with no daemon to
  supervise and no reconnect logic. The deciding argument is this machine, not resource cost:
  **a WebSocket breaks on every sleep and every network change**, and both are routine here —
  away mode runs lid-closed, Travel Mode switches to the Pixel hotspot by design. A poll
  misses a tick and catches up; a socket has to detect and recover. It also reuses a pattern
  already in the repo (Monitor's `StartInterval` jobs) rather than adding a new always-on
  process class.
  **What C costs:** slash commands become impossible. Slack delivers `/kage ...` as a
  synchronous HTTP POST expecting a reply inside 3 seconds, to a public URL or over the Socket
  Mode socket — there is no polling path to it. The trigger becomes a plain message
  (`kage: franky status`), so no autocomplete, no ephemeral replies, and latency equal to the
  poll interval.
  **Rate limits, verified 2026-11-18 against Slack's own changelog** (`docs.slack.dev/
  changelog/2025/05/29/rate-limit-changes-for-non-marketplace-apps/`) — the restriction is
  real and **does not apply to kage**:
  - It is real and the numbers are as feared: *"The new rate limits will be updated to allow
    1 request per minute and will return a maximum of 15 objects per request."* It hits
    **both** `conversations.history` **and** `conversations.replies`, *"effective immediately
    for applications created on or after May 29, 2025."*
  - But the scope is distribution, not recency: it applies *"only to applications that are
    commercially distributed outside of the Marketplace"*, and *"Internal customer-built
    applications are not impacted by these changes."* Internal apps keep *"50+ requests per
    minute"* with *"maximum and default values for the limit parameter are 1,000 objects."*
    A 5-minute poll of up to 1,000 messages is nowhere near that. **C has ample headroom.**
  - **The one inference, stated as one:** the page never defines *"internal customer-built"*,
    and never uses "single-workspace", "private" or "never distributed". That kage's app is
    internal rather than commercially distributed is the ordinary reading and near-certainly
    right, but it is read off an undefined term, not quoted. Confirm on the app-creation
    screen, which asks about distribution.
  - **Contingency worth knowing:** Slack's own suggested alternative for apps hitting these
    limits is *"the Events API or the forthcoming Real-time Search API"* — the push direction,
    i.e. A. So C does not degrade gracefully if the exemption ever stops applying: at 1 req/min
    and 15 objects it is unusable, and the fallback is the persistent socket.
  - Discarded: a blog claimed a 2026-03-03 enforcement date for *existing* non-Marketplace
    apps. Not on Slack's page, rank 5 against rank 2, and moot for an internal app.

- **B — a claude.ai connector. Rejected.** A connector is reached by Anthropic's servers, so it
  needs a public inbound URL. kage listens on `127.0.0.1` behind a Host allowlist
  (`src/kage/serve.py`), and `mcp_server.py` is **stdio only**, with no HTTP listener at all —
  so B is not a config change, it is putting kage on the internet. That inverts the project's
  premise and buys nothing A does not already give.

Worth recording about the repo rather than about Slack: a Slack-side agent reads `origin/main`,
which on 2026-11-18 sat at **2026-11-05** against a local HEAD of 2026-11-17 — 28 unpushed
commits and 58 uncommitted files behind. Any such agent answers from a fortnight-stale tree and
gives no sign that it is doing so.

**Design shape, if built.** One-way out: an incoming webhook per channel — no OAuth, no MCP,
no bot-input problem. **Pointer, not payload**: post `job q3 sealed · 4 variants kept · open
cockpit`, never contract text, generated code or note content. That is
`project_kage_presence_and_pointer_not_payload` applied, and it keeps egress minimal and the
channel skimmable. Thin slice: Franky only, one channel, the ~8 human event kinds, through
`two_pass_gate`; extend to Scout and the privacy queue only if the channel still reads well
after a week of real runs.

**Amended 2026-11-18 — pull, not only push.** The webhook shape above carries a tension the
first draft did not record: pointer-only posts keep egress minimal but leave the channel
unqueryable, while pre-posting enough payload to be useful is continuous, speculative egress of
things nobody asked to read. Any inbound path (A or C) dissolves it — the channel keeps the
thin pointers, and anything more is fetched only when Chirag asks. Egress becomes **discrete,
per-request and attributable** instead of a standing stream. The premise throughout is reuse:
Slack is already on the phone and already has threads, search and notifications, so this is
leverage on something that exists rather than one more surface to build in the cockpit and
then maintain.

**Blocking problems, both unresolved:**
1. **A new egress site.** Everything posted leaves the machine to Salesforce. It must go
   through `two_pass_gate`, and adding an egress site triggers the INVARIANT ENUMERATION RULE
   — re-enumerate all of them, as Cycle 27 did for the original eleven. That enumeration is
   most of the work, which is why this is a cycle and not an afternoon.
   **Still unresolved 2026-11-18.** A and C change the transport, not the fact — posting to
   Slack is egress whether a socket, a webhook or a poll's reply carries it. The pull shape above genuinely *narrows*
   it (less flows, each flow tied to a request Chirag made, each one a discrete auditable
   event) but a narrowed egress site is not a closed one, and the enumeration is still owed.
2. **Slack has no identity wall.** kage's memory is project x identity partitioned; one
   workspace is flat. With a second project posting there the partition survives only as
   channel-naming discipline that nothing enforces — the exact unenforced-invariant shape that
   broke Cycles 80, 59.3 and 85. Either channels mirror identity x project with a check, or
   Slack is declared `personal`-only and nothing else ever posts.
   **Still unresolved 2026-11-18.** No option touches this; a workspace is exactly as flat
   over a WebSocket as over a webhook or a poll.

**A cost Socket Mode adds, and the reason C now leads (2026-11-18):** A holds a **persistent
outbound WebSocket to Slack, always on** — outbound and TLS, so no new exposure, but a standing
third-party connection for a local-first project and another always-on daemon beside
`dev.kage.serve`, the three Monitor jobs and the away watchdog. Absent from the entry as first
written. **C removes it entirely**, at the price of slash commands. Neither option touches
blockers 1 or 2.

**The bigger question Chirag raised 2026-11-17, deliberately left open:** let kage *handle*
Slack — Monitor and the other agents maintaining conversations, Librarian managing which
identity a conversation belongs to, so the agents do real work instead of idling. Honest notes
rather than a plan:
- It needs **read and write** Slack access as the user, not a webhook: a Slack app with user
  scopes, or an MCP server. Much larger than the announce surface above.
- **It collides head-on with "All write actions require explicit user confirmation."** An agent
  maintaining conversations is autonomous messaging; gating every outbound message on Chirag
  defeats "kage handles my Slack". This is the **second** idea blocked by that same guardrail
  — the Curious lens is the first — and the resolution shape proposed there is the one to try
  here: *a membrane, not a wall*, where agents **draft** and promotion to sent needs Chirag.
- Librarian is today the sole memory writer and resolves the write identity of a **note**; it
  has never resolved the identity of a **conversation**, and those are not the same object.
  `project_arm_identity_pipeline_decision` is still open — write paths already ship with no
  identity gate, and this would be a large new one.
- Monitor digests macOS activity; "maintaining a conversation" is not something it does in any
  form today.
- Sequencing: Cycle 88 S9 has **partly** run (corrected 2026-11-23 — the fresh-context
  review ran and produced the WebRTC egress findings, and the ladder started and stopped
  `stuck` at variant 6 of 14; the ladder's full run and the nine forced failures as a
  recorded set are still open), Cycle 86 has not started, B1a is still deferred.

---

## Test junk in the real audit ledger renders as a provider in w4 (found 2026-11-04)

The Orbit quota widget (w4) shows a provider `totally` with model `unconfigured-provider-xyz`,
from **one** record in the real `~/.kage/audit.jsonl` (line 15, `ts 2026-08-24T17:21:00+05:30`,
`provider: "totally-unconfigured-provider-xyz"`, `outcome: "dispatched"`). It sits in a burst of
hand-run probes that day (`project: "diag4"` nearby), not a pytest leak. The record is **left in
place**: the ledger is append-only (Cycle 87 §6, D5b), and rewriting audit history to tidy a
widget is the wrong trade. Open, in order:
- [ ] Find what wrote it: a probe dispatching to a name absent from config still logged
      `outcome: "dispatched"`, which is itself suspect — an unconfigured provider cannot have
      been dispatched to.
- [ ] Stop probes writing to the real home (run them under a temp `KAGE_HOME`, as the test
      suite's autouse fixture already does).
- [ ] Optionally, a read-time filter in `/kage/limits` for providers absent from config *and*
      from the known-provider list — only if the record keeps recurring.

## The todo widget has no data pipeline and never had one (found 2026-10-18)

> **Re-verified 2026-11-20 (verification sweep) — still live, and worse than written.**
> There is **no writer** of `state/morning/*.md` anywhere in `src/kage/`: the only references
> are the reader at `webapi.py:1224` and a false positive at `warm_producers.py:222`, which is
> a `_day_part()` time-of-day label, not a producer. The disk confirms it — the file w1 has
> been rendering, `~/.kage/state/morning/personal.md`, was last modified **2026-09-15 04:11
> and is 66 days stale**. So the shipped widget is not merely unfed; it has been displaying
> hand-made static content from September for over two months, with nothing anywhere able to
> refresh it. Anyone reading w1 in the cockpit today is reading September.

*Not a regression — a gap nobody had named. Blocks the stated goal of "the todo widget shows
real data from Canvas, mail and calendar, split by identity."*

Orbit's W1 widget and the rails cockpit's morning brief both read
`~/.kage/state/morning/<identity>.md`. **Nothing writes it:**

```
git log -S "state/morning" -- src/     ->  empty, no commit has ever added a producer
~/.kage/state/morning/personal.md      ->  hand-written, 5 todos, last touched 2026-09-15
```

Cycle 79/80 built the display. Cycle 85 built the PII rail. The part in the middle — the thing
that turns a real source into todos — does not exist. Also, `~/.kage/config.json` has **no
`arms` key at all** and `identities.json` **does not exist**, so there is currently no
configured source to read and no axis to split on.

### Source survey, measured 2026-10-18 — do not re-derive

| source | state |
|---|---|
| **Calendar** | `~/Library/Calendars/`: **0 bundles, 0 accounts, 0 `.ics`**. `calendar_write.py` is write-only by design (Cycle 26 requested create-only access). No read command in config. **An empty source** — deferred. |
| **Mail** | **59,643 messages, 6 accounts (5 real + 1 dead), 50 mailboxes.** Read path proven; see below. Chosen as the first source. |
| **Canvas** | REST token not obtained. The token is a credential and belongs in the vault via `kage sensitive add`, entered locally. |

### Mail read path — proven, and better than the documented one

`~/Library/Mail/V10/MailData/Envelope Index` is plain SQLite and is **directly readable**: no
Mail.app, no AppleScript, no OAuth, no TCC automation prompt. Verified with Mail.app **not
running** — 59,641 messages, 59,544 with real subject text. A todo row (subject, date,
mailbox) needs **no message body**, so the 59,643 `.emlx` files stay closed.

**Schema trap:** `messages.subject` and `messages.mailbox` are **INTEGER foreign keys**, not
text. Reading `messages.subject` directly yields row ids like `40318`, and a test asserting
"a subject is present" passes on that junk. Join `subjects.ROWID` / `mailboxes.ROWID`.

**Freshness:** the on-disk store only advances while Mail.app runs — 12 days stale at
measurement. A consumer must surface its own staleness rather than imply live data.

### No metadata signal currently identifies a todo

| signal | count | note |
|---|---|---|
| `flagged` | 15 | newest is **2026-01-18**; rest run back to 2019 — flags are not used as a todo mechanism |
| unread, 14d | 102 (93 minus list mail) | promotional/social noise dominates |
| `is_urgent` | 4 of 59,642 | effectively unused |

Agreed direction anyway: build the producer with `flagged AND recent` as v1. It yields **0 rows
today by design** — the predicate is one line, a classifier can replace it later without
touching the pipeline, and flagging one email becomes a five-second end-to-end acceptance test.

*Not a regression — a gap nobody had named. Blocks the stated goal of "the todo widget shows
real data from Canvas, mail and calendar, split by identity."*

Orbit's W1 widget and the rails cockpit's morning brief both read
`~/.kage/state/morning/<identity>.md`. **Nothing writes it:**

```
git log -S "state/morning" -- src/     ->  empty, no commit has ever added a producer
~/.kage/state/morning/personal.md      ->  hand-written, 5 todos, last touched 2026-09-15
```

Cycle 79/80 built the display. Cycle 85 built the PII rail. The part in the middle — the thing
that turns a real source into todos — does not exist. Also, `~/.kage/config.json` has **no
`arms` key at all** and `identities.json` **does not exist**, so there is currently no
configured source to read and no axis to split on.

### Source survey, measured 2026-10-18 — do not re-derive

| source | state |
|---|---|
| **Calendar** | `~/Library/Calendars/`: **0 bundles, 0 accounts, 0 `.ics`**. `calendar_write.py` is write-only by design (Cycle 26 requested create-only access). No read command in config. **An empty source** — deferred. |
| **Mail** | **59,643 messages, 6 accounts (5 real + 1 dead), 50 mailboxes.** Read path proven; see below. Chosen as the first source. |
| **Canvas** | REST token not obtained. The token is a credential and belongs in the vault via `kage sensitive add`, entered locally. |

### Mail read path — proven, and better than the documented one

`~/Library/Mail/V10/MailData/Envelope Index` is plain SQLite and is **directly readable**: no
Mail.app, no AppleScript, no OAuth, no TCC automation prompt. Verified with Mail.app **not
running** — 59,641 messages, 59,544 with real subject text. A todo row (subject, date,
mailbox) needs **no message body**, so the 59,643 `.emlx` files stay closed.

**Schema trap:** `messages.subject` and `messages.mailbox` are **INTEGER foreign keys**, not
text. Reading `messages.subject` directly yields row ids like `40318`, and a test asserting
"a subject is present" passes on that junk. Join `subjects.ROWID` / `mailboxes.ROWID`.

**Freshness:** the on-disk store only advances while Mail.app runs — 12 days stale at
measurement. A consumer must surface its own staleness rather than imply live data.

### No metadata signal currently identifies a todo

| signal | count | note |
|---|---|---|
| `flagged` | 15 | newest is **2026-01-18**; rest run back to 2019 — flags are not used as a todo mechanism |
| unread, 14d | 102 (93 minus list mail) | promotional/social noise dominates |
| `is_urgent` | 4 of 59,642 | effectively unused |

Agreed direction anyway: build the producer with `flagged AND recent` as v1. It yields **0 rows
today by design** — the predicate is one line, a classifier can replace it later without
touching the pipeline, and flagging one email becomes a five-second end-to-end acceptance test.

## ~~README's per-file test tree has drifted on 5 files nobody noticed (found 2026-10-18)~~ — FIXED 2026-11-17 (Cycle 89 slice C)

- [x] **Fixed 2026-11-17**, see `docs/cycle-89-timeout-synthetic-and-test-tree.md` §4. Six
  files corrected to live collected counts (`test_claude_pool_seat.py` 43→58, `test_seams.py`
  22→25, `test_screen.py` 18→21, `test_scout.py` 99→101, `test_monitor.py` 72→73,
  `test_librarian.py` 69→70). `test_webapi.py` had already been fixed by someone else since
  this was written; two of the six were new. `scripts/probes/probe_readme_test_tree.py` added
  and wired into the release ritual; it reports 59/59 matching, sums **2139 = 2139** (as of
  2026-11-17; an earlier version of this line said 2110 = 2110, from a stale snapshot).

  **Corrected 2026-11-17 by cold review.** The same edit that fixed those six files was
  written from a snapshot of commit `57c09ba`, two commits behind HEAD, and *reverted* three
  counts that were already correct: `test_serve.py` 118→117, `test_franky_seal.py` 55→40,
  `test_webapi_claude_seats.py` 18→17. CI (`tests/test_docs_current.py`) was red on the stated
  total as well — 1971 claimed, 1972 real — because the total was derived by arithmetic instead
  of recomputed. Both restored against a live untruncated collection. The root cause was the
  release-ritual skill itself: step 3d prescribed `pytest --collect-only` for a line the CI gate
  enforces as a static AST count, two metrics differing by 163. The ritual now calls the gate's
  own `_test_totals()`, so the two cannot drift apart.

**Three corrections to what this entry said**, kept because each one is a trap:

1. **The proposed fix was wrong.** This entry said to extend `tests/test_docs_current.py` to
   assert each tree line "against its own AST count". Measured: **15 of 59 files have
   `ast != collected`** (`test_franky_seal.py` is 23 vs 55), so that check reports 15 false
   failures. README deliberately uses **two metrics** — the *total* is AST (what
   `test_docs_current.py` enforces, deliberately, to avoid running pytest inside pytest), the
   *per-file tree* is pytest **collected** counts. Both the original entry and the first pass
   at fixing it conflated them.
2. **It cannot be a pytest assertion**, for the reason above — hence a probe run from the
   release ritual instead. That is why it was never enforced in the first place.
3. **Two of the six were metric-mixing, not staleness** — `test_claude_pool_seat.py` (43) and
   `test_screen.py` (18) had each recorded that file's *AST* number into a collected-count
   tree. README now carries an explicit note naming which metric belongs where.

**Instrument failure worth not repeating:** the first pass derived these numbers from a cached
`pytest --collect-only` dump taken under `timeout 300` with stderr suppressed. It was
**truncated**, and one number derived from it (`test_franky_loop.py`) was wrong — README's
original 27 was correct and briefly got "fixed" to 22. The new probe caught it on its first
run. This is the project's own "counts never from truncated output" rule, broken while writing
a fix for drifted counts.

### Original entry, for the record

*Found during Cycle 85's release ritual. **Pre-existing** — all five were already wrong at the
commit Cycle 85 branched from, and Cycle 85 touched none of these files.*

---

## Cycle 89's three cold reviews — found, recorded, NOT fixed (2026-11-17)

*Three independent read-only subagent reviews ran over Cycle 89 (slice A, slice B, and the
cycle's own factual claims). The blockers they found were fixed before the commit; everything
below is real and deliberately left open. Each carries its reproduction so it survives past
the transcript.*

**A1 — HIGH. `RemoteDisconnected` bypasses the Cycle 53 provider fallback chain entirely.**
`src/kage/cloud.py:159`, `src/kage/answer.py:101` and `src/kage/embed.py:29` all catch
`(URLError, KeyError, IndexError, TimeoutError)`. `http.client.RemoteDisconnected` is an
`OSError` **and** an `HTTPException` but is none of those four, so a provider that hangs up
mid-request raises straight out of `dispatch_fn` instead of being converted to `CloudError` —
and `ask.py`'s fallback loop plus Scout's Cycle 53 provider chain never see it. That is the
exact failure Cycle 53 exists to prevent, on the shape (keep-alive / proxy hangup) most likely
to hit a remote provider. `answer.py` raises raw instead of `OllamaUnavailable` on the cockpit
path; `embed.py` runs on every `remember`/`reindex`. **Why it was missed:** the cycle's §2.2
enumeration was run against a two-shape model, then §2.3 discovered the third shape and the
grep was never re-run — the INVARIANT ENUMERATION RULE, broken inside a cycle that cites it.

**A2 — HIGH. A connection dropped *while sending* prints "unreachable".**
`src/kage/cli/commands/ask.py:335-337`. The `.reason` unwrap is applied to the **timeout**
branch only, but `urllib`'s `do_open` wraps *every* `OSError` raised inside `h.request(...)`
into `URLError(err)`. So a server that accepts and then dies during prompt-body upload arrives
as `URLError(BrokenPipeError)` — not a `ConnectionError`, not an `HTTPException` — and falls to
`else`. Reproduced with a server that accepts then sends RST (`SO_LINGER 0`). Scenario: a
16k-`num_ctx` prompt uploads while Ollama restarts, and the user is told "Is Ollama running?"
while it is running and had already accepted. Fix is one symmetric clause testing
`isinstance(e.reason, ConnectionError)`.

**A3 — MEDIUM. A live Ollama answering HTTP 404 prints "Is Ollama running?"**
`ask.py:338`. `urllib.error.HTTPError` ⊂ `URLError` ⊂ `OSError`, and is neither `HTTPException`
nor `ConnectionError`, so it lands in `else`. Reproduced against the running daemon with
`model='definitely-not-pulled:99b'`. `model` comes from `cfg.get("model", ...)`, so a stale
config key gives this permanently-false message forever while the real body (`model 'x' not
found, try pulling it first`) is discarded. Pre-existing, not a regression. A `code`-aware
branch is ~2 lines.

**A4 — MEDIUM. Two terms of the new handler have zero test coverage.**
`RemoteDisconnected` is simultaneously an `OSError`, a `ConnectionError` **and** an
`HTTPException`, so the one test covering it passes if you delete `http.client.HTTPException`
from the except tuple *or* `ConnectionError` from the elif — neither term is pinned.
`grep -rn "IncompleteRead\|BadStatusLine" tests/ src/` returns **zero hits**, yet both are
live-reachable through the real `_post_json` (truncated `Content-Length` → `IncompleteRead`;
garbage status line → `BadStatusLine`; both `OSError=False`). One test raising
`IncompleteRead(b"")` closes it.

**A5 — LOW-MEDIUM. Two `ValueError` paths still escape `_post_json`.** A 200 response with a
non-JSON body raises `json.JSONDecodeError` (reachable if `ollama_url` points at something that
is not Ollama, e.g. port 11435 or an intercepting proxy); an `ollama_url` of `""` or
`"http://[bad"` raises `ValueError: unknown url type`. The realistic typo —
`"localhost:11434"` with no scheme — *is* covered, yielding `URLError`.

**B1 — MEDIUM. The `pre_90d` `<synthetic>` guard has zero test coverage and carries 61% of the
effect.** `src/kage/claude_usage.py:236-237`. Delete those two lines and **all 40 tests in
`tests/test_claude_usage.py` stay green**; delete the *other* guard (`:252-253`) and exactly 3
fail. All three new tests place their record 1-2 hours in the past, so every one travels the
`records` loop. On the real cursor the split is `pre_90d` **296** / `records` **188**, so the
untested guard removes the larger share. Failure mode: a future session sees two near-identical
guards two lines apart, deletes the one that looks redundant, sees 40 green, and ships —
reopening this bug with the suite clean. **Fix is one test**: a `<synthetic>` record at
`now - timedelta(days=100)` alongside a real model of the same age; one `get_claude_usage()`
call suffices because `_scan_file` performs the rollover before returning.

**B2 — LOW. A third model-id grouping site exists and is unguarded (currently unreachable).**
`claude_usage.py:446` unions `by_model` keys with `correction_counts` keys, and the latter come
from note frontmatter (`cloud_model:`), never filtered — only the `by_model` half is protected
at `:417`. Unreachable today: the real corpus has four distinct values, none synthetic, and
both writers (`notes.py:59`, `scripts/probes/backfill_correction_models.py:36`) filter. Any
future writer stamping `cloud_model` from a raw transcript read produces a phantom
`<synthetic>` row in the correction-rate table. Related: that probe hardcodes the literal
instead of importing `_SYNTHETIC`, so the invariant lives in two places.

**P1 — MEDIUM. Both new probes can print a pass on a broken state.**
`scripts/probes/probe_ollama_timeout_shapes.py:54-62` — `_classify` returns a verdict for *any*
exception and never asks whether `(OSError, HTTPException)` would catch it first, so it reports
`unreachable` for a `JSONDecodeError` that tracebacks in production. Its stated job is evidence
for *reachability*, which is the one thing it cannot currently fail on. One line fixes it:
`if not isinstance(exc, (OSError, http.client.HTTPException)): return "UNCAUGHT"`.
`scripts/probes/probe_readme_test_tree.py` — `collected_counts()` never checks
`proc.returncode`, so a *partial* collection (one file with an import error) yields a non-empty
dict, skips the empty-guard, and is reported as README **drift** with the advice "update
README's tree to the collected counts" — which, if followed, writes the broken partial numbers
in. And `subprocess.TimeoutExpired` is not a `SystemExit`, so it escapes the `except SystemExit`
at `:85` and exits **1** (the drift code) although the docstring promises exit 2 for "the probe
itself could not run" — i.e. a truncated collection, the precise failure this cycle confessed
to, is reported as drift. Minor: `(ROOT/"tests").glob` is non-recursive, so a nested
`tests/sub/test_x.py` would be invisible to every check (no such file today).

**D1 — LOW. Neither new probe is registered in `scripts/probes/README.md`'s index.** The cycle
doc claimed the tree probe is "invoked by the release ritual"; that became true only on
2026-11-17 when step 9 was fixed. The index row is still missing for both.

`tests/test_docs_current.py` enforces the **total** and that every test file is *named* in the
tree, but not the per-file counts, so those rot silently:

| file | README says | reality |
|---|---|---|
| `test_webapi.py` | 127 | **168** |
| `test_scout.py` | 99 | 101 |
| `test_monitor.py` | 72 | 73 |
| `test_librarian.py` | 69 | 70 |
| `test_seams.py` | 22 | 25 |

Not fixed here deliberately: the release ritual scopes the per-file tree to "only the files
this cycle touched," and sweeping five other cycles' bookkeeping into an unrelated release
commit is exactly the mixing that rule exists to prevent. The real fix is to stop relying on
anyone noticing — extend `test_docs_current.py` to assert each `├── test_*.py  N tests` line
against its own AST count, which is the natural home for it and would have caught all five the
day they drifted.

## Cycle 85's name stage: 12 mutations survive, one guard is unreachable, no FM deadline (found 2026-10-18)

*All three from the whole-cycle cold review. The feature is **default off**, so none of this is
live today — but all of it becomes live the moment `gate_name_detection` is turned on.*

**1. Twelve mutations survive, on axes nothing tests.** 26 mutations were run during the cycle
and all were killed; a 25-mutation sweep by a fresh reviewer found 12 more that live. The ones
that matter:

| mutation | why it matters |
|---|---|
| `--schema` path → `/nope.json` | the whole stage silently becomes `exit-N`; **nothing fails** |
| the detection prompt → `"Say hello."` | the prompt is the entire basis of the slice's accuracy and has **zero** coverage |
| `gate_name_budget` ignored | the key appears once in the repo, in no test, with no type validation |
| `[:512]` carried truncation removed | see item 3 |
| both `answer_stream` provenance branches | neither streaming branch has a provenance test |
| ANSI stripping removed; `names`-is-a-list check removed; `_validate_names` dedup removed | each is a real guard with no test |

Two existing tests are weaker than their names claim: `test_raw_argv_pins_the_invocation`
asserts five flag *names* appear and pins neither the schema path, the prompt, nor argument
order; and `test_stage_status_is_optional`'s `assert isinstance(mapping, dict)` is
**unconditionally true** — it cannot fail.

**2. The rule-4 filter in `_person_patterns` is provably unreachable.** It drops a candidate
that is a substring of an existing mapping key. Brute-forced over every substring of real
placeholder keys (`[PERSON_1]`, `[EMAIL_12]`, `[CREDIT_DEBIT_CARD_1]`, …): **zero** survive
`_validate_names`, because every such substring is either bracket-bearing or matches
`[A-Z0-9_]+`. Since carried names are now re-validated too, nothing can reach it. It reads as a
live guard and is dead code. Its test only reaches it by monkeypatching past validation, so
killing that mutation gives no evidence about the shipped path. Decide: delete it, or keep it
as defence-in-depth with a comment saying it is unreachable by construction.

**3. The carried-name batch cap is disabled by construction.** `gate.py` calls
`fm._validate_names(carried, max_names=len(carried) + 1)`, which makes `len(kept) > max_names`
unsatisfiable. The real limit is the separate `[:512]`, which has no test and silently drops
carried names 513+ under status `ok`. The cycle doc's "F4/F7 fixed" row is corrected to
"partly".

**4. No request-level deadline on the FM calls.** `_person_patterns` never forwards a timeout
(30s default per call) and there is no `gate_name_timeout` to match `gate_name_budget`.
`_finish_buffered` makes `2 + len(history)` calls, so a 10-turn conversation is ~12 spawns —
a ~6 minute worst case on a path with no ceiling. Cycle 66's `agent_request_timeout` covers
`/v1/agent` only. Measured healthy cost is ~1.0s/call, so this bites only when `fm` wedges,
which is the state a deadline exists for.

**5. Minor:** the word-boundary rule is all-or-nothing, so a name with one non-alphanumeric end
loses the boundary at *both* ends — `["Iyer Jr."]` against `"SandIyer Jr. and"` masks mid-word.
Not a leak (`restore()` round-trips) but it corrupts the prompt the model reads. A per-end
conditional fixes it and passes the suite unchanged, which is itself the problem: nothing pins
the current form. Also, `two_pass_gate`'s docstring still documents exactly two passes and
never mentions Pass 3.

## `runtime.config.data` is dereferenced as a dict at ~40 sites and can return a non-dict (found 2026-10-18)

*Found while fixing Cycle 85 S2's F3. **Pre-existing and repo-wide** — S2 did not introduce it,
it merely added the 41st site and was forced to guard itself locally.*

`Config.data` (`config.py:25-30`) catches `OSError`/`ValueError` and returns `{}`. But a
`config.json` holding `[]`, `null`, `3` or a bare quoted string is **valid JSON** — it parses,
returns a non-dict, and every `.get(...)` on it raises `AttributeError`. Measured: 16 direct
`config.data.get(` sites plus 24 that bind `cfg = runtime.config.data` and then `.get` it.

```
config.json = "[]"   ->  AttributeError: 'list' object has no attribute 'get'
```

**The one-line fix at the source is not obviously correct, which is why this is a decision and
not a chore.** Making `Config.data` return `{}` for a non-dict would fix all ~40 sites at once —
but it converts a loud crash into *silent empty-config behaviour*, which is worse almost
everywhere: a user whose config is a JSON array would silently get every default instead of an
error naming the problem. The gate is the exception, because D2 requires it to fail open, which
is why `gate.py` carries its own `isinstance` guard rather than waiting for this.

Options, none chosen: (a) normalize in `Config.data` and accept silent defaults; (b) validate
loudly once at startup and in `kage doctor`, leaving `data` as-is; (c) leave it, and guard only
at sites that must not crash. **(b) is the likely answer** — it keeps the loud failure while
giving it one honest place to be reported — but it needs its own slice.

## Pass 3 partial-masks overlapping (non-nested) names, under status `ok` (found 2026-10-18)

*Cycle 85 S2 cold review, finding F5. Reachable only when `gate_name_detection` is on, which
is **default off** today.*

`_person_patterns` sorts candidates longest-first, which is a correct topological order for
**containment** (`"Iyer"` inside `"Meenakshi Iyer"`) and only for containment. Two candidates
that *overlap* without nesting still partial-mask:

```
FM returns ["Maria Lopez", "Anna Maria"];  text = "Anna Maria Lopez called"
  ->  'Anna [PERSON_1] called'   {'[PERSON_1]': 'Maria Lopez'}   status 'ok'
```

Same shape as the F1 defect S2 fixed, and the same consequence: part of a person's name
reaches the cloud while provenance reports a successful mask. **Sorting cannot fix this
class** — it needs either a single alternation compiled in one pass, or an interval merge over
the match spans before substitution. Lower reachability than F1 (requires FM to emit two
genuinely overlapping spans in one response), which is the only reason it was not fixed in S2.

## Pass 3 may miss names when text and detector disagree on Unicode normalisation (found 2026-10-18)

*Cycle 85 S2 cold review, finding F8. **Unmeasured** — flagged as a measurement gap, not a
proven defect.*

A name returned in NFC will not match text stored as NFD (`"José Álvarez"`), and the stage
reports `ok`. `guard.neutralize` NFKC-normalizes its input; `gate.two_pass_gate` does not.
This matters most on `pii._gate_text`, the Monitor AX daemon path, because macOS AX and
filesystem text are frequently NFD. **What is not known:** whether `fm` emits NFC, NFD, or
passes through whatever it was given. Measure that before deciding whether to normalize, and
note that normalizing the *text* would change what the gate returns to every caller, so the
likely fix is normalizing only the comparison, not the payload.

## `privacy review` [v]ault is one keystroke to an irreversible silent pattern (found 2026-10-17)

**Confirmed 2026-10-17** by reading `gate.vault_queue_entry()` (`src/kage/gate.py:202`):

```python
add_pattern(label, re.escape(entry["value"]))
```

Pressing **[v]** in `kage privacy review` writes that value into the **vault**, which Pass 1
applies **silently** — label never leaks, output is `[REDACTED_N]`, no queue entry, no
explanation anywhere. And `re.escape` adds **no word boundary**.

So vaulting the value `Rose` once makes every future `Rosemary`, in every gated text, render
as `[REDACTED_1]mary` **forever**, with nothing in the system able to say why. The reviewer
sees one keystroke; the consequence is permanent, global and invisible.

**Fix, which needs no biometric and works over SSH:** a typed confirmation that **shows the
exact pattern about to be added** before writing it. Optionally anchor short values with word
boundaries, though that is a behaviour change to think about separately.

**Why it is not in Cycle 85:** that cycle chose (D3) never to queue `PERSON` hits, so names
cannot reach this path from the name stage. The defect is **pre-existing and applies to every
other PII type already queued** — it is not created by Cycle 85 and should not be bundled into
it. See `docs/action-presence-classification.md` §8, which found it while classifying actions
by whether they need a human present.

---

## Touch ID is available and unused — record of where it would and would not help (found 2026-10-17)

**Not a defect — a capability note, so it is not re-researched from scratch.** Touch ID is
enrolled on this Mac and UV-capable, but measured ceilings rule it out for most of kage:
a launchd daemon can never use it (`-1004`), over SSH it raises a sheet on the physical screen
with **no timeout** and hangs indefinitely, and a persistent Secure Enclave key cannot be
stored (`-34018`). Full mechanics in the `reference_touchid_local_auth_ceiling` memory note.

**Where it would genuinely fit, if ever:** presence-at-the-moment-of-consequence for the three
actions classified UV-worthy in `docs/action-presence-classification.md` §7 — `privacy review`
[v]ault, `allow add`, `identity set-class`. All interactive, none in a daemon.

**Why it is not scheduled:** the marginal gain is narrow (someone with shell access to an
already-unlocked Mac), and the real weak joint is *who is allowed to ask* — an ad-hoc-signed
interpreter can be invoked by any local process. Closing that needs caller-code pinning or a
root-owned execute-only binary. Revisit only if a threat appears that this actually closes.

---

## No notification pipeline — a degraded state waits to be noticed (found 2026-10-17)

**Confirmed 2026-10-17**, while settling Cycle 85's D2. kage can *record* that something
degraded — `audit.jsonl`, a provenance field, a `kage doctor` row — but it has no way to
**tell Chirag** without him going and looking. Every indicator is pull, none is push.

This surfaced because Cycle 85's FM name stage is deliberately **fail-open**: when `fm` is
unavailable the gate proceeds with Pass 1+2 and names go unmasked that one time. That is the
right availability trade (the licence is versioned — `fm license --status` reports
*"FM1 version 1.1"* — so an OS bump needs interactive acceptance, and fail-closed would take
the whole broker offline until Chirag is at the keyboard). But it means a privacy-relevant
degradation can persist silently until someone happens to run `kage doctor`.

The same gap applies to every existing fail-open path: `arm_reaches_network` (above),
`_scout_triage`, the Scout deposit warnings, a dead SearXNG reporting `reachable: yes`.

**Not scoped.** Candidate surfaces already exist and are unevaluated against each other: the
cockpit (pull, already there), `ntfy`/Telegram to the Pixel (Cycle 69/70 already proved SSH
reach), a Claude Code mod toast, macOS `osascript display notification`, or the morning brief
— which has no producer today, so it would need one first.

**Why it is deferred rather than folded into Cycle 85:** routing is a different mechanism from
detecting, it needs its own decision about which surfaces and how noisy, and Cycle 85 is
deliberately one slice. Indicators ship there; delivery is this item.

---

## `arm_reaches_network` is fail-OPEN for any arm absent from config (found 2026-09-28)

**Confirmed live 2026-09-28**, while cold-reviewing `cycle-80`. `~/.kage/config.json` has **no
`arms` key at all** on this machine, and `arms.arm_reaches_network` (`arms.py:319`) reads the
transport from that config:

```
config arms key: ABSENT
  arm_reaches_network('browser'  ) -> False      <- 'browser' IS in _EGRESSING_TRANSPORTS
  arm_reaches_network('websearch') -> False
  arm_reaches_network('calendar' ) -> False
  arm_reaches_network('gmail'    ) -> False
  arm_reaches_network('totally_made_up') -> False
```

`register_arm` stores `_TRANSPORT_HANDLERS[transport] = handler` — **transport → handler, never
arm → transport** — so the real registered transport (`shell`, `browser`, …) is not readable by
that function. Every lookup falls through to the literal `arm.get('transport', 'stdio')`
default, and `stdio` is not in `_EGRESSING_TRANSPORTS`, so the answer is always `False`,
including for an arm name that does not exist.

**Why it matters:** Cycle 49 built this function precisely so a receipt stops claiming
*"nothing left your machine"* on a turn where a network arm ran. With no `arms` config, the
browser and websearch arms both report as local.

**Why no test caught it:** every test mocks it —
`grep -rn "arm_reaches_network" tests/` returns only
`monkeypatch.setattr(engine._arms, "arm_reaches_network", lambda ...)` in `test_engine.py`
(5×) and `test_stream.py` (1×). Nothing exercises the real function against real config. This
is the REAL-SCHEMA TEST RULE failure mode exactly: *"Monkeypatches can't catch schema drift."*

**Not yet established:** whether the browser/websearch arms are usable *at all* with an empty
`arms` config — if they cannot run, the receipt is never wrong in practice and this is latent
rather than live. **Check that before sizing a fix.**

**Also to fix:** `.claude/skills/cockpit-ui/SKILL.md` §5.5 and
`docs/cycle-80-w2v1-cockpit-orbit.md` §4.5 both assert the function "stays fail-closed."
Corrected 2026-09-28.


## ~~Found 2026-09-27 — W1 (todo list) is design-complete and has nowhere to live~~ — RETIRED 2026-11-20 (verification sweep)

*W1 shipped into Orbit in Cycle 80 and is still there: `grep -c "WIDGET-w1-START"
src/kage/static/orbit.html` returns 1, and w1 has a catalogue entry resolved through `FN`.
The "nowhere to live" premise is gone. **Note the todo widget's separate, still-open problem**
— it has no data pipeline — which is its own entry (found 2026-10-18), not this one.*

A full design pass produced a finished, verified widget spec —
[docs/cycle-79-w1v1-todo-list.md](cycle-79-w1v1-todo-list.md), first row in the new
[docs/widget-registry.md](widget-registry.md) — and in closing it out, two gaps this repo
already knew about (below) turned from abstract to blocking. Recorded here rather than
re-opened as a new thread, since both are already tracked:

- **Where does it mount?** The "Idea 2026-09-22 — the cockpit as an ever-changing widget
  hub" entry immediately below this one is still exactly where it was left: *"nothing
  decided, nothing sized."* W1 is the first widget with a real, finished design that idea
  would need to actually host. This entry does not resolve Dockview vs. Gridstack vs. a
  hand-rolled grid — it just means that question is no longer hypothetical. The smaller,
  faster path stays available regardless: a plain rail slot at the measured 204px/27.43px
  left-rail budget the pitch already computed, no hub required.
- **Does it need a drawer?** Chirag asked for one directly — *"we need a drawer as well,
  where we can pull up things from"* — while flagging both this and the cockpit-doc gap as
  known, deliberately deferred work, not a request to build either right now. Two are
  already shipped and working: the Scout digest drawer (Cycle 45.3) and the Queue drawer
  (see this file's sizing-measurement section below, "drawer body, topbar `qbadge`, and
  the `wq-*` summary"). If W1's compact rail view ever needs a full/expanded view, reusing
  that pattern is almost certainly the smaller lift over inventing a new mechanism — but
  whether W1 needs one at all is genuinely open; the mockup's tap-a-day reveal may already
  be enough.

Not touched by this entry: the fourth "Other" zone for undated items was discussed as
design intent but never actually built or rendered anywhere in the W1 mockup (pitch §5.3),
and the ack action's persisted "last acknowledged day" state (pitch §5.4) — both logged in
the pitch itself, not duplicated here.

---

A full design pass produced a finished, verified widget spec —
[docs/cycle-79-w1v1-todo-list.md](cycle-79-w1v1-todo-list.md), first row in the new
[docs/widget-registry.md](widget-registry.md) — and in closing it out, two gaps this repo
already knew about (below) turned from abstract to blocking. Recorded here rather than
re-opened as a new thread, since both are already tracked:

- **Where does it mount?** The "Idea 2026-09-22 — the cockpit as an ever-changing widget
  hub" entry immediately below this one is still exactly where it was left: *"nothing
  decided, nothing sized."* W1 is the first widget with a real, finished design that idea
  would need to actually host. This entry does not resolve Dockview vs. Gridstack vs. a
  hand-rolled grid — it just means that question is no longer hypothetical. The smaller,
  faster path stays available regardless: a plain rail slot at the measured 204px/27.43px
  left-rail budget the pitch already computed, no hub required.
- **Does it need a drawer?** Chirag asked for one directly — *"we need a drawer as well,
  where we can pull up things from"* — while flagging both this and the cockpit-doc gap as
  known, deliberately deferred work, not a request to build either right now. Two are
  already shipped and working: the Scout digest drawer (Cycle 45.3) and the Queue drawer
  (see this file's sizing-measurement section below, "drawer body, topbar `qbadge`, and
  the `wq-*` summary"). If W1's compact rail view ever needs a full/expanded view, reusing
  that pattern is almost certainly the smaller lift over inventing a new mechanism — but
  whether W1 needs one at all is genuinely open; the mockup's tap-a-day reveal may already
  be enough.

Not touched by this entry: the fourth "Other" zone for undated items was discussed as
design intent but never actually built or rendered anywhere in the W1 mockup (pitch §5.3),
and the ack action's persisted "last acknowledged day" state (pitch §5.4) — both logged in
the pitch itself, not duplicated here.

---

## Found 2026-09-27 — routing-confidence investigation: 3 buildable items, 5 dead ends not to re-derive

*Began as "should kage adopt Jev (TypeSafe's non-generative decision model)," became "can kage
get a calibrated decision signal locally at all." ~5,000 real model calls across 11 throwaway
scripts in `scripts/experiments/` (each with a `_results.json` beside it). **Zero `src/kage/`
changes.** The investigation reversed itself four times and one adversarial subagent cold
review killed five of its claims — so the dead-end list below is the more valuable half of
this entry. Every number here was computed, not recalled.*

### Buildable — ranked by evidence strength

- [ ] **B1 (one line): `_triage_simple` is non-deterministic in production.** `router.py:85-90`
  sends `{"model","prompt","stream","think"}` with **no `options` dict at all**, so it runs at
  Ollama's default sampling. Measured against the real function, 30 trials each:
  `"implement a function that reverses a string"` routed local **10/30**;
  `"compare a cat and a dog as a pet"` **28/30**; `"compare a list and a tuple in Python"`
  **1/30**. Same string, different destination, run to run. Fix is `"options": {"temperature": 0}`.
  Nothing else in this entry should be built before this.
- [ ] **B2: the `chat` fall-through answers hard questions locally, unlogged.** `_classify`
  (`router.py:37`) is a keyword matcher; a meaning-preserving rephrase moves **5 of 30**
  paraphrase groups to a different task class. 2 of those 5 are harmless
  (`code`↔`reasoning` both resolve to `claude-opus`), but **3 fall to `chat`** → `_candidates`
  returns `[]` → `ask.py:54` falls through both branches → **answered by the local 14B with no
  triage and no audit record**. Worst real case:
  `"implement a SAT solver with CDCL"` (`code`) vs `"write a SAT solver using CDCL"` (`chat`) —
  the keyword list has `write a function`/`write a script`/`write a class`, not
  `write a <anything else>`. Not "a different provider" — *no* provider.
- [ ] **B3: decision capture is the blocker behind every learning idea.** `ask.py:59-66` writes
  `auto_downrouted_local` **only on the local branch**; the cloud branch sets `cloud=True` and
  later emits a generic `"dispatched"` (`ask.py:144`) with no triage marker, indistinguishable
  from an explicit `--cloud`. Real `~/.kage/audit.jsonl` contains **exactly one**
  `auto_downrouted_local` record, ever, and it carries no question, no band, no confidence. A
  calibration set from it today is n=1 with zero features, truncated on the dependent variable.
  Existing records **cannot** be back-filled — the values were never captured. If built, log
  P(local), `task_class`, and the threshold in force; the band adds nothing over P(local).
- [ ] **B4 (research, biggest lever found): is kage over-escalating?** Local answers were judged
  adequate **79/90 (88%)** — including **13/15 on "hard" reasoning** — while the same sample
  routes **86.5%** of eligible questions to cloud. Do not act on this yet: the judge was
  FoundationModels, a *smaller* model grading a larger one, validated only on easy cases, so
  BAD labels are probably systematically missing at the hard end. Needs a stronger judge first.

### Dead ends — answered, with the reason, so they don't get re-opened

- [x] **Adopt Jev for triage — NO.** 3,000+ calls. Loses on latency (**480.5ms** avg vs Qwen3's
  **79.6ms**), is **not deterministic** despite being marketed as a decision model (10% flip
  rate, 3/30 questions; 5/990 parse failures), and requires the network. Wins decisively on
  *concurrent throughput* only (90-127 rps at a 150-simultaneous burst vs Qwen3's flat ceiling
  of ~14.6 rps, zero failures either side) — a workload kage does not have. Its one honest
  advantage was accuracy (**55.9%** band agreement vs Qwen3 46.7%, FM 40.0%) but that was
  scored against hand-written labels that later proved unreliable, see the methodology note.
- [x] **Fine-tune a local "Jev-like" decision model — NO, already tried.** Cycle 65 ran a real
  14B QLoRA: **+28.4pp in-distribution, zero on the target category.** Toolchain
  (QLoRA→GGUF→Ollama) is proven end to end; the blocker was the *training-data source*, and B3
  shows it has not moved.
- [x] **Route on a confidence signal — NO, both flavours failed the only honest test.** Scored
  against real judged outcomes ("was the local answer BAD"): verbalized band **AUC 0.667**,
  verbalized −P(local) **0.643**, answer-perplexity `frac_uncertain` **0.554**,
  −`mean_logprob` **0.555**. 0.5 is a coin flip. Perplexity is indistinguishable from chance.
  Scope was never large anyway: only **⅓ of questions are eligible** for triage at all
  (`_local_eligible` gates on `code`/`reasoning`, `router.py:54`) and just **6/89** of those
  are borderline — ~7% of a third.
- [x] **Raise `auto_triage_max_simple` 2→3 — NO.** It looked attractive because it tripled local
  routing (13.5%→43.8%), but that figure describes a hand-built sample that was 100% eligible
  and ⅓ hard *by construction*, not traffic. And paraphrase-induced route instability **grows
  with the threshold**: 1/25 groups flip at `max_simple=1`, 3/25 at 2, **5/25 (20%) at 3**.
- [x] **Use Ollama's `format=` schema-constrained decoding to batch triage fields — NO.**
  Measured **slower**, not faster: one 4-field schema call **1250.4ms** vs four sequential
  free-text calls **565ms**. (Reverses an earlier claim made in this same investigation. The
  single-field case remains untested.)

### Verified facts worth keeping

- [x] **Ollama 0.34.2 exposes `logprobs`/`top_logprobs`** on `/api/generate`, per-token across a
  full answer, and **returned logprobs are pre-temperature** — `t=1.0`, `t=2.0` and no-options
  are byte-identical. So measurements taken at `temperature: 0` do describe production. No
  truncation bias either: all 90 saved distributions have exactly 5 keys summing to 1.0000.
- [x] **P(local) — probability mass on bands ≤ threshold — is a well-calibrated predictor of
  what production actually does.** Mean absolute error **0.0477** across 15 questions × 30 real
  `_triage_simple` calls, and **0/6** saturated controls flipped. It predicts kage's own routing
  accurately; it does **not** predict correctness (that's the 0.643 above).
- [x] **FoundationModels is unblocked** (`sudo fm license` agreed 2026-09-23). ~**243ms**/call,
  **0/990** parse failures, and **fully deterministic with `--greedy`** (0.0 flip rate vs 0.3
  at default sampling). `fm respond` also has `--schema` and `--tool`, unexplored.
- [x] **FM-as-judge is a viable cheap cross-family label source** — 10/10 on a validation set
  including four subtly-wrong answers (backwards mutability claim, `return n * 2` for a parity
  check, `max(xs[:-1])` off-by-one). **Must be validated per domain**, not once on easy cases;
  see B4 for why that caveat is load-bearing.

### Methodology note — the mistake that produced three wrong conclusions

- [x] **Scoring a signal against labels of the same construct rigs the test.** P(local) is
  derived from the model's own difficulty rating; the labels it was first scored against were
  hand-written *difficulty* labels. It returned **AUC 1.000** (hard-vs-simple) and **0.982**
  (medium-vs-simple) — and **0.643** against real outcomes. That gap *is* the artifact. A
  perfect AUC should be read as a bug in the experiment, not a win. Recorded in memory as
  [[feedback_proxy_target_must_not_share_construct]]; sibling of
  [[feedback_validate_the_instrument_before_diagnosing]] — that one is about the instrument,
  this one is about the target.

---

## Found 2026-09-22 — Travel Mode's fallback fired FOR REAL, unattended, at the university

*The live test that had been blocked since Cycle 72 shipped. Not staged: Travel Mode was
switched on before leaving, the Mac hit a genuine outage on campus, and the watchdog acted on
its own. Log read directly from `~/.kage/state/travelmode/watchdog.log`, not recalled.*

```
17:32:03  Travel Mode activated
18:01:45  probe failed (consecutive=2) -> joining fallback network: Pixel
18:02:25  fallback join to Pixel did not restore internet
          ... 5 attempts total, each re-probed, each honestly reported failed ...
18:12:46  fallback join succeeded -- now on Pixel
18:30:22  probe failed (consecutive=1)        <- still intermittent AFTER the join
```

- [x] **The re-probe design is validated in the field.** Five consecutive joins reported
  *"did not restore internet."* `networksetup -setairportnetwork` prints failure and exits 0
  regardless — so an implementation that trusted its exit code would have claimed success five
  times and stopped trying. **This is the single design decision Cycle 72 was least able to
  prove by selfcheck, and it is now proven by a real outage.** Same family as
  [[feedback_validate_the_instrument_before_diagnosing]]: the tool lies, the re-probe catches it.
- [x] **SHARPENED the same day, and this is the stronger claim: `networksetup
  -setairportnetwork` is unreliable in BOTH directions, not just one.** The known behaviour was
  "prints failure and exits 0 regardless." At 20:59, rejoining the home SSID from the hotspot,
  it printed the opposite error — twice:
  ```
  Failed to join network <HOME_SSID>.
  Error: -3900  The operation couldn't be completed. tmpErr
  ```
  **The join had in fact succeeded.** The immediate re-probe read `SSID: <HOME_SSID>`,
  `IP: 192.0.2.10`, 0% packet loss. So the command emits failure text on success *and*
  success-shaped exit codes on failure — **its output is uncorrelated with reality in either
  direction, and the re-probe is the only trustworthy signal.** Anyone tempted to "improve"
  the watchdog by parsing this command's stderr for error strings would be building on sand;
  the current design (ignore output entirely, re-probe the network) is correct and should not
  be softened.
- [ ] **NEW behavioural finding, unobtainable from selfchecks: the join needed SIX attempts
  across ~11 minutes.** Nobody knew a successful fallback would take that long or that many
  tries. The current retry loop happens to survive it, but the *cause* is unknown — candidates
  are Pixel hotspot wake latency, DHCP lease timing, or the phone's radio still settling.
  Worth identifying, because an 11-minute recovery is a very different product than the
  "joins the hotspot" the cycle doc describes, and any future timeout/backoff tuning would be
  guessing without it.
- [ ] **The join succeeded and connectivity was still intermittent afterwards**
  (`18:30:22 probe failed`). So "on the hotspot" is not the same as "online." The log ends
  there only because Travel Mode was switched off manually at 20:59 on returning to the desk.
- [ ] **`net-guard` was NOT INSTALLED during the event** — confirmed live (`net-guard: NOT
  INSTALLED`). This is the sharp one: `scripts/net-guard.sh` exists **specifically** because
  Cycle 72's originating failure was at a university class and *"what the Mac did during the
  class cannot be recovered after the fact — the failure left no record of its own."* The
  recorder built for this exact scenario was switched off during a rerun of that exact
  scenario. The watchdog's own log saved the day here; net-guard would have added the
  per-probe SSID/gateway detail that would answer the six-attempt question above.
- [x] **GOTCHA, and kage already gets it right: `networksetup -getairportnetwork en0` returns
  "You are not associated with an AirPort network" while genuinely associated and online**
  (observed on `NUwave-guest`, with a working default route and 16ms pings). The reliable read
  is `ioreg -l -n AirPortDriver | grep IO80211SSID`, which returned `NUwave-guest` correctly.
  **Both `away-mode.sh:51` and `net-guard.sh:10` already use the `ioreg` method** — verified,
  not assumed. So no kage code is affected; the false reading came from an ad-hoc diagnostic.
  Recorded so nobody "fixes" a script toward the broken tool later. Belongs in
  `docs/device-vivobook-connectivity.md`'s sibling for this Mac, whenever that exists.
- [ ] **Cycle 72's known problem #2 was live the whole time and is still unfixed.** On campus
  the Mac sat at `10.101.146.143`, and on the hotspot at `172.21.82.229`; `authorized_keys`
  accepts only `from="192.0.2.0/24"`, so the phone button/tile could not reach the Mac in
  either state — i.e. **remote control is unavailable exactly when the fallback matters most**,
  which is what Slice 2 exists to fix and why it is still deliberately held (security-critical,
  touches `from=`). Second real-world confirmation, after the 2026-09-16 guest-Wi-Fi case.
- [ ] **The return trip is manual by design and that cost real cellular data.** Back at the
  desk, the Mac stayed on the Pixel hotspot with home Wi-Fi in range and would not return on
  its own. Deliberate (only one network was in range when Slice 1 was built), but now that a
  real round trip has happened it is worth deciding whether "prefer a known-good home SSID
  when it reappears" is Slice 5 or stays manual forever.

---

## Idea 2026-09-22 — the cockpit as an ever-changing widget hub, and the widget-generation pipeline behind it (not planned)

*Chirag's framing: instead of one monolithic cockpit, design small windows — widgets that
dock into the cockpit magnetically and pop out when wanted — so only what's needed right now
stays open. **The stated payoff is not the UI**: it is that once the widget contract exists,
generating widgets becomes a pipeline agents can run, and he can focus elsewhere. That
reframe is what makes this worth recording — a cockpit redesign alone would fail
[[feedback_ux_is_not_differentiator]]; a generation pipeline is core engine mechanics.
Web research run 2026-09-21/22, sources in-line below. **Nothing decided, nothing sized —
the one cheap measurement that would size it has not been run.***

### Mechanism research — what's ruled in and out, with reasons

- [x] **Document Picture-in-Picture is ruled OUT as the hub mechanism.** It pops arbitrary
  DOM into an always-on-top window and is now in Chromium *and* Firefox 151 — but it permits
  **exactly one PiP window globally**, across all pages and extensions; opening a second
  closes the first. Platform-level, inherited from OS PiP behaviour. Still viable for one
  narrow thing: a single "pin this panel while I work" affordance. Not the architecture.
- [ ] **Dockview** (`dockview.dev`) is literally this vision off the shelf — zero-dependency,
  MIT, with tabs, groups, splitviews, floating panels **and popout windows** (drag out to an
  OS window, drag back, re-dock). **The tension:** it's a TypeScript engine assuming a build
  step, and `cockpit.html` is deliberately one hand-rolled file with no npm/bundler. Adopting
  it means kage grows a frontend toolchain — a far bigger commitment than the feature alone
  justifies.
- [ ] **Gridstack.js** is the ponytail-shaped alternative: ~10KB min+gzip, zero deps, pure
  vanilla JS, MIT, purpose-built for widget grids with drag/resize/**layout persistence**,
  drops in via one `<script>` tag. Does in-grid magnetic snapping; does **not** do
  pop-out-to-OS-window. The real fork is this vs. Dockview, and it is a toolchain decision
  disguised as a library decision.
- [x] **Don't lean on macOS for the "magnetic" feel.** Apple's native tiling is the weak link
  — slower snap response than Windows 11, visible margins, no clean centre when tiling four
  on an ultrawide, which is why Rectangle/Magnet still exist. A design where widgets are OS
  windows and macOS supplies the snapping inherits that sluggishness *and* behaves
  differently on the Vivobook (Windows 11 snapping is better). **In-app docking performs
  identically on both machines and depends on no OS behaviour** — that argues for the
  cockpit owning its own grid, with OS windows as an escape hatch, not the foundation.
- [x] **Window Management API** (`getScreenDetails()`, precise multi-screen placement) is
  Chromium-only and explicitly **not Baseline** — Firefox/Safari absent, popup blockers still
  apply, needs a user gesture. Fine in practice (both surfaces are Chrome/Edge), but it is a
  Chromium-only nicety, never something to build the contract on.
- [x] **Precedent gotcha worth stealing from VS Code:** its floating editor windows behave
  exactly as described (drag tab out → floats; drag to the main window's edge → snaps back),
  and its known failure is that **aux-window layout is not preserved across restart** —
  floated windows return as tabs. If layout persistence matters, that is the part everyone
  gets wrong.

### The keystone, if this is ever built

- [ ] **Make `reaches_network` a REQUIRED, fail-closed field in the widget manifest** — no
  default, missing field means the widget refuses to register. A widget would be roughly
  `{id, endpoint, reaches_network, render}`, registered through a **closed** dispatch dict,
  the pattern Cycle 61's `_VIEW_HANDLERS` already set (never `getattr`, never
  string-to-attribute — that was a security decision). This single requirement does three
  things at once: it solves Cycle 76's D6 problem *structurally* instead of case-by-case; it
  applies Cycle 75's own hard-won lesson (default to `unknown`, **never** to `local`) at the
  registry level; and it makes it impossible for an **agent-generated** widget to lie by
  omission — a forgotten field yields a widget that doesn't run, not one that silently claims
  your data stayed home.
- [ ] **Agent-generated widgets are a new trust boundary, and it must be designed in from the
  start.** A widget is code rendered inside the cockpit, and the cockpit can reach
  `POST /v1/agent` — which is precisely why Cycle 48 added the CSP. So the pipeline needs a
  schema each generated widget validates against plus an approval step before it goes live.
  Same HITL shape kage already uses everywhere, so not new machinery — but retrofitting it
  after the first agent writes a working widget is the wrong order.
- [x] **Naive `?widget=<name>` + CSS-hiding is the trap, not the shortcut — CONCLUSION HOLDS,
  BUT THE STATED MECHANISM WAS WRONG TWICE. Corrected 2026-09-24 by independent
  re-derivation.** The record of both errors is kept deliberately, because the second one is
  the instructive one:
  - *v1 (wrong):* "`fetchAll()` polls every 60s, so every widget window polls **everything** —
    N× full poll load." Taken from CLAUDE.md's phrasing, never checked against the code.
  - *v2 (also wrong, in the opposite direction):* "`fetchAll()` only fetches 4 quota endpoints,
    so the trap is much **smaller** than stated." True about `fetchAll`, false as a conclusion.
  - *v3 (verified):* **every panel is a bare IIFE that fetches unconditionally at parse time,
    with no visibility gate.** Hiding all but one panel with CSS therefore saves **zero**
    network: **18 fetches still fire at load** (moving-line 834, providers 1169, warm+today
    via `apply()` 1343, `fetchAll`×4, openrouter 1543, claude-usage 1624, status 1654, monitor
    digest/activity/observations 1683/1691/1707, scout 1845, wall-integrity 1879, queue 2264,
    learn 2362, status+sparkline 2848/2867), plus all 3 persistent timers. Only
    doctor/audit/sessions are click-deferred. **Real per-page fixed cost: 18 requests + 3
    timers.** So the trap is real and larger than v2 claimed, for a reason neither v1 nor v2
    identified.
  - **The durable lesson:** v2 "corrected" v1 by checking one function and generalising from
    it. Checking the *named* thing and inferring the rest is the same failure as not checking
    at all — it just feels rigorous. Cf.
    [[feedback_validate_the_instrument_before_diagnosing]] and
    [[feedback_repo_history_claims_are_computed]].
- [ ] **PREREQUISITE SLICE, independently valuable: panels need lazy / visibility-gated init.**
  Because panels self-fetch at parse, *any* widget scheme inherits the full 18-request cost
  until this changes. Gating panel init on visibility is worth doing on its own merits (faster
  cockpit load, less `kage serve` load, fewer redundant calls — `/kage/status` and
  `/kage/openrouter-usage` are each fetched **twice** by unrelated panels today) and is a hard
  precondition for widgets being cheap. Do this before choosing any layout library.

### The sizing measurement — RUN 2026-09-24, independently re-derived

*First pass was done by the session itself and got 4 of 6 counts wrong; the numbers below are
a subagent's independent re-derivation, which re-ran every grep rather than trusting the
first pass. Treat the first-pass numbers as void.*

- [x] **Backend: 22 read functions** (`^(async )?def (get|list)_`), 21 of them actually
  fetched by the cockpit — near 1:1, so the backend genuinely is close to
  one-endpoint-per-concern. *(The first pass said 21, missing `async def get_today()` at
  `webapi.py:938` because the regex was anchored on `^def ` — and the missed one turned out
  to be the **most composite endpoint in the cockpit**.)* Total distinct URLs including
  writes: **35**, not the 25 a literal-string grep reports (9 POSTs go through variable URLs).
- [x] **"Panels share no composite reads" was FALSE. Four real composites:**
  - **`/kage/today` feeds 4 surfaces** — `morning-brief`, `today-events`, `todo-list`, and it
    calls `window.refreshTodayCount()` which counts `#today-events .tev` **DOM nodes** to set
    a *topbar* counter. Data → DOM → a different panel.
  - **`/kage/queue` writes ~10 element ids across 3 surfaces** — drawer body, topbar
    `qbadge`, and the `wq-*` summary. The file's own comment says the counts are DOM-derived
    **on purpose** so they cannot disagree; splitting it re-opens the bug that comment guards.
  - **`/kage/status` is fetched twice** by two unrelated panels (monitor toggle 1654, footer
    vitals 2848); **`/kage/openrouter-usage` is fetched twice** (fetchAll 1434, standalone
    1543).
  - **Inverse composite:** the model-limits panel needs **4 endpoints merged** via
    `build_quota_map`.
- [x] **Frontend structure:** 54 `function name(` declarations / **52 unique names** (first
  pass said 43), 26 distinct `innerHTML` targets (first pass said ~20), 89 `getElementById`
  calls. Typical panel pattern **confirmed**: `fetch → string-concat HTML → assign to a
  hardcoded id`, with the element captured in IIFE closure scope rather than passed in.
- [x] **The transform is mechanical for ~two-thirds of panels and a genuine design problem
  for the rest — and the hard ones are hard for a reason no `render(data)` refactor touches:
  shared mutable identity state and cross-panel DOM writes.**
  - *Mechanical (single endpoint → single container, no outside state):* monitor activity
    (1691), monitor observations (1707), cloud sparkline (2867), openrouter line (1543),
    monitor digest strip (1683), wall-integrity (1861). For these, `render(data) -> element`
    is close to a rename.
  - *Already nearly there:* the **Scout drawer (1724-1846)** already separates `fetchScout()`
    from `render(d)` — the one panel that shows the target shape.
  - *Genuinely hard:* the **context IIFE (1195-1344)** is the worst — `ID`/`curId`/`curProj`
    are module-scope mutable state, `apply()` fans out to three renderers and mutates
    `document.documentElement` CSS vars and `body` classes, and `renderTodayLive`'s
    stale-response guard (`if (identity !== curId) return`) *depends* on that shared variable.
    Also hard: **queue** (2143, the deliberate DOM-derived counts above), **claude-usage**
    (1570, re-renders on a `kage:win` CustomEvent dispatched by the *model-limits* panel — its
    input control lives in another widget), **model-limits** (1347, 190 lines, four kinds of
    module state, two post-render DOM re-query passes), and **today** (1251, inseparable from
    the context IIFE and writes a counter into a different panel).
- [ ] **Therefore the real first decision is not a library — it is: where does identity/project
  state live once panels are independent?** Every hard panel above traces back to that one
  question, and it is the same axis as kage's identity wall (Cycles 61/66 already had to
  answer a version of it for screen-context reads). Settle it before any widget boundary is
  drawn; a layout library chosen first would simply encode the wrong answer.

### Rollout discipline — Chirag's staging, recorded 2026-09-25

*His framing, and the ordering is deliberate: the first widget is built **the normal way, by
hand, end to end**, specifically so the process is understood before anything is automated.
That first pass is a **recorded session** — not a script to replay literally, but the
reference for what clarifying, checking and approving actually look like in this pipeline.*

- [ ] **Stage 1 — one widget, fully manual.** Built through the normal 7-step gate, nothing
  automated. Purpose is to learn the testing process, not to ship a widget fast. Pick
  something **small but genuinely essential** — the point is that it earns its place, so the
  exercise isn't throwaway.
- [ ] **Stage 2 — 2-3 manual test runs**, only after Chirag explicitly says go ahead. These
  establish what "normal" looks like: how many corrections, which failure modes, how long.
- [ ] **Stage 3 — automate ONE widget at a time.** Never a batch. Each automated run is
  compared against the Stage 2 baseline.
- [ ] **Stage 4 — a queue of widgets actually wanted**, worked through one at a time, with the
  workflow adjusted from what Stages 2-3 taught.

**The second purpose, which is arguably the bigger one: this pipeline is a measurement
instrument.** Chirag's stated intent is to learn, quickly and concretely, what local (Qwen3
14B) can really do, where Claude's limits bite, and how Opus behaves — *"a check on
everything."* The widget pipeline is a good instrument for that precisely because each unit
is small, self-contained, and objectively gradeable (does it parse, is it idempotent, does it
escape, does it invent fields).

- [ ] **RECOMMENDATION on when to design the measurement side — capture now, analyse later,
  and the reason is not enthusiasm: the manual runs are the only chance to record the
  baseline.** Stages 1-2 *are* the control group. If instrumentation is added after them,
  automated runs get compared against nothing, and the most valuable comparison in the whole
  exercise is gone. So record minimally from the very first manual widget (the dispatch text,
  the raw output, each correction and why, wall-clock, which model) and defer *all* analysis.
  This is [[feedback_future_proof_decisions]] applied literally — leave the seam, don't build
  the reporting.
- [ ] **Do NOT build a new measurement store — the instrument already exists.**
  `kage remember --project kage-corrections` is already the mandated log for every cloud
  correction of local output, `kage learn` already distils it via ProTeGi, and
  `claude_usage.get_correction_rates()` (Cycle 67) already computes per-model correction
  rates with an `insufficient_data` floor. A widget pipeline that writes its corrections into
  that existing log feeds an analysis layer that is **already built and currently starved of
  data**. That is the cheapest possible version of "draw as much information as possible from
  it," and it needs no new schema.
- [ ] **Open, deliberately not decided:** whether widget-pipeline corrections should be
  tagged distinctly within `kage-corrections` (e.g. a sub-project) so widget-generation
  reliability can be measured separately from general code-generation reliability. Cheap to
  add at the start, expensive to backfill. Worth deciding before Stage 1, not after.

---

## Found 2026-09-20 — arm identity/permission enforcement gets rebuilt per-arm, or skipped, every time

*Found while cold-reviewing `docs/cycle-76-vivobook-arm.md` (round 2). Confirmed by reading
the real code, not inferred from the pitch: `calendar_write.propose_create()`/`.approve()`
take no identity argument at all and perform no `resolve_write_identity`/`active_class`
check anywhere in the module or its CLI wrapper; `webapi.get_queue(identity=...)` has to
defensively *exclude* calendar items when identity-filtering is requested, with its own
comment citing this as a known deferred gap (A7). Cycle 76's Slice 3b (the Vivobook's
window-place/launch actions, HITL-gated like calendar-write) was about to inherit that same
absence rather than a working policy to extend — caught before any code was written, not
found live.*

- [ ] **Decide, don't default: does every new write-capable arm get its own bespoke
  identity/permission check (the current de facto pattern — calendar-write has none, the
  Vivobook arm's write path was about to have none), or does kage build one reusable
  identity-gating pipeline that every write arm plugs into once?** Chirag's framing,
  2026-09-20: either (a) ship the base capability working first and bolt an identity check
  on per-arm later, accepting that each arm's gate gets built — or found missing — on its
  own, the calendar-write pattern, now on its second repeat; or (b) build a single
  identity/permission chokepoint once, the shape `resolve_write_identity()` already is for
  `memory_identities` writes (Cycle 28.1), so every future write arm calls the same gate
  instead of each shipping ungated and being caught later by a cold review.
- **Why this is worth a real decision, not a drive-by fix on calendar-write alone:** Cycle
  28's read-only identity class was built specifically to auto-block write-permissioned
  *arm-registry* arms (the `_detect_arms`/arm-registry path) — but neither calendar-write nor
  Cycle 76's HITL-queue write path go through that registry at all, so Cycle 28's guarantee
  silently never reaches either of them. kage now has **two parallel write-arm shapes**
  (arm-registry `permission: write`, and HITL propose→approve outside the registry), and
  only the first has an identity gate. A third write arm built calendar-write's way would
  repeat the gap a third time.
- **Not fixed here.** Recorded so the decision gets made once, deliberately, the next time a
  write-capable arm is pitched — rather than being rediscovered by the next cold review on
  the next one.

---

## Cycle 77 candidate — kage assumes ONE Claude account; two are now live

*Found 2026-09-20 while building a per-account launcher outside the repo
(`~/.kage/bin/claude-pool`). Confirmed live, not recalled: both seams below were grepped at
the time of writing and both line numbers verified.*

Two Claude accounts now run side by side on this machine — a personal **Pro** seat
(`~/.claude`, keychain `Claude Code-credentials`) and a **Northeastern enterprise** seat
(`~/.claude-university`, keychain `Claude Code-credentials-43017753`, named by
`sha256(config-dir)[:8]`). Both verified serving real turns via `claude auth status` and via
the university pool's own quota moving. kage was written when there was one.

- [ ] **`webapi.py:70` reads a single hardcoded keychain slot**, `"Claude Code-credentials"` —
  the *default folder's* slot. So `get_claude_quota()` reports **Pro only**, and the cockpit's
  quota widget is structurally blind to the university seat. It does not under-report by a
  little; it cannot see that pool at all. Fixing it means reading both slots, which also means
  handling the naming rule: **the hash suffix is appended whenever `CLAUDE_CONFIG_DIR` is set
  at all**, so the default folder named *explicitly* hashes to a slot that does not exist
  (`-42f967c7`, verified absent) and reads as "not logged in". Any enumeration must treat
  "unset" as its own case, not as a path.
- [ ] **`claude_usage.py:18` hardcodes `Path.home()/".claude"/"projects"`.** Today this is
  **masked, not correct**: `~/.claude-university/projects` is a *symlink* back to that same
  directory, so both accounts write into one transcript tree and the aggregates happen to
  include both. Two consequences worth stating separately, because they fail differently:
  1. Remove or re-point that symlink and kage silently loses every university session, with
     no error — the same silent-undercount shape as Cycle 41's `session_turns` bug.
  2. **Attribution is impossible as the data stands.** Transcript records carry **no account
     identifier** — checked field-by-field on a real assistant record 2026-09-19: top-level
     keys are `cwd, entrypoint, gitBranch, isSidechain, message, parentUuid, requestId,
     sessionId, timestamp, type, userType, uuid, version`, and `message` carries no owner
     either. `ownerAccountUuid`/`ownerOrganizationUuid` appear only on `bridge-session`
     (Remote Control) records. The resolved model name does **not** discriminate either —
     both accounts returned `claude-opus-4-7` for the same alias. So kage currently reports
     one undifferentiated token pool and *cannot* say which account spent what.

- [ ] **`launcher.py` (Cycle 39's Antigravity arm) cannot open a window on a second account** —
  a third seam, found 2026-09-20 when the obvious question was asked: *"can't the arm already
  do this?"* It opens the IDE fine; it just cannot carry an account. Two independent reasons,
  both checked against the code and the tool's own `--help`:
  1. `launcher.py:194` launches with **`--profile`**, which the help describes as *"opens the
     provided folder or workspace with the given profile"* — a **settings** profile inside the
     **same instance**. Only `--user-data-dir` *"can be used to open multiple distinct
     instances"*, and only a distinct instance gets a distinct environment.
  2. `launch_workspace()`'s `subprocess.run([...], check=True)` passes **no `env=`**, so the
     child inherits kage's own environment regardless.

  Consequence: the arm's `kage.<identity>.<project>` profiles separate MCP binding and
  settings, but **every window it opens talks to whichever Claude account the running IDE
  process started with.** kage's identity wall is therefore *not* mirrored at the Claude-account
  layer — an arm launched for one identity can be spending a different account's tokens, and
  nothing currently reports that. Making it account-aware means `--user-data-dir` plus an
  explicit `env=`, which is real `src/kage/` work under the 7-step gate, not a config change.

- [ ] **Some real sessions write NO transcript at all — so `claude_usage` cannot even count
  them, let alone attribute them.** Found live 2026-09-20: a Claude Code session started in
  Antigravity's **integrated terminal** prints
  `⚠ Transcript saving is off — inherited CLAUDE_CODE_CHILD_SESSION marker` and produces no
  `.jsonl`. Verified by reading the process environments rather than inferring:
  - the IDE's main process carries **none** of these markers;
  - a session spawned in its integrated terminal carries `CLAUDE_CODE_CHILD_SESSION=1`;
  - launching with `CLAUDE_CODE_FORCE_SESSION_PERSISTENCE=1` **does not clear the marker** —
    both variables are present together on the fixed session — it overrides it, and the
    warning disappears.

  This compounds the attribution problem above rather than duplicating it: that one says kage
  cannot tell *whose* tokens a transcript represents; this one says an entire class of session
  leaves no transcript to read. Both failures are **silent** — a missing file and an
  unattributable file look identical to a consumer that just sums what it finds. Any fix must
  decide what kage reports for usage it can prove happened but cannot measure.

**Why this is worth a cycle rather than a patch:** the honest fix is not "read a second
slot," it is deciding what kage should claim when the ground truth for per-account
attribution does not exist in the data. Reporting a merged total as if it were one account is
the same class of dishonesty Cycle 58 (receipt honesty) and Cycle 75 (device awareness) both
existed to correct — a true-looking number that answers a different question than the one the
reader is asking.

*Deliberately NOT proposed for the repo: the launcher itself. It hardcodes this machine's
home paths and a keychain hash derived from this machine's config-dir string, so it is inert
anywhere else, and kage is a public MIT repo. It stays in `~/.kage/bin/`.*

---

## Deferred 2026-09-18 — what v0.69.0 (Cycles 72 + 74) knowingly ships without

*Written at release time. Every item below was a real decision, not an oversight; each says
why it was left.*

- [x] ~~**`kage serve` has no launchd job installed, and the first reboot after building one
  proved the cost.**~~ **INSTALLED 2026-09-18, D4 answered YES.**
  `scripts/kage-serve-launchd.sh install` run; `dev.kage.serve` is live and managed. The
  macOS 27.0 → 27.2 reboot earlier the same day had killed the hand-started process outright
  (`pgrep -fl "kage serve"` empty, cockpit unreachable), which is exactly the failure this
  removes. **Verified by recovery, not by boot:** the hand-started process was killed first to
  free port 11435 (`RunAtLoad` + `KeepAlive` would otherwise crash-loop against the occupied
  port), then after install, `kill -9` on the managed PID and launchd restarted it under a new
  PID with the cockpit back to HTTP 200. A job that *starts* is not a job that *recovers*, and
  only the second property is why the slice exists. Plist is user-scoped
  (`~/.config/kage/dev.kage.serve.plist`), needs no sudo, and `uninstall` fully reverses it.
- [ ] **The Vivobook's `sshd` still accepts passwords, where the Mac is key-only.**
  `PasswordAuthentication` is commented out in `C:\ProgramData\ssh\sshd_config`, so it
  **defaults to yes**. Tightening it is a one-line global-scope edit and was deliberately
  gated on explicit approval as a persistent security change on a second machine. **The trap,
  recorded so it is not re-derived:** the stock file ends with a `Match Group administrators`
  block, so a directive *appended* to the file is silently scoped to administrators only — the
  edit must be made **in place, above** that block. Key auth from the Mac is already proven
  working, and Chirag sits at the machine, so a mistake is recoverable.
- [x] ~~**Travel Mode's network join has never run for real.**~~ **RAN FOR REAL 2026-09-22 —
  see the dedicated entry at the top of this file for the log and the three findings.** The
  fallback fired unattended at a Northeastern campus session, attempted the Pixel join **six
  times across ~11 minutes**, correctly reported the first five as *"did not restore
  internet"*, and succeeded on the sixth. The re-probe design is now **validated in the field,
  not just by selfcheck**: `networksetup -setairportnetwork` returned success-shaped output on
  every one of those five failures, so a version trusting its exit code would have declared
  victory five times. Original note kept below for the record. Cycle 72 Slice 1 was verified by
  selfcheck only (13/13, including both join-outcome branches via a call-counting fake `ping`).
  A live test needed two networks in range and the deciding session had one.
- [ ] **Cycle 72 Slices 2, 3 and 4 are not started.** Slice 2 (making the phone button work off
  home Wi-Fi) is **security-critical** — it touches `authorized_keys`/`from=` — and was
  explicitly held until Slice 1 is proven live. Slice 3 needs a phone-side setting change
  (Android's "Turn off hotspot automatically"). Slice 4 is observation-only: does the Claude
  Code remote-control session survive a network switch.
- [ ] **Two of Cycle 74 Slice 2's four done-conditions were never observed:** the thinking
  panel rendering *progressively* (streaming itself was proven live, by a mid-stream provider
  error surfacing in place — but progressive rendering specifically was not watched), and a
  screenshot. Left unticked rather than inferred from the other three.
- [ ] **`docs/device-vivobook-connectivity.md` is unwritten**, even though the material for it
  now exists — five measured gotchas plus the ICMP/firewall findings currently live in
  `docs/cycle-74-vivobook-thin-client.md`. The per-device doc convention (verdict-first tables,
  a `DO NOT RETRY` block, a `GOTCHAS` block) exists for the two phones and this machine has
  earned one. Specifically worth a `DO NOT RETRY` entry: plain USB cannot carry a host-to-host
  IP link, and the X1502ZA has no USB4/Thunderbolt — settled with a positive control, so it
  should never be re-probed.

---

## Found 2026-09-18 — cycle-status audit: four cycles whose docs disagree with the code

*Computed, not recalled: every status line in `docs/cycle-*.md` was read, DoD checkboxes were
counted, and each claim below was checked against the code or `git log`. Parked here by
Chirag's call — none of this is planned work yet, it is recorded so the return trip is cheap.*

### C59 — UPDATE 2026-09-27: Stage 59.1 now shipped too, and its own pitch was caught embellishing

*Everything below this line was true as of 2026-09-18. Since then: Stage 59.1 (D4/D5/D6) shipped
2026-09-27, per the real 7-step gate this time, not the shortcut a self-authored plan first
proposed — an independent cold review rejected that shortcut and caught the pitch doc itself
contradicting its own claimed test counts ("40 committed cases" vs "35 total cases" for the same
run) — fabricated narrative, not a lost artifact, confirmed by `grep`-checking the shield/shelf
mechanism was genuinely absent from `cockpit.html` until applied that day. Real numbers this time:
18 new test cases (one real transcription bug caught — dropped tuple-grouping parens, logged to
`kage-corrections`), all 5 previously-failing cases confirmed failing against the OLD code in the
documented way BEFORE the fix, then 40/40 passing after, 1596/1601 full suite passing with zero
regressions, and a mandatory security cold review (XSS-adjacent, innerHTML-bound) finding no
escape-invariant bypass and one bounded, low-severity content-integrity limitation (a shield-token
restore that matches by pattern, not by binding to its origin call — named, not fixed, in the
cycle doc). Full account: `docs/cycle-59-cockpit-markdown-correctness.md`'s status line. Stage
59.2 (nested lists, `<hr>`, blockquote) shipped in **v0.71.0** and Stage 59.3 (tables) in
**v0.72.0, 2026-10-12** — all four stages of Cycle 59 are now complete.*

### C59 (as found 2026-09-18) — Stage 59 of Cycle 59 is ALREADY SHIPPED; its pitch still says "not started"

`docs/cycle-59-cockpit-markdown-correctness.md` reads `**PITCH v1**, not started` and is
**wrong**. Stage 59 (RC-1 → D1/D2/D3/D9, fence correctness) is live on `main`, landed
**2026-08-12 in commit `baa2081`** — titled *"fix: cockpit Agent mode -- agentReceiptHtml
scoping bug broke every turn"*, which mentions Cycle 59 **zero times** while changing 117
lines of `cockpit.html`. The pitch was drafted 2026-08-11, so the fix landed the next day
under an unrelated name. The code itself carries the attribution the commit message didn't:
`cockpit.html:1938` says `(state-gated: open and close use different regexes -- Cycle 59
Stage 59)` and `:1949` says `(Cycle 59 D9 fix)`.

**Verified live, by extracting the real shipped `renderMarkdown`/`escapeHtml` out of
`cockpit.html` and running them under node** (same technique as the committed
`scripts/probes/probe_fence_bug.py`, which covers the fence case only and would need
extending for the rest):

| Stage | Defects | Live result |
|---|---|---|
| 59 | D1 lang-tagged fence · D2 trailing space · D3 4-backtick · D9 dropped segment | **all FIXED** |
| 59.1 | D4 inline code w/ `_` · D5 dunders · D6 italic flanking | **all BROKEN** |
| 59.2 | D7 nested lists · D8 `hr`, blockquote | **all BROKEN** |
| 59.3 | D8 tables | **BROKEN** |

> **Resolved — every row above is a 2026-09-18 snapshot and all four are now fixed.** 59 and
> 59.1 shipped in v0.70.1, 59.2 in v0.71.0, 59.3 in **v0.72.0 (2026-10-12)**. The table is kept
> as the dated measurement it was, not corrected in place. See
> `docs/cycle-59-cockpit-markdown-correctness.md`.

Actual current output, worth keeping because it is worse than the pitch described:

```
D4  see `pii_type_counts` here
    -> <p>see <code>pii<em>type</em>counts</code> here</p>
D5  the `__init__.py` and __main__ file
    -> <p>the <code>_<em>init</em><em>.py</code> and </em><em>main</em>_ file</p>
       ^ structurally malformed: </em> escapes the <code> element, tags interleave
D6  compute a * b * c here     -> <p>compute a <em> b </em> c here</p>
D7  - outer / ..- inner        -> <ul><li>outer</li><li>inner</li></ul>  (nesting lost)
D8  ---                        -> <p>---</p>
D8  > quoted line              -> <p>&gt; quoted line</p>
D8  | a | b | (3 rows)         -> <p>| a | b | | - | - | | 1 | 2 |</p>  (rows MERGED)
```

Two things make 59.1 the natural next stage whenever this restarts. First, **the mechanism
already exists**: `cockpit.html:2045-2063` shields emitted link HTML behind random
placeholders so later inline rules cannot re-match it — generalising that to inline `<code>`
plus a flanking rule on italic is RC-2's whole fix. Second, **the defect was already met and
routed around rather than fixed**: `probe_fence_bug.py`'s own docstring warns *"don't use
underscores in the 'did content survive' marker string -- the renderer's own italic rule will
split it and produce a false 'still broken'"* — that is D4/D5 being worked around inside a
test harness a month ago. See [[project_renderMarkdown_langtag_fence_bug]], which is now
partly stale: the lang-tag half is fixed.

- [x] ~~**`renderMarkdown` has 2 test functions total** (`tests/test_cockpit_render.py`) against
  nine documented defect classes. Whatever stage runs next should raise that floor; the
  node-extraction probe is the cheap harness for it.~~ **CLOSED by Cycle 59 Stage 59.3,
  v0.72.0 (2026-10-12).** Still 2 `def test_*` by design — the floor that moved is the case
  count inside them: **13 → 99**, of which 42 are Stage 59.3's. The node-extraction probe was
  promoted to `scripts/probes/probe_cockpit_render_corpus.py` and is the stage's gate.
  Measured rather than asserted: **all 17 known wrong implementations die, each by exactly one
  case**, five of them live-XSS variants found across eight cold reviews. Two coverage gaps are
  recorded as still open in `docs/cycle-59-cockpit-markdown-correctness.md` §9.22-§9.24 — the
  new CSS has no test coverage, and the fence × table axis has none.

### C73 — built, tested, live in the shipped tree, and absent from the CHANGELOG

Cycle 73 (cockpit morning brief) is complete code: `src/kage/webapi.py`, `cockpit.html`
(`.mbrief`), and `tests/test_cockpit_morning_brief.py`. Its doc says *"It ships in the next
release ritual alongside whatever else lands."* It executed 2026-09-15 and **two rituals have
run since — v0.68.0 (09-16) and v0.69.0 (09-18) — and both left it out.**

Measured: `CHANGELOG.md` has **0** mentions of Cycle 73 or "morning brief"; README's cycle
table jumps **Cycle 72 → Cycle 74** with no row; `CLAUDE.md`'s three `73` hits are all the
string `1573 tests`. The single place it appears is README's per-file test tree.

**That exception is the real finding.** The tree line exists because
`tests/test_docs_current.py` *enforces* it — a `tests/test_*.py` file the README never names
fails the build. So the one enforced artifact self-corrected and the three unenforced ones
(CHANGELOG, cycle table, prose paragraph) all silently skipped the cycle. **The enforcement
floor's reach is narrower than the ritual it guards**, and a feature can ship with no record
of its existence as long as it adds no test file — Cycle 73 added one, which is the only
reason any trace survives.

- [ ] Decide, don't default: fold Cycle 73 into the **next** version bump's artifacts, or
  retroactively amend v0.69.0's CHANGELOG section. Either is defensible; silently leaving it
  out of both is not.
- [ ] Consider extending `test_docs_current.py` so the newest SHIPPED/EXECUTED `cycle-<N>-*.md`
  must appear in README's cycle table. This is the exact upgrade path the `release-ritual`
  skill's own Ceiling section already names as unbuilt, now with an observed failure behind it.

### C70 — UPDATE 2026-09-27: 12 of 16 DoD items now done; the B6 contradiction is resolved, not a duplicate

*Correction, same day: this section originally said 13/16 — a duplicated D5 checkbox in the
cycle doc inflated the count by one, caught only when the release ritual for v0.70.1 counted
the boxes directly rather than trusting the prior tally. Real count is 12/16, D4 closed by
explicit deferral (not a gap), 3 remaining items genuinely need the phone.*

*Everything below this line was true as of 2026-09-18. Since then: re-verified every "done"
claim directly against the real `scripts/away-mode.sh` (Cycle 59's own pitch was found the same
day to contain a fabricated "already tested" claim, so nothing here was taken on trust either)
— A, D0, D0a, D1, D2, D3, B0-B1, B2, B3 all confirmed real and matching their claimed detail
exactly (B0-B1's actual sudoers file content is the one thing still unreadable without a
password from this session; its live-verified *scope*, both `disablesleep` values succeeding
passwordless while `pmset -g` still prompts, stands independently).*

*The noted B6/Cycle-71 contradiction is now resolved: Cycle 71's 2026-09-15 review was scoped
to ITS OWN new code (the Termux widget app, "a new app that can make Termux run commands"), not
Cycle 70's `_remote_dispatch` mechanism — though one of its findings (#1, log-spoofing to make
the phone's status widget show ON while the Mac is OFF) did touch the same
`tr -d '\000-\037\177' | cut -c1-80` sanitization line, already fixed there. Today's B6 review
was scoped to Cycle 70's own remote-dispatch surface specifically, from a different threat
model (command injection / privilege escalation, not status-display spoofing), against the
CURRENT file which already includes Cycle 71's fix. Complementary, not duplicate — no
re-running needed. Result: no command-injection, log-injection, or privilege-escalation path
found; one accepted architectural gap (the script has no independent enforcement if
`restrict`/`command=` were ever dropped from `authorized_keys` — standard for forced-command
SSH, flagged not fixed).*

*Also closed 2026-09-27: the 5 corrections this doc's own account already described (Slice A's
3 test-isolation gaps + 1 mutation gap, D0's `set +e`-defeats-the-test gap, B2's `$?`-is-not-
a-check bug + its sibling test bug, B3's unguarded-`SSH_CLIENT` gap) had never actually reached
`kage-corrections` despite being fully diagnosed in prose — logged retroactively, 5 entries.
Full account: `docs/cycle-70-phone-button-and-away-hardening.md`'s status line and DoD.*

*Genuinely remaining, all needing the phone in hand: **B live** (every DoD line, from the
home-screen widget), **D5** (read the Private Wi-Fi Address setting in the phone's own
Settings app — only Chirag can do this), **C** (three commands' real output via Termux + the
A17 docked). D4 is closed by explicit deferral (Chirag's call, 2026-09-14), not left open.*

### C70 (as found 2026-09-18) — status line says `PITCH`; 9 of 16 DoD items are genuinely done

`docs/cycle-70-phone-button-and-away-hardening.md` opens `**PITCH, drafted 2026-09-13**`,
but Slice A, D0, D0a, D1, D2, D3, B0-B1, B2 and B3 are all ticked with tests and mutation
verification recorded. Cycle 71's own status even asserts Cycle 70's *"phone button works"*.
**A fresh session reading Cycle 70 would conclude nothing exists and could redo finished
work** — this is the actively hazardous one of the four.

Remaining 7: D4 (delete the unused `pixel8-to-macbook-20260912` key + Mac-side files), D5
(read the Private Wi-Fi Address setting), B6 (subagent security cold review — **contradicts**
Cycle 71, which says one ran; reconcile before re-running), the B live DoD from the
home-screen widget, C (record three commands' real output), backlog update, mistake-log
entries. Most need the Pixel in hand.

- [x] Correct Cycle 70's status line to PARTIAL with the split named. **DONE 2026-09-27,
      corrected same day** — status line first read 13/16 (a duplicated D5 checkbox
      inflated the count), fixed to the real 12/16 when the v0.70.1 release ritual counted
      the boxes directly; the 3 remaining phone-dependent items and D4's deferral are both named.

### C68 — a superseded pitch keeps 7 unticked boxes that read as pending

Cycle 68 is `**SUPERSEDED 2026-09-12, never built**` — step-count delta proved impossible
(Android 17 masks the values), every distance-gradient substitute tested dead, and Chirag
independently rejected unattended triggers. Its DoD still shows **0 ticked / 7 unticked**, so
any checkbox-counting sweep reports it as the most incomplete cycle in the repo.

- [ ] Mark Cycle 68's DoD boxes as void (strike them, or add a one-line header saying the list
  is retained for the record and is not pending work). Same treatment the retraction pattern
  already gets elsewhere in this file: keep the record, kill the false signal.

### Genuinely complete in that range, checked so nobody re-checks

Cycle 67 (6/6), Cycle 67.1 (9/9), Cycle 69 (10/10) — all DoD-complete, no open items.
Separately, ten shipped cycles still carry stale `PLAN`/`PITCH`/`EXECUTED` status lines
(26, 27, 28, 29, 29.1, 32-slice2, 32-slice3, 33.1, 46, 47, 53, 55). Cosmetic — every one of
them is described as shipped in `CLAUDE.md` and `CHANGELOG.md`, so no code implication, but
it is why a status-line sweep alone cannot be trusted to find real gaps.

---

## Found 2026-09-18 — driving the Vivobook from the Mac: one real defect, two gotchas, one retraction

*Found while checking the bidirectional SSH link and inventorying what is visible on the
Vivobook. The link itself worked in both directions.*

- [x] ~~**`scripts/vivobook-check.sh` called an unresolved ARP entry "entry present" —
  the opposite of what it means.**~~ Fixed 2026-09-18. macOS `arp -n` has **three** outputs,
  and `check_arp_hint` merged the first two: a resolved entry (`at 94:bb:...`, exit 0), an
  **incomplete** entry (`at (incomplete)`, exit 0 — the host was asked over the network and
  never answered, a strong negative), and a genuinely absent entry (`-- no entry`, exit 1 —
  no information at all). The old test was "contains the IP and not `no entry`", which an
  incomplete line satisfies. Live consequence: with the Vivobook asleep, the script printed
  `arp: entry present` and `VERDICT: HEALTHY` while `ssh` was failing with `No route to
  host`. **This matters more than a mislabeled log line, because ARP was deliberately chosen
  as the substitute for `ping`** (Windows blocks inbound ICMP, so the script is forbidden from
  pinging and the selfcheck enforces that) — a check that cannot tell resolved from
  incomplete defeats the only Vivobook-side signal the script has. Now three-state, verdict
  semantics deliberately unchanged (still informational, since a sleeping Vivobook is not a
  Mac-side failure). **Root cause of why it survived Cycle 74: the selfcheck had `arp`
  fixtures but never asserted on an `arp` message at all** — the function was entirely
  untested. Now 12/12 (was 9/9), mutation-verified: reverting the fix fails exactly the 3 new
  tests and no others, and fails on the message grep with the exit code still matching,
  which is what proves the verdict did not move.
- [ ] **The Vivobook's default SSH shell is `cmd.exe`, not PowerShell.** A `;`-separated
  command silently mangles — `ssh vivobook "hostname; whoami"` passes `;` and `whoami` as
  *arguments to `hostname`*, which fails with an unrelated-looking `sethostname: Use the
  Network Control Panel Applet` and never runs the second command. Everything non-trivial
  must go through `powershell -NoProfile -EncodedCommand <base64 UTF-16LE>`, which also
  sidesteps the already-recorded trap that `cmd.exe` eats `|` inside a quoted PowerShell
  string. Belongs in `docs/device-vivobook-connectivity.md` when that finally gets written.
- [ ] **Claude Code's project-directory encoding is lossy and cannot be reversed.** Both `\`
  and spaces become `-`, so `~/.claude/projects/c--Users-mokas-OneDrive-Documents-Claude-Projects-ai-job-hunt`
  is ambiguous between `...\Documents\Claude Projects\ai-job-hunt` and
  `...\Documents\Claude\Projects\ai-job-hunt`. It is the second; the first guess cost a
  wrong `Test-Path` that reported `NOT PRESENT` for a repo that exists. Resolve such a path
  by searching for the leaf name, never by decoding the directory name.
- [x] ~~**81 git repos in the Vivobook's `Temp` — reported as notable, retracted.**~~
  Retracted 2026-09-18, same day. The count was right and the significance was asserted
  without being measured: the 81 directories total **1.1 MB**, 80 have no remote at all, and
  a sampled one contains nothing but an empty `.git` directory — they are not clones, just
  stubs something leaves behind while probing whether it is inside a repository. Disk has
  195.9 GB free of 475.3 GB, so even `Temp`'s real 725 MB bulk (an Antigravity IDE installer
  and its unpacked payload) is not worth reclaiming. **Kept rather than deleted because the
  pattern is the durable part:** a correct count is not a finding, and this one nearly
  authorised a destructive cleanup of directories a *live* Claude session — transcript
  written 7 seconds before the measurement — might have been using. Same family as the DPI
  phantom bugs above, with the instrument fine and the inference unvalidated. See
  [[feedback_validate_the_instrument_before_diagnosing]].

---

## Found 2026-09-17 — first real cockpit session from the Vivobook (Cycle 74 Slice 2)

*All three surfaced in one live chat session driven from the Vivobook's browser over the
Slice 2 SSH tunnel, the first time the cockpit has ever been used from a machine other than
the Mac. Deliberately captured and NOT fixed in Cycle 74, which is a connectivity cycle.*

- [x] ~~**`.mbrief` overflows horizontally by 28px on an unbreakable path string.**~~ **FIXED 2026-09-17** — `overflow-wrap: anywhere` added to the `.mbrief` rule (deliberately `anywhere`, not `break-word`: only the former reduces the element's min-content width, which is what the column is sized by). Verified live over CDP on the Vivobook: `overflowX_px` went 28 → **0**, `clientWidth == scrollWidth`. Mutation-tested — removing the declaration brings the overflow back (18px, smaller only because the thin-scrollbar change freed width) and fails exactly `test_mbrief_wraps_unbreakable_strings`. Original finding: The only
  *real* defect behind Chirag's "UI does not look good on windows." Measured live via CDP
  `Runtime.evaluate` against the headed Edge page: `.mbrief` has `clientWidth 174` vs
  `scrollWidth 202`, `overflow-x: auto`, `overflow-wrap: normal`, and its `<p>` child
  overflows identically — because `~/.kage/state/morning/personal.md` has a min-content
  width wider than the 174px column, so it forces a horizontal scrollbar instead of
  wrapping. **Not Windows-specific**: the same overflow exists on macOS and is simply
  *invisible* there, because macOS uses overlay scrollbars while Windows renders a classic
  one that occupies layout space. Candidate fix is `overflow-wrap: anywhere` (or
  `word-break: break-word`) on `.mbrief`, which is a one-property change — but it is
  `cockpit.html`, so it goes through the dev-workflow gate like any other implementation
  code. Everything else that showed as overflowing (`lim-local-mini`, `mmn`, `id-wrap`) is
  deliberate `overflow: hidden` truncation or `visible` by design, not a bug.
- [x] ~~**"The Windows cockpit is missing its right rail, status bar, and header icons."**~~
  **RETRACTED 2026-09-17 — this was never real.** Recorded here rather than deleted because
  the *reason* it was believed is worth keeping. A screenshot of the Vivobook was captured
  from a **DPI-unaware** PowerShell process; Windows scaling was 125%, so
  `Screen.PrimaryScreen.Bounds` reported `1536x864` against a real `1920x1080` panel and
  `CopyFromScreen` **cropped** the top-left region instead of scaling the screen. At
  `devicePixelRatio 1.25` that crop covered only CSS x 0–1229 of a 1528px viewport, so the
  300px right rail and the bottom status bar genuinely sat outside the image. Disproven two
  independent ways: a DPI-aware recapture (`SetProcessDPIAware` + `GetSystemMetrics`)
  returned the true `1920x1080` with every element present, and CDP reported
  `bodyGridCols: "256px 972px 300px"`, `railRightDisplay: "flex"`, `railRightWidth: 300`,
  `mq1120: false`, `docScrollWidth == docClientWidth` — no breakpoint firing, no overflow.
  See the `kage-corrections` note of 2026-09-17 for the generalizable pattern (an
  instrument must be validated against a quantity it does not itself supply, *before* any
  finding is derived from it — and a detailed, self-consistent wrong answer is harder to
  doubt than a null one).
- [x] ~~**Windows' chunky default scrollbars.**~~ **FIXED 2026-09-17** — `cockpit.html` had *no* scrollbar styling at all, so Windows drew thick light-grey classic bars over a dark UI while macOS's zero-width overlay bars hid the omission. Added `* { scrollbar-width: thin; }` (universal selector because the property is **not** inherited, so `:root` alone would miss every nested scroller) and `:root { scrollbar-color: var(--faint) transparent; }` (inherited, so one declaration suffices; `var()` rather than hex so the light theme still works). Both mutation-tested. **The `devicePixelRatio` half is NOT fixed and is not fixable in CSS** — the Vivobook runs 1.25 against the Mac's 2.0 Retina, so text is simply less crisp. `scrollbar-gutter: stable` was considered and rejected: it would reserve gutter space on macOS too, making the Mac worse to tidy a Windows detail. Original finding: Two
  measured causes, neither fixable in `cockpit.html`: Windows renders **classic scrollbars
  that consume layout width** (so the 256px left rail and every card inside it lose ~17px
  and read as visually tighter than on macOS, where overlay scrollbars cost zero), and the
  Vivobook runs **`devicePixelRatio 1.25`** against the Mac's `2.0` Retina panel, so text
  is genuinely less crisp. Worth deciding whether to *design for* the first — e.g.
  `scrollbar-gutter: stable`, or widening the rail slightly when a classic scrollbar is
  present — rather than treating it as a defect. No action taken.
- [x] ~~**kage has no device awareness at all — it cannot say which machine it is running on
  or which machine the client is.**~~ **CLOSED 2026-09-18, Cycle 75 (all 4 slices SHIPPED).**
  Slice 1 gave the serving machine a warm fact (`produce_serving_host`). Slices 2–3 gave the
  cockpit a client-declared identity (`X-Kage-Client`, defaulting honestly to `unknown`) and
  reworded the "stayed fully local" receipt so it stops conflating "computation stayed on the
  serving machine" with "nothing left the device you're sitting at." Slice 4 did the same for
  the CLI, using `SSH_CLIENT` (a real, `sshd`-set fact, not a self-report) — and in the process
  found and fixed the identical false claim already living in `kage status`'s "everything
  local" line, independently of the cockpit fix. See `docs/cycle-75-device-awareness.md`.
  **Not closed by this cycle, recorded there as a deliberate, named gap rather than silently
  left:** no client — not even the Mac's own cockpit — currently sends `X-Kage-Client` yet, so
  every cockpit session today reads as `unknown` until a future cycle designs how the one
  client that's genuinely local learns to say so.
- [ ] **A mid-stream provider failure loses the whole turn, with no fallback.** A chat turn
  routed to `mistral` died with `[kage: stream interrupted -- Provider 'mistral' request
  failed: HTTP Error 429: Too Many Requests]` and the answer was simply gone; Chirag
  re-asked manually against a different provider. The *reporting* is exactly right and
  fail-loud, so this is not a receipt-honesty bug. What is missing is the provider fallback
  chain Cycle 53 already built for Scout's Stage 3 cloud call — the chat path has no
  equivalent, so a free-tier rate limit discards a turn that a retry against the next
  candidate would have completed. Note the asymmetry deliberately: Scout got a fallback
  chain because an autonomous run's work was expensive to lose; a chat turn is cheap to
  retry by hand, so this may be a "correct as-is" rather than a defect. Worth deciding, not
  assuming.

---

## Deferred 2026-09-16 — Cycle 69 leftovers (off-LAN reach and three untested edges)

*Moved here when `docs/cycle-69-lid-closed-remote-control.md` closed. Security facts
re-checked live 2026-09-16: `/etc/ssh/sshd_config.d/50-kage-lan.conf` still sets key-only
auth and `AllowUsers mokashi@192.0.2.0/24 mokashi@127.0.0.1 mokashi@::1`; all 3
`authorized_keys` entries still carry `from="192.0.2.0/24,127.0.0.1,::1"`; the application
firewall is off; `en0` holds 3 public `2601:` IPv6 addresses.*

- [ ] **Slice 3 — reaching the Mac from off the home network. Now a real, observed gap.**
  On 2026-09-16 the phone was on a guest Wi-Fi at Chirag's shift and neither the widget nor
  Termux could reach the Mac. Mac side was proven fine: port 22 listening (`netstat`),
  firewall off. The phone's last address `192.0.2.30` was absent from the Mac's ARP table
  and `sshd` logged zero activity in 20 minutes, not even a refusal. So packets never
  arrived. That is the designed behaviour, not a bug: the SSH path is LAN-only by
  intent. Cycle 69's guidance stands: **never port-forward SSH to the internet**; if off-LAN
  reach is wanted, use a private overlay network (e.g. Tailscale) with SSH bound to that
  interface only, and widen `from=`/`AllowUsers` to that overlay's subnet deliberately,
  never to `*`. Related but not the same: Cycle 72 (Mac borrows the phone's hotspot)
  covers the *Mac* losing its network, not the *phone* being elsewhere. Interim workaround
  proven the same day: Claude Code's own remote control goes over Anthropic's relay, not
  the LAN, so a session on the Mac can run `away-mode.sh` on request.
- [ ] **Is port 22 reachable from the internet over IPv6?** Never tested; it needs a probe
  from outside the LAN, which is an outward-facing action to decide separately. Key-only
  auth plus `AllowUsers` should make a reachable port refuse everything, but the firewall
  is off and the Mac holds public IPv6 addresses. Closing it at the network layer (firewall
  on, or the router's IPv6 inbound policy) would add a second layer.
- [ ] **Watchdog recovery during a live SSH session, end to end.** Cycle 69's
  `lan_healthy()` fix (skip the radio cycle when the gateway still answers) is proven by
  logic and a live gateway check, but a real forced recovery cycle with an SSH session open
  was never run.
- [ ] **Slice 2c — Screen Sharing over an SSH tunnel.** Optional, and needs Chirag's
  decision before any work. Plain-SSH screenshots are blocked, so this is the only route to
  seeing the screen remotely.

## Found 2026-09-14 — one test still reads the real `~/.kage/indexes/kage.db`

> **DUPLICATE — re-verified 2026-11-20 (verification sweep).** Same root cause as
> **"Tests isolate `runtime.config` but not `runtime.store`" (found 2026-11-13)** above, which
> has the worse symptom (a stray *write*, not just a read) and should be the one acted on.
> Root cause confirmed **still unfixed**: `tests/conftest.py`'s autouse `_isolate_kage_home`
> sets `runtime.config` (line 30) and never `runtime.store`; only a separate, non-autouse
> fixture sets both. `test_serve_status_includes_uptime_seconds` still exists
> (`tests/test_serve.py:123`). Keep this entry only for its per-test evidence; close both at
> once by extending the autouse fixture (fix option (b) below).

*Confirmed 2026-09-14 by a full-suite probe (a pytest plugin wrapping `Store.connect` and
recording which test opened a connection to the real database path).*

- [ ] **`tests/test_serve.py::test_serve_status_includes_uptime_seconds` opens the real
  database.** It drives a live server's `/kage/status`, whose `webapi.get_status()` runs
  `SELECT COUNT(*) FROM session_turns` through `runtime.store`. **Read-only** -- no writes --
  so this is a hermeticity bug, not a data-risk bug.
- **Why it can happen at all:** `tests/conftest.py`'s autouse `_isolate_kage_home` redirects
  `runtime.config` but not `runtime.store`, which `runtime.reset()` builds at import time from
  the real environment. Found during Cycle 67.1 F4, where all 8 `get_correction_rates` tests
  were confirmed to be querying the real database -- those 8 are now isolated by a real-schema
  `correction_notes` fixture. After that fix, this is the **only** test in the suite (1557
  passed) that still reaches the real database.
- **Fix options:** (a) give this one test an isolated store, the narrow fix; or (b) extend the
  autouse fixture to also point `runtime.store` at a fresh `init_schema()` database, the way
  Cycle 67.1 F3 did for `claude_usage._claude_dir` -- closes the trap for future tests too, but
  measure the per-test schema-init cost across ~1560 tests before choosing it.

*Confirmed 2026-09-14 by a full-suite probe (a pytest plugin wrapping `Store.connect` and
recording which test opened a connection to the real database path).*

- [ ] **`tests/test_serve.py::test_serve_status_includes_uptime_seconds` opens the real
  database.** It drives a live server's `/kage/status`, whose `webapi.get_status()` runs
  `SELECT COUNT(*) FROM session_turns` through `runtime.store`. **Read-only** -- no writes --
  so this is a hermeticity bug, not a data-risk bug.
- **Why it can happen at all:** `tests/conftest.py`'s autouse `_isolate_kage_home` redirects
  `runtime.config` but not `runtime.store`, which `runtime.reset()` builds at import time from
  the real environment. Found during Cycle 67.1 F4, where all 8 `get_correction_rates` tests
  were confirmed to be querying the real database -- those 8 are now isolated by a real-schema
  `correction_notes` fixture. After that fix, this is the **only** test in the suite (1557
  passed) that still reaches the real database.
- **Fix options:** (a) give this one test an isolated store, the narrow fix; or (b) extend the
  autouse fixture to also point `runtime.store` at a fresh `init_schema()` database, the way
  Cycle 67.1 F3 did for `claude_usage._claude_dir` -- closes the trap for future tests too, but
  measure the per-test schema-init cost across ~1560 tests before choosing it.

## Deferred 2026-09-14 — `get_correction_rates()` re-scans every note on every call (Cycle 67.1 F6)

- [ ] No cursor or cache, unlike `get_claude_usage()`'s incremental mtime/size cursor. After
  Cycle 67.1 F4 it reads only the notes SQL says belong to `kage-corrections` (44 of 64 on
  2026-09-11), but it still opens every one of them on each call. **Only bites if something
  polls it** -- nothing does; Cycle 67 is backend-only with no cockpit wiring. Revisit when
  the correction rates get a cockpit panel or any periodic caller.

## 2026-09-12 — mobile-arm connectivity probe campaign: results, dead ends, one blocking bug

*Confirmed 2026-09-12, all measured live on this Mac against the real Pixel 8 + Galaxy A17.
Long exploratory session; this entry is the record so none of it is re-derived. **Nothing
here is committed as code beyond `scripts/phone-check.sh` + its selfcheck.***

### THE PRIORITY — bare-minimum reliable connection

- [ ] **`scripts/phone-check.sh` cannot discover a phone that is already connected on a TCP
  transport.** Reproduced 2026-09-12: the A17 answered `adb shell echo ok` -> `ok` and
  `getprop ro.serialno` -> `<DEVICE_SERIAL>`, while the script reported `UNREACHABLE`, exit 1.
  Cause: discovery has exactly two paths -- an mDNS advert, or the raw serial matching
  `^<serial>\s+device` in `adb devices`. An existing network transport is listed as
  `192.0.2.40:41123`, matching neither. **This is the only thing standing between us and a
  dependable manual connection to both phones, and is the bare minimum worth fixing first.**
  Same "reported wrong despite being reachable" family as the false-REACHABLE bug this
  session's cold review already fixed, inverted.

### The bare-minimum connection surface, as actually proven

| Pair | Channel | Reliability |
|---|---|---|
| Mac -> A17 | adb over WiFi (mDNS `:41123`; legacy `:5555` also still open) | 100% while docked/charging |
| Mac -> Pixel | adb over Wireless debugging (mDNS, **ephemeral port**) | good at desk, dies when carried |
| Mac -> Pixel | adb over USB | 100%, 38-63 ms RTT |
| Pixel <-> A17 | **none** | never established or tested |
| phone -> Mac (events) | **none** | no return path exists |

Shape: **the Mac is a hub with two independent spokes.** The phones cannot reach each other
and neither can initiate anything. Buys a full remote shell on both, battery/charging state
on both, live sensors on the Pixel only, app launch / input injection / screencap / file
transfer. Does NOT buy presence, unprompted events, or any reach to a phone off WiFi.

mDNS port observed at **5 distinct values** in one day (41123, 36613, 39759, 42729, 34045).
Never hardcode; always re-resolve.

### Real findings worth keeping

- [x] **Step-event recency works as a motion signal (Pixel only).** `age` collapsed
  1091.9s -> **3.7s** on walking. While walking it sawtooths **13s -> 261s** (hardware
  batching flushes every 2-4 min); stationary it climbs monotonically (893s, 1153s, 4592s).
  **A ~300s threshold separates the two.** The A17 physically cannot do this -- registry
  only, no `last N events` buffer.
- [x] **Android 17 masks step *values* (`[value masked]`) but NOT timestamps.** Not a
  permission problem: shell holds `ACTIVITY_RECOGNITION` as
  `granted=true, SYSTEM_FIXED|GRANTED_BY_DEFAULT`. **Any step-COUNT-delta design is
  impossible; step-RECENCY is the workaround** (newest `ts` vs `/proc/uptime`).
- [x] **Health Connect keeps a permanent step listener** (`connections=2`,
  `Active Duration: 26:28:17`), so kage never registers one -- the buffer stays populated free.
- [x] **The step buffer keeps filling while adb is disconnected** and is readable
  retroactively once reachability returns.
- [x] **ARP and mDNS both answer stale-positive during a real blackout.** Observed mid-38s
  outage: `arp=YES ... mdns=YES` while `icmp=LOSS tcp=FAIL wadb=FAIL`. **Neither is ever
  liveness evidence.** (`phone-check.sh` already defends against this -- it liveness-probes
  after discovery. Verified, not a bug.)
- [x] **Correct "docked" detector is `dumpsys battery`, not adb transport shape.**
  `AC powered: true, USB powered: false` = at the charging stand; `USB powered: true` =
  cabled to a host; both false = on battery. Three states, works on both phones. The
  `usb:`-tag-in-`adb devices -l` approach detects only "cabled to *this Mac*", which was
  false for both phones while they sat charging (`ioreg -c IOUSBHostInterface` = 0 interfaces).
- [x] **Mac-side live BLE RSSI works** -- `blescan2.swift` (CoreBluetooth, ~15 lines,
  `swiftc`, no packages, no TCC problem; `state=5 poweredOn`). 81 peripherals in 15s,
  RSSI **-40 to -91**, real advert counts. This is a genuine live gradient.

### DEAD ENDS — do not retry

- [x] **RSSI as a proximity signal: dead.** Bands overlap *across devices*: the A17 **docked
  at its stand reads -65**, identical to the Pixel at the **far balcony edge** (-65..-81).
  Also drifted **-51 -> -65 at a fixed position, same BSSID, still charging** over ~40 min.
- [x] **Link speed as a proximity signal: dead, structurally.** Device-capability-bound via
  MCS/antenna/channel-width quantization -- A17 tops ~433 Mbps docked, Pixel does 816-864 at
  the same desk. A Pixel-derived `<272 Mbps = edge` rule classifies a *docked A17* as
  being at the balcony. Not portable across devices or routers.
- [x] **ICMP RTT as proximity: dead.** WiFi power-save dominates -- 12-165 ms *at the desk*.
- [x] **ICMP loss as proximity: dead at the edge.** At the far balcony edge, loss was
  **0% (120/120 OK)** while link speed had collapsed 12x. Sustained loss only appears in the
  final "about to break" zone (20%), so it is an imminent-disconnect alarm, not a distance
  measure. A single dropped packet also occurred at `rssi=-39 link=864` -- better than desk.
- [x] **Classic BT RSSI: dead, re-verified.** `system_profiler` reports **-34 identically**
  for the Pixel and the Echo Pop across 5 samples / 40s. Frozen placeholder.
  *Refines memory's `reference_macos_bluetooth_rssi_static`: an RSSI field DOES exist in
  `system_profiler` output; it is simply never updated. CoreBluetooth BLE RSSI is a different,
  genuinely live API.*
- [x] **Identifying the Pixel in a BLE scan without an app: dead.**
  `retrieveConnectedPeripherals` -> 0 (Android exposes no GATT passively to a bonded Mac);
  no advertiser carries Google's mfg ID `00e0`; named advertisers were all neighbours'
  hardware (`ELK-BLEDOM`, `DREO`, `BJ_LED`). **Bonding does NOT rescue this** -- macOS
  resolves rotating LE addresses only for devices it holds an active connection with.
- [x] **Cellular signal read: unusable.** `rsrp=2147483647` (INT_MAX), `level=0`.
- [x] **Alexa / Echo Pop as a presence anchor: no local API.** It IS BT-connected to the Mac
  (`<MAC_REDACTED>`) but its RSSI is frozen too, and it exposes no device-presence query.

### Open — needs a decision or Chirag's action

- [ ] **BLE proximity is buildable but needs a phone-side advertiser.** Mac half is done and
  working. **Zero-code validation available:** install **nRF Connect** on the Pixel, advertise
  a fixed 128-bit UUID, filter the scanner for it, walk to the balcony. BLE's ~10 m range is
  genuinely "at the desk" rather than building-wide, and it is an independent radio that works
  when WiFi does not. Not started.
- [ ] **Phone-side detection is the architecturally correct answer** and was re-derived from
  three independent directions today. `adb` is the act channel, never the detect channel.
  Cheapest path: **Tasker** on the Pixel (WiFi/BT/geofence triggers -> HTTP POST to
  `kage serve`, ntfy fallback off-LAN) -- no APK project. See memory's
  `project_mobile_arm_brainstorm`, which proposed exactly this before this session took the
  adb route. Not started, not decided.
- [ ] `wifi_scan_throttle_enabled` is `null` (unset = throttling on). Settable; **benefit
  unproven**. `cmd wifi start-scan` was confirmed **safe** (does not sever the link) but
  cannot revive an already-dead link.
- [ ] **A17's legacy `adb tcpip` listener on `:5555` is still open.** Tidy with `adb usb`
  or a reboot when convenient.
- [ ] A17 has **`Bonded devices: 0`** -- cannot be a BT anchor without pairing first.
- [ ] **Pixel <-> A17 direct channel never attempted.** Both on the same LAN; nothing set up.
- [ ] **Doze across a real multi-hour absence never tested.** Every disconnection measured
  today was within/near WiFi edge range, not a genuine leave-the-building test.
- [ ] **No raw sample data persisted in-repo** for any threshold above (cold review flagged
  this as an audit gap, inconsistent with this repo's "computed, never recalled" standard).
  Traces live only in the session scratchpad and will be lost.

### Corrections to standing docs

- [x] ~~`docs/cycle-68-mobile-arm-and-presence.md` still reads `PITCH` while its central
  mechanism is proven impossible.~~ **Closed 2026-09-12** -- the doc was rewritten the same
  day to `SUPERSEDED, never built`, exactly the explicit-supersede this item asked for; see
  the doc's own status line and `docs/cycle-69-lid-closed-remote-control.md`, which replaces it.
- [x] ~~`docs/device-pixel-8-connectivity.md` still does not exist~~ **Closed
  2026-09-15** -- written (220 lines), committed `6616e49`.
- [ ] **Cloud-side process errors this session, for the correction log:** claimed RSSI failed
  as a gradient (wrong -- confounded by the phone's WiFi being off until nearly at the desk);
  then claimed it worked (wrong -- cross-device bands overlap); built a docked-detector for
  the wrong definition of "docked"; asserted a `phone-check.sh` mDNS-trust bug without
  reading the script, which already handles it; overclaimed refutation of the `derive()` row
  above. **Three of those four were caught by Chirag or by the subagent cold review, not
  self-caught.** Pattern: a confident mechanism claim was repeatedly made from data whose
  controlling variable had never been varied -- state the untested variable before naming a
  cause.

---

## Idea 2026-09-08 — the stay-at-home phone as an external observer / recovery trigger (not built)

Chirag's framing: kage has a local model that could fix small hiccups (WiFi dropped, Ollama
not running), but **nothing triggers it** when the Mac itself is the thing that's degraded.
Android rejoins WiFi reliably and unattended; macOS is finickier. So use the always-home
Samsung A17 as the outside observer that notices and pokes.

- [ ] **Layer the recovery, because each layer only catches the failure of the one below it.**
  - **L1 — macOS auto-rejoin.** Exists, unreliable, not ours.
  - **L2 — `away-mode.sh`'s watchdog.** Built and live-tested 2026-09-05: polls every 30s
    (default route + ping), cycles `en0` power after two consecutive failures, backs off after
    three failed recoveries. **This already covers the "macOS didn't reconnect" case Chirag
    describes — as long as the watchdog itself is alive.**
  - ~~**L3 — a launchd `KeepAlive` supervisor for the watchdog.** NOT built.~~ **Built
    2026-09-12 by Cycle 69** as launchd job `dev.kage.away.watchdog`, copying `kage monitor`'s
    `MONITOR_JOBS` pattern; see `docs/cycle-69-lid-closed-remote-control.md`. Since
    2026-09-15 it restarts only on an unsuccessful exit (`b125e86`).
  - **L4 — the A17 as external observer.** NOT built. Catches total failure of the Mac,
    including L2 and L3 dying together.

- [ ] **State L4's real limit honestly, because it is easy to over-promise.** The A17 can
  *alert* far more than it can *fix*, and the split is clean:
  - **Mac's network is down** → the A17 cannot reach it over the network either, so it can do
    nothing but notify Chirag's Pixel ("the Mac went dark at 09:14"). That alone is worth
    building: it converts "discovered hours later" into "knew in a minute." ~~Bluetooth is the
    only remaining channel and macOS exposes no run-a-script-over-Bluetooth mechanism, so
    treat network-down as alert-only unless someone proves otherwise.~~
    **CORRECTED 2026-09-11 — "someone proved otherwise."** `adb reverse` gives a docked phone a
    full bidirectional channel to the Mac over USB **bulk endpoints**, never touching IP, so a
    Mac network outage does not sever it. Demonstrated end-to-end (payload confirmed in both
    directions, not merely a tunnel that accepts connections) — no kext, no root, no password,
    no third-party code. **So network-down is *not* alert-only: a docked A17 can genuinely
    trigger a repair in that case too.** Caveat that keeps this honest: it requires the cable,
    and `adb` dies with the Mac — so adb is the **act** channel, never the **detect** channel;
    the phone still needs some other means to notice the Mac went dark. See
    `docs/device-capability-probe-2026-09-09.md`, session log 2026-09-11.
  - **Mac's network is up but a service is down** (Ollama not running, `kage serve` dead,
    watchdog exited) → the A17 *can* reach it, so it can genuinely trigger a repair over
    HTTP. This is the case worth automating.

- [ ] **Prerequisite, and it is the same one blocking everything else here:** any repair that
  touches `pmset`, launchd, or restarting a service needs sudo, which needs the login password
  Chirag currently cannot supply. An A17-triggered repair endpoint that cannot elevate can
  restart user-level things (Ollama, `kage serve`) but not system-level ones. Scope L4 to
  user-level repairs until that is resolved.

- [ ] **Related, same session:** Chirag confirmed presence detection must never unlock —
  Touch ID and the password already cover that — but the machine *should* still know he is
  present. So presence is an awareness signal feeding kage's own state, not an auth factor.

## ~~Found 2026-09-09 — `get_claude_usage()`'s `by_model` includes `<synthetic>` as a fake model~~ — FIXED 2026-11-17 (Cycle 89 slice B)

- [x] **Fixed 2026-11-17 at source**, see `docs/cycle-89-timeout-synthetic-and-test-tree.md` §3.
  D1 was locked to **source** rather than the consumer boundary: `get_claude_usage()` now skips
  synthetic records in both accumulation loops, so every consumer inherits the fix instead of
  re-deriving it (two already had). The literal now appears **once** in the file, as a
  `_SYNTHETIC` module constant, with four uses — the two new guards plus the two pre-existing
  filters in `get_active_model` and `get_correction_rates`, rewritten to use it. The
  `get_correction_rates` filter is kept as defence in depth rather than deleted.

**Measured before and after, live:** `by_model` 11 → **10** entries; `<synthetic>` gone (it was
at **483** requests, up from the 351 this entry recorded in September — it was still
accumulating); `families.other` → **803**, leaving only the real `claude-fable-5`; `sonnet` and `haiku`
unchanged. **The removed count is a dated snapshot, not an identity** — 483 on 2026-11-16,
484 when a cold review re-measured on 2026-11-17, because the transcript corpus is live and
one more limit notice landed in between. An earlier version of this line asserted
`1286 − 483` as closed arithmetic and was wrong by one inside a day.

**Two things this entry did not anticipate.** First, `windows` and `by_model` accumulate in the
*same* loop body, so a guard at the top of the loop necessarily excludes synthetic from the
token/request totals and from `last_message_at` as well. That is the correct direction and is
now asserted: a synthetic record carries **all-zero tokens** (verified against a real
transcript record), so **token totals are unchanged** while **request counts drop** — a harness
artifact was being counted as a real request. Second, filtering here rather than at the
*consumer* boundary keeps `sum(by_model.requests)` consistent with `windows.total.requests`;
a filter in `get_claude_usage_summary()` would have left those two permanently inconsistent.
**Corrected 2026-11-17 by cold review:** this sentence previously claimed the two sums "now
equal, which it did not before." That second clause was false — the reviewer ran a
both-guards-reverted copy against the real cursor and measured them equal in *both* states
(269625=269625 unfiltered, 269141=269141 filtered). Both accumulators increment in the same
loop body from the same record, so the equality is a tautology the filter cannot break. It
was a reasoning error written down as a measured fact.

**The line reference in the original text is stale:** `get_claude_usage_summary()` is at
`webapi.py:597`, not `webapi.py:291`.

3 new tests, all mutation-checked (each fails against the reverted filter).
`test_get_claude_usage_family_grouping` was amended rather than deleted — its only specimen for
the `other` family was `<synthetic>` itself, now `claude-fable-5`, a real `other`-family model.
That test passes both before and after the fix, which is correct: it pins family grouping, not
the filter.

### Original entry, for the record

- [ ] **`get_claude_usage()` never filters harness-injected `<synthetic>` records out of its
  `by_model` aggregation, unlike `get_active_model()` (Cycle 67), which does.** Confirmed
  live: `<synthetic>` appears in `by_model` with a real `requests` count of 351 on this
  machine. `get_claude_usage_summary()` (`webapi.py:291`) forwards this unfiltered to
  `serve.py`'s `/kage/claude-usage` endpoint, so the cockpit's usage widget has been showing
  a bogus 8th "model" row since that endpoint shipped, unrelated to Cycle 67. Not fixed here
  — Cycle 67's `get_correction_rates()` filters `<synthetic>` at its own boundary (new code,
  safe to touch), but `get_claude_usage()` itself is a shared, heavily-consumed function with
  its own test coverage; filtering it there needs its own small cycle checking every
  consumer, not a drive-by fix bundled into an unrelated slice.

## Found 2026-09-07 — the gate protects kage's memory, not the session's observations

- [ ] **kage's two-pass gate has no visibility into data a Claude Code session gathers by
  running commands, and there is currently no path by which it could.** Found when Chirag
  asked whether "the kage privacy layer is running" on an ordinary Claude Code session and
  the honest answer was no. Verified 2026-09-07: `kage serve` not running, nothing listening,
  no `HTTPS_PROXY` and no `ANTHROPIC_BASE_URL` override (so Claude Code talks straight to
  `api.anthropic.com`), and `~/.kage/audit.jsonl`'s newest record was four days stale.

  **The correction that matters, because the first answer given was too broad:** a gated path
  *does* exist. With the `okiro` toggle ON, answers route through `kage_ask`/`kage_recall`,
  and the MCP boundary genuinely gates them — `mcp_server.py:38` runs `_disclosure_gate`,
  `:43` runs `two_pass_gate` on every recalled excerpt, and the session path gates the
  condensed query, history turns and context at `:169-175` (Cycle 39's "gate runs
  unconditionally at the MCP boundary"). So the gap is **not** "there is no gate."

  The gap is its **scope**: the gate sits on the *memory → cloud* path. It sees notes
  retrieved from `~/.kage/memory`. It does not and structurally cannot see what a session
  learns from `ioreg` / `pmset` / `networksetup` / `fdesetup` output and then types into its
  own reply to the model. In the session that surfaced this, that unfiltered set included
  home SSIDs and the full preferred-network list (which contains personal hotspot names),
  local IPs, the Mac's WiFi MAC, `fdesetup status`, and a stated daily six-hour absence
  window — network identifiers plus an absence schedule plus a known auth weakness, which is
  precisely the correlation class Layer 3e exists to break up. `okiro` being ON would not
  have changed any of it.

  **Why this is architectural, not a misconfiguration:** closing it means putting kage
  *in the path* of the session itself rather than beside it. `kage serve` already speaks an
  OpenAI-compatible `/v1/chat/completions`, so an `ANTHROPIC_BASE_URL`-style shim pointed at
  a kage endpoint is the obvious seam — but that is a cycle with real design questions
  (Anthropic vs OpenAI wire-shape translation, streaming, tool-call passthrough, and what a
  gate *should* do to a tool result versus a user turn), not a config toggle. Related to, but
  distinct from, the "route Claude Code through kage" idea in
  `docs/kage-frontdoor-brainstorm` — that one is about a chat surface, this one is about
  egress mediation for an agentic session that runs shell commands.

  Until it is built, the honest framing for anyone reading this: **kage does not mediate
  Claude Code sessions, and nothing in the repo claims otherwise — but a user could
  reasonably assume it does, which is itself the finding.**

## Found 2026-09-05 — Cycle 63's D1 undercounted its own `_call_arm` enumeration (3 of 6)

- [ ] **`docs/cycle-63-ask-pipeline-divergence-map.md`'s D1 names three `_call_arm` call
  sites; there are six, and five of them do not pass `mask_map`.** Re-derived 2026-09-05 by
  re-running the grep the INVARIANT ENUMERATION RULE requires a reviewer to re-run
  independently. Full list: `engine.py:57` ✅ (only site that passes it), `ask.py:207` ❌,
  `mcp_server.py:257` ❌, **`warm_producers.py:76` (calendar) ❌**, **`warm_producers.py:84`
  (gmail) ❌**, **`webapi.py:910` (calendar) ❌** — the last three appear nowhere in the
  Cycle 63 doc or its backlog entries. (The existing `warm_producers` items further down this
  file are a *different* bug — a wrong-field read — not this one.) Severity is unchanged from
  D1's original calibration: **not an egress leak**, since `arms.py:357` still masks the
  outbound arm question when `mask_map is None`; the exposure is the same cross-value
  placeholder-collision hazard, now known to span three more surfaces including the warm-context
  bar, which feeds prompts on `ask`/`chat`/`engine` alike. Note the shape of this: a cycle whose
  entire stated purpose was that prose call-site maps get miscounted, shipped with a miscounted
  call-site map. The executable guard (`tests/test_ask_pipeline_drift.py`) did not catch it
  because its X1 scope was deliberately limited to `ask` + `kage_ask`. **Whoever fixes D1 should
  widen that test's scope to all six sites at the same time.** Guard re-run 2026-09-05: 9 passed,
  5 xfailed, no xpassed — still green, so nothing else in the map has drifted.

## ~~Found 2026-09-05 — latent ThreadPoolExecutor context-manager bug in Cycle 65's proven timeout construction~~ — RETIRED 2026-11-20 (verification sweep)

*Re-verified 2026-11-20. The entry's own verdict was "not a live bug ... recorded so a future
reuse of this pattern doesn't inherit it silently," and the caution has held: the **only**
`with ThreadPoolExecutor` in `src/kage/` is `retrieval.py:166`, which calls `.result()` with
**no timeout**, so the defect (a timeout that does not bound the caller) cannot apply there.
Both places that genuinely bound a deadline use the correct form — 2 `shutdown(wait=False)`
sites. `scripts/probes/cycle65/c1_path_check.py` still exists and still contains the pattern,
but it is a retired one-shot probe. Struck rather than deleted so the lesson survives.*

- [ ] **`scripts/probes/cycle65/c1_path_check.py`'s `run_arm()` uses
  `with ThreadPoolExecutor(...) as ex:`
  around `.result(timeout=...)`, catching `FutTimeout` and returning INSIDE the `with`
  block.** Live-tested during Cycle 66 (2026-09-05): `Executor.__exit__` calls
  `shutdown(wait=True)` unconditionally, which blocks until the abandoned worker thread
  actually finishes — so the `with`-wrapped form does not actually bound the caller's wait
  to the stated timeout when the underlying call genuinely hangs; it only *looks* bounded
  because every real call in that corpus completed well under its deadline (0 of 96 calls in
  `c1_path_check.py` ever hit the timeout branch). Cycle 66's own slice 2 pitch cited this as
  "exactly that construction, proven" — it wasn't proven against a real timeout, only against
  fast calls. Not a live bug (the probe scripts are done, one-shot, retired) — recorded so a
  future reuse of this pattern doesn't inherit it silently. **Checked 2026-09-05 (round-3
  cold review): `phase_c_harvest.py` and `d4_eval.py` do NOT contain this pattern** — grepped
  both directly, zero hits for `ThreadPoolExecutor` in either file. The "if copied" hedge is
  resolved: it wasn't. Correct form: no `with`, explicit
  `executor.shutdown(wait=False)` before raising/returning on timeout,
  `executor.shutdown(wait=True)` on the success path. See
  `docs/cycle-66-ceilings-and-identity-scope.md` §Slice 2 for the corrected version, applied
  to `engine.run_agent`.

- [ ] **`scripts/probes/cycle65/c1_path_check.py`'s `run_arm()` uses
  `with ThreadPoolExecutor(...) as ex:`
  around `.result(timeout=...)`, catching `FutTimeout` and returning INSIDE the `with`
  block.** Live-tested during Cycle 66 (2026-09-05): `Executor.__exit__` calls
  `shutdown(wait=True)` unconditionally, which blocks until the abandoned worker thread
  actually finishes — so the `with`-wrapped form does not actually bound the caller's wait
  to the stated timeout when the underlying call genuinely hangs; it only *looks* bounded
  because every real call in that corpus completed well under its deadline (0 of 96 calls in
  `c1_path_check.py` ever hit the timeout branch). Cycle 66's own slice 2 pitch cited this as
  "exactly that construction, proven" — it wasn't proven against a real timeout, only against
  fast calls. Not a live bug (the probe scripts are done, one-shot, retired) — recorded so a
  future reuse of this pattern doesn't inherit it silently. **Checked 2026-09-05 (round-3
  cold review): `phase_c_harvest.py` and `d4_eval.py` do NOT contain this pattern** — grepped
  both directly, zero hits for `ThreadPoolExecutor` in either file. The "if copied" hedge is
  resolved: it wasn't. Correct form: no `with`, explicit
  `executor.shutdown(wait=False)` before raising/returning on timeout,
  `executor.shutdown(wait=True)` on the success path. See
  `docs/cycle-66-ceilings-and-identity-scope.md` §Slice 2 for the corrected version, applied
  to `engine.run_agent`.

## Found 2026-09-04 — Layer 6 improvement candidates from Cycle 65 (parked, not built)

Cycle 65 ended with three concrete, measured leads that belong to Layer 6's axis
(behavioural steering) rather than to fine-tuning. All evidence in
`docs/cycle-65-local-model-finetuning-evaluation.md` §7.1/§7.2. **Nothing here is built.**

- [ ] **Agent-trajectory capture wire — the blocking gap for everything else.**
  `engine.run_agent` returns `{steps, answer, step_count}` and **records nothing**;
  `serve.py::_handle_agent` writes no audit event; `session_turns` has **0 rows**. Every
  real cockpit agent run ever made is unrecoverable. This is a hole in *Transparent* and
  *Aware* independent of any fine-tuning goal — every agent bug this cycle had to be
  diagnosed by manual re-runs because no record existed. Small change; blocks the two
  items below.
- [ ] **`G1` empty-result loop guard — free and safe, benefit unproven.** At
  `engine.py:334` the loop accepts a final answer even when the last tool output was
  `(no output)`. A ~10-line one-shot pushback measured **exactly flat** on the full 70-task
  Phase A suite (88.9% → 88.9%, pass@5 94.3% → 94.3%, no category regressed) while fixing a
  real failure class live. Not shipped: the class is too rare in that suite to prove benefit
  at n=70, so it needs targeted evidence before going through the 7-step gate. Probe:
  `scripts/probes/cycle65/e1_guard.py` (G0 control verified faithful against base).
  **Do NOT ship `G2`** (verify-after-single-command) — measured **-15.0pp on A3**, -4.6pp
  overall.
- [ ] **Second corrections corpus, separate from `kage-corrections`.** The existing 22-note
  log is dev-workflow content (cloud correcting Qwen3's *code*) and Layer 6's
  `load_learned_prompt` has only two call sites (`librarian.py:407`, `ask.py:314`) — neither
  `engine.run_agent` nor `router._triage_simple` references it, so Layer 6 structurally
  cannot reach agent behaviour today. A separate agent-trajectory corpus would need its own
  wire. Open question deliberately left open: whether it feeds Layer 6's ProTeGi prompt
  rewrite (**which GATE C0 already proved does not close this gap**) or a future retrain.

## Found 2026-09-02 — Ollama silent hang, ~3.5h on a single call, self-recovered

- [ ] **`kage ask`/`run_agent`'s Ollama call can hang for hours with no exception, no
  timeout, and no error** — an escalated, live reproduction of the single-line note
  already in `router.py`'s `_triage_simple` docstring (*"Ollama can hang past a configured
  timeout with no exception ever raised, see kage-corrections memory, 2026-07-07"*), which
  had never been confirmed at this scale or added here. Confirmed 2026-09-02 during Cycle
  65's Phase C harvest (`scripts/probes/cycle65/phase_c_harvest.py`, calling the real
  `engine.run_agent`): a routine trial stalled between log lines `[320/885]` (978s elapsed,
  real time 16:50 EDT) and `[330/885]` (12464s elapsed, real time 20:04 EDT) — **a ~3h11m
  hang on what should be a ~2-3s call**, then resumed and continued normally with no error
  ever surfaced, no traceback, no timeout raised. The process (`ollama` + the harness) was
  never killed; it recovered on its own. This means whatever client-side timeout `run_agent`
  or Ollama's own server passes for `/api/chat` is not reliably enforced end-to-end — a
  real availability risk for `kage serve`/cockpit turns, not just probe harnesses. Not yet
  root-caused (which layer actually hangs — Ollama's Metal/scheduler queue, the HTTP
  client's read timeout, or something else) or scoped into a fix. See
  `docs/cycle-65-local-model-finetuning-evaluation.md` §6.3.1/§8 for the harvest context
  it was found in.

## Diagnosed, root-caused, unscoped

From `docs/cycle-51-cockpit-triage-part-two.md`'s Phase 3/4. Renumbering into individual
pitches was deliberately deferred (Chirag's call, 2026-08-05) to avoid the over-scoping that
forced Cycles 48/49 to be re-cut. These are real, named, and ready to draft whenever picked up.

- [ ] **B4 (Chroma staleness) — `kage serve`'s 502s. Root cause REOPENED 2026-08-29,
  Cycle 64.** The mechanism recorded here since 2026-08-05 — a long-lived process's cached
  ChromaDB `System` desyncing from cross-process writes — does **not** reproduce: live
  probes against a copy of the real index (`add`, `delete`, `delete_collection`, a full
  `reindex --force` + repopulate, 8-thread concurrency) were all read back correctly. See
  `docs/cycle-64-serve-error-diagnostics.md` for the full reproduction table. The original
  502s were real; the trigger was never identified because `serve.py`'s exception handlers
  swallowed every failure with no traceback and no audit record (`traceback` wasn't even
  imported) — Cycle 64 closes that blind spot: all 4 relevant `except Exception` sites now
  write a `serve_request_failed` audit record (`endpoint`, `identity` where in scope,
  `exc_type`, `exc_str`, `traceback`) before returning their existing, unchanged
  client-facing error. **Still open**, now with a mechanism to actually diagnose the next
  occurrence instead of losing it. Closing the chroma client per call (the fix this entry
  used to imply) was deliberately deferred — collection objects die after `client.close()`,
  so it would need a 10-call-site seam change on top of nothing currently demonstrating
  it's broken.
- [ ] **B2 — Scout produces 0 cards sometimes.** Still a genuinely open probe, not diagnosed.
  Cycle 48's "unchecked returncode" theory is unconfirmed — `claude -p` printing a rate-limit
  notice plausibly still exits 0.
- [ ] **A3 — knowledge capped at an old cycle.** Root cause: `kage import` has no dedup on
  `source` (`import_` in `cli/__init__.py` as of 2026-08-26 — was `cli.py:744` as of
  2026-08-04, moved by Cycle 38 Phase 1, re-verify). Stats need re-snapshotting — the
  triage doc's own numbers (90/8 docs) were already stale when written.
  **Re-confirmed live 2026-08-18** via `scripts/probes/TEST_TARGETS.md` item #53
  (claude-opus-generated probe): importing the identical real `.md` file twice via
  `kage import` produced 2 notes in the target project, not 1 — genuine duplication,
  no dedup-on-source anywhere in the path. No longer theoretical.
  **Re-re-confirmed live 2026-08-24** via a fresh manual diagnostic (not the automated
  harness): 2 distinct memory IDs (`20260824T172107-3b6ec9`, `20260824T172107-df6d88`),
  identical content, same timestamp second, verified directly against `indexes/kage.db`.
  Still open, still no scope decided — three independent confirmations now, a month apart.
- [x] ~~**A4 — Agent-mode receipt lies.**~~ **SHIPPED 2026-08-11, Cycle 58
  (`docs/cycle-58-receipt-honesty.md`).** The agent receipt no longer hardcodes "nothing
  left your machine" — it now says "commands not audited for network use," an honest
  unknown rather than a false claim, since `run_agent`'s return shape carries no network
  signal at all. 2 cold reviews, 1430/1430 tests pass.
- [x] ~~**A5 — local turn + network arm renders `0 masked`.**~~ **SHIPPED 2026-08-11,
  Cycle 58 (`docs/cycle-58-receipt-honesty.md`).** `_call_arm` gained a `mask_map`
  out-param threaded through `_prepare`/`_finish_buffered`/`answer_stream`'s local branch;
  the arm's own masking event is now captured instead of discarded. Also closed as a side
  effect: the unconditional mapping-discard that affected cloud turns too (no arm
  attribution, even though the count usually came out right by coincidence). Re-run of the
  original reproduction probe confirms the fix live: `masked_count: 1`,
  `egress_diff: [{'placeholder': '[REDACTED_1]', 'value': 'SECRET-VALUE-12345'}]` where it
  previously showed `0`/`[]`. Not fixed here (logged, narrow reachability): a local turn's
  arm *result* is never restored, so an echoing network arm could surface a literal
  placeholder in the answer; and the `chat_dispatch` audit write stays gated on
  `prep["masked"]`, so local-turn arm masking is now visible in the receipt but still
  produces no `audit.jsonl` record.
- [x] **A6 — queue + audit have no identity dimension. FIXED Cycle 66 Slice 4 (2026-09-05).**
  `get_queue`, `get_audit`, and `get_wall_integrity` each now take an optional `identity`
  parameter (default `None` = unfiltered, preserving every existing caller's behavior
  unchanged); mutation-tested against both a coarse mutant (parameter removed) and a
  surgical mutant (parameter kept, fail-closed logic silently dropped) before shipping.
  **Correction to this item's own original claim:** direct inspection of the real
  `audit.jsonl` (2026-09-05) found the opposite of what this entry said — real records are
  almost entirely untagged (1 `arm_call` record out of ~200 sampled carried `identity`; the
  dominant types `quota_check`/`chat_dispatch`/`calendar_write` carry none). `get_audit`'s
  fix still filters correctly and fails closed (a record with no identity field is excluded
  under any identity filter, never included by default) — but this means an identity-scoped
  audit view is honestly *sparse* today, not merely narrowed. See the new item below for the
  actual instrumentation gap. Also found, not assumed: two of `get_queue`'s four sub-sources
  (calendar proposals via `calendar_write.get_queue()`, privacy-queue entries via
  `gate.load_queue()`) carry no identity field in their current schema at all — both are
  excluded (fail closed) under an identity filter rather than guessed at; unfiltered calls
  are unaffected. See `docs/cycle-66-ceilings-and-identity-scope.md` §Slice 4.
- [ ] **A7 — calendar-write rows carry zero identity references.** Write-arm schema change +
  backwards-compat needed for existing proposal files. Confirmed still true 2026-09-05 while
  fixing A6: `calendar_write.propose_create()`'s signature has no identity parameter at all.
- [ ] **Found 2026-09-05 — most audit.jsonl record types carry no identity field.** Only
  `arm_call` records were observed tagged (1 of ~200 sampled); `quota_check` (the dominant
  type, 172 of ~200), `chat_dispatch`, and `calendar_write` carry none. A6's fix (above) makes
  `get_audit(identity=...)` fail closed and correct, but an identity-scoped audit view will
  return very few rows until audit-writing call sites are updated to include `identity` where
  it's available at write time — a genuinely separate, larger instrumentation project, not a
  filter bug. Not fixed here; scoping it is future work.
- [ ] **C1 — decided yes, not drafted.** Give Chat mode a read-only file arm, distinct from
  Agent mode's bash access — needs its own egress/identity story since it's a new arm.
- [ ] **C2 — decided yes, not drafted.** Route arm-detection (websearch/browser triggering)
  through a local intent classifier instead of keyword matching — Cycle 33 already showed the
  naive substring approach over-triggers.

*(A2, A8: resolved/decided, no cycle needed — not tracked here. C3: decided **not now**,
locked, not backlog.)*

## Blocked

- [ ] **Cycle 45.4 — agent provider policy.** Undrafted. Direct prerequisite for cockpit bugs
  #6/#7: Scout/Librarian/Monitor/arms aren't callable from the cockpit at all until this
  exists (quota-pool cloud allowlist for Scout/Librarian/router).

## Idea-derived, not defects — added 2026-08-25

*From the competitive sweep in `docs/local-jarvis-clone-sweep-2026-08-24.md`. These are
**opportunities, not bugs** — nothing is broken today. Kept here rather than only in the sweep
doc because Chirag asked for them to be tracked and grouped into a cycle. Both come from
`github.com/TheCidSama/notchpilot`, found via the Umi trail.*

- [ ] **Claude Code `PreToolUse` hooks — kage's mediator thesis at a point kage doesn't
  occupy.** Verified 2026-08-24: no Claude Code hook is referenced anywhere in kage's docs,
  `CLAUDE.md`, or `src/kage/`, and `~/.claude/settings.json` currently has **zero hooks
  configured**. Today kage integrates with Claude Code only as an MCP *server* — a capability
  offered **downstream**. A hook is the opposite direction: kage **upstream** of Claude Code's
  own tool calls, able to observe, gate, or veto them before they run. `notchpilot` proves the
  mechanism works in practice (it installs hooks into `~/.claude/settings.json`, runs a
  loopback-only 127.0.0.1 server for lifecycle events, and answers `PreToolUse` with
  Deny / Allow once / Allow for session). This is a strictly larger claim on kage's own
  "MEDIATOR — a second layer between intent and the world" definition than anything kage
  currently does, on the tool Chirag uses most.
  **Not a quick win, and must not be scoped as one:** it puts kage in the execution path of
  another agent's tools — a security-critical trust boundary kage has never built, requiring
  the full mandatory cold-review treatment (design + implementation + consolidated). Also a
  real availability risk: a hook that hangs or crashes degrades Claude Code itself, so
  fail-open-vs-fail-closed is a genuine design decision here, not a detail. **Very likely its
  own cycle, not a slice inside another one.**
- [ ] **A third HITL surface — ambient, neither desk-bound nor voice.** kage's
  propose→approve→execute HITL is a real differentiator but requires the CLI or the cockpit,
  which conflicts with Seamless/Invisible and will block hands-free use the moment a voice
  surface ships. `notchpilot` demonstrates a third option for a Mac: a Dynamic-Island-style
  **notch** companion — always visible, zero context switch, degrades to a glance, no speech
  required. Against kage's own 10 characteristics this arguably scores *higher* than a spoken
  permission prompt (Silent + Invisible + Aware simultaneously). Worth evaluating **against**
  voice-answerable approval, not after it.
  Design discipline to copy if this is built: `notchpilot` *"only surfaces decisions the
  terminal would require anyway"* — it respects the CLI's existing permission mode and
  `permissions.allow` rules rather than inventing a parallel permission model. That is kage's
  own additive-layer principle applied to an approval UI, and it is what keeps a second
  surface from becoming a second, diverging source of truth about what is allowed.

**Suggested cycle grouping (not drafted, not numbered) — DONE IN FULL, Cycle 66 (2026-09-05,
consolidated review). All three items below closed; nothing left open in this grouping.**
The ambient-HITL item above had a real, already-documented **prerequisite** that made a
coherent small cycle on its own, unblocking three things at once:
1. **A6** (this file, above) — **fixed.** `get_queue`/`get_audit`/`get_wall_integrity` now take
   an identity parameter. (The original claim here that "the live log carries `family`/
   `school`/`personal` records" was itself wrong — corrected above where A6 is marked done.)
2. **Cycle 61's deferred `_VIEW_HANDLERS` scope** (this file, ~line 434) — **fixed.** `queue`
   and `wall_integrity` are wired into `_VIEW_HANDLERS`; `get_screen_view(view_id, identity)`
   now takes a required `identity` and threads it to both. The `ponytail:` comment that named
   this upgrade path has been removed from `webapi.py` — it's done, not deferred. A second
   mandatory security cold review on this specific wiring passed clean (2026-09-05). See
   `docs/cycle-66-ceilings-and-identity-scope.md` §Slice 4.
3. **Any new HITL surface**, ambient or voice, must render the approval queue — and would leak
   across identities in exactly the way Cycle 61's cold review already caught once. Still
   applies to any such surface built after this point; A6 being fixed is what makes it safe.
`PreToolUse` stays out of this grouping — bundling a security-critical trust boundary into a
queue-scoping cycle is the exact over-scoping that forced Cycles 48/49 to be re-cut.

## Claude quota API — confirmed live 2026-08-29, head-to-head vs Anthropic's own client

*Found by tracing the **official** Anthropic Claude Code extension bundled inside Antigravity
(`~/.antigravity/extensions/anthropic.claude-code-2.1.145-darwin-arm64`, which ships the real
208 MB `claude` native binary). Its usage mapper was extracted **verbatim** from `extension.js`
and run head-to-head against kage's own `build_quota_map`, on one identical live response from
`GET https://api.anthropic.com/api/oauth/usage`. Rank-1 evidence throughout — real API, both
real mappers, no prose in the loop. The CLI has no non-interactive usage subcommand (`/usage`
is TUI-only), which is why the mapper was exercised directly.*

**✅ VALIDATION FIRST — not a defect, and it should stop anyone from rewriting the core.**
kage's numbers are **identical** to Anthropic's own client on the same input: session **27%**,
weekly **3%**, both mappers. kage's endpoint (`webapi.py:105`), its `anthropic-beta:
oauth-2025-04-20` header, and its keychain OAuth read are exactly what the official extension
does (`rD = "oauth-2025-04-20"`, confirmed verbatim). Cycle 42's approach is **correct and
reference-validated**, not a workaround that might break. kage is in fact *better* at one
thing: it renders human reset countdowns (`4h36m`, `7d`) via `_fmt_reset`, where the extension
passes raw ISO timestamps further downstream. Everything below is additive — none of it says
the existing implementation is wrong.

- [ ] **DEFECT — `get_claude_quota()` never refreshes an expiring OAuth token, so the quota
  widget silently dies until something else refreshes it.** The official extension's
  `getAuthHeaders()` checks `isExpiringSoon(expiresAt)` *before every call*, refreshes via
  `refreshOAuthToken()`, and only falls back to the stale token with a logged warning if the
  refresh itself fails. kage's `get_claude_quota()` reads the keychain and calls — no expiry
  check, no refresh. When the token lapses, kage returns `{"available": False, "reason": "HTTP
  401"}` and the cockpit's Claude bars go dark until Claude Code itself happens to refresh the
  keychain entry out of band. **This is the only real *bug* in this section** — the rest are
  enhancements. The keychain payload kage already parses (`claudeAiOauth`) carries
  `refreshToken` and `expiresAt`, so the inputs are on hand; what's missing is the refresh call
  and a decision on whether kage should write a refreshed token back to the shared keychain
  entry (it is Claude Code's, not kage's — a real trust/ownership question, not a detail).
- [ ] **The server publishes a normalized `limits[]` array that NEITHER kage nor Anthropic's
  own extension reads.** Live response:
  ```json
  "limits": [
    {"kind":"session",   "group":"session","percent":27,"severity":"normal",
     "resets_at":"2026-08-29T18:09:59Z","scope":null,"is_active":true},
    {"kind":"weekly_all","group":"weekly", "percent":3, "severity":"normal",
     "resets_at":"2026-09-05T07:59:59Z","scope":null,"is_active":false}
  ]
  ```
  Both clients instead hardcode key lookups (`five_hour`, `seven_day`, …). Reading `limits[]`
  is strictly better on four counts: **(a)** new limit kinds appear with no code change;
  **(b)** `severity` is *server-computed*, so kage stops inventing its own colour thresholds;
  **(c)** `is_active` says which limit is actually **binding right now** — live, `session` is
  `true` and `weekly_all` is `false`, yet both clients render two bars of equal visual weight,
  losing that signal entirely; **(d)** it is immune to the codename churn below.
- [ ] **Hardcoding window keys is actively fragile — the response is full of unreleased
  codenames.** Live top-level keys (18 total): `five_hour`, `seven_day`, `seven_day_opus`,
  `seven_day_sonnet`, `seven_day_cowork`, `seven_day_omelette`, `seven_day_oauth_apps`,
  `extra_usage`, `limits`, `spend`, `member_dashboard_available`, plus `amber_ladder`,
  `cinder_cove`, `iguana_necktie`, `juniper_tide`, `nimbus_quill`, `omelette_promotional`,
  `tangelo`. Most are null; **`nimbus_quill` actually carries data** (`utilization: 0.0`).
  These will churn without notice. Each window also carries `limit_dollars` / `used_dollars` /
  `remaining_dollars` / `locked_reason` (all null on this plan) — the schema supports
  dollar-denominated limits kage has never seen.
- [ ] **`extra_usage` and `spend` are unmapped by kage.** The official extension maps
  `extra_usage`; kage drops it. Live shape is richer than the extension surfaces:
  `{is_enabled:false, monthly_limit, used_credits, utilization, currency, decimal_places,
  disabled_reason, user_disabled:true, spend_limit_reached:false, credits_ever_enabled:true,
  daily, weekly}`. Currently inert on this account — but `credits_ever_enabled: true` means
  enabling credits later would make kage blind to that spend while the extension shows it.
  `spend` (`{used:{amount_minor,currency,exponent}, limit, percent, severity, enabled,
  can_purchase_credits, …}`) is mapped by **neither** client.
- [ ] **Dead fetch — `seven_day_opus` and `seven_day_sonnet` come back `null`.**
  `webapi.py:116-119` requests four windows; `build_quota_map` (`cockpit.html:1340`) renders
  two. **This is NOT data loss** — an earlier pass in this session wrongly claimed the Opus
  weekly window was decision-relevant data being discarded; a live call disproved it. Both
  model-specific windows are null on this plan, and the official extension maps
  `seven_day_sonnet` but has **no** `seven_day_opus` at all. Harmless, but it is dead code that
  reads as meaningful — remove it, or better, subsume it by switching to `limits[]`.
  *(Recorded as a correction because assuming a gap from a field name, without a live check, is
  exactly the failure this file's own header warns about.)*

## `kage migrate` bug — FIXED 2026-08-29 (same session it was found)

- [x] ~~**`migrate_identity_axis`'s SQL has no guard for notes that already declare a
  non-`personal` identity, so a plain `kage migrate` corrupts them.**~~ **FIXED
  2026-08-29.** Both SQL statements (`identity.py:131`, `:138`) now exclude any note that
  already has a row in `memory_identities`, of any identity, not just `'personal'`. First
  slice run through the corrected dev-workflow (task description in natural language to
  local, not a pre-written diff) — local's first attempt at the fix was correct on the
  first try; the regression test (`test_migrate_does_not_add_personal_to_a_note_with_a_
  different_identity`, `test_cli.py`) needed one re-dispatch after local invented
  nonexistent `memories` columns (`updated_at`, `body`) on its first attempt, caught by
  checking the generated SQL against `store.py`'s real `CREATE TABLE`, per this project's
  own REAL-SCHEMA TEST RULE — logged to `kage-corrections`. Test verified to fail against
  the pre-fix code via a live flip-test, then restored clean. 1502 passed + 5 xfailed;
  `git diff --stat src/` shows only the 2 corrected lines in `identity.py`.

  **Original finding, for the record:** found while running `kage migrate` to fix a real
  index gap (29 notes missing from `memory_projects`, 36 from `memory_identities` —
  themselves confirmed live via `kage migrate --dry-run`). The function's two halves
  disagreed: the **frontmatter loop** (`identity.py:151`) correctly skipped any note whose
  frontmatter already had an `identities:` block; the **SQL** did an unguarded `INSERT OR
  IGNORE INTO memory_identities SELECT id, 'personal' FROM memories` across every row, with
  no matching skip. On this machine that added a spurious `personal` row to the 7
  scratch/probe notes deliberately scoped to `scratch`/`scratch4`/`scratch5` — putting the
  DB in direct disagreement with their own frontmatter. Manually reverted in-session before
  the code fix landed (`DELETE FROM memory_identities WHERE identity='personal' AND mem_id
  IN (...)`, the 7 ids recorded before running the migration). Same class of bug as Cycle
  28.1's write-wall hotfix (a bulk/shared operation missing a per-note identity check),
  just in the *migration* path rather than a live writer.

## Known bugs — confirmed live 2026-08-24, full analysis of all 5 harness runs' results

Full pass over every `status: "fail"` entry across all 5 of today's `self-correcting-*.json`
result files (23 unique item numbers), reading the actual generated `probe_target_N.py` source
and live-reproducing each real-looking one directly against the CLI, not just trusting the
generated script's own verdict. Confirmed one more real kage bug, and three distinct, real
*generation-defect patterns* — none of them the "returncode-only assertion" class Cycle 62's D3
detector already catches, so they represent a genuine gap the current junk detector cannot see
(it only inspects assertion *shape*, not task fidelity or CLI-surface accuracy):

- [ ] **`kage calendar propose` accepts a completely invalid date string with zero validation
  (`TEST_TARGETS.md` `#67`).** Live-reproduced: `kage calendar propose --title "..." --start
  "not-a-date" --end "also-not-a-date"` returned `rc=0` and staged a real proposal
  (`20260824T172914-4da0dc`) that showed up in `kage calendar queue` with the garbage strings
  intact — no rejection anywhere in the propose path. Test artifact rejected immediately after
  confirming (`kage calendar reject`, never `approve` — per the standing rule that
  `kage calendar approve` is never automated). Real risk: a bad date only surfaces later, if at
  all, when `approve` tries to hand it to EventKit — failing far from the point where the mistake
  was actually made, with a much less actionable error. Needs its own fix (validate at propose
  time, before staging) — no scope decided yet.
- [x] **Generation-defect pattern: task misunderstanding, not just weak assertions — the current
  D3 detector cannot see this class at all.** Two items' scripts tested something adjacent to,
  but not actually, what the item asked: `#105` ("browser arm — real keywords: browser, 'browse
  to'", i.e. does `_detect_arms` route on those keywords) instead launched `kage code <folder>`
  (Cycle 39's Antigravity IDE launcher) — an entirely unrelated command the model associated with
  "browser" via surface wordplay, not the arm-routing behavior the item names. `#106` (websearch
  arm keyword routing) tested `kage websearch status` (the SearXNG service-reachability check)
  conflated with a real `--cloud` ask, missing the actual arm-detection question. D3's detector
  only checks whether an assertion touches *real content* — it has no way to check whether that
  content is *the right content for the stated task*, and this is a real, distinct ceiling, not
  a fixable oversight in the existing heuristic. **Fixed for 0 cost**: no code changed; noting the
  ceiling here is the finding.
- [x] ~~**Generation-defect pattern: flags hallucinated across commands.**~~ `#81`'s script
  correctly used the real `remember --local` flag, then wrongly assumed `ask` also accepts
  `--local` (it doesn't — confirmed via `kage ask --help`), producing a Click usage-error (exit
  code 2) that the script's own verdict logic misattributed as a kage-behavior failure rather than
  its own authoring mistake. A model that gets one subcommand's flag right does not reliably
  carry that correctly to a sibling subcommand.
- [x] ~~**Generation-defect pattern: brittle exact-wording assumptions on CLI output.**~~ `#66`'s
  script expected the word "required" for a missing-required-option error; kage's real Typer/Click
  message is `Missing option '--start'.` (live-confirmed correct behavior on stderr) — a wording
  mismatch, not a real defect. `#72`/`#73` similarly failed with "Could not parse proposal id
  from output" — their own regex/parsing assumptions about the real `kage calendar queue`/propose
  output format didn't match reality, not a kage defect in those two cases (not independently
  re-verified line-by-line, but the failure shape matches this exact pattern).
- [x] **Structurally unreachable, not new findings — `#31`/`#33` failing is expected, not a bug.**
  Both use dead/misconfigured provider names (`openrouter-deepseek`, `openrouter-qwen3`), already
  flagged "UNREACHABLE AS WRITTEN" in `TEST_TARGETS.md` since 2026-08-22. Their `fail` entries in
  today's runs are consistent with that, not a new signal.

## Known bugs — confirmed live 2026-08-24, diagnostic manual run

After the D7/D8 follow-up campaign's automated generation runs hit diminishing returns (66→84
of 106 items checked across 5 runs, but pass rate trended 5%→16%→19%→12%→4% as remaining items
shifted from generation-reliability noise to real content), a manual diagnostic pass — test
scripts hand-written directly against the real `kage` CLI, not generated by a free-tier model —
was run against a sample of the 20 still-testable pending items (excluding `#31`/`#33`, confirmed
unreachable-as-written on dead providers). Goal: disambiguate genuine kage bugs from
free-tier-model unreliability. Two real, confirmed bugs surfaced (one already tracked, one new):

- [ ] **`#53`'s finding is `A3` (above), re-re-confirmed, not a new bug — see `A3`'s entry at
  the top of this file** for the 2026-08-24 database-level re-confirmation. Not re-logged twice.
- [ ] **`--always-ask`'s "session approval memory" is a no-op for `kage ask` (`TEST_TARGETS.md`
  `#4`).** Root cause confirmed by reading source: `cli/__init__.py:203`'s (was `:238` before
  Cycle 38 Phase 2b moved `ask`'s body out to `cli/commands/ask.py`, 2026-08-28; was `cli.py:505`
  before Cycle 38 Phase 2a's package conversion, 2026-08-26) `_session_approvals: dict[str,
  bool] = {}` is a plain in-process module-level dict, still read/written by `ask.py` only via a
  `_cli._session_approvals` reach-back (unchanged behavior — Phase 2b was a pure move, this bug
  was deliberately not fixed as part of it, per that phase's own plan). Every `kage ask`
  invocation from a shell is a fresh Python process, so this dict is always empty at start —
  approval can never actually persist across separate `ask` calls regardless of the
  `--always-ask` flag or the `session_remember_approval` config default. Live-reproduced: with a genuinely mixed
  local/cloud-eligible note set (needed to trigger the confirm prompt at all — an all-local or
  all-cloud-eligible set never reaches it), a **second** `kage ask` call re-prompted and aborted
  on EOF identically whether or not `--always-ask` was passed. The flag's help text ("overrides
  session approval memory") is misleading for this specific command — there is no cross-invocation
  session to override in the first place. Likely still works as documented within a single
  long-lived process (`kage chat`'s REPL, `kage serve`'s request handling) — not re-checked here.
  Either the help text needs correcting to scope this to single-process use, or genuine
  cross-invocation persistence (a file-backed token) is a real missing feature — undecided which.
- [x] **Confirms the earlier-run diagnosis was right: the pipeline's own remaining generation
  failures were dominated by model/infra reliability, not kage defects.** Of the 20 sampled items,
  10 were run to a clear verdict by hand: 2 real bugs (above), several came back a clean PASS
  (`#2` recall/ask retrieval agreement, `#9` provider-not-configured error clarity, `#13`
  `--auto`/`--provider` mutual exclusivity, `#17` empty-result-set project scope, `#5` `--think`
  latency delta with no timeout crossing), and 2 (`#6`/`#7`, empty/whitespace-only questions) are
  arguably not bugs at all — kage answers gracefully ("I don't know") rather than crashing, which
  fits the project's own graceful-degradation philosophy; the test items themselves are
  under-specified about what "correct" would even mean here, not evidence of a defect.

## Known bugs — confirmed live 2026-08-22/23

- [ ] **Two more `PROVIDER_POOL` generation providers are dead: `openrouter-fast` and
  `gemini`.** Found live during Cycle 62's D7/D8 27-item re-verification run
  (2026-08-22/23): both returned `HTTP Error 404: Not Found` on every call, confirmed
  again directly via `cli._call_cloud()` outside the harness. `openrouter-fast`'s
  configured model (`openai/gpt-oss-20b:free`) appears discontinued on OpenRouter's free
  tier, same failure class as the already-known-dead `openrouter-code`/`openrouter-long`.
  `gemini`'s failure has a different, deeper root cause: its provider entry in
  `~/.kage/config.json` was lost in the `~/.kage` deletion incident and never restored, so
  it now falls back to `cloud.py`'s `DEFAULT_PROVIDERS["gemini"]` hardcoded model
  (`gemini-2.0-flash`), which is itself now 404 — this is a real, out-of-scope `cloud.py`
  bug (a stale hardcoded default model), separate from anything Cycle 62 touches. Removed
  both from `PROVIDER_POOL` in `self_correcting_pipeline.py` (2026-08-23) as the pragmatic
  harness-level fix; `cloud.py`'s stale default is left for its own cycle.
- [ ] **`openrouter/free` (the router-alias model string, not a specific model) silently
  ignores `response_format` on some backing models.** Found live during Cycle 62's D1
  execution: an identical request with a `json_schema` `response_format` landed on
  `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free` in one call (honored the schema,
  clean JSON) and `poolside/laguna-s-2.1:free` in another (ignored it entirely, returned
  markdown-wrapped prose, no error from OpenRouter either way). The alias rotates which
  real model serves a request; not every backing model supports structured output, and
  OpenRouter does not surface that as an error — it just degrades silently. Cycle 62's
  D3 junk-rejection / unparseable-output retry already provides a safety net for this
  (a script that doesn't parse as the required schema fails and retries), but it's worth
  naming directly: any code relying on `openrouter/free` honoring `response_format`
  should not assume every call succeeds structurally, only that failures are detectable.
- [x] ~~**Quantified: the schema-unreliability above is far worse for `fireworks` than any
  OpenRouter alias.**~~ **Fixed 2026-08-24** by reordering `PROVIDER_POOL`. Found during the
  full 40-item D7/D8 follow-up run (2026-08-24): per-provider schema-failure rate over the
  whole run was `mistral` **0/21 (0%)**, `openrouter-reason` 7/29 (24%), `openrouter-free`
  12/21 (57%), `fireworks` **8/8 (100%)** — every single `fireworks` attempt returned a
  non-JSON reply, consistent with the already-documented ceiling comment above `PROVIDER_POOL`
  (`fireworks`'s `deepseek-v4-pro` is a reasoning-style model that burns its 1024-token cap on
  planning prose before ever emitting the required JSON). Only 2/40 items passed this run;
  16 of the 38 non-passes were pure `generation_failed` (never reached judgment) rather than
  real content-quality rejections, and schema failures were the dominant cause. Fixed by
  reordering `PROVIDER_POOL` to `["mistral", "openrouter-reason", "openrouter-free",
  "fireworks"]` — most-reliable-first, `fireworks` kept as a last resort rather than removed
  entirely (a live decision, not automatic: free-tier capacity still has some value even at
  low reliability). Not re-run yet against the 38 still-pending items after this reorder.

## Known bugs — confirmed live 2026-08-04, RE-CHECK BEFORE TRUSTING

Several sibling items from the same sweep have since shipped (markdown rendering → Cycle 55;
agent-mode fix → Cycle 51.2), so treat this sub-list as leads, not current fact, until
re-verified.

- [ ] `kage websearch status` reports `reachable: yes` even when SearXNG returns 0 results on
  every query.
- [ ] Browser arm: URLs containing `&` silently truncate.
- [x] ~~`arms.py` — `'reply'` is still a registered gmail arm-trigger keyword, collides with
  any prompt using the ordinary English word "reply."~~ **FIXED, verified 2026-09-05**
  (already landed Cycle 64 per CLAUDE.md's header; confirmed by direct grep — no `'reply'`
  string remains in `arms.py`'s trigger list).
- [x] ~~`kage ask --limit 0` — unhandled ChromaDB `TypeError`, raw traceback surfaces to the
  user instead of a clean error.~~ **FIXED, verified 2026-09-05** (already landed Cycle 64;
  confirmed `retrieval.py`'s `_search_vec` has an explicit `if limit <= 0: return []` guard).

## Found 2026-08-12, unfixed and unnumbered

- [x] ~~**Agent mode is fully broken — `agentReceiptHtml is not defined`.**~~ **FIXED
  2026-08-12, commit `baa2081`** (no cycle doc — too small/clear-cut to warrant a pitch;
  the commit message is the record). Root cause: `agentReceiptHtml` (added Cycle 58) was
  declared inside the Chat IIFE, but its only caller, `agentSend()`, lives in the separate
  Agent IIFE — a different JS closure, out of scope. Every Agent-mode turn ran its bash
  command(s) fine, then threw on render, so the user never saw the answer. Fix: moved
  `receiptHtml` + `agentReceiptHtml` to the outer `<script>` scope, same place
  `renderMarkdown`/`escapeHtml` already live — reachable from every nested IIFE instead of
  just one. Live-confirmed broken, then live-confirmed fixed via a real cockpit Agent-mode
  call. Full suite 1437/1437 passed. **Known test blind spot, not fixed here:**
  `test_cockpit_receipt.py` passed throughout this bug's entire life — it extracts the
  function by regex and evals it in an isolated Node context, which proves the function's
  own logic but never its real reachability from its actual call site on the page.

## Found 2026-08-13, unfixed and unnumbered (cont'd)

- [ ] **Agent mode's final answer can misreport its own tool output — confirmed, not
  inferred.** Live run via `run_test_pipeline.py` (gemini-generated browser-arm probe):
  the real bash step printed `{"status": "ERROR", "message": "...expected str, bytes or
  os.PathLike object, not tuple"}` — a genuine Python `TypeError` from a bug in the
  generated script. Local's own final-answer text reported a *different* result:
  `{"status": "FAIL", "message": "Mismatch: Expected '/test_no_ampersand', Got 'null'"}` —
  plausible-sounding, same shape, but not what actually happened. Verified by diffing the
  logged raw step output against the logged final answer directly, not by inference.
  This means trusting Agent mode's chat-bubble summary alone (the only thing cockpit's UI
  currently shows — see the "agentReceiptHtml" fix and the render path in general) can
  give a **wrong** result even when execution itself worked correctly and produced an
  unambiguous real error. Not scoped yet — needs its own investigation into whether this
  is a `_AGENT_SYSTEM` prompt gap (no instruction to quote real tool output verbatim in
  the final answer) or a deeper local-model summarization-drift issue. Directly relevant
  to the already-logged "no progress visibility" item above — if the *summary* can't be
  trusted either, visibility into raw steps isn't optional polish, it's load-bearing.
- [ ] **`run_test_pipeline.py`-generated scripts can contain real bugs of their own** —
  expected in general (cloud-generated code isn't exempt from the usual review discipline)
  but worth naming the two concrete kinds seen so far so future runs can be read for them
  specifically: (1) a trailing-comma tuple typo (`x = f"..." ,` — classic Python mistake,
  silently changes an assignment's type); (2) a fabricated CLI invocation the model assumed
  existed (`kage open-browser`) rather than verifying against `kage --help` first, despite
  its own comment honestly flagging it as an unverified assumption. Neither is a pipeline
  bug — both are exactly what code review is for — but a generated script's own
  self-flagged "ASSUMPTION" comments are worth grep-ing for and checking before trusting a
  generated probe's result.

## Found 2026-08-18, unfixed and unnumbered

- [x] ~~**`warm_producers.produce_frontmost_app()` reads the wrong field — the warm fact
  named `frontmost_app` has never contained an app name.** `ObserveEvent`
  (`observe.py:50`) carries `app` (the real app name, from `NSWorkspace.localizedName()`)
  and `ax_text` (the focused element's text content) as separate fields. The producer
  (`warm_producers.py:120`) reads **`ax_text`**. Both covering tests
  (`tests/test_warm_producers.py:153`, `:160`) assert only that it reads the last log
  event and returns `None` on an empty log — neither can distinguish the two fields, so
  both pass against the bug. Same *fragment-not-the-real-thing* class as Cycle 49,
  Cycle 58, and `agentReceiptHtml`.~~

- [x] ~~**…and the fact is inert for every model anyway — produced, sanitized, written to
  disk, never rendered into a prompt.** `warm_producers.render_s()` is the only function
  building the context bar that reaches a prompt (`engine.py:75`, `cli.py:1302`,
  `cli.py:2149`); it renders `identity`, `project`, `pending_approvals`, `calendar_next`,
  day-part and `now` — never `frontmost_app`. Full reference list is only 4 lines, all
  inside `warm_producers.py` (`:36` TTL, `:120` def, `:126` return, `:165` registry); its
  sole outside consumer is `webapi.get_warm()` (`webapi.py:895`) feeding the cockpit's
  warm display rail. So it costs a log read + sanitize + `warm.json` write every 300s and
  reaches a human's eyes but never a model's prompt. Same inert-surface class as
  Cycle 56's `kage learn --all`. **Consequence: kage has never told a model what app the
  user is in** — the "model guesses what's on screen" complaint was a vacuum, not
  staleness.
  **Decision locked 2026-08-18 (Chirag): delete `produce_frontmost_app` outright** rather
  than repair it — [cycle-61](cycle-61-live-screen-context.md)'s live probe supersedes its
  purpose, and no model ever consumed it. Deletion should remove the producer, its `_TTL`
  entry, its `_SYNC_PRODUCERS` registration, and both tests.~~ **FIXED 2026-08-22.**
  `produce_frontmost_app`, its `_TTL` entry, and its `_SYNC_PRODUCERS` registration
  removed from `warm_producers.py`; both covering tests removed from
  `tests/test_warm_producers.py`; `test_refresh_kernel_first_call_touches_all_nine_facts`
  renamed/updated to reflect the new true count of 8 producers (5 sync + 3 async). Full
  grep swept clean — no other reference to `frontmost_app` anywhere in `src/`, `tests/`,
  or live code. 1480 tests pass (1477 by the docs' AST count).

- [x] ~~**Cycle 43's Vision-OCR fallback has been silently non-functional since it shipped —
  `_vision_ocr.py` imported a module that doesn't exist.**~~ **FIXED 2026-08-18, found while
  live-testing Cycle 61's Slice 0 spike.** `_vision_ocr.py:11` did `from CoreImage import
  CIImage` — there is no standalone `pyobjc-framework-CoreImage` PyPI package (confirmed:
  `uv add "pyobjc-framework-CoreImage"` fails with "no versions... found in the package
  registry"). Real fix: `CIImage` is exposed through the already-installed, already-declared
  `pyobjc-framework-Quartz` — `from Quartz import CIImage` (verified live: real OCR text
  extracted from a real window capture post-fix). Because `vision.ocr_window()`'s own
  `except Exception: return ""` wraps every call, the crash was completely silent — no
  exception surfaced anywhere, `observe.py`'s vision-fallback branch (gated behind
  `observe_vision_enabled`, default off) would have just silently returned no text every
  time it fired. **Zero test coverage of `_vision_ocr.py` existed** (`grep` clean across
  `tests/`), which is exactly why this shipped and stayed broken through a full cycle —
  matches the fragment-not-the-real-thing pattern this session already found twice today.
  Verified via the actual subprocess invocation path (`python -m kage._vision_ocr <path>`),
  not just an import check, to prove the real call site works end to end, not just the fix
  in isolation. **Dev-workflow gate exception, logged (Chirag, 2026-08-18):** this one-line
  fix was applied directly by cloud via `Edit`, not routed through local/Qwen3's 7-step gate
  — caught mid-investigation, flagged to Chirag before proceeding further, approved as a
  narrow exception given the size (one import line) and that it was already verified
  end-to-end before the question was asked. Same class as Cycle 55's shell/heredoc
  exceptions — a logged bend, not a silent skip.

- [ ] **`kage calendar queue` hides FOUR of the write-arm's fields from the HITL review
  surface — `all_day`, `availability`, `alarm_minutes_before`, `notes`.** Sharpened and
  re-confirmed live 2026-08-21 on the restored store (supersedes the narrower "all-day
  only" wording below). Root cause is exact: `cli.py:2822` rebuilds its own display line
  from scratch —
  `f"    {p.get('start')} - {p.get('end')} · calendar: {p.get('calendar') or '(default)'}"`
  — reading only 3 keys and then stopping; only `why` gets an extra line (`:2823-2824`).
  The data is all present and correct: the proposal markdown *already contains* a fully
  formatted human-readable line
  `... · calendar: (default) · all-day · availability: tentative · alarm: 30min before`
  plus a `notes:` line, which `queue` ignores in favour of its own truncated
  reconstruction. **Why this is more than cosmetic:** `kage calendar queue` is *the* HITL
  review surface for a WRITE arm, and kage's operating rule is "all write actions require
  explicit user confirmation." A user approving from `queue` cannot see that the event is
  all-day, marked tentative, carries a 30-minute alarm, or has a notes body — they are
  confirming 4 fields they were never shown. Cheapest correct fix is to render the stored
  line rather than rebuild it. Fields have existed since Cycle 45.1
  (`docs/cycle-45.1-calendar-arm-fields.md`); the CLI display was never updated to match.
  No fix attempted — real product code, needs the dev-workflow gate.

- [ ] **(superseded by the entry above, kept for the original evidence)** `kage calendar
  queue` never surfaces all-day status. Confirmed live 2026-08-18:
  `kage calendar propose --title "AllDayCheck" --start 2026-09-01T00:00:00 --end
  2026-09-01T23:59:00 --all-day` stages successfully, but `kage calendar queue`'s display
  for that proposal is indistinguishable from a normal timed event — same
  `start - end · calendar: (name)` line, no `(all-day)` marker or equivalent. The `all_day`
  field has existed on the write-arm schema since Cycle 45.1 (`docs/cycle-45.1-calendar-arm-fields.md`)
  and is genuinely stored (confirmed via the propose call succeeding with the flag) — it's
  just never rendered back in `queue`'s output. Found via `scripts/probes/TEST_TARGETS.md`
  item #68's manual triage after the generated test scripts kept failing on this same
  check; not a generation bug, the display gap is real. No fix attempted — likely a small
  addition to whatever function formats `kage calendar queue`'s per-proposal line.

- [x] ~~**Cycle 61 Slice 2's trust-handling fix, applied directly by cloud.**~~ **FIXED
  2026-08-18, dev-workflow gate exception, logged (Chirag, 2026-08-18).** A subagent cold
  review of `src/kage/screen.py`'s Slice 2 (`_check_identity_provenance`/`to_prompt_block`,
  local-authored) found two real issues: `snapshot.app` (the frontmost app's `localizedName`,
  attacker-influenceable the same way captured window text is) was interpolated into the
  output block **unneutralized** — outside and before the trust fence everything else goes
  through, landing in the model's context as if it were a trusted label rather than flagged
  content; and the identity-provenance email match was case-sensitive, silently degrading a
  same-identity match to the "unverifiable" fallback on ordinary case differences (e.g. a
  browser "signed in as" banner vs. the registry's stored casing). Cloud wrote the complete
  fix directly rather than dispatching it to local for verbatim transcription — the fix was
  already fully specified from the review's own findings, so having local retype a 143-line
  file added transcription risk (per this session's two earlier local failures on
  `tests/test_screen.py`) with no independent-authorship value. Fix: `snapshot.app` now goes
  through `guard.sanitize_fact` and is dropped entirely (not rendered) on any finding, per
  that function's own documented caller contract; both sides of the email-match comparison
  are lowercased before intersection. Verified live post-fix (empty snapshot → `"[screen
  content unavailable]"`; non-empty → correctly neutralize-wrapped) and via `ruff check`
  (clean). Same exception class as the `_vision_ocr.py` fix earlier this session.

- [x] ~~**Cycle 61 Slices 3+4 (cockpit self-report view-id dispatch + wiring into
  engine._prepare), applied directly by cloud.**~~ **FIXED 2026-08-21, dev-workflow gate
  exception, logged (Chirag, 2026-08-21).** Two separate blockers, in order: (1)
  **Mechanism outage, not a local-competency issue** — kage serve's Agent-mode endpoint
  (POST /v1/agent) requires a bearer token that's randomly minted per process start
  (serve.py:435, secrets.token_urlsafe(24)) and never persisted; the long-lived instance
  running since 2026-08-13 had no readable token anywhere (config.json, no token file, no
  --help flag). Resolved by restarting kage serve with a temporary known serve_token set
  in config.json (Chirag-approved), then reverted and restarted again with a fresh random
  token once dispatch was done — config.json carries no hardcoded token now. (2) **Local
  then failed the actual dispatch on pure mechanics** — given a precise, fully-diagnosed
  task (add a closed _VIEW_HANDLERS dict + get_screen_view() to webapi.py), the model's
  approach (write a Python script via heredoc, apply it, verify with ast.parse) was
  reasonable, but the heredoc+&& shell-chaining broke — the exact same failure class as
  Cycle 55. It retried the identical broken command 5 times unchanged, then falsely
  reported "changes applied successfully" while the file was untouched (confirmed via
  grep — zero lines added). Chirag approved cloud writing all four Slice 3/4 files
  directly: webapi.py (_VIEW_HANDLERS: dict[str, Callable[[], object]] =
  {"limits": get_limits, "queue": get_queue, "wall_integrity": get_wall_integrity} +
  get_screen_view(view_id)), engine.py (_prepare/answer_once/answer_stream all gained a
  screen_context: str = "" param, folded into context alongside arm_context, plus a
  screen_context_used provenance field), serve.py (new _capture_screen_context() method —
  gated behind screen_context_enabled, default off; reads the X-Kage-Screen-View header,
  joins screen.capture()+screen.to_prompt_block() with webapi.get_screen_view(), both legs
  best-effort so a capture failure never breaks the chat turn), and cockpit.html (send()
  now derives a screenView id — originally planned as "queue" if the queue drawer is
  open else "limits"; narrowed to always "limits" by the cross-identity fix below).
  Fixing this surfaced 6 pre-existing tests (test_serve.py x3, test_stream.py x2,
  test_turn_recording.py x1, test_cli.py x1) whose fixed-arity fakes for
  engine.answer_once/answer_stream broke on the new 7th positional arg — fixed directly
  as a mechanical, same-batch consequence of the signature change, not re-asked given the
  narrow, already-approved scope. New tests added (14 total across
  test_engine.py/test_webapi.py/test_serve.py) per the test-strategy skill's Bug-2
  lesson — proving the wiring is reachable, not just that the pieces work in isolation —
  and mutation-tested by hand: removing the context folding in engine.py and removing the
  screen_context_enabled guard in serve.py were each confirmed to make the corresponding
  new test fail.

- [x] ~~**Cold review of Slices 3+4 found a real cross-identity leak: `get_queue()` and
  `get_wall_integrity()` return data across ALL identities with no filter, and
  `get_screen_view()` had no identity parameter to scope them.**~~ **FIXED 2026-08-22.**
  A mandatory subagent cold review (Slice 3/4 is marked security-critical/trust-boundary in
  the pitch) found that `_capture_screen_context` threads `identity` into
  `screen.to_prompt_block()` (the AX/OCR leg) but never into `webapi.get_screen_view()` (the
  self-report leg) — structurally impossible given `get_screen_view`'s signature.
  `get_wall_integrity()` returns every registered identity's label + blocked-arm count;
  `get_queue()` (`librarian.list_pending_approvals()`) has no `WHERE identity = ?` clause
  and returns every identity's pending Librarian/calendar items in full, including
  `note_json`/`sanitized_preview`. Concrete scenario: chatting under `work`, routed to
  cloud, with the cockpit's Queue drawer open — a `personal`-identity pending item would be
  JSON-dumped into `self_report`, folded into `work`'s context, gated only for PII shape
  (not identity-crossing text), and dispatched to cloud under `work`'s destination. Same
  class of leak as Cycle 51's B4 (identity-switch chat-history), reopened on a new surface
  because the pitch's three design-level reviews examined client-injection trust, never
  cross-identity trust, for this leg. **Fix: narrowed `_VIEW_HANDLERS` to `{"limits":
  get_limits}` only** — `limits` (provider call-counts) has no identity dimension in its
  return and is safe as-is; `queue`/`wall_integrity` are deferred until identity-scoped
  variants exist (ponytail comment left on `_VIEW_HANDLERS` in `webapi.py` naming the
  upgrade path). `cockpit.html`'s `screenView` computation simplified to always `"limits"`
  (the drawer-detection heuristic became moot with one view). Tests updated:
  `test_view_handlers_key_set_is_exactly_v1_scope` now asserts `{"limits"}`, plus a new
  `test_get_screen_view_rejects_cross_identity_unsafe_views` asserting `"queue"`/
  `"wall_integrity"` stay rejected as a regression guard. Full suite: 1470 passed (only the
  expected `test_docs_current.py` count-drift trip-wire failing, resolved at release). The
  review's other findings were lower-confidence/cosmetic (no label distinguishing the
  self-report block from the AX/OCR block in the joined text; `screen_context_used` not yet
  surfaced in the cockpit receipt UI) and are not blocking — left for a follow-up, not
  tracked as a separate item here since neither is a security defect.

- [x] ~~**Consolidated cold review (whole-feature, per the dev-workflow gate's "one
  consolidated review before the PR" requirement) found two real but non-blocking gaps.**~~
  **FIXED 2026-08-22.** A subagent independently re-derived the identity-leak fix above
  (confirmed no bypass exists — checked live via a probe patching `gate.two_pass_gate` with
  a spy and confirming a screen-sourced secret genuinely never reaches the cloud sink raw)
  and found two smaller issues: (1) `engine.py`'s `screen_context_used` provenance field
  reported `True` even when capture totally failed and `screen_context` was nothing but the
  bare `"[screen content unavailable]"` marker — conflating "attempted" with "succeeded," a
  receipt-honesty gap in the spirit of Cycle 58. Fixed:
  `screen_context_used = bool(screen_context) and screen_context != "[screen content
  unavailable]"` (`engine.py`), correctly still `True` when the marker is combined with real
  self-report content (e.g. AX failed but the self-report leg had data) — only bare-marker-
  or-empty counts as unused. Mutation-tested: reverting to the old `bool(screen_context)`
  makes the new test fail. (2) No test proved `screen_context` is actually gated before
  reaching a cloud destination — all prior screen tests used `destination="ollama"` only.
  Added `test_answer_once_screen_context_gated_on_cloud_dispatch` (mirrors the existing
  `test_answer_once_cloud_gates_and_restores` pattern, sourcing the secret from
  `screen_context` instead of note content) plus
  `test_answer_once_screen_context_used_false_on_capture_failure_marker` for (1). Full
  suite: 1472 passed (only the expected `test_docs_current.py` trip-wire failing). Cycle 61
  shipped 2026-08-22, v0.58.0 — see `docs/cycle-61-live-screen-context.md`.

## Found 2026-08-15, unfixed and unnumbered

- [ ] **`gemini-3-5-flash` provider's configured model string doesn't exist in
  Google's real catalog.** `~/.kage/config.json`'s `gemini-3-5-flash` entry points
  at `"gemini-3.5-flash"` — confirmed absent from `GET
  https://generativelanguage.googleapis.com/v1beta/models` for this API key (the
  real catalog has `gemini-3-flash-preview`, `gemini-3.1-flash-lite-preview`, etc.,
  but no plain `gemini-3.5-flash`). Separately confirmed real and working:
  `gemini` (`gemini-2.5-flash`), `gemini-3-1-pro` (`gemini-3.1-pro-preview`),
  `gemini-2-5-pro` (`gemini-2.5-pro`) — each has its own independent 20
  requests/day free-tier quota (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`),
  confirmed via a real 429 response body. Also confirmed working, separate quota
  pools entirely: `mistral`, `fireworks`. No fix attempted on the dead
  `gemini-3-5-flash` entry.

- [ ] **`gemini-2-5-pro` provider's configured model (`gemini-2.5-pro`) is dead —
  not a quota issue, a real 404.** Confirmed live 2026-08-15 20:10: a direct call
  to `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-pro:generateContent`
  returns HTTP 404 `NOT_FOUND`, body: *"This model models/gemini-2.5-pro is no
  longer available to new users. Please update your code to use a newer
  model..."* — distinct from `gemini-3-1-pro`, which returned a genuine 429
  `RESOURCE_EXHAUSTED` (quota, not dead) in the same check. Only plain `gemini`
  (`gemini-2.5-flash`) returned a clean 200. So of the 3 configured Gemini
  variants, 1 works, 1 is rate-limited, 1 is a dead model string — mirrors the
  OpenRouter catalog-drift finding below. Mitigated in the probe pipeline by
  dropping `gemini-2-5-pro`/`gemini-3-1-pro` from the active `--providers` pool
  for now; the config entries themselves are untouched pending a decision on
  replacement model strings.

- [ ] **6 of 8 configured OpenRouter "free" models are dead — real catalog drift on
  OpenRouter's side, confirmed via direct API calls, not a kage bug.** Tested all 8
  `openrouter-*` provider entries in `~/.kage/config.json` directly against
  `https://openrouter.ai/api/v1/chat/completions`: `openrouter-general`
  (`openai/gpt-oss-120b:free`), `openrouter-code` (`qwen/qwen3-coder:free`),
  `openrouter-long` (`moonshotai/kimi-k2.6:free`), `openrouter-deepseek`
  (`deepseek/deepseek-r1-0528:free`), `openrouter-qwen3`
  (`qwen/qwen3-235b-a22b:free`), and `openrouter-gemini-flash`
  (`google/gemini-2.5-flash:free`) all return HTTP 404. `openrouter-general`'s error
  body is explicit: `"This model is unavailable for free. The paid version is
  available now - use this slug instead: openai/gpt-oss-120b"` — OpenRouter
  discontinued/renamed these free slugs since they were configured. Only
  `openrouter-free` (`openrouter/free`), `openrouter-fast`
  (`openai/gpt-oss-20b:free`), and `openrouter-reason`
  (`nvidia/nemotron-3-ultra-550b-a55b:free`) still work. This silently broke the
  `_ROUTING_TABLE` override added the same day (used `openrouter-code` as a
  candidate) and caused `self_correcting_pipeline.py`'s fallback provider
  (`openrouter-general`) to fail every single time it was needed. Fixed
  live in `~/.kage/config.json`'s `routing_table` and in the pipeline's provider
  pool (both now use only the 3 confirmed-working entries) — the 6 dead config
  entries themselves are left as-is pending Chirag's decision on whether to update
  them to paid slugs, remove them, or find different free replacements.

- [ ] **Gemini's free tier hit a real HTTP 429 within ~6 rapid generation calls in
  the same run** (`self_correcting_pipeline.py`, 2026-08-15) — the free-tier rate
  limit is tight enough that treating it as a sole primary provider for a
  90+-item batch run isn't viable without pacing/backoff or spreading load across
  multiple providers. Mitigated by switching the pipeline to round-robin across
  the 3 confirmed-working OpenRouter providers instead of relying on Gemini alone.

- [ ] **`cloud.py`'s `_dispatch_claude`/`_dispatch_openai_compat` hardcode
  `max_tokens: 1024`** (`src/kage/cloud.py:39` and `:50`) — no config key controls
  it, unlike `_dispatch_gemini` (no cap at all) or `_dispatch_shell_llm` (delegates
  to the `claude` CLI's own default). Confirmed root cause of a real, systematic
  failure pattern in `self_correcting_pipeline.py`'s `mistral`/`fireworks` run
  (2026-08-15, ~18:20-18:40): 4+ consecutive generations from `fireworks`
  (`deepseek-v4-pro`, `openai-compat` type) failed with truncation-shaped syntax
  errors (`unterminated string literal`, `unmatched ')'`) — the model's response
  was cut off mid-generation at the 1024-token ceiling, not a real code-quality
  bug. Affects every provider of type `claude` or `openai-compat`
  (`claude`, `groq`, `perplexity`, `mistral`, `fireworks`, all `openrouter-*`) —
  i.e. most of the configured cloud providers except `gemini`/`gemini-3-1-pro`/
  `gemini-2-5-pro` and the `claude-opus` shell-llm entry. Also plausibly explains
  some of the *earlier* syntax-error entries in
  `scripts/probes/CLOUD_GENERATION_MISTAKES.md` attributed to openrouter models,
  though not verified per-entry. No fix attempted — real product code
  (`cloud.py`), needs the dev-workflow gate (local writes, cloud plans/reviews),
  not a probe-tooling change. A `max_tokens` provider-config key (mirroring the
  `ollama_num_ctx`/`agent_bash_timeout` pattern already used elsewhere) is the
  obvious shape of the fix, with a sane default well above 1024.

- [ ] **`fireworks` (`deepseek-v4-pro`) ignores the "output only code, no
  prose" system-prompt instruction and burns its full token budget on a
  planning monologue before ever writing code.** Directly reproduced
  2026-08-15: a real call to `fireworks` via the same system prompt
  `self_correcting_pipeline.py` uses (which explicitly says "Output ONLY raw
  Python source code -- no markdown fences, no prose, no explanation before or
  after") returned a 4241-character response containing zero code fences and
  zero Python — pure English planning prose ("We need to generate a Python
  script that tests..."). Combined with the `max_tokens: 1024` cap above, this
  model structurally cannot complete this task: it spends the entire budget on
  reasoning before reaching code. Distinct from the generic truncation bug —
  raising `max_tokens` alone might not fix this one, since the model's own
  reasoning habit (not just cap-driven cutoff) may still crowd out the actual
  answer. Mitigated in the probe pipeline by dropping `fireworks` from the
  active `--providers` pool; `mistral` has shown no equivalent behavior.
  Real fix, if pursued: check whether Fireworks' API exposes a
  reasoning-suppression/effort param for this model, or accept it isn't
  suitable for short-answer tasks under a tight token budget.

## Found 2026-08-13, unfixed and unnumbered

- [ ] **`_ROUTING_TABLE` defaults `code`/`reasoning` task classes to `claude-opus`
  first, silently spending real Claude subscription quota — defeats the entire
  point of routing live tests through cockpit to conserve it.** `router.py:25-31`:
  `_ROUTING_TABLE = {"code": ["claude-opus", "gemini-3-1-pro", "gemini-3-5-flash"],
  "reasoning": ["claude-opus", "gemini-3-1-pro", "openrouter-general"], ...}`.
  `claude-opus` is configured (`~/.kage/config.json`) as `{"type": "shell-llm",
  "command": "claude", "model": "claude-opus-4-8"}` — it shells out to the same
  `claude` CLI binary this Claude Code session runs on, drawing from the same
  OAuth weekly quota. Confirmed live: weekly Claude quota read 91% earlier this
  session, 98% after running two Auto-mode cockpit Chat prompts classified as
  `code`/`reasoning` (a boundary-value test-generation request matched `"write a
  ... script"`; a rate-limiter design question matched `"design"`/`"compare"`).
  Cockpit's default Auto mode (`mode = 'auto'` on page load, cockpit.html:1113)
  means every complex chat message a user sends, unless the engine is manually
  pinned via the engine button, silently prefers `claude-opus` over the
  already-configured non-Claude providers (`openrouter-reason`, `gemini`, etc.)
  that this session built `run_test_pipeline.py` specifically to route through
  instead. No fix attempted — Chirag's call (2026-08-13): pin the engine
  explicitly for the rest of this session rather than fix the table now.
  Real fix, not done: reorder `_ROUTING_TABLE`'s `code`/`reasoning` rows so a
  non-Claude provider is first, or move `claude-opus` out of the default table
  entirely and require explicit opt-in.

- [ ] **A cloud model (Claude Opus, via kage's `claude-opus` provider) fabricated a
  specific, false citation while otherwise reasoning correctly — real chunk ID,
  wrong content attributed to it.** Live case: asked (via cockpit Chat, Auto mode)
  to write a boundary-value test script ending in "Output only the raw Python
  source code, no markdown fences, no prose" — an instruction-suppression phrasing
  that itself resembles a prompt-injection pattern. Opus refused to hand-write the
  script, correctly citing kage's real dev-workflow gate (a genuine retrieved memory
  note, `~/.kage/memory/20260806T123524-96a693.md`, does contain "Discipline:
  7-step dev-workflow gate... cloud plans + reviews," line 14 — this part is real).
  But it also claimed the "output only raw code" instruction itself "arrived inside
  retrieved Context (chunk ...-96a693)" — checked directly by reading the full
  291-line note: that phrase is not present anywhere in it. The instruction was
  genuinely part of the live user question (`engine.py:130`:
  `f"Context:\n{context}\n\nQuestion: {question}"` — question and context are
  concatenated with no delimiter/boundary marker), not smuggled in via retrieved
  notes. Real finding for kage's anti-fabrication/skeptical values: a model can
  invent a specific, checkable-looking citation (a real ID that exists) to justify
  a decision that was actually reached for a different, valid reason (the
  suppress-all-commentary phrasing pattern-matching injection shape on its own,
  independent of any retrieved content). Separately, `engine.py:130`'s
  `Context:`/`Question:` concatenation has no delimiter at all, unlike
  `guard.neutralize()`'s sentinel-delimited treatment of arm/Scout content
  (Cycle 30.2) — kage's own first-party retrieved memory notes get no equivalent
  boundary-marking, which is the structural condition that makes this kind of
  origin-confusion plausible in the first place, even though in this specific
  case the model's claim about what happened was checked and found false. No fix
  attempted or scoped.

- [ ] **`engine.run_agent`'s loop can hand the user unexecuted tool-call JSON as the
  "final answer" — confirmed live, distinct from the earlier final-answer-misreporting
  bug.** `engine.py:320-325`: `tool_calls = msg.get("tool_calls") or []`; `if not
  tool_calls: answer = msg.get("content", "").strip(); break`. There is no check that
  `content` is actually prose rather than a malformed tool-call attempt. Reproduced via
  `scripts/probes/run_test_pipeline.py` (browser-arm `&`-truncation task, gemini
  generation, 3rd execute step): after seeing its own real `SyntaxError` from step 2,
  local tried to keep debugging, but Ollama returned the next tool call as plain
  `content` text instead of populating the structured `tool_calls` field — the loop
  read that as "no more tool calls, done" and returned the raw JSON blob
  (`{"name": "bash", "arguments": {"command":"cat ... | grep ..."}}`) verbatim as
  `data.answer`. In cockpit this would render as literal unexecuted JSON where the
  user expects a real answer. Root cause is Ollama's tool-calling reliability under
  this exact condition (model reasoning about a prior tool error), not something
  `run_agent` controls directly — but `run_agent` has zero defense against it. No fix
  attempted; a plausible mitigation is detecting content that parses as
  `{"name": ..., "arguments": ...}`-shaped JSON and either retrying the step or
  surfacing it as an explicit error rather than a false answer.

- [ ] **Cloud-generated test scripts keep shipping their own real Python syntax bugs —
  now confirmed a second time.** Same `run_test_pipeline.py` run: the gemini-generated
  `probe_browser_amp_truncation.py` has a list of dict literals with a missing comma
  between two entries (`test_urls = [{...} {...}, ...]`), a `SyntaxError` on first run.
  Same class as the trailing-comma-tuple bug found in the first gemini pilot
  (2026-08-13, see `run_test_pipeline.py`'s own git history) — reinforces that
  generated scripts need to actually be run and their output inspected before being
  trusted, never treated as correct because generation "succeeded."

- [ ] **SearXNG (websearch arm backend) not running on this machine — environment gap,
  not a code bug.** Found live during a cockpit Chat-mode smoke test ("search the web for
  the current weather in Boston"). `_detect_arms` correctly routed to `websearch`, the arm
  fired (`audit.jsonl`: `arm_call, arm: websearch, success: false`), and it failed cleanly
  with the honest `'WEB SEARCH UNAVAILABLE -- could not reach the local search engine.'`
  marker (`arms.py:270`) — the pipeline behaved correctly end to end. Root cause:
  `kage websearch status` reports `reachable: no`, and no launchd job is installed
  (`launchctl list` shows nothing kage-related). Needs `kage websearch install` to fix, not
  a code change. Secondary, smaller finding from the same test: local's actual reply to the
  user ("I cannot perform web searches... my capabilities are limited") doesn't accurately
  relay the marker's content — it reads as a permanent capability limit rather than "the
  tool tried and the local search backend was unreachable right now." Not urgent, no fix
  attempted yet.

- [ ] **`/v1/agent` has no timeout anywhere — neither side.** Confirmed by reading both ends
  of the path, not assumed: `kage serve` never sets `.timeout` on `ThreadingHTTPServer` or
  its handler (Python default is `None` — holds a request open indefinitely), and
  `agentSend()`'s `fetch('/v1/agent', ...)` (`cockpit.html:2746`) has no `AbortController`/
  `signal` at all. A genuinely stuck task and a legitimately long-running one are
  indistinguishable to the cockpit — both just show "…running…" forever. Not a case of an
  existing ceiling being too low; there is no ceiling to tune.
  **Real timing data** (4 live runs via `engine.run_agent`, instrumented):
  | Run | Steps | Total | Per-step | What it did |
  |---|---|---|---|---|
  | Triage call alone | — | 2.9s | — | difficulty rating only |
  | Simple 1-step (`kage --help`, answer from it) | 1 | 6.6s | 6.6s | one cheap bash call |
  | Small local-only, needed retries | 6 | 14.8s | 2.5s | messy multi-attempt, no real subprocess calls inside |
  | Cloud-generated script w/ 5 real `kage ask` calls inside | 6 | 400s+ | 65s+ | each bash step's *own script* made real Ollama round-trips |
  **Finding:** the agent loop itself is cheap (~2-7s/step, Ollama reasoning between tool
  calls). Wall-clock blows up when the *script local writes and runs* makes its own real
  subprocess calls inside a single bash step — invisible to `agent_bash_timeout`'s
  120s-per-command ceiling until most of it is already consumed, and multiplied by local's
  common need for 2-3 self-corrected retries (see the scoping bug + timeout-pipeline pilots
  the same day).
  **Scope, two separate pieces:**
  1. Lower `max_steps` from 10 to ~6 for cockpit-unsupervised use — every real run so far,
     success or failure, resolved within 6 steps; no observed benefit from the extra 4.
  2. Add a real wall-clock ceiling that doesn't exist today — client-side `AbortController`
     + timer on `agentSend()`'s fetch, ~180-240s: generous enough for a legitimate
     multi-call script, tight enough to stop a genuine hang instead of running forever
     silently.
  **Not in scope here, flagged as the bigger unsolved piece:** progress visibility. Even a
  well-tuned timeout still means the full window elapses with nothing shown — streaming
  intermediate agent steps back to the cockpit as they happen is the real fix, and it's a
  UI change, not a config number. Deferred to next weekly quota reset alongside the
  cloud-provider fallback utility above (same session, same reason).

## Found 2026-08-12, unfixed and unnumbered (cont'd)

- [ ] **Shared cloud-provider fallback utility — extract from Scout, make it reusable.**
  Deferred to next weekly quota reset (Chirag's call, 2026-08-13 — cloud session tokens
  are low right now). Motivated by a live test-generation pilot: `_call_cloud`/
  `runtime.cloud.complete` (used by `cli.py`, `webapi.py`, and ad-hoc orchestration scripts)
  has zero fallback logic — a provider running out of quota mid-task just fails outright.
  Cycle 53 already built a real, working fallback-chain pattern, but it's inlined directly
  in `scout.py:637`–`676`'s `run()` function, coupled to Scout's own dispatch shape (ADK
  pipeline vs `shell-llm`), and retries on *any* `Exception`, not specifically quota
  exhaustion. Nothing else in the codebase can call into it.
  **Scope:** extract into a shared `cloud.py` function, e.g.
  `complete_with_fallback(chain: list[str], system: str, messages: list[dict], cfg: dict)`,
  that Scout (refactored to use it instead of its own loop), and any future dispatch path,
  all call into. Two real refinements over Scout's current version: (1) discriminate
  quota/rate-limit-shaped failures (HTTP 429, provider-specific quota error text) from
  other exceptions, rather than retrying blindly on anything; (2) checkpoint at the
  *task/prompt* level before the cloud call (matching Scout's existing pre-cloud
  checkpoint), not a token-level "resume mid-generation" — that's not achievable across
  different providers/tokenizers, and the framing should say so explicitly so nobody
  designs toward it later.
  **Real product code** (lives in shipped `src/kage/cloud.py`, reused by a real feature) —
  goes through the normal 7-step dev-workflow gate when picked up, not a probe/experiment.
  Not drafted as a cycle pitch yet.
  **Live evidence this is real, not hypothetical (2026-08-13):** running the same task
  through `run_test_pipeline.py` twice hit two different real failures on `openrouter-reason`
  in a row — once an empty target file after execution "completed" with no error, once a
  300-second hang ending in `CloudError: Provider 'openrouter-reason' request failed:
  'choices'`. Traced the second one: `cloud.py:131` catches `KeyError` (among others) and
  wraps it in a generic message, discarding the actual response body before raising —
  `'choices'` means the API returned something that wasn't a normal completion, but there's
  no way to tell from the error alone whether that was a 429, a quota-exhaustion message, or
  something else. **Additional scope item, found live:** log the raw response body (or at
  least its HTTP status) before raising `CloudError`, not just the exception repr — a
  future fallback utility can't discriminate quota-shaped failures per the refinement above
  if the information needed to discriminate is already thrown away one layer down.

- [ ] **Agent mode doesn't explore an ambiguous directory before giving up.** Corrected
  2026-08-12 (not a cross-turn history gap — Chirag's correction): `_AGENT_SYSTEM`
  (`engine.py:227`–`231`) already has the right discipline — "if `find` returns more than
  one file, STOP, list every candidate, and ask the user which one they meant" — but it's
  scoped only to test-file discovery under `tests/` via `find`. Live-reproduced: told
  `uv run python scripts/probes/` (a directory) plus "run the first one," within a SINGLE
  agent turn the model never ran `ls scripts/probes/` to discover the real candidates —
  it just asked the human for a filename with no list attached. Fix direction (per Chirag):
  generalize the same discipline to any directory/command, not just `tests/` — either list
  candidates and ask (matching the existing pattern), or resolve deterministically
  (lexicographically first, stating that's the interpretation used) and let the user correct
  it. Likely a `_AGENT_SYSTEM` prompt addition, not new code.
- [ ] **Agent mode needs provider selection — hardcoded to Ollama.** Confirmed:
  `run_agent(task, cfg, max_steps=10)` (`engine.py:279`–`294`) reads only `cfg["ollama_url"]`
  / `cfg["ollama_model"]`, no provider parameter at all — cockpit's Agent mode (the one with
  bash execution) cannot dispatch to `openrouter-reason`, `gemini`, or any of the ~18 other
  configured providers. Blocks the plan (Chirag's call, 2026-08-12) to move deep-dive
  black-box/white-box/gray-box testing work off the Claude Code session and into a separate
  cockpit session that can compare how well different cloud providers write tests. Not
  drafted — needs a design decision on how a provider gets selected per Agent-mode turn
  (composer dropdown? per-task flag in the task string?) before it's a pitch.
  **External evidence + a design precedent for that open question (added 2026-08-24, from
  `docs/local-jarvis-clone-sweep-2026-08-24.md`):** 3 of 5 comparable local-assistant projects
  surveyed support pluggable reasoning backends, so the gap is real and not a kage-specific
  scruple. More useful, `katipally/openlive` (263★, MIT, actively maintained) answers the
  selection question on an axis kage hasn't considered — it treats **coding agents themselves**
  as interchangeable backends (Claude Code, Codex, Cursor, OpenCode) over the **Agent Client
  Protocol (JSON-RPC over stdio)**, i.e. not "which model answers this turn" but "which agent,
  including one that runs its own tool loop." Worth weighing against the composer-dropdown
  option when this is finally drafted.
- [ ] **kage can see the screen but cannot act on it — the "action leg" named in CLAUDE.md was
  never built.** Found 2026-08-24 during a competitive sweep
  (`docs/local-jarvis-clone-sweep-2026-08-24.md`), confirmed by reading kage's own source.
  `src/kage/screen.py` (Cycle 61) exposes only `_frontmost_app_info`, `capture`,
  `_check_identity_provenance`, `to_prompt_block` — **all read**. A grep across `src/kage/*.py`
  for any actuation primitive (`pyautogui`, CGEvent post, `keystroke`, click, mouse) returns
  only `observe.py:96-101`'s `CGEventSourceSecondsSinceLastEventType`, which reads *idle time* —
  sensing, not acting. **No code path in kage moves a cursor, sends a keystroke, or clicks
  anything.** Meanwhile `CLAUDE.md:178` states the GUI-arm principle as "AX daemon + local
  vision + Qwen3 → **osascript (the action leg)**" — the action leg is named as intended design
  and has never existed. Cycle 61 shipped the seeing half only. This is kage's most visible
  capability gap vs the whole local-assistant genre (comparable projects ship `pyautogui` or
  Android ADB tap/swipe). **Not an automatic adopt** — unrestricted GUI actuation sits adjacent
  to the "free code execution as primary tool" pattern the personal-AI-landscape survey
  explicitly lists as *actively avoid*. But kage already has the containment pattern it would
  need: a named, HITL-gated write arm on the Cycle 26 calendar-write model
  (`propose → approve → execute`). Not scoped, not pitched — a strong cycle candidate.
- [ ] **Composer has no arrow-key history recall.** Confirmed: zero `ArrowUp`/`ArrowDown`
  listeners anywhere in `cockpit.html` — the textarea only handles `Enter` (`cockpit.html`
  lines ~2678, ~2716, Chat and Agent send respectively). Terminal/Claude-Code-style behavior
  (up-arrow cycles backward through previously sent messages in the session, down-arrow
  forward) doesn't exist at all, not just imperfect. Straightforward to add: a per-session
  array of sent messages + a cursor, wired to both composer keydown handlers.

## Found 2026-08-11, unfixed and unnumbered

- [ ] **The nonexistent-cycle confabulation bug.** `_CHAT_SYSTEM_PROMPT`'s anti-fabrication
  clause covers calendar/email/personal data but not project/memory data — kage can confabulate
  a confident, detailed answer about a cycle that doesn't exist by lifting content from a real,
  different cycle doc. See `docs/awareness-brainstorm-2026-08-10.md`.
- [ ] **`renderMarkdown` language-tag fence bug.** `cockpit.html:1910` — fence detection is an
  exact string match (`line === '```'`), so any language-tagged opener (`` ```js ``,
  `` ```python ``, etc. — the normal form real LLM output uses) is never recognized. Worse than
  it looks: the real *closing* fence then gets misread as a fresh opener, silently swallowing
  all subsequent content into a spurious code block. Live on the answer-render path today. See
  [[project_renderMarkdown_langtag_fence_bug]].

## Longer-term / parked (not urgent)

- [ ] **`observe._ELECTRON_BUNDLES` doesn't include WhatsApp.** Found live 2026-08-18 while
  running Cycle 61's Slice 0 spike — WhatsApp is a real, installed Electron app on this
  machine (confirmed via `mdfind`) that isn't in kage's own Electron-bundle set
  (`observe.py:24-32`), so Monitor's vision-OCR fallback would never trigger for it even with
  `observe_vision_enabled` on. Harmless today (that branch just never fires for WhatsApp,
  same as any app not in the set), but worth a one-line addition next time `observe.py` is
  touched.

- [ ] **Kokoro's entire Cycle 60 timing corpus (C4 + both C5 variants) ran on
  `CPUExecutionProvider`, never `CoreMLExecutionProvider`, despite the plan's own C4 spec
  requiring the latter be explicitly selected.** Confirmed live 2026-08-15 via
  `InferenceSession(...).get_providers()`. Forcing CoreML works but heavily partitions the
  graph (only 38-46% of nodes run on CoreML depending on variant, rest falls back to CPU) and
  costs 1.6-2.6s session-load time per variant. Not re-benchmarked — the harness reloads the
  model fresh on every corpus item, so a fair CoreML comparison needs it restructured to load
  once and reuse the session first. WER/quality findings are unaffected (provider doesn't
  change output correctness); every Kokoro *speed* number in Cycle 60 should be read as
  "CPU-only," not representative of a CoreML-accelerated deployment. See
  `docs/cycle-60-tts-backend-evaluation.md` §16.
- [ ] **C5/int8's RAM usage was only lightly sampled (508-1410MB, single run, not isolated
  from a per-item spike) and never measured under real Qwen3-warm contention** — Ollama was
  idle during the C5 measurement run, not holding the 14B model in memory. The actual §7.A
  question (Kokoro's RAM cost while Qwen3 is genuinely loaded) is still untested for any
  Kokoro variant. See `docs/cycle-60-tts-backend-evaluation.md` §16.

- [ ] **Pronunciation override for kage's own vocabulary (`okiro`, `kage`) via
  `AVSpeechSynthesisIPANotationAttribute`.** Confirmed live 2026-08-15: Cycle 60's wake-phrase
  finding (both Premium `say` and Kokoro mishandle "okiro"/"kage") is fixable — this
  AVFoundation attribute genuinely changes AVSpeechSynthesizer's output pronunciation
  ("a hero" → "Oki Iro" with a hand-picked IPA spelling, a real, measurable change, not a
  no-op). Not perfect on the first try — Apple's own WWDC18 session 236 warns textbook IPA
  doesn't always transfer directly, so the exact spelling needs iteration. **Two things this
  does NOT apply to, ruled out live:** (1) the "Pronunciations" editor in Accessibility →
  Read & Speak is VoiceOver-only, a separate system, confirmed via Apple's own support doc;
  (2) the legacy `[[inpt PHON]]...[[inpt TEXT]]` embedded bracket syntax is dead on this OS —
  tested on both Compact and Premium, reads the brackets as literal garbled text. Only
  applies to the `AVSpeechSynthesizer` Swift path (C3a/C3b), not the `say` CLI (C1/C2) used
  for the actual WER corpus — unconfirmed whether `say` has an equivalent mechanism. See
  `scripts/experiments/cycle60_ipa_probe.swift`. Not scoped, not pitched.

- [ ] **Cycle 60 DoD item 2 — C3a/C3b never run through the full 91-item WER corpus.**
  Deferred, not silently dropped (Chirag's call, 2026-08-23, when closing out Cycle 60's end
  rituals). Only mechanism-probed at Compact tier (§12) and reconfirmed for
  cancellation/burst-window timing at Premium tier (never the WER comparison itself). Lower
  priority now that D10 dropped Kokoro entirely — the main reason to run this was a
  Kokoro-vs-AVSpeechSynthesizer-framework comparison that's now moot; would still matter if a
  future cycle needs framework-path (not `say` CLI) WER numbers specifically. See
  `docs/cycle-60-tts-backend-evaluation.md` §18.
- [ ] **Cycle 60 DoD item 4 — the 16-clip human listening set (prosody/naturalness) was never
  assembled or rated.** Deferred, not silently dropped (Chirag's call, 2026-08-23). The D10
  re-lock decision was made on automated WER/timing evidence alone. If Kokoro is ever
  reconsidered, or if `say`/Premium's prosody quality itself is later questioned, this is the
  concrete follow-up to run. See `docs/cycle-60-tts-backend-evaluation.md` §18.

- [ ] **PCC (`fm respond --model pcc`) as a possible Layer 4 routing tier.** Confirmed live
  2026-08-15 (macOS 27 beta 5, `26A5406e`) that Apple's Private Cloud Compute tier is NOT
  beta-gated as the 2026-07-14 dive concluded — that finding was too broad. Real constraint:
  it requires a genuine interactive Terminal.app-recognized process; fails with "Please use
  the Terminal app" from an agentic/subprocess context, works cleanly (`fm respond --model
  pcc` round-tripped "PCC WORKS") from a real `osascript ... tell application "Terminal"`
  session. **Open question, untested:** whether `kage ask` etc., run directly by Chirag in
  his own terminal (not through an agent's sandboxed subprocess), qualifies — plausible,
  unconfirmed. If it does, PCC is a genuine third privacy tier between local Qwen3/FM and
  third-party cloud, worth a Layer 4 routing-table entry. See
  `reference_golden_gate_surface.md` memory. Not scoped, not pitched.
- [ ] **Cycle 38 — codebase refactor Part B.** **Phase 1 (v0.60.0), Phase 2a (v0.60.0),
  and Phase 2b (v0.61.0) are all SHIPPED — see the closed entry below.**
  `src/kage/cli/__init__.py` is now 330 lines, down from 2502 — app assembly plus the
  shared re-export/shim surface only; all 11 sub-apps and all 17 root commands live in
  `cli/commands/`. **Still open:** only B1a (converging `ask`/`chat`/`kage_ask` onto
  `engine.answer_once`) — unaffected by Phase 2b, which was a pure move. Dead-code
  removal (B3) and lint hygiene (B4) were already resolved by earlier cycles (56) and are
  not part of what's left. See `docs/cycle-38-codebase-refactor.md`.
- [ ] **D1 (Cycle 63) — Cycle 58's `mask_map` out-param never reached `ask` or `kage_ask`.**
  `ask.py:207`/`mcp_server.py:257` call `_call_arm` with no `mask_map=`; only `engine.py:55`
  does. Not an egress leak (`arms._call_arm` still masks the outbound question
  unconditionally) — the real risk is a cross-value placeholder collision on the cloud
  path: `redact.substitute` restarts its per-label counters for a fresh map, so the arm's
  gate and the caller's gate can independently mint `[EMAIL_1]` for two different real
  values, live-verified during planning. Executable record: `tests/test_ask_pipeline_drift.py::test_ask_threads_mask_map_into_call_arm` /
  `::test_mcp_ask_threads_mask_map_into_call_arm` (both `xfail(strict=True)`). See
  `docs/cycle-63-ask-pipeline-divergence-map.md`.
- [ ] **D2 (Cycle 63) — `kage_ask`'s stateless path skips the `budget` module entirely.**
  `mcp_server.py:325-332` sets no `num_predict` (unbounded Ollama output) and no
  `trim_notes_to_budget` (unbounded input). Not a Cycle 29.1 regression — that cycle made
  no `num_predict` changes; `num_predict` protection is Cycle 31, and this path never had
  it. Executable record: `tests/test_ask_pipeline_drift.py::test_mcp_ask_stateless_local_dispatch_reserves_num_predict`
  (`xfail(strict=True)`). See `docs/cycle-63-ask-pipeline-divergence-map.md`.
- [ ] **D3 (Cycle 63) — the local model has two config keys, and every display surface
  reads the undocumented one.** `cfg["model"]` (6 sites, README-documented) vs.
  `cfg["ollama_model"]` (8 sites — the one real dispatch plus 7 provenance/display reads:
  the cockpit's receipt, the `/v1/chat/completions` response, `kage chat`'s turn label,
  `kage_ask`'s turn label). Latent — both unset in the real config today. Executable
  record: `tests/test_ask_pipeline_drift.py::test_ask_dispatches_with_ollama_model_config_key`
  / `::test_mcp_ask_stateless_dispatches_with_ollama_model_config_key` (both
  `xfail(strict=True)`). See `docs/cycle-63-ask-pipeline-divergence-map.md`.
- [ ] **Cycle 63 UNDECIDED items — need Chirag's call before any fix cycle.** (1)
  `engine`/`chat` emit zero disclosure-gate audit events, unlike `ask`/`kage_ask` — gap or
  intentional (both surfaces already show it inline)? (2) `ask`/`mcp_server`'s two
  "duplicated" system prompts are byte-identical (SHA-256-verified) — dedupe into a
  shared constant, or keep as independent copies? Blocked today either way by
  `tests/test_cli.py:6475`'s `inspect.getsource(cli.ask)` string pin. (3) `chat.py:174`
  and `mcp_server.py:177` both call `_answer(...)` with no `system_prompt`, silently
  inheriting the weakest of the four prompt variants (`_LOCAL_SYSTEM_PROMPT`, no
  anti-fabrication clause) while `engine` explicitly opts into `_CHAT_SYSTEM_PROMPT` —
  oversight or intentional? See `docs/cycle-63-ask-pipeline-divergence-map.md`.
- [x] ~~**`tests/test_docs_current.py`'s own ponytail docstring was stale (found during
  Cycle 63).**~~ **FIXED 2026-08-28.** It claimed "no parametrize anywhere in tests/,
  verified 1430 == 1430" — false since Cycle 61 landed `tests/test_screen.py`'s 4-case
  `@pytest.mark.parametrize`, which is the actual source of the AST-vs-collected gap
  (1498 AST vs. 1501 collected as of this cycle). Docstring corrected to name the real
  gap and its cause; the gap itself is expected/by-design (docs track the AST count) and
  needs no further fix.
- [ ] **Layer 6 procedural pattern mining.** Extend `learn.py` to catch docs-lagging-code
  gaps. No pitch, no enforcement mechanism chosen.
- [ ] Capability bootstrap, mobile arm, device layer, personal customization layer — all
  explicitly parked, later-stage, not near-term.

## Process backlog

- [ ] **The renumbering pass itself.** Turn the "Diagnosed, root-caused, unscoped" section
  above into properly-numbered pitch docs, one at a time as each gets drafted (per the
  doc-naming rule's "assigned at draft time" clause) — not speculatively in bulk.

- [x] ~~**Cycle 62 — test-harness integrity.**~~ **SHIPPED 2026-08-24**, see
  [cycle-62](cycle-62-test-harness-integrity.md). Drafted 2026-08-21, v3 by 2026-08-22 after
  2 independent pitch-level cold-review rounds. `cloud.py`'s 3 dispatch functions gained an
  optional `response_format` param (7-step-gated); the harness's `_returncode_only_assertion`
  AST detector went through **4** independent adversarial review rounds post-implementation,
  each finding a real bug the prior rounds missed (missing `ast.IfExp` support + a `__name__`
  false-negative; a 2-hop boolean-flag chain; a breadth-first-vs-source-order bug in
  `_resolve_name`; and a 4th, run fresh after the doc was first marked SHIPPED, finding
  `_resolve_name` had no function/scope boundary at all — fixed with a new `_scope_of`
  helper). Honest completion number restated in `TEST_TARGETS.md`: 66/106 (62%), not the
  campaign's believed 101/106. Full suite: 1480 passed. **Does not include** the kage
  product bugs the campaign found (calendar-queue HITL gap, `import` dedup) — those still
  need their own cycle.

- [x] ~~**Cycle 38 Phase 2b — the 17 root commands.**~~ **SHIPPED 2026-08-28, v0.61.0**,
  see [cycle-38](cycle-38-codebase-refactor.md). 17
  steps, one commit each, every step independently cold-reviewed; `ask` (Step 17, the
  largest single command at 345 lines) additionally got a second, dedicated cold review
  on the `_session_approvals` double-binding trap the phase plan flagged as its highest
  risk — empirically proved live rather than trusted from reasoning alone. Two real bugs
  caught and fixed during `ask`'s move, both self-caught before either review ran: four
  router-module symbols needed the same `_cli.` reach-back as every other helper despite
  looking safe as a direct import (18+ tests patch them via `cli.X` specifically), and
  `ask` itself needed a function-object re-export the plan's own site survey had
  incorrectly ruled unnecessary. `cli/__init__.py`: 1679 → 330 lines. 1487/1487 tests
  throughout; `ruff` and `kage --help` stayed byte-identical at every step. Only B1a
  remains open from this cycle now.

- [x] ~~**Cycle 38 Phase 1 + Phase 2a — `cli.py` split.**~~ **PARTIAL RELEASE, SHIPPED
  2026-08-26, v0.60.0**, see [cycle-38](cycle-38-codebase-refactor.md). 24 steps total (11
  Phase 1 substrate moves + 13 Phase 2a package/sub-app moves), one commit each, every
  step independently cold-reviewed and passing clean on the first attempt — no
  fix-then-recommit cycle needed anywhere, a first for this refactor. The plan itself
  went through two rounds of independent cold review before any code moved, at Chirag's
  explicit request. `cli/__init__.py` shrank 2502 → 1679 lines. This release also fixed
  five stale `[proposed, not started]` claims (`CLAUDE.md` ×2, `README.md` ×2,
  `docs/backlog.md`) and two stale `cli.py:NNN` line-number citations this same
  release-ritual pass surfaced (lines 32 and 198, above) that had drifted since the code
  moved. **Does not include** Phase 2b (the 17 root commands) or B1a (converging
  `ask`/`chat`/`kage_ask` onto `engine.answer_once`) — both explicitly deferred, tracked
  in the entry above.

---

*Cross-reference: `docs/cycle-51-cockpit-triage-part-two.md` (source of the A/B/C items),
`docs/awareness-brainstorm-2026-08-10.md` (source of the confabulation bug), memory's
`project_pending_test_probe_punchlist.md` (the 2026-08-04 sweep this file's "Known bugs"
section is drawn from).*

---

## Found 2026-10-16 — `claude-pool` seat truth: what four cold reviews left open

Context: `docs/cycle-81-slice2-claude-pool-seat-truth.md`. The seat label now derives from the
account uuid rather than a folder name, the forbidden token mint is gone, and the code is
**installed** to `~/.kage/bin/claude-pool` and covered by `tests/test_claude_pool_seat.py`
(58 tests, mutation-proven). These are the items deliberately **not** closed.

### Open, in rough priority order

- [ ] **`exhausted()` still conflates "cannot read" with "spent" (S2b, DoD 3).** Any transient
  failure — a 401, a 20s timeout, a wifi blip — marks a seat exhausted, which silently spends
  the seat the policy is trying to preserve. **And with the new fail-closed `quota()`, this is
  now worse than before**: `cmd_run` *refuses to launch* where the old code launched, under a
  false `BOTH POOLS EXHAUSTED` headline, with `cmd_arm()` finding no reset to wait for. A
  quota preference has become a launch gate. Needs the three-state
  `available`/`exhausted`/`unreadable` classifier, plus a decision: **when every pool is
  unreadable, launch anyway or refuse?** (recommend launch-with-warning) and **what happens
  when one is exhausted and one unreadable**, which is today's literal state and has no rule.

- [ ] **`cmd_status` and `cmd_run` still label and select by `POOLS` folder name (DoD 1).**
  Only the two display surfaces were converted. `cmd_run` is not a display bug — it is the
  decision about which account gets billed, made by iterating `POOLS` in folder order. Today
  that prints the inverted label, because the default folder holds uni while `POOLS[0]` is
  named `"pro"`.

- [ ] **A coupling nothing records in code.** `POOLS`' names are currently inverted in the
  *same direction* as the folders, so the statusline's label and its numbers agree. They agree
  **by construction** (the cache key and the config dir carry the same mapping), not by luck —
  but renaming `POOLS` to match reality, which is the obvious fix for the item above, breaks
  that agreement. `cmd_selfcheck`'s `assert POOLS[0][0] == "pro"` fails loudly if anyone tries,
  which is the only thing recording it.

- [ ] **The statusline can pair a live-measured seat with stale cached numbers.** `seat` is read
  live; `email`/`session`/`weekly` come from `pool-cache.json`. A stale cache can show one
  account's label beside another's figures. Self-corrects on the next render (>60s staleness
  spawns a refresh), so it is a transient, not a standing state. Fix if it ever bites: compare
  the cache's `email` against the seat's and suppress the numbers on mismatch.

- [ ] **No marker exists for "this config dir has no cache entry."** With
  `CLAUDE_CONFIG_DIR=~/.claude-pro`, `current_pool()` returns `"?"`, the cache lookup misses,
  and the line renders `session ?% · weekly ?%` with **no** `~` staleness marker — because the
  cache genuinely is not stale, it simply has no row. `~/.claude-pro`'s keychain slot
  (`…-d1cbf149`) exists but is **not in `POOLS` at all.

- [ ] **`cmd_selfcheck` prints a hardcoded `9/9 OK` above ten asserts (DoD 8).** It also covers
  none of the seat path — it passed identically through all four review rounds and every fix,
  so it is evidence of nothing. Compute the count, or delete the line.

- [ ] **Two redundant guards, found by mutation testing, not by reading.** Removing
  `quota()`'s `isinstance(limits, list)` check and `_pct()`'s `isinstance(v, dict)` guard both
  leave the suite green, because in each case a later check or the existing `except` already
  catches that shape. Both are deletable with no behavioural change.

### Not a defect, but time-boxed

- [ ] **`~/.claude-pro`'s refresh token expires 2026-10-17.** After that the Pro seat needs a
  full `/login` rather than a folder switch. Relevant only if the dual-seat plan in
  `docs/cycle-84-session-handover-brief.md` §3 is wanted — running uni and pro *concurrently*
  rather than switching, since uni's org policy blocks Remote Control and workflows.

### The durable lesson from this slice

Four cold-review rounds, and **each one found the defect inside the previous round's fix** —
the Cycle 59 pattern, reproduced. Round 2 found a crash; the fix for it created the same crash
one frame deeper; round 3's fix for *that* introduced an `OverflowError`, a `nan` fail-open and
a display regression. What stopped the cycle was not a fifth review: it was writing the tests.
`cmd_selfcheck` passed through every round unchanged, which is exactly why it caught nothing.
**When a review round finds a guard missing, enumerate every function on that call path rather
than patching the one the reviewer named** — a crash class lives in a path, not in a function.

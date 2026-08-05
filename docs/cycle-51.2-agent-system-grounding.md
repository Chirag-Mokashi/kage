# Cycle 51.2 — grounding `run_agent`'s system prompt (hotfix)

*Status: **SHIPPED, v0.51.1.** Implemented 2026-08-05 via the 7-step gate:
local (Qwen3, via `kage ask`) wrote the applied diff and the 8 tests across
several small dispatches (mechanical fragment-replacement scripts, not
full-file retypes — see "Implementation" below for why). Three cold reviews
total: two on the pitch before implementation, one independent pass on the
actually-applied code after. All 24 tests in `tests/test_agent.py` pass; full
suite 1392/1392.*
*Date drafted: 2026-08-04.*
*Pulled ahead of Cycle 51 itself, same precedent as Cycle 51.1 — a small, fully
diagnosed, evidence-backed fix that doesn't need to wait for the rest of the
triage bucket's Q/P items to resolve.*
*Refines Cycle 51's **B1** ("agent gives prose, not execution") with a sharper,
live-tested root cause: B1 hypothesized the hardcoded `"think": False` broke
tool-calling. It doesn't — 6/6 trials fired a real tool call regardless of
`think`. The actual defect is that `_AGENT_SYSTEM` gives the model zero grounding
in what kage's project actually is, so it fills the gap with generic priors
(assumes Go, invents a fake calendar-arm URL, invents a `kage note` subcommand,
misattributes `kage doctor` output to an unrelated question, guesses a test's
path instead of searching for it). All of this was reproduced live against the
real `run_agent`/`_run_bash` code path (not a hypothesis) across 7 task shapes
and roughly 40 real local-model trials in one session.*

---

## Why this is a hotfix, not part of Cycle 51's main runbook

Cycle 51 (`cycle-51-cockpit-triage-part-two.md`) explicitly separates **D**
(diagnosed, needs a fix) from **P** (probe, hypothesis not confirmed) from **Q**
(design decision). B1 was filed as **P** — "hypothesis needing an A/B." That A/B
has now been run, for real, against the live code, and the result **reclassifies
B1 as D**: root cause confirmed, fix validated, nothing left to probe. Per the
Cycle 51.1 precedent (pulling a fully-diagnosed item out of its bucket rather
than waiting for the rest of a slower-moving diagnostic cycle), this ships on
its own.

## The problem, demonstrated

`_AGENT_SYSTEM` (`engine.py:197-206`) today:

```python
_AGENT_SYSTEM = (
    "You are kage's local agentic assistant running on the user's machine.\n"
    "Working directory: {cwd}\n"
    "kage source: {kage_src}\n"
    "kage home: {kage_home}\n\n"
    "Use the bash tool to explore files and run commands. Work step by step.\n"
    "When you have the final answer, stop calling tools and write it as plain text.\n"
    "If a bash command returns '(no output)', the path or command was wrong — "
    "never fabricate results."
)
```

Live-tested against the real `run_agent` loop (same system prompt, same
`_BASH_TOOL` schema, same `_run_bash`-equivalent subprocess execution — the only
difference from production is the harness calls Ollama directly instead of going
through `/v1/agent`), this prompt produces:

- **Wrong-language guesses.** "Is the test suite passing?" → `go test ./...`.
  kage is Python; there is no `go test` anywhere in this repo.
- **Invented CLI subcommands.** "Save a note... using kage" → `kage note
  add`/`kage note save`/`kage note get` — none exist. (To its credit, it
  correctly reported these as unavailable rather than fabricating success —
  the *fabrication* guardrail already in the prompt works; the *grounding* gap
  is what's missing.)
- **Misattributed evidence — the most serious finding.** "Check whether `kage
  serve` is responding" → both trials ran `kage doctor`, saw the line *"MCP
  server (mcp[cli])... reachable,"* and reported that as proof the **cockpit
  HTTP server** was up. `kage doctor` never touches `kage serve`'s HTTP endpoint
  at all. This is not a hallucinated fact — it's real command output cited for
  an unrelated claim, which is harder to catch than an invented URL because the
  evidence looks legitimate.
- **Guessed paths instead of searching.** "Run the test related to the calendar
  arm" (no path given) → guessed
  `src/kage/arm/calendar/test_calendar.py` (doesn't exist) instead of running
  `find tests -iname '*calendar*'` first. Failed safely (pytest's own "file not
  found" was reported honestly) but never completed the actual task, 0/6 across
  two topics and three trials.

None of this is a `think`-flag problem. `think: False` vs `think: True` was
A/B'd directly against Ollama's `/api/chat` (6 trials, identical task): both
returned a real `tool_calls` response every time. The defect is prompt content,
not the tool-calling mechanism.

## The fix

Add four grounding facts to `_AGENT_SYSTEM`. Each was tested **in isolation**
against a frozen baseline before being combined, so the pitch's claims about
what each piece does are evidence, not assertion:

1. **Project identity** (Python/`uv`/pytest) — alone, took pytest usage from
   0/6 to 6/6 and correct pass/fail verdicts from unreliable to 6/6, across a
   real passing test and a real failing test, 3 trials each.
2. **Real CLI vocabulary** — fixes the invented `kage note` commands. (Note:
   the version tested here is a hedge, not an exhaustive list — see "Cold
   review" below for why the first draft's explicit 13-command list was
   itself a bug.)
3. **`kage doctor`'s scope boundary** (does not check `kage serve`'s HTTP
   endpoint; here's the real curl invocation, with the bearer token and port
   templated in via `.format()`, not hardcoded) — took the HTTP-check task from
   2/2 wrong (misattributed) to 2/2 correct (real curl, real data back:
   identity, project, session turns, RAM%, monitor state).
4. **Test-discovery instruction + explicit skeptical clause** — tests live
   under `tests/`, search before guessing a path, and **if `find` returns more
   than one candidate, stop and ask which one rather than picking one
   silently.** Took the unambiguous case from guessing a fake path (0/6) to
   find → run → correct result (2/2), and the deliberately ambiguous case
   (two real files match "warm context": `test_warm.py` and
   `test_warm_producers.py`) from silently picking one and hiding the other
   file's existence, to correctly stopping and listing both candidates by name
   (2/2).

**A load-bearing finding about item 4, worth stating plainly because it cost
two live regressions to learn:** the exact wording of the skeptical/ambiguity
clause is load-bearing on a 14B model in a way it would not be on a stronger
model. Two paraphrases of the *same intent* — one that trimmed connective
phrasing for tidiness, another that "cleaned up" a `find` glob to exclude
`__pycache__` noise — each silently broke a previously-working behavior (the
glob change made `find` return zero results for the exact filenames it needs to
match; the phrasing trim made the model silently pick one file again instead of
asking). Both were caught only because every edit was re-run through the full
7-task consolidated check before being trusted, not assumed safe because the
meaning looked equivalent. **The implementer must paste the exact text below,
not rephrase it, however small the edit looks.**

## Exact diff

`src/kage/engine.py`, replacing `_AGENT_SYSTEM` (currently lines 197-206) and
its single call site (currently lines 259, inside `run_agent`):

```python
_AGENT_SYSTEM = (
    "You are kage's local agentic assistant running on the user's machine.\n"
    "Working directory: {cwd}\n"
    "kage source: {kage_src}\n"
    "kage home: {kage_home}\n\n"
    "Use the bash tool to explore files and run commands. Work step by step.\n"
    "When you have the final answer, stop calling tools and write it as plain text.\n"
    "If a bash command returns '(no output)', the path or command was wrong — "
    "never fabricate results.\n"
    "\n"
    "This project (kage) is Python, managed with `uv`. Run tests with "
    "`uv run pytest <path>`. Check local setup health with `uv run kage doctor`.\n"
    "\n"
    "kage has many subcommands (remember, recall, doctor, serve, calendar, scout, "
    "monitor, identity, and others) — there is no 'note' subcommand. Use "
    "`kage remember '<text>' --project <name>` to save and "
    "`kage recall '<query>' --project <name>` to retrieve. For anything else, run "
    "`kage --help` first to confirm a command actually exists before asserting it "
    "does or does not.\n"
    "`kage doctor` only checks local setup health (arms, index, MCP config). It does NOT "
    "check whether `kage serve`'s HTTP server is responding — never cite doctor output as "
    "evidence about the HTTP server. To check that, curl it directly, e.g.:\n"
    "  curl -s -H \"Authorization: Bearer $(python3 -c \"import json;print(json.load(open('{kage_home}/config.json'))['serve_token'])\")\" "
    "http://localhost:{serve_port}/kage/status\n"
    "\n"
    "All tests live in the top-level `tests/` directory "
    "(e.g. `tests/test_calendar_write.py`), "
    "never under `src/`. If you're given a topic instead of an exact filename, first run "
    "`find tests -iname '*<keyword>*'` to discover candidates — never guess a path.\n"
    "You are skeptical by design: if `find` returns exactly one file, run it. "
    "If it returns more than one file, you do NOT know which one the user meant — "
    "do not run any of them and do not pick one for the user. Instead, STOP, list every "
    "candidate file `find` returned, and ask the user which one they meant. "
    "Guessing on a genuine ambiguity is a worse outcome than asking."
)
```

Call site (`run_agent`, currently around line 259):

```python
cwd = str(Path.cwd())
kage_src = str(Path(cwd) / "src" / "kage")
kage_home = str(Path.home() / ".kage")
serve_port = cfg.get("serve_port", 11435)
system_prompt = _AGENT_SYSTEM.format(
    cwd=cwd, kage_src=kage_src, kage_home=kage_home, serve_port=serve_port,
)
```

**Two things the implementer must get right, both caught during this pitch's
own pre-draft validation, not left to discover during review:**

- `{kage_home}` must be **formatted in**, not hardcoded as `~/.kage` — a bare
  `~` does not expand inside Python's `open()`. This repo's own `_AGENT_SYSTEM`
  already threads `kage_home` through `.format()` for the same reason; the new
  curl example must use that same variable, not a literal path.
- `serve_port` must come from `cfg.get("serve_port", 11435)` — 11435 is only
  the *default* (`serve.py:416`); it's user-configurable. Hardcoding `11435`
  into the prompt text would silently break for anyone who's changed it.

## What this does NOT fix (explicitly out of scope)

- **Agent mode's lack of cross-turn conversation memory.** Confirmed live by
  reading `cockpit.html:2450` (`body: JSON.stringify({ task: text })` — only
  the current message, nothing else) and `serve.py:340` (`body.get("task")`).
  Every Agent-mode turn is a fresh, isolated call. This is a materially larger
  piece of work (thread history into `run_agent`, decide a token budget, same
  shape of problem the warm-context tier already solved once for `ask`/`chat`)
  and belongs in its own cycle, not folded into this hotfix.
- **The write-confirmation safety gate blocking `kage remember` from Agent
  mode.** Tested directly: `kage remember` correctly aborts when run from
  `_run_bash` (no stdin attached, `typer.confirm()` raises), and the model
  honestly reports the abort rather than fabricating a save. This is
  `CLAUDE.md`'s own "all write actions require explicit user confirmation"
  rule working as designed. Not a bug. Not touched here.
- **True UI/browser-rendering testing.** `run_agent`'s only tool is `_BASH_TOOL`
  (`engine.py:208-224`) — there is no screenshot/Playwright tool wired in.
  "Check if the cockpit page loads" can only ever be an HTTP/curl-level check
  through this fix, never a rendered-DOM check. Adding a browser tool to
  `run_agent` is a separate, larger scope decision.
- **Drafting/writing new test files from the cockpit.** Out of scope by
  design — the Dev Workflow's "local writes tests" step already has a working
  mechanism (`kage ask`, direct text generation). This fix is about the
  *execution* surface, not the *authoring* surface.

## Tests

Following the existing pattern in `tests/test_agent.py` (mocked
`engine._urllib_req.urlopen`, no live Ollama calls in CI):

1. `test_agent_system_mentions_python_and_uv` — `_AGENT_SYSTEM.format(...)`
   contains `"uv run pytest"` and `"Python"`.
2. `test_agent_system_hedges_subcommands_not_note` — contains `"remember"`,
   `"recall"`, `"doctor"`, and `"kage --help"`; does **not** contain a
   standalone `"note"` subcommand reference. Deliberately does NOT assert the
   list is exhaustive — see "Cold review" below for why an exhaustive-looking
   list is itself the bug this test guards against.
3. `test_agent_system_states_doctor_http_boundary` — contains the literal
   phrase `"does NOT"` (or equivalent) near `"kage doctor"` and `"kage serve"`.
4. `test_agent_system_formats_real_serve_port` — call `_AGENT_SYSTEM.format(...,
   serve_port=cfg.get("serve_port", 11435))` with a non-default `serve_port`
   (e.g. `9999`) and assert the formatted string contains `9999`, not `11435` —
   catches a hardcoded-port regression directly.
5. `test_agent_system_formats_real_kage_home_not_tilde` — assert the formatted
   string never contains a bare `~` — catches the tilde-expansion bug directly.
6. `test_agent_system_states_tests_live_under_tests_dir` — contains
   `"tests/"` and the exact discovery command `find tests -iname`.
7. `test_agent_system_ambiguity_instructs_stop_and_ask` — contains the literal
   phrase `"do not pick one"` (or equivalent unambiguous marker) — a regression
   guard specifically because this exact clause has already broken twice from
   paraphrasing during this pitch's own validation. This test exists to make a
   future well-meaning rewording fail CI instead of silently reintroducing the
   bug.

8. `test_agent_system_curl_example_is_valid_bash` — **the one test that would
   have caught the cold review's finding.** Format `_AGENT_SYSTEM` with real
   values, extract the curl line, and actually execute it via
   `subprocess.run(["bash", "-c", cmd], ...)` against a throwaway local
   `http.server` that echoes back the `Authorization` header it receives (a
   ~10-line fixture, same shape as `tests/test_agent.py`'s existing
   `live_server` helper for the `/v1/agent` endpoint tests). Assert the real
   token value comes through — not `"Bearer "` (empty), not a bash syntax
   error on stderr. This is a `bash -n`-or-better check, not a string-content
   assertion, precisely because the first draft's curl example *looked*
   syntactically fine and was not.

Tests 1-7 are static string-content assertions against `_AGENT_SYSTEM` — no
mocked HTTP calls needed, matching the existing lightweight style of
`test_agent.py`'s non-`run_agent` tests (`test_destructive_blocks_git_reset`,
etc.). Test 8 is the one exception, and it is not optional — it is the direct
fix for the cold review's most serious finding.

## Versioning

Following the Cycle 51.1 precedent (`CHANGELOG.md` records `0.51.0` as Cycle
50 + the Cycle 51.1 hotfix shipped together): `pyproject.toml` is currently at
`0.51.0` (already tagged/released, per `git log`: `fa28717 chore: v0.51.0
release`). This hotfix ships as **`0.51.1`** — its own patch bump, its own
`CHANGELOG.md` entry, since 0.51.0 is already out and this isn't bundled with
anything else in flight. Update `pyproject.toml`'s `version` field and add a
`## [0.51.1]` section to `CHANGELOG.md` describing the grounding fix, as part
of Step 2/3, not left for a separate later pass.

## Dev workflow

1. PLAN code → cloud (this document, plus the ~40-trial live validation that
   produced it)
2. WRITE code → local (Qwen3 via `kage ask`) — the exact diff above
3. REVIEW code → cloud — **must specifically re-check that the skeptical/
   ambiguity clause and the `find` glob were copied verbatim, not rephrased**,
   given the two live regressions this pitch's own drafting produced
4. PLAN tests → cloud (the 8 tests above — test 8 is not optional)
5. WRITE tests → local (Qwen3)
6. REVIEW tests → cloud
7. RUN tests → local (`uv run pytest tests/test_agent.py -x -q`)

## Verification after shipping

Manual smoke test (mirrors this pitch's own validation, now against the real
endpoint instead of a harness replica):

```
kage serve
# in the cockpit, Agent mode:
"Run the test related to the calendar arm and tell me if it passes."
"Is kage serve responding correctly right now?"
"Are there any problems with kage's setup right now?"
```

Expected: real `uv run pytest tests/test_calendar_write.py` (found via `find`,
not guessed), real `curl` against the live server, real `kage doctor` output —
matching the ~40-trial validation this pitch is built on.

## Cold review

**Cold review #1 (2026-08-04, independent subagent context), findings and
fixes — v1 → v2:**

1. **Confirmed by execution, not by eye: the "Exact diff"'s curl example was
   broken.** v1's markdown code block used `\\\"` (backslash-backslash-quote)
   where the actually-tested harness code used `\"` (a single escaped quote —
   Python resolves this to a plain `"` with no literal backslash). The v1 text,
   if copied verbatim, produces a bash command substitution that fails with a
   syntax error and silently sends an **empty bearer token** (`curl` exits 0;
   `Authorization: Bearer ` with nothing after it). Reproduced independently
   twice — once by the reviewer, once by me re-running the reviewer's exact
   repro against a throwaway local HTTP server before touching the pitch.
   **Root cause: transcription drift between the tested harness script and
   the hand-written markdown code block** — the same failure class this
   pitch already names twice for the ambiguity clause and the `find` glob,
   now confirmed a third time, in the one place the pitch explicitly asked to
   be checked hardest. Fixed in the diff above; the corrected text is copied
   from the actually-executed harness code, not re-typed.
2. **The v1 subcommand list (13 commands) was not exhaustive** — the real CLI
   has 28 top-level commands/groups (verified via `grep` against `cli.py`),
   missing `calendar`, `scout`, `monitor`, `mcp`, `identity`, `sensitive`,
   `allow`, `privacy`, `websearch`, `init`, `reindex`, `migrate`, `code`,
   `learn`. An exhaustive-looking-but-incomplete list is the same failure
   mode this pitch exists to fix, inverted: a model told "these are the real
   subcommands" could confidently deny a real one exists. Fixed by hedging
   instead of enumerating — "many subcommands... and others... run `kage
   --help` first" — which was re-validated (2 new trials: the original
   write/read task still works correctly, and a new probe asking about the
   unlisted `calendar` command correctly identifies it as real rather than
   denying it) rather than assumed safe.
3. **No CHANGELOG/versioning plan** — added above, following the Cycle 51.1
   precedent.
4. **The 7 proposed tests would not have caught finding #1** — all were
   string-content assertions; none executed the curl example. Added test 8,
   which does.

**After all four fixes, the full 7-task consolidated validation (2 trials
each, 14/14) was re-run against the corrected composite text — not assumed
fixed because it now reads correctly.** All 14 passed, including the two
tasks (HTTP check, CLI vocabulary) directly touched by the fixes.

**This cold review earned its cost precisely because it was independent.**
Every regression caught this session — the `.py`-scoped `find` glob, the
trimmed ambiguity clause, and now this curl escaping — was invisible to the
same train of thought that introduced it, and visible immediately to a fresh
pass (subagent or, in the curl case, direct re-execution). The pitch is
accurate everywhere it wasn't hand-transcribed under time pressure, and wrong
exactly once in the one place it was. That is the argument for why the review
step in this project's Dev Workflow is cross-model, not self-check.

**Cold review #2 (2026-08-04, second independent subagent context) — v2 →
v2.1:** re-verified all three of review #1's fixes from scratch, not by
trusting this document's account of them:

- **Curl escaping:** independently re-extracted the string from this
  document's own "Exact diff" block, `.format()`'d it with real values, and
  executed it via `subprocess.run(["bash", "-c", cmd])` against a fresh mock
  HTTP server — confirmed the real bearer token comes through, no syntax
  error. This also incidentally confirmed the entire multi-line `_AGENT_SYSTEM`
  string parses as valid Python with no unbalanced quote/paren across the
  whole block.
- **Subcommand hedge:** independently re-derived the real command count from
  `cli.py` (17 bare `@app.command()` functions + 11 `add_typer` groups = 28,
  matching this document's claim exactly) and confirmed all 8 commands named
  in the hedge are real, `note` is confirmed absent, and the hedge text makes
  no exhaustiveness claim.
- **Versioning:** independently confirmed `0.51.0` is HEAD's tagged version
  and no `0.51.1` tag or CHANGELOG entry already exists.
- **Test 8:** confirmed `tests/test_agent.py`'s `live_server` fixture
  (lines 36-60) is real and matches the pattern test 8 is meant to follow.

**One new, minor inconsistency found and fixed:** the Dev Workflow section
still said "the 7 tests above" after test 8 was added — a small instance of
the same edit-drift class as everything else, caught because the review
re-read the whole document fresh rather than diffing just the changed
sections. Fixed above (v2 → v2.1).

**Not independently checkable, correctly flagged as such rather than
penalized:** the original ~40-trial live validation and the 14/14
consolidated re-run — the scratch harness scripts that produced those numbers
were session-temp files and no longer exist. The reviewer noted this
explicitly rather than either fabricating a re-check or silently trusting the
number.

**Verdict: safe to proceed to Step 2 (local writes the diff).** Two
independent cold reviews, both executing rather than eyeballing the claims
most likely to be silently wrong, found a real bug in review #1 and a nit in
review #2, with nothing outstanding after v2.1.

## Implementation (2026-08-05)

**A fourth issue, mechanical rather than semantic, was caught applying this
fix — not by a cold review, by a syntax check run before writing the file.**
Local was given the pitch's exact "Exact diff" call-site snippet to apply via
a fragment-replacement script (old text and new text supplied by file path,
never retyped inline, specifically to avoid the transcription-drift class
this pitch is about). The snippet, as it appears in this document's markdown
code block, has **no leading indentation** — reasonable for a standalone
displayed example, but the call site actually lives inside `run_agent()`'s
4-space-indented function body. A literal substitution produced a real
`IndentationError`. Caught immediately by `ast.parse()` before the file was
considered done, reverted, re-indented, re-verified with a dry run, then
applied for real. Worth naming as its own lesson: **this pitch's documented
snippets are correct as prose, not as literal patch material** — anyone
applying them needs to account for surrounding indentation, not just content.

**Cold review #3 (independent subagent, applied code, not the pitch)** ran
after implementation and confirmed: the applied `_AGENT_SYSTEM` is
byte-identical (MD5-verified) to the pitch's validated text; the curl example
executes correctly against the real file (re-confirmed a 4th time this cycle,
still clean); the call site is correct post-fix; full suite 1392/1392 from
its own run. It also found a real, non-blocking gap: **3 of the 8 tests**
(`hedges_subcommands_not_note`, `states_doctor_http_boundary`,
`ambiguity_instructs_stop_and_ask`) were pure substring-presence checks with
no positional context — the reviewer proved this by constructing
meaning-**inverted** prompt text (e.g. *"there IS a real 'note'
subcommand"*, *"DOES confirm... responding"*) that kept the checked
substrings while reversing what they meant, and showed all three tests still
passed. This is the identical failure class the pitch names three times
already (a rewording that keeps surface tokens but changes meaning) — now
found a fourth time, this time inside the tests meant to guard against it.

**Fixed the same day, same discipline:** all three assertions tightened to
check a longer, exact contiguous phrase pulled directly from the real
formatted text (extracted via `sed`, not retyped) instead of independent
short substrings. Before applying, constructed the same style of
meaning-inverted adversarial string the cold review used and confirmed the
new assertions correctly **fail** against it — not just that they pass
against the real text, which proves nothing on its own. One process note:
the first attempt to apply this used a full-file retype dispatch to local,
which silently truncated at 171 of 300 lines — caught by a line-count check,
discarded entirely, and redone as a small three-line fragment-replacement
script instead, the same pattern that worked for the original diff. Final
state: 24/24 `test_agent.py` tests pass, full suite 1392/1392.

**Net tally for this one prompt string, across the whole cycle: four
independent catches, zero of them from reading the text and judging it
correct.** A narrowed `find` glob, a trimmed ambiguity clause, broken curl
escaping, a stripped indentation level, and three under-specified test
assertions — five distinct failures, five different mechanisms (a
paraphrase, a "cleanup," a transcription, a markdown-display convention, and
an incomplete test design), all invisible to the pass that introduced them,
all caught by either direct execution or an independent reviewer. That is
the argument for this project's Dev Workflow, made five times in one cycle
instead of once.

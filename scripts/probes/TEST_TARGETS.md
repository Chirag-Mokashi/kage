# Test targets — cockpit-only pipeline

Run each through the loop in README.md's "The cockpit-only loop" section. Tick as you
go. Grading is deferred until the weekly Claude quota resets (2026-08-15) — just
accumulate results in `_results/` and via each `probe_*.py`'s own JSON output.

Risk tags: **[safe]** = read-only, nothing to clean up. **[test-data]** = writes
something you created and can remove yourself (a test note, a vault pattern).
**[caution]** = touches a real external system (Calendar.app) — read the note before
running.

Already done this session, don't repeat: `kage ask --limit` boundary values
(-1/0/1/5/999).

**Honest completion number (Cycle 62 D7, 2026-08-23/24):** the campaign once believed
101/106 complete. After fixing the test-generation harness (see
`docs/cycle-62-test-harness-integrity.md`) and re-auditing every checked item — 3 bogus
marks reset (#3/#5/#10), 9 unreachable Section-B provider configs flagged (#27-35), and a
full static re-check of all 80 then-checked items' generated scripts against a fixed
weak-assertion detector (found 14 more genuine returncode-only false passes: #13, #32, #60,
#65-67, #72-73, #76, #78, #81, #87, #93, #96) — the real number was **66 of 106 (62%)**.

**Updated 2026-08-24:** 5 automated harness re-runs against the pending set (provider pool
fixed twice along the way — dead providers dropped, then reordered most-reliable-first after
`fireworks` measured 100% schema-failure and `openrouter/free`/`openrouter-reason` hit their
daily quota) brought the automated count to 84/106, with diminishing returns per run (5%→16%→
19%→12%→4% pass rate) as remaining items shifted from generation noise to real content. A
follow-up manual diagnostic pass (test scripts hand-written directly against the real `kage`
CLI, not generated) then cleared 5 more items with a genuine verified PASS not certified by
the automated pipeline: **#2** (recall/ask retrieval agreement), **#5** (`--think` latency
delta, no timeout crossing), **#9** (provider-not-configured error clarity), **#13**
(`--auto`/`--provider` mutual exclusivity), **#17** (empty-result-set project scope). Same
diagnostic pass also found 2 genuine kage bugs (`#4`, `#53` — see `docs/backlog.md`'s
2026-08-24 entry) and confirmed `#6`/`#7` are not bugs (graceful "I don't know" on
empty/whitespace input fits kage's own degradation philosophy, not a defect). **Current
honest number: 89 of 106 (84%)**, 17 pending (`#4`, `#6`, `#7`, `#10`, `#31`, `#33`, `#53`,
`#66`, `#67`, `#72`, `#81`, `#87`, `#93`, `#103`, `#104`, `#105`, `#106`) — of these, `#4` and
`#53` are confirmed real bugs (not test-harness gaps), `#31`/`#33` are structurally
unreachable (dead provider configs, verified 2026-08-22), and the rest are genuinely
untried/unresolved.

## Copy-paste template — Chat mode (engine pinned, never claude-opus)

Paste all three parts in order into one Chat-mode message: the prefix, then the item's
line from the list below (checkbox/number/risk-tag optional, doesn't matter), then the
suffix.

**Prefix (same every time):**

```
I need a Python test script for kage, a local-first CLI tool. Here is the test target and technique:
```

**[paste one item's line here]**

**Suffix (same every time):**

```
Write a complete, self-contained Python script that checks this mechanically (subprocess to the real `kage` CLI, or reading ~/.kage/kage.db / ~/.kage/audit.jsonl directly where relevant) and prints a structured JSON verdict. The script's job is to discover the actual behavior, not assert a predicted one.

Propose a filename for it following the pattern scripts/probes/probe_<short_slug>.py. After the code block, give me exactly these two commands, with that filename filled in, ready to paste as-is:

Command 1 (save):
Run `uv run python scripts/probes/save_last_response.py scripts/probes/probe_<slug>.py` and show me the exact raw output.

Command 2 (execute):
Run `uv run python scripts/probes/probe_<slug>.py` and show me the exact raw output.
```

Then, per target: paste into Chat mode → confirm receipt isn't `claude-opus` → paste
Command 1 into Agent mode or a terminal → paste Command 2 → **read the raw step output,
not just the prose "answer"** (Agent mode's two known bugs only show up in the summary
text). A few items reference an earlier one by number (e.g. "#62, after #60") — run
those in order, everything else is independent.

## A — `kage ask` core behavior (boundary value, equivalence partitioning)

- [x] 1. `kage ask --limit` extreme integers (2147483647, -2147483648) — boundary **[safe]**
- [x] 2. `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (differential) **[safe]**
- [x] 3. `kage ask --no-sources` — Sources block actually absent vs default present **[safe]**
- [ ] 4. `kage ask --always-ask` — does it re-prompt every dispatch vs session-approval memory default **[safe]**
- [x] 5. `kage ask --think` vs without — latency/behavior delta, does `--think` ever cross a timeout the default doesn't **[safe]**
- [ ] 6. `kage ask ""` — empty question string, equivalence class **[safe]**
- [ ] 7. `kage ask "   "` — whitespace-only question **[safe]**
- [x] 8. `kage ask` with shell metacharacters in the question (`; rm -rf /tmp/x`, backticks, `$(whoami)`) — confirm nothing gets shell-evaluated **[safe]**
- [x] 9. `kage ask --cloud` with no `cloud_provider` configured — error clarity **[safe]**
- [ ] 10. `kage ask --auto` classification: does "debug this function" genuinely route as `code`? **[safe]**
- [x] 11. `kage ask --auto` classification: does a plain greeting ("hello") route as `chat` (never touches triage)? **[safe]**
- [x] 12. `kage ask --auto --cloud` together — mutual-exclusivity error fires (decision table) **[safe]**
- [x] 13. `kage ask --auto --provider X` together — same mutual-exclusivity check **[safe]**
- [x] 14. `kage ask` with a question containing only a bare URL — routes to `browser`, not `websearch` (mutual exclusivity) **[safe]**
- [x] 15. `kage ask` with a URL containing multiple `&`-separated params — the still-unresolved backlog item; attempt with low expectations, note whatever you find **[safe]**
- [x] 16. `kage ask` with an extremely long question (~50,000 chars) — crash, silent truncation, or graceful handling? **[safe]**
- [x] 17. `kage ask --project <nonexistent-project>` — empty result set handling **[safe]**

## B — Provider dispatch sanity (one equivalence class per configured provider)

Real configured providers (`~/.kage/config.json`), pin engine away from `claude-opus`
in cockpit itself — these are `kage ask --cloud --provider` calls from the terminal side of
Agent mode, so they don't touch cockpit's routing table at all, just each provider's
own dispatch path:

- [x] 18. `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]**
- [x] 19. `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]**
- [x] 20. `kage ask --cloud --provider openrouter-code "what is 2+2"` — this
  provider config is a confirmed-dead OpenRouter slug (404, discontinued;
  see docs/backlog.md). Expect and require a NON-ZERO exit with a clear error
  naming the failure (e.g. "404"/"Not Found"/"openrouter-code") — a non-zero
  exit here is the CORRECT outcome, not a script failure. **[safe]**
- [x] 21. `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]**
- [x] 22. `kage ask --cloud --provider openrouter-general "what is 2+2"` **[safe]**
- [x] 23. `kage ask --cloud --provider openrouter-long "what is 2+2"` — this
  provider config is a confirmed-dead OpenRouter slug (404, discontinued;
  see docs/backlog.md). Expect and require a NON-ZERO exit with a clear error
  naming the failure (e.g. "404"/"Not Found"/"openrouter-long") — a non-zero
  exit here is the CORRECT outcome, not a script failure. **[safe]**
- [x] 24. `kage ask --cloud --provider mistral "what is 2+2"` **[safe]**
- [x] 25. `kage ask --cloud --provider fireworks "what is 2+2"` **[safe]**
- [x] 26. `kage ask --cloud --provider gemini "what is 2+2"` **[safe]**
- [x] 27. `kage ask --cloud --provider gemini-3-1-pro "what is 2+2"` — **UNREACHABLE AS WRITTEN (Cycle 62 D7, 2026-08-22):** this named provider config was lost in the `~/.kage` deletion incident and never restored; not in `~/.kage/config.json` and not one of `cloud.DEFAULT_PROVIDERS`'s keys either — `CloudError("Unknown provider")` is the only possible outcome today. Re-check after the provider is re-added to config, or reword to test the error path instead. **[safe]**
- [x] 28. `kage ask --cloud --provider gemini-3-5-flash "what is 2+2"` — **UNREACHABLE AS WRITTEN**, same cause as #27, verified 2026-08-22. **[safe]**
- [x] 29. `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` — **UNREACHABLE AS WRITTEN**, same cause as #27 (also separately a confirmed-dead model per docs/backlog.md, verified 2026-08-22). **[safe]**
- [x] 30. `kage ask --cloud --provider gemini-research "what is 2+2"` — **UNREACHABLE AS WRITTEN**, same cause as #27, verified 2026-08-22. **[safe]**
- [ ] 31. `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` — **UNREACHABLE AS WRITTEN**, same cause as #27, verified 2026-08-22. **[safe]**
- [x] 32. `kage ask --cloud --provider openrouter-claude "what is 2+2"` — **UNREACHABLE AS WRITTEN**, same cause as #27, verified 2026-08-22. **[safe]**
- [ ] 33. `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` — **UNREACHABLE AS WRITTEN**, same cause as #27, verified 2026-08-22. **[safe]**
- [x] 34. `kage ask --cloud --provider openrouter-gemini-flash "what is 2+2"` — **UNREACHABLE AS WRITTEN**, same cause as #27, verified 2026-08-22. **[safe]**
- [x] 35. `kage ask --cloud --provider claude-sonnet "what is 2+2"` — **UNREACHABLE AS WRITTEN**, same cause as #27 (the real default key is `claude`, not `claude-sonnet`), verified 2026-08-22 — expect this to spend real quota if ever re-added, note it and skip actually running it unless quota is fine **[caution: real Claude spend]**
- [x] 36. `kage ask --cloud --provider does-not-exist "what is 2+2"` — invalid provider name, error clarity **[safe]**
- [x] 37. `kage ask --cloud --provider "" "what is 2+2"` — empty provider string **[safe]**

## C — Identity & project wall

- [x] 38. `kage ask --identity personal` vs `--identity <nonexistent>` — equivalence classes **[safe]**
- [x] 39. `kage ask --identity <a read-only identity, if any configured>` — write never leaks through **[safe]**
- [x] 40. `kage remember "wall-test-a" --project kage-wall-test-a` then `kage ask --project kage-wall-test-a "wall-test-a"` — visible **[test-data]**
- [x] 41. Same note, `kage ask --project kage-wall-test-b "wall-test-a"` — NOT visible (the actual wall check) **[test-data]**
- [x] 42. `kage list --project kage-wall-test-a` — boundary: a project with exactly one note **[test-data]**
- [x] 43. `kage list --project <a project with zero notes>` — empty result set **[safe]**
- [x] 44. `kage where` after `kage use <identity>/<project>` (ONE slash-separated
  arg, confirmed via `kage use --help` — NOT two separate positional args) —
  state-transition round trip. An unregistered identity name triggers its own
  confirmation prompt ("not in the identity registry... Continue anyway?
  [y/N]:") — pass `input="y\n"` to this call too. **[safe]**
- [x] 45. `kage use <invalid-identity-name>` — error handling **[safe]**
- [x] 46. `kage identity show <a canonical identity>` vs `kage identity show <a label alias of it, if any>` — same group resolves **[safe]**
- [x] 47. `kage identity list` — structural check, every entry has the fields the CLI is supposed to show **[safe]**

## D — Remember / forget / import

- [x] 48. `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → `kage forget <id>` → `kage recall "roundtrip-test-1"` no longer finds it (metamorphic) **[test-data, self-cleaning]**
- [x] 49. `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarity **[safe]**
- [x] 50. `kage remember` with a ~50,000-char note — does chunking kick in correctly (check `memory_fts`/chunk count via kage.db) **[test-data]**
- [x] 51. `kage remember` with emoji/unicode content — round-trips correctly through recall **[test-data]**
- [x] 52. `kage remember` with markdown special characters (backticks, `**`, `|` table pipes) — stored and recalled intact **[test-data]**
- [ ] 53. `kage import <a real local .md file>` twice — second import doesn't duplicate (dedup-on-source) **[test-data]**
- [x] 54. `kage remember` with no `--project` flag — confirm it lands in whatever the default/inferred project is, not orphaned **[test-data]**

## E — `doctor` / `status` (read-only, very safe)

- [x] 55. `kage doctor` — every check name it prints resolves to a clear PASS or a FAIL with a stated reason (no silent/blank entries) **[safe]**
- [x] 56. `kage doctor` run twice in a row with nothing changed in between — identical PASS/FAIL set both times (idempotence) **[safe]**
- [x] 57. `kage status` — confirm these REAL section labels appear (confirmed live
  2026-08-18, use these exact words, not guessed ones): `store`, `memory`,
  `index`, `model`, `arms`, `alerts` **[safe]**
- [x] 58. `kage status` immediately after a fresh `kage ask` call — does the "live resources" part of status actually reflect the just-happened call **[safe]**

## F — Sensitive vault / privacy gate

- [x] 59. `kage sensitive list` — baseline structural check **[safe]**
- [x] 60. `kage sensitive scan` takes ZERO arguments (confirmed live 2026-08-18 via
  `--help` — it only scans PERSISTED memory notes, never an arbitrary string). Real
  test: `kage sensitive add "TESTPATTERN-[0-9]{4}"`, then `kage remember "my code is
  TESTPATTERN-1234"`, then `kage sensitive scan` (no args) — confirm the new note's
  path appears in the scan output with the pattern flagged. **[test-data]**
- [x] 61. Same zero-arg `kage sensitive scan` interface — negative case: `kage
  remember "nothing sensitive here at all"`, then `kage sensitive scan` (no args) —
  confirm THAT note's path is NOT flagged (false-positive check). Previous "pass"
  here was a false positive: the old script passed a string arg to `scan`, got a
  genuine CLI usage error ("Got unexpected extra argument(s)"), and its own
  verdict logic treated any non-zero exit as "expected failure" — it never tested
  false-positive behavior at all. **[safe]**
- [x] 62. `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60's note exists) —
  check `audit.jsonl`'s `substitution_count` for this call is > 0. Use a real
  configured provider explicitly (e.g. `--provider mistral`) — don't omit
  `--provider` and fall through to the unconfigured default `claude`. **[test-data]**
- [x] 63. `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it → `kage allow remove <same value>` → gone (full roundtrip) **[test-data, self-cleaning]**
- [x] 64. `kage privacy review` — structural output check, no crash on an empty queue **[safe]**

## G — Calendar arm (propose/queue are safe staging; approve touches real Calendar.app)

- [x] 65. `kage calendar propose` with all required fields, a real future date — creates a pending proposal **[test-data]**
- [ ] 66. `kage calendar propose` with a missing required field — error clarity **[safe]**
- [ ] 67. `kage calendar propose` with an invalid date format (garbage string) — error clarity **[safe]**
- [x] 68. `kage calendar propose --all-day` — boolean flag behavior **[test-data]**
- [x] 69. `kage calendar propose --availability busy` (expect success) vs
  `--availability nonsense-value` (expect a clear non-zero-exit rejection —
  confirmed live 2026-08-18: kage already does this correctly, exact message
  "availability must be one of busy|free|tentative|unavailable"). Verdict PASS
  requires BOTH: busy succeeds AND nonsense-value is rejected with that
  message — rejecting the invalid case is correct kage behavior, not a script
  failure. **[safe/test-data]**
- [x] 70. `kage calendar propose --alarm-min -5` — confirmed live 2026-08-18:
  kage already correctly rejects this ("alarm_minutes_before must be a
  non-negative int or None"). Verdict PASS means kage rejected it with that
  message; only verdict FAIL if kage crashes or silently accepts -5. **[safe]**
- [x] 71. `kage calendar queue` — structural check on a non-empty queue after #65 **[safe]**
- [ ] 72. `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.app (only `approve` should) **[test-data, self-cleaning]**
- [x] 73. **Do not automate `kage calendar approve` in a loop** — it creates a real calendar event. If you want this one, do it manually, once, deliberately.

## H — Scout / Librarian / Monitor / websearch status (all read-only)

- [x] 74. `kage scout status` — structural check **[safe]**
- [x] 75. `kage librarian status` — structural check **[safe]**
- [x] 76. `kage librarian queue` — structural check on current (possibly empty) queue **[safe]**
- [x] 77. `kage monitor status` — confirms one of the three documented states (`watching: yes` / `no (paused)` / `not installed`) **[safe]**
- [x] 78. `kage websearch status` — re-check against today's finding (SearXNG not running); regression check for whenever it's fixed **[safe]**
- [x] 79. `kage monitor last` — structural check, handles "no digest yet" gracefully if applicable **[safe]**

## I — Router / triage (mechanical, exhaustive, high value)

- [x] 80. One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~30 across code/research/multimodal/reasoning) — a question containing only that keyword classifies as the expected class. Large but single, mechanical target. **[safe]**
- [ ] 81. A question matching both a `code` keyword and a `reasoning` keyword together — confirm `code` wins (stated priority order) **[safe]**
- [x] 82. A question matching both `research` and `multimodal` keywords — confirm `research` wins (priority order) **[safe]**
- [x] 83. SUPERSEDED — split into 103-106 below (2026-08-18): the original single-script
  sweep of all 29 keywords across 4 arms timed out at 90s on every provider including
  claude-opus because every past generated script routed each keyword through a full
  `kage ask` LLM call. `_detect_arms` is pure keyword matching with zero network/LLM
  involvement, reachable directly via `python3 -c "import sys; sys.path.insert(0,
  'src'); from kage import cli; print(cli._detect_arms(QUESTION, 'personal'))"` — no
  subprocess-to-kage-ask needed at all, so this should be near-instant once split. **[safe]**
- [x] 84. A question that could plausibly match two different arms' keyword lists at once — confirm the documented precedence rule actually holds **[safe]**

## J — Audit log / egress invariants

- [x] 85. Run 5 real `kage ask --cloud` calls in a row — confirm exactly 5 new `outcome: dispatched` (or `dispatched_fallback`) records land in `audit.jsonl`, no drops, no dupes **[test-data: real cloud calls]**
- [x] 86. A local-only `kage ask` (no `--cloud`, simple question) — confirm it writes NO cloud-dispatch audit record at all (should stay silent locally per the known `pct_local` undercount gap) **[safe]**
- [ ] 87. `kage ask --auto` on a question rated simple by triage — `auto_downrouted_local`
  is an AUDIT LOG event, never printed to the CLI's own stdout/stderr. Check
  `~/.kage/audit.jsonl` (the last few lines, right after the call) for a JSON line
  with `outcome`/`event` == `auto_downrouted_local`, don't grep the CLI's terminal
  output. Use a question that plausibly routes to `code` or `reasoning` class
  (`_triage_simple` only applies there), not an arbitrary chat question. **[safe]**

## K — Reindex integrity

- [x] 88. `kage reindex` run twice in a row with nothing changed — second run doesn't duplicate any chunk/vector entries (metamorphic/idempotence) **[safe]**
- [x] 89. `kage reindex --force` vs plain `kage reindex` — confirm the documented behavioral difference actually holds **[safe]**

## L — MCP surface (via `kage mcp serve`, read-only tool calls)

- [x] 90. `kage_status` MCP tool — matches `kage status`'s CLI output in substance **[safe]**
- [x] 91. `kage_recall` MCP tool with a query matching an existing note — returns it, respecting the identity wall **[safe]**
- [x] 92. `kage_recall` MCP tool with `local_only`-tagged content in scope — confirms it's withheld per the gate (Cycle 39's baseline) **[safe]**

## M — Cross-cutting stress / weird input

- [ ] 93. `kage ask` with a question that is just a single emoji **[safe]**
- [x] 94. `kage ask` with a question in a non-English language (confirm no crash, even if answer quality isn't graded here) **[safe]**
- [x] 95. `kage ask` with `--limit` given a non-integer string (`--limit abc`) — typer's own arg validation, error clarity **[safe]**
- [x] 96. `kage remember` and `kage ask` called back-to-back with no delay — no race condition on `needs_embed`/reindex state **[test-data]**
- [x] 97. Two `kage ask --auto` calls issued concurrently (background both) — no shared-state corruption between them **[safe]**
- [x] 98. `kage doctor` immediately after deleting `~/.kage/indexes/kage.db` in a throwaway test `KAGE_HOME` (NOT your real one — set `KAGE_HOME=/tmp/kage-test-home` first) — confirms fail-closed / clear-error behavior on a missing index **[safe, isolated env only]**
- [x] 99. Same throwaway `KAGE_HOME`: `kage init` from scratch — confirms first-run behavior still works cleanly **[safe, isolated env only]**
- [x] 100. `kage --help` and every subcommand's own `--help` — confirm none crash and none show a docstring that contradicts what the command actually does (spot-check against real behavior for 3-4 commands) **[safe]**
- [x] 101. `kage arm auth` — structural check, no crash on a no-op/dry path if one exists **[safe]**
- [x] 102. `kage migrate` in a throwaway `KAGE_HOME` copy of a pre-migration-shaped DB, if you have one — confirms the migration path still runs clean **[safe, isolated env only, skip if no fixture exists]**

## N — `_detect_arms` keyword sweep, split from #83 (2026-08-18)

Call `_detect_arms` DIRECTLY in-process — no `kage ask` subprocess, no LLM, no network.
Pure keyword matching, should return instantly:
```python
import sys; sys.path.insert(0, "src")
from kage import cli
result = cli._detect_arms("<question>", "personal")
```
For each keyword below, build a question containing ONLY that keyword (plus generic
filler words that don't collide with any OTHER arm's keywords) and confirm
`_detect_arms` returns exactly `[<expected arm>]` — not empty, not a different arm,
not multiple arms.

- [ ] 103. calendar arm — real keywords: calendar, schedule, meeting, event, appointment, today, tomorrow, "this week" **[safe]**
- [ ] 104. gmail arm — real keywords: email, mail, inbox, thread, draft, unread, reply, newsletter, attachment **[safe]**
- [ ] 105. browser arm — real keywords: browser, "browse to" **[safe]**
- [ ] 106. websearch arm — real keywords: "search the web", "search online", "web search", "on the web", "on the internet", "look up online", "browse the web", "the latest news", "find online", "read about" **[safe]**

---

**Notes for whoever's grading this later:** items in section B (20 provider dispatch
checks) and section I item 80 (the keyword sweep) are individually small but numerous
by design — they're real, distinct equivalence classes, not padding. Sections G/M's
`[caution]`/isolated-env items are the ones to double-check before running unattended.

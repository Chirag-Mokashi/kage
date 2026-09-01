# Cloud-provider test-generation mistake log

Running log of real mistakes non-Claude cloud providers (Gemini, OpenRouter models)
make when generating kage probe scripts, so future generation prompts can be improved
to prevent them recurring. Appended to automatically by
`self_correcting_pipeline.py`; also seeded with what the first 22-item Antigravity
batch run (2026-08-14) surfaced before this pipeline existed.

## Mistake categories observed so far

### 1. Invented nonexistent CLI flags
Real cases: `--print-routing-category-only` (item #10), `--no-spinner` (item #16).
The model guessed a plausible-sounding flag instead of checking kage's real `--help`
output. **Fix applied:** the generation prompt now embeds the full real
`kage ask --help` + `kage --help` output directly, with an explicit instruction to
use ONLY flags that appear in it.

### 2. Wrong invocation method entirely
Real case: item #17 ran `python3 -m kage ask ...` (`No module named kage.__main__`)
instead of the real `kage ask ...` CLI entry point. **Fix applied:** generation
prompt now states explicitly: invoke via the literal `kage` command on PATH, never
`python -m kage` or any other indirection.

### 3. Missing required flags for the thing actually being tested
Real cases: items #18/20/21/23 (provider-dispatch checks) and #4 (`--always-ask`)
all omitted `--cloud`, so every call silently answered locally regardless of
`--provider`/`--always-ask` — the "PASS" verdicts never tested what they claimed.
This one was a bug in the *target descriptions* in `TEST_TARGETS.md`, not purely a
generation failure — fixed at the source (section B now says `--cloud --provider`).
**Fix applied to the pipeline itself:** generation prompt reminds the model that
`--provider`/`--always-ask`/`--no-sources` are meaningless without `--cloud` also
present, since kage's cloud path only activates on the explicit flag.

### 4. Real Python syntax errors
Real case: item #11, a stray `r` before a string literal (`rr"how can i help"`).
Mechanical transcription error, not a design error. **Mitigation:** the pipeline
runs a `python3 -m py_compile` syntax check immediately after generation, before
ever executing the script, so a syntax error triggers an immediate regenerate
rather than wasting an execution attempt.

### 5. Nested subprocess stdin not forwarded
Real case: item #2 — the generated script called `kage remember` as an inner
subprocess without passing through the same `input="y\n"` its own harness received,
so the inner confirmation prompt aborted. **Fix applied:** generation prompt now
says explicitly to pass `input="y\n"` (or better, discover if a `--yes`/non-interactive
flag exists) to any inner `kage` subprocess call that might prompt for confirmation.

### 7. Outer `kage ask --cloud`/`--auto` call itself prompts for confirmation
Real cases: item #10 (`kage ask --auto "debug this function"`, routed to cloud)
and item #19 (`kage ask --cloud --provider openrouter-reason "what is 2+2"`) —
both aborted with `stderr: "Aborted."` because the generated script never
answered kage's own "Proceed with partial context? [Y/n]:" prompt, which fires
whenever any matched note is withheld from cloud context. Found 2026-08-15 in
the full-run results JSON: 2 of 12 real (non-syntax, non-provider-outage)
failures this run were this exact pattern. Mistake category 5 above only told
the model to forward `input="y\n"` to *nested* subprocess calls (e.g. an inner
`kage remember`) — it did not cover the outer `kage ask --cloud`/`--auto` call
itself also being a prompt site. **Fix applied:** generation prompt now says
explicitly to pass `input="y\n"` to every subprocess.run call that invokes
`kage ask` with `--cloud` or `--auto`, not just nested ones.

### 8. Assumed a specific outcome without verifying the premise first
Real cases: item #3 (assumed a Sources block would appear for a query with no
matching notes) and item #6 (assumed empty input "should" error, when kage
handling it gracefully may be correct design, not a bug). **Not fully fixable by
prompting alone** — this is a test-oracle problem (see the test-strategy skill's
§3). Mitigation: generation prompt tells the model to report what it *observes*
without asserting a predicted correct/incorrect verdict when the expected behavior
isn't independently documented.

### 9. Custom subprocess.run wrapper with a fixed signature
Real cases: two separate items (2026-08-17/18) defined a local `run(cmd)` helper
that called `subprocess.run(cmd, ...)` with a hardcoded set of kwargs, then later
in the same script called `run([...], input="y\n")` — `TypeError: run() got an
unexpected keyword argument 'input'`. The wrapper didn't forward `**kwargs`, so
any call site needing `input=`/`timeout=` broke. **Fix applied:** generation
prompt now says not to define a subprocess.run wrapper at all unless it forwards
`**kwargs` through; simplest is to call subprocess.run directly every time.

---

Entries below this line are appended automatically, one per regenerated attempt,
by `self_correcting_pipeline.py`:

- **#1** (attempt 1, gemini, 2026-08-15 14:30): `kage ask --limit` extreme integers (2147483647, -2147483648) — boundary **[safe -- non-zero exit (1). stderr: 

- **#2** (attempt 1, gemini, 2026-08-15 14:32): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#2** (attempt 2, gemini, 2026-08-15 14:33): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- non-zero exit (1). stderr: 

- **#2** (attempt 1, gemini, 2026-08-15 14:33): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- non-zero exit (1). stderr: 

- **#2** (attempt 2, gemini, 2026-08-15 14:34): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#3** (attempt 1, gemini, 2026-08-15 14:35): `kage ask --no-sources` — Sources block actually absent vs default present **[sa -- non-zero exit (1). stderr: 

- **#3** (attempt 2, gemini, 2026-08-15 14:35): `kage ask --no-sources` — Sources block actually absent vs default present **[sa -- non-zero exit (1). stderr: 

- **#5** (attempt 1, gemini, 2026-08-15 14:37): `kage ask --think` vs without — latency/behavior delta, does `--think` ever cros -- non-zero exit (1). stderr: 

- **#5** (attempt 2, gemini, 2026-08-15 14:38): `kage ask --think` vs without — latency/behavior delta, does `--think` ever cros -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#9** (attempt 1, gemini, 2026-08-15 14:39): `kage ask --cloud` with no `cloud_provider` configured — error clarity **[safe]* -- non-zero exit (1). stderr: 

- **#10** (attempt 1, gemini, 2026-08-15 14:40): `kage ask --auto` classification: does "debug this function" genuinely route as  -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#10** (attempt 2, gemini, 2026-08-15 14:41): `kage ask --auto` classification: does "debug this function" genuinely route as  -- non-zero exit (1). stderr: 

- **#11** (attempt 1, gemini, 2026-08-15 14:41): `kage ask --auto` classification: does a plain greeting ("hello") route as `chat -- non-zero exit (1). stderr: 

- **#17** (attempt 1, gemini, 2026-08-15 14:43): `kage ask --project <nonexistent-project>` — empty result set handling **[safe]* -- non-zero exit (1). stderr: 

- **#17** (attempt 2, gemini, 2026-08-15 14:43): `kage ask --project <nonexistent-project>` — empty result set handling **[safe]* -- generation failed (no response from provider)

- **#18** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#19** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#20** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#21** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#22** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider openrouter-general "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#23** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#24** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider mistral "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#25** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider fireworks "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#26** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider gemini "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#27** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider gemini-3-1-pro "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#28** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider gemini-3-5-flash "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#29** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#30** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider gemini-research "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#31** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#32** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider openrouter-claude "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#33** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#34** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider openrouter-gemini-flash "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#35** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider claude-sonnet "what is 2+2"` — expect this to spend -- generation failed (no response from provider)

- **#36** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider does-not-exist "what is 2+2"` — invalid provider na -- generation failed (no response from provider)

- **#37** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --cloud --provider "" "what is 2+2"` — empty provider string **[safe]* -- generation failed (no response from provider)

- **#38** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --identity personal` vs `--identity <nonexistent>` — equivalence class -- generation failed (no response from provider)

- **#39** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage ask --identity <a read-only identity, if any configured>` — write never le -- generation failed (no response from provider)

- **#40** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage remember "wall-test-a" --project kage-wall-test-a` then `kage ask --projec -- generation failed (no response from provider)

- **#41** (attempt 2, openrouter-general, 2026-08-15 14:44): Same note, `kage ask --project kage-wall-test-b "wall-test-a"` — NOT visible (th -- generation failed (no response from provider)

- **#42** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage list --project kage-wall-test-a` — boundary: a project with exactly one no -- generation failed (no response from provider)

- **#43** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- generation failed (no response from provider)

- **#44** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage where` after `kage use <identity> <project>` — state-transition round trip -- generation failed (no response from provider)

- **#45** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage use <invalid-identity-name>` — error handling **[safe]** -- generation failed (no response from provider)

- **#46** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage identity show <a canonical identity>` vs `kage identity show <a label alia -- generation failed (no response from provider)

- **#47** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage identity list` — structural check, every entry has the fields the CLI is s -- generation failed (no response from provider)

- **#48** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- generation failed (no response from provider)

- **#49** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- generation failed (no response from provider)

- **#50** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- generation failed (no response from provider)

- **#51** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage remember` with emoji/unicode content — round-trips correctly through recal -- generation failed (no response from provider)

- **#52** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- generation failed (no response from provider)

- **#53** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- generation failed (no response from provider)

- **#54** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage remember` with no `--project` flag — confirm it lands in whatever the defa -- generation failed (no response from provider)

- **#55** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage doctor` — every check name it prints resolves to a clear PASS or a FAIL wi -- generation failed (no response from provider)

- **#56** (attempt 2, openrouter-general, 2026-08-15 14:44): `kage doctor` run twice in a row with nothing changed in between — identical PAS -- generation failed (no response from provider)

- **#57** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage status` — every documented section actually appears in real output **[safe -- generation failed (no response from provider)

- **#58** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage status` immediately after a fresh `kage ask` call — does the "live resourc -- generation failed (no response from provider)

- **#59** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage sensitive list` — baseline structural check **[safe]** -- generation failed (no response from provider)

- **#60** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- generation failed (no response from provider)

- **#61** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage sensitive scan "no match here"` — negative case, confirms no false positiv -- generation failed (no response from provider)

- **#62** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- generation failed (no response from provider)

- **#63** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- generation failed (no response from provider)

- **#64** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage privacy review` — structural output check, no crash on an empty queue **[s -- generation failed (no response from provider)

- **#65** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage calendar propose` with all required fields, a real future date — creates a -- generation failed (no response from provider)

- **#66** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage calendar propose` with a missing required field — error clarity **[safe]** -- generation failed (no response from provider)

- **#67** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage calendar propose` with an invalid date format (garbage string) — error cla -- generation failed (no response from provider)

- **#68** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- generation failed (no response from provider)

- **#69** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- generation failed (no response from provider)

- **#70** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- generation failed (no response from provider)

- **#71** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage calendar queue` — structural check on a non-empty queue after #65 **[safe] -- generation failed (no response from provider)

- **#72** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.ap -- generation failed (no response from provider)

- **#73** (attempt 2, openrouter-general, 2026-08-15 14:45): **Do not automate `kage calendar approve` in a loop** — it creates a real calend -- generation failed (no response from provider)

- **#74** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage scout status` — structural check **[safe]** -- generation failed (no response from provider)

- **#75** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage librarian status` — structural check **[safe]** -- generation failed (no response from provider)

- **#76** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage librarian queue` — structural check on current (possibly empty) queue **[s -- generation failed (no response from provider)

- **#77** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage monitor status` — confirms one of the three documented states (`watching:  -- generation failed (no response from provider)

- **#78** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage websearch status` — re-check against today's finding (SearXNG not running) -- generation failed (no response from provider)

- **#79** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage monitor last` — structural check, handles "no digest yet" gracefully if ap -- generation failed (no response from provider)

- **#80** (attempt 2, openrouter-general, 2026-08-15 14:45): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- generation failed (no response from provider)

- **#81** (attempt 2, openrouter-general, 2026-08-15 14:45): A question matching both a `code` keyword and a `reasoning` keyword together — c -- generation failed (no response from provider)

- **#82** (attempt 2, openrouter-general, 2026-08-15 14:45): A question matching both `research` and `multimodal` keywords — confirm `researc -- generation failed (no response from provider)

- **#83** (attempt 2, openrouter-general, 2026-08-15 14:45): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- generation failed (no response from provider)

- **#84** (attempt 2, openrouter-general, 2026-08-15 14:45): A question that could plausibly match two different arms' keyword lists at once  -- generation failed (no response from provider)

- **#85** (attempt 2, openrouter-general, 2026-08-15 14:45): Run 5 real `kage ask --cloud` calls in a row — confirm exactly 5 new `outcome: d -- generation failed (no response from provider)

- **#86** (attempt 2, openrouter-general, 2026-08-15 14:45): A local-only `kage ask` (no `--cloud`, simple question) — confirm it writes NO c -- generation failed (no response from provider)

- **#87** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- generation failed (no response from provider)

- **#88** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage reindex` run twice in a row with nothing changed — second run doesn't dupl -- generation failed (no response from provider)

- **#89** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- generation failed (no response from provider)

- **#90** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage_status` MCP tool — matches `kage status`'s CLI output in substance **[safe -- generation failed (no response from provider)

- **#91** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage_recall` MCP tool with a query matching an existing note — returns it, resp -- generation failed (no response from provider)

- **#92** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage_recall` MCP tool with `local_only`-tagged content in scope — confirms it's -- generation failed (no response from provider)

- **#93** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage ask` with a question that is just a single emoji **[safe]** -- generation failed (no response from provider)

- **#94** (attempt 2, openrouter-general, 2026-08-15 14:45): `kage ask` with a question in a non-English language (confirm no crash, even if  -- generation failed (no response from provider)

- **#95** (attempt 2, openrouter-general, 2026-08-15 14:46): `kage ask` with `--limit` given a non-integer string (`--limit abc`) — typer's o -- generation failed (no response from provider)

- **#96** (attempt 2, openrouter-general, 2026-08-15 14:46): `kage remember` and `kage ask` called back-to-back with no delay — no race condi -- generation failed (no response from provider)

- **#97** (attempt 2, openrouter-general, 2026-08-15 14:46): Two `kage ask --auto` calls issued concurrently (background both) — no shared-st -- generation failed (no response from provider)

- **#98** (attempt 2, openrouter-general, 2026-08-15 14:46): `kage doctor` immediately after deleting `~/.kage/indexes/kage.db` in a throwawa -- generation failed (no response from provider)

- **#99** (attempt 2, openrouter-general, 2026-08-15 14:46): Same throwaway `KAGE_HOME`: `kage init` from scratch — confirms first-run behavi -- generation failed (no response from provider)

- **#100** (attempt 2, openrouter-general, 2026-08-15 14:46): `kage --help` and every subcommand's own `--help` — confirm none crash and none  -- generation failed (no response from provider)

- **#101** (attempt 2, openrouter-general, 2026-08-15 14:46): `kage arm auth` — structural check, no crash on a no-op/dry path if one exists * -- generation failed (no response from provider)

- **#102** (attempt 2, openrouter-general, 2026-08-15 14:46): `kage migrate` in a throwaway `KAGE_HOME` copy of a pre-migration-shaped DB, if  -- generation failed (no response from provider)

- **#2** (attempt 1, openrouter-reason, 2026-08-15 14:54): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- syntax error: SyntaxError: unterminated f-string literal (detected at line 61) (<generated>, line 61)

- **#2** (attempt 2, openrouter-reason, 2026-08-15 14:54): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- syntax error: SyntaxError: expected 'except' or 'finally' block (<generated>, line 111)

- **#10** (attempt 2, openrouter-reason, 2026-08-15 14:56): `kage ask --auto` classification: does "debug this function" genuinely route as  -- syntax error: SyntaxError: unterminated string literal (detected at line 28) (<generated>, line 28)

- **#17** (attempt 1, openrouter-reason, 2026-08-15 14:56): `kage ask --project <nonexistent-project>` — empty result set handling **[safe]* -- syntax error: SyntaxError: '[' was never closed (<generated>, line 70)

- **#18** (attempt 2, openrouter-fast, 2026-08-15 14:58): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#19** (attempt 1, openrouter-fast, 2026-08-15 14:59): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#19** (attempt 2, openrouter-fast, 2026-08-15 14:59): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#20** (attempt 1, openrouter-reason, 2026-08-15 14:59): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 2, openrouter-reason, 2026-08-15 15:00): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#21** (attempt 2, openrouter-fast, 2026-08-15 15:02): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#22** (attempt 1, openrouter-fast, 2026-08-15 15:03): `kage ask --cloud --provider openrouter-general "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#22** (attempt 2, openrouter-fast, 2026-08-15 15:03): `kage ask --cloud --provider openrouter-general "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#23** (attempt 1, openrouter-reason, 2026-08-15 15:04): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 2, openrouter-reason, 2026-08-15 15:04): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#24** (attempt 1, openrouter-free, 2026-08-15 15:04): `kage ask --cloud --provider mistral "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#24** (attempt 2, openrouter-free, 2026-08-15 15:05): `kage ask --cloud --provider mistral "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#28** (attempt 2, openrouter-reason, 2026-08-15 16:21): `kage ask --cloud --provider gemini-3-5-flash "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#29** (attempt 1, openrouter-reason, 2026-08-15 16:21): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#29** (attempt 2, openrouter-reason, 2026-08-15 16:22): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#30** (attempt 1, openrouter-free, 2026-08-15 16:22): `kage ask --cloud --provider gemini-research "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#30** (attempt 2, openrouter-free, 2026-08-15 16:22): `kage ask --cloud --provider gemini-research "what is 2+2"` **[safe]** -- syntax error: SyntaxError: invalid syntax (<generated>, line 1)

- **#31** (attempt 1, openrouter-fast, 2026-08-15 16:24): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` **[safe]** -- syntax error: SyntaxError: '{' was never closed (<generated>, line 66)

- **#10** (attempt 1, openrouter-fast, 2026-08-15 16:31): `kage ask --auto` classification: does "debug this function" genuinely route as  -- non-zero exit (1). stderr: 

- **#10** (attempt 2, openrouter-fast, 2026-08-15 16:32): `kage ask --auto` classification: does "debug this function" genuinely route as  -- syntax error: SyntaxError: unterminated string literal (detected at line 54) (<generated>, line 54)

- **#18** (attempt 1, openrouter-free, 2026-08-15 16:33): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#18** (attempt 2, openrouter-free, 2026-08-15 16:34): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#19** (attempt 1, openrouter-fast, 2026-08-15 16:34): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#19** (attempt 2, openrouter-fast, 2026-08-15 16:35): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 1, openrouter-reason, 2026-08-15 16:36): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 2, openrouter-reason, 2026-08-15 16:36): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#21** (attempt 2, openrouter-fast, 2026-08-15 16:36): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#22** (attempt 1, openrouter-fast, 2026-08-15 16:37): `kage ask --cloud --provider openrouter-general "what is 2+2"` **[safe]** -- syntax error: SyntaxError: '(' was never closed (<generated>, line 90)

- **#22** (attempt 2, openrouter-fast, 2026-08-15 16:38): `kage ask --cloud --provider openrouter-general "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 1, openrouter-reason, 2026-08-15 16:38): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 2, openrouter-reason, 2026-08-15 16:39): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#24** (attempt 2, openrouter-fast, 2026-08-15 16:40): `kage ask --cloud --provider mistral "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#28** (attempt 1, openrouter-fast, 2026-08-15 16:41): `kage ask --cloud --provider gemini-3-5-flash "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 55) (<generated>, line 55)

- **#28** (attempt 2, openrouter-fast, 2026-08-15 16:41): `kage ask --cloud --provider gemini-3-5-flash "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#29** (attempt 2, openrouter-free, 2026-08-15 16:42): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#31** (attempt 2, openrouter-reason, 2026-08-15 16:42): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#32** (attempt 2, openrouter-free, 2026-08-15 16:42): `kage ask --cloud --provider openrouter-claude "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#33** (attempt 2, openrouter-fast, 2026-08-15 16:42): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#34** (attempt 2, openrouter-reason, 2026-08-15 16:42): `kage ask --cloud --provider openrouter-gemini-flash "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#35** (attempt 2, openrouter-free, 2026-08-15 16:43): `kage ask --cloud --provider claude-sonnet "what is 2+2"` — expect this to spend -- generation failed (no response from provider)

- **#36** (attempt 2, openrouter-fast, 2026-08-15 16:43): `kage ask --cloud --provider does-not-exist "what is 2+2"` — invalid provider na -- generation failed (no response from provider)

- **#37** (attempt 2, openrouter-reason, 2026-08-15 16:43): `kage ask --cloud --provider "" "what is 2+2"` — empty provider string **[safe]* -- generation failed (no response from provider)

- **#38** (attempt 2, openrouter-free, 2026-08-15 16:43): `kage ask --identity personal` vs `--identity <nonexistent>` — equivalence class -- generation failed (no response from provider)

- **#39** (attempt 2, openrouter-fast, 2026-08-15 16:43): `kage ask --identity <a read-only identity, if any configured>` — write never le -- generation failed (no response from provider)

- **#40** (attempt 2, openrouter-reason, 2026-08-15 16:43): `kage remember "wall-test-a" --project kage-wall-test-a` then `kage ask --projec -- generation failed (no response from provider)

- **#41** (attempt 2, openrouter-free, 2026-08-15 16:43): Same note, `kage ask --project kage-wall-test-b "wall-test-a"` — NOT visible (th -- generation failed (no response from provider)

- **#42** (attempt 2, openrouter-fast, 2026-08-15 16:43): `kage list --project kage-wall-test-a` — boundary: a project with exactly one no -- generation failed (no response from provider)

- **#43** (attempt 2, openrouter-reason, 2026-08-15 16:44): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- generation failed (no response from provider)

- **#44** (attempt 2, openrouter-free, 2026-08-15 16:44): `kage where` after `kage use <identity> <project>` — state-transition round trip -- generation failed (no response from provider)

- **#45** (attempt 2, openrouter-fast, 2026-08-15 16:44): `kage use <invalid-identity-name>` — error handling **[safe]** -- generation failed (no response from provider)

- **#46** (attempt 2, openrouter-reason, 2026-08-15 16:44): `kage identity show <a canonical identity>` vs `kage identity show <a label alia -- generation failed (no response from provider)

- **#47** (attempt 2, openrouter-free, 2026-08-15 16:44): `kage identity list` — structural check, every entry has the fields the CLI is s -- generation failed (no response from provider)

- **#48** (attempt 2, openrouter-fast, 2026-08-15 16:44): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- generation failed (no response from provider)

- **#49** (attempt 2, openrouter-reason, 2026-08-15 16:44): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- generation failed (no response from provider)

- **#50** (attempt 2, openrouter-free, 2026-08-15 16:45): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- generation failed (no response from provider)

- **#51** (attempt 2, openrouter-fast, 2026-08-15 16:45): `kage remember` with emoji/unicode content — round-trips correctly through recal -- generation failed (no response from provider)

- **#52** (attempt 2, openrouter-reason, 2026-08-15 16:45): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- generation failed (no response from provider)

- **#53** (attempt 2, openrouter-free, 2026-08-15 16:45): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- generation failed (no response from provider)

- **#54** (attempt 2, openrouter-fast, 2026-08-15 16:45): `kage remember` with no `--project` flag — confirm it lands in whatever the defa -- generation failed (no response from provider)

- **#55** (attempt 2, openrouter-reason, 2026-08-15 16:45): `kage doctor` — every check name it prints resolves to a clear PASS or a FAIL wi -- generation failed (no response from provider)

- **#56** (attempt 2, openrouter-free, 2026-08-15 16:45): `kage doctor` run twice in a row with nothing changed in between — identical PAS -- generation failed (no response from provider)

- **#57** (attempt 2, openrouter-fast, 2026-08-15 16:45): `kage status` — every documented section actually appears in real output **[safe -- generation failed (no response from provider)

- **#58** (attempt 2, openrouter-reason, 2026-08-15 16:46): `kage status` immediately after a fresh `kage ask` call — does the "live resourc -- generation failed (no response from provider)

- **#59** (attempt 2, openrouter-free, 2026-08-15 16:46): `kage sensitive list` — baseline structural check **[safe]** -- generation failed (no response from provider)

- **#60** (attempt 2, openrouter-fast, 2026-08-15 16:46): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- generation failed (no response from provider)

- **#61** (attempt 2, openrouter-reason, 2026-08-15 16:46): `kage sensitive scan "no match here"` — negative case, confirms no false positiv -- generation failed (no response from provider)

- **#62** (attempt 2, openrouter-free, 2026-08-15 16:46): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- generation failed (no response from provider)

- **#63** (attempt 2, openrouter-fast, 2026-08-15 16:46): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- generation failed (no response from provider)

- **#64** (attempt 2, openrouter-reason, 2026-08-15 16:46): `kage privacy review` — structural output check, no crash on an empty queue **[s -- generation failed (no response from provider)

- **#65** (attempt 2, openrouter-free, 2026-08-15 16:46): `kage calendar propose` with all required fields, a real future date — creates a -- generation failed (no response from provider)

- **#66** (attempt 2, openrouter-fast, 2026-08-15 16:47): `kage calendar propose` with a missing required field — error clarity **[safe]** -- generation failed (no response from provider)

- **#67** (attempt 2, openrouter-reason, 2026-08-15 16:47): `kage calendar propose` with an invalid date format (garbage string) — error cla -- generation failed (no response from provider)

- **#68** (attempt 2, openrouter-free, 2026-08-15 16:47): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- generation failed (no response from provider)

- **#69** (attempt 2, openrouter-fast, 2026-08-15 16:47): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- generation failed (no response from provider)

- **#70** (attempt 2, openrouter-reason, 2026-08-15 16:47): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- generation failed (no response from provider)

- **#71** (attempt 2, openrouter-free, 2026-08-15 16:47): `kage calendar queue` — structural check on a non-empty queue after #65 **[safe] -- generation failed (no response from provider)

- **#72** (attempt 2, openrouter-fast, 2026-08-15 16:47): `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.ap -- generation failed (no response from provider)

- **#73** (attempt 2, openrouter-reason, 2026-08-15 16:47): **Do not automate `kage calendar approve` in a loop** — it creates a real calend -- generation failed (no response from provider)

- **#74** (attempt 2, openrouter-free, 2026-08-15 16:48): `kage scout status` — structural check **[safe]** -- generation failed (no response from provider)

- **#75** (attempt 2, openrouter-fast, 2026-08-15 16:48): `kage librarian status` — structural check **[safe]** -- generation failed (no response from provider)

- **#76** (attempt 2, openrouter-reason, 2026-08-15 16:48): `kage librarian queue` — structural check on current (possibly empty) queue **[s -- generation failed (no response from provider)

- **#77** (attempt 2, openrouter-free, 2026-08-15 16:48): `kage monitor status` — confirms one of the three documented states (`watching:  -- generation failed (no response from provider)

- **#78** (attempt 2, openrouter-fast, 2026-08-15 16:48): `kage websearch status` — re-check against today's finding (SearXNG not running) -- generation failed (no response from provider)

- **#79** (attempt 2, openrouter-reason, 2026-08-15 16:48): `kage monitor last` — structural check, handles "no digest yet" gracefully if ap -- generation failed (no response from provider)

- **#80** (attempt 2, openrouter-free, 2026-08-15 16:48): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- generation failed (no response from provider)

- **#81** (attempt 2, openrouter-fast, 2026-08-15 16:49): A question matching both a `code` keyword and a `reasoning` keyword together — c -- generation failed (no response from provider)

- **#82** (attempt 2, openrouter-reason, 2026-08-15 16:49): A question matching both `research` and `multimodal` keywords — confirm `researc -- generation failed (no response from provider)

- **#83** (attempt 2, openrouter-free, 2026-08-15 16:49): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- generation failed (no response from provider)

- **#84** (attempt 2, openrouter-fast, 2026-08-15 16:49): A question that could plausibly match two different arms' keyword lists at once  -- generation failed (no response from provider)

- **#85** (attempt 2, openrouter-reason, 2026-08-15 16:49): Run 5 real `kage ask --cloud` calls in a row — confirm exactly 5 new `outcome: d -- generation failed (no response from provider)

- **#86** (attempt 2, openrouter-free, 2026-08-15 16:49): A local-only `kage ask` (no `--cloud`, simple question) — confirm it writes NO c -- generation failed (no response from provider)

- **#87** (attempt 2, openrouter-fast, 2026-08-15 16:49): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- generation failed (no response from provider)

- **#88** (attempt 2, openrouter-reason, 2026-08-15 16:49): `kage reindex` run twice in a row with nothing changed — second run doesn't dupl -- generation failed (no response from provider)

- **#89** (attempt 2, openrouter-free, 2026-08-15 16:50): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- generation failed (no response from provider)

- **#90** (attempt 2, openrouter-fast, 2026-08-15 16:50): `kage_status` MCP tool — matches `kage status`'s CLI output in substance **[safe -- generation failed (no response from provider)

- **#91** (attempt 2, openrouter-reason, 2026-08-15 16:50): `kage_recall` MCP tool with a query matching an existing note — returns it, resp -- generation failed (no response from provider)

- **#92** (attempt 2, openrouter-free, 2026-08-15 16:50): `kage_recall` MCP tool with `local_only`-tagged content in scope — confirms it's -- generation failed (no response from provider)

- **#93** (attempt 2, openrouter-fast, 2026-08-15 16:50): `kage ask` with a question that is just a single emoji **[safe]** -- generation failed (no response from provider)

- **#94** (attempt 2, openrouter-reason, 2026-08-15 16:50): `kage ask` with a question in a non-English language (confirm no crash, even if  -- generation failed (no response from provider)

- **#95** (attempt 2, openrouter-free, 2026-08-15 16:50): `kage ask` with `--limit` given a non-integer string (`--limit abc`) — typer's o -- generation failed (no response from provider)

- **#96** (attempt 2, openrouter-fast, 2026-08-15 16:50): `kage remember` and `kage ask` called back-to-back with no delay — no race condi -- generation failed (no response from provider)

- **#97** (attempt 2, openrouter-reason, 2026-08-15 16:51): Two `kage ask --auto` calls issued concurrently (background both) — no shared-st -- generation failed (no response from provider)

- **#98** (attempt 2, openrouter-free, 2026-08-15 16:51): `kage doctor` immediately after deleting `~/.kage/indexes/kage.db` in a throwawa -- generation failed (no response from provider)

- **#99** (attempt 2, openrouter-fast, 2026-08-15 16:51): Same throwaway `KAGE_HOME`: `kage init` from scratch — confirms first-run behavi -- generation failed (no response from provider)

- **#100** (attempt 2, openrouter-reason, 2026-08-15 16:51): `kage --help` and every subcommand's own `--help` — confirm none crash and none  -- generation failed (no response from provider)

- **#101** (attempt 2, openrouter-free, 2026-08-15 16:51): `kage arm auth` — structural check, no crash on a no-op/dry path if one exists * -- generation failed (no response from provider)

- **#102** (attempt 2, openrouter-fast, 2026-08-15 16:51): `kage migrate` in a throwaway `KAGE_HOME` copy of a pre-migration-shaped DB, if  -- generation failed (no response from provider)

## Provider quota reset times (recorded 2026-08-15, for future cron scheduling — not yet built)

Confirmed via real 429 response headers/bodies, not assumed:

- **OpenRouter free tier** (`openrouter-free`, `openrouter-fast`, `openrouter-reason`) — account-wide
  cap, shared across all `openrouter-*` models regardless of which one is called. Confirmed
  `x-ratelimit-reset: 1786838400000` → **2026-08-16 00:00:00 UTC = 05:30:00 IST**.
- **Gemini free tier** (`gemini`, `gemini-3-1-pro`, `gemini-2-5-pro`) — per-model-per-project cap
  (20 req/day each, so the 3 variants stack rather than share). **Update 2026-08-16 11:25 IST,
  live-checked:** `gemini` (flash) confirmed reset (200 OK) at the same time OpenRouter's did —
  consistent with a UTC-midnight boundary. `gemini-3-1-pro` did NOT reset at the same time
  (still 429 `RESOURCE_EXHAUSTED`) — so the UTC-midnight assumption does not hold uniformly
  across all three Gemini variants; likely a rolling 24h-from-last-use window instead, or a
  per-model reset offset. `gemini-2-5-pro` is a dead model config (404), not a quota question —
  see `docs/backlog.md`.
- **OpenRouter reset confirmed live 2026-08-16 11:25 IST** — matches the predicted
  `x-ratelimit-reset` timestamp (2026-08-16 00:00 UTC = 05:30 IST) exactly; account-wide cap is
  clear again.
- **Mistral** — separate quota pool from all of the above; no rate-limit hit across the entire
  session (100+ calls), so effectively no observed daily ceiling worth tracking here.

- **#10** (attempt 2, mistral, 2026-08-15 17:07): `kage ask --auto` classification: does "debug this function" genuinely route as  -- non-zero exit (1). stderr: 

- **#18** (attempt 2, mistral, 2026-08-15 17:07): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- syntax error: SyntaxError: invalid syntax (<generated>, line 1)

- **#19** (attempt 1, mistral, 2026-08-15 17:07): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#19** (attempt 2, mistral, 2026-08-15 17:07): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 1, fireworks, 2026-08-15 17:07): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#20** (attempt 2, fireworks, 2026-08-15 17:08): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 5) (<generated>, line 5)

- **#21** (attempt 2, gemini-3-1-pro, 2026-08-15 17:08): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#22** (attempt 2, gemini-2-5-pro, 2026-08-15 17:08): `kage ask --cloud --provider openrouter-general "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#23** (attempt 2, openrouter-free, 2026-08-15 17:08): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#24** (attempt 2, openrouter-fast, 2026-08-15 17:08): `kage ask --cloud --provider mistral "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#28** (attempt 1, fireworks, 2026-08-15 17:09): `kage ask --cloud --provider gemini-3-5-flash "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#28** (attempt 2, fireworks, 2026-08-15 17:09): `kage ask --cloud --provider gemini-3-5-flash "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#29** (attempt 2, gemini-3-1-pro, 2026-08-15 17:09): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#31** (attempt 2, openrouter-free, 2026-08-15 17:09): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#32** (attempt 2, openrouter-fast, 2026-08-15 17:10): `kage ask --cloud --provider openrouter-claude "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#33** (attempt 2, openrouter-reason, 2026-08-15 17:10): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` **[safe]** -- generation failed (no response from provider)

- **#34** (attempt 2, mistral, 2026-08-15 17:10): `kage ask --cloud --provider openrouter-gemini-flash "what is 2+2"` **[safe]** -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#35** (attempt 1, mistral, 2026-08-15 17:10): `kage ask --cloud --provider claude-sonnet "what is 2+2"` — expect this to spend -- non-zero exit (1). stderr: 

- **#37** (attempt 2, gemini-3-1-pro, 2026-08-15 17:11): `kage ask --cloud --provider "" "what is 2+2"` — empty provider string **[safe]* -- generation failed (no response from provider)

- **#38** (attempt 2, gemini-2-5-pro, 2026-08-15 17:11): `kage ask --identity personal` vs `--identity <nonexistent>` — equivalence class -- generation failed (no response from provider)

- **#39** (attempt 2, openrouter-free, 2026-08-15 17:11): `kage ask --identity <a read-only identity, if any configured>` — write never le -- generation failed (no response from provider)

- **#40** (attempt 2, openrouter-fast, 2026-08-15 17:11): `kage remember "wall-test-a" --project kage-wall-test-a` then `kage ask --projec -- generation failed (no response from provider)

- **#41** (attempt 2, openrouter-reason, 2026-08-15 17:11): Same note, `kage ask --project kage-wall-test-b "wall-test-a"` — NOT visible (th -- generation failed (no response from provider)

- **#42** (attempt 2, mistral, 2026-08-15 17:12): `kage list --project kage-wall-test-a` — boundary: a project with exactly one no -- non-zero exit (1). stderr: 

- **#43** (attempt 1, mistral, 2026-08-15 17:12): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- non-zero exit (1). stderr: 

- **#43** (attempt 2, mistral, 2026-08-15 17:12): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- non-zero exit (1). stderr: 

- **#44** (attempt 1, fireworks, 2026-08-15 17:12): `kage where` after `kage use <identity> <project>` — state-transition round trip -- syntax error: SyntaxError: unterminated string literal (detected at line 19) (<generated>, line 19)

- **#44** (attempt 2, fireworks, 2026-08-15 17:12): `kage where` after `kage use <identity> <project>` — state-transition round trip -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#45** (attempt 2, gemini-3-1-pro, 2026-08-15 17:13): `kage use <invalid-identity-name>` — error handling **[safe]** -- generation failed (no response from provider)

- **#46** (attempt 2, gemini-2-5-pro, 2026-08-15 17:13): `kage identity show <a canonical identity>` vs `kage identity show <a label alia -- generation failed (no response from provider)

- **#47** (attempt 2, openrouter-free, 2026-08-15 17:13): `kage identity list` — structural check, every entry has the fields the CLI is s -- generation failed (no response from provider)

- **#48** (attempt 2, openrouter-fast, 2026-08-15 17:13): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- generation failed (no response from provider)

- **#49** (attempt 2, openrouter-reason, 2026-08-15 17:13): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- generation failed (no response from provider)

- **#50** (attempt 2, mistral, 2026-08-15 17:13): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#51** (attempt 1, mistral, 2026-08-15 17:14): `kage remember` with emoji/unicode content — round-trips correctly through recal -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_51.py", line 68, in <module>
    exit(main())
         ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_51.py", line 33, in main
    remember_result = run_kage(["remember", str(

- **#51** (attempt 2, mistral, 2026-08-15 17:14): `kage remember` with emoji/unicode content — round-trips correctly through recal -- non-zero exit (1). stderr: 

- **#52** (attempt 1, fireworks, 2026-08-15 17:14): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- syntax error: SyntaxError: unterminated string literal (detected at line 13) (<generated>, line 13)

- **#52** (attempt 2, fireworks, 2026-08-15 17:14): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#53** (attempt 2, gemini-3-1-pro, 2026-08-15 17:15): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- generation failed (no response from provider)

- **#54** (attempt 2, gemini-2-5-pro, 2026-08-15 17:15): `kage remember` with no `--project` flag — confirm it lands in whatever the defa -- generation failed (no response from provider)

- **#55** (attempt 2, openrouter-free, 2026-08-15 17:15): `kage doctor` — every check name it prints resolves to a clear PASS or a FAIL wi -- generation failed (no response from provider)

- **#56** (attempt 2, openrouter-fast, 2026-08-15 17:15): `kage doctor` run twice in a row with nothing changed in between — identical PAS -- generation failed (no response from provider)

- **#57** (attempt 2, openrouter-reason, 2026-08-15 17:15): `kage status` — every documented section actually appears in real output **[safe -- generation failed (no response from provider)

- **#58** (attempt 2, mistral, 2026-08-15 17:15): `kage status` immediately after a fresh `kage ask` call — does the "live resourc -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#60** (attempt 1, fireworks, 2026-08-15 17:16): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- syntax error: SyntaxError: unterminated triple-quoted string literal (detected at line 8) (<generated>, line 8)

- **#60** (attempt 2, fireworks, 2026-08-15 17:16): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#61** (attempt 2, gemini-3-1-pro, 2026-08-15 17:16): `kage sensitive scan "no match here"` — negative case, confirms no false positiv -- generation failed (no response from provider)

- **#62** (attempt 2, gemini-2-5-pro, 2026-08-15 17:16): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- generation failed (no response from provider)

- **#63** (attempt 2, openrouter-free, 2026-08-15 17:17): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- generation failed (no response from provider)

- **#64** (attempt 2, openrouter-fast, 2026-08-15 17:17): `kage privacy review` — structural output check, no crash on an empty queue **[s -- generation failed (no response from provider)

- **#65** (attempt 2, openrouter-reason, 2026-08-15 17:17): `kage calendar propose` with all required fields, a real future date — creates a -- generation failed (no response from provider)

- **#66** (attempt 2, mistral, 2026-08-15 17:17): `kage calendar propose` with a missing required field — error clarity **[safe]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#67** (attempt 1, mistral, 2026-08-15 17:17): `kage calendar propose` with an invalid date format (garbage string) — error cla -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#67** (attempt 2, mistral, 2026-08-15 17:17): `kage calendar propose` with an invalid date format (garbage string) — error cla -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#68** (attempt 1, fireworks, 2026-08-15 17:18): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#68** (attempt 2, fireworks, 2026-08-15 17:18): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- syntax error: SyntaxError: unterminated string literal (detected at line 7) (<generated>, line 7)

- **#69** (attempt 2, gemini-3-1-pro, 2026-08-15 17:18): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- generation failed (no response from provider)

- **#70** (attempt 2, gemini-2-5-pro, 2026-08-15 17:18): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- generation failed (no response from provider)

- **#71** (attempt 2, openrouter-free, 2026-08-15 17:18): `kage calendar queue` — structural check on a non-empty queue after #65 **[safe] -- generation failed (no response from provider)

- **#72** (attempt 2, openrouter-fast, 2026-08-15 17:18): `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.ap -- generation failed (no response from provider)

- **#73** (attempt 2, openrouter-reason, 2026-08-15 17:19): **Do not automate `kage calendar approve` in a loop** — it creates a real calend -- generation failed (no response from provider)

- **#75** (attempt 1, mistral, 2026-08-15 17:19): `kage librarian status` — structural check **[safe]** -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#76** (attempt 1, fireworks, 2026-08-15 17:19): `kage librarian queue` — structural check on current (possibly empty) queue **[s -- syntax error: SyntaxError: expected ':' (<generated>, line 21)

- **#76** (attempt 2, fireworks, 2026-08-15 17:20): `kage librarian queue` — structural check on current (possibly empty) queue **[s -- non-zero exit (1). stderr: 

- **#77** (attempt 2, gemini-3-1-pro, 2026-08-15 17:20): `kage monitor status` — confirms one of the three documented states (`watching:  -- generation failed (no response from provider)

- **#78** (attempt 2, gemini-2-5-pro, 2026-08-15 17:20): `kage websearch status` — re-check against today's finding (SearXNG not running) -- generation failed (no response from provider)

- **#79** (attempt 2, openrouter-free, 2026-08-15 17:20): `kage monitor last` — structural check, handles "no digest yet" gracefully if ap -- generation failed (no response from provider)

- **#80** (attempt 2, openrouter-fast, 2026-08-15 17:20): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- generation failed (no response from provider)

- **#81** (attempt 2, openrouter-reason, 2026-08-15 17:20): A question matching both a `code` keyword and a `reasoning` keyword together — c -- generation failed (no response from provider)

- **#82** (attempt 2, mistral, 2026-08-15 17:21): A question matching both `research` and `multimodal` keywords — confirm `researc -- non-zero exit (1). stderr: 

- **#83** (attempt 1, mistral, 2026-08-15 17:23): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- execution timed out after 90s

- **#83** (attempt 2, mistral, 2026-08-15 17:23): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- non-zero exit (1). stderr: {"arm": "gmail", "trigger": "gmail", "status": "no_match"}
{"arm": "gmail", "trigger": "email", "status": "no_match"}
{"arm": "calendar", "trigger": "calendar", "status": "no_match"}
{"arm": "calendar", "trigger": "event", "status": "no_match"}
{"arm": "calendar", "trigger": "meeting", "status": "no

- **#84** (attempt 1, fireworks, 2026-08-15 17:24): A question that could plausibly match two different arms' keyword lists at once  -- syntax error: SyntaxError: invalid character '—' (U+2014) (<generated>, line 1)

- **#84** (attempt 2, fireworks, 2026-08-15 17:24): A question that could plausibly match two different arms' keyword lists at once  -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#85** (attempt 2, gemini-3-1-pro, 2026-08-15 17:24): Run 5 real `kage ask --cloud` calls in a row — confirm exactly 5 new `outcome: d -- generation failed (no response from provider)

- **#86** (attempt 2, gemini-2-5-pro, 2026-08-15 17:24): A local-only `kage ask` (no `--cloud`, simple question) — confirm it writes NO c -- generation failed (no response from provider)

- **#87** (attempt 2, openrouter-free, 2026-08-15 17:25): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- generation failed (no response from provider)

- **#88** (attempt 2, openrouter-fast, 2026-08-15 17:25): `kage reindex` run twice in a row with nothing changed — second run doesn't dupl -- generation failed (no response from provider)

- **#89** (attempt 2, openrouter-reason, 2026-08-15 17:25): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- generation failed (no response from provider)

- **#90** (attempt 2, mistral, 2026-08-15 17:25): `kage_status` MCP tool — matches `kage status`'s CLI output in substance **[safe -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#91** (attempt 1, mistral, 2026-08-15 17:25): `kage_recall` MCP tool with a query matching an existing note — returns it, resp -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#92** (attempt 1, fireworks, 2026-08-15 17:26): `kage_recall` MCP tool with `local_only`-tagged content in scope — confirms it's -- syntax error: SyntaxError: invalid character '—' (U+2014) (<generated>, line 3)

- **#92** (attempt 2, fireworks, 2026-08-15 17:26): `kage_recall` MCP tool with `local_only`-tagged content in scope — confirms it's -- syntax error: SyntaxError: invalid character '—' (U+2014) (<generated>, line 1)

- **#93** (attempt 2, gemini-3-1-pro, 2026-08-15 17:26): `kage ask` with a question that is just a single emoji **[safe]** -- generation failed (no response from provider)

- **#94** (attempt 2, gemini-2-5-pro, 2026-08-15 17:26): `kage ask` with a question in a non-English language (confirm no crash, even if  -- generation failed (no response from provider)

- **#95** (attempt 2, openrouter-free, 2026-08-15 17:26): `kage ask` with `--limit` given a non-integer string (`--limit abc`) — typer's o -- generation failed (no response from provider)

- **#96** (attempt 2, openrouter-fast, 2026-08-15 17:27): `kage remember` and `kage ask` called back-to-back with no delay — no race condi -- generation failed (no response from provider)

- **#97** (attempt 2, openrouter-reason, 2026-08-15 17:27): Two `kage ask --auto` calls issued concurrently (background both) — no shared-st -- generation failed (no response from provider)

- **#100** (attempt 1, fireworks, 2026-08-15 17:27): `kage --help` and every subcommand's own `--help` — confirm none crash and none  -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#100** (attempt 2, fireworks, 2026-08-15 17:28): `kage --help` and every subcommand's own `--help` — confirm none crash and none  -- syntax error: SyntaxError: unterminated string literal (detected at line 10) (<generated>, line 10)

- **#101** (attempt 2, gemini-3-1-pro, 2026-08-15 17:28): `kage arm auth` — structural check, no crash on a no-op/dry path if one exists * -- generation failed (no response from provider)

- **#102** (attempt 2, gemini-2-5-pro, 2026-08-15 17:28): `kage migrate` in a throwaway `KAGE_HOME` copy of a pre-migration-shaped DB, if  -- generation failed (no response from provider)

- **#10** (attempt 1, mistral, 2026-08-15 18:17): `kage ask --auto` classification: does "debug this function" genuinely route as  -- non-zero exit (1). stderr: 

- **#18** (attempt 1, mistral, 2026-08-15 18:18): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#18** (attempt 2, mistral, 2026-08-15 18:18): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#19** (attempt 1, fireworks, 2026-08-15 18:19): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 35) (<generated>, line 35)

- **#19** (attempt 2, fireworks, 2026-08-15 18:19): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 1, mistral, 2026-08-15 18:19): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 2, mistral, 2026-08-15 18:19): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#21** (attempt 1, fireworks, 2026-08-15 18:20): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#21** (attempt 2, fireworks, 2026-08-15 18:20): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- syntax error: SyntaxError: expected 'except' or 'finally' block (<generated>, line 39)

- **#22** (attempt 1, mistral, 2026-08-15 18:20): `kage ask --cloud --provider openrouter-general "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#22** (attempt 2, mistral, 2026-08-15 18:20): `kage ask --cloud --provider openrouter-general "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 1, fireworks, 2026-08-15 18:20): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#23** (attempt 2, fireworks, 2026-08-15 18:21): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- syntax error: SyntaxError: expected 'except' or 'finally' block (<generated>, line 14)

- **#29** (attempt 1, fireworks, 2026-08-15 18:22): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 7) (<generated>, line 7)

- **#29** (attempt 2, fireworks, 2026-08-15 18:22): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#31** (attempt 1, fireworks, 2026-08-15 18:22): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#31** (attempt 2, fireworks, 2026-08-15 18:23): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` **[safe]** -- syntax error: SyntaxError: '{' was never closed (<generated>, line 31)

- **#32** (attempt 1, mistral, 2026-08-15 18:23): `kage ask --cloud --provider openrouter-claude "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#33** (attempt 1, fireworks, 2026-08-15 18:23): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#33** (attempt 2, fireworks, 2026-08-15 18:23): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 5) (<generated>, line 5)

- **#37** (attempt 1, fireworks, 2026-08-15 18:24): `kage ask --cloud --provider "" "what is 2+2"` — empty provider string **[safe]* -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#37** (attempt 2, fireworks, 2026-08-15 18:24): `kage ask --cloud --provider "" "what is 2+2"` — empty provider string **[safe]* -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#39** (attempt 1, fireworks, 2026-08-15 18:25): `kage ask --identity <a read-only identity, if any configured>` — write never le -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#39** (attempt 2, fireworks, 2026-08-15 18:25): `kage ask --identity <a read-only identity, if any configured>` — write never le -- syntax error: SyntaxError: unterminated string literal (detected at line 5) (<generated>, line 5)

- **#41** (attempt 1, fireworks, 2026-08-15 18:26): Same note, `kage ask --project kage-wall-test-b "wall-test-a"` — NOT visible (th -- syntax error: SyntaxError: unterminated string literal (detected at line 9) (<generated>, line 9)

- **#41** (attempt 2, fireworks, 2026-08-15 18:26): Same note, `kage ask --project kage-wall-test-b "wall-test-a"` — NOT visible (th -- syntax error: SyntaxError: unterminated string literal (detected at line 26) (<generated>, line 26)

- **#42** (attempt 1, mistral, 2026-08-15 18:26): `kage list --project kage-wall-test-a` — boundary: a project with exactly one no -- non-zero exit (1). stderr: 

- **#42** (attempt 2, mistral, 2026-08-15 18:26): `kage list --project kage-wall-test-a` — boundary: a project with exactly one no -- non-zero exit (1). stderr: 

- **#43** (attempt 1, fireworks, 2026-08-15 18:27): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 7) (<generated>, line 7)

- **#43** (attempt 2, fireworks, 2026-08-15 18:27): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- syntax error: SyntaxError: invalid character '—' (U+2014) (<generated>, line 1)

- **#44** (attempt 1, mistral, 2026-08-15 18:27): `kage where` after `kage use <identity> <project>` — state-transition round trip -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#44** (attempt 2, mistral, 2026-08-15 18:27): `kage where` after `kage use <identity> <project>` — state-transition round trip -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#45** (attempt 1, fireworks, 2026-08-15 18:28): `kage use <invalid-identity-name>` — error handling **[safe]** -- syntax error: SyntaxError: '{' was never closed (<generated>, line 45)

- **#45** (attempt 2, fireworks, 2026-08-15 18:28): `kage use <invalid-identity-name>` — error handling **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 7) (<generated>, line 7)

- **#46** (attempt 1, mistral, 2026-08-15 18:28): `kage identity show <a canonical identity>` vs `kage identity show <a label alia -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#46** (attempt 2, mistral, 2026-08-15 18:28): `kage identity show <a canonical identity>` vs `kage identity show <a label alia -- non-zero exit (1). stderr: 

- **#47** (attempt 1, fireworks, 2026-08-15 18:29): `kage identity list` — structural check, every entry has the fields the CLI is s -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#47** (attempt 2, fireworks, 2026-08-15 18:29): `kage identity list` — structural check, every entry has the fields the CLI is s -- syntax error: SyntaxError: invalid character '—' (U+2014) (<generated>, line 1)

- **#48** (attempt 1, mistral, 2026-08-15 18:29): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#48** (attempt 2, mistral, 2026-08-15 18:29): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#49** (attempt 1, fireworks, 2026-08-15 18:30): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- syntax error: SyntaxError: invalid syntax (<generated>, line 1)

- **#49** (attempt 2, fireworks, 2026-08-15 18:30): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- syntax error: SyntaxError: unterminated f-string literal (detected at line 47) (<generated>, line 47)

- **#50** (attempt 1, mistral, 2026-08-15 18:30): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: 

- **#50** (attempt 2, mistral, 2026-08-15 18:30): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#51** (attempt 1, fireworks, 2026-08-15 18:31): `kage remember` with emoji/unicode content — round-trips correctly through recal -- syntax error: SyntaxError: invalid character '—' (U+2014) (<generated>, line 1)

- **#51** (attempt 2, fireworks, 2026-08-15 18:31): `kage remember` with emoji/unicode content — round-trips correctly through recal -- syntax error: SyntaxError: unterminated string literal (detected at line 7) (<generated>, line 7)

- **#52** (attempt 1, mistral, 2026-08-15 18:31): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 124, in <module>
    verdict = test_remember_markdown_special_chars()
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 46, in test_remember_markdown_special_c

- **#52** (attempt 2, mistral, 2026-08-15 18:31): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: /Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py:39: SyntaxWarning: "\`" is an invalid escape sequence. Such sequences will not work in the future. Did you mean "\\`"? A raw string is also an option.
  Backtick: \`


- **#53** (attempt 1, fireworks, 2026-08-15 18:32): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- syntax error: SyntaxError: unterminated string literal (detected at line 11) (<generated>, line 11)

- **#53** (attempt 2, fireworks, 2026-08-15 18:32): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- syntax error: SyntaxError: invalid syntax (<generated>, line 1)

- **#54** (attempt 1, mistral, 2026-08-15 18:32): `kage remember` with no `--project` flag — confirm it lands in whatever the defa -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_54.py", line 93, in <module>
    result = test_remember_default_project()
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_54.py", line 24, in test_remember_default_project
    import_

- **#54** (attempt 2, mistral, 2026-08-15 18:32): `kage remember` with no `--project` flag — confirm it lands in whatever the defa -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#55** (attempt 1, fireworks, 2026-08-15 18:33): `kage doctor` — every check name it prints resolves to a clear PASS or a FAIL wi -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#55** (attempt 2, fireworks, 2026-08-15 18:33): `kage doctor` — every check name it prints resolves to a clear PASS or a FAIL wi -- syntax error: SyntaxError: unterminated string literal (detected at line 7) (<generated>, line 7)

- **#57** (attempt 1, fireworks, 2026-08-15 18:35): `kage status` — every documented section actually appears in real output **[safe -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#57** (attempt 2, fireworks, 2026-08-15 18:35): `kage status` — every documented section actually appears in real output **[safe -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#58** (attempt 1, mistral, 2026-08-15 18:36): `kage status` immediately after a fresh `kage ask` call — does the "live resourc -- non-zero exit (1). stderr: 

- **#58** (attempt 2, mistral, 2026-08-15 18:36): `kage status` immediately after a fresh `kage ask` call — does the "live resourc -- non-zero exit (1). stderr: 

- **#60** (attempt 1, mistral, 2026-08-15 18:36): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_60.py", line 92, in <module>
    verdict = test_sensitive_pattern()
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_60.py", line 27, in test_sensitive_pattern
    init_result = run_ka

- **#60** (attempt 2, mistral, 2026-08-15 18:36): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#61** (attempt 1, fireworks, 2026-08-15 18:37): `kage sensitive scan "no match here"` — negative case, confirms no false positiv -- syntax error: SyntaxError: invalid character '—' (U+2014) (<generated>, line 1)

- **#61** (attempt 2, fireworks, 2026-08-15 18:37): `kage sensitive scan "no match here"` — negative case, confirms no false positiv -- syntax error: SyntaxError: unmatched ')' (<generated>, line 7)

- **#62** (attempt 1, mistral, 2026-08-15 18:37): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- non-zero exit (1). stderr: 

- **#62** (attempt 2, mistral, 2026-08-15 18:37): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#63** (attempt 1, fireworks, 2026-08-15 18:38): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- syntax error: SyntaxError: expected ':' (<generated>, line 56)

- **#63** (attempt 2, fireworks, 2026-08-15 18:38): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#64** (attempt 1, mistral, 2026-08-15 18:38): `kage privacy review` — structural output check, no crash on an empty queue **[s -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#65** (attempt 1, fireworks, 2026-08-15 18:38): `kage calendar propose` with all required fields, a real future date — creates a -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#65** (attempt 2, fireworks, 2026-08-15 18:39): `kage calendar propose` with all required fields, a real future date — creates a -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#66** (attempt 1, mistral, 2026-08-15 18:39): `kage calendar propose` with a missing required field — error clarity **[safe]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#66** (attempt 2, mistral, 2026-08-15 18:39): `kage calendar propose` with a missing required field — error clarity **[safe]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#67** (attempt 1, fireworks, 2026-08-15 18:39): `kage calendar propose` with an invalid date format (garbage string) — error cla -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#67** (attempt 2, fireworks, 2026-08-15 18:40): `kage calendar propose` with an invalid date format (garbage string) — error cla -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#68** (attempt 1, mistral, 2026-08-15 18:40): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- syntax error: SyntaxError: invalid syntax (<generated>, line 1)

- **#68** (attempt 2, mistral, 2026-08-15 18:40): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#69** (attempt 1, fireworks, 2026-08-15 18:40): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- syntax error: SyntaxError: unterminated string literal (detected at line 5) (<generated>, line 5)

- **#69** (attempt 2, fireworks, 2026-08-15 18:41): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#70** (attempt 1, mistral, 2026-08-15 18:41): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 2, mistral, 2026-08-15 18:41): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#71** (attempt 1, fireworks, 2026-08-15 18:41): `kage calendar queue` — structural check on a non-empty queue after #65 **[safe] -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#71** (attempt 2, fireworks, 2026-08-15 18:42): `kage calendar queue` — structural check on a non-empty queue after #65 **[safe] -- syntax error: SyntaxError: expected ':' (<generated>, line 14)

- **#72** (attempt 1, mistral, 2026-08-15 18:42): `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.ap -- syntax error: SyntaxError: unterminated string literal (detected at line 141) (<generated>, line 141)

- **#18** (attempt 1, mistral, 2026-08-15 18:43): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#18** (attempt 2, mistral, 2026-08-15 18:43): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#19** (attempt 1, fireworks, 2026-08-15 18:43): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#19** (attempt 2, fireworks, 2026-08-15 18:43): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 7) (<generated>, line 7)

- **#20** (attempt 1, mistral, 2026-08-15 18:43): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 2, mistral, 2026-08-15 18:43): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#21** (attempt 1, fireworks, 2026-08-15 18:44): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 5) (<generated>, line 5)

- **#21** (attempt 2, fireworks, 2026-08-15 18:44): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- syntax error: SyntaxError: invalid syntax (<generated>, line 5)

- **#23** (attempt 1, fireworks, 2026-08-15 18:45): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 2) (<generated>, line 2)

- **#23** (attempt 2, fireworks, 2026-08-15 18:45): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#29** (attempt 1, fireworks, 2026-08-15 18:45): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 5) (<generated>, line 5)

- **#29** (attempt 2, fireworks, 2026-08-15 18:46): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- syntax error: SyntaxError: '(' was never closed (<generated>, line 2)

- **#31** (attempt 1, fireworks, 2026-08-15 18:46): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 16) (<generated>, line 16)

- **#31** (attempt 2, fireworks, 2026-08-15 18:46): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 13) (<generated>, line 13)

- **#33** (attempt 1, fireworks, 2026-08-15 18:47): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#33** (attempt 2, fireworks, 2026-08-15 18:47): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` **[safe]** -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#37** (attempt 1, fireworks, 2026-08-15 18:47): `kage ask --cloud --provider "" "what is 2+2"` — empty provider string **[safe]* -- syntax error: SyntaxError: unmatched ')' (<generated>, line 5)

- **#37** (attempt 2, fireworks, 2026-08-15 18:48): `kage ask --cloud --provider "" "what is 2+2"` — empty provider string **[safe]* -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#39** (attempt 1, fireworks, 2026-08-15 18:48): `kage ask --identity <a read-only identity, if any configured>` — write never le -- syntax error: SyntaxError: invalid character '—' (U+2014) (<generated>, line 1)

- **#39** (attempt 2, fireworks, 2026-08-15 18:48): `kage ask --identity <a read-only identity, if any configured>` — write never le -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#41** (attempt 1, fireworks, 2026-08-15 18:49): Same note, `kage ask --project kage-wall-test-b "wall-test-a"` — NOT visible (th -- syntax error: SyntaxError: unterminated string literal (detected at line 8) (<generated>, line 8)

- **#41** (attempt 2, fireworks, 2026-08-15 18:49): Same note, `kage ask --project kage-wall-test-b "wall-test-a"` — NOT visible (th -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#42** (attempt 1, mistral, 2026-08-15 18:49): `kage list --project kage-wall-test-a` — boundary: a project with exactly one no -- non-zero exit (1). stderr: 

- **#43** (attempt 1, fireworks, 2026-08-15 18:50): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- syntax error: SyntaxError: invalid character '—' (U+2014) (<generated>, line 1)

- **#43** (attempt 2, fireworks, 2026-08-15 18:50): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#44** (attempt 1, mistral, 2026-08-15 18:50): `kage where` after `kage use <identity> <project>` — state-transition round trip -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#44** (attempt 2, mistral, 2026-08-15 18:50): `kage where` after `kage use <identity> <project>` — state-transition round trip -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#46** (attempt 1, mistral, 2026-08-15 18:51): `kage identity show <a canonical identity>` vs `kage identity show <a label alia -- non-zero exit (1). stderr: 

- **#46** (attempt 2, mistral, 2026-08-15 18:51): `kage identity show <a canonical identity>` vs `kage identity show <a label alia -- non-zero exit (1). stderr: 

- **#47** (attempt 1, fireworks, 2026-08-15 18:51): `kage identity list` — structural check, every entry has the fields the CLI is s -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#47** (attempt 2, fireworks, 2026-08-15 18:51): `kage identity list` — structural check, every entry has the fields the CLI is s -- syntax error: SyntaxError: unterminated f-string literal (detected at line 6) (<generated>, line 6)

- **#48** (attempt 1, mistral, 2026-08-15 18:52): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_48.py", line 35, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_48.py", line 11, in main
    assert r1.returncode == 0 and "Saved" in r1.stdout, (r1

- **#48** (attempt 2, mistral, 2026-08-15 18:52): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#49** (attempt 1, fireworks, 2026-08-15 18:52): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#49** (attempt 2, fireworks, 2026-08-15 18:52): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#50** (attempt 1, mistral, 2026-08-15 18:53): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 61, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 46, in main
    code, out, err = run_kage(["remember", note_path], inpu

- **#50** (attempt 2, mistral, 2026-08-15 18:53): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 54, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 41, in main
    cursor.execute("SELECT COUNT(*) FROM memory_fts")
    ~

- **#51** (attempt 1, fireworks, 2026-08-15 18:53): `kage remember` with emoji/unicode content — round-trips correctly through recal -- syntax error: SyntaxError: unterminated string literal (detected at line 9) (<generated>, line 9)

- **#51** (attempt 2, fireworks, 2026-08-15 18:53): `kage remember` with emoji/unicode content — round-trips correctly through recal -- syntax error: SyntaxError: unterminated string literal (detected at line 5) (<generated>, line 5)

- **#52** (attempt 1, mistral, 2026-08-15 18:54): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 21, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 11, in main
    subprocess.run(["kage", "remember", note_path], input="

- **#52** (attempt 2, mistral, 2026-08-15 18:54): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- non-zero exit (1). stderr: 

- **#53** (attempt 1, fireworks, 2026-08-15 18:54): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#53** (attempt 2, fireworks, 2026-08-15 18:54): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#54** (attempt 1, mistral, 2026-08-15 18:54): `kage remember` with no `--project` flag — confirm it lands in whatever the defa -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_54.py", line 24, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_54.py", line 8, in main
    subprocess.run(["kage", "remember", note_path], input="y

- **#55** (attempt 1, fireworks, 2026-08-15 18:55): `kage doctor` — every check name it prints resolves to a clear PASS or a FAIL wi -- syntax error: SyntaxError: invalid character '✔' (U+2714) (<generated>, line 3)

- **#55** (attempt 2, fireworks, 2026-08-15 18:55): `kage doctor` — every check name it prints resolves to a clear PASS or a FAIL wi -- syntax error: SyntaxError: invalid character '✔' (U+2714) (<generated>, line 1)

- **#57** (attempt 1, fireworks, 2026-08-15 18:56): `kage status` — every documented section actually appears in real output **[safe -- syntax error: SyntaxError: unterminated string literal (detected at line 11) (<generated>, line 11)

- **#57** (attempt 2, fireworks, 2026-08-15 18:56): `kage status` — every documented section actually appears in real output **[safe -- syntax error: SyntaxError: unterminated string literal (detected at line 11) (<generated>, line 11)

- **#58** (attempt 1, mistral, 2026-08-15 18:56): `kage status` immediately after a fresh `kage ask` call — does the "live resourc -- non-zero exit (1). stderr: 

- **#58** (attempt 2, mistral, 2026-08-15 18:56): `kage status` immediately after a fresh `kage ask` call — does the "live resourc -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_58.py", line 22, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_58.py", line 8, in main
    p1 = run_kage("ask", q, timeout=60)
TypeError: run_kage(

- **#60** (attempt 1, mistral, 2026-08-15 18:56): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- non-zero exit (1). stderr: 

- **#60** (attempt 2, mistral, 2026-08-15 18:56): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#61** (attempt 1, fireworks, 2026-08-15 18:57): `kage sensitive scan "no match here"` — negative case, confirms no false positiv -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#61** (attempt 2, fireworks, 2026-08-15 18:57): `kage sensitive scan "no match here"` — negative case, confirms no false positiv -- syntax error: SyntaxError: unterminated string literal (detected at line 9) (<generated>, line 9)

- **#62** (attempt 1, mistral, 2026-08-15 18:57): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- non-zero exit (1). stderr: 

- **#62** (attempt 2, mistral, 2026-08-15 18:57): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- non-zero exit (1). stderr: 

- **#63** (attempt 1, fireworks, 2026-08-15 18:58): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#63** (attempt 2, fireworks, 2026-08-15 18:58): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- syntax error: SyntaxError: unterminated string literal (detected at line 9) (<generated>, line 9)

- **#65** (attempt 1, fireworks, 2026-08-15 18:58): `kage calendar propose` with all required fields, a real future date — creates a -- syntax error: SyntaxError: invalid character '–' (U+2013) (<generated>, line 4)

- **#65** (attempt 2, fireworks, 2026-08-15 18:59): `kage calendar propose` with all required fields, a real future date — creates a -- syntax error: SyntaxError: unterminated string literal (detected at line 16) (<generated>, line 16)

- **#66** (attempt 1, mistral, 2026-08-15 18:59): `kage calendar propose` with a missing required field — error clarity **[safe]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#66** (attempt 2, mistral, 2026-08-15 18:59): `kage calendar propose` with a missing required field — error clarity **[safe]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#67** (attempt 1, fireworks, 2026-08-15 18:59): `kage calendar propose` with an invalid date format (garbage string) — error cla -- syntax error: SyntaxError: unterminated string literal (detected at line 7) (<generated>, line 7)

- **#67** (attempt 2, fireworks, 2026-08-15 19:00): `kage calendar propose` with an invalid date format (garbage string) — error cla -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#68** (attempt 1, mistral, 2026-08-15 19:00): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#68** (attempt 2, mistral, 2026-08-15 19:00): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#69** (attempt 1, fireworks, 2026-08-15 19:01): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#69** (attempt 2, fireworks, 2026-08-15 19:01): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#70** (attempt 1, mistral, 2026-08-15 19:01): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 2, mistral, 2026-08-15 19:01): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#71** (attempt 1, fireworks, 2026-08-15 19:01): `kage calendar queue` — structural check on a non-empty queue after #65 **[safe] -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#71** (attempt 2, fireworks, 2026-08-15 19:02): `kage calendar queue` — structural check on a non-empty queue after #65 **[safe] -- syntax error: SyntaxError: unterminated string literal (detected at line 3) (<generated>, line 3)

- **#72** (attempt 1, mistral, 2026-08-15 19:02): `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.ap -- non-zero exit (1). stderr: 

- **#73** (attempt 1, fireworks, 2026-08-15 19:02): **Do not automate `kage calendar approve` in a loop** — it creates a real calend -- syntax error: SyntaxError: unterminated string literal (detected at line 5) (<generated>, line 5)

- **#73** (attempt 2, fireworks, 2026-08-15 19:03): **Do not automate `kage calendar approve` in a loop** — it creates a real calend -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#76** (attempt 1, mistral, 2026-08-15 19:03): `kage librarian queue` — structural check on current (possibly empty) queue **[s -- non-zero exit (1). stderr: 

- **#76** (attempt 2, mistral, 2026-08-15 19:03): `kage librarian queue` — structural check on current (possibly empty) queue **[s -- non-zero exit (1). stderr: 

- **#77** (attempt 1, fireworks, 2026-08-15 19:03): `kage monitor status` — confirms one of the three documented states (`watching:  -- syntax error: SyntaxError: '{' was never closed (<generated>, line 21)

- **#77** (attempt 2, fireworks, 2026-08-15 19:04): `kage monitor status` — confirms one of the three documented states (`watching:  -- non-zero exit (1). stderr: 

- **#78** (attempt 1, mistral, 2026-08-15 19:04): `kage websearch status` — re-check against today's finding (SearXNG not running) -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#79** (attempt 1, fireworks, 2026-08-15 19:04): `kage monitor last` — structural check, handles "no digest yet" gracefully if ap -- syntax error: SyntaxError: '{' was never closed (<generated>, line 37)

- **#80** (attempt 1, mistral, 2026-08-15 19:05): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- non-zero exit (1). stderr: 

- **#80** (attempt 2, mistral, 2026-08-15 19:06): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- non-zero exit (1). stderr: 

- **#81** (attempt 2, mistral, 2026-08-15 19:22): A question matching both a `code` keyword and a `reasoning` keyword together — c -- non-zero exit (1). stderr: 

- **#82** (attempt 1, mistral, 2026-08-15 19:22): A question matching both `research` and `multimodal` keywords — confirm `researc -- non-zero exit (1). stderr: 

- **#82** (attempt 2, mistral, 2026-08-15 19:22): A question matching both `research` and `multimodal` keywords — confirm `researc -- non-zero exit (1). stderr: 

- **#83** (attempt 1, fireworks, 2026-08-15 19:23): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- syntax error: SyntaxError: invalid character '—' (U+2014) (<generated>, line 1)

- **#83** (attempt 2, fireworks, 2026-08-15 19:23): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- syntax error: SyntaxError: unterminated string literal (detected at line 1) (<generated>, line 1)

- **#84** (attempt 1, mistral, 2026-08-15 19:23): A question that could plausibly match two different arms' keyword lists at once  -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#84** (attempt 2, mistral, 2026-08-15 19:23): A question that could plausibly match two different arms' keyword lists at once  -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_84.py", line 18, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_84.py", line 7, in main
    p1 = subprocess.run(["kage", "remember", "-i", "dev", "-

- **#85** (attempt 1, fireworks, 2026-08-15 19:24): Run 5 real `kage ask --cloud` calls in a row — confirm exactly 5 new `outcome: d -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#85** (attempt 2, fireworks, 2026-08-15 19:24): Run 5 real `kage ask --cloud` calls in a row — confirm exactly 5 new `outcome: d -- syntax error: SyntaxError: unterminated string literal (detected at line 9) (<generated>, line 9)

- **#86** (attempt 1, mistral, 2026-08-15 19:25): A local-only `kage ask` (no `--cloud`, simple question) — confirm it writes NO c -- non-zero exit (1). stderr: 

- **#86** (attempt 2, mistral, 2026-08-15 19:25): A local-only `kage ask` (no `--cloud`, simple question) — confirm it writes NO c -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_86.py", line 21, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_86.py", line 11, in main
    subprocess.run(["kage", "remember", "test note"], input

- **#87** (attempt 1, fireworks, 2026-08-15 19:26): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- syntax error: SyntaxError: invalid character '–' (U+2013) (<generated>, line 3)

- **#18** (attempt 1, mistral, 2026-08-15 19:34): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#18** (attempt 2, mistral, 2026-08-15 19:34): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#19** (attempt 1, mistral, 2026-08-15 19:34): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#19** (attempt 2, mistral, 2026-08-15 19:35): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 1, mistral, 2026-08-15 19:35): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 2, mistral, 2026-08-15 19:35): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#21** (attempt 1, mistral, 2026-08-15 19:35): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#21** (attempt 2, mistral, 2026-08-15 19:35): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 1, mistral, 2026-08-15 19:35): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 2, mistral, 2026-08-15 19:35): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#29** (attempt 1, mistral, 2026-08-15 19:35): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#29** (attempt 2, mistral, 2026-08-15 19:35): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#31** (attempt 1, mistral, 2026-08-15 19:36): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#31** (attempt 2, mistral, 2026-08-15 19:36): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#33** (attempt 1, mistral, 2026-08-15 19:36): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#33** (attempt 2, mistral, 2026-08-15 19:36): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#37** (attempt 1, mistral, 2026-08-15 19:36): `kage ask --cloud --provider "" "what is 2+2"` — empty provider string **[safe]* -- non-zero exit (1). stderr: 

- **#37** (attempt 2, mistral, 2026-08-15 19:36): `kage ask --cloud --provider "" "what is 2+2"` — empty provider string **[safe]* -- non-zero exit (1). stderr: 

- **#43** (attempt 1, mistral, 2026-08-15 19:36): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- non-zero exit (1). stderr: 

- **#43** (attempt 2, mistral, 2026-08-15 19:37): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- non-zero exit (1). stderr: 

- **#44** (attempt 1, mistral, 2026-08-15 19:37): `kage where` after `kage use <identity> <project>` — state-transition round trip -- non-zero exit (1). stderr: 

- **#44** (attempt 2, mistral, 2026-08-15 19:37): `kage where` after `kage use <identity> <project>` — state-transition round trip -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#47** (attempt 1, mistral, 2026-08-15 19:37): `kage identity list` — structural check, every entry has the fields the CLI is s -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_47.py", line 24, in <module>
    entries.append({"id": id_, "name": name, "active": active == "true", "project_count": int(proj)})
                                                                     

- **#48** (attempt 1, mistral, 2026-08-15 19:37): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#48** (attempt 2, mistral, 2026-08-15 19:37): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#49** (attempt 1, mistral, 2026-08-15 19:37): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- non-zero exit (1). stderr: 

- **#49** (attempt 2, mistral, 2026-08-15 19:38): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- non-zero exit (1). stderr: 

- **#50** (attempt 1, mistral, 2026-08-15 19:38): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 33, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 11, in main
    subprocess.run(["kage", "init", "--path", tmpdir], inpu

- **#50** (attempt 2, mistral, 2026-08-15 19:38): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- syntax error: SyntaxError: invalid syntax (<generated>, line 1)

- **#51** (attempt 1, mistral, 2026-08-15 19:38): `kage remember` with emoji/unicode content — round-trips correctly through recal -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#51** (attempt 2, mistral, 2026-08-15 19:38): `kage remember` with emoji/unicode content — round-trips correctly through recal -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_51.py", line 30, in <module>
    test_emoji_roundtrip()
    ~~~~~~~~~~~~~~~~~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_51.py", line 11, in test_emoji_roundtrip
    subproc

- **#52** (attempt 1, mistral, 2026-08-15 19:38): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 63, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 35, in main
    remember_result = run_kage(["remember", test_file], inp

- **#52** (attempt 2, mistral, 2026-08-15 19:38): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- non-zero exit (1). stderr: 

- **#53** (attempt 1, mistral, 2026-08-15 19:38): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: Not a folder: /var/folders/0g/vrl8m8zx7jv06xcdms432sf00000gn/T/tmp_u74ads2/note.md
Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 36, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_5

- **#53** (attempt 2, mistral, 2026-08-15 19:38): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 29, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 14, in main
    subprocess.run(["kage", "import", str(md_file)], check=

- **#57** (attempt 1, mistral, 2026-08-15 19:39): `kage status` — every documented section actually appears in real output **[safe -- non-zero exit (1). stderr: 

- **#57** (attempt 2, mistral, 2026-08-15 19:39): `kage status` — every documented section actually appears in real output **[safe -- non-zero exit (1). stderr: 

- **#58** (attempt 1, mistral, 2026-08-15 19:40): `kage status` immediately after a fresh `kage ask` call — does the "live resourc -- non-zero exit (1). stderr: 

- **#58** (attempt 2, mistral, 2026-08-15 19:40): `kage status` immediately after a fresh `kage ask` call — does the "live resourc -- non-zero exit (1). stderr: 

- **#60** (attempt 1, mistral, 2026-08-15 19:40): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#60** (attempt 2, mistral, 2026-08-15 19:40): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#61** (attempt 1, mistral, 2026-08-15 19:40): `kage sensitive scan "no match here"` — negative case, confirms no false positiv -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#61** (attempt 2, mistral, 2026-08-15 19:40): `kage sensitive scan "no match here"` — negative case, confirms no false positiv -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#62** (attempt 1, mistral, 2026-08-15 19:40): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- non-zero exit (1). stderr: 

- **#62** (attempt 2, mistral, 2026-08-15 19:40): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- non-zero exit (1). stderr: 

- **#63** (attempt 1, mistral, 2026-08-15 19:41): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#63** (attempt 2, mistral, 2026-08-15 19:41): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#65** (attempt 1, mistral, 2026-08-15 19:41): `kage calendar propose` with all required fields, a real future date — creates a -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#65** (attempt 2, mistral, 2026-08-15 19:41): `kage calendar propose` with all required fields, a real future date — creates a -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#66** (attempt 1, mistral, 2026-08-15 19:41): `kage calendar propose` with a missing required field — error clarity **[safe]** -- non-zero exit (1). stderr: 

- **#67** (attempt 1, mistral, 2026-08-15 19:41): `kage calendar propose` with an invalid date format (garbage string) — error cla -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#67** (attempt 2, mistral, 2026-08-15 19:41): `kage calendar propose` with an invalid date format (garbage string) — error cla -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#68** (attempt 1, mistral, 2026-08-15 19:41): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#68** (attempt 2, mistral, 2026-08-15 19:41): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#69** (attempt 1, mistral, 2026-08-15 19:42): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#69** (attempt 2, mistral, 2026-08-15 19:42): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- non-zero exit (1). stderr: 

- **#70** (attempt 1, mistral, 2026-08-15 19:42): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 2, mistral, 2026-08-15 19:42): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#71** (attempt 1, mistral, 2026-08-15 19:42): `kage calendar queue` — structural check on a non-empty queue after #65 **[safe] -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#71** (attempt 2, mistral, 2026-08-15 19:42): `kage calendar queue` — structural check on a non-empty queue after #65 **[safe] -- non-zero exit (1). stderr: 

- **#73** (attempt 1, mistral, 2026-08-15 19:42): **Do not automate `kage calendar approve` in a loop** — it creates a real calend -- non-zero exit (1). stderr: 

- **#76** (attempt 1, mistral, 2026-08-15 19:42): `kage librarian queue` — structural check on current (possibly empty) queue **[s -- non-zero exit (1). stderr: 

- **#80** (attempt 1, mistral, 2026-08-15 19:43): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- non-zero exit (1). stderr: 

- **#80** (attempt 2, mistral, 2026-08-15 19:43): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- non-zero exit (1). stderr: 

- **#81** (attempt 1, mistral, 2026-08-15 19:43): A question matching both a `code` keyword and a `reasoning` keyword together — c -- non-zero exit (1). stderr: 

- **#81** (attempt 2, mistral, 2026-08-15 19:44): A question matching both a `code` keyword and a `reasoning` keyword together — c -- non-zero exit (1). stderr: 

- **#82** (attempt 1, mistral, 2026-08-15 19:44): A question matching both `research` and `multimodal` keywords — confirm `researc -- non-zero exit (1). stderr: 

- **#82** (attempt 2, mistral, 2026-08-15 19:44): A question matching both `research` and `multimodal` keywords — confirm `researc -- non-zero exit (1). stderr: 

- **#83** (attempt 1, mistral, 2026-08-15 19:45): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- non-zero exit (1). stderr: 

- **#83** (attempt 2, mistral, 2026-08-15 19:46): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- non-zero exit (1). stderr: 

- **#84** (attempt 1, mistral, 2026-08-15 19:46): A question that could plausibly match two different arms' keyword lists at once  -- non-zero exit (1). stderr: 

- **#84** (attempt 2, mistral, 2026-08-15 19:46): A question that could plausibly match two different arms' keyword lists at once  -- non-zero exit (1). stderr: 

- **#85** (attempt 1, mistral, 2026-08-15 19:46): Run 5 real `kage ask --cloud` calls in a row — confirm exactly 5 new `outcome: d -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_85.py", line 23, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_85.py", line 16, in main
    run_kage_ask_cloud(q)
    ~~~~~~~~~~~~~~~~~~^^^
  File 

- **#85** (attempt 2, mistral, 2026-08-15 19:46): Run 5 real `kage ask --cloud` calls in a row — confirm exactly 5 new `outcome: d -- non-zero exit (1). stderr: 

- **#86** (attempt 1, mistral, 2026-08-15 19:46): A local-only `kage ask` (no `--cloud`, simple question) — confirm it writes NO c -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_86.py", line 43, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_86.py", line 23, in main
    subprocess.run(["kage", "init"], input="y\n", timeout=6

- **#86** (attempt 2, mistral, 2026-08-15 19:46): A local-only `kage ask` (no `--cloud`, simple question) — confirm it writes NO c -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_86.py", line 34, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_86.py", line 5, in main
    subprocess.run(["kage", "init"], input="y\n", timeout=60

- **#87** (attempt 1, mistral, 2026-08-15 19:47): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- non-zero exit (1). stderr: 

- **#87** (attempt 2, mistral, 2026-08-15 19:47): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- non-zero exit (1). stderr: 

- **#88** (attempt 1, mistral, 2026-08-15 19:47): `kage reindex` run twice in a row with nothing changed — second run doesn't dupl -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: Usage: kage use [OPTIONS] [CONTEXT]
Try 'kage use --help' for help.
╭─ Error ──────────────────────────────────────────────────────────────────────╮
│ No such option: --project                                                    │
╰─────────────────────────────────────────────────────────────────────

- **#88** (attempt 2, mistral, 2026-08-15 19:47): `kage reindex` run twice in a row with nothing changed — second run doesn't dupl -- non-zero exit (1). stderr: 

- **#89** (attempt 1, mistral, 2026-08-15 19:48): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- non-zero exit (1). stderr: 

- **#89** (attempt 2, mistral, 2026-08-15 19:49): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 23, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 12, in main
    run(["kage", "reindex", "--force"])
    ~~~^^^^^^^^^^^^

- **#90** (attempt 1, mistral, 2026-08-15 19:49): `kage_status` MCP tool — matches `kage status`'s CLI output in substance **[safe -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#94** (attempt 1, mistral, 2026-08-15 19:50): `kage ask` with a question in a non-English language (confirm no crash, even if  -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_94.py", line 25, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_94.py", line 13, in main
    code, out, err = run_kage_ask("¿Qué es la capital de Es

- **#94** (attempt 2, mistral, 2026-08-15 19:50): `kage ask` with a question in a non-English language (confirm no crash, even if  -- non-zero exit (1). stderr: 

- **#95** (attempt 1, mistral, 2026-08-15 19:50): `kage ask` with `--limit` given a non-integer string (`--limit abc`) — typer's o -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#95** (attempt 2, mistral, 2026-08-15 19:50): `kage ask` with `--limit` given a non-integer string (`--limit abc`) — typer's o -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#97** (attempt 1, mistral, 2026-08-15 19:51): Two `kage ask --auto` calls issued concurrently (background both) — no shared-st -- non-zero exit (1). stderr: Exception in thread Thread-1 (<lambda>):
Traceback (most recent call last):
  File "/opt/homebrew/Cellar/python@3.14/3.14.5/Frameworks/Python.framework/Versions/3.14/lib/python3.14/threading.py", line 1082, in _bootstrap_inner
    self._context.run(self.run)
    ~~~~~~~~~~~~~~~~~^^^^^^^^^^
  File "/

- **#97** (attempt 2, mistral, 2026-08-15 19:51): Two `kage ask --auto` calls issued concurrently (background both) — no shared-st -- non-zero exit (1). stderr: Exception in thread Thread-1 (worker):
Exception in thread Thread-2 (worker):
Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_97.py", line 8, in worker
    p = run_kage(["ask", "--auto", q])
  File "/Users/mokashi/Projects/kage/scripts/probes/probe

- **#100** (attempt 1, mistral, 2026-08-15 19:52): `kage --help` and every subcommand's own `--help` — confirm none crash and none  -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#100** (attempt 2, mistral, 2026-08-15 19:52): `kage --help` and every subcommand's own `--help` — confirm none crash and none  -- non-zero exit (1). stderr: 

- **#101** (attempt 1, mistral, 2026-08-15 19:52): `kage arm auth` — structural check, no crash on a no-op/dry path if one exists * -- non-zero exit (1). stderr: 

- **#101** (attempt 2, mistral, 2026-08-15 19:52): `kage arm auth` — structural check, no crash on a no-op/dry path if one exists * -- non-zero exit (1). stderr: 

- **#102** (attempt 1, mistral, 2026-08-15 19:52): `kage migrate` in a throwaway `KAGE_HOME` copy of a pre-migration-shaped DB, if  -- non-zero exit (1). stderr: 

- **#18** (attempt 1, mistral, 2026-08-15 19:54): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#18** (attempt 2, mistral, 2026-08-15 19:54): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#19** (attempt 1, mistral, 2026-08-15 19:54): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#19** (attempt 2, mistral, 2026-08-15 19:54): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 1, mistral, 2026-08-15 19:54): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 2, mistral, 2026-08-15 19:54): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#21** (attempt 1, mistral, 2026-08-15 19:54): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#21** (attempt 2, mistral, 2026-08-15 19:54): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 1, mistral, 2026-08-15 19:54): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 2, mistral, 2026-08-15 19:54): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#29** (attempt 1, mistral, 2026-08-15 19:55): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#29** (attempt 2, mistral, 2026-08-15 19:55): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#33** (attempt 1, mistral, 2026-08-15 19:55): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#33** (attempt 2, mistral, 2026-08-15 19:55): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#37** (attempt 1, mistral, 2026-08-15 19:55): `kage ask --cloud --provider "" "what is 2+2"` — empty provider string **[safe]* -- non-zero exit (1). stderr: 

- **#37** (attempt 2, mistral, 2026-08-15 19:55): `kage ask --cloud --provider "" "what is 2+2"` — empty provider string **[safe]* -- non-zero exit (1). stderr: 

- **#43** (attempt 1, mistral, 2026-08-15 19:55): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- non-zero exit (1). stderr: 

- **#43** (attempt 2, mistral, 2026-08-15 19:55): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- non-zero exit (1). stderr: 

- **#44** (attempt 1, mistral, 2026-08-15 19:56): `kage where` after `kage use <identity> <project>` — state-transition round trip -- non-zero exit (1). stderr: 

- **#44** (attempt 2, mistral, 2026-08-15 19:56): `kage where` after `kage use <identity> <project>` — state-transition round trip -- non-zero exit (1). stderr: 

- **#48** (attempt 1, mistral, 2026-08-15 19:56): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#48** (attempt 2, mistral, 2026-08-15 19:56): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#49** (attempt 1, mistral, 2026-08-15 19:56): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- non-zero exit (1). stderr: 

- **#49** (attempt 2, mistral, 2026-08-15 19:56): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- non-zero exit (1). stderr: 

- **#50** (attempt 1, mistral, 2026-08-15 19:56): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 50, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 23, in main
    subprocess.run(
    ~~~~~~~~~~~~~~^
        ["kage", "r

- **#50** (attempt 2, mistral, 2026-08-15 19:56): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: 

- **#51** (attempt 1, mistral, 2026-08-15 19:56): `kage remember` with emoji/unicode content — round-trips correctly through recal -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#51** (attempt 2, mistral, 2026-08-15 19:57): `kage remember` with emoji/unicode content — round-trips correctly through recal -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_51.py", line 25, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_51.py", line 10, in main
    subprocess.run(["kage", "remember", temp_path], input="

- **#52** (attempt 1, mistral, 2026-08-15 19:57): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 17, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 9, in main
    subprocess.run(["kage", "remember", note_path], input="y

- **#52** (attempt 2, mistral, 2026-08-15 19:57): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 33, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 21, in main
    subprocess.run(["kage", "remember", note_path], input="

- **#53** (attempt 1, mistral, 2026-08-15 19:57): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: 

- **#53** (attempt 2, mistral, 2026-08-15 19:57): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 40, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 16, in main
    r1 = subprocess.run(["kage", "import", md_path], input=

- **#57** (attempt 1, mistral, 2026-08-15 19:57): `kage status` — every documented section actually appears in real output **[safe -- non-zero exit (1). stderr: 

- **#57** (attempt 2, mistral, 2026-08-15 19:57): `kage status` — every documented section actually appears in real output **[safe -- non-zero exit (1). stderr: 

- **#58** (attempt 1, mistral, 2026-08-15 19:57): `kage status` immediately after a fresh `kage ask` call — does the "live resourc -- non-zero exit (1). stderr: 

- **#58** (attempt 2, mistral, 2026-08-15 19:57): `kage status` immediately after a fresh `kage ask` call — does the "live resourc -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_58.py", line 33, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_58.py", line 6, in main
    subprocess.run(["kage", "init"], input="y\n", timeout=60

- **#60** (attempt 1, mistral, 2026-08-15 19:58): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#60** (attempt 2, mistral, 2026-08-15 19:58): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#61** (attempt 1, mistral, 2026-08-15 19:58): `kage sensitive scan "no match here"` — negative case, confirms no false positiv -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#62** (attempt 1, mistral, 2026-08-15 19:58): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- non-zero exit (1). stderr: 

- **#62** (attempt 2, mistral, 2026-08-15 19:58): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- non-zero exit (1). stderr: 

- **#63** (attempt 1, mistral, 2026-08-15 19:58): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#63** (attempt 2, mistral, 2026-08-15 19:59): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#65** (attempt 1, mistral, 2026-08-15 19:59): `kage calendar propose` with all required fields, a real future date — creates a -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#65** (attempt 2, mistral, 2026-08-15 19:59): `kage calendar propose` with all required fields, a real future date — creates a -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#67** (attempt 1, mistral, 2026-08-15 19:59): `kage calendar propose` with an invalid date format (garbage string) — error cla -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#68** (attempt 1, mistral, 2026-08-15 19:59): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#68** (attempt 2, mistral, 2026-08-15 19:59): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#69** (attempt 1, mistral, 2026-08-15 19:59): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#69** (attempt 2, mistral, 2026-08-15 19:59): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 1, mistral, 2026-08-15 19:59): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 2, mistral, 2026-08-15 20:00): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#80** (attempt 1, mistral, 2026-08-15 20:00): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- non-zero exit (1). stderr: 

- **#80** (attempt 2, mistral, 2026-08-15 20:01): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- non-zero exit (1). stderr: 

- **#81** (attempt 1, mistral, 2026-08-15 20:01): A question matching both a `code` keyword and a `reasoning` keyword together — c -- non-zero exit (1). stderr: 

- **#81** (attempt 2, mistral, 2026-08-15 20:01): A question matching both a `code` keyword and a `reasoning` keyword together — c -- non-zero exit (1). stderr: 

- **#82** (attempt 1, mistral, 2026-08-15 20:01): A question matching both `research` and `multimodal` keywords — confirm `researc -- non-zero exit (1). stderr: 

- **#82** (attempt 2, mistral, 2026-08-15 20:01): A question matching both `research` and `multimodal` keywords — confirm `researc -- non-zero exit (1). stderr: 

- **#83** (attempt 1, mistral, 2026-08-15 20:02): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- non-zero exit (1). stderr: 

- **#83** (attempt 2, mistral, 2026-08-15 20:03): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- non-zero exit (1). stderr: 

- **#84** (attempt 1, mistral, 2026-08-15 20:03): A question that could plausibly match two different arms' keyword lists at once  -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_84.py", line 30, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_84.py", line 24, in main
    "verdict": "pass" if all(s["ok"] for s in v["steps"]) e

- **#84** (attempt 2, mistral, 2026-08-15 20:03): A question that could plausibly match two different arms' keyword lists at once  -- non-zero exit (1). stderr: 

- **#85** (attempt 1, mistral, 2026-08-15 20:03): Run 5 real `kage ask --cloud` calls in a row — confirm exactly 5 new `outcome: d -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_85.py", line 39, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_85.py", line 19, in main
    subprocess.run(["kage", "ask", "--cloud", q], input="y\

- **#85** (attempt 2, mistral, 2026-08-15 20:03): Run 5 real `kage ask --cloud` calls in a row — confirm exactly 5 new `outcome: d -- non-zero exit (1). stderr: 

- **#86** (attempt 1, mistral, 2026-08-15 20:04): A local-only `kage ask` (no `--cloud`, simple question) — confirm it writes NO c -- non-zero exit (1). stderr: 

- **#87** (attempt 1, mistral, 2026-08-15 20:05): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- non-zero exit (1). stderr: 

- **#87** (attempt 2, mistral, 2026-08-15 20:05): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- non-zero exit (1). stderr: 

- **#88** (attempt 1, mistral, 2026-08-15 20:05): `kage reindex` run twice in a row with nothing changed — second run doesn't dupl -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_88.py", line 43, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_88.py", line 22, in main
    subprocess.run(["kage", "remember", str(md_file)], inpu

- **#88** (attempt 2, mistral, 2026-08-15 20:05): `kage reindex` run twice in a row with nothing changed — second run doesn't dupl -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_88.py", line 15, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_88.py", line 7, in main
    subprocess.run(["kage", "remember", str(md_file)], input

- **#89** (attempt 1, mistral, 2026-08-15 20:05): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 58, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 29, in main
    subprocess.run(["kage", "remember", str(note_file)], in

- **#89** (attempt 2, mistral, 2026-08-15 20:05): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 33, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 13, in main
    subprocess.run(["kage", "remember", str(note_file)], in

- **#94** (attempt 1, mistral, 2026-08-15 20:07): `kage ask` with a question in a non-English language (confirm no crash, even if  -- non-zero exit (1). stderr: 

- **#94** (attempt 2, mistral, 2026-08-15 20:07): `kage ask` with a question in a non-English language (confirm no crash, even if  -- non-zero exit (1). stderr: 

- **#101** (attempt 1, mistral, 2026-08-15 20:07): `kage arm auth` — structural check, no crash on a no-op/dry path if one exists * -- non-zero exit (1). stderr: 

- **#101** (attempt 2, mistral, 2026-08-15 20:07): `kage arm auth` — structural check, no crash on a no-op/dry path if one exists * -- non-zero exit (1). stderr: 

- **#18** (attempt 1, mistral, 2026-08-15 20:13): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#18** (attempt 2, mistral, 2026-08-15 20:13): `kage ask --cloud --provider openrouter-free "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#19** (attempt 2, mistral, 2026-08-15 20:14): `kage ask --cloud --provider openrouter-reason "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 1, mistral, 2026-08-15 20:14): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#20** (attempt 2, mistral, 2026-08-15 20:14): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#21** (attempt 2, mistral, 2026-08-15 20:14): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 2, mistral, 2026-08-15 20:14): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#29** (attempt 2, mistral, 2026-08-15 20:14): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#33** (attempt 2, mistral, 2026-08-15 20:15): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#37** (attempt 2, mistral, 2026-08-15 20:15): `kage ask --cloud --provider "" "what is 2+2"` — empty provider string **[safe]* -- non-zero exit (1). stderr: 

- **#43** (attempt 2, mistral, 2026-08-15 20:15): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- non-zero exit (1). stderr: 

- **#44** (attempt 1, mistral, 2026-08-15 20:15): `kage where` after `kage use <identity> <project>` — state-transition round trip -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#44** (attempt 2, mistral, 2026-08-15 20:15): `kage where` after `kage use <identity> <project>` — state-transition round trip -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#48** (attempt 1, mistral, 2026-08-15 20:15): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#48** (attempt 2, mistral, 2026-08-15 20:16): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#49** (attempt 2, mistral, 2026-08-15 20:16): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- non-zero exit (1). stderr: 

- **#50** (attempt 1, mistral, 2026-08-15 20:16): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 31, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 7, in main
    subprocess.run(["kage", "init", "--path", tmpdir], check

- **#50** (attempt 2, mistral, 2026-08-15 20:16): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 19, in <module>
    if __name__=="__main__":main()
                            ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 5, in main
    subproce

- **#51** (attempt 2, mistral, 2026-08-15 20:16): `kage remember` with emoji/unicode content — round-trips correctly through recal -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: Usage: kage forget [OPTIONS] IDENT
Try 'kage forget --help' for help.
╭─ Error ──────────────────────────────────────────────────────────────────────╮
│ No such option: --id                                                         │
╰───────────────────────────────────────────────────────────────────

- **#52** (attempt 1, mistral, 2026-08-15 20:16): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- non-zero exit (1). stderr: 

- **#52** (attempt 2, mistral, 2026-08-15 20:17): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- non-zero exit (1). stderr: 

- **#53** (attempt 2, mistral, 2026-08-15 20:17): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: 

- **#57** (attempt 2, mistral, 2026-08-15 20:17): `kage status` — every documented section actually appears in real output **[safe -- non-zero exit (1). stderr: 

- **#60** (attempt 1, mistral, 2026-08-15 20:18): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#60** (attempt 2, mistral, 2026-08-15 20:18): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#62** (attempt 1, mistral, 2026-08-15 20:18): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- non-zero exit (1). stderr: 

- **#62** (attempt 2, mistral, 2026-08-15 20:19): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- non-zero exit (1). stderr: 

- **#63** (attempt 2, mistral, 2026-08-15 20:19): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#65** (attempt 2, mistral, 2026-08-15 20:19): `kage calendar propose` with all required fields, a real future date — creates a -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#68** (attempt 1, mistral, 2026-08-15 20:19): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#68** (attempt 2, mistral, 2026-08-15 20:19): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#69** (attempt 2, mistral, 2026-08-15 20:19): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 1, mistral, 2026-08-15 20:19): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 2, mistral, 2026-08-15 20:20): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#80** (attempt 1, mistral, 2026-08-15 20:20): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- non-zero exit (1). stderr: 

- **#80** (attempt 2, mistral, 2026-08-15 20:20): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- non-zero exit (1). stderr: 

- **#82** (attempt 1, mistral, 2026-08-15 20:20): A question matching both `research` and `multimodal` keywords — confirm `researc -- non-zero exit (1). stderr: 

- **#82** (attempt 2, mistral, 2026-08-15 20:21): A question matching both `research` and `multimodal` keywords — confirm `researc -- non-zero exit (1). stderr: 

- **#83** (attempt 2, mistral, 2026-08-15 20:21): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- non-zero exit (1). stderr: 

- **#84** (attempt 1, mistral, 2026-08-15 20:21): A question that could plausibly match two different arms' keyword lists at once  -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_84.py", line 42, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_84.py", line 21, in main
    result = run_kage_ask(["--cloud", "--always-ask", quest

- **#84** (attempt 2, mistral, 2026-08-15 20:22): A question that could plausibly match two different arms' keyword lists at once  -- non-zero exit (1). stderr: 

- **#87** (attempt 2, mistral, 2026-08-15 20:22): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- non-zero exit (1). stderr: 

- **#89** (attempt 2, mistral, 2026-08-15 20:23): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- non-zero exit (1). stderr: 

- **#20** (attempt 1, mistral, 2026-08-16 11:30): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 2, mistral, 2026-08-16 11:30): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#21** (attempt 1, openrouter-free, 2026-08-16 11:30): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#21** (attempt 2, openrouter-free, 2026-08-16 11:30): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 1, openrouter-reason, 2026-08-16 11:31): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 2, openrouter-reason, 2026-08-16 11:31): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#29** (attempt 2, mistral, 2026-08-16 11:31): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#43** (attempt 1, openrouter-reason, 2026-08-16 11:33): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#43** (attempt 2, openrouter-reason, 2026-08-16 11:33): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- syntax error: SyntaxError: unterminated string literal (detected at line 30) (<generated>, line 30)

- **#44** (attempt 2, mistral, 2026-08-16 11:33): `kage where` after `kage use <identity> <project>` — state-transition round trip -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#48** (attempt 1, openrouter-reason, 2026-08-16 11:34): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_48.py", line 9, in <module>
    r = run(["kage", "remember", "roundtrip-test-1"], input="y\n")
TypeError: run() got an unexpected keyword argument 'input'


- **#48** (attempt 2, openrouter-reason, 2026-08-16 11:34): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#49** (attempt 2, mistral, 2026-08-16 11:34): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- syntax error: SyntaxError: unmatched ')' (<generated>, line 25)

- **#50** (attempt 1, mistral, 2026-08-16 11:35): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 31, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 7, in main
    with tempfile.TickTock(60):
         ^^^^^^^^^^^^^^^^^
A

- **#50** (attempt 2, mistral, 2026-08-16 11:35): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 49, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 18, in main
    subprocess.run(["kage", "remember", note_path], input="

- **#51** (attempt 1, openrouter-free, 2026-08-16 11:35): `kage remember` with emoji/unicode content — round-trips correctly through recal -- syntax error: SyntaxError: invalid syntax (<generated>, line 1)

- **#51** (attempt 2, openrouter-free, 2026-08-16 11:36): `kage remember` with emoji/unicode content — round-trips correctly through recal -- generation failed (no response from provider)

- **#52** (attempt 2, openrouter-reason, 2026-08-16 11:38): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 30, in <module>
    verdict = main()
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 10, in main
    if run(["kage", "init"], env=env).returncode != 0:
     

- **#53** (attempt 1, openrouter-reason, 2026-08-16 11:38): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: 

- **#53** (attempt 2, openrouter-reason, 2026-08-16 11:38): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: 

- **#57** (attempt 2, openrouter-reason, 2026-08-16 11:39): `kage status` — every documented section actually appears in real output **[safe -- non-zero exit (1). stderr: 

- **#60** (attempt 1, mistral, 2026-08-16 11:39): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#60** (attempt 2, mistral, 2026-08-16 11:39): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#62** (attempt 1, openrouter-fast, 2026-08-16 11:40): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- non-zero exit (1). stderr: 

- **#62** (attempt 2, openrouter-fast, 2026-08-16 11:40): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- generation failed (no response from provider)

- **#63** (attempt 1, openrouter-reason, 2026-08-16 11:40): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- non-zero exit (1). stderr: 

- **#63** (attempt 2, openrouter-reason, 2026-08-16 11:40): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#65** (attempt 1, mistral, 2026-08-16 11:40): `kage calendar propose` with all required fields, a real future date — creates a -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#65** (attempt 2, mistral, 2026-08-16 11:41): `kage calendar propose` with all required fields, a real future date — creates a -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#68** (attempt 1, openrouter-reason, 2026-08-16 11:41): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_68.py", line 8, in <module>
    r = run(["kage", "init"], cwd=td, env=env)
TypeError: run() got an unexpected keyword argument 'env'


- **#68** (attempt 2, openrouter-reason, 2026-08-16 11:41): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- non-zero exit (1). stderr: 

- **#69** (attempt 2, mistral, 2026-08-16 11:41): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 1, mistral, 2026-08-16 11:41): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 2, mistral, 2026-08-16 11:41): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#80** (attempt 1, mistral, 2026-08-16 11:42): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- non-zero exit (1). stderr: 

- **#80** (attempt 2, mistral, 2026-08-16 11:44): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- execution timed out after 90s

- **#82** (attempt 2, openrouter-reason, 2026-08-16 11:45): A question matching both `research` and `multimodal` keywords — confirm `researc -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_82.py", line 19, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_82.py", line 10, in main
    run(["kage", "remember", "research note about transform

- **#83** (attempt 2, gemini, 2026-08-16 11:54): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- generation failed (no response from provider)

- **#84** (attempt 2, mistral, 2026-08-16 11:54): A question that could plausibly match two different arms' keyword lists at once  -- non-zero exit (1). stderr: 

- **#87** (attempt 2, openrouter-reason, 2026-08-16 11:54): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_87.py", line 75, in <module>
    sys.exit(main())
             ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_87.py", line 13, in main
    r = run(["kage", "init"], env=env)
T

- **#89** (attempt 2, mistral, 2026-08-16 11:55): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- non-zero exit (1). stderr: 

- **#20** (attempt 1, mistral, 2026-08-17 16:57): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 2, mistral, 2026-08-17 16:57): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#21** (attempt 1, openrouter-free, 2026-08-17 16:57): `kage ask --cloud --provider openrouter-fast "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 1, openrouter-reason, 2026-08-17 16:58): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 2, openrouter-reason, 2026-08-17 16:58): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#29** (attempt 1, gemini, 2026-08-17 17:00): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#43** (attempt 1, openrouter-reason, 2026-08-17 17:00): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#43** (attempt 2, openrouter-reason, 2026-08-17 17:01): `kage list --project <a project with zero notes>` — empty result set **[safe]** -- non-zero exit (1). stderr: 

- **#44** (attempt 1, gemini, 2026-08-17 17:01): `kage where` after `kage use <identity> <project>` — state-transition round trip -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#44** (attempt 2, gemini, 2026-08-17 17:01): `kage where` after `kage use <identity> <project>` — state-transition round trip -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#48** (attempt 1, openrouter-reason, 2026-08-17 17:02): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#48** (attempt 2, openrouter-reason, 2026-08-17 17:02): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#49** (attempt 1, gemini, 2026-08-17 17:03): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- non-zero exit (1). stderr: 

- **#49** (attempt 2, gemini, 2026-08-17 17:03): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- non-zero exit (1). stderr: 

- **#50** (attempt 1, mistral, 2026-08-17 17:03): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: Usage: kage init [OPTIONS]
Try 'kage init --help' for help.
╭─ Error ──────────────────────────────────────────────────────────────────────╮
│ No such option: --path                                                       │
╰─────────────────────────────────────────────────────────────────────────────

- **#50** (attempt 2, mistral, 2026-08-17 17:04): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 43, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 13, in main
    subprocess.run(["kage", "init"], check=True, input="y\n

- **#51** (attempt 1, openrouter-free, 2026-08-17 17:04): `kage remember` with emoji/unicode content — round-trips correctly through recal -- syntax error: SyntaxError: unterminated string literal (detected at line 21) (<generated>, line 21)

- **#51** (attempt 2, openrouter-free, 2026-08-17 17:05): `kage remember` with emoji/unicode content — round-trips correctly through recal -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#52** (attempt 2, openrouter-reason, 2026-08-17 17:06): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 20, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 9, in main
    run(["kage", "init"], env=env, input_data="y\n")
    ~~~

- **#53** (attempt 1, openrouter-reason, 2026-08-17 17:06): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: 

- **#53** (attempt 2, openrouter-reason, 2026-08-17 17:07): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 29, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 13, in main
    run(["kage", "init"], input="y\n")
    ~~~^^^^^^^^^^^^^

- **#57** (attempt 2, openrouter-reason, 2026-08-17 17:07): `kage status` — every documented section actually appears in real output **[safe -- non-zero exit (1). stderr: 

- **#60** (attempt 1, mistral, 2026-08-17 17:07): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#60** (attempt 2, mistral, 2026-08-17 17:07): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#62** (attempt 1, openrouter-fast, 2026-08-17 17:08): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass

- **#62** (attempt 2, openrouter-fast, 2026-08-17 17:09): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- non-zero exit (1). stderr: 

- **#63** (attempt 1, openrouter-reason, 2026-08-17 17:10): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#63** (attempt 2, openrouter-reason, 2026-08-17 17:10): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_63.py", line 51, in <module>
    sys.exit(main())
             ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_63.py", line 16, in main
    r = run(["kage", "allow", "add", tes

- **#65** (attempt 1, mistral, 2026-08-17 17:10): `kage calendar propose` with all required fields, a real future date — creates a -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#65** (attempt 2, mistral, 2026-08-17 17:10): `kage calendar propose` with all required fields, a real future date — creates a -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: /Users/mokashi/Projects/kage/scripts/probes/probe_target_65.py:4: DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in a future version. Use timezone-aware objects to represent datetimes in UTC: datetime.datetime.now(datetime.UTC).
  date = (datetime.datetime.utc

- **#68** (attempt 1, openrouter-reason, 2026-08-17 17:11): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_68.py", line 55, in <module>
    sys.exit(main())
             ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_68.py", line 9, in main
    init = run(["kage", "init"], env=env)

- **#68** (attempt 2, openrouter-reason, 2026-08-17 17:12): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#69** (attempt 1, gemini, 2026-08-17 17:12): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#69** (attempt 2, gemini, 2026-08-17 17:12): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 1, mistral, 2026-08-17 17:13): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 2, mistral, 2026-08-17 17:13): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#80** (attempt 1, mistral, 2026-08-17 17:14): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- execution timed out after 90s

- **#80** (attempt 2, mistral, 2026-08-17 17:15): One script sweeping **every keyword** in `router.py`'s `_CLASSIFY_RULES` (all ~3 -- non-zero exit (1). stderr: 

- **#82** (attempt 2, openrouter-reason, 2026-08-17 18:00): A question matching both `research` and `multimodal` keywords — confirm `researc -- generation failed (no response from provider)

- **#83** (attempt 2, gemini, 2026-08-17 21:17): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- generation failed (no response from provider)

- **#84** (attempt 2, mistral, 2026-08-17 23:20): A question that could plausibly match two different arms' keyword lists at once  -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_84.py", line 15, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_84.py", line 8, in main
    r1 = run_kage("ask", "--cloud", "--provider", "openai", 

- **#87** (attempt 1, openrouter-fast, 2026-08-17 23:20): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- syntax error: SyntaxError: unterminated string literal (detected at line 43) (<generated>, line 43)

- **#87** (attempt 2, openrouter-fast, 2026-08-17 23:37): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- generation failed (no response from provider)

- **#89** (attempt 2, mistral, 2026-08-18 00:28): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- generation failed (no response from provider)

- **#20** (attempt 1, mistral, 2026-08-18 10:43): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 2, mistral, 2026-08-18 10:43): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 1, openrouter-reason, 2026-08-18 10:43): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 2, openrouter-reason, 2026-08-18 10:44): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#44** (attempt 1, gemini, 2026-08-18 10:44): `kage where` after `kage use <identity> <project>` — state-transition round trip -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#44** (attempt 2, gemini, 2026-08-18 10:44): `kage where` after `kage use <identity> <project>` — state-transition round trip -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#48** (attempt 1, openrouter-reason, 2026-08-18 10:45): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_48.py", line 6, in <module>
    remember = run(["kage", "remember", "roundtrip-test-1"], input="y\n")
TypeError: run() got an unexpected keyword argument 'input'


- **#48** (attempt 2, openrouter-reason, 2026-08-18 10:45): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#49** (attempt 1, gemini, 2026-08-18 10:46): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- non-zero exit (1). stderr: 

- **#49** (attempt 2, gemini, 2026-08-18 10:46): `kage forget <already-forgotten-or-nonexistent-id>` — idempotency / error clarit -- non-zero exit (1). stderr: 

- **#50** (attempt 1, mistral, 2026-08-18 10:46): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 38, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 16, in main
    assert p.returncode == 0
           ^^^^^^^^^^^^^^^^^
A

- **#50** (attempt 2, mistral, 2026-08-18 10:46): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#51** (attempt 1, openrouter-free, 2026-08-18 10:47): `kage remember` with emoji/unicode content — round-trips correctly through recal -- syntax error: SyntaxError: unterminated string literal (detected at line 11) (<generated>, line 11)

- **#51** (attempt 2, openrouter-free, 2026-08-18 10:47): `kage remember` with emoji/unicode content — round-trips correctly through recal -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_51.py", line 9, in <module>
    r = run(["kage", "remember", note], input="y\n")
TypeError: run() got an unexpected keyword argument 'input'


- **#52** (attempt 2, openrouter-reason, 2026-08-18 10:49): `kage remember` with markdown special characters (backticks, `**`, `|` table pip -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_52.py", line 12, in <module>
    run(["kage", "remember"], input="y\n" + note + "\n")
    ~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
TypeError: run() got an unexpected keyword argument 'inpu

- **#53** (attempt 1, openrouter-reason, 2026-08-18 10:49): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: 

- **#53** (attempt 2, openrouter-reason, 2026-08-18 10:49): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: 

- **#57** (attempt 1, openrouter-fast, 2026-08-18 10:51): `kage status` — every documented section actually appears in real output **[safe -- syntax error: SyntaxError: '(' was never closed (<generated>, line 32)

- **#57** (attempt 2, openrouter-fast, 2026-08-18 10:52): `kage status` — every documented section actually appears in real output **[safe -- generation failed (no response from provider)

- **#60** (attempt 1, mistral, 2026-08-18 10:52): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- non-zero exit (1). stderr: 

- **#60** (attempt 2, mistral, 2026-08-18 10:52): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#62** (attempt 1, openrouter-fast, 2026-08-18 10:53): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- syntax error: SyntaxError: invalid syntax (<generated>, line 39)

- **#62** (attempt 2, openrouter-fast, 2026-08-18 10:53): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- syntax error: SyntaxError: expected an indented block after 'except' statement on line 15 (<generated>, line 15)

- **#63** (attempt 1, openrouter-reason, 2026-08-18 10:54): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#63** (attempt 2, openrouter-reason, 2026-08-18 10:54): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#65** (attempt 1, mistral, 2026-08-18 10:54): `kage calendar propose` with all required fields, a real future date — creates a -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: /Users/mokashi/Projects/kage/scripts/probes/probe_target_65.py:7: DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in a future version. Use timezone-aware objects to represent datetimes in UTC: datetime.datetime.now(datetime.UTC).
  future = (datetime.datetime.u

- **#65** (attempt 2, mistral, 2026-08-18 10:55): `kage calendar propose` with all required fields, a real future date — creates a -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#68** (attempt 1, openrouter-reason, 2026-08-18 10:55): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_68.py", line 42, in <module>
    sys.exit(main())
             ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_68.py", line 9, in main
    r = run(["kage", "init"], env=env, in

- **#68** (attempt 2, openrouter-reason, 2026-08-18 10:56): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#69** (attempt 1, gemini, 2026-08-18 10:57): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#69** (attempt 2, gemini, 2026-08-18 10:58): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 1, mistral, 2026-08-18 10:58): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 2, mistral, 2026-08-18 10:58): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#82** (attempt 2, openrouter-reason, 2026-08-18 11:00): A question matching both `research` and `multimodal` keywords — confirm `researc -- non-zero exit (1). stderr: 

- **#83** (attempt 1, openrouter-reason, 2026-08-18 11:02): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- execution timed out after 90s

- **#83** (attempt 2, openrouter-reason, 2026-08-18 11:04): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- execution timed out after 90s

- **#84** (attempt 1, gemini, 2026-08-18 11:04): A question that could plausibly match two different arms' keyword lists at once  -- non-zero exit (1). stderr: 

- **#84** (attempt 2, gemini, 2026-08-18 11:04): A question that could plausibly match two different arms' keyword lists at once  -- generation failed (no response from provider)

- **#87** (attempt 1, openrouter-fast, 2026-08-18 11:05): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- non-zero exit (1). stderr: 

- **#87** (attempt 2, openrouter-fast, 2026-08-18 11:06): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- syntax error: SyntaxError: unterminated string literal (detected at line 46) (<generated>, line 46)

- **#89** (attempt 2, mistral, 2026-08-18 11:07): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- non-zero exit (1). stderr: 

- **#20** (attempt 1, claude-opus, 2026-08-18 11:14): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 2, claude-opus, 2026-08-18 11:14): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 1, claude-opus, 2026-08-18 11:14): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 2, claude-opus, 2026-08-18 11:15): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#44** (attempt 1, claude-opus, 2026-08-18 11:15): `kage where` after `kage use <identity> <project>` — state-transition round trip -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#44** (attempt 2, claude-opus, 2026-08-18 11:15): `kage where` after `kage use <identity> <project>` — state-transition round trip -- non-zero exit (1). stderr: 

- **#48** (attempt 1, claude-opus, 2026-08-18 11:15): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#48** (attempt 2, claude-opus, 2026-08-18 11:16): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#20** (attempt 1, mistral, 2026-08-18 11:24): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 2, mistral, 2026-08-18 11:24): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 1, openrouter-reason, 2026-08-18 11:24): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 2, openrouter-reason, 2026-08-18 11:25): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#44** (attempt 2, mistral, 2026-08-18 11:25): `kage where` after `kage use <identity> <project>` — state-transition round trip -- non-zero exit (1). stderr: 

- **#48** (attempt 1, openrouter-reason, 2026-08-18 11:26): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_48.py", line 8, in <module>
    remember = run(["kage", "remember", "roundtrip-test-1"], input="y\n")
TypeError: run() got an unexpected keyword argument 'input'


- **#48** (attempt 2, openrouter-reason, 2026-08-18 11:26): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#50** (attempt 1, mistral, 2026-08-18 11:26): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 45, in <module>
    exit(main())
         ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 29, in main
    res = run(["kage", "remember", "-y", str(not

- **#50** (attempt 2, mistral, 2026-08-18 11:26): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 34, in <module>
    exit(main())
         ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 15, in main
    subprocess.run(["kage", "remember", "-y", st

- **#51** (attempt 2, openrouter-fast, 2026-08-18 11:28): `kage remember` with emoji/unicode content — round-trips correctly through recal -- generation failed (no response from provider)

- **#53** (attempt 1, openrouter-reason, 2026-08-18 11:30): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: 

- **#53** (attempt 2, openrouter-reason, 2026-08-18 11:30): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: 

- **#57** (attempt 2, openrouter-reason, 2026-08-18 11:30): `kage status` — every documented section actually appears in real output **[safe -- generation failed (no response from provider)

- **#60** (attempt 1, mistral, 2026-08-18 11:31): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: Usage: kage sensitive add [OPTIONS] LABEL PATTERN
Try 'kage sensitive add --help' for help.
╭─ Error ──────────────────────────────────────────────────────────────────────╮
│ Missing argument 'PATTERN'.                                                  │
╰─────────────────────────────────────────────

- **#60** (attempt 2, mistral, 2026-08-18 11:31): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#62** (attempt 2, openrouter-reason, 2026-08-18 11:31): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- non-zero exit (1). stderr: 

- **#63** (attempt 1, openrouter-reason, 2026-08-18 11:32): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_63.py", line 45, in <module>
    r = run(["kage", "allow", "remove", entry_id])
                                        ^^^^^^^^
NameError: name 'entry_id' is not defined


- **#63** (attempt 2, openrouter-reason, 2026-08-18 11:32): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- syntax error: SyntaxError: invalid syntax (<generated>, line 75)

- **#65** (attempt 1, mistral, 2026-08-18 11:32): `kage calendar propose` with all required fields, a real future date — creates a -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#65** (attempt 2, mistral, 2026-08-18 11:33): `kage calendar propose` with all required fields, a real future date — creates a -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#68** (attempt 1, openrouter-reason, 2026-08-18 11:34): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#68** (attempt 2, openrouter-reason, 2026-08-18 11:34): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#69** (attempt 1, gemini, 2026-08-18 11:35): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#69** (attempt 2, gemini, 2026-08-18 11:36): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 1, mistral, 2026-08-18 11:36): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#70** (attempt 2, mistral, 2026-08-18 11:36): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#20** (attempt 1, mistral, 2026-08-18 11:38): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#20** (attempt 2, mistral, 2026-08-18 11:38): `kage ask --cloud --provider openrouter-code "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 1, openrouter-reason, 2026-08-18 11:39): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#23** (attempt 2, openrouter-reason, 2026-08-18 11:39): `kage ask --cloud --provider openrouter-long "what is 2+2"` **[safe]** -- non-zero exit (1). stderr: 

- **#44** (attempt 2, mistral, 2026-08-18 11:39): `kage where` after `kage use <identity> <project>` — state-transition round trip -- non-zero exit (1). stderr: 

- **#48** (attempt 1, openrouter-reason, 2026-08-18 11:40): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#48** (attempt 2, openrouter-reason, 2026-08-18 11:41): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#50** (attempt 1, mistral, 2026-08-18 11:41): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: 

- **#50** (attempt 2, mistral, 2026-08-18 11:41): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 40, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 30, in main
    cursor.execute("SELECT COUNT(*) as cnt FROM memory_fts"

- **#51** (attempt 1, openrouter-free, 2026-08-18 11:42): `kage remember` with emoji/unicode content — round-trips correctly through recal -- syntax error: SyntaxError: invalid syntax (<generated>, line 1)

- **#51** (attempt 2, openrouter-free, 2026-08-18 11:43): `kage remember` with emoji/unicode content — round-trips correctly through recal -- non-zero exit (1). stderr: 

- **#53** (attempt 1, openrouter-reason, 2026-08-18 11:43): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: 

- **#53** (attempt 2, openrouter-reason, 2026-08-18 11:44): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: 

- **#57** (attempt 2, openrouter-reason, 2026-08-18 11:44): `kage status` — every documented section actually appears in real output **[safe -- generation failed (no response from provider)

- **#60** (attempt 1, mistral, 2026-08-18 11:44): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_60.py", line 9, in <module>
    r = run(["kage", "sensitive", "add", "TESTPATTERN-[0-9]{4}", "TESTPATTERN-[0-9]{4}"], cwd=p)
TypeError: run() got an unexpected keyword argument 'cwd'. Did you mean 'cm

- **#60** (attempt 2, mistral, 2026-08-18 11:44): `kage sensitive add "TESTPATTERN-[0-9]{4}"` then `kage sensitive scan "my code i -- non-zero exit (1). stderr: 

- **#62** (attempt 2, openrouter-reason, 2026-08-18 11:44): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60) — check `audit.json -- generation failed (no response from provider)

- **#63** (attempt 2, gemini, 2026-08-18 11:45): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- generation failed (no response from provider)

- **#65** (attempt 1, mistral, 2026-08-18 11:45): `kage calendar propose` with all required fields, a real future date — creates a -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#68** (attempt 2, gemini, 2026-08-18 11:45): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- generation failed (no response from provider)

- **#69** (attempt 2, mistral, 2026-08-18 11:45): `kage calendar propose --availability busy` vs `--availability nonsense-value` — -- non-zero exit (1). stderr: 

- **#70** (attempt 1, mistral, 2026-08-18 11:45): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- non-zero exit (1). stderr: 

- **#70** (attempt 2, mistral, 2026-08-18 11:46): `kage calendar propose --alarm-min -5` — negative alarm minutes, boundary **[saf -- non-zero exit (1). stderr: 

- **#83** (attempt 2, gemini, 2026-08-18 11:46): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- generation failed (no response from provider)

- **#84** (attempt 2, mistral, 2026-08-18 11:46): A question that could plausibly match two different arms' keyword lists at once  -- non-zero exit (1). stderr: 

- **#87** (attempt 2, openrouter-reason, 2026-08-18 11:46): `kage ask --auto` on a question rated simple by triage — confirm the `auto_downr -- generation failed (no response from provider)

- **#89** (attempt 2, mistral, 2026-08-18 11:47): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 58, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 33, in main
    force = run(["kage", "reindex", "--force"], timeout=60)

- **#20** (attempt 1, mistral, 2026-08-18 12:10): `kage ask --cloud --provider openrouter-code "what is 2+2"` — this -- non-zero exit (1). stderr: 

- **#20** (attempt 2, mistral, 2026-08-18 12:10): `kage ask --cloud --provider openrouter-code "what is 2+2"` — this -- non-zero exit (1). stderr: 

- **#23** (attempt 1, mistral, 2026-08-18 12:10): `kage ask --cloud --provider openrouter-long "what is 2+2"` — this -- non-zero exit (1). stderr: 

- **#23** (attempt 2, mistral, 2026-08-18 12:10): `kage ask --cloud --provider openrouter-long "what is 2+2"` — this -- non-zero exit (1). stderr: 

- **#48** (attempt 2, mistral, 2026-08-18 12:10): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- generation failed (no response from provider)

- **#50** (attempt 2, mistral, 2026-08-18 12:10): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- generation failed (no response from provider)

- **#51** (attempt 2, mistral, 2026-08-18 12:11): `kage remember` with emoji/unicode content — round-trips correctly through recal -- generation failed (no response from provider)

- **#53** (attempt 1, mistral, 2026-08-18 12:11): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 44, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 13, in main
    subprocess.run(["kage", "init"], input="y\n", timeout=6

- **#53** (attempt 2, mistral, 2026-08-18 12:11): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- generation failed (no response from provider)

- **#57** (attempt 1, mistral, 2026-08-18 12:11): `kage status` — confirm these REAL section labels appear (confirmed live -- non-zero exit (1). stderr: 

- **#57** (attempt 2, mistral, 2026-08-18 12:11): `kage status` — confirm these REAL section labels appear (confirmed live -- non-zero exit (1). stderr: 

- **#61** (attempt 1, mistral, 2026-08-18 12:12): Same zero-arg `kage sensitive scan` interface — negative case: `kage -- non-zero exit (1). stderr: 

- **#61** (attempt 2, mistral, 2026-08-18 12:12): Same zero-arg `kage sensitive scan` interface — negative case: `kage -- non-zero exit (1). stderr: 

- **#62** (attempt 1, mistral, 2026-08-18 12:12): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60's note exists) — -- non-zero exit (1). stderr: 

- **#62** (attempt 2, mistral, 2026-08-18 12:12): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60's note exists) — -- non-zero exit (1). stderr: 

- **#63** (attempt 1, mistral, 2026-08-18 12:13): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- non-zero exit (1). stderr: 

- **#63** (attempt 2, mistral, 2026-08-18 12:13): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- non-zero exit (1). stderr: 

- **#68** (attempt 1, mistral, 2026-08-18 12:13): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- non-zero exit (1). stderr: 

- **#68** (attempt 2, mistral, 2026-08-18 12:13): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- non-zero exit (1). stderr: 

- **#70** (attempt 1, mistral, 2026-08-18 12:13): `kage calendar propose --alarm-min -5` — confirmed live 2026-08-18: -- non-zero exit (1). stderr: 

- **#70** (attempt 2, mistral, 2026-08-18 12:13): `kage calendar propose --alarm-min -5` — confirmed live 2026-08-18: -- non-zero exit (1). stderr: 

- **#83** (attempt 1, mistral, 2026-08-18 12:13): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- non-zero exit (1). stderr: 

- **#83** (attempt 2, mistral, 2026-08-18 12:13): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- generation failed (no response from provider)

- **#84** (attempt 2, mistral, 2026-08-18 12:14): A question that could plausibly match two different arms' keyword lists at once  -- generation failed (no response from provider)

- **#89** (attempt 1, mistral, 2026-08-18 12:15): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 54, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 38, in main
    force_result = run_kage(["reindex", "--force"], timeout

- **#89** (attempt 2, mistral, 2026-08-18 12:16): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 42, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 26, in main
    force = run_kage(["reindex", "--force"], input="y\n", t

- **#20** (attempt 1, mistral, 2026-08-18 12:22): `kage ask --cloud --provider openrouter-code "what is 2+2"` — this -- non-zero exit (1). stderr: 

- **#20** (attempt 2, mistral, 2026-08-18 12:22): `kage ask --cloud --provider openrouter-code "what is 2+2"` — this -- non-zero exit (1). stderr: 

- **#23** (attempt 1, mistral, 2026-08-18 12:22): `kage ask --cloud --provider openrouter-long "what is 2+2"` — this -- non-zero exit (1). stderr: 

- **#23** (attempt 2, mistral, 2026-08-18 12:22): `kage ask --cloud --provider openrouter-long "what is 2+2"` — this -- non-zero exit (1). stderr: 

- **#48** (attempt 1, mistral, 2026-08-18 12:23): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_48.py", line 60, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_48.py", line 37, in main
    note_id = list_cmd.stdout.splitlines()[0].split()[0]
  

- **#48** (attempt 2, mistral, 2026-08-18 12:23): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_48.py", line 59, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_48.py", line 7, in main
    subprocess.run(["kage", "init"], input="y\n", timeout=60

- **#50** (attempt 1, mistral, 2026-08-18 12:23): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 40, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 14, in main
    subprocess.run(["kage", "init"], input="y\n", timeout=6

- **#50** (attempt 2, mistral, 2026-08-18 12:23): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: 

- **#51** (attempt 1, mistral, 2026-08-18 12:23): `kage remember` with emoji/unicode content — round-trips correctly through recal -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_51.py", line 29, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_51.py", line 11, in main
    subprocess.run(cmd, input="y\n", timeout=60, check=True

- **#51** (attempt 2, mistral, 2026-08-18 12:23): `kage remember` with emoji/unicode content — round-trips correctly through recal -- generation failed (no response from provider)

- **#53** (attempt 2, mistral, 2026-08-18 12:23): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 40, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 17, in main
    assert r1.returncode == 0, r1.stderr
           ^^^^^^^

- **#57** (attempt 2, mistral, 2026-08-18 12:24): `kage status` — confirm these REAL section labels appear (confirmed live -- generation failed (no response from provider)

- **#61** (attempt 2, mistral, 2026-08-18 12:24): Same zero-arg `kage sensitive scan` interface — negative case: `kage -- non-zero exit (1). stderr: 

- **#62** (attempt 1, mistral, 2026-08-18 12:24): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60's note exists) — -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_62.py", line 33, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_62.py", line 7, in main
    subprocess.run(["kage", "init"], input="y\n", timeout=60

- **#62** (attempt 2, mistral, 2026-08-18 12:24): `kage ask --cloud "my code is TESTPATTERN-1234"` (after #60's note exists) — -- non-zero exit (1). stderr: 

- **#63** (attempt 1, mistral, 2026-08-18 12:24): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- non-zero exit (1). stderr: 

- **#63** (attempt 2, mistral, 2026-08-18 12:24): `kage allow list` → `kage allow add <a test value>` → `kage allow list` shows it -- non-zero exit (1). stderr: 

- **#68** (attempt 1, mistral, 2026-08-18 12:25): `kage calendar propose --all-day` — boolean flag behavior **[test-data]** -- non-zero exit (1). stderr: 

- **#70** (attempt 1, mistral, 2026-08-18 12:25): `kage calendar propose --alarm-min -5` — confirmed live 2026-08-18: -- non-zero exit (1). stderr: 

- **#70** (attempt 2, mistral, 2026-08-18 12:25): `kage calendar propose --alarm-min -5` — confirmed live 2026-08-18: -- non-zero exit (1). stderr: 

- **#83** (attempt 1, mistral, 2026-08-18 12:25): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- non-zero exit (1). stderr: 

- **#83** (attempt 2, mistral, 2026-08-18 12:25): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_83.py", line 39, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_83.py", line 31, in main
    ok, msg = test_arm_trigger(keyword, expected_arm)
     

- **#84** (attempt 1, mistral, 2026-08-18 12:26): A question that could plausibly match two different arms' keyword lists at once  -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_84.py", line 47, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_84.py", line 25, in main
    run_kage(["reindex", "--force"], input="y\n")
    ~~~~~

- **#84** (attempt 2, mistral, 2026-08-18 12:28): A question that could plausibly match two different arms' keyword lists at once  -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_84.py", line 35, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_84.py", line 16, in main
    r4 = run_kage(["reindex", "--force"], input="y\n")
  Fi

- **#89** (attempt 1, mistral, 2026-08-18 12:29): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 50, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 29, in main
    r2 = run_kage(["reindex", "--force"])
  File "/Users/mo

- **#89** (attempt 2, mistral, 2026-08-18 12:30): `kage reindex --force` vs plain `kage reindex` — confirm the documented behavior -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 44, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_89.py", line 25, in main
    r2 = run_kage(["reindex", "--force"])
  File "/Users/mo

- **#20** (attempt 1, claude-opus, 2026-08-18 16:23): `kage ask --cloud --provider openrouter-code "what is 2+2"` — this -- non-zero exit (1). stderr: 

- **#23** (attempt 1, claude-opus, 2026-08-18 16:24): `kage ask --cloud --provider openrouter-long "what is 2+2"` — this -- non-zero exit (1). stderr: 

- **#48** (attempt 1, claude-opus, 2026-08-18 16:24): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#48** (attempt 2, claude-opus, 2026-08-18 16:25): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#50** (attempt 1, claude-opus, 2026-08-18 16:25): `kage remember` with a ~50,000-char note — does chunking kick in correctly (chec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_50.py", line 15, in <module>
    c.execute("SELECT id FROM memories WHERE body LIKE ? ORDER BY rowid DESC LIMIT 1", (f"%{marker}%",))
    ~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- **#53** (attempt 1, claude-opus, 2026-08-18 16:26): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: 

- **#53** (attempt 2, claude-opus, 2026-08-18 16:27): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: 

- **#57** (attempt 1, claude-opus, 2026-08-18 16:27): `kage status` — confirm these REAL section labels appear (confirmed live -- non-zero exit (1). stderr: 

- **#83** (attempt 1, claude-opus, 2026-08-18 16:29): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- non-zero exit (1). stderr: 

- **#83** (attempt 2, claude-opus, 2026-08-18 16:30): `_detect_arms` keyword sweep — for each arm's trigger list (gmail/calendar/brows -- generation failed (no response from provider)

- **#48** (attempt 1, claude-opus, 2026-08-18 16:46): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#48** (attempt 2, claude-opus, 2026-08-18 16:46): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#48** (attempt 1, claude-opus, 2026-08-18 16:48): `kage remember "roundtrip-test-1"` → `kage recall "roundtrip-test-1"` finds it → -- non-zero exit (1). stderr: 

- **#53** (attempt 1, mistral, 2026-08-18 16:53): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 48, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 18, in main
    assert r1.returncode == 0, r1.stderr
           ^^^^^^^

- **#53** (attempt 2, mistral, 2026-08-18 16:53): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 45, in <module>
    main()
    ~~~~^^
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 17, in main
    r0 = subprocess.run(["kage", "init"], input="y\n", time

- **#103** (attempt 1, mistral, 2026-08-18 16:53): calendar arm — real keywords: calendar, schedule, meeting, event, appointment, t -- non-zero exit (1). stderr: 

- **#103** (attempt 2, mistral, 2026-08-18 16:53): calendar arm — real keywords: calendar, schedule, meeting, event, appointment, t -- generation failed (no response from provider)

- **#104** (attempt 2, mistral, 2026-08-18 16:54): gmail arm — real keywords: email, mail, inbox, thread, draft, unread, reply, new -- generation failed (no response from provider)

- **#53** (attempt 2, mistral, 2026-08-18 16:55): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- generation failed (no response from provider)

- **#103** (attempt 2, mistral, 2026-08-18 16:55): calendar arm — real keywords: calendar, schedule, meeting, event, appointment, t -- generation failed (no response from provider)

- **#104** (attempt 2, mistral, 2026-08-18 16:55): gmail arm — real keywords: email, mail, inbox, thread, draft, unread, reply, new -- generation failed (no response from provider)

- **#105** (attempt 2, mistral, 2026-08-18 16:55): browser arm — real keywords: browser, "browse to" **[safe]** -- generation failed (no response from provider)

- **#1** (attempt 2, openrouter-reason, 2026-08-22 18:32): `kage ask --limit` extreme integers (2147483647, -2147483648) — boundary **[safe -- generation failed (no response from provider)

- **#2** (attempt 1, openrouter-reason, 2026-08-22 18:32): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#2** (attempt 2, openrouter-reason, 2026-08-22 18:32): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#3** (attempt 1, mistral, 2026-08-22 18:32): `kage ask --no-sources` — Sources block actually absent vs default present **[sa -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_3.py", line 4, in <module>
    subprocess.run(["kage", "init"], input="y\n", timeout=60)
    ~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/homebrew/Cellar/python@3.14/3.14.5/F

- **#3** (attempt 2, mistral, 2026-08-22 18:32): `kage ask --no-sources` — Sources block actually absent vs default present **[sa -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#4** (attempt 2, openrouter-free, 2026-08-22 18:33): `kage ask --always-ask` — does it re-prompt every dispatch vs session-approval m -- generation failed (no response from provider)

- **#5** (attempt 1, openrouter-free, 2026-08-22 18:34): `kage ask --think` vs without — latency/behavior delta, does `--think` ever cros -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#5** (attempt 2, openrouter-free, 2026-08-22 18:34): `kage ask --think` vs without — latency/behavior delta, does `--think` ever cros -- generation failed (no response from provider)

- **#6** (attempt 2, openrouter-reason, 2026-08-22 18:44): `kage ask ""` — empty question string, equivalence class **[safe]** -- generation failed (no response from provider)

- **#7** (attempt 2, mistral, 2026-08-22 18:55): `kage ask "   "` — whitespace-only question **[safe]** -- non-zero exit (1). stderr: 

- **#8** (attempt 2, gemini, 2026-08-22 19:05): `kage ask` with shell metacharacters in the question (`; rm -rf /tmp/x`, backtic -- generation failed (no response from provider)

- **#9** (attempt 2, openrouter-free, 2026-08-22 19:28): `kage ask --cloud` with no `cloud_provider` configured — error clarity **[safe]* -- generation failed (no response from provider)

- **#10** (attempt 2, openrouter-fast, 2026-08-22 19:33): `kage ask --auto` classification: does "debug this function" genuinely route as  -- generation failed (no response from provider)

- **#11** (attempt 2, openrouter-reason, 2026-08-22 20:46): `kage ask --auto` classification: does a plain greeting ("hello") route as `chat -- generation failed (no response from provider)

- **#12** (attempt 2, mistral, 2026-08-22 20:49): `kage ask --auto --cloud` together — mutual-exclusivity error fires (decision ta -- non-zero exit (1). stderr: 

- **#13** (attempt 1, mistral, 2026-08-22 20:49): `kage ask --auto --provider X` together — same mutual-exclusivity check **[safe] -- non-zero exit (1). stderr: 

- **#13** (attempt 2, mistral, 2026-08-22 21:57): `kage ask --auto --provider X` together — same mutual-exclusivity check **[safe] -- generation failed (no response from provider)

- **#14** (attempt 2, openrouter-free, 2026-08-22 23:21): `kage ask` with a question containing only a bare URL — routes to `browser`, not -- generation failed (no response from provider)

- **#16** (attempt 2, openrouter-reason, 2026-08-22 23:29): `kage ask` with an extremely long question (~50,000 chars) — crash, silent trunc -- generation failed (no response from provider)

- **#17** (attempt 1, openrouter-reason, 2026-08-22 23:29): `kage ask --project <nonexistent-project>` — empty result set handling **[safe]* -- junk-rejected: failure_mode is empty or too generic

- **#17** (attempt 2, openrouter-reason, 2026-08-23 00:01): `kage ask --project <nonexistent-project>` — empty result set handling **[safe]* -- generation failed (no response from provider)

- **#29** (attempt 2, openrouter-free, 2026-08-23 00:02): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` — **UNREACHABLE AS WR -- generation failed (no response from provider)

- **#30** (attempt 1, openrouter-free, 2026-08-23 00:02): `kage ask --cloud --provider gemini-research "what is 2+2"` — **UNREACHABLE AS W -- syntax error: SyntaxError: invalid character '‘' (U+2018) (<generated>, line 16)

- **#30** (attempt 2, openrouter-free, 2026-08-23 00:02): `kage ask --cloud --provider gemini-research "what is 2+2"` — **UNREACHABLE AS W -- generation failed (no response from provider)

- **#31** (attempt 2, openrouter-reason, 2026-08-23 00:03): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` — **UNREACHABLE  -- generation failed (no response from provider)

- **#33** (attempt 1, mistral, 2026-08-23 00:04): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` — **UNREACHABLE AS  -- junk-rejected: behavior_asserted echoes the code verbatim

- **#34** (attempt 2, openrouter-free, 2026-08-23 00:04): `kage ask --cloud --provider openrouter-gemini-flash "what is 2+2"` — **UNREACHA -- syntax error: SyntaxError: unexpected character after line continuation character (<generated>, line 3)

- **#35** (attempt 2, openrouter-fast, 2026-08-23 00:04): `kage ask --cloud --provider claude-sonnet "what is 2+2"` — **UNREACHABLE AS WRI -- generation failed (no response from provider)

- **#38** (attempt 1, mistral, 2026-08-23 00:05): `kage ask --identity personal` vs `--identity <nonexistent>` — equivalence class -- non-zero exit (1). stderr: 

- **#38** (attempt 2, mistral, 2026-08-23 00:05): `kage ask --identity personal` vs `--identity <nonexistent>` — equivalence class -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_38.py", line 4, in <module>
    subprocess.run(["kage", "init"], input="y\n", timeout=60, check=True)
    ~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/homebrew/Ce

- **#40** (attempt 1, openrouter-free, 2026-08-23 00:05): `kage remember "wall-test-a" --project kage-wall-test-a` then `kage ask --projec -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_40.py", line 6, in <module>
    subprocess.run(["kage", "remember", "wall-test-a", "--project", "kage-wall-test-a"], input="y\n", timeout=60)
    ~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- **#40** (attempt 2, openrouter-free, 2026-08-23 00:06): `kage remember "wall-test-a" --project kage-wall-test-a` then `kage ask --projec -- junk-rejected: behavior_asserted echoes the code verbatim

- **#1** (attempt 2, mistral, 2026-08-23 20:28): `kage ask --limit` extreme integers (2147483647, -2147483648) — boundary **[safe -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_1.py", line 4, in <module>
    subprocess.run(["kage", "init"], input="y\n", timeout=60)
    ~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/homebrew/Cellar/python@3.14/3.14.5/F

- **#4** (attempt 2, openrouter-reason, 2026-08-23 20:30): `kage ask --always-ask` — does it re-prompt every dispatch vs session-approval m -- generation failed (no response from provider)

- **#5** (attempt 2, mistral, 2026-08-23 20:30): `kage ask --think` vs without — latency/behavior delta, does `--think` ever cros -- non-zero exit (1). stderr: 

- **#6** (attempt 1, mistral, 2026-08-23 20:31): `kage ask ""` — empty question string, equivalence class **[safe]** -- non-zero exit (1). stderr: 

- **#6** (attempt 2, mistral, 2026-08-23 20:31): `kage ask ""` — empty question string, equivalence class **[safe]** -- non-zero exit (1). stderr: 

- **#8** (attempt 2, openrouter-reason, 2026-08-23 20:32): `kage ask` with shell metacharacters in the question (`; rm -rf /tmp/x`, backtic -- generation failed (no response from provider)

- **#9** (attempt 2, mistral, 2026-08-23 20:33): `kage ask --cloud` with no `cloud_provider` configured — error clarity **[safe]* -- non-zero exit (1). stderr: 

- **#10** (attempt 1, mistral, 2026-08-23 20:33): `kage ask --auto` classification: does "debug this function" genuinely route as  -- non-zero exit (1). stderr: 

- **#10** (attempt 2, mistral, 2026-08-23 20:33): `kage ask --auto` classification: does "debug this function" genuinely route as  -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_10.py", line 4, in <module>
    subprocess.run(["kage", "init"], input="y\n", timeout=60)
    ~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/homebrew/Cellar/python@3.14/3.14.5/

- **#11** (attempt 2, openrouter-free, 2026-08-23 20:34): `kage ask --auto` classification: does a plain greeting ("hello") route as `chat -- generation failed (no response from provider)

- **#16** (attempt 2, openrouter-reason, 2026-08-23 20:36): `kage ask` with an extremely long question (~50,000 chars) — crash, silent trunc -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#17** (attempt 1, openrouter-reason, 2026-08-23 20:37): `kage ask --project <nonexistent-project>` — empty result set handling **[safe]* -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#17** (attempt 2, openrouter-reason, 2026-08-23 20:37): `kage ask --project <nonexistent-project>` — empty result set handling **[safe]* -- generation failed (no response from provider)

- **#29** (attempt 2, mistral, 2026-08-23 20:37): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` — **UNREACHABLE AS WR -- non-zero exit (1). stderr: 

- **#31** (attempt 2, openrouter-free, 2026-08-23 20:38): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` — **UNREACHABLE  -- generation failed (no response from provider)

- **#35** (attempt 2, openrouter-free, 2026-08-23 20:39): `kage ask --cloud --provider claude-sonnet "what is 2+2"` — **UNREACHABLE AS WRI -- generation failed (no response from provider)

- **#33** (attempt 1, openrouter-reason, 2026-08-23 20:51): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` — **UNREACHABLE AS  -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#33** (attempt 2, openrouter-reason, 2026-08-23 20:52): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` — **UNREACHABLE AS  -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#1** (attempt 1, openrouter-reason, 2026-08-24 14:09): `kage ask --limit` extreme integers (2147483647, -2147483648) — boundary **[safe -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#1** (attempt 2, openrouter-reason, 2026-08-24 14:10): `kage ask --limit` extreme integers (2147483647, -2147483648) — boundary **[safe -- generation failed (no response from provider)

- **#2** (attempt 1, mistral, 2026-08-24 14:10): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- non-zero exit (1). stderr: 

- **#2** (attempt 2, mistral, 2026-08-24 14:10): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#3** (attempt 2, openrouter-free, 2026-08-24 14:11): `kage ask --no-sources` — Sources block actually absent vs default present **[sa -- generation failed (no response from provider)

- **#4** (attempt 2, openrouter-reason, 2026-08-24 14:12): `kage ask --always-ask` — does it re-prompt every dispatch vs session-approval m -- generation failed (no response from provider)

- **#5** (attempt 1, openrouter-reason, 2026-08-24 14:12): `kage ask --think` vs without — latency/behavior delta, does `--think` ever cros -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#5** (attempt 2, openrouter-reason, 2026-08-24 14:14): `kage ask --think` vs without — latency/behavior delta, does `--think` ever cros -- junk-rejected: behavior_asserted echoes the code verbatim

- **#6** (attempt 1, mistral, 2026-08-24 14:14): `kage ask ""` — empty question string, equivalence class **[safe]** -- non-zero exit (1). stderr: 

- **#6** (attempt 2, mistral, 2026-08-24 14:14): `kage ask ""` — empty question string, equivalence class **[safe]** -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#7** (attempt 2, openrouter-free, 2026-08-24 14:15): `kage ask "   "` — whitespace-only question **[safe]** -- generation failed (no response from provider)

- **#8** (attempt 1, openrouter-free, 2026-08-24 14:16): `kage ask` with shell metacharacters in the question (`; rm -rf /tmp/x`, backtic -- junk-rejected: behavior_asserted echoes the code verbatim

- **#8** (attempt 2, openrouter-free, 2026-08-24 14:16): `kage ask` with shell metacharacters in the question (`; rm -rf /tmp/x`, backtic -- generation failed (no response from provider)

- **#9** (attempt 2, mistral, 2026-08-24 14:19): `kage ask --cloud` with no `cloud_provider` configured — error clarity **[safe]* -- non-zero exit (1). stderr: 

- **#10** (attempt 1, mistral, 2026-08-24 14:19): `kage ask --auto` classification: does "debug this function" genuinely route as  -- non-zero exit (1). stderr: 

- **#10** (attempt 2, mistral, 2026-08-24 14:19): `kage ask --auto` classification: does "debug this function" genuinely route as  -- non-zero exit (1). stderr: Not a folder: /Users/mokashi/Projects/kage/scripts/probes/_sandbox_home/.kage/memory/debug-this-function.md
Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_10.py", line 21, in <module>
    subprocess.run(["kage", "import", note_path], check=True, t

- **#11** (attempt 2, openrouter-free, 2026-08-24 14:20): `kage ask --auto` classification: does a plain greeting ("hello") route as `chat -- generation failed (no response from provider)

- **#12** (attempt 2, openrouter-reason, 2026-08-24 14:20): `kage ask --auto --cloud` together — mutual-exclusivity error fires (decision ta -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#13** (attempt 2, mistral, 2026-08-24 14:22): `kage ask --auto --provider X` together — same mutual-exclusivity check **[safe] -- non-zero exit (1). stderr: 

- **#16** (attempt 2, openrouter-reason, 2026-08-24 14:22): `kage ask` with an extremely long question (~50,000 chars) — crash, silent trunc -- generation failed (no response from provider)

- **#17** (attempt 2, mistral, 2026-08-24 14:23): `kage ask --project <nonexistent-project>` — empty result set handling **[safe]* -- non-zero exit (1). stderr: 

- **#29** (attempt 1, openrouter-reason, 2026-08-24 14:23): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` — **UNREACHABLE AS WR -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#29** (attempt 2, openrouter-reason, 2026-08-24 14:24): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` — **UNREACHABLE AS WR -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#31** (attempt 2, openrouter-free, 2026-08-24 14:24): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` — **UNREACHABLE  -- generation failed (no response from provider)

- **#32** (attempt 2, openrouter-reason, 2026-08-24 14:26): `kage ask --cloud --provider openrouter-claude "what is 2+2"` — **UNREACHABLE AS -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#33** (attempt 2, mistral, 2026-08-24 14:26): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` — **UNREACHABLE AS  -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#34** (attempt 1, mistral, 2026-08-24 14:26): `kage ask --cloud --provider openrouter-gemini-flash "what is 2+2"` — **UNREACHA -- non-zero exit (1). stderr: 

- **#34** (attempt 2, mistral, 2026-08-24 14:26): `kage ask --cloud --provider openrouter-gemini-flash "what is 2+2"` — **UNREACHA -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#35** (attempt 2, openrouter-free, 2026-08-24 14:27): `kage ask --cloud --provider claude-sonnet "what is 2+2"` — **UNREACHABLE AS WRI -- generation failed (no response from provider)

- **#40** (attempt 2, openrouter-reason, 2026-08-24 14:28): `kage remember "wall-test-a" --project kage-wall-test-a` then `kage ask --projec -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#53** (attempt 1, openrouter-reason, 2026-08-24 14:28): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- junk-rejected: failure_mode is empty or too generic

- **#53** (attempt 2, openrouter-reason, 2026-08-24 14:28): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- generation failed (no response from provider)

- **#60** (attempt 2, openrouter-reason, 2026-08-24 14:29): `kage sensitive scan` takes ZERO arguments (confirmed live 2026-08-18 via -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#65** (attempt 1, openrouter-reason, 2026-08-24 14:30): `kage calendar propose` with all required fields, a real future date — creates a -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#65** (attempt 2, openrouter-reason, 2026-08-24 14:31): `kage calendar propose` with all required fields, a real future date — creates a -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#66** (attempt 1, mistral, 2026-08-24 14:31): `kage calendar propose` with a missing required field — error clarity **[safe]** -- junk-rejected: behavior_asserted echoes the code verbatim

- **#66** (attempt 2, mistral, 2026-08-24 14:31): `kage calendar propose` with a missing required field — error clarity **[safe]** -- non-zero exit (1). stderr: 

- **#67** (attempt 2, openrouter-free, 2026-08-24 14:32): `kage calendar propose` with an invalid date format (garbage string) — error cla -- generation failed (no response from provider)

- **#72** (attempt 2, openrouter-reason, 2026-08-24 14:32): `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.ap -- generation failed (no response from provider)

- **#73** (attempt 2, mistral, 2026-08-24 14:33): **Do not automate `kage calendar approve` in a loop** — it creates a real calend -- non-zero exit (1). stderr: 

- **#76** (attempt 1, openrouter-free, 2026-08-24 14:34): `kage librarian queue` — structural check on current (possibly empty) queue **[s -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#76** (attempt 2, openrouter-free, 2026-08-24 14:34): `kage librarian queue` — structural check on current (possibly empty) queue **[s -- generation failed (no response from provider)

- **#78** (attempt 1, mistral, 2026-08-24 14:34): `kage websearch status` — re-check against today's finding (SearXNG not running) -- non-zero exit (1). stderr: 

- **#81** (attempt 2, mistral, 2026-08-24 14:51): A question matching both a `code` keyword and a `reasoning` keyword together — c -- non-zero exit (1). stderr: 

- **#87** (attempt 2, openrouter-free, 2026-08-24 14:53): `kage ask --auto` on a question rated simple by triage — `auto_downrouted_local` -- generation failed (no response from provider)

- **#93** (attempt 1, openrouter-reason, 2026-08-24 14:53): `kage ask` with a question that is just a single emoji **[safe]** -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#93** (attempt 2, openrouter-reason, 2026-08-24 14:53): `kage ask` with a question that is just a single emoji **[safe]** -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#96** (attempt 2, openrouter-reason, 2026-08-24 14:55): `kage remember` and `kage ask` called back-to-back with no delay — no race condi -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#103** (attempt 2, openrouter-free, 2026-08-24 14:56): calendar arm — real keywords: calendar, schedule, meeting, event, appointment, t -- generation failed (no response from provider)

- **#104** (attempt 2, openrouter-reason, 2026-08-24 14:58): gmail arm — real keywords: email, mail, inbox, thread, draft, unread, reply, new -- generation failed (no response from provider)

- **#105** (attempt 1, openrouter-reason, 2026-08-24 14:58): browser arm — real keywords: browser, "browse to" **[safe]** -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#105** (attempt 2, openrouter-reason, 2026-08-24 14:58): browser arm — real keywords: browser, "browse to" **[safe]** -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#106** (attempt 1, mistral, 2026-08-24 14:58): websearch arm — real keywords: "search the web", "search online", "web search",  -- junk-rejected: behavior_asserted echoes the code verbatim

- **#106** (attempt 2, mistral, 2026-08-24 14:59): websearch arm — real keywords: "search the web", "search online", "web search",  -- non-zero exit (1). stderr: 

- **#1** (attempt 1, openrouter-reason, 2026-08-24 15:23): `kage ask --limit` extreme integers (2147483647, -2147483648) — boundary **[safe -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#1** (attempt 2, openrouter-reason, 2026-08-24 15:24): `kage ask --limit` extreme integers (2147483647, -2147483648) — boundary **[safe -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#2** (attempt 2, fireworks, 2026-08-24 15:25): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- generation failed (no response from provider)

- **#3** (attempt 2, mistral, 2026-08-24 15:25): `kage ask --no-sources` — Sources block actually absent vs default present **[sa -- junk-rejected: behavior_asserted echoes the code verbatim

- **#4** (attempt 1, mistral, 2026-08-24 15:26): `kage ask --always-ask` — does it re-prompt every dispatch vs session-approval m -- non-zero exit (1). stderr: 

- **#4** (attempt 2, mistral, 2026-08-24 15:26): `kage ask --always-ask` — does it re-prompt every dispatch vs session-approval m -- non-zero exit (1). stderr: 

- **#5** (attempt 2, openrouter-free, 2026-08-24 15:26): `kage ask --think` vs without — latency/behavior delta, does `--think` ever cros -- generation failed (no response from provider)

- **#6** (attempt 2, fireworks, 2026-08-24 15:26): `kage ask ""` — empty question string, equivalence class **[safe]** -- generation failed (no response from provider)

- **#7** (attempt 2, mistral, 2026-08-24 15:27): `kage ask "   "` — whitespace-only question **[safe]** -- non-zero exit (1). stderr: 

- **#8** (attempt 1, mistral, 2026-08-24 15:27): `kage ask` with shell metacharacters in the question (`; rm -rf /tmp/x`, backtic -- non-zero exit (1). stderr: 

- **#9** (attempt 2, openrouter-free, 2026-08-24 15:27): `kage ask --cloud` with no `cloud_provider` configured — error clarity **[safe]* -- generation failed (no response from provider)

- **#10** (attempt 2, fireworks, 2026-08-24 15:28): `kage ask --auto` classification: does "debug this function" genuinely route as  -- generation failed (no response from provider)

- **#13** (attempt 2, openrouter-free, 2026-08-24 15:29): `kage ask --auto --provider X` together — same mutual-exclusivity check **[safe] -- generation failed (no response from provider)

- **#16** (attempt 1, mistral, 2026-08-24 15:29): `kage ask` with an extremely long question (~50,000 chars) — crash, silent trunc -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#16** (attempt 2, mistral, 2026-08-24 15:29): `kage ask` with an extremely long question (~50,000 chars) — crash, silent trunc -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#17** (attempt 2, openrouter-free, 2026-08-24 15:29): `kage ask --project <nonexistent-project>` — empty result set handling **[safe]* -- generation failed (no response from provider)

- **#29** (attempt 2, openrouter-free, 2026-08-24 15:29): `kage ask --cloud --provider gemini-2-5-pro "what is 2+2"` — **UNREACHABLE AS WR -- generation failed (no response from provider)

- **#31** (attempt 2, mistral, 2026-08-24 15:30): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` — **UNREACHABLE  -- non-zero exit (1). stderr: 

- **#32** (attempt 1, mistral, 2026-08-24 15:30): `kage ask --cloud --provider openrouter-claude "what is 2+2"` — **UNREACHABLE AS -- non-zero exit (1). stderr: 

- **#32** (attempt 2, mistral, 2026-08-24 15:30): `kage ask --cloud --provider openrouter-claude "what is 2+2"` — **UNREACHABLE AS -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#33** (attempt 2, openrouter-free, 2026-08-24 15:30): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` — **UNREACHABLE AS  -- generation failed (no response from provider)

- **#34** (attempt 2, fireworks, 2026-08-24 15:30): `kage ask --cloud --provider openrouter-gemini-flash "what is 2+2"` — **UNREACHA -- generation failed (no response from provider)

- **#40** (attempt 1, mistral, 2026-08-24 15:31): `kage remember "wall-test-a" --project kage-wall-test-a` then `kage ask --projec -- non-zero exit (1). stderr: 

- **#53** (attempt 2, openrouter-free, 2026-08-24 15:31): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- generation failed (no response from provider)

- **#60** (attempt 1, mistral, 2026-08-24 15:31): `kage sensitive scan` takes ZERO arguments (confirmed live 2026-08-18 via -- junk-rejected: behavior_asserted echoes the code verbatim

- **#60** (attempt 2, mistral, 2026-08-24 15:32): `kage sensitive scan` takes ZERO arguments (confirmed live 2026-08-18 via -- generation failed (no response from provider)

- **#65** (attempt 2, openrouter-free, 2026-08-24 15:32): `kage calendar propose` with all required fields, a real future date — creates a -- generation failed (no response from provider)

- **#66** (attempt 2, fireworks, 2026-08-24 15:32): `kage calendar propose` with a missing required field — error clarity **[safe]** -- generation failed (no response from provider)

- **#67** (attempt 2, mistral, 2026-08-24 15:34): `kage calendar propose` with an invalid date format (garbage string) — error cla -- junk-rejected: behavior_asserted echoes the code verbatim

- **#72** (attempt 1, mistral, 2026-08-24 15:34): `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.ap -- non-zero exit (1). stderr: 

- **#72** (attempt 2, mistral, 2026-08-24 15:34): `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.ap -- syntax error: SyntaxError: keyword argument repeated: text (<generated>, line 38)

- **#73** (attempt 2, openrouter-free, 2026-08-24 15:34): **Do not automate `kage calendar approve` in a loop** — it creates a real calend -- generation failed (no response from provider)

- **#81** (attempt 2, openrouter-free, 2026-08-24 15:34): A question matching both a `code` keyword and a `reasoning` keyword together — c -- generation failed (no response from provider)

- **#87** (attempt 2, mistral, 2026-08-24 15:35): `kage ask --auto` on a question rated simple by triage — `auto_downrouted_local` -- junk-rejected: behavior_asserted echoes the code verbatim

- **#93** (attempt 2, openrouter-free, 2026-08-24 15:35): `kage ask` with a question that is just a single emoji **[safe]** -- generation failed (no response from provider)

- **#96** (attempt 1, mistral, 2026-08-24 15:35): `kage remember` and `kage ask` called back-to-back with no delay — no race condi -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_96.py", line 27, in <module>
    result_ask = subprocess.run(
        ["kage", "ask", "--yes", "What is the test note about?"],
    ...<4 lines>...
        check=True
    )
  File "/opt/homebrew/Cella

- **#96** (attempt 2, mistral, 2026-08-24 15:35): `kage remember` and `kage ask` called back-to-back with no delay — no race condi -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#103** (attempt 2, mistral, 2026-08-24 15:36): calendar arm — real keywords: calendar, schedule, meeting, event, appointment, t -- CLI usage error in output (hallucinated flag or wrong invocation). stderr: 

- **#104** (attempt 1, mistral, 2026-08-24 15:36): gmail arm — real keywords: email, mail, inbox, thread, draft, unread, reply, new -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_104.py", line 25, in <module>
    result = subprocess.run(["kage", "arm", "list"], input="y\n", text=True, timeout=60, check_output=True, capture_output=True)
  File "/opt/homebrew/Cellar/python@3.14/

- **#104** (attempt 2, mistral, 2026-08-24 15:36): gmail arm — real keywords: email, mail, inbox, thread, draft, unread, reply, new -- junk-rejected: behavior_asserted echoes the code verbatim

- **#105** (attempt 2, openrouter-free, 2026-08-24 15:36): browser arm — real keywords: browser, "browse to" **[safe]** -- generation failed (no response from provider)

- **#106** (attempt 2, fireworks, 2026-08-24 15:37): websearch arm — real keywords: "search the web", "search online", "web search",  -- generation failed (no response from provider)

- **#2** (attempt 1, mistral, 2026-08-24 15:39): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- non-zero exit (1). stderr: 

- **#2** (attempt 2, mistral, 2026-08-24 15:39): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- non-zero exit (1). stderr: 

- **#4** (attempt 2, fireworks, 2026-08-24 15:40): `kage ask --always-ask` — does it re-prompt every dispatch vs session-approval m -- generation failed (no response from provider)

- **#5** (attempt 2, mistral, 2026-08-24 15:41): `kage ask --think` vs without — latency/behavior delta, does `--think` ever cros -- junk-rejected: behavior_asserted echoes the code verbatim

- **#6** (attempt 1, mistral, 2026-08-24 15:41): `kage ask ""` — empty question string, equivalence class **[safe]** -- non-zero exit (1). stderr: 

- **#6** (attempt 2, mistral, 2026-08-24 15:41): `kage ask ""` — empty question string, equivalence class **[safe]** -- non-zero exit (1). stderr: 

- **#7** (attempt 2, mistral, 2026-08-24 15:41): `kage ask "   "` — whitespace-only question **[safe]** -- non-zero exit (1). stderr: 

- **#9** (attempt 2, mistral, 2026-08-24 15:42): `kage ask --cloud` with no `cloud_provider` configured — error clarity **[safe]* -- non-zero exit (1). stderr: 

- **#10** (attempt 1, mistral, 2026-08-24 15:42): `kage ask --auto` classification: does "debug this function" genuinely route as  -- non-zero exit (1). stderr: 

- **#10** (attempt 2, mistral, 2026-08-24 15:42): `kage ask --auto` classification: does "debug this function" genuinely route as  -- non-zero exit (1). stderr: 

- **#13** (attempt 2, mistral, 2026-08-24 15:43): `kage ask --auto --provider X` together — same mutual-exclusivity check **[safe] -- non-zero exit (1). stderr: 

- **#16** (attempt 1, mistral, 2026-08-24 15:43): `kage ask` with an extremely long question (~50,000 chars) — crash, silent trunc -- non-zero exit (1). stderr: 

- **#16** (attempt 2, mistral, 2026-08-24 15:43): `kage ask` with an extremely long question (~50,000 chars) — crash, silent trunc -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#17** (attempt 2, mistral, 2026-08-24 15:44): `kage ask --project <nonexistent-project>` — empty result set handling **[safe]* -- non-zero exit (1). stderr: 

- **#31** (attempt 2, mistral, 2026-08-24 15:57): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` — **UNREACHABLE  -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#33** (attempt 2, mistral, 2026-08-24 16:01): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` — **UNREACHABLE AS  -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#53** (attempt 2, mistral, 2026-08-24 16:01): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: 

- **#60** (attempt 1, mistral, 2026-08-24 16:01): `kage sensitive scan` takes ZERO arguments (confirmed live 2026-08-18 via -- junk-rejected: behavior_asserted echoes the code verbatim

- **#60** (attempt 2, mistral, 2026-08-24 16:01): `kage sensitive scan` takes ZERO arguments (confirmed live 2026-08-18 via -- generation failed (no response from provider)

- **#65** (attempt 2, mistral, 2026-08-24 16:02): `kage calendar propose` with all required fields, a real future date — creates a -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#66** (attempt 1, mistral, 2026-08-24 16:02): `kage calendar propose` with a missing required field — error clarity **[safe]** -- junk-rejected: behavior_asserted echoes the code verbatim

- **#66** (attempt 2, mistral, 2026-08-24 16:02): `kage calendar propose` with a missing required field — error clarity **[safe]** -- non-zero exit (1). stderr: 

- **#67** (attempt 2, mistral, 2026-08-24 16:03): `kage calendar propose` with an invalid date format (garbage string) — error cla -- non-zero exit (1). stderr: 

- **#72** (attempt 1, mistral, 2026-08-24 16:03): `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.ap -- non-zero exit (1). stderr: 

- **#72** (attempt 2, mistral, 2026-08-24 16:03): `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.ap -- generation failed (no response from provider)

- **#73** (attempt 2, mistral, 2026-08-24 16:03): **Do not automate `kage calendar approve` in a loop** — it creates a real calend -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#81** (attempt 2, mistral, 2026-08-24 16:04): A question matching both a `code` keyword and a `reasoning` keyword together — c -- non-zero exit (1). stderr: 

- **#87** (attempt 2, mistral, 2026-08-24 16:04): `kage ask --auto` on a question rated simple by triage — `auto_downrouted_local` -- non-zero exit (1). stderr: 

- **#93** (attempt 2, mistral, 2026-08-24 16:05): `kage ask` with a question that is just a single emoji **[safe]** -- junk-rejected: behavior_asserted echoes the code verbatim

- **#103** (attempt 2, mistral, 2026-08-24 16:06): calendar arm — real keywords: calendar, schedule, meeting, event, appointment, t -- non-zero exit (1). stderr: 

- **#104** (attempt 2, fireworks, 2026-08-24 16:06): gmail arm — real keywords: email, mail, inbox, thread, draft, unread, reply, new -- generation failed (no response from provider)

- **#105** (attempt 2, mistral, 2026-08-24 16:07): browser arm — real keywords: browser, "browse to" **[safe]** -- non-zero exit (1). stderr: 

- **#106** (attempt 1, mistral, 2026-08-24 16:07): websearch arm — real keywords: "search the web", "search online", "web search",  -- non-zero exit (1). stderr: 

- **#106** (attempt 2, mistral, 2026-08-24 16:07): websearch arm — real keywords: "search the web", "search online", "web search",  -- non-zero exit (1). stderr: 

- **#2** (attempt 1, mistral, 2026-08-24 16:08): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- non-zero exit (1). stderr: 

- **#2** (attempt 2, mistral, 2026-08-24 16:09): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- non-zero exit (1). stderr: 

- **#4** (attempt 1, mistral, 2026-08-24 16:09): `kage ask --always-ask` — does it re-prompt every dispatch vs session-approval m -- non-zero exit (1). stderr: 

- **#4** (attempt 2, mistral, 2026-08-24 16:09): `kage ask --always-ask` — does it re-prompt every dispatch vs session-approval m -- non-zero exit (1). stderr: 

- **#5** (attempt 2, mistral, 2026-08-24 16:09): `kage ask --think` vs without — latency/behavior delta, does `--think` ever cros -- junk-rejected: behavior_asserted echoes the code verbatim

- **#6** (attempt 1, mistral, 2026-08-24 16:10): `kage ask ""` — empty question string, equivalence class **[safe]** -- non-zero exit (1). stderr: 

- **#6** (attempt 2, mistral, 2026-08-24 16:10): `kage ask ""` — empty question string, equivalence class **[safe]** -- generation failed (no response from provider)

- **#7** (attempt 2, mistral, 2026-08-24 16:10): `kage ask "   "` — whitespace-only question **[safe]** -- non-zero exit (1). stderr: 

- **#9** (attempt 2, mistral, 2026-08-24 16:11): `kage ask --cloud` with no `cloud_provider` configured — error clarity **[safe]* -- non-zero exit (1). stderr: 

- **#10** (attempt 1, mistral, 2026-08-24 16:11): `kage ask --auto` classification: does "debug this function" genuinely route as  -- non-zero exit (1). stderr: 

- **#10** (attempt 2, mistral, 2026-08-24 16:11): `kage ask --auto` classification: does "debug this function" genuinely route as  -- non-zero exit (1). stderr: 

- **#13** (attempt 2, mistral, 2026-08-24 16:12): `kage ask --auto --provider X` together — same mutual-exclusivity check **[safe] -- junk-rejected: behavior_asserted echoes the code verbatim

- **#17** (attempt 2, mistral, 2026-08-24 16:13): `kage ask --project <nonexistent-project>` — empty result set handling **[safe]* -- non-zero exit (1). stderr: 

- **#31** (attempt 2, mistral, 2026-08-24 16:13): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` — **UNREACHABLE  -- non-zero exit (1). stderr: 

- **#33** (attempt 2, mistral, 2026-08-24 16:14): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` — **UNREACHABLE AS  -- non-zero exit (1). stderr: 

- **#53** (attempt 2, mistral, 2026-08-24 16:14): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_53.py", line 20, in <module>
    result1 = subprocess.run(
        ["kage", "import", "--yes", "--dry-run", test_dir],
    ...<4 lines>...
        input="y\n"
    )
  File "/opt/homebrew/Cellar/python

- **#60** (attempt 1, mistral, 2026-08-24 16:14): `kage sensitive scan` takes ZERO arguments (confirmed live 2026-08-18 via -- junk-rejected: behavior_asserted echoes the code verbatim

- **#66** (attempt 1, mistral, 2026-08-24 16:15): `kage calendar propose` with a missing required field — error clarity **[safe]** -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#66** (attempt 2, mistral, 2026-08-24 16:15): `kage calendar propose` with a missing required field — error clarity **[safe]** -- non-zero exit (1). stderr: 

- **#67** (attempt 1, fireworks, 2026-08-24 16:15): `kage calendar propose` with an invalid date format (garbage string) — error cla -- non-zero exit (1). stderr: 

- **#67** (attempt 2, fireworks, 2026-08-24 16:16): `kage calendar propose` with an invalid date format (garbage string) — error cla -- generation failed (no response from provider)

- **#72** (attempt 1, mistral, 2026-08-24 16:16): `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.ap -- non-zero exit (1). stderr: 

- **#72** (attempt 2, mistral, 2026-08-24 16:16): `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.ap -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_72.py", line 24, in <module>
    assert proposal_id is not None, "Failed to extract proposal_id from propose output"
           ^^^^^^^^^^^^^^^^^^^^^^^
AssertionError: Failed to extract proposal_id fr

- **#73** (attempt 2, mistral, 2026-08-24 16:17): **Do not automate `kage calendar approve` in a loop** — it creates a real calend -- non-zero exit (1). stderr: 

- **#81** (attempt 2, mistral, 2026-08-24 16:17): A question matching both a `code` keyword and a `reasoning` keyword together — c -- non-zero exit (1). stderr: 

- **#87** (attempt 2, mistral, 2026-08-24 16:18): `kage ask --auto` on a question rated simple by triage — `auto_downrouted_local` -- junk-rejected: behavior_asserted echoes the code verbatim

- **#93** (attempt 2, mistral, 2026-08-24 16:18): `kage ask` with a question that is just a single emoji **[safe]** -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#103** (attempt 2, mistral, 2026-08-24 16:19): calendar arm — real keywords: calendar, schedule, meeting, event, appointment, t -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#104** (attempt 1, mistral, 2026-08-24 16:19): gmail arm — real keywords: email, mail, inbox, thread, draft, unread, reply, new -- junk-rejected: behavior_asserted echoes the code verbatim

- **#104** (attempt 2, mistral, 2026-08-24 16:19): gmail arm — real keywords: email, mail, inbox, thread, draft, unread, reply, new -- non-zero exit (1). stderr: No note matches 'gmail_test'.  (see: kage list)


- **#105** (attempt 2, mistral, 2026-08-24 16:20): browser arm — real keywords: browser, "browse to" **[safe]** -- non-zero exit (1). stderr: 

- **#106** (attempt 1, mistral, 2026-08-24 16:20): websearch arm — real keywords: "search the web", "search online", "web search",  -- junk-rejected: behavior_asserted echoes the code verbatim

- **#106** (attempt 2, mistral, 2026-08-24 16:20): websearch arm — real keywords: "search the web", "search online", "web search",  -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#2** (attempt 1, mistral, 2026-08-24 16:21): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- non-zero exit (1). stderr: 

- **#2** (attempt 2, mistral, 2026-08-24 16:22): `kage recall "X"` vs `kage ask "X"` on the same query — do result sets agree? (d -- non-zero exit (1). stderr: 

- **#4** (attempt 1, mistral, 2026-08-24 16:22): `kage ask --always-ask` — does it re-prompt every dispatch vs session-approval m -- junk-rejected: behavior_asserted echoes the code verbatim

- **#4** (attempt 2, mistral, 2026-08-24 16:22): `kage ask --always-ask` — does it re-prompt every dispatch vs session-approval m -- non-zero exit (1). stderr: 

- **#5** (attempt 2, mistral, 2026-08-24 16:22): `kage ask --think` vs without — latency/behavior delta, does `--think` ever cros -- non-zero exit (1). stderr: 

- **#6** (attempt 1, mistral, 2026-08-24 16:23): `kage ask ""` — empty question string, equivalence class **[safe]** -- non-zero exit (1). stderr: 

- **#6** (attempt 2, mistral, 2026-08-24 16:23): `kage ask ""` — empty question string, equivalence class **[safe]** -- non-zero exit (1). stderr: 

- **#7** (attempt 2, mistral, 2026-08-24 16:23): `kage ask "   "` — whitespace-only question **[safe]** -- junk-rejected: behavior_asserted echoes the code verbatim

- **#9** (attempt 2, mistral, 2026-08-24 16:24): `kage ask --cloud` with no `cloud_provider` configured — error clarity **[safe]* -- non-zero exit (1). stderr: 

- **#10** (attempt 1, mistral, 2026-08-24 16:24): `kage ask --auto` classification: does "debug this function" genuinely route as  -- non-zero exit (1). stderr: 

- **#10** (attempt 2, mistral, 2026-08-24 16:24): `kage ask --auto` classification: does "debug this function" genuinely route as  -- non-zero exit (1). stderr: 

- **#13** (attempt 2, mistral, 2026-08-24 16:25): `kage ask --auto --provider X` together — same mutual-exclusivity check **[safe] -- non-zero exit (1). stderr: 

- **#17** (attempt 2, mistral, 2026-08-24 16:25): `kage ask --project <nonexistent-project>` — empty result set handling **[safe]* -- non-zero exit (1). stderr: 

- **#31** (attempt 2, mistral, 2026-08-24 16:26): `kage ask --cloud --provider openrouter-deepseek "what is 2+2"` — **UNREACHABLE  -- non-zero exit (1). stderr: 

- **#33** (attempt 2, mistral, 2026-08-24 16:26): `kage ask --cloud --provider openrouter-qwen3 "what is 2+2"` — **UNREACHABLE AS  -- junk-rejected: code's only failure path is a returncode/exit-code check

- **#53** (attempt 2, mistral, 2026-08-24 16:27): `kage import <a real local .md file>` twice — second import doesn't duplicate (d -- junk-rejected: behavior_asserted echoes the code verbatim

- **#66** (attempt 1, mistral, 2026-08-24 16:27): `kage calendar propose` with a missing required field — error clarity **[safe]** -- junk-rejected: behavior_asserted echoes the code verbatim

- **#66** (attempt 2, mistral, 2026-08-24 16:27): `kage calendar propose` with a missing required field — error clarity **[safe]** -- generation failed (no response from provider)

- **#67** (attempt 1, fireworks, 2026-08-24 16:27): `kage calendar propose` with an invalid date format (garbage string) — error cla -- non-zero exit (1). stderr: 

- **#67** (attempt 2, fireworks, 2026-08-24 16:27): `kage calendar propose` with an invalid date format (garbage string) — error cla -- generation failed (no response from provider)

- **#72** (attempt 1, mistral, 2026-08-24 16:28): `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.ap -- syntax error: SyntaxError: keyword argument repeated: text (<generated>, line 42)

- **#72** (attempt 2, mistral, 2026-08-24 16:28): `kage calendar reject <a pending proposal id>` — does NOT touch real Calendar.ap -- non-zero exit (1). stderr: 

- **#81** (attempt 2, mistral, 2026-08-24 16:29): A question matching both a `code` keyword and a `reasoning` keyword together — c -- non-zero exit (1). stderr: Traceback (most recent call last):
  File "/Users/mokashi/Projects/kage/scripts/probes/probe_target_81.py", line 24, in <module>
    result = subprocess.run(
        ["kage", "ask", "--local", "--limit", "10", "code reasoning"],
    ...<4 lines>...
        check=True
    )
  File "/opt/homebrew/Cell

- **#87** (attempt 2, mistral, 2026-08-24 16:29): `kage ask --auto` on a question rated simple by triage — `auto_downrouted_local` -- non-zero exit (1). stderr: 

- **#93** (attempt 2, mistral, 2026-08-24 16:30): `kage ask` with a question that is just a single emoji **[safe]** -- junk-rejected: behavior_asserted echoes the code verbatim

- **#103** (attempt 2, mistral, 2026-08-24 16:30): calendar arm — real keywords: calendar, schedule, meeting, event, appointment, t -- non-zero exit (1). stderr: 

- **#104** (attempt 2, fireworks, 2026-08-24 16:31): gmail arm — real keywords: email, mail, inbox, thread, draft, unread, reply, new -- generation failed (no response from provider)

- **#105** (attempt 2, mistral, 2026-08-24 16:32): browser arm — real keywords: browser, "browse to" **[safe]** -- non-zero exit (1). stderr: 

- **#106** (attempt 1, mistral, 2026-08-24 16:33): websearch arm — real keywords: "search the web", "search online", "web search",  -- non-zero exit (1). stderr: 

- **#106** (attempt 2, mistral, 2026-08-24 16:33): websearch arm — real keywords: "search the web", "search online", "web search",  -- junk-rejected: code's only failure path is a returncode/exit-code check

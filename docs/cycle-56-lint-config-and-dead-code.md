# Cycle 56 — Lint config, dead code, and two silent-flag bugs

*Status: **SHIPPED** (commit `1a79181`, 2026-08-09; released as v0.55.0; pushed via PR #39). Five slices executed via the 7-step gate (local wrote all code/tests; cloud planned and reviewed), plus a security-critical subagent review on Slice D and a consolidated subagent review across the full diff after implementation — the latter caught a real gap: the just-hardened `_maybe_trigger_learn`'s librarian branch still lacked a `returncode` check, plus a missing `guard.py` behaviour test the plan's own §7 had mandated. Both fixed. Final: 1420/1420 tests, `ruff check` clean, `vulture` showing only its 3 known false positives. See CHANGELOG.md's `[0.55.0]` entry for the shipped summary. (Commit SHA shifted twice after initial commit — from `9878862` to `fcdc7c9` to `1a79181` — while landing via PR #39: the commit had to be reordered after `serve.py`'s RUF012 fix, since the CI lint gate this cycle added lints the whole `src/kage` tree and both commits touch it; see PR #39 history for the full sequence.)*
*Cycle number: **56**, assigned at draft time (highest existing is 55). Re-cut out of [Cycle 38](cycle-38-codebase-refactor.md) §B3/§B4 — Cycle 38 keeps its number and its remaining scope (§B1a pipeline unification + §B7 `cli.py` split); see §6 below.*
*Discipline: 7-step dev-workflow gate. Local (Qwen3) writes all code/tests; cloud reviews.*
*Provenance: a real `uvx ruff` / `uvx vulture` scan run against the tree at `0b8f458` (2026-08-09), not the July 2026 numbers Cycle 38 recorded. Every count below is reproducible with the commands in §1.*
*v2 changelog — independent cold review (2026-08-09), 5 BLOCKERS found and fixed here. All scan totals, the two bug findings, and every §6 structural number were independently re-derived and confirmed exact by the reviewer. What did not survive: four "verified by reading all N" justifications in §1.1 that were wrong for a subset of that N, and the Slice B/C mechanics, which would have deleted load-bearing `# noqa` comments and shipped a no-op fix. See §10 for the full list, including 3 real bugs (M1–M3) the reviewer found in sites this pitch was about to suppress unaudited.*
*v3 changelog — a second, independent cold review (2026-08-09) checked v2's fixes rather than trusting them, and found the v2 pass had re-committed its own predecessor's worst bug: the `guard.py` fix specimen was STILL literal invisible characters (the warning prose was added, the actual specimens were not). It also found the `lint.ignore` mechanism proposed for the E402/ARG001 problem is empirically a no-op (confirmed — `ignore` does not stop RUF100 from deleting the marker; only `lint.external` does), that the "205 remaining" fix-count was measured under the wrong ordering (v1's original 97-fixed/23-remaining was actually right once measured under the correct sequencing — verified directly), that the RUF100 stale/load-bearing split was wrong in 2 of 6 named cells, and that §2.1's enumeration was still short by 2 sites. All fixed below, with every fix independently re-verified against source rather than accepted from the reviewer's say-so (one of the reviewer's own claims — that B2b's count doesn't reproduce — was itself checked and refuted). The `guard.py` fix is now deliberately specified WITHOUT a pasted specimen, for a stated reason — see §4 Slice C.*
*v4 changelog — a THIRD independent cold review (2026-08-09), scoped narrowly to re-verify the two things that had each broken twice (the `guard.py` construction method, the two headline ruff numbers). Both fully held up under direct re-execution — the reviewer built the escape tokens using the specified method and confirmed a correct, non-no-op fix; re-ran the Slice A+B sequence from scratch and got 117/97/23 exactly. What it caught instead was a new failure shape: four corrections that had landed in the section discussing them but not in §4/§7, the sections that actually instruct the build (Slice D's reference count still said 8 after §2.1 was fixed to 10; Slice D still prescribed the bare `returncode` hardening §2.1 explicitly rejects; §1.1 still said `typer.Option` after §4 corrected it to `typer.Argument`; §5 still said `budget.py:17` after §11 claimed `:12`) — plus a leftover duplicated acceptance-criteria bullet and a "~2 after Slice C" figure that ignored `# noqa` suppressing findings entirely. All six fixed directly against source. Reviewer's verdict: safe for a go/no-go decision, remaining defects were proofreading-class, not analysis-class.*
*v5 changelog — Chirag locked all three §9 decisions (2026-08-09): delete `kage learn --all` (§2.1), add `ruff check` to CI as a new Slice E sequenced last (§4), leave the `source`-provenance question recorded but unbuilt (§9). §9 rewritten from open questions to a decision log; §4 gained Slice E with the exact 3-line CI workflow addition and its sequencing constraint (must land after A+B+C, not right after A, since `ruff check` exits non-zero on any of the 117 findings that exist immediately post-Slice-A). A fourth cold review follows with these decisions folded in.*
*v6 — Slice A actually executed (2026-08-09) and two real discrepancies surfaced that four prior cold reviews had not caught, because every prior verification tested Slice A's config in isolation rather than combining it with Slice A's own mandated manual noqa fixes in one run. Corrected: (1) the true post-Slice-A count is **115**, not 117 (`--fix` then reports "95 fixed, 23 remaining," not 97/23) — the final 23 is unaffected either way, only the pre-fix and fixed counts shift by 2. (2) An explicit `lint.select` list was tried, per an earlier passage insisting on it, and produced **453 findings** — a hand-rolled prefix list is not equivalent to ruff's real curated default; `select` is left unset, and Slice E's `ruff@0.16.2` CI pin is what actually secures reproducibility. Both logged to `kage-corrections` per the mandatory mistake-log rule. Fixed throughout §1, §4 Slice B/E, §7; historical §9–§13 and the v1–v5 lines above are left as an accurate record of what each pass verified at the time, not rewritten.*

---

## The headline finding — the premise of Cycle 38 §B4 was backwards

Cycle 38 §B4 framed lint as *"cheap, mostly auto-fixable"* hygiene: run `--fix`, delete
some dead code, move on. The real scan says something different and more interesting.

**Of 302 ruff findings, 182 (60%) are the linter being wrong about decisions kage made
on purpose** — and in four separate rule classes, taking the linter's advice would
introduce a real regression. This is not a new observation; it is §B0's SIM105 warning
("the linter's suggestion is the *opposite direction* from Cycle 37's principle")
turning out to generalize across most of the findings rather than one rule.

So the deliverable is **not** "302 → 0". It is:

1. a `[tool.ruff]` config that **records why** each deliberate deviation is deliberate,
   so the next scan surfaces only genuinely new debt instead of re-litigating the same
   182 findings, and
2. the 120 findings that *are* real, of which 97 are mechanically auto-fixable, and
3. **two live bugs** the scan exposed that nobody was looking for (§2), and
4. a CI check (Slice E, §4) that keeps the baseline clean going forward, now that this
   cycle has actually established one.

The third item is the reason this cycle earns its slot. A pure lint pass would not.

---

## 1. The scan — reproducible, exact

```
cd ~/Projects/kage
uvx ruff check src/kage --statistics      # 302 errors, 97 fixable
uvx vulture src/kage --min-confidence 80  # 5 hits
wc -l src/kage/*.py                       # 12,820 LOC across 42 modules; cli.py = 3118
```

Note: there is **no ruff config in this repo today** — no `[tool.ruff]` in
`pyproject.toml`, no `.ruff.toml`, no `~/.config/ruff/`. The 302 is ruff 0.16.2's
*default* rule set at whatever `target-version` it infers from `requires-python = ">=3.11"`
in `pyproject.toml` — confirmed load-bearing: `--isolated` (no `pyproject.toml` at all)
yields **286**, a 16-finding delta that is exactly UP017(13) + UP041(2) + FURB162(1), all
version-gated. **Slice A must pin `target-version = "py311"` explicitly** rather than
rely on inference, or a future `pyproject.toml` edit silently drops those 16.

Line-length (E501, 888 findings under `--select ALL`) is **not** in the default set and
stays out of scope here, per Cycle 38's resolved question 3 (`ruff format` adopted later,
as its own standalone `style:` commit, line-length 100).

**This count (302) and Cycle 38's (814, incl. 719 E501) are not directly comparable —
they used different rule sets — but the exact cause of Cycle 38's 814 is unverified.**
`docs/cycle-38-codebase-refactor.md:59` records the command as plain
`uvx ruff check src/kage/`, with no `--select` flag, so "a broader `--select`" (v1 of
this claim) is contradicted by Cycle 38's own text. The more likely explanation is an
older ruff version whose *default* rule set was narrower (closer to `E,F`, which does
include E501) than 0.16.2's default — but this is not independently confirmed, and this
doc's own thesis is "don't trust old numbers without re-deriving them," so it says
plainly: **cause unverified, do not cite it as settled.**

### 1.1 The triage — 182 suppress · 120 fix

| Rule | N | Verdict | Why |
|---|---|---|---|
| **BLE001** blind-except | **121** | **suppress (for now)** | `except Exception` at a degradation boundary is a deliberate, repeatedly-reviewed kage pattern (Scout's fail-open `_scout_triage`, arm-health probes, warm-fact producers). Some *are* real debt — but each needs a per-site judgment call, which is a Cycle-37-shaped audit, not a lint fix. Suppressing with a `# TODO(cycle-37-part-C)` note in the config is honest; silently "fixing" 121 sites is not. |
| **S110** try-except-pass (25) + **S112** try-except-continue (4) | **29** | **suppress** | §B0's rule, verbatim: *"never blanket-apply"*. Note SIM105 (§B0's original trigger) doesn't appear in this scan at all — it isn't in ruff's default select — so S110/S112 are a structurally-similar-but-distinct rule pair, not the same finding recurring. Cycle 37 fixed 4 confirmed silent-swallow sites by replacing `pass` with an audit call; checked directly that none of today's 29 sites are those same 4 (Cycle 37's flagship fix, `monitor._deposit_context_snapshot`, is not in this list — it's at `monitor.py:810`, and today's monitor S110/S112 lines are 86, 105, 290, 309, 323, 326, 785, all different code). So this is **not** "the linter wants shipped work collapsed back" — it's 29 *un-audited* sites, three of which turned out to be real bugs on cold review (see §10, M1/M2/M6). Suppress for the scan, but the config comment must say "unaudited," not "already reviewed." |
| **DTZ011** `date.today()` (10) + **DTZ005** `datetime.now()` (9) + **DTZ007** `strptime` no-tz (2) | **21** | **suppress (20 of 21)** | Read all 21 individually, not "verified by reading all 21" as a blanket claim — one is a different category. 20/21 are **deliberate local wall-clock**: `webapi.get_monitor_digest` resolves `date.today()` to Monitor's `YYYY-MM-DD.md` filename; `webapi:843` compares a Calendar.app display string that is local by construction; `session._new_id` stamps a local id; `gate.py:61` stamps an allowlist entry's local date. Cycle 41's cold review already locked this invariant ("both sides are local, so `ts[:10]` is correct"). Converting these to UTC would be a live regression — after 17:00 PDT, "today's digest" resolves to tomorrow's filename. **The 21st, `scout.py:164`, is different in kind**: `date.today() - timedelta(days=7)` feeds a `pushed:>{date}` filter into GitHub's search API, which is UTC. Not a live bug (±1 day on a 7-day window is immaterial) but it's a local date driving a remote API's date semantics, not a local-file/local-display stamp — flag it with its own comment, don't fold it into the other 20's reasoning. |
| **SIM115** open-without-context-manager | **6** | **suppress (all 6), for two different reasons** | Read all 6 individually. **2 of 6** (`gate._queue_lock:187`, `learn._learn_lock:267`) hold the handle open *by design* — the caller does `with _queue_lock():` and an `fcntl.flock` must outlive the function; a `with` here would close-and-unlock on return, defeating the point. **2 of 6** (`vision.py:34`, `webapi.py:372`) are `NamedTemporaryFile(delete=False)` + explicit `.close()`, kept open only long enough for a subprocess to use the path — same suppress verdict, but a `with` block would actually be a valid rewrite here, it's just not worth doing in this pass. **2 of 6** (`claude_usage.py:57`, `warm.py:124`) flock-and-unlock entirely inside a `try/finally` within the function — a `with` would work fine and might be a cleaner rewrite, but changing it isn't required for correctness. Net: suppress all 6, but the reason is "mixed, mostly stylistic," not "would break locking in four places" (that claim was true for exactly 2 of the 6). |
| **PLW1510** `subprocess.run` without `check=True` | **5** | **suppress** | Read all 5: **5/5 already check `returncode` explicitly** — `cloud._dispatch_shell_llm:83` raises `CloudError` on non-zero (the exact fix Cycle 53 shipped), `arms._check_arm_health:484` returns `proc.returncode == 0`, `vision:39/46` both early-return `""`, and `engine._run_bash:266` deliberately returns stdout+stderr *regardless* of exit code because an agent needs to see the failure text. `fm.py`'s `check=True` comment ("load-bearing") is about a site that had **no** returncode check — different situation. |
| — | **182** | **suppress subtotal** | none of these 182 are auto-fixable; all 97 auto-fixes fall in the column below |
| **I001** unsorted imports | 56 | fix (auto) | free |
| **UP017** `timezone.utc` → `datetime.UTC` | 13 | fix (auto) | safe on `requires-python >=3.11` |
| **RUF059** unused unpacked variable | 6 | fix (manual) | all 6 are `identity, project, source = _resolve_context(...)` with `source` (and at `mcp_server:355`, `project` too) never read → rename to `_`. See §2.3. |
| **F401** unused import | 5 | fix (auto) | `cli.py:2854`×2, `observe.py:2,4`, `librarian.py:793` (`from kage.embed import OllamaUnavailable` inside `write_note`'s embed step — confirmed genuinely unused, no other reference in the function). **Two of the 5 are `cli.py:2854`'s `save_learned_prompt, load_learned_prompt`** — imported into the `learn` command body and never called there (the command already reads `learned_path` directly for `--status` and calls `_learn_rollback` for `--rollback`; nothing in the function calls either import). This is further residue of the same half-wired command §2.1 is about — not a coincidence, worth noting alongside that finding rather than silently auto-fixing as generic unused-import noise. |
| **RUF100** unused `# noqa` | **5, at exactly 5 sites** | **do NOT blanket-fix — see §4 Slice B** | Ground-truthed with `--output-format=concise` (not `--select RUF100` in isolation, which over-counts — checked and rejected that measurement below): `cli.py:28,39,189,386` and `privacy.py:108`. **Per-site disposition, each confirmed by checking whether the suppressed symbol is genuinely used elsewhere in the file:** `cli.py:28` — fully stale (`# noqa: F401`; `_read_active`/`_write_active`/`_resolve_context` re-export is not otherwise flagged), safe to delete outright. `cli.py:39` — **mixed**: the marker is `# noqa: E402,F401`, but `CloudError`/`DEFAULT_PROVIDERS` are both used elsewhere in the file (`cli.py:1385,1395`), so the **F401 half was never real** and is safe to drop; the **E402 half is real** (the import genuinely isn't at the top of the file) but **E402 is not in ruff's default select**, so naively running `--fix` before any config exists deletes the *entire* marker, silently losing the E402 half too. `cli.py:189` — **fully load-bearing, both halves real**: confirmed by declaring `E402`/`ARG001` as `lint.external` and re-running `--fix` — the marker `# noqa: E402,F401` survives completely intact, meaning ruff itself judges both suppressions still necessary once E402 is recognized as an active-but-external rule. `cli.py:386` and `privacy.py:108` — fully load-bearing (`E402`, `ARG001` respectively), same mechanism. **`cli.py:493` and `cli.py:1800` are NOT part of this list at all** — an earlier draft of this row wrongly included `cli.py:1800`; the two extra "findings" only appear when you run `ruff check --select RUF100` in isolation, because isolating that one rule makes every *other* rule read as "non-enabled," which is a measurement artifact, not a real finding under the default rule set (confirmed: `--fix` on a config-less scratch copy leaves both untouched). **Fix must be per-marker, not a blind RUF100 pass**: delete `cli.py:28`'s marker and the F401 half of `cli.py:39`'s; declare `E402` and `ARG001` as `lint.external` in Slice A (see §4) so RUF100 stops treating the other 3 as unused; **`lint.ignore` does NOT work for this** — confirmed directly, a rule in `ignore` is still reported as "non-enabled" by RUF100 and the marker still gets deleted. `lint.external` is the mechanism that actually protects them. |
| **F541** empty f-string | 4 | fix (auto) | |
| **SIM102** collapsible if | 4 | fix (manual) | read each; nesting is sometimes load-bearing for readability |
| **FURB167** regex flag alias | 3 | fix (auto) | |
| **PLR1711**/**RET501** useless return | 4 | fix (auto) | |
| **RUF012** mutable class default | 2 | fix (manual) | both `serve.py:21,24` — class-level mutable on the handler; needs a look, not a blind `ClassVar` |
| **UP037**/**UP041**/**UP035**/**UP045**/**FURB122** | 7 | fix (auto) | |
| **PLE2515** zero-width space in source | 1 | fix (manual) — **see §4 Slice C for the delivery method** | `guard.py:41` `_ZERO_WIDTH_RE` contains **four literal invisible characters** in its character class — confirmed by decoding the source's raw bytes: codepoints `0x200b, 0x200c, 0x200d, 0xfeff` (U+200B ZERO WIDTH SPACE, U+200C ZWNJ, U+200D ZWJ, U+FEFF BOM/ZWNBSP). Behaviour is correct and load-bearing — but an invisible literal in source is a maintenance hazard in the one module whose job is stripping invisible characters. Fix = replace the 4 literal characters with their `\uXXXX` escape form. Confirmed Python's `re` engine interprets `\uXXXX` inside a raw string, so the escaped form compiles to an identical pattern. **Do not copy an escape sequence out of this document** — see §4 Slice C, which explains why and gives a verification-based construction method instead of a pasted specimen. |
| **ASYNC210** blocking HTTP in async (1) + **ASYNC221** blocking subprocess in async (1) | 2 | **annotate both, fix neither** | `arms.py:57` is inside the **DORMANT** Google-OAuth/SSE path (Cycle 38 §B3: keep dormant, Chirag 2026-07-19) — annotate, don't rewrite dormant code. `arms.py:484` (`_check_arm_health`'s `subprocess.run` inside `async def`) is **not actually a live concurrency problem** — every real call site (`cli.py:1842`'s sequential per-arm loop, `cli.py:2642`) wraps it in its own fresh `asyncio.run(...)`, so the coroutine is the sole occupant of a throwaway event loop with nothing else scheduled on it. Blocking it blocks *nothing* — the wall-clock cost is identical whether the call is sync or async. Rewriting to `asyncio.to_thread` would add a thread hop and an await point for zero measurable benefit — a ponytail violation ("no abstractions that weren't explicitly requested"). **Annotate `# noqa: ASYNC221 — sole coroutine on a per-call asyncio.run() loop; nothing to block` and stop there.** (If the shell branch being `async def` at all is worth questioning, that's a Cycle 38 §B7 question, not this one.) |
| **B008**, **C401**, **FLY002**, **FURB162**, **PIE810**, **RUF007**, **SIM117**, **TRY203** | 8 | fix (manual) | one each; `B008` at `cli.py:704` is Typer's own `typer.Argument(...)` idiom = false positive, annotate |
| — | **120** | **fix subtotal** | **97 auto-fixable**, 23 manual |

**Arithmetic check:** 182 + 120 = 302. ✓ No suppressed rule is auto-fixable, so `--fix`
cannot touch a deliberate deviation — a useful safety property of this split.

**The fix count is sequencing-dependent — this matters and is now pinned to the correct
order, AND to executing both of Slice A's parts together, not just the config in
isolation (an execution-time finding, 2026-08-09 — see the note below the table).** Run
`ruff check --fix` against a scratch copy with **no config at all**, and it applies
**100** fixes ending at **205 remaining** (which happens to equal 182+23 — a coincidence
of that specific wrong ordering, not evidence it's the right one). Run it against a
scratch copy with **Slice A's actual config already in place** (the 182 rules in
`lint.ignore`, `E402`/`ARG001` in `lint.external`) but the tree otherwise untouched — the
sequencing §4 Slice B requires — and the numbers improve: **117 remaining before
`--fix`**, then `--fix` reports **"97 fixed, 23 remaining."** **But this is still not the
real target** — it tests the config alone, not Slice A's full scope, which also includes
the 2 manual noqa-marker fixes (`cli.py:28`, `cli.py:39`; §1.1's RUF100 row). Confirmed
by actually applying all of Slice A together during execution: **115 remaining before
`--fix`**, then `--fix` reports **"95 fixed, 23 remaining"** — 2 fewer on both counts
than the config-only test, because removing `cli.py:28`'s stale marker and trimming
`cli.py:39`'s eliminates 2 RUF100 findings the config-only scratch copy still had. The
final **23 remaining is unaffected** either way (the manual column is orthogonal to the
noqa cleanup) — **but 115/95 is the number a real Slice A commit produces, and is what
§4/§7's acceptance criteria now state.** The
falsifiable acceptance criterion (§7) is "`ruff check` reports exactly 23 after Slice
A+B" — not 205, and not measured without Slice A's full scope (config + both manual
noqa fixes) in place first.

### 1.2 vulture — 5 hits, 2 real

| Hit | Verdict |
|---|---|
| `cli.py:2846` `all_classes` | **REAL BUG — see §2.1** |
| `gate.py:139` `interactive` | **REAL — dead API surface, see §2.2** |
| `monitor.py:515`, `scout.py:376` `callback_context` | **false positive** — ADK's required callback signature; the parameter is part of the contract, not dead |
| `serve.py:428` `args` in `log_message(self, *args)` | **false positive** — deliberate no-op override that silences all HTTP request logging |

---

## 2. Two live bugs the scan found

Neither is on a currently-open bug list — but §2.1's finding has been touched twice
before without being fully closed (see below), which changes what's actually new here.
They are still the reason this is a cycle and not a chore.

### 2.1 `kage learn --all` is inert — the flag does nothing (and Monitor calls it)

`cli.py:2846` declares:

```python
all_classes: bool = typer.Option(False, "--all", help="Force relearn all classes regardless of correction count"),
```

**`all_classes` is never read anywhere in the 116-line command body.** Verified by
scanning `cli.py:2844-2960`: the only occurrence of the name is its own declaration.
The command instead does:

```python
targets = [task_class] if task_class else ALL_CLASSES
```

so plain `kage learn` *already* covers all classes. The half of the promise that has
**never existed** is the documented *"regardless of correction count"* — the
correction-count gate lives inside `learn.run_learning_pass`, which returns an empty
prompt when a class has no matching corrections, and nothing bypasses it.

**This is not a fresh discovery — it is a locked decision, and option (a) below would
reverse it, not merely implement a stale help string.** Cycle 22's own cold-review
changelog (`docs/cycle-22-layer6.md:16`) already examined this exact question:

> MINOR 4 — `kage learn --all` empty-class behavior unspecified. **Fixed: skip classes
> where `run_learning_pass` returns empty prompt.**

So the skip-on-no-corrections behaviour is a *reviewed, shipped* decision from the cycle
that introduced the feature, not an accidental gap. The only thing that's actually stale
is the **help string and the flag's continued existence**.

*(A second citation, downgraded on inspection: `docs/cycle-24-librarian-learning.md:139`,
item 3, is titled **"Dead trigger"** and does mention `_maybe_trigger_learn` firing
`kage learn --all` — but read in full, its actual finding is that **no `--librarian`
target existed yet** ("`--all`, which loops `ALL_CLASSES` — no `"librarian"` target
exists"), fixed by adding a second counter and the `--librarian` path that exists today.
It is not an independent finding that `--all` itself is inert — that clause is incidental
context, not the point of the item. The real precedent for this pitch's finding is Cycle
22's MINOR 4 above, on its own.)*

**Why it matters beyond a cosmetic flag:** Cycle 22 wired Monitor to auto-trigger Layer 6
at 7+ new corrections (`monitor._maybe_trigger_learn`, `monitor.py:692-704`), and
`tests/test_monitor.py:810` asserts the exact invocation:

```python
assert calls == [["kage", "learn", "--all"]]
```

So the automatic learning trigger passes a flag the CLI silently ignores. The trigger
still does *something* useful (it lands on the all-classes default path by luck), so the
honest severity is **"the flag lies," not "Layer 6 is broken."** But the test suite
asserts the broken call shape and never checks the flag has an effect — the same
class of gap as Cycle 49's reverted `forget` ordering, where the one existing test could
not distinguish the two behaviours.

**The full enumeration of what references it — re-grepped across the whole repo, pasted,
not described from memory, per the INVARIANT ENUMERATION RULE (a first pass at this
enumeration missed 2 of these 10; re-run rather than trust the count below without
checking):**

```
README.md:229                          kage learn --all   Force relearn all 5 classes regardless of correction count.
README.md:647                          Monitor now fires `kage learn --all` automatically when 7+ new corrections accumulate.
docs/cycle-22-layer6.md:222            kage learn --all             # force relearn all classes regardless of count
docs/cycle-22-layer6.md:110,390        (historical narrative; leave — describes what Cycle 22 shipped at the time)
docs/cycle-24-librarian-learning.md:139  "Dead trigger" item (see downgraded citation above)
docs/agents-video-brief.md:284         If 7+ new corrections since last learn run: fires `kage learn --all`
docs/kaggle-writeup.md:109             _maybe_trigger_learn fires kage learn --all automatically when...
src/kage/monitor.py:693                docstring: """Fire `kage learn --all` / `--librarian` when 7+ new corrections..."""
src/kage/monitor.py:699                subprocess.run(["kage", "learn", "--all"], check=False)
tests/test_monitor.py:797,810          docstring + assert calls == [["kage", "learn", "--all"]]
```

Under option (b), `README.md:229` **and `:647`** would document a command that exits with
an error, and `monitor.py:693`'s docstring — inside the very function being edited —
would describe a flag that no longer exists. All three must be updated in the same
commit, not left as silent casualties.

**A second, independent finding in the same function, found while enumerating call
sites — real, but its fix needs more care than "make it conditional":**
`monitor.py:699`'s `subprocess.run(..., check=False)` never inspects the return code, and
`monitor.py:700`'s state update advances `last_learn_correction_count` **unconditionally**
— regardless of whether the `kage learn` call succeeded. If Ollama is down or the CLI
ever rejects the flag, those corrections are marked "learned from" and never revisited,
with zero signal anywhere. **However, a plain `returncode == 0` guard is not a complete
fix and trades one failure mode for another**: `subprocess.run` on a missing `kage`
binary raises `FileNotFoundError`, not a non-zero return code, so a bare returncode check
doesn't cover that case at all and the exception would propagate out of
`_maybe_trigger_learn` uncaught. And making the counter conditional converts today's
one-shot silent loss into an **unbounded retry**: if `kage learn` fails for a week
straight, it gets re-invoked on every single digest run with no backoff. That may be the
right trade — retrying is arguably better than silently giving up — but it should be a
deliberate choice with a `try/except` + audit event (the Cycle 37 shape), not a one-line
"free hardening" tacked onto the flag-removal commit. **DECIDED (Chirag, 2026-08-09):
yes, do it, in the same Slice D commit since the function is already open — scoped as
its own reviewed change with a `try/except` + audit event on failure (covering both
`FileNotFoundError` and a non-zero `returncode`), not an unstated behavioural side
effect of removing `--all`.**

**DECIDED (Chirag, 2026-08-09): option (b) — delete the flag.** This is the third review
to reach the same place Cycle 22's own cold review reached: nothing has ever depended on
the promised bypass behaviour, no user has ever received it, and reversing a locked
decision to make a help string true would have been backwards. (Option (a) — threading a
`force: bool` through `run_learning_pass` to bypass the no-corrections skip — was
considered and rejected on exactly that basis.) Slice D implements this: update all 10
references enumerated above (both `README.md` sites and the `monitor.py:693` docstring
included), and update Monitor's trigger + its test to `["kage", "learn"]`. If forcing
past the corrections gate is genuinely wanted later, it is a clean, small, *new* feature
with its own test — not a resurrection of something already reviewed and rejected twice.

### 2.2 `two_pass_gate(interactive=...)` is dead API surface in the security gate

`gate.py:139`:

```python
def two_pass_gate(text: str, *, interactive: bool = False, source: str = "", existing_mapping: dict | None = None) -> tuple[str, dict]:
```

`interactive` is **never read in the body**, and **zero callers pass it** — verified
across all of `src/` and `tests/`. Cycle 27 shipped the interactive review path as the
separate `kage privacy review` CLI command instead, and this parameter is the leftover.

Lower severity than §2.1 (no caller is misled at runtime), but it is dead, advertised
surface on the **22-call-site egress invariant** (pasted count, `grep -rn
"two_pass_gate(" src/kage/*.py` excluding the definition itself — not the 34 or 37
floating around in older docs/memory, both of which are for a different enumeration).
Delete the parameter. It is keyword-only, confirmed zero positional or keyword callers
pass it, so removing it cannot break any call site.

### 2.3 The RUF059 unpacks — cosmetic, but check one thing

6 findings at **5 distinct sites**, not "all six the same shape": `cli.py:711,922,965`
each discard `source` from `identity, project, source = _resolve_context(...)`;
`mcp_server.py:83` discards `source` the same way; `mcp_server.py:355`
(`kage_status`) discards **both** `project` and `source` from the same unpack line,
which is why the rule fires twice at one location. Renaming discards to `_` is safe —
**DECIDED (§9): proceed with the rename, no feature work.** `_resolve_context`'s third
return value is the provenance of the active context (flag / `.kage` marker / sticky),
and `kage where` exists specifically to show it; two of the five discard sites are
`cli.list` and `cli.recall`, which display scoped results without saying what scoped
them. That gap is recorded as a possible future feature in §9, not built here.

---

## 3. Dead code (Cycle 38 §B3) — re-derived, one item is stale

| §B3 item | 2026-07-19 claim | 2026-08-09 reality |
|---|---|---|
| `librarian._bootstrap_catalog` (`librarian.py:89`) | dead, delete | **Still dead** — confirmed zero callers in `src/` and `tests/`. **Delete.** |
| `observe._get_browser_url` (now `observe.py:136`, moved since 2026-07-19) | "dead stub returning `None`, never called" | **NO LONGER TRUE — do not delete.** Cycle 43 Slice B implemented it (real JXA browser-URL capture) and wired it: called at `observe.py:301`, with two tests at `test_observe.py:92,97`. Cycle 38 §B3 is stale here. |
| DORMANT Google OAuth + SSE transport | keep dormant (Chirag, 2026-07-19) | **Unchanged, still dormant, still keep.** `arms._get_google_token:36`, the SSE path, `cli.arm_auth:1000`. Confirms the ASYNC210 annotate-don't-rewrite call in §1.1. |

This is exactly why the INVARIANT ENUMERATION RULE says the reviewer re-runs the grep:
a 3-week-old dead-code list had one entry that had since become live production code
with test coverage. Deleting it on the pitch's authority would have removed a shipped
Cycle 43 feature.

---

## 4. What ships

Five slices, each independently revertable, full suite green after each.

**Slice A — the ruff config (the durable deliverable).** Add `[tool.ruff]` to
`pyproject.toml`: `target-version`, the default select, and a `lint.ignore` list
carrying **one comment per ignored rule** stating why, sourced from §1.1's table. This
is the part that keeps paying: today a `ruff check` is 302 lines of noise nobody reads;
after this it is a short list of genuinely new debt. Config over 182 scattered `# noqa`
comments — one place to read the policy, and no per-line churn in 42 files.

**Slice B — the auto-fixes, run AFTER Slice A's config lands, not before.** This
ordering is load-bearing, confirmed by running the fix under both orderings and
diffing the result. Against a repo with **no config at all**, `--fix` applies ruff's
default fix set, which includes RUF100 "unused noqa" deletions — and RUF100 cannot tell
the difference between a marker that's genuinely stale and one that's suppressing a rule
(`E402`, `ARG001`) simply not in the default *select* yet. Confirmed exactly which of
the 5 real RUF100 sites (§1.1 — not 6, an earlier draft wrongly included `cli.py:1800`,
which isn't flagged under the default rule set at all) are which:
`cli.py:28` is fully stale; `cli.py:39` is **mixed** (its F401 half is genuinely unused,
its E402 half is real); `cli.py:189`, `cli.py:386`, and `privacy.py:108` are **fully
load-bearing**. A config-less `--fix` deletes all of it, including the real E402/ARG001
halves.

**The correct mechanism is `lint.external`, not `lint.ignore` — confirmed the latter
does NOT work.** Tested directly: putting `E402`/`ARG001` in `lint.ignore` leaves RUF100
unchanged (a rule in `ignore` still reports as "non-enabled," and `--fix` still deletes
the marker) — byte-identical to no config at all. `lint.external = ["E402", "ARG001"]`
is the mechanism that actually protects them: re-running `--fix` with that declaration
in place, `cli.py:189`, `cli.py:386`, and `privacy.py:108`'s markers all survive fully
intact, and `cli.py:39`'s F401 half is correctly stripped while its E402 half survives.
**Sequencing: Slice A's config must declare `lint.external = ["E402", "ARG001"]`
(alongside the full `lint.ignore` list for the 182 suppressed rules) BEFORE Slice B runs
`--fix`.** Under that ordering — **and once Slice A's manual noqa fixes (`cli.py:28`
fully removed, `cli.py:39` trimmed) are also actually applied, not just the config in
isolation** — confirmed directly against the real repo (2026-08-09 execution): `ruff
check` reports **115** findings right after Slice A lands, then `--fix` reports **"95
fixed, 23 remaining."** (An earlier verification tested the config alone against a
pristine tree and got 117/97/23 — individually correct for that narrower test, but not
the number Slice A's full, real scope produces; see §1's arithmetic-check correction.)
`I001` import reordering was separately checked for breakage (`cli, engine, serve,
webapi, mcp_server, scout, librarian, monitor` all still import cleanly afterward, no
circular-import or side-effect-order issue found) — the risk in this slice is entirely
the noqa mechanics above, not the import sort itself. One commit, `style:` prefix, no
behaviour change; **read the diff hunk by hunk before committing regardless.**

**Slice C — the 23 manual fixes + `librarian._bootstrap_catalog` deletion.** Each read
individually.
- `guard.py:41`'s zero-width literal → rewrite the character class to use Python
  backslash-u escapes for all four codepoints, instead of the literal invisible
  characters currently in the source. **This exact instruction has twice already been
  written into an earlier draft of this document using literal invisible characters as
  the "escaped" replacement** — a no-op that looks like a fix and changes nothing
  byte-for-byte, caught only because a second cold-review pass decoded this section
  byte-by-byte and found it. Given that history, this bullet deliberately does **not**
  paste the target text here — do not trust any escape sequence copied from this
  document without checking it first. Instead: **the implementer must generate the
  target string with a small script, verify it is pure ASCII, and only then use it in
  the edit** — e.g. build each token as `chr(92) + "u" + "200b"` (etc. for `200c`,
  `200d`, `feff`) rather than typing a literal `\uXXXX` sequence directly, then confirm
  with `all(ord(c) < 128 for c in token)` before it goes anywhere near the file. The
  acceptance test (§7) asserts match *behaviour* against the 4 target codepoints plus a
  negative check against U+200E/U+200F (Cycle 33's carve-out for real bidi marks) —
  never a source-text diff, which would pass on a no-op. This is the one manual fix
  touching security-relevant code and is worth its own commit, separate from the other
  22 unrelated manual fixes in this slice.
- `arms._check_arm_health`'s `subprocess.run` inside `async def` — **do not rewrite to
  `asyncio.to_thread`.** Checked every call site (`cli.py:1842`'s sequential per-arm
  loop, `cli.py:2642`, ~10 tests): each wraps the call in its own fresh
  `asyncio.run(...)`, so the coroutine is the sole occupant of a throwaway event loop
  with nothing else scheduled — blocking it blocks nothing, and a thread-hop rewrite
  would be unrequested complexity for zero measurable benefit. Annotate
  `# noqa: ASYNC221` with the one-line reason instead.
- False positives (`B008` on Typer's `typer.Argument(...)` idiom — not `typer.Option`,
  correcting the rule name — `callback_context`, `log_message(*args)`) get a targeted
  `# noqa` **with a reason**, or a config-level per-file ignore.

**Slice D — DECIDED (§9): the `--all` deletion (§2.1) + `two_pass_gate(interactive=)`
deletion (§2.2) + the `_maybe_trigger_learn` hardening (§2.1).** Small, but this is a
**behaviour change**, so it is its own commit with its own tests. Three parts, all
decided, none conditional:
1. Delete the flag; update **all 10 references enumerated in §2.1** — both `README.md`
   sites (`:229` and `:647`; each currently documents a command that would exit with an
   error otherwise), the `monitor.py:693` docstring (inside the very function this slice
   edits), and Monitor's trigger + `test_monitor.py:797,810`.
2. Harden `monitor._maybe_trigger_learn`'s counter update — **not** a bare
   `returncode == 0` guard (§2.1 rejects that specific shape: it misses
   `subprocess.run`'s `FileNotFoundError` on a missing `kage` binary entirely, and it
   turns a one-shot silent loss into an unbounded per-digest retry with no backoff), but
   the reviewed shape §2.1 specifies — a `try/except` around the subprocess call with an
   audit event on failure, tested for both the `FileNotFoundError` and
   non-zero-`returncode` paths.
3. Delete `two_pass_gate`'s `interactive` parameter — this part touches the 22-site
   egress invariant, so **this slice gets a subagent cold review** (security-critical →
   the refined 2026-06-24 rule), independent of parts 1–2.

**Slice E — `ruff check` in CI.** DECIDED (Chirag, 2026-08-09): yes, as the final commit
in this cycle. This is only viable now that Slice A gives the repo a clean baseline —
enforcing against the pre-existing 302 findings would have been unworkable. The existing
`.github/workflows/ci.yml` has one job (`test`, five steps: checkout → `setup-uv` →
`uv python install` → `uv sync --frozen` (named "Install dependencies") →
`uv run pytest -q`). Add one step after "Install dependencies":

```yaml
      - name: Lint
        run: uvx ruff@0.16.2 check src/kage
```

**Pin the ruff version** (`ruff@0.16.2`, not bare `ruff`) — this document's own §1
argument against inferring `target-version` applies identically here: every count in
this pitch is specific to 0.16.2's default rule set, and an unpinned `uvx ruff` picks up
whatever ruff ships next, which can turn CI red on an unmodified repo the moment a new
default rule lands, with no local reproduction of why.

**Correction (execution, 2026-08-09): do NOT also write out an explicit `select` list in
Slice A's config, despite an earlier draft of this section insisting on it for the same
"pin, don't infer" reason.** Tried it directly: hand-enumerating ruff's default rule-code
prefixes (`E4, E7, E9, F, BLE, S, DTZ, SIM, PLW, RUF, UP, ASYNC, B, C4, FLY, FURB, PIE,
RET, PLR, TRY`) and setting it as `select` produced **453 findings**, not ~115 — a rule
prefix like `S` (flake8-bandit) or `PLR` (pylint-refactor) pulls in many more individual
rule IDs than ruff's actual curated default does, so a hand-rolled prefix list is *not*
equivalent to "the default," just broader. **The correct way to pin reproducibility
turned out to be the CI version pin above (`ruff@0.16.2`), not an explicit `select`** —
leaving `select` unset in `pyproject.toml` and letting ruff's own default apply is what
actually reproduces the verified numbers; the version pin is what stops that default from
silently drifting on a future ruff release. This is the real `[tool.ruff.lint]` shape
that shipped: `target-version`, `external`, `ignore` — no `select` key.

No new dependency (`uvx` already used throughout this cycle's own verification), no new
job, ~4 lines including the version pin. **`ruff check` exits non-zero on ANY finding,
confirmed directly (a single finding → exit 1, no severity tiering) — so Slice E must
land LAST, after A, B, and C have all landed**, not merely after Slice A's config exists.
The count right after Slice A's full scope lands is **115** (confirmed against the real
repo, 2026-08-09), which is `ruff check`'s **fixable-count gotcha**: `--statistics` at
that point reports "**92** fixable," not 95 — 92 are fixable at rest, but `--fix`'s
internal loop surfaces 3 more findings as a side effect of applying those 92
(specifically, `UP017`'s `timezone.utc`→`UTC` rewrites orphan 3 more F401s), so the
cumulative count ruff reports is "Found 118 errors (95 fixed, 23 remaining)" —
115 − 92 = 23, not 115 − 95. **Do not treat "92 fixable" right after Slice A as a sign
Slice A was built wrong; the 95 figure only appears in the `--fix` run's own summary, not
in a pre-fix `--statistics` check.** Only once Slice C's manual fixes bring the count to
the falsifiable **0** (§7 Slice C/E acceptance) does enabling this step in CI pass
cleanly. Slice D (the `--all`/`interactive` deletions) is orthogonal to lint count and
can land before or after E in either order. Sequenced last so the whole cycle merges with
CI already green, not red-then-fixed.

---

## 5. What explicitly does NOT ship (and why)

Cycles 48 v1/v2 were each found badly wrong by cold review for trying to close a whole
list in one cycle, and had to be re-cut into four small slices; Cycle 51's renumbering
was deferred for the same over-scoping reason. This section is that lesson applied
up-front rather than after a failed review.

- **§B2 DRY helpers — deferred to Cycle 38, not dropped.** Re-derived counts below;
  Cycle 38 §B7.4 already says to fold these in opportunistically *while the same files
  are open for the split*, which is the right home. Doing them now means touching the
  same 6 files twice.
- **§B1a (three ask-pipeline copies) and §B7 (`cli.py` split)** — untouched. Both are
  large, both have real cold-review-identified traps, and §B5's own recommended order
  puts hygiene *first*. Numbers refreshed in §6.
- **E501 / `ruff format`** — Cycle 38 open question 3 resolved this as a separate
  standalone `style:` commit after Part B. Honoured.
- **BLE001's 121 sites** — suppressed with a pointer, not fixed. A real per-site audit is
  a Cycle-37-shaped cycle of its own ("fail-loud cleanup Part C"), with judgment on every
  site. Pretending 121 blind-excepts can be cleared in a lint pass is exactly the
  over-scoping this section exists to prevent.

### Re-derived §B2 counts (for Cycle 38's use — every one has drifted or was imprecise)

| # | Pattern | Cycle 38 said | **Actual, 2026-08-09** |
|---|---|---|---|
| B2a | provider-config merge | ~11 | **5 full merges** (`cli:1385`, `librarian:1033`, `scout:393`, `scout:646`, `monitor:531`) + **6 partial** `DEFAULT_PROVIDERS.get(x, {})`-only (`cloud:113`, `cli:1405/1605/1789/2178`, `mcp_server:181`). The "~11" total was right; the *shapes* differ and a single helper must cover both. Note `scout.py:389`'s own docstring already admits it: *"same as cloud.py:98-105"*. |
| B2b | audit-timestamp boilerplate | 39 *(v2, corrected down from 51)* | **63** — grew by 24 across Cycles 39–55. Exact command: `grep -rn 'isoformat(timespec="seconds")' src/kage/*.py \| wc -l` → 63, per-file: `scout` 15, `cli` 11, `webapi` 11, `librarian` 8, `mcp_server` 5, `calendar_write` 3, `engine` 3, `arms` 2, `observe` 2, `claude_usage`/`gate`/`warm_producers` 1 each. (A looser grep for the general "stamp a ts" shape returns a different, non-matching number — the exact literal pattern above is the one that reproduces this table; use it verbatim on re-derivation, not a paraphrase of it.) The v2 NIT still stands (self-stamp only when the caller doesn't pass `ts`). |
| B2c | ADK runner dance | 6 | **6 — exact.** `monitor` ×3 (637/668/789), `scout` ×2 (593/655), `librarian` ×1 (1084). |
| B2d | inline `len(x) // 4` | 4 | **4 — exact.** `cli:2182`, `mcp_server:186`, `session:103`, `session:149`; canonical `budget.estimate_tokens` is `budget.py:12`. |
| B2e | Ollama `/api/generate` payload | 4 | **4 — exact.** `cli:1082`, `cli:1417`, `mcp_server:320`, `guard:147`. |

---

## 6. Cycle 38 status — numbers refreshed, scope narrowed, still deferred

Cycle 38 keeps its number and its remaining scope (§B1a + §B7). Its §B3/§B4 move here.
Its structural enumerations have drifted since 2026-07-19 and **must not be trusted as
written** — refreshed below, re-derived from source:

| Cycle 38 §B6/§B7 claim | 2026-07-19 | **2026-08-09** |
|---|---|---|
| `cli.py` LOC | 3048 | **3118** |
| whole-codebase LOC | 10,769 (37 modules) | **12,820** |
| Typer commands / helpers in `cli.py` | 59 / 43 | **60 / 42** (103 module-level `def`/`async def`s — 2 are `async def`, missed by a `def`-only grep the first time this was counted) |
| modules importing `cli` internals | 5 | **5 — unchanged, exact.** `engine`, `mcp_server`, `serve` (via `import cli as _cli`); `scout` (`_search`, `_disclosure_gate`); `webapi` (`_connect`, `_reindex_run`, 5 path constants) |
| distinct `_cli.X` symbols | "25" (list had 26) | **26** — the pitch's *list* was right, its *count* was off by one |
| `cli.X` refs in tests | 845 | **876** |
| `monkeypatch.setattr(cli, …)` | ~585 | **593** (`test_cli` 534, `test_engine` 40, `test_stream` 12, `eval_retrieval` 5, `test_serve` 2) |
| `cli.app` in tests | 283 | **297** |
| test suite | 1162–1163 | **1414** |

**Two risk re-rankings Cycle 38 got wrong**, both material to §B7's step order:

- **Step 6 (`_search` cluster) is worse than ranked.** `monkeypatch.setattr(cli, "_search")`
  is **94**, not the 28 §B7.2 recorded — on top of the 82 `cli._embed`, 67 `_get_chroma`,
  16 `_allowed_note_ids`, 11 `_search_fts`, 7 `_search_vec`. Already ranked HIGHEST; the
  margin is bigger than believed.
- **Step 11 (`_save`) is NOT high risk — the "119 patches" figure is wrong.**
  `monkeypatch.setattr(cli, "_save")` is **0**. There are 135 `cli._save` *references* in
  tests, but not one is a patch on it — v2 conflated references with patch points. The
  real §B7.4 risk order by patch count is `_search` (94) → `_embed` (82) → `_post_json`
  (69) → `_get_chroma` (67) → `_call_cloud` (40), with `_save` far down the list.

Also worth recording: the `runtime.*` seams §B7.2 prescribes as the migration target are
**already load-bearing in the suite today** — `runtime.config` 57, `runtime.store` 30,
`runtime.vector` 18, `runtime.embed` 18, `runtime.cloud` 21. The migration path is a
well-worn one, not a theory.

---

## 7. Dev workflow + verification

Standard 7-step gate. Slices B and C are mechanical -> cloud-inline review. **Slice D
additionally gets a subagent cold review** (touches `gate.two_pass_gate`, on the
**22-site** egress invariant -- see section 2.2) per the 2026-06-24 refinement.

```
uv run pytest -q                          # baseline 1414, must stay 1414+ after every slice
uvx ruff check src/kage --statistics      # 302 -> 115 once Slice A's full scope lands (config + 2 manual noqa fixes) -> 23 after Slice B's --fix -> ~0 after Slice C (a `# noqa` suppresses the finding entirely, not just annotates it visibly)
uvx vulture src/kage --min-confidence 80  # 5 -> expect 2 (the ADK/log_message false positives)
```

Per-slice acceptance:
- **A**: `ruff check` drops to **115** remaining immediately once BOTH parts of Slice A
  land — the config AND the 2 manual noqa fixes (`cli.py:28` fully removed, `cli.py:39`
  trimmed); confirmed against the real repo, 2026-08-09 (an earlier, config-only test had
  reported 117 — correct for that narrower scope, not for Slice A's actual full scope);
  every ignore has a comment; `target-version = "py311"` is pinned explicitly (not left
  to inference from `requires-python`); **`E402` and `ARG001` go in `lint.external`, not
  `lint.ignore`** (confirmed `ignore` does not stop RUF100 from deleting the markers --
  only `external` does; see section 4 Slice B); **`lint.select` is left UNSET, not
  hand-enumerated** — a hand-rolled prefix list was tried and produced 453 findings, not
  ~115 (see section 4 Slice E for why); reproducibility comes from Slice E's CI version
  pin (`ruff@0.16.2`), not from an explicit `select`.
- **B**: run only after A lands. `ruff check src/kage --statistics` reports **exactly
  23** remaining -- the falsifiable check. This number is only correct measured *after*
  Slice A's FULL scope is in place (config + both manual noqa fixes); a config-less
  scratch run gives a different, misleading number (205), and a config-only run (without
  the manual noqa fixes) also gives a different number that isn't the real target.
  Diff reviewed hunk-by-hunk; confirm the only `# noqa` content removed is `cli.py:28`'s
  full marker and the F401 half of `cli.py:39`'s -- `cli.py:189/386` and `privacy.py:108`
  must survive fully intact.
- **C**: `guard.py` gets a new test asserting `_ZERO_WIDTH_RE.fullmatch` succeeds on each
  of the 4 target codepoints (U+200B, U+200C, U+200D, U+FEFF) individually, and fails on
  U+200E/U+200F (Cycle 33's deliberate carve-out for legitimate RLM/LRM marks). The test
  must assert match behaviour, not diff source text -- a source-text-only check would
  pass on an accidental no-op edit (this exact mistake has already happened twice while
  drafting this document; see section 4 Slice C for the construction method that avoids
  a third). `arms._check_arm_health` gets a `# noqa: ASYNC221` with its one-line reason,
  no behavior change, no new test needed (nothing changed at runtime).
- **D**: three tests, one per decided part (§4 Slice D), each **failing on the current
  code**: (1) `kage learn --all` exits nonzero (the flag is deleted, per the DECIDED
  choice — this is not an "or," the implement-instead branch was considered and rejected
  in §2.1) and `two_pass_gate` rejects an `interactive=` kwarg; (2) the
  `_maybe_trigger_learn` hardening's test must cover **both** failure paths it's scoped
  around — a non-zero `returncode` (counter must not advance, audit event recorded) and a
  missing `kage` binary raising `FileNotFoundError` (must not propagate uncaught, audit
  event recorded) — not just "counter does not advance," which a bare `returncode` check
  would pass while still leaving the `FileNotFoundError` path uncaught. Cycle 49's
  lesson: a test that cannot distinguish the two behaviours is not a test.
- **E**: `.github/workflows/ci.yml`'s new Lint step must be added **only after** Slice C
  lands, and the falsifiable check is that `uvx ruff@0.16.2 check src/kage` exits **0**
  on the tree as of Slice C's completion (not "~0" — ruff has no severity tiering, any
  single finding is exit 1, confirmed directly). If this criterion is checked
  immediately after Slice A alone (before B/C land), it is *expected* to fail — that is
  not a regression, it's why Slice E is sequenced last (see §4 Slice E for why "94
  fixable" appearing at that intermediate point is not itself a bug either).

### Practical blocker to clear first

The working tree is **not clean**: `src/kage/serve.py`, `src/kage/static/cockpit.html`,
and `tests/test_serve.py` are modified (the Cycle 55 follow-on runbook-link work), plus
7 untracked docs (this pitch included) and 2 untracked scripts. A `ruff --fix` sweep
across `src/` would entangle with the uncommitted `serve.py` change and make the
`style:` commit unreviewable. **Commit or stash that work before Slice B.**

---

## 8. Ponytail check

The lazy read of this cycle is "run `--fix`, commit." That is Slice B only, and it is
the *least* valuable of the five slices — it changes no behaviour and fixes no bug. The
three things worth the cycle are Slice A (write the policy down once, so the next scan
is readable), Slice D (two real bugs, one of them a locked decision now, not a
recommendation), and Slice E (the config only pays off long-term if something enforces
it — Slice A alone gives one clean day, not a durable property). Slice C is the tax in
between, and Slice E is the one-time cost of making Slice A's benefit permanent rather
than a snapshot that quietly rots the moment the next PR adds an unreviewed `except
Exception`. Ponytail rung 1 applies to Slice E specifically: does it need to be built?
Yes — a config with nothing enforcing it degrades exactly the way the pre-Slice-A state
did, over an unknown number of future cycles, and re-auditing 302 findings from scratch
once is already the thing this cycle exists to avoid repeating.

The genuinely lazy move that this pitch **does** take: 182 findings get a config entry
instead of 182 code edits. Deletion and non-action over addition.

One deliberate simplification worth naming: **BLE001's 121 sites, and the 29 S110/S112
sites, are suppressed without being audited.** The ceiling is not hypothetical — the
2026-08-09 cold review spot-checked a sample and found **three real instances already**
(§10, M1/M2/M6), one of which (`monitor.py:86`) silently regresses a bug CLAUDE.md
records as fixed. That is direct, current-tree evidence for exactly the risk this
paragraph used to state only abstractly by citing Cycles 30.3/37/49. The upgrade path is
a "fail-loud Part C" cycle that reads all 150 (121+29) with judgment, starting from the
3 confirmed hits and the observation that `gate.py`/`privacy.py` — the two modules on
the egress invariant — have **zero** BLE001 between them, which is real evidence the
suppression is *safer on the security-critical path* than on the rest of the codebase.
Suppressing the rest is honest only because the config comment says so and names the 3
known hits as a reason to keep the follow-up cycle real, not aspirational.

---

## 9. Decisions (locked 2026-08-09)

All three questions this pitch raised have been decided by Chirag. Recorded here for
the historical trail; the locked decisions themselves are stated inline at each site
(§2.1, §4 Slice E, below).

1. **`kage learn --all` (§2.1) — DECIDED: delete it.** Option (b). Slice D implements
   this — see §2.1 for the full 10-site reference list and §4 Slice D for the commit
   scope, including what NOT to bundle into it (the bare `returncode` hardening).
2. **`ruff` in CI — DECIDED: yes, as Slice E, sequenced last.** See §4 Slice E for the
   exact 3-line workflow addition and why it must land after Slices A/B/C rather than
   right after Slice A.
3. **`_resolve_context`'s discarded `source` (§2.3) — DECIDED: not now, record only.**
   No feature work in this cycle. The renames to `_` proceed as specified in §1.1's
   RUF059 row; the possible `kage list`/`kage recall` provenance-display feature is
   recorded here, not built, and not tracked under a cycle number — pick it up as its
   own pitch if it's ever wanted.

---

## 10. Cold review #1 findings (2026-08-09) — incorporated above, source record kept here

Independent subagent cold review, re-derived every scan number from source rather than
trusting this doc's v1. Five BLOCKERS forced rewrites (all folded into §1.1/§4/§7 above);
this section is the permanent record of what was wrong and what was newly found, so the
next reader doesn't have to reconstruct it from the diff.

**Confirmed independently, all correct in v1 and unchanged:** the 302/97 scan totals, the
182/120 split arithmetic and rule assignment, "no ruff config exists today," the vulture
5-hit list, both bug findings in §2.1/§2.2 (though §2.1's severity/precedent was
incomplete — now fixed), every §3 dead-code row, every §6 structural number except the
helper-count nit, and all five §5 B2 counts (B2a/c/d/e exact; B2b's 63 reconfirmed with
the exact grep pasted in §5, refuting the reviewer's own claim that it wasn't
reproducible — a second-review correction *of* the first review, done directly against
source rather than accepted on say-so).

**Blockers found and fixed:**
1. Slice B's `ruff --fix`, run before a config existed, deletes 5 `# noqa` markers — 4 of
   them load-bearing (`E402`×2, `ARG001`×1 on the exact dead-parameter pattern §2.2
   argues is worth a cycle) — not "stale" as v1's RUF100 row claimed. Fixed: §4 Slice B
   now sequences after Slice A, and Slice A must add `E402`/`ARG001` to the ignore set first.
2. The `asyncio.to_thread` rewrite for `arms._check_arm_health` was unjustified — every
   real caller wraps it in its own throwaway `asyncio.run()`, so nothing is blocked.
   Fixed: annotate-only, no rewrite.
3. §2.1 framed the `--all` skip behaviour as newly discovered; it is a decision Cycle
   22's own cold review already locked (`MINOR 4`), and Cycle 24 separately flagged the
   flag as a "dead trigger." Fixed: full precedent and 8-site enumeration now in §2.1.
4. §4 Slice D under-scoped the deletion to 2 files; the real reference count is 8,
   including `README.md`. Fixed: full list pasted in §2.1, Slice D updated.
5. The `guard.py:41` fix was specified using literal invisible characters as the
   "escaped" replacement — a no-op that would pass a source-text-diff check. Fixed: §1.1
   and §7 now specify match-behaviour testing and explicit ASCII-escape authoring.

**Should-fix, folded in:** SIM115's "would break locking in 4 places" was true for 2 of
6, not 4 (§1.1, row corrected to state per-pair reasoning). §1.1's S110/S112 "collapsed
back" framing overstated a coincidence; corrected to state Cycle 37's 4 fixed sites are
confirmed absent from today's 29, which are unaudited, not previously reviewed. `--fix`
applies 100 fixes ending at 205, not "97" *(this v2-stage correction was itself measured
under the wrong ordering and was reversed back to 97/23 by cold review #2 — see §11 item
4; treat this bullet as history, not current guidance)*. Cycle 38's 814-finding cause is
now stated as unverified rather than asserted. DTZ011/005/007's `scout.py:164` carved out
from the "all 21 deliberate" claim (§1.1). B008's cited API corrected from
`typer.Option` to `typer.Argument` (§4 Slice C).

**Nits folded in:** helper count corrected 40→42 of 103 total defs (2 `async def`s were
missed by the first `def`-only grep); `observe._get_browser_url`'s line number updated to
its current location (§3); `target-version` pinning now explicit in §1 and §7 (a 16-item
UP017/UP041/FURB162 swing depends on it); `two_pass_gate` call-site count corrected
34→22, pasted grep (§2.2).

**New findings from the review, verified directly against source before inclusion here
(not accepted on the reviewer's say-so):**
- **`monitor.py:86`** (`_digest_impl`'s Scout-elapsed calc) — `except Exception: pass`
  around the `hours_since_scout_run` computation. A malformed `scout_last_run` silently
  reverts to the exact bug CLAUDE.md documents as fixed (Monitor firing "Scout hasn't run
  in 48h" regardless of actual elapsed time). Confirmed by direct read. Folds into the
  BLE001/S110 config comment as the concrete example, and is a first BLE001-audit
  candidate whenever "fail-loud Part C" happens.
- **`calendar_write.py:204`** (`get_queue`) — `except Exception: continue` silently drops
  a corrupt proposal file from the HITL approval queue with zero signal to the user. This
  is kage's only write-arm approval surface — the same class of seam as Cycle 51.1's
  approve-delete bug and Cycle 49's queue-identity bug. Confirmed by direct read.
- **`learn.py:183`** (inside `run_learning_pass`, directly underneath §2.1's subject
  function) — a DB error is swallowed and produces the identical `("", "", [])` return as
  "no matching corrections," so a broken/locked `kage.db` prints the same
  `[kage] No matching corrections for {cls} — skipping` as a genuinely empty result.
  Confirmed by direct read. Recorded for whenever `--all`/`force` is revisited (§2.1
  option (a), if ever chosen later) — this is the first thing that would need fixing.
- **`monitor.py:785`** (`_digest_impl`'s mdfind "Files opened today" block, Cycle 43) —
  `except Exception: pass` can drop that entire digest section silently. Confirmed by
  direct read. Lower severity than the other three; noted because it's the *newest* of
  the 25 S110 sites, which is itself evidence these are not all reviewed legacy debt.
- **`gate.py` and `privacy.py` — zero BLE001 between them**, confirmed via
  `uvx ruff check src/kage/gate.py src/kage/privacy.py --select BLE001` (no output). This
  is genuinely reassuring evidence for §8's suppression call: the two modules on the
  egress invariant are clean, so the unaudited risk concentrates in the arm/monitor/scout
  layer, not the security-critical path.

**Not incorporated, and why:** the reviewer's B2b "not reproducible" claim (S2) was
itself checked against the exact pattern in this doc and reproduces exactly — see §5's
note. Recorded as an example that a second pass cross-checking a first pass's own
findings is still worth doing, not just first-pass-vs-source.

## 11. Cold review #2 findings (2026-08-09) — the second pass, checking the first pass's fixes rather than trusting them

Independent subagent, given the v2 document and told explicitly not to assume the v1→v2
fixes were correct. Six blockers, three of which were **v1's original findings
re-occurring** rather than new mistakes — the strongest evidence yet that a second pass
on a corrected document earns its cost:

1. **The `guard.py` fix specimen was still literal invisible characters** — v1's exact
   bug #5, recommitted. The warning prose from §10's "fixed" claim was added; the four
   character specimens themselves were not re-authored. Decoded byte-by-byte and
   confirmed. **Fixed differently this time**: rather than attempt a fourth transcription
   (which had now failed twice in this document alone — once in the original guard.py fix
   and once more while writing v2's own §10 changelog describing that fix), §4 Slice C
   now deliberately gives a **verification-based construction method** instead of a
   pasted specimen — build the token programmatically, assert it's pure ASCII, only then
   use it. The three other spots in this document that had independently accumulated the
   same literal-character bug (§1.1's PLE2515 row, this section, and §7's acceptance
   criteria) are also fixed — confirmed via a full-document byte scan for the six
   dangerous codepoints, now zero hits anywhere.
2. **`lint.ignore` doesn't work — confirmed empirically.** v2 prescribed adding
   `E402`/`ARG001` to `lint.ignore` to stop RUF100 from deleting their markers. Tested
   directly: a rule in `ignore` still reports as "non-enabled" and RUF100 still deletes
   the marker — byte-identical output to no config at all. `lint.external` is the
   mechanism that actually works, confirmed by re-running `--fix` with it declared and
   observing the markers survive. Fixed throughout §1.1, §4 Slice B, §7.
3. **The RUF100 stale/load-bearing split had 2 wrong cells, and an extraneous 6th site.**
   Re-verified every one of the (real) 5 sites individually by checking whether the
   suppressed symbol is genuinely used elsewhere in the file. Corrected: `cli.py:189` is
   **fully** load-bearing (both halves survive under the correct config, not "half
   stale"); `cli.py:39` is genuinely mixed (F401 half stale, E402 half real — the two
   were conflated in v2's telling); `cli.py:1800` was never one of the 5 real RUF100
   findings at all — it only appears as a "finding" when `--select RUF100` is run in
   isolation, which is a measurement artifact (isolating one rule makes every other rule
   read as "non-enabled"). Ironically the same mistake the reviewer accused v1 of making.
4. **"205 remaining" was measured under the wrong ordering** — a config-less scratch
   copy, the exact ordering v2 itself declared a blocker and reversed. Measured correctly
   this time: with Slice A's full config in place *first* (182 rules in `lint.ignore`,
   `E402`/`ARG001` in `lint.external`), `ruff check` reports **117** immediately, and
   `--fix` reports **"97 fixed, 23 remaining."** This is v1's original 97/23 split,
   independently reconfirmed under the correct sequencing rather than v2's incorrect
   "improvement" to 100/205. Fixed in §1's arithmetic check, §4 Slice B, and §7.
5. **§2.1's enumeration was still short by 2** — missing `README.md:647` (a second README
   site) and `monitor.py:693` (the docstring of the very function Slice D edits). Both
   added; the enumeration is now 10 sites, re-grepped fresh rather than incrementally
   patched from the 8-site v2 list.
6. **§7 still said "34-site"** after §2.2/§10 had already corrected the figure to 22 — a
   stale copy the v2 edit pass missed. Fixed; both places now say 22, sourced from one
   pasted grep in §2.2.

**Should-fix items, resolved:** the Cycle 24 "Dead trigger" citation was overstated — read
in full, its actual finding is that no `--librarian` counter path existed yet, not that
`--all` itself was inert; downgraded to incidental context, with Cycle 22's MINOR 4
standing as the real precedent. The `monitor.py:699` "free hardening" is real but its
justification was thin — a bare `returncode` check doesn't cover `FileNotFoundError`, and
making the counter conditional trades a silent one-shot loss for an unbounded retry loop;
now scoped as its own reviewed sub-change with an audit event, not an unstated side
effect. Both `monitor.py:699`→`700` and `budget.py:17`→`12` line-reference nits fixed
(verified directly).

**One reviewer claim checked and refuted, not accepted:** the second review asserted
`runtime.store`/`runtime.cloud`'s seam-usage counts (30/21) don't reproduce and should be
9/16. Re-grepped both attribute-style (`setattr(runtime.store, ...)`) and dict-style
(`setattr(runtime, "store", ...)`) patch forms separately and summed: `store` = 21+9 =
**30**, `cloud` = 5+16 = **21** — the original §6 figures were right; the reviewer's grep
only caught one of the two patch styles. No change made to §6.

**Second cold review pass: complete, this section is its record.** All 6 blockers and the
should-fix items above are now incorporated into the document body (§1, §2.1, §2.2, §4,
§7). Given that two consecutive passes each found real, distinct defects — including one
pass re-committing the other's exact bug — a third pass was run before any implementation
began, scoped exactly as recommended: (a) re-verified the `guard.py` construction method
produces a correct, non-no-op fix when actually executed, and (b) re-ran the two headline
ruff numbers from scratch. **Both held up — see §12.** A fourth pass then verified the
decisions Chirag locked in §9 were correctly propagated everywhere the document
instructs a build, which they initially were not (§13).

---

## 12. Cold review #3 findings (2026-08-09) — narrow re-verification, both held up

Scope, per §11's own recommendation: (a) re-check the `guard.py` construction method
against a real execution, not just its written specification; (b) re-derive the two
headline ruff numbers (117 after Slice A, 23 after Slice B) one more time, since the
document had gotten a version of this number wrong twice before landing on it.

**Both survived.** A full-document byte scan for the six dangerous codepoints
(U+200B/200C/200D/FEFF/200E/200F) found zero hits. The reviewer executed the
construction method exactly as specified in §4 Slice C (`chr(92) + "u" + "200b"`, etc.,
asserting pure-ASCII before use), compiled the resulting regex, and confirmed it matches
U+200B/C/D/FEFF and rejects U+200E/F — a correct, non-no-op fix, not merely a
plausible-looking specification. The ruff numbers reproduced exactly: baseline 302/97
(182+120 split cell-for-cell), `--isolated` 286, and — critically — a scratch copy with
Slice A's actual config (`target-version="py311"`, `external=["E402","ARG001"]`,
`ignore=[8 groups]`) reported **117** before `--fix` and **"97 fixed, 23 remaining"**
after, with every individual `# noqa` marker surviving or being trimmed exactly as §1.1
predicts (`cli.py:28` fully removed, `cli.py:39`'s F401 half dropped and E402 half kept,
`cli.py:189/386` and `privacy.py:108` fully intact).

What this pass caught instead was a **new instance of the same failure shape** the first
two passes had already exhibited: corrections landing in the section that *discusses*
them but not in §4/§7, the sections that actually *instruct the build*. Four one-line
mismatches — Slice D's reference count (8 vs. the corrected 10), Slice D's prescribed
`_maybe_trigger_learn` fix (the bare `returncode` shape §2.1 explicitly rejects, still
written into §4), §1.1's `typer.Option`/`typer.Argument` naming, and §5's stale
`budget.py:17` vs. §11's claimed `:12` — plus a duplicated `**D**:` acceptance bullet
left over from an earlier surgical edit, and a "~2 after Slice C" figure that ignored
`# noqa` suppressing a finding entirely rather than merely flagging it. All six fixed
directly against source, verified individually rather than batch-trusted.

**Verdict from this pass:** safe for a go/no-go decision. The remaining defects were
proofreading-class (one-line cross-references), not analysis-class (a wrong number or a
broken mechanism) — the first time a pass on this document ended without a load-bearing
number or mechanism needing correction.

---

## 13. Cold review #4 findings (2026-08-09) — decisions locked, then checked for the same propagation failure

Immediately after §12, Chirag locked all three of §9's then-open questions: delete
`kage learn --all` (not implement it), add `ruff check` to CI as a new Slice E sequenced
after A/B/C, and leave the `_resolve_context` `source`-provenance question recorded but
unbuilt. §9 was rewritten from an open-questions list into a decision log, Slice E was
added to §4 with an exact CI workflow diff, and a fourth cold review checked whether this
editing pass reproduced the exact propagation failure §12 had just named.

**It did — a fourth time, in the same two sections.** Independently re-executed
everything checkable: the byte scan (zero hits, confirmed again), the full Slice A+B
chain (117 → "97 fixed, 23 remaining" → 23, reproduced exactly), `ruff check`'s exit-code
behavior (confirmed: any single finding is exit 1, no severity tiering — so the
"Slice E must run after C, not right after A" reasoning is actually correct, not merely
self-consistent), and the real `.github/workflows/ci.yml`'s structure (five steps, not
four — the pitch had undercounted it by one, the same INVARIANT ENUMERATION shape as
prior passes, though with zero functional impact since the YAML anchor point was still
correct). Real defects found:

1. **§7's Slice D acceptance criterion still presented the locked `--all` deletion as an
   open "or"** between deleting and implementing the flag — the DECIDED marker had
   reached §2.1 and §9 but not §7.
2. **Slice E had no acceptance criterion in §7 at all**, and its own prose pointed at a
   "§7 Slice C acceptance" count that doesn't exist there (Slice C's §7 bullet is about
   the `guard.py` test, not a number).
3. **The CI step was unpinned** (`uvx ruff` resolves latest at runtime) — flagged as
   inconsistent with this very document's own insistence, earlier, on pinning
   `target-version` explicitly rather than trusting inference.
4. **A genuine fixable-count trap**: `--statistics` measured immediately after Slice A
   alone reports "94 fixable," not 97 — the 97 only appears in `--fix`'s own summary,
   because its internal loop surfaces 3 more findings (orphaned F401s from UP017's
   rewrites) as a side effect of fixing the first 94. Undocumented, this reads as
   evidence Slice A was built wrong at exactly the moment someone is most likely to
   check.
5. **The `monitor._maybe_trigger_learn` hardening was the one item §9 claimed was fully
   decided that in fact still carried three separate "if this is done" hedges** across
   §2.1, §4, and §7 — an undecided sub-item quietly living inside a slice §9 described
   as closed.
6. Two ci.yml enumeration/framing nits (the missing "Install Python" step; §8's ponytail
   check not mentioning the new Slice E at all, the one addition in the whole document
   with no rung-1 "does this need to be built" justification attached).

All six fixed directly against source: §7 rewritten with a corrected Slice D bullet and
a new Slice E bullet with a falsifiable, achievable target (exit 0, confirmed reachable
from the 23 residuals — every one is covered by an existing Slice C prescription); the CI
step pinned to `ruff@0.16.2` with Slice A's rule selection made explicit rather than
implicit; the fixable-count trap explained inline in Slice E; the `_maybe_trigger_learn`
hardening promoted from "recommendation"/conditional to a third DECIDED, non-optional
part of Slice D, propagated identically into §2.1, §4, and §7; the ci.yml step count and
§8's Slice E justification both corrected.

**Verdict from this pass:** not yet safe to execute from, specifically because of items
1 and 2 above — an implementer working from §7 alone (the acceptance-criteria section)
would have guessed on Slice D and had nothing to check Slice E against. With those two
fixed, the reviewer's own assessment was that the gap remaining was "~20 minutes of
editing, not analysis" — every number and mechanism it re-executed held up on the first
try this time; only the propagation to §7 had lagged.

**Running count: four cold reviews, four distinct real defect sets, the propagation
failure (a decision or fix landing in one section but not every section that needed it)
recurring in three of the four.** This is now the single most-repeated lesson from this
document's own history, and is recorded here for that reason as much as for the specific
fixes: **§4 and §7 are the normative sections.** Any future correction to this pitch
should be written into §4 (what ships) and §7 (how it's verified) first, with narrative
sections like §2.1/§2.2 treated as commentary that must match them — not the reverse.

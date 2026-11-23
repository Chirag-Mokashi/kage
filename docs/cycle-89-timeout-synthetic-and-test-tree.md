# Cycle 89 — a timeout traceback, a fake model, and a drifted test tree

*Status: **SHIPPED 2026-11-23 in v0.76.0**, all three slices (built 2026-11-17; released when
Chirag asked, with Cycle 90 S1b). Three small backlog items clubbed because they share one shape:
**kage shows something confidently wrong, or lets a number rot silently.** Three independent
cold reviews ran after the build; see §9. They found CI red on a total this doc had derived by
arithmetic, found slice C had reverted three correct README counts and four committed CLAUDE.md
entries from a stale snapshot, and falsified three claims made here — all corrected in place,
with the correction stated rather than overwritten. Ten further findings are open and recorded
in `docs/backlog.md`, the sharpest of them outside this cycle's own diff. The sentence "Nothing
here is recalled" appeared in this status line before any of that was caught; the measurements
were real, but several were re-used after they had gone stale, which reads the same and is not
the same.*

*Number claimed per the doc-naming rule: the highest `cycle-<N>-*.md` in `docs/` is **88**
(computed, including untracked pitches — 78 and 82 are untracked but claimed). 86 has no doc
but is claimed for the mail-brief producer in
`docs/agent-council-and-workshop-brainstorm-2026-10-23.md`, so this takes **89**. `grep -rn
"Cycle 89\|cycle-89"` across `docs/ CLAUDE.md README.md CHANGELOG.md .claude/` returned zero
hits before drafting.*

---

## 1. Why these three together

Not a theme invented to justify a bundle. Each one is a surface that **answers wrongly without
failing**:

- **A** — `kage ask` prints a Rich traceback instead of its own error message, so a slow Ollama
  looks like a kage crash.
- **B** — the cockpit's usage widget has shown a **fake 11th model** called `<synthetic>` since
  the endpoint shipped. It is harness junk, currently at **483 requests**.
- **C** — `README.md`'s per-file test tree has drifted on **6 files**, and nothing enforces it,
  so it rots between releases.

All three are small, independently testable, and touch no shared runtime surface. That is the
whole reason they are clubbed: they can be sequenced, and any one can be dropped without
affecting the others.

---

## 2. Slice A — `kage ask` crashes when Ollama is slow

**Backlog item:** *"`kage ask` crashes with a traceback when Ollama is slow (found 2026-11-09)."*

### 2.1 What the backlog got right, and the half it missed

The entry says to catch `TimeoutError` at `src/kage/cli/commands/ask.py:329`. That is correct
but **incomplete**, and the gap was only found by running an experiment rather than reasoning
about the exception hierarchy.

```
=== ACT 1: READ timeout (server accepted the connection, never replied) ===
  type               = TimeoutError
  isinstance URLError     = False      <-- the reported bug: escapes the handler
  isinstance TimeoutError = True

=== ACT 2: CONNECT timeout (blackhole IP 10.255.255.1) ===
  type               = URLError
  isinstance TimeoutError = False
  .reason            = TimeoutError    <-- lands in the URLError branch, wrong message

=== CONTROL: connection refused (nothing listening) ===
  type               = URLError
  .reason            = ConnectionRefusedError   <-- the message is correct for this case
```

Reproduce with the script in §2.5. **There are two timeout shapes, not one**, and the existing
message is wrong for both:

| failure | exception | message today | correct |
|---|---|---|---|
| Ollama accepted, never answered | bare `TimeoutError` | **full traceback** | timed out |
| Ollama unreachable, connect timed out | `URLError(.reason=TimeoutError)` | "Is Ollama running?" | timed out |
| Ollama genuinely down | `URLError(.reason=ConnectionRefusedError)` | "Is Ollama running?" | correct already |

`_http._post_json` does **not** wrap exceptions — it is a bare
`_OPENER.open(req, timeout=timeout)` — so whatever `urllib` raises reaches the caller.
`URLError` and `TimeoutError` are siblings (both `OSError`), with no subclass relationship
between them, so **handler order is irrelevant**.

### 2.2 INVARIANT ENUMERATION — every `URLError` handler in `src/kage/`

The backlog says to check the other local-call sites before fixing only this one. Done, and the
answer is **there are no others**. Grep output pasted rather than described:

```
src/kage/answer.py:101   except (urllib.error.URLError, KeyError, TimeoutError) as exc:      OK
src/kage/embed.py:29     except (urllib.error.URLError, TimeoutError) as e:                  OK
src/kage/embed.py:40     except (urllib.error.URLError, TimeoutError, ValueError):           OK
src/kage/cloud.py:159    except (urllib.error.URLError, KeyError, IndexError, TimeoutError)   OK
src/kage/webapi.py:350   except URLError as exc:            + trailing `except Exception`    OK
src/kage/webapi.py:379   except URLError as exc:            + trailing `except Exception`    OK
src/kage/webapi.py:495   except URLError as exc:            + trailing `except Exception`    OK
src/kage/cli/commands/ask.py:330  except urllib.error.URLError:   NO catch-all              <-- BUG
```

A first pass read this as "4 of 8 unprotected" and was **wrong** — the three `webapi.py` sites
have a trailing `except Exception` that catches `TimeoutError`, audits it, and returns a reason
string. They degrade correctly; they merely produce a less specific message than they could.
That is recorded here because the wrong reading is the tempting one.

`ask.py` has exactly one `_post_json` call. The message string
(`"Can't reach the local model. …"`) appears at exactly one place in `src/`.

### 2.3 The change

**REVISED 2026-11-17 after a third shape hit live.** The first version of this section listed
exception *types* to add (`TimeoutError`, plus a `.reason` check). While dispatching this very
slice's spec to local Qwen3, `kage ask` **crashed at the line being fixed** with:

```
RemoteDisconnected: Remote end closed connection without response
  .../cli/commands/ask.py:329  out = _http._post_json(...)
  .../cli/commands/ask.py:330  except urllib.error.URLError:     <-- did not catch it
```

Ollama had dropped the connection (reachable again seconds later, 82% memory free, no model
resident — a transient unload). That is a **third** failure shape, and it proves the
type-list approach is whack-a-mole. Measured hierarchy:

| exception | `OSError`? | `URLError`? | `TimeoutError`? | `HTTPException`? |
|---|---|---|---|---|
| `urllib.error.URLError` | yes | yes | no | no |
| `TimeoutError` | yes | no | yes | no |
| `http.client.RemoteDisconnected` | yes | no | no | **yes** |
| `http.client.IncompleteRead` | **no** | no | no | yes |
| `http.client.BadStatusLine` | **no** | no | no | yes |

`RemoteDisconnected` is both (`MRO: RemoteDisconnected -> ConnectionResetError ->
ConnectionError -> OSError -> BadStatusLine -> HTTPException`). **`OSError` alone still misses
`IncompleteRead` and `BadStatusLine`** — precisely what a model server dying mid-response
raises.

So the change is **structural, not a type list**. In `src/kage/cli/commands/ask.py`, replace
the single handler with one `except (OSError, http.client.HTTPException) as exc:` that
classifies and prints:

- **timed out** — `exc` is a `TimeoutError`, **or** is a `URLError` whose `.reason` is a
  `TimeoutError` (the connect-timeout shape). Reachable but no answer in time.
- **connection dropped mid-request** — `exc` is an `http.client.HTTPException` or a
  `ConnectionError`. The server accepted and then went away; suggest retrying.
- **unreachable** — anything else. Keep the existing
  `"Can't reach the local model. Is Ollama running? …"` text **byte-identical**.

All three `raise typer.Exit(code=1)`. One new import (`http.client`) is now required and is
the only one. No other change to the function.

*This is the `ponytail` trade stated plainly: a broad catch around a single `_post_json` call
is correct here because every failure of that one operation should produce an error message
rather than a traceback. It would be wrong around a larger block.*

### 2.4 Tests

The existing coverage is **`tests/test_cli.py:3049` `test_ask_local_urlerror_exits_1`**, which
patches `cli._http._post_json` to raise `URLError("refused")` and asserts `exit_code == 1` plus
`"ollama" in r.output.lower()`. Three things about it shape the new tests:

- It asserts only the substring **`ollama`**, not the message, so it does **not** pin the
  current wording — the message may be reworded without breaking it. It is therefore a weak
  guard, and the new refused-case test should assert the real text.
- Its specimen is `URLError("refused")`, whose `.reason` is the **string** `"refused"`, not a
  `ConnectionRefusedError`. That is fine for the new branch — `isinstance(exc.reason,
  TimeoutError)` is `False`, so it keeps taking the original path and **stays green**.
- Its docstring cites *"Lines 909-911"*, a stale reference — the handler is now at line 330.
  Worth correcting while the file is open.

Three new cases in `tests/test_cli.py`:

1. `_post_json` raises bare `TimeoutError` -> exit code 1, stderr says timed out, stderr does
   **not** say "Is Ollama running".
2. `_post_json` raises `URLError(TimeoutError())` -> same timed-out message.
3. `_post_json` raises `URLError(ConnectionRefusedError())` -> the existing message, unchanged
   (this is the regression guard on the branch that already worked).

Each gets the §4 manual mutation check — revert the handler, confirm the test fails.

### 2.5 Reproduction script (for the probe folder)

`scripts/probes/probe_ollama_timeout_shapes.py` — binds a socket that accepts and never
replies, calls `_post_json` with a 1s timeout, and classifies the exception; plus the refused
and blackhole controls. Deliverable is the three-row table in §2.1, re-runnable.

**Risk tag: mechanical.** Cloud-inline review is sufficient.

---

## 3. Slice B — `<synthetic>` is rendered as a model in the cockpit

**Backlog item:** *"Found 2026-09-09 — `get_claude_usage()`'s `by_model` includes `<synthetic>`
as a fake model."*

### 3.1 Live state, re-measured 2026-11-16

```
by_model entries: 11
<synthetic> present: True   requests: 483
families: {sonnet: 150555, opus: 116540, other: 1286, haiku: 389}
```

The backlog recorded **351** requests on 2026-09-09; it is **483** now, so this is live and
accumulating, not a historical artifact. The backlog's line reference `webapi.py:291` is
**stale** — the function is now at `webapi.py:598`.

### 3.2 The chain, re-read end to end

```
serve.py:174          /kage/claude-usage  ->  webapi.get_claude_usage_summary()
webapi.py:598-600     def get_claude_usage_summary(): return claude_usage.get_claude_usage()
                      ^ pure passthrough, no filtering
cockpit.html:1595     var byModel = usage.by_model || {};
```

### 3.3 INVARIANT ENUMERATION — every consumer of `by_model`

```
claude_usage.py:220-300   get_claude_usage()        builds it
claude_usage.py:408-413   get_correction_rates()    ALREADY filters `if model != "<synthetic>"`
claude_usage.py:444       get_correction_rates()    by_model.get(model).get("family")
webapi.py:598             get_claude_usage_summary() passthrough -> cockpit     UNFILTERED
static/cockpit.html:1595  the usage widget                                     UNFILTERED
tests/test_claude_usage.py  mocked by_model at 9 sites
tests/test_franky.py:44     shape_of() fixture, unrelated
```

Two filters already exist, both at **consumer** boundaries: `claude_usage.py:374` (inside
`get_active_model`, Cycle 67) and `claude_usage.py:412` (inside `get_correction_rates`).

### 3.4 D1 — OPEN DECISION: filter at source, or at the consumer boundary?

**Recommendation: at source**, in `get_claude_usage()` where `by_model` and `families` are
built.

- `<synthetic>` is harness junk, not a model. It has no business in **any** aggregate — the
  altitude argument. Filtering at source means future consumers inherit the fix instead of each
  re-deriving it, which is what has already happened twice.
- **Cost, measured:** `tests/test_claude_usage.py:108` `test_get_claude_usage_family_grouping`
  fails, because `<synthetic>` is its only specimen for family `"other"`:
  ```
  make_jsonl_record(now - timedelta(hours=4), "<synthetic>", 1, 1),
  ...
  assert set(result["families"].keys()) == {"sonnet", "opus", "haiku", "other"}
  assert result["families"]["other"]["requests"] == 1
  ```
  The test's **intent** (family grouping including `other`) is legitimate; only its choice of
  specimen couples it to the bug. Fix: swap to **`claude-fable-5`** — verified against
  `_family()` (`claude_usage.py:29-38`: substring match on sonnet/opus/haiku, else `other`) and
  present in live data at 803 requests. This is a principled fixture change, not a workaround.
- The alternative — filtering in `get_claude_usage_summary()` — is lower risk and breaks no
  test, but leaves the junk in the aggregate and continues the per-consumer-filter pattern.

**This decision is NOT made. It needs Chirag.** The rest of the slice is identical either way.

If source is chosen: `get_correction_rates`'s own filter at `:412` becomes redundant. Keep it,
with a comment saying it is now defence in depth — removing it couples two functions that have
no reason to be coupled.

### 3.5 Tests

- `<synthetic>` absent from `by_model` **and** from `families` after the filter.
- A real `other`-family model (`claude-fable-5`) still groups to `other` — proves the filter
  did not remove the family.
- The amended `test_get_claude_usage_family_grouping` still asserts all four families.
- Mutation check: revert the filter, confirm the first test fails.

**Risk tag: complex** (shared, heavily-consumed function with 37 tests in its file, 14 of which
call `get_claude_usage` unmocked). Gets a **subagent cold review against the real repo** in
addition to cloud-inline, per the dev-workflow rule.

---

## 4. Slice C — README's per-file test tree, and the metric trap

**Backlog item:** *"README's per-file test tree has drifted on 5 files nobody noticed (found
2026-10-18)."*

### 4.1 The backlog's proposed fix is wrong, and would have made things worse

The entry proposes extending `tests/test_docs_current.py` to assert each
`├── test_*.py  N tests` line **"against its own AST count."** Measured: that check would
wrongly flag **15 files** as drifted.

**Cause: the README uses two different metrics on purpose.** The *total* line is a static AST
count of `def test_*` — deliberate and documented in `test_docs_current.py`'s own docstring,
because it is cheaper than shelling out to pytest. The *per-file tree* uses pytest's
**collected** counts, which are parametrize-expanded. Verified: README agrees with collected on
**53 of 59** files.

```
files where AST != collected: 15   <- what an AST-based check would falsely flag
  (recomputed 2026-11-17 against HEAD e3e44d4 + this cycle's tests)
  test_franky_seal.py      ast=23   collected=55
  test_franky.py           ast=17   collected=33
  test_franky_loop.py      ast=10   collected=27
  test_serve.py            ast=104  collected=118
  test_webapi.py           ast=168  collected=175
  ... (10 more, all parametrize-heavy)
```

**This table was itself stale on three of its five rows until the cold review recomputed it**
(`test_franky_seal` read 20/39, `test_franky_loop` 9/22, `test_serve` 103/117 — all from a
snapshot taken before the last three commits). The `9/22` row directly contradicted §8.4 below,
which had already recorded that `22` was the truncated-cache error and `27` was correct — the
confession was never propagated back into the table it corrects. The **15 of 59** headline is
unaffected and was re-verified.

A first pass at this slice made the identical mistake and reported "17 drifted files" before the
metric was checked. Recorded because the error is the natural one.

### 4.2 The real drift — 6 files, two distinct causes

| file | README | collected | cause |
|---|---|---|---|
| `test_claude_pool_seat.py` | 43 | **58** | README recorded the **AST** number |
| `test_screen.py` | 18 | **21** | README recorded the **AST** number |
| `test_seams.py` | 22 | 25 | genuinely stale |
| `test_scout.py` | 99 | 101 | genuinely stale |
| `test_monitor.py` | 72 | 73 | genuinely stale |
| `test_librarian.py` | 69 | 70 | genuinely stale |

The backlog's list of 5 is superseded: `test_webapi.py` has since been **fixed** (175 = 175),
and `test_claude_pool_seat.py` and `test_screen.py` are new. Both new ones are metric-mixing,
which is why naming the canonical metric matters more than correcting the numbers.

### 4.3 The change

1. Set all six README lines to the **collected** count.
2. **Do not** add a pytest assertion. Enforcing per-file counts requires
   `pytest --collect-only`, i.e. running pytest from inside pytest — which is exactly why this
   was never enforced, and why the existing test deliberately uses AST for the total.
3. Add `scripts/probes/probe_readme_test_tree.py` — compares README's tree to
   `pytest --collect-only` and prints a per-file mismatch table. **Invoked by the release
   ritual**, not by the suite.
4. Add one line to `README.md` near the tree, and to the probe's own header, stating that
   **the tree is collected counts; the total is AST** — so the next person does not re-mix them.
5. Correct the backlog entry: 6 files not 5, the new file list, the metric trap, and that the
   originally-proposed AST check is wrong.

**Risk tag: mechanical.** Doc + probe only; no `src/` change. Note `test_docs_current.py`
enforces the *total* and that every test file is *named* in the tree — neither is affected by
changing per-file numbers, so the suite stays green throughout.

---

## 5. Sequencing

```
C  ->  A  ->  B
```

C first: doc and probe only, zero runtime risk, and it warms up the dispatch loop. A second:
one site, three tests, fully specified. B last: it is the only slice with an open decision and
the only one needing a subagent review.

Each slice runs the full 7 steps independently and is committed separately. A later slice may be
dropped without touching an earlier one.

---

## 6. Deliberately NOT in this cycle

- **`runtime.store` test isolation** (backlog 2026-11-13 + 2026-09-14, same root cause). The
  higher-value fix, and the riskier one: it modifies an autouse fixture affecting every test,
  and the backlog says to measure per-test `init_schema()` cost before choosing the broad form.
  That wants its own cycle.
- **The `fm` on-device pin** (backlog 2026-11-16, logged this session). Latent — both FM paths
  are default-off — and it needs its own doctor row and doc correction.
- **Special-casing `exc.reason` beyond `TimeoutError`** in slice A. Other `URLError` reasons
  (DNS, host unreachable) are correctly served by the existing message.
- **Removing `get_correction_rates`'s redundant filter** if D1 picks source. Keep it.
- **Touching the `<synthetic>` records themselves.** They are real transcript history; the bug
  is kage's aggregation, not the data.

---

## 7. Definition of done

- [x] D1 locked by Chirag 2026-11-17: **at source**, in `get_claude_usage()`
- [x] A: structural `except (OSError, http.client.HTTPException)` with classification — timed-out /
      dropped / unreachable. Refused message verified **byte-identical** by assert at apply time.
      Covers 5 shapes, not the 2 the first plan enumerated
- [x] A: **4** tests. Mutation-checked: 3 FAIL against the reverted handler, and the 4th (the
      refused regression guard) correctly PASSES both before and after — it pins preserved behaviour
- [x] A: `scripts/probes/probe_ollama_timeout_shapes.py` — **9/9**, four live shapes through the real
      `_post_json` plus five hierarchy checks, each with its own control. Ceiling recorded: its
      `_classify` is a hand-kept mirror of the handler
- [x] B: measured live — `by_model` 11→10, `<synthetic>` gone, `families.other` drops to **803**,
      leaving only the real `claude-fable-5`. **The removed count is a moving target and is stated
      as a dated snapshot, not an identity:** 483 on 2026-11-16, 484 when the cold review
      re-measured on 2026-11-17 (the corpus is live; one more limit notice landed in between).
      An earlier draft of this line asserted the arithmetic `1286−483` as a closed identity and
      was wrong by one within a day
- [x] B: **CORRECTED by cold review.** This DoD line previously claimed `sum(by_model.requests)`
      "now equals `windows.total.requests`, which it did not before." The second clause is false:
      the reviewer ran a both-guards-reverted copy against the real cursor and measured the two
      **equal in both states** (269625=269625 unfiltered, 269141=269141 filtered). Both
      accumulators increment in the same loop body from the same record, so the equality is a
      tautology the filter cannot break. The surviving, true argument for D1 is the other half:
      filtering at the *consumer* boundary instead would have broken it
- [x] B: amended to `claude-fable-5`; passes both before and after the fix, correctly — it pins
      family grouping, not the filter. Plus 3 new tests, each mutation-checked
- [x] B: subagent cold review against the real repo (security/complex tag) — **done 2026-11-17**,
      alongside two more covering slice A and this cycle's own claims. Findings in §9
- [x] C: README per-file counts corrected against LIVE collection. **This line previously read
      "6 README lines corrected" and was ticked against a state that did not hold.** The cold
      review found the edit had been written from a snapshot of commit `57c09ba`, two commits
      behind HEAD, and had *reverted* three counts that were already correct (`test_serve.py`
      118→117, `test_franky_seal.py` 55→40, `test_webapi_claude_seats.py` 18→17). Restored
      2026-11-17 against a live untruncated collection; the cycle's own net correction is
      `test_cli.py` 643→647 and `test_claude_usage.py` 37→40
- [x] C: `scripts/probes/probe_readme_test_tree.py` added, exits 0 (59/59 files, sums
      **2139=2139** as of 2026-11-17), and was positive-controlled — a deliberately broken number
      made it exit 1. The earlier "sums 2110=2110" figure was from the same stale snapshot
- [x] C: the canonical-metric note added to README and the probe header
- [x] C: backlog entry corrected and struck through (6 files, metric trap, proposed-fix-is-wrong, truncated-cache failure)
- [x] Full suite green: **2129 passed, 5 xfailed, 0 failed** (806s). `uvx ruff@0.16.2 check src/kage`: clean
- [x] FULL-SUITE VERIFICATION: slice A's probe binds listening sockets, so the whole suite was run
      (twice — once mid-cycle, once final). No ordering damage; 0 unrelated failures
- [x] `kage-corrections` logged per slice, bidirectionally — slice A `20261117T155422-a51180`
      (local: 2 defects + a worse fragment-level correction; cloud: type-list framing missed 3
      shapes, and the spec induced local's defect), slice B `20261117T170129-91ea44` (local: zero
      errors; cloud: missed the shared loop body, nearly derived a test total by arithmetic)
- [x] Release ritual run 2026-11-23 at Chirag's request: v0.76.0

---

## 8. Process notes

**Authorship:** this pitch is cloud-authored, so per CLAUDE.md the automatic self-review is
dropped; a fresh-session review happens only if Chirag wants one. All **code and tests are
written by local (Qwen3)** through the 7-step gate — cloud plans and reviews, local writes and
runs. The AGENT-CODE EXCEPTION does not apply: none of this is agent code.

**Measurement discipline applied while drafting.** Three claims were wrong on the first pass and
were corrected by measurement before this doc existed, which is why each is recorded above
rather than silently fixed:

1. "4 of 8 `URLError` sites unprotected" -> **1 of 8**; the `webapi.py` three have a catch-all.
2. "17 README files drifted" -> **6**; the first count compared AST against collected-count
   claims.
3. Slice A needed one new handler -> **two**, because the connect-timeout shape only appeared
   when an experiment was actually run.
4. **Slice C's own numbers came from a truncated collection.** The first
   `pytest --collect-only` ran under `timeout 300` with stderr suppressed and its cached
   output was incomplete. One number derived from it was wrong: `test_franky_loop.py`'s
   README value of **27 was already correct**, and the first pass "fixed" it to 22. The new
   probe caught it on its first run, against live collection. This is the project's own
   **"counts never from truncated output"** rule, broken inside a fix for drifted counts —
   the final state is verified against live collection (59/59, sums 2139 = 2139), not against
   the cache.
5. "Existing `URLError` coverage at `tests/test_cli.py:2001`" -> that test is
   `test_call_cloud_network_error_raises_cloud_error`, i.e. **`cloud._call_cloud`, not `ask`**.
   The real guard is `tests/test_cli.py:3049`. Caught by opening the line instead of trusting
   the grep hit, on a re-confirmation pass Chirag asked for — the grep had matched
   `urllib.error.URLError` in a neighbouring test and the line number was carried forward
   without reading its body.

Two instruments were also discarded during the investigation that produced the companion `fm`
backlog item, and are recorded in that entry: `log show` returns 0 lines even for a must-hit
control in this context, and the FM generative-model asset is `Operation not permitted` even
with Full Disk Access.

---

## 9. Cold reviews (2026-11-17)

Three independent read-only subagent reviews, run in parallel at Chirag's request after slices
A/B/C were built and the suite was green: one on slice A, one on slice B (the `complex` tag's
mandatory pass), one on this cycle's own factual claims. Each was given the measured facts and
the diff rather than a verdict, and told that a clean result was acceptable only with the
commands and numbers pasted behind it.

**They were not clean, and the most expensive findings were in this document, not in the code.**

### 9.1 What forced a fix before the commit

1. **CI was red and had been shipped red.** README and CLAUDE.md claimed **1971** tests;
   reality was **1972**. The number was *derived by arithmetic* (from a believed 1965 + 6)
   instead of recomputed. §8 of this doc records the same failure as a "near-miss". It was not
   a near-miss — it had already happened, two sections above the confession.
2. **Slice C reverted committed work.** The README/CLAUDE.md edit was written from a snapshot of
   commit `57c09ba`, two commits behind HEAD, while being described as freshly measured. It
   rewound three correct per-file counts (`test_serve.py` 118→117, `test_franky_seal.py` 55→40,
   `test_webapi_claude_seats.py` 18→17) and **deleted four committed entries** from CLAUDE.md's
   AST-chain sentence, rewinding its tail from 1965 to 1961 — leaving one sentence stating three
   different totals, none of them true. The same stale snapshot made four `webapi.py` line
   numbers in §2.2 off by one, under a heading reading *"Grep output pasted rather than
   described."*
3. **Three claims were measurably false.** The `sum(by_model.requests)` equality was asserted as
   newly established when it is a tautology in both states (measured both ways: 269625=269625
   unfiltered, 269141=269141 filtered). `families.other 1286 → 803, exactly 1286−483` was wrong
   by one within a day (1287/484) because the corpus is live. §4.1's table contradicted §8.4
   inside the same document.

All of the above are corrected in place, with the correction stated rather than silently
overwritten. The root cause of 1 and 2 was **the release-ritual skill itself**: step 3d
prescribed `pytest --collect-only` for a line `tests/test_docs_current.py` enforces as a static
AST count — two metrics differing by 166 (2139 vs 1973). Slice C's own thesis is that *naming
the canonical metric matters more than correcting the numbers*, and it fixed the README note and
the probe header while leaving untouched the one artifact that **produces** the number. The
ritual now calls the gate's own `_test_totals()`, so the two cannot drift apart, and step 9 runs
both gates directly.

### 9.2 The generalisable lesson

**A doc edit is only "measured" if the measurement was taken against the current working tree at
the moment of writing.** A snapshot taken earlier in the same session is stale the instant any
commit lands, and it reads *identically* to a fresh one — which is exactly why it survived three
self-reviews here. Two consequences worth keeping:

- An edit that touches numbers must re-run its own commands immediately before writing them.
- **An edit that LOWERS a committed number is a revert, not an update**, and must be diffed
  against HEAD before it is applied. Nothing in the ritual or CLAUDE.md says this yet.

**It then happened again, during the commit itself, and this time it was caught.** With the
fixes staged and the gate green at 1972, a concurrent session committed `4c64183` — which adds
one parametrized test to `test_franky_spec.py`. HEAD moved from `e3e44d4` to `4c64183`, real
total went 1972 → **1973**, and `tests/test_docs_current.py` went red again on numbers that had
been correct twenty minutes earlier. It was caught only because the staged tree was verified
against a fresh `_test_totals()` immediately before committing rather than trusting the earlier
green run. Two things follow, and the second is the more useful:

1. On a branch with concurrent sessions, **the number must be recomputed after staging and
   immediately before `git commit`** — not once, early, when the work was done.
2. **The new probe earned its keep on its first real use**, and on someone else's drift: it
   reported `DRIFT test_franky_spec.py README=8 collected=12`, which is `4c64183` leaving the
   per-file tree stale in exactly the way this slice exists to catch. That row is corrected
   here, and it is the first time the tree's rot was caught by a check rather than by a release
   ritual months later.

### 9.3 Found, recorded, not fixed

Ten findings across the three reviews are genuinely open and written into `docs/backlog.md`
under *"Cycle 89's three cold reviews"* rather than quietly shipped — including the highest
severity defect any of the three found, which is **outside this cycle's diff**:
`RemoteDisconnected` escapes the `(URLError, KeyError, IndexError, TimeoutError)` handlers in
`cloud.py`/`answer.py`/`embed.py`, bypassing Cycle 53's provider fallback chain entirely.
Also open: `URLError(BrokenPipeError)` misclassified as "unreachable", an HTTP 404 from a
*running* Ollama reported as "Is Ollama running?", two unpinned terms in the new handler, the
`pre_90d` guard surviving mutation with all 40 tests green while carrying 61% of the effect,
and both new probes being able to print a pass on a broken state.

### 9.4 What came back clean, with evidence

- `<synthetic>` is the **only** pseudo-model — a full parse of all 753 transcripts (2.7 GB)
  restricted to usage-bearing records returns exactly 11 distinct values, no null, no empty
  string, no sibling. Not a sample.
- Two guards is the right number for `get_claude_usage`; `_scan_file` is correctly left raw, and
  **not** bumping `_CURSOR_VERSION` is actively correct — bumping would discard 753 cached
  entries and force a 2.7 GB re-parse to purge data the aggregator already ignores.
- No denominator is skewed: the cockpit's only division is self-normalising against `families`.
- The feared `ConnectionRefusedError` → "dropped" misroute does **not** occur; a refused connect
  still prints "unreachable", confirmed live.
- The backlog edits are purely additive (2 deleted lines, both replaced by their own
  strike-through forms).
- Cycle number 89 is correct and uncontested.

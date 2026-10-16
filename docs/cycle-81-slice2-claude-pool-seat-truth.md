# Cycle 81 — Slice 2: make `claude-pool` tell the truth about seats

*Status: **PARTIALLY BUILT, 2026-10-15. Two cold reviews — one on this pitch, one on the
applied code. Not installed to the live path. No tests.** Drafted 2026-10-15.*

*Built: **S2c** (no more token minting) and **most of S2a** (seat label measured, not inferred).
**Not built: S2b** (the three-state `available`/`exhausted`/`unreadable` classifier) and
**S2d** (the tests). The applied change is 53 insertions / 31 deletions in `scripts/claude-pool`,
reviewed, with two review findings fixed and three deliberately deferred — see §3.5.*

*The mechanism changed during the build and §2 below is superseded: the seat is resolved from
the **account uuid**, not from the `limits[].kind` fingerprint §2 was built around.*

*A sub-slice of Cycle 81, which already owns seat identity
(`docs/cycle-81-w3v1-quota-twin-seats.md` §2.2–§2.3). Filed as its own file because that doc
is **held by a concurrent session** and must not be staged from here. Named per CLAUDE.md's
doc-naming HARD RULE for sub-slices (`-slice<M>-`); note the sibling `cycle-81-s1b-plan.md`
predates that convention.*

*Scope: three small, coupled fixes to one 439-line file. No new feature. No new surface.
Roughly 40 lines of changed code and a test file. **It is deliberately small because three
cold reviews of Cycle 83 established that everything larger in this territory was wrong.***

---

## 1. Why this exists, and why now

`~/.kage/bin/claude-pool` decides which Claude account a new session is launched into, and
renders the statusline and SessionStart announcement that tell Chirag which account he is on.
It is wired into `~/.claude/settings.json` **lines 170 and 180** — a **user-global** file, so
it runs for every project on this machine.

It has three defects, each found independently by more than one of Cycle 83's three cold
reviews, each verified by reading the source:

1. **The seat label comes from a folder name.** It has been **exactly inverted in
   production** — on 2026-09-29 it printed `UNI <- EXHAUSTED` while the exhausted pool was
   Pro, and reported the university seat's headroom under `PRO`.
2. **`exhausted()` conflates "cannot read" with "spent."** Any transient failure silently
   burns the seat the policy is trying to preserve.
3. **`_refresh()` mints a token on a 401**, which Cycle 81 §2.3 forbids as **HARD**.

**Why now rather than later:** Chirag is about to re-login the default folder as the
university seat. `POOLS` maps `"pro"` → *unset*, so after that switch **unset is uni and the
statusline will say `● PRO` while running on the university seat**, with percentages
attributed to the wrong pool. That is not a prediction about a hypothetical — it is the
2026-09-29 inversion reproducing by construction. This slice is what makes the switch
observable.

## 2. The constraint that shapes the design — measured

**`claude-pool` cannot import kage.** It is `#!/usr/bin/env python3`, so it runs under
whatever `python3` is first on `PATH` at invocation time, and the quota-ping launchd job
invokes it with **no interpreter at all**:

```
$ grep -A1 ProgramArguments ~/Library/LaunchAgents/dev.kage.quota.ping.plist
  <array><string>/Users/mokashi/.kage/bin/claude-pool</string><string>ping</string></array>

$ /opt/homebrew/bin/python3 -c "import kage"
ModuleNotFoundError: No module named 'kage'
```

An `import kage` would succeed in a shell whose `PATH` starts with the project venv and fail
under launchd — passing every interactive test and breaking in production.

**The no-import measurement above is correct and still load-bearing. The conclusion drawn
from it — "therefore duplicate `webapi._seat`" — was wrong, and the build did something
better.**

A later cold review of the *pitch* found that a zero-network instrument for this exact
question already existed and had been written down on 2026-10-04:
`~/.kage/accounts/seats.json` records `accountUuid → seat` for both seats and its own
`verify` block says *"The only … trustworthy checks. Both are local; neither needs a network
call or a credential"*, preferring the local uuid read over the live fingerprint. And
`claude-pool` **already called** `_account_from_disk()`, which reads that very file and then
discarded the uuid.

**So nothing was duplicated.** `_seat_map()` reads `seats.json`; `_account_from_disk()` now
carries `uuid`; `current_seat()` resolves one against the other. No network, no cache, no
credential, works identically on the statusline and in the IDE webview where there is no
statusline to warm a cache.

**The consequence for this doc: `webapi._seat` and `current_seat()` are now two independent
resolvers sharing one output namespace `{pro, uni, unknown}`**, with different inputs and
different failure modes — for a 401 seat, `webapi._seat` says `unknown` while `current_seat()`
says `pro`. They can disagree legitimately. The "duplication guard" test this section
originally promised (old DoD 7) is therefore **moot, not skipped**. If the two ever need
pinning, `seats.json` already carries `weekly_limit_kind` per seat and is the natural hinge.

*Kept rather than deleted because the reasoning chain — correct measurement, wrong conclusion
— is the fourth instance in this cycle's lineage of proposing to build something already
present. See §9.*

## 3. The split

Four pieces. S2a and S2b are coupled through the 401 path and must land together or in the
stated order; S2c is independent; S2d is the test file.

### S2a — seat label from the fingerprint *(security-critical: decides which account is billed)*

`current_pool()` today:

```python
cfg = os.environ.get("CLAUDE_CONFIG_DIR")
if not cfg: return "pro"
if cfg.rstrip("/").endswith(".claude-university"): return "uni"
return "?"
```

Two independent bugs. It string-matches a **folder name**, and it returns a **real seat**
(`"pro"`) for the unset case by assumption rather than measurement.

Replace with the response's own limit kinds — `weekly_scoped` ⇒ `uni`, `weekly_all` ⇒ `pro`,
anything else ⇒ **`unknown`**, never a real seat. Cycle 81 §2.2 already prescribes this shape
and Cycle 75's locked D1 is the precedent: *default to unknown, never to a real value.*

**The hard part is not the function, it is the call sites.** `current_pool()` is called by
`cmd_statusline` and `cmd_report`, which run on **every** statusline render and **every**
session start — and the fingerprint needs a usage response, which costs a network call.
Spending one on the statusline's render path is forbidden by `claude-pool`'s own documented
rule (*"never called on the statusline's own render path"*). So:

- the **fingerprint** is computed by `cmd_refresh`, which already makes the network call, and
  is **persisted into `pool-cache.json`** alongside the percentages;
- `cmd_statusline` and `cmd_report` **read the cached seat**, and render `unknown` (not a
  guess) when the cache is absent, stale or seat-less;
- the folder/env name may still be *displayed* as provenance, clearly separated from the
  measured seat, never as the seat itself.

### S2b — `unreadable` is not `exhausted` *(security-critical: it decides whose quota is spent)*

`exhausted()` today returns `True` for `{"error": ...}`, and `quota()` turns every failure —
HTTP 401, a 20s timeout, a `URLError` on a dropped wifi link — into that one shape. Fail-closed
against launching into a wall; **fail-open against this slice's entire purpose**, because any
blip marks the preserved seat spent and silently spends the other one. Same overclaim class as
`arm_reaches_network` being described as fail-closed.

Replace the boolean with three states:

| state | meaning | from |
|---|---|---|
| `available` | a 200 response, weekly and session both under 100 | measured |
| `exhausted` | a 200 response, a limit at 100 | measured |
| `unreadable` | transport failure, timeout, 401, unparseable, blank credential | **not** a measurement |

And then the policy, which is the part that needs Chirag's call (§5 D1):

- prefer `available` pools in `POOLS` order;
- an `unreadable` pool is **retried once** before being passed over, and the pass-over is
  reported distinctly from exhaustion;
- **if every pool is `unreadable`, launch on the default seat with a warning rather than
  refusing.** Today's code prints `BOTH POOLS EXHAUSTED - not launching` and exits 1, which
  means **no network ⇒ no `claude`** — on a plane, behind a captive portal, or mid-hotspot
  handover. A quota preference must never become a launch gate.

### S2c — stop minting tokens on a 401 *(security-critical: it spends quota unprompted)*

`_refresh()` runs `claude -p ok` on a 401, self-described as *"Costs one trivial inference
call."* Cycle 81 §2.3 is **HARD**: *"Never auto-refresh an expired token. Minting a token
spends quota in order to measure quota,"* and it names this function as the violation.

Remove the automatic call. On a 401, report an honest seam — the seat is `unreadable`, the
cause is a credential, and the remedy is a command the human runs deliberately. No retry into
a refresh, no mint.

**This is why S2b and S2c are coupled.** Fix S2b alone and the forbidden mint remains on the
401 path. Fix S2c alone and every 401 becomes a permanent `exhausted`, which is the bug S2b
exists to remove. Land S2c's removal and S2b's `unreadable` classification in the same change,
or S2b first and S2c immediately after — never S2c first.

*Live relevance:* `~/.claude-pro` returns **HTTP 401** right now (access token expired
2026-09-30, refresh valid only to **2026-10-17**). So this path is not hypothetical, and under
current code a `claude-pool run` would mint into that slot unprompted.

### S2d — the tests *(the only piece that goes to local per the gate)*

`tests/test_claude_pool_seat.py`, pure functions only — no network, no subprocess, no keychain,
no writes:

- **the uuid resolver** (`_seat_map` + `current_seat`), which is what was actually built —
  §2's fingerprint copy never happened. Cases, all exercised by hand on 2026-10-15 and still
  owed as committed tests: a known uuid⇒its seat; an unknown uuid⇒`unknown`; no uuid⇒
  `unknown`; `seats.json` missing / empty / non-dict top level / `seats` a list / a seat value
  a string / `accountUuid` null or empty⇒`{}`⇒`unknown`. **No case may return a real seat for
  an account it cannot identify.**
- ~~the duplication guard against `webapi._seat`~~ — **moot**, nothing was duplicated (§2).
  If the two resolvers ever need pinning, `seats.json`'s `weekly_limit_kind` is the hinge.
- the three-state classifier: 200/under⇒`available`, 200/at-100⇒`exhausted`,
  401⇒`unreadable`, timeout⇒`unreadable`, blank credential⇒`unreadable`
- **a blank credential reports blank, not "no keychain entry"** — the husk at
  `~/.claude-university` has a *present* entry with zero-length tokens, and today
  `_token()` reports it as missing
- mutation-named, per [[feedback_selfcheck_must_cover_the_verdict]]: *invert the
  `weekly_scoped`/`weekly_all` mapping and the suite must fail; revert and it must pass.*

Importing an extensionless, hyphenated file needs `spec_from_file_location`; the repo's
existing precedent for reaching a non-importable artifact is path-based
(`tests/test_cockpit_render.py:12` reads `cockpit.html` via `Path(__file__)`).

**Adding a test file has three doc consequences**, all enforced by
`tests/test_docs_current.py`: the README test-tree line, the README total, and the CLAUDE.md
total. Compute all three, never recall them.

## 3.5 What was actually built, and what the code review found

Built 2026-10-15 through the dev-workflow gate — cloud specified, Qwen3 wrote every line,
cloud reviewed, applied by Bash anchor-replacement with uniqueness asserts. Four dispatches:
one rejected whole, one re-dispatched after a review defect, two accepted.

| piece | state |
|---|---|
| **S2c** no token minting | **done** — `_refresh()` deleted, 401 returns `credential expired or invalid (HTTP 401)` |
| **S2a** measured seat label | **done for the two display surfaces**, via uuid (§2), not the fingerprint |
| **S2b** three-state classifier | **not built** — `exhausted()` still conflates unreadable with spent |
| **S2d** tests | **not built** |

**Verified, not asserted.** `current_seat()` against the three real config dirs: unset → `uni`
(folder-derived `current_pool()` says `pro`), `~/.claude-pro` → `pro` (`current_pool()` can
only say `?`), `~/.claude-university` → `pro` while `current_pool()` says `uni` — the folder
that lies. `unknown` reachable. `cmd_report` now prints `● UNI  <EMAIL_REDACTED>`
with `seat:` and `pool slot:` as separate, separately-labelled lines. Ruff unchanged, 4 before
and 4 after.

### Fixed in response to the code review

- **`_seat_map()` crashed on a non-dict JSON top level.** `except (OSError, ValueError)` caught
  a missing or unparseable file, but valid JSON that is a list/string/null reached
  `data.get("seats")`. `current_seat()` is the first real statement of both `cmd_report` and
  `cmd_statusline`, neither wrapped — so this would have tracebacked the SessionStart hook in
  **every project on the machine**. One `isinstance` guard. Introduced by this slice, caught
  before install.
- **`quota()`'s hardening stopped one line short.** The parse block sat outside the `try`, so a
  non-dict `data` and an unhashable `kind` still raised. The block moved inside the `try`;
  both now return an honest error. Reproduced before and after.

### Deferred deliberately, with reasons

- **The statusline can pair a live-measured seat with stale folder-keyed numbers.** `seat` is
  read live; `email`/`session`/`weekly` come from `pool-cache.json`, which is keyed by POOLS
  name. In the current state that renders `● UNI` beside the **Pro** account's email. Before
  this change the line was a consistent lie; it is now self-contradictory, which is arguably
  more visible but is not better. Fixing it means comparing the cache's `email` against the
  seat's and suppressing the numbers on mismatch — a third widening of this slice. **Open
  decision D2 remains unresolved and the build silently took the non-recommended branch.**
- **`cmd_status` and `cmd_run` still label and select by `POOLS` folder name**, so
  `claude-pool status` would print the inverted label today, and `cmd_run` — which actually
  chooses which account is billed — iterates in folder order. **DoD 1 is therefore NOT met**;
  only the two display surfaces were converted.
- **`quota()`'s `config_dir` parameter is now unread.** Both call sites pass it. Kept for
  call-site symmetry with `POOLS`; worth a comment or a removal later.

### Residual behaviour, recorded so it is not rediscovered as a bug

A malformed `limits` **value** still yields `{}` from `quota()`, and `exhausted({})` is
`False` — so it reads as a healthy seat at 0%. A malformed **top-level response** now fails
closed. The asymmetry is deliberate: the surviving `isinstance(lim, dict)` guard keeps the
valid entries when a response is *partly* corrupt, which erroring would discard. Qwen3 kept
that guard against a spec that said to delete it, and the deviation was accepted as a
correction — see the mistake log for 2026-10-15.

## 4. Operating constraints while doing this

- **Never run `scripts/claude-pool run` or `arm`.** `cmd_arm()` writes a launchd plist from
  `Path(__file__).resolve()`, and `cmd_run()` calls it unconditionally when all pools are
  exhausted — so running the repo copy once would silently repoint
  `dev.kage.quota.ping.plist` at a branch-dependent path.
- **The repo copy and the live copy already differ by one docstring** (commit `bda1bb5`
  reworded it, since this repo is public). Current hashes: live
  `12084432…`, repo `fd5d911a…`. That is expected, not drift. Drift means *code* differing;
  check with `shasum -a 256 ~/.kage/bin/claude-pool scripts/claude-pool` and read the diff,
  not just the hashes.
- **The pristine original is `~/.kage/claude-pool.orig-20261014-232234`** (off `PATH`),
  sha256 `12084432e119f67e1e2640f8f8b83e777851edd1c9a351e344e4f352ca975b7b`. That is the undo.
- **`cmd_selfcheck`'s verdict line is a hardcoded `print("selfcheck: 9/9 OK")`** above ten
  asserts. It already misreports. Compute it from a counter in whichever piece touches it.
- **Do not call `claude-pool` from kage to read quota** (Cycle 81 §2.3).
- Changes are applied by **Bash anchor-replacement with a uniqueness assert**, never by cloud
  Edit/Write, per the dev-workflow gate.

## 5. Decisions needed before S2b is dispatched

- **D1. When every pool is `unreadable`, launch or refuse?** *Recommendation: launch on the
  default seat with a warning.* A quota preference that becomes a launch gate is a worse bug
  than the one being fixed. Chirag's call because it changes failure behaviour.
- **D2. Does the statusline show `unknown` or the last known seat when the cache is stale?**
  *Recommendation: `unknown`, with the age.* Showing a stale seat is how the inversion read as
  healthy.
- **D3. Is the Pro seat's 401 resolved manually before or after this slice?** It is currently
  the only seat that exercises the 401 path, so leaving it 401 makes S2c testable live. Note
  its refresh token dies **2026-10-17**.

## 6. Definition of done

*Status marked against the 2026-10-15 build: **2 met, 1 partial, 5 not met, 1 moot, 1 n/a.**
Counted after marking each item, not before.*

1. ❌ **NOT MET.** The seat label is measured (from the uuid, not `limits[].kind` — §2) on the
   two display surfaces, but `cmd_status` and `cmd_run` still return and select on a real seat
   name derived from a folder name. Three code paths still do what this item forbids.
2. ✅ **MET.** `unknown` is reachable (2 of 7 config-dir cases) and no caller substitutes a
   real seat for it — `_seat_map()` filters non-string and empty uuids, so a `None` lookup can
   never collide with a real entry.
3. ❌ **NOT MET.** S2b was not built; `exhausted()` still returns `True` for any `"error"`
   key, so a transient failure is still indistinguishable from a spent seat.
4. ✅ **MET in code, not in test.** `_refresh()` is deleted and no `claude -p` invocation
   remains; the only `claude` calls left are `auth status` and the `execvpe` launch, neither
   of which is inference. The asserting test is part of unbuilt S2d.
5. ❌ **NOT MET.** `cmd_run` still prints `BOTH POOLS EXHAUSTED - not launching` and exits 1,
   so no network still means no session. D1 is unanswered.
6. ❌ **NOT MET.** A blanked credential still reports `"no keychain entry"`. The husk at
   `~/.claude-university` is present-but-emptied, and the message says missing.
7. ⬜ **MOOT, not skipped.** Nothing was duplicated — the uuid mechanism replaced the
   fingerprint copy (§2). `webapi._seat` and `current_seat()` are independent by design.
8. ❌ **NOT MET.** `cmd_selfcheck` still prints a hardcoded `9/9 OK` above ten asserts, and
   covers none of the new code — it passed identically before and after every change in this
   slice, which makes it evidence of nothing here.
9. ⬜ **N/A.** No test file was added, so no README/CLAUDE.md count moved.
10. 🟡 **PARTIAL.** The real seat switch happened 2026-10-15 and `cmd_report` was verified
    live against it — `● UNI  <EMAIL_REDACTED>`, with `probe_seat_fingerprint.py`
    independently agreeing (`weekly_scoped` → uni). **The statusline half is unverified**: it
    spawns a detached refresh, so it was not executed, and the code is **not installed to
    `~/.kage/bin/claude-pool`**, which is what the live surfaces actually run.

## 7. Out of scope, deliberately

The `PATH` shim, Touch ID, the browser/login trigger, and mode-driven ordering — all cut or
held in Cycle 83 revision 3. Mode is explicitly **not** part of this slice: this slice makes
the existing selector honest, it does not change what it selects on. Cycle 84's handover brief
is separate.

## 8. Evidence

Verified 2026-10-15 for this pitch: the launchd plist's interpreter-less invocation; `import
kage` failing under `/opt/homebrew/bin/python3`; `~/.claude-pro` returning HTTP 401 while its
refresh token expires 2026-10-17; the default seat fingerprinting `pro` via `weekly_all` at
48% weekly, resetting Sat 17 Oct 04:00 EDT; the `~/.claude-university` credential present with
zero-length tokens. Reproduce with `scripts/probes/probe_seat_fingerprint.py` (selfcheck
17/17) and `scripts/probes/probe_weekly_token_volume.py`.

Prior review history that produced this slice: Cycle 83 rounds 1 (#5, #7, B2), 2 (#4, #9) and
3 (A4, A5), plus round 3's audit, which found round 2's mechanism reasoning on the 401 path
**backwards** — a reminder that a finding is an artifact like any other.

Memories: [[reference_claude_multi_account_switching]] (the inversion incident and the
fingerprint rule), [[project_quota_shared_memory_walled]],
[[feedback_selfcheck_must_cover_the_verdict]],
[[feedback_validate_the_instrument_before_diagnosing]].

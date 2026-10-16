# Cycle 83 — mode-driven seat selection

*Status: **PITCH, revision 3. Rescoped and largely emptied. Three independent cold reviews.**
Drafted 2026-10-13, revision 2 2026-10-14, revision 3 2026-10-15.*

*Revision 3 exists because three cold reviews produced ~48 findings and the honest response
was not to repair the pitch but to **take most of it away**. What remains that is worth doing
has moved to Cycle 81 (the live defects) and Cycle 84 (handover). What is left here is a
genuinely open question with no code attached. **Nothing in this document is ready to build.***

**Review history:** round 1 mechanism (21 findings) · round 2 premise (14) · round 3 security
plus an audit of rounds 1–2 (13 + a meta-audit that invalidated or downgraded 7 earlier
findings). Round 3 found the sharpest defect in the pitch, and rounds 1 and 2 had both walked
past it (§5).

---

## 0. The deciding question, finally measured

Revision 2 was written without measuring the one quantity that decides whether this cycle
should exist. Round 2 caught that; round 2 then answered it from a single cached sample and got
it backwards. Measured 2026-10-15 from the transcript tree, read-only, no network:

| ISO week | output tokens | turns |
|---|---|---|
| **W40** (Sep 28 – Oct 4) | **60,170,928** | 32,766 |
| W39 | 21,049,822 | 16,279 |
| W38 | 18,892,280 | 15,967 |
| W41 | 3,130,065 | 3,878 |
| W42 (partial) | 1,703,324 | 1,579 |

Calibration: `~/.kage/state/pool-cache.json` was written 2026-10-13 22:17 reporting **21%
weekly**, and the rolling 7-day window behind it covers ≈4.8M output tokens. That scales to
**≈23M output tokens ≈ 100%**. W40 measured **60.2M — about 2.6× that ceiling**, and the
week-to-week swing is **35×**.

**So quota pressure is real and violently bursty.** Round 2's "pro is at 23%, there is no
problem" came from the quietest week in ten. Reproduce with
`scripts/probes/probe_weekly_token_volume.py`.

**What this does NOT establish**, and must not be quoted as if it did: the transcript tree is
shared between seats (§4), so this is **total volume with no per-seat attribution**. The
percentage is also probably weighted by model and cache class rather than raw output tokens —
W40 carried 10.4 **billion** cache-read tokens — so 2.6× is an estimate with stated
assumptions. The defensible claim is *volume swings 35× and the peak plausibly exceeds a weekly
ceiling*, not *pro hit 260%*.

## 1. The problem

> *"Because my personal mail ID has certain advantages over university mail ID, I will be using
> my remote control only via my personal ID. And to preserve the tokens on my personal account,
> whenever we are not on our ship, we will use our university account."*

And the correction that is the load-bearing half:

> *"Same account doesn't mean the same profile. We can use the university's quota for our
> personal projects. But if I claim it as a university project, the memory barrier / memory
> suppression should take place between personal project and university project — but the quota
> can be shared."*

**Quota is fungible; memory is the wall, and the wall keys on how the project is claimed, not
on which account pays.** kage is permanently a personal project. See
[[project_quota_shared_memory_walled]]. Round 3 checked the shared-transcript symlink against
this rule and cleared it: transcripts are not kage memory, `resolve_write_identity` and
`memory_identities` are untouched, so **this cycle is not a wall violation.**

## 2. What this cycle is now

Revision 2 proposed five slices. After three reviews:

| revision 2 slice | disposition |
|---|---|
| Slice 0 — `/login` a real uni seat | **still required, still only Chirag's.** Now also a *testability* precondition (§4) |
| Slice 1 — mode-ordered `POOLS` | **held.** Its prescribed signal is broken (§5) and it ships ahead of the identity fix |
| Slice 2 — stop guessing the seat | **moved to Cycle 81**, which already owns seat identity and already has the correct mechanism committed (§3) |
| Slice 3 — the `PATH` shim | **CUT** (§8) |
| Slice 4 — the switch log | **reduced to a journal**, not an audit trail (§8) |
| Slice 5 — Touch ID gate | **CUT** (§8) |
| *(new)* version-control `claude-pool` | **DONE** — commit `bda1bb5`, 2026-10-14 |

**What is left in this cycle is one open question** — does mode drive the seat at all, and if so
on what signal — with no code attached and no slice ready. That is the correct state for it.

## 3. What already exists — read this before proposing anything

`~/.kage/bin/claude-pool`, **439 lines**, written 2026-09-21, wired as this machine's
SessionStart hook **and** statusline at `~/.claude/settings.json` **lines 170 and 180**. That
settings file is **user-global**, so a defect there breaks session start in *every project on
the machine*, not just kage.

It already implements: an ordered pool table, live per-seat quota off `/api/oauth/usage`, a
401→refresh→retry path, an exhaustion test, pick-first-healthy-and-`exec`, stop-rather-than-
launch-into-a-wall, a reset ping armed via launchd, the statusline, the SessionStart
announcement, and an assert-based `cmd_selfcheck`. **Layer 2 of revision 1's design was already
built and running.** Revision 1 proposed building a seat selector beside it without reading it —
ponytail rung 4 failed at the pitch stage, and revision 2 then repeated the mistake one layer
over (§3 of revision 2 presented `sha256(path)[:8]` as an undocumented discovery when
`webapi._claude_slot` has been committed and test-pinned all along).

**Three things already in the repo that this cycle must use rather than re-derive:**

- **`src/kage/webapi.py:77` `_claude_slot`** — the keychain slot derivation, with
  `tests/test_webapi.py:1840-1878` pinning all three slot names. **Its rule is not what
  revision 2 wrote.** It hashes the **raw** `CLAUDE_CONFIG_DIR` value, NFC-normalised,
  **nothing stripped**, and fails closed. Revision 2 said "absolute path, no trailing slash",
  which implies stripping; `test_webapi.py:1850` pins that `…/.claude-pro/` and
  `…/.claude-pro` give **different** slots. Implementing revision 2's sentence would read a
  *different account's* credential than Claude Code does.
- **`src/kage/webapi.py:150` `_seat`** — seat identity from the response's own `limits[].kind`.
  This is the correct instrument (§7).
- **`docs/cycle-81-w3v1-quota-twin-seats.md:204-220`** — already prescribes *"derive the label
  from `limits[].kind`. Never from a config-directory name."* Revision 2 cited Cycle 81 **zero
  times** while proposing a parallel scheme. *(That doc is currently held by a concurrent
  session and must not be staged from here.)*

## 4. The seat landscape, measured 2026-10-15

| seat | `CLAUDE_CONFIG_DIR` | keychain slot | credential | transcripts |
|---|---|---|---|---|
| **default** | *unset* | `Claude Code-credentials` | **live**, refresh → 11-10 | `~/.claude/projects` (23 sessions) |
| **pro** | `~/.claude-pro` | `…-d1cbf149` | access expired 09-30, refresh → **10-17** | **own tree, 1 session** |
| **uni** | `~/.claude-university` | `…-43017753` | **blank tokens** | **symlink → default tree** |

Four consequences, each measured:

1. **The uni credential is a husk that lies in the safe-looking direction.** The entry exists,
   `refreshTokenExpiresAt` reads five days out, and both token strings are **length 0**. A check
   keyed on *expiry* concludes it is usable. `claude-pool` survives by truthiness (`if not
   token`) and then reports `"no keychain entry"`, which is false and misdirects a debugger.
2. **`Claude Code-credentials-42f967c7` — the slot for an explicit `~/.claude` — does not
   exist.** So unset and `~/.claude` are **not the same input**, and
   `CLAUDE_CONFIG_DIR` must never be set to `~/.claude`.
3. **Two folders, one account.** All three `.claude.json` files read the same personal account uuid, so
   there is no second *quota pool* today — only a second folder. `claude-pool`'s overflow design
   is currently selecting against a fiction, correctly but vacuously.
   *Caveat recorded because round 2 raised it and memory settles it:* reading three folders as
   Pro produced a confident "no university seat anywhere" once before and **was wrong** — the
   default had simply not been re-logged. Memory's own **LIVE STATE 2026-10-03** block states
   the present absence is *intentional*, which is why the conclusion stands this time. The
   settling instrument remains `limits[].kind`, not `.claude.json`.
4. **Handover is impossible today, in both directions.** The seat with a working credential
   (`~/.claude-pro`) has its **own** transcript tree and cannot see a default-seat session; the
   seat that can see it (`~/.claude-university`, via the symlink) has no credential. So
   **Slice 0 is a testability precondition**, not only a value one — see Cycle 84 §2, where this
   finding reshapes the design.

## 5. Mode — the signal, and why revision 2's was broken

**Revision 2 prescribed `pmset -g SleepDisabled`. That is not a valid argument and it fails
open:**

```
$ pmset -g SleepDisabled
Error: unhandled argument SleepDisabled
exit=0
```

Exit **0**, nothing on stdout. Any `| grep` guard reads that as "sleep is not disabled" →
mode `home` → **UNI for every session, including every away session** — the exact inverse of
§1's requirement. Bare `pmset -g` *does* emit the field, so it was one token from working,
which is why two read-only review rounds walked past it.

**The real signal is the one `away-mode.sh` itself uses**, `scripts/away-mode.sh:135-137`:

```bash
sleep_disabled() {
  ioreg -r -k SleepDisabled 2>/dev/null | grep 'SleepDisabled" = Yes' > /dev/null
}
```

Use `ioreg`, via `away-mode.sh`'s own predicate, so the two can never disagree about what
"away" means. Measured cost: `ioreg` 12.8ms, `launchctl print` 3.3ms, ≈16ms combined — not the
6ms revision 2 quoted for a command the source does not use.

**But the deeper problem is that the signal does not mean what the mapping needs.**
`away-mode.sh:147-166` turns away mode **off by itself** at `BATTERY_OFF_PERCENT=20`, clearing
`disablesleep` *and* booting out its own watchdog. So a derived mode reads `home` → **UNI**
precisely when the user is remote on a dying battery, which §1 says must be PRO. Observed live
during this cycle: away mode on, on battery, 100% → 83% in six hours.

**Consequences for any future design:** derived mode is a *hint*, not a fact; away→PRO must be
**sticky** for a session once set rather than re-derived; and the default must be **PRO**, per
[[reference_claude_multi_account_switching]] — *"anything that picks a default seat should
default to pro"* — which revision 2 contradicted without citing.

## 6. The spawn constraint, corrected

Revision 2: *"A running session cannot change its own seat. `CLAUDE_CONFIG_DIR` is read at
process spawn."* **Half right, and the wrong half was load-bearing.**

The env var fixes **which folder** a session reads, permanently. It does **not** fix the
folder's *contents*. Memory records, verified live: re-logging the **default** folder flipped
`~/.claude.json` to `<EMAIL_REDACTED> | Premium Seat - Northeastern University`
while `CLAUDE_CONFIG_DIR` stayed unset, and *"the running IDE session picked it up
mid-conversation."*

So a seat change **is** possible in-session, by re-logging the default folder — which is also
why a careless `/login` is destructive: it overwrites the only live credential. With
`~/.claude-pro`'s refresh token expiring **2026-10-17**, the Pro fallback window after a uni
login is about two days.

## 7. Identity — assert the credential, never the folder or the metadata

Revision 2 made `accountUuid` from `.claude.json` the authority. **Three reviews independently
rejected it**, and §14 of revision 2 condemned that very instrument in its own closing
paragraph.

- `.claude.json` is **identification** metadata — login-time, mutable, rewritten by the CLI at
  runtime. It is not the material that decides **which account is billed**.
- The assertion **cannot fail today**: one uuid across three folders, so it passes for every
  pool in every mode — an assertion that cannot fail, planted in the security-critical slice.
- It **passes on the husk**: uni's `.claude.json` reads a valid Pro account while its
  credential is blank.
- Folder names have lied **repeatedly** — the authoritative memory table records **four**
  occasions and the index a fifth; revision 2 wrote "six" with no sixth incident cited, which
  is the fabricated-count pattern [[feedback_repo_history_claims_are_computed]] exists for.
  Corrected here to "repeatedly, at least four recorded".
- `claude-pool`'s labels have been **exactly inverted** in production, announcing
  `UNI <- EXHAUSTED` when the exhausted pool was Pro.

**The instrument is `limits[].kind`** — `weekly_scoped` ⇒ university, `weekly_all` ⇒ Pro —
already implemented as `webapi._seat`. `.claude.json`'s uuid may be *reported* as a
corroborating field, explicitly labelled folder metadata that may disagree with the credential;
a disagreement is a hard failure, never a tiebreak.

**Also note the label collision revision 2 shipped:** `POOLS[0]` is `("pro", None, …)` — the
**default/unset** seat — while revision 2's §3 table called `~/.claude-pro` "pro". Three seats
exist on disk and need three unambiguous names.

## 8. What was cut, and why

- **The `PATH` shim (revision 2 Slice 3) — CUT.** Three independent reasons, any one
  sufficient. (a) `~/.kage/bin` is exported only from `.zshrc:56`, which non-interactive shells
  never read — verified: `env -i /bin/zsh -lc 'echo $PATH'` contains no `~/.kage/bin`, and plain
  `sh` gets `/usr/gnu/bin:/usr/local/bin:/bin:/usr/bin:.`. So the shim is **unenforceable in
  exactly the unattended paths** (launchd, cron, `ssh host 'cmd'`) that were its argument over
  an alias, and revision 2's proposed `bash -c` test would have passed **vacuously** because
  `bash -c` inherits the parent `PATH`. (b) `claude-pool` has **three** bare `"claude"`
  invocations — lines 67, 147, 245 — not the one §6.1 enumerated, and `cmd_statusline` spawns a
  detached `cmd_refresh` whenever its cache is >60s stale, so the unfixed sites make a
  **recursive process explosion** reachable unattended, each level holding a 60–90s timeout.
  (c) It would replace a Developer-ID-signed, notarized, hardened-runtime binary with an
  unsigned user-writable script in the machine's `claude` resolution path, while kage's own
  agent-loop `_DESTRUCTIVE` regex covers none of `>`, `>>`, `cp`, `ln -sf`, `chmod +x` or
  `~/.kage/bin`.
- **Touch ID (revision 2 §8, D5, Slice 5) — CUT from this cycle.** 68 of 486 lines for a slice
  revision 2 itself recommended not doing, duplicating a probe and a memory it cites. **Nothing
  in seat selection needs a biometric.** The research is preserved in
  [[reference_touchid_local_auth_ceiling]] and `scripts/probes/probe_localauth_*.py`. One
  finding in it does **not** belong to this cycle and should be re-filed against away mode: an
  unattended **remote** `evaluatePolicy` call does not fail, it **hangs indefinitely** with an
  approvable sheet on the physical screen, so a success means *somebody at the Mac approved*,
  not that the caller was authorized. Gate on `sessionHasGraphicAccess` (`0x0010`), never
  `sessionIsRemote`.
- **The browser/login trigger (revision 2 §9, D6, D8) — CUT.** No slice ever delivered it, and
  the login recipe it half-described is recorded completely in
  [[reference_claude_multi_account_switching]] — including the step revision 2 omitted, that
  `/login` hands the URL to Chrome's *default* profile, which holds Pro, so it must be opened
  in **Profile 1** explicitly. Resolve a Chrome profile by `user_name`, never by `name`:
  measured, `name` is `'Chirag'` for **both** `Default` and `Profile 2`.
- **The switch log (revision 2 §10, Slice 4) — reduced to a journal.** It is mode `644` with no
  `uappnd` flag, so append-only is a convention, not a property; nothing in `src/` reads it
  (`grep -rn "mode-switches" src/ tests/ scripts/` → empty, which is also the honest answer to
  the egress question: **it is not an egress surface today**); all three existing records carry
  one identical `ts` equal to the file mtime, so `ts` is **write** time, not transition time;
  and away mode was switched on twice during this cycle with no record appended, because nothing
  writes it. **Call it a convenience journal, never an audit trail**, and rename `verified_by` →
  `verified_how`.
- **The "attested-by-our-own-process" label — CUT as self-contradictory.** Revision 2's DoD
  forbade describing anything as "attested", and the string it prescribed *begins with* the word.
  Use a label with no trust word in it: `"source": "local_process_claim"` or
  `"self_reported": true`.

## 9. Open decisions

**Settled by measurement, no longer open:**
- **Shim vs alias** — moot, the shim is cut (§8).
- **Missing seat** — fall through and log; `claude-pool` already does exactly this.
- **Quota source** — keep `/api/oauth/usage`; the statusline JSON carries no `rate_limits` on
  this install, and the 401-refresh path is already handled.

**Genuinely open, and the first two are the only ones that matter:**

- **D1. Does mode drive the seat at all?** §0 says pressure is real; §5 says the available
  signal is wrong-by-construction for the away case. A sticky session-scoped decision defaulting
  to PRO may be the whole answer, with no mode derivation at all.
- **D2. Unreadable ≠ exhausted.** `exhausted()` returns `True` on **any** `"error"` key, so a
  transient 401, a 20s timeout or a wifi blip marks a seat spent and silently burns the seat
  being preserved. Fail-closed against launching into a wall; **fail-open against this cycle's
  entire purpose.** Same overclaim class as `arm_reaches_network` being called fail-closed.
  **This is the highest-value change in the whole cycle and it belongs to Cycle 81.**
- **D3. What happens when uni is exhausted at home?** *Leaning: say so and fall through.*
- **D4. Three seats, three names.** Resolve the `"pro"` collision (§7) before any label is
  asserted.
- **D5. A seat switch is also a model, effort and permission switch.** Measured:
  `~/.claude/settings.json` sets `opus[1m]` with **154** `permissions.allow` entries;
  `~/.claude-university/settings.json` sets `sonnet` and has the key **absent entirely**;
  `~/.claude-pro/settings.json` **does not exist**, so that folder has neither statusline nor
  SessionStart hook — the two surfaces whose job is reporting which seat is live. So whether the
  lid is shut would decide which model plans, against the HARD rule
  [[feedback_plan_on_opus_execute_on_sonnet]]. Unresolved and blocking any mode mapping.

## 10. Definition of done

Deliberately short, because most of the former DoD moved or was vacuous. Three of revision 2's
eleven items were assertions that could not fail.

1. The seat is resolved by the **`limits[].kind` fingerprint**, never a folder name, env-var
   suffix or `.claude.json` uuid. *(Cycle 81.)*
2. `unreadable` is distinguished from `exhausted`, with a retry before fall-through and a log
   record that tells them apart. *(Cycle 81, D2.)*
3. A blanked credential reports **blanked**, and is never selected on the strength of its expiry
   metadata.
4. `CLAUDE_CONFIG_DIR` is never set to `~/.claude`.
5. Away and travel are read as **independent** flags; no code path treats them as one enum.
   *(Note: nothing reads travel today, so this is currently vacuous and is recorded as such
   rather than ticked.)*
6. Any mode derivation uses `away-mode.sh`'s own `sleep_disabled()` predicate, and `mode()`
   failing **defaults to PRO**.
7. `cmd_selfcheck` covers the **verdict**, not only its inputs, with the mutation named:
   *invert the mode→order mapping; the selfcheck must fail; revert; it must pass.* Its
   hardcoded `print("selfcheck: 9/9 OK")` is computed from a counter, since there are already
   ten asserts above it.
8. No LLM **judgement** in the decision path. *(Stated precisely: `_refresh`'s `claude -p ok` is
   a token-minting side effect already on that path, so revision 2's flat "no LLM in the
   decision path" was already false.)*
9. Nothing in the journal is called "attested" or "signed", and the journal is not called an
   audit trail.
10. **This cycle is not marked SHIPPED while Slice 0 is outstanding.** Selecting between one
    real seat and a husk is not seat selection.

## 11. Evidence base

Probes: `scripts/probes/probe_localauth_capability.py` (read-only, no prompt),
`probe_localauth_prompt.py` (draws a sheet — never run unattended),
`probe_secure_enclave_persistence.swift`, and §0's weekly-volume scan. Memories:
[[reference_claude_multi_account_switching]], [[project_quota_shared_memory_walled]],
[[feedback_away_and_travel_mode_are_distinct]], [[reference_touchid_local_auth_ceiling]],
[[feedback_repo_history_claims_are_computed]], [[feedback_measure_the_deciding_question]].

**Four lessons from this cycle's own review history, kept because they generalise:**

1. **Revision 1 and 2 each failed ponytail rung 4 at the pitch stage** — proposing to build what
   was already installed (`claude-pool`), then presenting as a discovery what was already
   committed and test-pinned (`webapi._claude_slot`). Grep the repo before claiming a mechanism
   is undocumented.
2. **The reviews' own findings needed auditing.** Round 3's meta-audit invalidated round 2's
   blocker 3 outright, overstated-flagged two more, and found round 2's blocker 5 reasoning
   **backwards**. Two of round 2's three blockers did not survive. A review is an artifact like
   any other.
3. **Two confident claims were fabricated and both were caught by measurement, not reading** —
   a ~12.5h system clock skew that does not exist (disproved against an external HTTP `date`
   header, exact to the second; the figure was a session start banner) and "folder names have
   lied six times" (recorded: four, plus an index fifth). Both originated in prose, not in a
   command.
4. **The wrong instrument produced a right answer twice, which is the dangerous case.** §4's
   seat verdict and §0's premise were both initially argued from the nearest readable file
   rather than the one that answers the question. See
   [[feedback_validate_the_instrument_before_diagnosing]].

# Widget registry

*Every versioned artifact the cockpit ships gets one row here, per CLAUDE.md's doc-naming
HARD RULE. `w<K>` is a permanent id assigned once, never reused, never renamed — it survives
however many versions the widget goes through. `v<V>` is the widget's own generation number,
and it must also live *inside the shipped artifact itself* (a manifest field), not only in a
filename or this table — a version that exists only in a doc drifts the moment a generator
writes the code, which matters more for agent-generated widgets than hand-written ones.*

*`ls docs/ | grep w1v` returns one widget's whole lineage in cycle order, regardless of which
cycles it was built across. This table is the index into that; the cycle docs are the
record.*

| id | name | current version | status | cycle doc(s) | mount |
|----|------|------------------|--------|--------------|-------|
| w1 | Todo List | v1 | **SHIPPED v0.71.0 2026-09-29, mounted read-only. Zero cold reviews on its own pitch** (cycle-79); its mount was reviewed as part of cycle-80 S5. Live against `/kage/today` in the Orbit surface: dates parsed in local time, text through a text node, single-identity ring. Still no write path and no multi-identity data source. Earlier status, kept because it dates the gap: Its own §5.4/§5.5 correctly describe W1's build state (synthetic renders; ack means it is not purely read-only). What neither surfaced: an **adjacent** read path already exists and is live (`webapi._read_morning_brief` → `/kage/today`, already fetched by `cockpit.html:1255`); what is missing is a write path, per-todo dates, and a data source for the multi-identity ring — see [cycle-80](cycle-80-w2v1-cockpit-orbit.md) §3 | [cycle-79-w1v1-todo-list.md](cycle-79-w1v1-todo-list.md) | proposed: the w2 Orbit field | 
| w2 | Workbench shell (Orbit) | v1 | **SHIPPED v0.71.0 2026-09-29** — all slices in scope built (S1 moved to its own cycle). Three cold reviews; the last, pre-commit, found two real defects, both fixed. Serves behind `cockpit_layout: "orbit"`, default `rails`, so it does not affect the shipped cockpit. **Not a cockpit replacement:** no chat, no agent mode, no identity switching (hardcoded `personal`). It shipped with one widget in its catalogue; Cycle 87 added w4, making it two. Id settled: see the `w` note above | [cycle-80-w2v1-cockpit-orbit.md](cycle-80-w2v1-cockpit-orbit.md) | n/a — it *is* the surface |
| w3 | Quota, twin seats | v1 | **PITCH**, two cold reviews, partly built, nothing committed (per its own doc's status line). Row added 2026-11-04 by Cycle 87 S5: it had a doc but no row, so the registry did not index it | [cycle-81-w3v1-quota-twin-seats.md](cycle-81-w3v1-quota-twin-seats.md) | undecided |
| w4 | Provider quota | v1 | **SHIPPED v0.74.0 2026-11-05** (Cycle 87; built S3 2026-11-04). Every DoD item ticked, including a by-hand look at the real ledger. Reads `/kage/limits` read-only: one row per provider with a 10-part bar on one shared scale (D5g), dropdowns on multi-model providers. Written by local Qwen3 from a three-dispatch brief, reviewed by cloud | [cycle-87-w4v1-provider-quota.md](cycle-87-w4v1-provider-quota.md) | the w2 Orbit field, `DEFAULTS` at x:310, y:60 |
| w5 | Franky status | v1 | **SHIPPED v0.75.0 2026-11-15** (Cycle 88 S7, built 2026-11-13; id reserved by S0 2026-11-09), inside a partial-status release: the Cycle 88 S9 run and the review of Franky's code have not happened. Hand-written, not generated. Reads `/kage/franky` read-only every 5s: one row per job (glyph, w·g·t strip, job, try n/5, kept, doing, state word), the model pointer, and the needs-you count in the header; a click opens that job's page in place (X2: now, problem, what you can do; Z3 process strip; Y2 tries per variant; headroom). Form chosen from rendered alternates (`docs/mockups/franky-status-*.html`). Trusted like w1/w4, not framed. Written by local Qwen3, reviewed by cloud. Franky's generated widgets take the next free id after this one | [cycle-88-franky-v1.md](cycle-88-franky-v1.md) | the w2 Orbit field, `DEFAULTS` at x:580, y:60: 36px from w4, outside the 6–18px adjacency band, so it never joins w4's cluster by accident |
| w15 | Claude Pro quota | v1 | **BUILT 2026-11-16, not yet released** — the first widget Franky generated and Chirag picked (job quotapro-20261116-195913, r1·v2; both variants kept on their second try, after the shape check refused innerHTML). Design L2, chosen from three layouts rendered at actual size: the session countdown first, then one row per usage limit titled the way Claude Code's /usage titles it, amber for warning and red for critical severity, and a status light in the card's header via `kage.status`. Reads `/kage/claude-quota/pro` read-only. Written by local Qwen3 inside Franky's sandboxed frame. Ids w6–w14 were reserved by earlier jobs that never shipped and stay unused | [cycle-88-franky-v1.md](cycle-88-franky-v1.md) | the w2 Orbit field, `DEFAULTS` at x:1072, y:60 |
| w17 | Claude Uni quota | v1 | **BUILT 2026-11-17, not yet released** — the university seat's twin of w15, picked by Chirag (job quotauni-20261117-221410, r1·v1, one copy of the approved L2 design, kept on its first try). Reads `/kage/claude-quota/uni` read-only: the session countdown, then one row per usage limit with Claude Code's titles — the seat's weekly limit is surface-scoped and reads "Week · Cowork" — and the header status light. Written by local Qwen3 inside Franky's sandboxed frame. Ids w6–w14 and w16 were reserved by jobs that never shipped and stay unused | [cycle-88-franky-v1.md](cycle-88-franky-v1.md) | the w2 Orbit field, `DEFAULTS` at x:1072, y:233, stacked under w15 |
| w24 | Kage Status | v1 | **BUILT 2026-11-23, not yet released** — the first widget through the UI-first flow (Cycle 90 S1b), job status-20261123-134307 r2·v1. **Written by Claude (Opus, uni seat), not by Qwen:** Chirag compared Qwen's and Claude's answers to the same refine prompt, chose Claude's, then its compact-rows layout (A) in all-sans type (A3); Franky imported it as a round-2 variant and checked it like any other. Reads `/kage/status` read-only: identity, project ("no project (fallback)" when none), how the project was picked, session turns, RAM with a bar that turns amber and reads "high" above 85%, monitor, masks restored and uptime, each with a few-word meaning. Sealed after the pick (16/16 mutants failed), applied unedited from `pick`'s diff. Ids w18–w23 were reserved by jobs that never shipped and stay unused | [cycle-90-franky-construction-check.md](cycle-90-franky-construction-check.md) | the w2 Orbit field, `DEFAULTS` at x:1072, y:391, stacked under w17 |
| w26 | Claude Usage | v1 | **BUILT 2026-11-23, not yet released** — the second widget through the UI-first flow, job usage-20261123-211827 r1·v1. **Written by Claude (Opus, uni seat), not by Qwen:** Chirag compared the two models on the same refine of round 1's v3 (Qwen failed on a note that contradicted the contract, then failed a fair rerun on a script that looked up an element its markup never made), chose Claude's, then its layout A. The first job, usage-20261123-134309, was sealed but its hand-over was refused because w24 had shipped in between, so it was rebuilt on the current orbit.html and that job cancelled. Reads `/kage/claude-usage` read-only: requests in the last 5 hours as the big number, today and the week as bars on one shared scale, tokens written, last used, transcripts. Sealed after the pick (16/16 mutants failed), applied unedited from `pick`'s diff. Id w25 was reserved by the refused job and stays unused | [cycle-90-franky-construction-check.md](cycle-90-franky-construction-check.md) | the w2 Orbit field, `DEFAULTS` at x:1072, y:800, stacked under w24 |

## Where the in-code version actually lives

`src/kage/static/orbit.html`'s `CAT` manifest, as `id` and `v`:

```javascript
todo:{ id:"w1", v:1, title:"TODO", width:234, reaches_network:false, ... }
```

```bash
grep -n 'id:"w' src/kage/static/orbit.html      # the authority; the registry must agree
```

Named explicitly because `release-ritual`'s artifact-6b check greps for `widget_id:` and
`version:`, which are **not** this file's field names — it reaches the right answer only
because its second grep reads this table. Verified 2026-09-29: code says `w1` / `v:1`, the
table says `w1` / `v1`. Match. Note that a naive `grep -oE "v: *[0-9]+"` also catches the
spring-velocity literals `{x:0,v:0}` at two drag sites, which are not versions.

## On the `w` prefix

`w` reads as *widget*, but CLAUDE.md's own wording is *"versioned artifacts (widgets **and
anything else that ships in generations**) carry `w<K>v<V>`"* — so the prefix already
generalises. Read it as **versioned cockpit artifact**. `w2` is the workbench surface itself,
not a widget on it. Settled 2026-09-28 rather than opening a second id-space.

## Column meanings

- **status** — one of `PITCH` (designed, not reviewed) → `REVIEWED` (cold review passed,
  not built) → `SHIPPED vN` (built, tested, released) → `SUPERSEDED` (a later version
  replaced it; keep the row, point `superseded_by` at the new id's row).
- **mount** — where the widget actually lives in the cockpit DOM. Deliberately allowed to be
  "undecided" at PITCH stage — see [docs/backlog.md](backlog.md)'s 2026-09-22 widget-hub
  entry, which this registry does not duplicate or resolve.

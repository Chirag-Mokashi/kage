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
| w1 | Todo List | v1 | **MOUNTED READ-ONLY 2026-09-29 (uncommitted), zero cold reviews on its own pitch.** Live against `/kage/today` in the Orbit surface: dates parsed in local time, text through a text node, single-identity ring. Still no write path and no multi-identity data source. Earlier status, kept because it dates the gap: Its own §5.4/§5.5 correctly describe W1's build state (synthetic renders; ack means it is not purely read-only). What neither surfaced: an **adjacent** read path already exists and is live (`webapi._read_morning_brief` → `/kage/today`, already fetched by `cockpit.html:1255`); what is missing is a write path, per-todo dates, and a data source for the multi-identity ring — see [cycle-80](cycle-80-w2v1-cockpit-orbit.md) §3 | [cycle-79-w1v1-todo-list.md](cycle-79-w1v1-todo-list.md) | proposed: the w2 Orbit field | 
| w2 | Workbench shell (Orbit) | v1 | **ALL SIX SLICES BUILT 2026-09-29** (S1 moved to its own cycle). Three cold reviews; the last, pre-commit, found two real defects, both fixed. Serves behind `cockpit_layout: "orbit"`, default `rails`, so it does not affect the shipped cockpit. **Not a cockpit replacement:** no chat, no agent mode, no identity switching (hardcoded `personal`), one widget. Id settled: see the `w` note above | [cycle-80-w2v1-cockpit-orbit.md](cycle-80-w2v1-cockpit-orbit.md) | n/a — it *is* the surface |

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

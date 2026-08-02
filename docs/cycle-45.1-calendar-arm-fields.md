# Cycle 45.1: Calendar-arm fields — allDay, availability, alarm, notes

*Status: **SHIPPED** — backend as `eadf979` (2026-07-27), CLI flags as a same-cycle completion in `8b6db4a` (2026-08-02); part of the v0.45.0 release; pushed to `origin/main` 2026-08-02.*

*v3 — revised 2026-07-26 after cold review 2 (B3 undercount corrected, `isinstance(True, int)` gap closed, scope/test count reconciled, C5 explicitly addressed).*

## What this enables

The calendar-write arm currently accepts only `title`, `start`, `end`, `calendar_name`.
It cannot express:

- **All-day events** — no way to place an item on the day without blocking a time slot
- **Free-vs-busy availability** — default is `busy`; every kage-created event competes for calendar-block real estate
- **Alarm suppression / customization** — no way to skip the default notification, or set one at a specific offset
- **A notes / body field** — no place to put a URL or one-line context, so events are opaque once created

All four are first-class fields in EventKit. This cycle exposes them through the existing
`propose → approve → execute` HITL pipeline. No new pipeline, no new module — the calendar
arm gains four optional parameters end-to-end.

**Immediate consumer:** Cycle 45.3 (Scout cockpit drawer) will use
`all_day=True, availability="free", alarm_minutes_before=None, notes="<source URL>"` to
add Scout backlog cards to the main calendar without competing with real todos and without
firing notifications — matching the user's stated intent that Scout items live on the
calendar at a **different priority** than actual todos.

**Future consumers:** any future write arm (Reminders, Notes, other backlog widgets) that
needs the same "on the calendar, not blocking" semantics.

---

## Scope

**Files changed:**

- `src/kage/calendar_write.py` — `EventKitBackend.create()`, `_write_proposal()`, `propose_create()`, `approve()` all gain the four new fields
- `src/kage/cli.py` — `calendar_propose` typer command gains four new options
- `tests/fakes.py` — `FakeCalendarBackend.create()` accepts and records the four new kwargs
- `tests/test_calendar_write.py` — 11 new tests; existing 12 tests unchanged

**Not touched:** `runtime.py` (singleton unchanged), `webapi.py` (existing `/kage/queue` and
`/kage/queue/{id}/approve` unchanged — `approve()` reads whatever fields the proposal has),
any other module.

---

## Field details

### `all_day: bool = False`

Maps to `ev.setAllDay_(True)`. When True, EventKit ignores the time-of-day component of
`start` / `end` — the event spans whole days. Default `False` preserves existing behavior.

**Note (c/o cold review C1):** if `all_day=True` is combined with non-midnight
`start`/`end` times, EventKit silently ignores the times. The proposal `.md` body block
(see B4 fix below) will render `· all-day` next to the times so a HITL reviewer sees the
mismatch. We do NOT reject this combination — some callers may want to preserve the
original times for auditing.

### `availability: str = "busy"`

One of `"busy" | "free" | "tentative" | "unavailable"`. Maps to
`ev.setAvailability_(EK.EKEventAvailabilityBusy | Free | Tentative | Unavailable)`.

PyObjC constants used (names, not raw integers — the numeric values differ across SDK
versions):
```
EK.EKEventAvailabilityBusy
EK.EKEventAvailabilityFree
EK.EKEventAvailabilityTentative
EK.EKEventAvailabilityUnavailable
```

Validation: `propose_create()` rejects any string outside the four allowed values.

**Ceiling (ponytail):** on CalDAV-backed calendars that don't support availability, macOS
silently no-ops the `setAvailability_` call — the event will be created with the
calendar's default (typically busy). Upgrade path: check
`calendar.allowsContentModifications` and `calendar.type == EKCalendarTypeCalDAV` at
propose time, emit an audit warning if `availability != "busy"` is combined with such a
calendar. Deferred as YAGNI — the primary target is the local macOS "Home" calendar which
supports all four values.

### `alarm_minutes_before: int | None = None`

If set, adds one alarm relative to event start:
`ev.addAlarm_(EK.EKAlarm.alloc().initWithRelativeOffset_(-minutes * 60))`.
If `None` (default), no alarm is attached — the event inherits the calendar's default alarm
behavior (typically none for programmatically-created events).

**Validation:** non-negative integer or `None`. **`bool` is explicitly rejected** (c/o
cold review 2) — because `isinstance(True, int)` is `True` in Python, a caller passing
`alarm_minutes_before=True` would otherwise pass validation, be stored as the string
`"True"`, and then crash at `approve()` time with `int("True") → ValueError`. Silent-at-propose,
loud-at-approve is worse than reject-at-propose. Negatives rejected — EventKit accepts them
(meaning "N min after start") but that is almost always a mistake for backlog use.
**`0` is allowed and means "alarm exactly at event start."**

**Ceiling (ponytail):** single alarm only. Multiple alarms (email + display, or 1-day +
15-min) deferred until a real use case emerges. Upgrade path: accept `list[int] | None`.

### `notes: str = ""`

Maps to `ev.setNotes_(notes)`. Stored in the proposal frontmatter as a single-line field
and additionally surfaced in the proposal body block (see B4 fix below) as a `notes:` line
so HITL reviewers can see it without parsing frontmatter.

**Validation:**
- Single line only — newlines forbidden, using the same check that already guards
  `title` / `start` / `end` / `calendar` / `why`.
- **Length cap 1000 chars** (c/o cold review C4) — rejects a pasted 40KB summary that would
  otherwise render an unreadable `.md` file. 1000 chars is generous for a URL + short
  relevance summary (Scout's target use case: `Source: <url> · relevance: <one-liner>`,
  typically < 200 chars). Cap uses Python `len()` (code points, not bytes) — a 1000-char
  string is safe for `NSString` (via `setNotes_`) regardless of UTF-8 byte width.

**Ceiling (ponytail):** single-line only. Multi-line notes (long HTML body) can be added
later by moving `notes` to a `## notes` body section below the frontmatter (~5 lines of
parser work). Deferred as YAGNI.

---

## Changes — code

### `EventKitBackend.create()` — new signature

```python
def create(
    self, *,
    title: str, start: str, end: str,
    calendar_name: str | None = None,
    all_day: bool = False,
    availability: str = "busy",
    alarm_minutes_before: int | None = None,
    notes: str = "",
) -> str:
    import EventKit as EK
    from Foundation import NSDate

    store = EK.EKEventStore.alloc().init()
    # ... existing calendar-lookup unchanged ...

    ev = EK.EKEvent.eventWithEventStore_(store)
    ev.setTitle_(title)
    ev.setStartDate_(NSDate.dateWithTimeIntervalSince1970_(datetime.fromisoformat(start).timestamp()))
    ev.setEndDate_(NSDate.dateWithTimeIntervalSince1970_(datetime.fromisoformat(end).timestamp()))
    ev.setCalendar_(cal)

    if all_day:
        ev.setAllDay_(True)

    _AVAIL_MAP = {
        "busy":        EK.EKEventAvailabilityBusy,
        "free":        EK.EKEventAvailabilityFree,
        "tentative":   EK.EKEventAvailabilityTentative,
        "unavailable": EK.EKEventAvailabilityUnavailable,
    }
    ev.setAvailability_(_AVAIL_MAP[availability])

    if notes:
        ev.setNotes_(notes)

    if alarm_minutes_before is not None:
        # NOTE (c/o cold review B2): `EK.EKAlarm.alarmWithRelativeOffset_` does NOT
        # exist in PyObjC — only the instance init `initWithRelativeOffset_` does.
        # Live-verified 2026-07-26: EK.EKAlarm.alloc().initWithRelativeOffset_(-900)
        # returns an alarm whose relativeOffset() == -900.0.
        ev.addAlarm_(EK.EKAlarm.alloc().initWithRelativeOffset_(-alarm_minutes_before * 60))

    ok, err = store.saveEvent_span_error_(ev, EK.EKSpanThisEvent, None)
    if not ok:
        raise RuntimeError(f"calendar save failed: {err}")
    return ev.eventIdentifier()
```

### `_write_proposal()` — extend frontmatter key list AND body block

**Frontmatter loop:**
```python
for key in ["id", "op", "status", "title", "start", "end", "calendar",
            "all_day", "availability", "alarm_minutes_before", "notes",
            "why", "created_at", "event_identifier"]:
    frontmatter += f"{key}: {p.get(key, '')}\n"
```

**Body block (c/o cold review B4)** — currently renders only title/times/calendar/why,
which would silently hide `all_day`/`availability`/`alarm`/`notes` from a HITL reviewer.
Extend to render non-default values compactly:

```python
frontmatter += "---\n\n"
frontmatter += "# kage would " + p.get("op", "") + ": \"" + p.get("title", "") + "\"\n"

times_line = (
    p.get("start", "") + " - " + p.get("end", "")
    + " · calendar: " + (p.get("calendar") or "(default)")
)
extras = []
if p.get("all_day", "").lower() == "true":
    extras.append("all-day")
avail = p.get("availability", "busy") or "busy"
if avail != "busy":
    extras.append(f"availability: {avail}")
alarm = p.get("alarm_minutes_before", "")
if alarm:
    extras.append(f"alarm: {alarm}min before")
if extras:
    times_line += " · " + " · ".join(extras)
frontmatter += times_line + "\n"

if p.get("notes"):
    frontmatter += "notes: " + p["notes"] + "\n"
frontmatter += "why: " + p.get("why", "")
```

`_read_proposal()` needs no change — it parses only the frontmatter block between the two
`---` markers; the body is human-readable but not machine-parsed.

### `propose_create()` — new signature + validation

```python
def propose_create(
    *, title: str, start: str, end: str,
    calendar: str | None = None,
    all_day: bool = False,
    availability: str = "busy",
    alarm_minutes_before: int | None = None,
    notes: str = "",
    why: str = "",
) -> str:
    for _v in (title, start, end, calendar or "", why, notes):
        if "\n" in _v:
            raise ValueError("proposal fields must not contain newlines")
    if len(notes) > 1000:
        raise ValueError(f"notes must be <= 1000 chars (got {len(notes)})")
    if availability not in ("busy", "free", "tentative", "unavailable"):
        raise ValueError(
            f"availability must be one of busy|free|tentative|unavailable, got: {availability}"
        )
    # NOTE (c/o cold review 2): isinstance(True, int) is True in Python, so bool must be
    # rejected BEFORE the int check. A True/False leaking through would str()-serialize as
    # "True"/"False" and then int("True") crashes at approve() time — silent at propose,
    # loud at approve.
    if alarm_minutes_before is not None and (
        isinstance(alarm_minutes_before, bool)
        or not isinstance(alarm_minutes_before, int)
        or alarm_minutes_before < 0
    ):
        raise ValueError("alarm_minutes_before must be a non-negative int or None")

    p = {
        "id": _proposal_id(),
        "op": "create",
        "status": "pending",
        "title": title,
        "start": start,
        "end": end,
        "calendar": calendar or "",
        "all_day": "true" if all_day else "false",
        "availability": availability,
        "alarm_minutes_before": (
            str(alarm_minutes_before) if alarm_minutes_before is not None else ""
        ),
        "notes": notes,
        "why": why,
        "created_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "event_identifier": "",
    }
    _write_proposal(p)
    return p["id"]
```

### `approve()` — forward new fields to runtime.calendar.create()

```python
ident = runtime.calendar.create(
    title=p["title"],
    start=p["start"],
    end=p["end"],
    calendar_name=(p.get("calendar") or None),
    all_day=(p.get("all_day", "false").lower() == "true"),
    availability=(p.get("availability") or "busy"),
    alarm_minutes_before=(
        int(p["alarm_minutes_before"]) if p.get("alarm_minutes_before") else None
    ),
    notes=(p.get("notes") or ""),
)
```

Defaults preserve existing behavior for proposals written **before** this cycle — they lack
the new fields; `.get()` returns `""` which maps to sensible defaults (`all_day=False`,
`availability="busy"`, `alarm=None`, `notes=""`). No migration needed.

### `cli.calendar_propose` — four new typer options

```python
@_calendar_app.command("propose")
def calendar_propose(
    title: str = typer.Option(..., help="Event title"),
    start: str = typer.Option(..., help="ISO start"),
    end: str = typer.Option(..., help="ISO end"),
    cal: str = typer.Option(None, help="Calendar name"),
    why: str = typer.Option("", help="Reason"),
    all_day: bool = typer.Option(False, "--all-day", help="All-day event"),
    availability: str = typer.Option(
        "busy", "--availability", help="busy|free|tentative|unavailable"
    ),
    alarm_min: int = typer.Option(
        None, "--alarm-min", help="Alarm N minutes before start (omit for none; 0 = at start)"
    ),
    notes: str = typer.Option("", "--notes", help="Event notes/body (single line, <=1000 chars)"),
) -> None:
    from kage import calendar_write
    try:
        pid = calendar_write.propose_create(
            title=title, start=start, end=end,
            calendar=cal, why=why,
            all_day=all_day, availability=availability,
            alarm_minutes_before=alarm_min, notes=notes,
        )
        typer.echo(f"Staged proposal {pid}. Review with: kage calendar queue")
    except Exception as exc:
        typer.echo(f"Error: {exc}", err=True)
        raise typer.Exit(code=1)
```

### `tests/fakes.FakeCalendarBackend.create()` — accept and record

```python
def create(
    self, *, title, start, end, calendar_name=None,
    all_day=False, availability="busy",
    alarm_minutes_before=None, notes="",
) -> str:
    self.calls.append({
        "title": title, "start": start, "end": end,
        "calendar_name": calendar_name,
        "all_day": all_day, "availability": availability,
        "alarm_minutes_before": alarm_minutes_before, "notes": notes,
    })
    return f"fake-evt-{len(self.calls)}"
```

---

## Changes — tests

**Existing tests: unchanged.** All 12 tests continue to pass — new params are keyword-only
with backwards-compat defaults. `FakeCalendarBackend.calls[0]` grows new keys but existing
tests only assert on specific keys.

**New tests (append to `tests/test_calendar_write.py`):**

1. `test_propose_and_approve_all_day` — propose with `all_day=True`, approve, verify
   `cal.calls[0]["all_day"] is True`. Assert `all_day: true` appears in the proposal
   frontmatter on disk AND `· all-day` appears in the body block.

2. `test_propose_and_approve_availability_free` — propose with `availability="free"`,
   approve, verify `cal.calls[0]["availability"] == "free"`. Assert
   `availability: free` in frontmatter AND `· availability: free` in body.

3. `test_propose_and_approve_notes_url` — propose with
   `notes="Source: https://arxiv.org/abs/2506.12345 · relevance: X"`, approve, verify
   propagation to `cal.calls[0]["notes"]`. Verify the notes string round-trips through
   `_read_proposal(path)` AND appears as a `notes:` line in the body block.

4. `test_propose_and_approve_alarm_15min` — propose with `alarm_minutes_before=15`,
   approve, verify `cal.calls[0]["alarm_minutes_before"] == 15`. Assert
   `· alarm: 15min before` in body.

5. `test_propose_and_approve_alarm_zero` — propose with `alarm_minutes_before=0` succeeds
   (documents `0 = at start` semantics).

6. `test_propose_rejects_invalid_availability` — propose with `availability="maybe"` →
   `ValueError` matching `/busy\|free\|tentative\|unavailable/`.

7. `test_propose_rejects_negative_alarm` — propose with `alarm_minutes_before=-5` →
   `ValueError`.

8. `test_propose_rejects_bool_alarm` — propose with `alarm_minutes_before=True` →
   `ValueError`. Guards the `isinstance(True, int)==True` gap. Also assert
   `alarm_minutes_before=False` → `ValueError`.

9. `test_propose_rejects_newline_in_notes` — propose with `notes="line1\nline2"` →
   `ValueError` (existing newline guard now covers notes).

10. `test_propose_rejects_notes_over_length_cap` — propose with `notes="x" * 1001` →
    `ValueError` matching `/1000 chars/`. Also assert `"x" * 1000` succeeds
    (boundary check).

11. `test_approve_preexisting_proposal_without_new_fields` — write a proposal `.md` file by
    hand that lacks all four new fields; approve; verify defaults propagate
    (`all_day=False`, `availability="busy"`, `alarm_minutes_before=None`, `notes=""`).
    Backwards-compat proof for any proposals staged before this cycle.

---

## Invariant enumeration

Grepped 2026-07-26 to enumerate every call site touching the two seams that change here.
**Cold review MUST re-run these greps independently against the working tree** — this
cycle's own history is the argument for the rule: cold review 1 caught v1 undercount
(4 sites → actual 6); cold review 2 caught v2 undercount (8 → actual 9). Third pass
verified.

Verification grep (both seams in one command):
```
grep -rn "propose_create\|EventKitBackend\|runtime\.calendar\.create" src/ tests/
```

### `EventKitBackend.create()` — 2 call sites

| File | Line | What |
|---|---|---|
| `src/kage/calendar_write.py` | 152 | `runtime.calendar.create(...)` inside `approve()` |
| `tests/fakes.py` | (FakeCalendarBackend.create) | Mock used by all calendar tests |

Both are updated in this cycle.

### `propose_create()` — 9 call sites *(c/o cold review 2 — v2 said 8, missed line 81)*

| File | Line | What |
|---|---|---|
| `src/kage/cli.py` | 2753 | CLI `kage calendar propose` — **updated in this cycle** |
| `tests/test_calendar_write.py` | 17 | `test_propose_stages_pending` — unchanged (keyword-only new params default-safe) |
| `tests/test_calendar_write.py` | 26 | `test_approve_creates_and_executes` — unchanged |
| `tests/test_calendar_write.py` | 37 | `test_approve_single_use` — unchanged |
| `tests/test_calendar_write.py` | 69 | `test_approve_past_start_rejected` — unchanged |
| `tests/test_calendar_write.py` | 75 | `test_reject_marks_rejected` — unchanged |
| `tests/test_calendar_write.py` | 81 | `test_audit_written_on_approve` — unchanged |
| `tests/test_calendar_write.py` | 102 | `test_propose_rejects_newline_injection` — unchanged |
| `tests/test_calendar_write.py` | 115 | `test_reject_already_executed_raises` — unchanged |

---

## What does NOT change

- Proposal file location: `~/.kage/calendar/proposals/<id>.md`
- Proposal frontmatter format for existing fields (new fields appended to loop)
- Frontmatter parser `_read_proposal()` (already generic)
- HITL flow: propose → queue → approve → execute
- `webapi.py` endpoints — `/kage/queue`, `/kage/queue/{id}/approve`, `/kage/queue/{id}/reject`
- `approve()` return shape (still returns the proposal dict)
- Audit event schema: `{type, op, proposal_id, status, event_identifier, success, ts}`
- Circular-import workaround (`runtime` still imported lazily inside functions)
- Any other module in `src/kage/`

---

## Backwards compatibility

- Any proposal `.md` written before this cycle lacks the four new keys. `approve()` uses
  `.get(key, "")` and coerces to safe defaults (`all_day=False`, `availability="busy"`,
  `alarm_minutes_before=None`, `notes=""`). Result: pre-existing proposals still execute
  correctly, producing the same events they would have before this cycle. Covered by
  `test_approve_preexisting_proposal_without_new_fields` (test #11).
- `cli.py`'s existing calendar-propose invocations (any docs, examples, or user muscle
  memory) continue to work — the four new options are all optional with defaults matching
  the previous behavior.
- Existing `_write_proposal()` body block gets extended (never truncated); a pre-cycle
  proposal that lacks new fields renders the same body it always did (extras list stays
  empty, no `notes:` line, no `· availability: X` fragment).

---

## Verification

**Automated:**
```
uv run pytest tests/test_calendar_write.py -x -q
```
Expect: 23 passing (12 existing + 11 new).

**Manual smoke-test (macOS with Calendar permission granted):**

```bash
# 1. Stage a proposal exercising all four new fields
kage calendar propose \
  --title "Test all-day free · Cycle 45.1 smoke" \
  --start 2026-08-01T00:00:00 \
  --end   2026-08-01T23:59:59 \
  --all-day \
  --availability free \
  --notes "https://example.com · smoke-test source" \
  --why "smoke test for calendar-arm fields"

# 2. Verify frontmatter AND body render correctly
kage calendar queue
cat ~/.kage/calendar/proposals/<id>.md
# Frontmatter: expect all 4 new keys present
# Body: expect "· all-day · availability: free" appended to the times line,
#       and a "notes: https://example.com · smoke-test source" line.

# 3. Approve
kage calendar approve <id>

# 4. In Calendar.app: event appears as all-day, marked Free (does not block),
#    notes field contains the URL, no alarm fires.
```

---

## Cold reviews

- **Cold review 1 (2026-07-26):** independent general-purpose subagent — 4 blockers +
  6 concerns found; fixed in v2:
  - B1: numeric enum values wrong → dropped numeric column, names only
  - B2: `EK.EKAlarm.alarmWithRelativeOffset_` doesn't exist → `EK.EKAlarm.alloc().initWithRelativeOffset_`
  - B3: invariant-enumeration undercount for `propose_create` (6 → 8; later corrected to 9)
  - B4: `_write_proposal()` body block dropped new fields → body now renders conditionally
  - C1: `all_day=True` + non-midnight times → accepted with body-block annotation
  - C2: CalDAV `NotSupported` availability → documented as ponytail with upgrade path
  - C3: `alarm_minutes_before=0` = at-start → documented
  - C4: `notes` length cap 1000 chars → validation added
  - C5: line-number sanity → addressed in v3 by explicit grep-in-doc discipline (see below)
  - C6: cold-review naming → corrected

- **Cold review 2 (2026-07-26):** independent general-purpose subagent — B1/B2/B4/C1-C4/C6
  verified fixed via live PyObjC run (`EK.EKAlarm.alloc().initWithRelativeOffset_(-900)`
  succeeded). New findings, fixed in v3:
  - B3 still off-by-one — v2 said 8 sites, actual is 9 (missed `test_calendar_write.py:81`
    `test_audit_written_on_approve`). Table corrected to 9.
  - New concern: `isinstance(True, int) == True` in Python — `alarm_minutes_before=True`
    would pass v2's validator, be stored as `"True"`, then crash at approve time.
    Validator now explicitly rejects `bool` before the int check. Test #8 added.
  - Scope inconsistency: v2 said "9 new tests" in Scope, "10" in test list, "22" in
    Verification. Reconciled to 11 (adding test #8 for bool rejection).
  - C5 addressed explicitly: the "line-number sanity" concern is instantiated by B3's
    repeated undercount. Discipline going forward — the invariant table in this doc was
    filled by pasting grep output, not typed from memory. Cold review 3 (if triggered)
    should still re-run the grep independently.

- **Cold review 3 (not required):** cold review 2's verdict was "REVISE, no re-review
  needed after — proceed to Step 2." The four fixes in v3 are mechanical and their
  correctness is verifiable by re-running the grep (invariant count) and reading the
  validator patch (bool rejection). If a reviewer wants a third pass anyway, the grep
  above is the single-command verification.

---

## Dev workflow (7-step gate)

- **Step 1** PLAN code → cloud (this doc)
- **Step 2** WRITE code → local Qwen3 via `kage ask --cloud --provider openrouter-free` — targets `calendar_write.py`, `cli.py`, `tests/fakes.py`
- **Step 3** REVIEW code → cloud inline
- **Step 4** PLAN tests → cloud
- **Step 5** WRITE tests → local Qwen3
- **Step 6** REVIEW tests → cloud inline
- **Step 7** RUN tests → local (`uv run pytest tests/test_calendar_write.py -x -q`)

**Mistake log:** every cloud correction of local's output recorded via
`kage remember --project kage-corrections`.

---

## Downstream dependencies

- **Cycle 45.2** (Scout URL upstream fix) — independent, no dependency
- **Cycle 45.4** (Agent provider policy) — independent, no dependency
- **Cycle 45.3** (Scout cockpit drawer) — **hard dependency on this cycle**: the Add-to-calendar
  button in Scout drawer needs `all_day`, `availability="free"`, `notes=<url>` to correctly
  mark backlog items as non-blocking.

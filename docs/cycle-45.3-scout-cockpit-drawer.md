# Cycle 45.3: Scout cockpit drawer — read-only digest reader

*Status: **SHIPPED** (commit `c039733`, 2026-07-28; part of the v0.45.0 release; pushed to `origin/main` 2026-08-02).*

*v3 — 2026-07-27. After cold review 2 (Sonnet subagent): 5 blockers fixed (test count, excerpt field, bootstrap day-nav contradiction, tier-2 label, T1 JS bootstrap conflation). 5 warnings addressed.*

**Unblocks:** none — this is a leaf cycle.
**Depends on (shipped):** 45.2 (Scout URL upstream fix, commit `cf4c7f6`) — cards now carry `**Source:** <url>` lines that this drawer will hyperlink.
**Explicitly deferred (see §Deferred slice):** the per-card "Add to calendar" button that would consume 45.1's new fields. That is a WRITE action and gets its own cycle so it can be cold-reviewed on its own merits.

---

## What this enables

The cockpit's SCOUT drawer at `cockpit.html:936-937` and the SCOUT AGENT card at
`cockpit.html:738-740` are both placeholders today. Verbatim placeholder copy:

> *"Scout digest reader not wired yet — this drawer will render the last real morning
> report once a /kage/scout feed exists. Nothing here is fabricated."*

Scout has been producing real reports for weeks (`~/.kage/scout/2026-07-04.md` = 20 KB, 23
cards; `2026-07-05.md` = 19.5 KB). Users cannot see them from the cockpit; they must open
the file manually in a text editor. This cycle closes that gap with a **read-only drawer**
that renders the latest digest as a scrollable list of cards with:

- source badge (hn / arxiv / github / reddit / rss)
- title
- clickable Source URL (from 45.2)
- tier grouping (Tier 1 Actionable / Tier 2 Watchlist)
- `[x] Cycle candidate` badge if flagged
- back / forward day navigation (bounded to files that exist on disk)

The AGENT card body gets a live one-liner: `23 cards · today · 8 candidates` (or
`no report today — last: 2026-07-05` if today's file is missing).

**Non-goals (explicit):**
- No write actions (approve, reject, add-to-calendar) — see Deferred slice.
- No client-side search / filter across days.
- No editing.
- No identity partitioning (see §Identity axis).
- No manual "run Scout now" trigger — Scout runs on its own cron.

---

## Scope

**Files changed:**

- `src/kage/webapi.py` — new `get_scout_digest(days_back: int = 0) -> dict`
- `src/kage/serve.py` — new route `GET /kage/scout/digest`
- `src/kage/static/cockpit.html` — replace `#panel-scout` placeholder + wire AGENT card `.a-body`
- `tests/test_webapi.py` — 7 new tests

**Not touched:**
- `src/kage/scout.py` — no change (drawer READS what Scout writes; 45.2 already put URLs on disk)
- `src/kage/runtime.py` — no new singleton
- `src/kage/librarian.py` — the Librarian queue already surfaces scout deposits through the existing `/kage/queue` seam; no duplication here
- `src/kage/monitor.py` — untouched

---

## Backend: `get_scout_digest(days_back=0)`

### Signature and return shape

```python
def get_scout_digest(days_back: int = 0) -> dict:
    """Read a Scout digest from disk and parse card headers.

    Returns:
        {
            "date": "2026-07-27",        # ISO date of the target file
            "mode": "today" | "past" | "bootstrap" | "empty",
            "path": "/Users/.../scout/2026-07-27.md" | "",
            "wc": 3421,                   # word count of markdown
            "markdown": "# Scout Report — ...",  # full raw markdown
            "cards": [
                {
                    "tier": 1,           # 1 or 2; 0 = pre-heading uncategorized
                    "source": "arxiv",   # hn|arxiv|github|reddit|rss
                    "title": "Distributed Attacks in ...",
                    "url": "https://arxiv.org/abs/...",  # "" if missing/unsafe
                    "cycle_candidate": True,
                    "excerpt": "Introduces 'Iterative VibeCoding'...",  # "" if field absent
                },
                ...
            ],
            "tier_headings": {"1": "Tier 1 — Actionable", "2": "Tier 2 — Good to Know"},
            "counts": {
                "tier1": 12,
                "tier2": 11,
                "with_url": 21,
                "without_url": 2,
                "candidates": 8,
            },
        }
    """
```

### Behavior

- `days_back=0` → today's file (`~/.kage/scout/YYYY-MM-DD.md` where `YYYY-MM-DD` is today).
- `days_back=N` (N≥0, integer) → N days back from today. Negative values pass
  `str.isdigit()` as `False` and fall through to `days_back=0` in serve.py (today's file).
  No 400 is returned — silent fallback to today is the correct behavior for a read-only endpoint.
- `days_back` capped at **90** upstream in serve.py to prevent path traversal via absurd
  values (though `_dt.date - timedelta(days=N)` returns a valid date, we want a sensible
  bound). Cap of 90 matches `claude_usage.py`'s existing 90-day rollover window.
- If the target file does not exist AND `days_back == 0`, fall back to `bootstrap.md` if
  it exists; `mode = "bootstrap"`. **Important:** `bootstrap.md` uses an old numbered-
  bullet format, not `### [source] Title` card headers. `_SCOUT_CARD_HEADER` will match
  zero lines in it. Therefore: for `mode="bootstrap"`, always return `cards=[]` and
  `counts` all-zero. The `markdown` field still contains the raw file content. The FE
  does NOT render a card list for bootstrap mode — see §Bootstrap FE handling below.
- If no today file AND no `bootstrap.md`: `mode = "empty"`, `markdown = ""`, `cards = []`.
- If the target file for `days_back > 0` does not exist, return `mode="empty"` — do NOT
  silently walk backwards past the requested date (that would hide gaps from the user).

### Card parsing

**Do NOT import `_CARD_HEADER` from `scout.py`.** Importing `scout.py` at module level
triggers ADK imports (`google.adk.agents`, `google.adk.workflow`) at test-collection time.
If ADK is not installed in the test environment, all 6 new tests fail at import — before
any test body runs. This is not theoretical: CI runners and fresh venvs may not have ADK.

Instead, **declare the regex locally** in `webapi.py`:

```python
# NOTE: must match _CARD_HEADER in scout.py exactly — see test_get_scout_digest_card_regex_matches_scout_module
_SCOUT_CARD_HEADER = re.compile(r"^### \[([^\]]+)\] (.+?)\s*$")
```

The drift-detector test (test #6) closes the gap by asserting both patterns are identical
strings at test time without triggering a module-level import of `scout.py`.

**Per-card fields extracted from the markdown block between one card header and the next
`---` line or next `### [...]` header:**

- `tier` — track the last-seen `## Tier N —` heading (regex `^## Tier (\d+)`); assign
  to each card below it. **Cards appearing before ANY tier heading get `tier=0`** — a
  sentinel meaning "uncategorized." In practice this never happens (real reports always
  open with `## Tier 1 — Actionable`), but the parser must handle it to avoid silent
  miscategorization. The FE renders `tier=0` cards under an `"UNCATEGORIZED"` heading.
  Also capture the full heading suffix (everything after `## Tier N — `, e.g. `"Actionable"`,
  `"Good to Know"`) into `tier_headings[str(N)]` so the FE does not hardcode tier labels.
  Verified label in real reports: `## Tier 1 — Actionable`, `## Tier 2 — Good to Know`.
- `source`, `title` — from `_SCOUT_CARD_HEADER` regex.
- `url` — grep for a single line matching `^\*\*Source:\*\* (https?://\S+)\s*$` inside the
  card body. If absent OR the URL fails `_is_safe_url()` (see below), field is `""`.
  Note: reports written before Cycle 45.2 (2026-07-05 and earlier) have no Source lines;
  all cards from those files will have `url=""` — this is correct and expected behavior.
- `cycle_candidate` — three possible marker values in real reports: `[x]` (True), `[-]`
  (False), `[ ]` (False/undecided). Set `True` iff the line matches
  `^\*\*Cycle candidate:\*\* \[x\]`. All other cases, including `[ ]`, are `False`.
- `excerpt` — the first ~200 chars of the body's "relevance" field, trimmed to word
  boundary, ellipsis appended if truncated. Field selection per tier:
  - **Tier 1:** grep `^\*\*Tech relevance:\*\*` and take the rest of that line.
  - **Tier 2:** grep `^\*\*What happened:\*\*` and take the rest of that line.
  - If neither is found: `excerpt=""` (no excerpt shown in the FE card).
- `mode` assignment: `"today"` if `days_back == 0` and today's file exists, `"past"` if
  `days_back > 0` and that day's file exists, `"bootstrap"` if `days_back == 0` and
  today's file is missing but `bootstrap.md` exists, `"empty"` otherwise.

**URL safety (defense in depth):**

```python
def _is_safe_url(url: str) -> bool:
    # ponytail: only http(s) allowed; anything else (javascript:, data:, file:, ...)
    # is rejected. Cards on disk shouldn't contain unsafe URLs (Scout only writes
    # canonical http URLs discovered from feeds), but the FE renders these as
    # <a href="..."> so a stray scheme could be an XSS vector.
    # Upgrade: reuse `urllib.parse.urlparse` once we have >1 URL-validation site.
    return url.startswith(("http://", "https://")) and " " not in url
```

Called both server-side (fields with unsafe URLs get `""` before serialization) AND
client-side (defense in depth — see §Frontend).

### `mode` field semantics

The FE uses `mode` to render the header line honestly:

| `mode`        | Header text                                            |
|---------------|--------------------------------------------------------|
| `"today"`     | `Scout Report — 2026-07-27`                            |
| `"past"`      | `Scout Report — 2026-07-25 · 2 days ago`               |
| `"bootstrap"` | `Bootstrap Report — first-run · Scout hasn't run today` |
| `"empty"`     | `No Scout report for 2026-07-27` (no cards rendered)    |

---

## Backend: `serve.py` route

Mirror the `/kage/monitor/digest` handler at `serve.py:138-144`:

```python
elif path == "/kage/scout/digest":
    q = self._query()
    days_back_str = q.get("days_back", "0")
    if days_back_str.isdigit():
        days_back = min(int(days_back_str), 90)  # cap at 90 days
    else:
        days_back = 0
    self._send_json(200, webapi.get_scout_digest(days_back=days_back))
    return
```

No `identity` query param (see §Identity axis). Read-only, no auth beyond the existing
cockpit token gate. Localhost + Host-allowlist already enforced by the ThreadingHTTPServer
setup — no new surface.

---

## Frontend: `cockpit.html`

Three touch points, in ascending order of complexity.

### T1: AGENT card body (line 738-740)

**There is no existing agent-card poll loop to "add to."** The cockpit uses a one-shot
pattern: each panel's data is fetched once on page load via its own IIFE or init call.
The only recurring poll is `setInterval(fetchAll, 60000)` at line ~1463, which updates
Model Limits/quotas only.

Wire the SCOUT agent card as a **one-shot fetch on page load**, mirroring the Monitor
digest strip at line ~1633:

```javascript
fetch('/kage/scout/digest')
  .then(r => r.json())
  .then(function(d) {
    var body = document.querySelector('.agent[data-drawer="scout"] .a-body');
    if (!body) return;
    if (d.mode === 'empty' || d.mode === 'bootstrap') {
      body.style.color = 'var(--faint)';
      body.textContent = 'No report today — Scout runs at 07:00.';
    } else {
      body.style.color = '';
      var n = (d.counts.tier1 || 0) + (d.counts.tier2 || 0);
      var label = d.mode === 'today' ? 'today' : d.date;
      body.textContent = n + ' cards · ' + label + ' · ' + d.counts.candidates + ' candidates';
    }
  })
  .catch(function() { /* leave placeholder */ });
```

States:
- **populated today:** `23 cards · today · 8 candidates`
- **populated past:** `23 cards · 2026-07-25 · 8 candidates`
- **bootstrap OR empty:** `No report today — Scout runs at 07:00.`
- **fetch error:** placeholder text unchanged; error logged to console only.

### T2: `#panel-scout` drawer body (line 936-937)

Replace the placeholder `.dcard` with a card-list renderer:

```
[header row]     Scout Report — 2026-07-27 · 23 cards
                                                 [◀ yesterday] [today ▶]
[tier1 heading]  TIER 1 — ACTIONABLE (12)
[card × N]       [source-badge] Title of the paper                     [candidate]
                 Source: https://arxiv.org/abs/... ↗
                 (first ~200 chars of tech-relevance as a muted excerpt)
[tier2 heading]  TIER 2 — GOOD TO KNOW (11)
[card × N]       ...
```

**Rendering rules (invariants, non-negotiable):**

1. Every value derived from LLM output (title, URL, excerpt) is written to the DOM via
   `escapeHtml()` — helper already exists at `cockpit.html:1743`. **No `innerHTML` with
   raw LLM strings, ever.** This is not paranoia: Scout ingests external feeds, and a
   feed poisoning attack could inject HTML into a title. The 3e gate is not on this path.
2. URLs are validated a second time client-side with the same http/https check before
   being placed in `href`. Fail closed → render as inert text, not as a link.
3. External links use `target="_blank" rel="noopener noreferrer"` — matches the security
   posture the rest of the cockpit takes for cross-origin links (grep confirms no existing
   external-link idiom because there are no external links yet; establish it here).
4. The muted excerpt is a **substring of the tech-relevance line** cut at word boundary
   ≤200 chars, ellipsis added if truncated. This is a preview — clicking the card row
   opens a nested detail view (see T3).
5. If `cards == []` and `mode == "empty"`, show the "No Scout report for DATE" message
   from the mode table above — do NOT show an empty card list without explanation.

### Bootstrap FE handling (mode="bootstrap", cards=[])

When `mode="bootstrap"`, the drawer renders:

```
Bootstrap Report — first-run · Scout hasn't run today

This bootstrap report was written in an older format and cannot be
rendered as cards. Open ~/.kage/scout/bootstrap.md directly to read it.
```

No card list rendered. The raw `markdown` field is not rendered inline (it's long and
in an old format that `<pre>` would make unreadable). Day-nav IS active — if a dated
report exists for yesterday, the user can navigate to it.

### Day navigation (lines ~936-980 area)

- `[◀ yesterday]` disabled if `days_back >= 90`.
- `[today ▶]` disabled if `days_back == 0`.
- Clicking either refetches with the new `days_back` and re-renders.
- Current `days_back` stored in the drawer's closure state, reset to 0 when drawer closes.

**Nested card detail (T3):**

Clicking a card row expands it in place to show ALL frontmatter fields from that card's
markdown block (raw markdown, rendered as `<pre>` with `escapeHtml()`). No fancy markdown
rendering — the raw markdown is already human-readable and safe as `<pre>`. Cost: ~10
lines of JS. Benefit: users can see the full `kage relevance`, `Where in kage`,
`Complexity`, `Worth your time?`, `Cycle candidate` context without leaving the drawer.

### Existing meta line (line 1725)

Update the `scout` entry in the drawer meta lookup:

```javascript
var meta = { scout: ['SCOUT', 'digest · today'], ... };
```

Change to a getter that reads the current `days_back` state:

```javascript
scout: ['SCOUT', (function() { return CURRENT_SCOUT_DATE ? ('digest · ' + CURRENT_SCOUT_DATE) : 'digest · today'; })()]
```

Or simpler (ponytail): leave the static `'digest · today'` string and update the drawer's
own header line instead. Less code, same information. **Recommendation: leave meta alone,
put date in drawer header.**

---

## Identity axis

Scout reports on disk are **not identity-partitioned** — Scout writes one file per day per
`kage` instance, and the active project at the time of the run is stamped into the
report's own `**Active project:**` header line. The cockpit's identity switcher does not
filter scout results.

**Why this is fine (and what the ceiling is):**

- Scout runs from the user's own launchd, on the user's own machine. There is no
  cross-user leakage risk — everything Scout finds is available to the person running the
  cockpit by definition.
- The `**Active project:**` header inside the report is visible to the reader. If the
  user switches identity in the cockpit, the SCOUT drawer will show whatever Scout ran
  last, which may be under a different project — the header line makes that transparent.
- **Ceiling:** if the user ever adds a second identity that runs its own Scout with its
  own launchd label, both would write to the same `~/.kage/scout/YYYY-MM-DD.md` and
  overwrite each other. This is not a 45.3 problem — Scout itself doesn't currently
  namespace by identity, and fixing it means threading identity through
  `_write_report()`. Out of scope; will surface if/when it happens.

Add a `ponytail:` comment in `get_scout_digest()`:

```python
# ponytail: no identity filter — Scout writes one file per day, project is stamped in
# the report header. Upgrade: if a second identity ever runs its own Scout, tag the
# path with identity in scout.py._write_report and thread it here.
```

---

## Tests (`tests/test_webapi.py` — 7 new)

All new tests use the standard `tmp_path` + monkeypatch pattern already in the file.
Each test writes a fixture markdown file to a fake `KAGE_HOME/scout/` and calls
`get_scout_digest()` directly.

**Test list:**

1. `test_get_scout_digest_today_happy_path` — write today's `.md` with 2 tier-1 cards + 1
   tier-2 card (all with `**Source:** https://...` lines, 1 `[x]` candidate, 1 `[-]`, 1
   `[ ]`), assert `mode=="today"`, `len(cards)==3`, `counts=={tier1: 2, tier2: 1,
   with_url: 3, without_url: 0, candidates: 1}`, and that `[-]`/`[ ]` both have
   `cycle_candidate==False`. Also assert: tier-1 card has non-empty `excerpt` (fixture
   must include a `**Tech relevance:** ...` line); tier-2 card has non-empty `excerpt`
   (fixture must include a `**What happened:** ...` line). Assert `tier_headings["1"]`
   and `tier_headings["2"]` are populated strings.
2. `test_get_scout_digest_missing_falls_back_to_bootstrap` — no today file, write
   `bootstrap.md` with the OLD numbered-bullet format (not card headers), assert
   `mode=="bootstrap"`, `cards==[]`, `counts=={tier1:0, tier2:0, ...}`, but
   `wc > 0` (markdown field is not empty — the raw file was read).
3. `test_get_scout_digest_empty_when_no_report` — no today file, no bootstrap, assert
   `mode=="empty"`, `markdown==""`, `cards==[]`, `wc==0`.
4. `test_get_scout_digest_days_back_no_walk` — request `days_back=1`, target file
   doesn't exist (even if day-2 file does), assert `mode=="empty"` (does NOT silently
   walk backwards past the requested date).
5. `test_get_scout_digest_url_missing_and_unsafe` — write a card with no Source line
   (`url=""`), another with `**Source:** javascript:alert(1)` (rejected by `_is_safe_url`
   → `url=""`), another with `**Source:** http://legit.example.com/path` (`url` passes).
   Assert: first two have `url==""`, third has the legit URL.
6. `test_get_scout_digest_card_regex_matches_scout_module` — import `_SCOUT_CARD_HEADER`
   from `webapi`; inside the test body (NOT at module level) import `kage.scout` and
   read `kage.scout._CARD_HEADER.pattern`; assert both `.pattern` strings are equal (the
   drift detector). The ADK import that `kage.scout` triggers at module-level happens at
   test-execution time here, not at pytest collection time — so it cannot break collection
   of the other 6 tests. Add a comment: "If this test fails, update _SCOUT_CARD_HEADER
   in webapi.py to match scout.py."
7. `test_get_scout_digest_days_back_past_mode` — write a file for 1 day ago (date
   computed from `date.today() - timedelta(days=1)`), call `get_scout_digest(days_back=1)`,
   assert `mode=="past"` and `date` field equals yesterday's ISO string. (Fills the
   gap: `mode=="past"` was not tested in the original list.)

**Not needed** — the frontend HTML rendering does not need pytest coverage; visual
verification is via the cockpit itself (`kage serve` + open cockpit + scout drawer).

---

## Deferred slice (explicitly out of scope for 45.3)

**Cycle 45.3b: Add-to-calendar button in Scout drawer.**

Per 45.1's stated immediate consumer (`docs/cycle-45.1-calendar-arm-fields.md:19`), each
Scout card should get an "add to calendar" button that consumes 45.1's fields as:

```
propose_create(
    title=card.title,
    start=<user-picked date or today>T09:00:00,
    end=<same>T09:00:00,          # all-day ignores time
    all_day=True,
    availability="free",
    alarm_minutes_before=None,
    notes=card.url,               # or full "source: <url> · candidate: ..." line
    why=f"Scout backlog · {card.source}",
)
```

The proposal then lands in the **existing queue drawer** (already wired) for HITL approval
via the existing `/kage/queue/approve` route — no new write endpoint needed on kage's side.

**Why split it out:**
- It's a write action. Write actions get their own cold-review pass.
- It touches the calendar HITL pipeline, not just the drawer.
- It needs a date picker (or a "today" default) — small UX decision that deserves its
  own consideration.
- Splitting keeps 45.3 at one cold-review's worth of surface area.

45.3b is a ~1-day cycle once 45.3 lands.

---

## Cold-review priorities (for the reviewer)

Independent subagent should verify against real repo (not the pitch's memory):

1. **Regex parity:** confirm `_CARD_HEADER` is imported from `scout.py` (not
   re-declared) and that the same pattern parses every card header in the two real
   reports on disk (`~/.kage/scout/2026-07-04.md`, `2026-07-05.md`).
2. **Tier tracking:** the `## Tier N —` heading is what tells us a card's tier; verify
   the state-machine (last-seen tier heading applied to subsequent cards) handles the
   case where a card appears BEFORE any tier heading — assign `tier=0` or reject? (pitch
   currently unspecified — reviewer, please decide and note).
3. **URL safety:** confirm both server-side AND client-side reject `javascript:` /
   `data:` / relative URLs. Test #5 covers server-side; is there an FE analog needed as
   an assertion in a JS `console.assert`?
4. **Bootstrap fallback semantics:** confirm the fallback fires ONLY for `days_back==0`
   (not for arbitrary past days). Test #2 covers happy path; test #4 covers the negative.
5. **`escapeHtml()` coverage:** every LLM-derived string (title, url, excerpt, raw
   markdown in the detail expander) passes through `escapeHtml()`. Grep the new HTML
   builder function for any `innerHTML = ... + card.title` — if you find one without
   `escapeHtml`, that's a bug.
6. **External-link posture:** every `<a href=...>` for an external URL has
   `target="_blank"` AND `rel="noopener noreferrer"` — not just one or the other.
7. **Ponytail comment ceilings:** the two `ponytail:` comments (identity partitioning,
   URL parsing) each name a concrete upgrade path. Verify.
8. **One-shot fetch, no setInterval:** there is no existing agent-card poll loop. The
   SCOUT card fetch is a one-shot on page load (see T1). The only `setInterval` in the
   cockpit is `fetchAll` at line ~1463, which updates Model Limits only. Confirm no new
   `setInterval` was introduced for the scout card (ponytail violation if so).
9. **No accidental write path:** grep the new webapi.py additions for any `write`,
   `save`, `propose_`, `approve` call. This cycle is read-only; find any write and it's
   a scope creep bug.

---

## Dev workflow

- **Step 1** PLAN code → cloud (this doc)
- **Step 2** WRITE code → local Qwen3 via `kage ask --cloud --provider openrouter-free` — targets `webapi.py`, `serve.py`, `cockpit.html`
- **Step 3** REVIEW code → cloud inline + subagent cold review (against real reports on disk)
- **Step 4** PLAN tests → cloud
- **Step 5** WRITE tests → local Qwen3
- **Step 6** REVIEW tests → cloud inline
- **Step 7** RUN tests → local (`uv run pytest tests/test_webapi.py -x -q` + manual cockpit smoke test)

**Manual smoke test (before commit):**

1. `kage serve` in one terminal.
2. Open cockpit in browser, click SCOUT AGENT card → drawer opens.
3. Verify: latest real report renders, cards visible with source badges, Source URLs
   clickable and open in new tab, tier headings separate the two groups, [x] Cycle
   candidate badge visible on flagged cards.
4. Click `[◀ yesterday]` → drawer refetches yesterday's file (or shows "no report"
   honestly). Click `[today ▶]` → returns.
5. Click a card row → expands to show full markdown as `<pre>`.
6. Rename `~/.kage/scout/YYYY-MM-DD.md` temporarily → drawer shows the bootstrap-fallback
   or empty-state message honestly, no fabricated data.
7. Confirm AGENT card body shows accurate `N cards · today · M candidates` string.

**Mistake log:** every cloud correction of local's output recorded via
`kage remember --project kage-corrections`, per the standard 7-step gate.

---

## Downstream dependencies

- **Cycle 45.3b** (Scout add-to-calendar button) — **hard dependency on this cycle**;
  needs the card structure this cycle exposes.
- **Cycle 45.4** (Agent provider policy) — independent, no dependency.

---

## Cold-review log

- v1 (2026-07-27): draft, first cold review dispatched.
- v2 (2026-07-27): after cold review 1 (Sonnet subagent). Findings:
  - B1 FIXED: `bootstrap.md` uses old format; parser always returns `cards=[]` for it.
    Spec now explicit: `mode="bootstrap"` skips card parsing; FE shows a message to open
    file directly rather than rendering an empty card list.
  - W1 FIXED (likely CI blocker): importing `_CARD_HEADER` from `scout.py` triggers ADK
    imports at test-collection time. Changed to local `_SCOUT_CARD_HEADER` duplicate;
    test #6 drift-detector now asserts both `.pattern` strings are equal.
  - W2 FIXED (pitch was wrong): no existing agent-card poll loop. Changed to one-shot
    fetch on page load with explicit JS snippet, mirroring Monitor digest strip pattern.
  - D1 LOCKED: cards before any tier heading get `tier=0`; FE renders "UNCATEGORIZED."
  - D2 LOCKED: `mode="bootstrap"` + `cards==[]` → FE shows "older format, open file directly."
  - D4 LOCKED: Tier 1 excerpt from `**Tech relevance:**`; Tier 2 from `**What happened:**`.
  - B2 FIXED: `mode="today"` vs `mode="past"` now explicit in per-card field spec.
  - W3 NOTED: `_is_safe_url` is scheme-only; `escapeHtml()` on URL is the real XSS guard.
  - W6 FIXED: added test #7 for `mode="past"` path.
  - W7 NOTED: pre-45.2 reports have no Source lines; smoke test must use a post-45.2 file.
  - D3, W4 noted but no pitch change needed (D3 = Qwen3 guidance; W4 = cosmetic).
  - Test #1 updated to cover `[-]`/`[ ]` cycle_candidate cases. Test #2 updated to assert
    `cards==[]` honestly. Test #5 updated to include a legit URL positive case.
  - **Count updated: 7 tests (was 6).**
- v3 (2026-07-27): after cold review 2 (Sonnet subagent). Findings:
  - B1 FIXED: Scope section and Tests header both said "6 new tests" while 7 were listed. Updated both to 7.
  - B2 FIXED: `excerpt` field specified in card parsing but absent from return shape docstring. Added `excerpt` + `tier_headings` to card schema.
  - B3 FIXED: Tier-2 ASCII mockup label said "WATCHLIST"; real reports use "Good to Know." Fixed label to match. Added `tier_headings` dict to return shape so FE derives labels from data, not hardcode.
  - B4 FIXED: Bootstrap FE section had "No card list, no day-nav" then "yesterday nav is still active" in the same paragraph. Removed "no day-nav" — day-nav IS active for bootstrap mode.
  - B5 FIXED: T1 JS snippet only treated `mode==='empty'` as the "no report" state; `mode==='bootstrap'` fell into `else` and showed "0 cards · today · 0 candidates." Fixed to `if (d.mode === 'empty' || d.mode === 'bootstrap')`.
  - W1 FIXED: Source URL regex `$` changed to `\s*$` to avoid false-miss on lines with trailing whitespace.
  - W2 FIXED: Cold-review checklist item #8 was stale from v1 (mentioned "existing loop"). Updated to describe the one-shot pattern.
  - W3 FIXED: Test #6 comment "pytest collects it last by convention (name sorted)" was wrong (alphabetically "card" sorts first). Removed false claim; clarified that the ADK import runs at test-execution time, not collection time.
  - W4 FIXED: Negative `days_back` description changed from "400 upstream" to accurate behavior (`.isdigit()` → False → silently falls back to 0).
  - W5 FIXED: Test #1 now asserts `excerpt` is non-empty for tier-1 and tier-2 fixtures; asserts `tier_headings` dict populated.

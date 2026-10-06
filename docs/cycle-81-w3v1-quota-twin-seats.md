# Cycle 81 — W3v1: the twin-seat quota widget

*Status: **PITCH**, two cold reviews, partly built. Drafted 2026-10-02. Cycle number claimed
at draft time per CLAUDE.md's doc-naming HARD RULE (81 was unclaimed; note `cycle-82` already
existed on disk, so 81 was not simply "the next number after the highest").*

*Built so far: **S1a** (3 pure parsers, 8 tests), **S1cred** (credential hardening, 5 tests,
unplanned — two live bugs closed), **S1a-fix** (the 2 cold-review defects, 8 tests), and
**S1a-fix-2** (7 more defects a second, independent cold review found, 7 tests). Suite
**1657 passed / 5 xfailed**; `ruff check src/kage` clean. Nothing committed.*

*The second cold review is the one worth reading about: it found that `_normalize_quota` and
`_same_seat` both still **raised**, against their own never-raises contract; that `_same_seat`
would **hide a real account** whenever one seat failed to identify itself; and that three
numbers in this document — the 204px budget, a 3.9px overrun, and a claim about the mockup's
own self-check — had been **fabricated in the very edit that was correcting earlier wrong
numbers**. §2.4 now records that history on purpose.*

*Widget id `w3`, version `v1`. Both must also appear inside the shipped artifact as a manifest
field — see §7.3. A version that lives only in a filename drifts the moment a generator writes
the code.*

*Design history: fifteen mockup rounds, all on disk under `docs/mockups/`, all untracked as of
this draft. Round P is the current one. §6 is the cross-reference; read it before reopening any
decision, because several rounds are superseded and the transcript does not mark which.*

---

## 1. What this is

A cockpit widget showing **both Claude seats at once** — the Northeastern university seat and
the personal Pro seat — each with its session window and its weekly window, four gauges total.

The thing it exists for: today there is no surface that answers *"which seat should I be on
right now, and am I about to run out."* `claude-pool` answers it in a terminal; the cockpit's
existing model-limits panel shows one seat and, per §2.1, may be showing nothing at all.

**The design insight this cycle rests on**, and the reason it is not just a prettier gauge:
percent-consumed cannot rank urgency across windows of different lengths. The widget already
has both numbers it needs — how much is gone, how long is left — and never multiplied them.

```
   pace  =  used%  /  elapsed%          elapsed% = (window - remaining) / window

   pace 1.0  ->  lands exactly at 100% when the window resets
   pace 1.7  ->  will hit the ceiling well before reset
   pace 0.6  ->  will finish the window with headroom to spare
```

Measured on round P's own demo data, the ranking this produces is **close to the inverse** of
the ranking percent produces:

```
   seat  window   used%   pace    percent rank   pace rank
   uni   weekly     62   52.1x         3rd          1st
   pro   session    41    1.71x        4th          2nd
   pro   weekly     93    1.35x        1st          3rd
   uni   session    88    1.16x        2nd          4th
```

The gauge the current design paints most calmly (`pro` session, 41%, identity blue) is the
second most urgent thing on screen. The inversion holds with the 52x outlier dropped.

Borrowed, with sources, from Google SRE's error-budget work: *"Burn rate is how fast, relative
to the SLO, the service consumes the error budget"*
(<https://sre.google/workbook/alerting-on-slos/>). The multi-window part of their technique is
why §3.6's early-window floor exists rather than a single threshold.

---

## 2. Requirements and constraints this was designed against

### 2.1 PARTLY SETTLED 2026-10-02 — the weekly half of the shipped reader is dead

**Measured live** via the already-running `kage serve` on localhost (no keychain read, no token
minted, nothing new fetched inside the 180s TTL), against the **university** seat:

```
   GET /kage/claude-quota  ->  available: true
     five_hour         {utilization: 23.0, resets_at: 2026-10-02T20:20:00Z,
                        limit_dollars: null, used_dollars: null, ...}   <- REAL
     seven_day         null                                            <- DEAD
     seven_day_opus    null
     seven_day_sonnet  null
```

So `five_hour` is a real top-level key and the **session** window works. `seven_day` is
**null**, and `cockpit.html:1370` reads exactly that pair — meaning the shipped quota panel has
been drawing a session bar and **no weekly bar at all.** Confirmed live bug, independent of
any remaining shape question.

Two further facts this turned up: the response carries `limit_dollars`, `used_dollars`,
`remaining_dollars` and `locked_reason`, which **neither** existing reader models — so the
shape has already evolved at least once; and `get_claude_quota()` builds its result from five
named keys and **strips everything else**, so this read cannot show whether `limits[]` is also
present. The weekly number almost certainly lives there as `weekly_scoped`/`weekly_all`, which
is where `claude-pool` found real values.

**The design consequence, and it is the important one: do not pick a shape. Read both.**
A shape that has migrated once will migrate again, so S1's reader tries `limits[]` first,
falls back to the flat keys, and **fails loud if neither yields a weekly** rather than
returning `available: true` with a null — which is the bug being fixed.

**SETTLED 2026-10-02 — and it was already settled in this repo before this pitch was drafted.**
`docs/backlog.md:1661` carries a live capture from **2026-08-29** showing `limits[]` and the
flat keys **coexisting in one response**, with the 18 top-level keys enumerated beside it:

```json
"limits": [
  {"kind":"session",   "group":"session","percent":27,"severity":"normal",
   "resets_at":"2026-08-29T18:09:59Z","scope":null,"is_active":true},
  {"kind":"weekly_all","group":"weekly", "percent":3, "severity":"normal",
   "resets_at":"2026-09-05T07:59:59Z","scope":null,"is_active":false}
]
```

So read-both was already the right call for a reason stronger than caution: both shapes are
genuinely live at once. Two further consequences this pitch had not drawn, both carried from
that backlog entry:

- **`severity` is server-computed.** §3.6's pace bands invent thresholds the server already
  publishes. Pace is still the right *headline* (it answers "will this last?", which
  `severity` does not), but a band boundary kage made up where the server states one is a
  defect waiting to drift. **Open: reconcile the two before S3.**
- **`is_active` says which limit is actually binding.** Live, `session` was `true` and
  `weekly_all` `false`, and both existing clients render two bars of equal weight — losing
  that signal entirely. The twin-seat widget would lose it four times over.

A credential probe was drafted into an earlier revision of this section to settle a question
this capture had already answered. It was never run. **Check `docs/backlog.md` before
designing an instrument** — [[reference_backlog_tracker]] exists for exactly this.

### 2.1b The original framing, kept because the reasoning still applies

**Two readers of the same endpoint disagree about its shape, and only one has live evidence.**

```
   endpoint (both):  https://api.anthropic.com/api/oauth/usage

   src/kage/webapi.py:98  get_claude_quota()
       data.get("five_hour")  data.get("seven_day")
       data.get("seven_day_opus")  data.get("seven_day_sonnet")
       -> flat top-level keys, each carrying {utilization, resets_at}
       evidence: tests/test_webapi.py:774, a fixture this repo wrote itself

   ~/.kage/bin/claude-pool:93
       for lim in data.get("limits", []):  out[lim["kind"]] = {percent, resets_at}
       kinds: session · weekly_all · weekly_scoped
       evidence: ~/.kage/state/pool-cache.json, 2026-09-20, REAL non-zero values
                 (pro session 4 / weekly 18, uni session 4 / weekly 0)
```

If the response carried only `five_hour`/`seven_day`, `data.get("limits", [])` would be empty
and every `claude-pool` percentage would be `0`. Pro's weekly came back **18**. So `limits[]`
is real.

What that does **not** settle: whether the response *also* carries `five_hour`/`seven_day` for
compatibility. If it does, `webapi.py` is fine. If it does not, then
`get_claude_quota()` has been returning `{"available": True, "five_hour": None, ...}` —
**available-but-empty**, the worst failure mode, because nothing downstream checks. The audit
log records `quota_check provider=claude outcome=ok` (most recently 2026-10-02T11:24), which
proves only that HTTP succeeded and JSON parsed. `.get()` on a missing key raises nothing.

And the shipped cockpit consumes exactly the suspect shape:

```
   src/kage/static/cockpit.html:1370
       var fh = claude_d.five_hour, sd = claude_d.seven_day;
```

**The one command that settles it. Chirag runs this, not an agent** — it reads a live
credential, and per CLAUDE.md nothing here acts autonomously. It is a *read* with an
already-valid token, so it does not mint anything and does not spend quota:

```bash
python3 - <<'PY'
import json, subprocess
tok = subprocess.run(["security","find-generic-password","-s",
       "Claude Code-credentials","-w"], capture_output=True, text=True).stdout
tok = json.loads(tok)["claudeAiOauth"]["accessToken"]
import urllib.request as u
r = u.Request("https://api.anthropic.com/api/oauth/usage",
      headers={"Authorization":"Bearer "+tok,"anthropic-beta":"oauth-2025-04-20",
               "User-Agent":"claude-cli/1.0.0 (external, cli)"})
d = json.loads(u.urlopen(r, timeout=10).read())
print("TOP-LEVEL KEYS:", sorted(d.keys()))
print("has limits[]:", "limits" in d, "| has five_hour:", "five_hour" in d)
PY
```

**Until that runs, slice 0 below is unscoped.** Everything in §3 is frontend and stands
regardless; nothing in §4 can be built on a reader whose shape is unconfirmed.

### 2.2 The seat fingerprint — and why folder names are banned

Each seat's response carries **exactly two** limits: `session`, plus **one** weekly kind,
never both. That weekly kind *is* the seat identity:

```
   weekly_scoped  ->  the Northeastern university seat
   weekly_all     ->  the personal Pro seat
```

**Derive the label from `limits[].kind`. Never from a config-directory name.** `claude-pool`
currently derives it from its `POOLS` table (`~/.claude-university` vs unset) and the labels
have been inverted four times. The directory layout is also booby-trapped in a way that is
easy to re-break: setting `CLAUDE_CONFIG_DIR=~/.claude` explicitly is **not** the same as
leaving it unset, because the keychain slot name appends `sha256(path)[:8]` only when the var
is set at all — an explicit `~/.claude` looks for a slot that does not exist and Claude Code
reports "not logged in". `claude-pool:27` already documents this; it must not be rediscovered.

Suggested shape, so the label has one origin:

```python
def _seat(q):
    """Seat identity from the response's own limit kinds. Never a folder name."""
    kinds = {lim.get("kind") for lim in q.get("limits", [])}
    if "weekly_scoped" in kinds: return "uni"
    if "weekly_all" in kinds:    return "pro"
    return "unknown"          # never guess, never default to a real seat
```

The `unknown` branch is deliberate and follows Cycle 75's locked D1: default to `unknown`,
never to a real value. Cycle 80 shipped the colour version of that same bug —
`--accent`'s `initial-value` was byte-identical to personal's accent, so an unresolved widget
silently rendered as a real identity.

### 2.3 Never auto-refresh an expired token

**HARD.** Minting a token spends quota in order to measure quota. On a 401 the widget shows an
honest seam and stops — it never re-auths, never retries into a refresh. **This rule has never actually been written down on the Claude path.** `webapi.py:143`'s
`ponytail: no refresh` sits inside `_gemini_oauth_token()`; `_claude_oauth_token()`
(`webapi.py:61-87`) carries no such note. Worse, `~/.kage/bin/claude-pool:59-88` does exactly
the forbidden thing — its `_refresh()` runs `claude -p ok` on a 401, self-described as
*"Costs one trivial inference call."* So the one existing reader on this machine **violates
this rule**, and S2's honest-401 seam is new behaviour, not inherited. Never call
`claude-pool` from kage to read quota.

Round P enforces the mockup half of this with a live check rather than prose: every network
API is wrapped in a counter and a check asserts `NET === 0`. Mutation-tested both directions —
injecting one `fetch()` flips it to FAIL. An earlier version of that check grepped the page
for the word "refresh" and could never pass, because the check's own label rendered into the
DOM it was searching.

### 2.4 Space budget — measured, not estimated

**CORRECTED TWICE. The number is 202px.** Derived from `cockpit.html`: `.body` is
`grid-template-columns: 256px 1fr 300px` (line 171), `.rail { padding: 12px }` (line 172),
`.widget { padding: 13px 14px }` (line 373) — and, the part both earlier attempts missed,
every widget is `class="glass widget"` where `.glass` carries `border: 1px solid var(--rim)`
(line 92) under `* { box-sizing: border-box }` (line 59), so **the border is inside the
232px**:

```
   left rail column         256px
   .rail padding 12px x2    -24px
   rail widget outer        232px
   .glass border 1px x2      -2px          <- missed by BOTH earlier attempts
   .widget padding 14px x2  -28px
   content box              202px          <- every row must fit inside this
   smallest geometry        7px bar lane / 6px session stroke

   round P, measured in the rendered DOM:
     P1/P2/P4/P5 widest row   196px        (6px slack)
     P3 widest row            198px        (4px slack)   <- the shipped choice, it FITS
     widget height            179px
     ring form (round E)      195px
```

**The history here is the lesson, so it is kept.** The first figure was 212-214px (wrong
widget padding). The second was 204px (right padding, no border) — written in the same edit
that was *correcting* the first, from `.claude/skills/cockpit-ui/SKILL.md`, which carried the
same 2px error and has now been fixed too. A third claim, that "the round-P mockup still
checks the old 212px figure and so passes while P3 overruns," was **fabricated**: the mockup
asserts `>204.5` at line 601 and reports 22/22. And the "P3 overruns by 3.9px, must shed 4px
before S3" work item was a **phantom** — 207.9px was computed by summing the four children of
a *superseded* P3 row (`trackW` 116) while omitting its three 6px gaps; the shipped P3 uses
`trackW = 88` and measures 198px. Nothing needs shedding.

Three wrong numbers in a row, each written while correcting the last, all from arithmetic on
CSS instead of measurement of a rendered box. **Measure the DOM.**

One real constraint survives all of it: the mockup's own `getBoundingClientRect()` check is
set at 204.5 against a true 202px box, and because the mockup's `.w` is itself border-box with
a 1px border its rows are structurally clamped to 202 — so that leg **can never fire**. Only
the `scrollWidth` leg is live. Tighten it to 202 before S3.

A row overrun is not theoretical here. Round F shipped a row needing **209px** (re-measured;
the previously recorded 226.6px does not reproduce) against its own 212px box —
confirmed in the DOM, and the visible symptom was exactly what Chirag reported as
*"93 / wk 2d 04h ... exceeding the limits."* Every form now carries `overflow:hidden` so a
future overrun clips loudly instead of reflowing silently.

### 2.5 Countdown range is 33.6x

Session windows run 5 hours; weekly windows run 7 days. One widget renders both, so a
treatment keyed to rate-of-change behaves differently by a factor of **33.6** between the two
rows (168h / 5h). An earlier **137x** in this heading and in §5.2 was simply wrong, and §5.2's
argument is correspondingly weaker than it was written to be. This is the constraint behind §3.6 and behind §5.2's open concern about the elapsed
marker.

`resets_at` is **nullable** — `claude-pool:388` fixtures it as `None` and its own selfcheck
asserts that case. A null reset must render as an honest unknown, not as `0h 00m`.

---

## 3. Locked decisions

Everything here is settled and should not be reopened without new evidence. Where a number
appears, it was computed; the script that computed it is named.

### 3.1 Structure — the fill carries identity, the track carries state

This reverses rounds Y through G, where hue carried urgency and identity hue appeared only
below 60%. That arrangement made identity encoding **dead**: a seat's own colour showed only
when its value was low, which is exactly when nobody cares which seat it is.

Adopted from Stephen Few's bullet-graph specification
(<https://www.perceptualedge.com/articles/misc/Bullet_Graph_Design_Spec.pdf>), whose structure
this widget had already half-reinvented — the session edge line *is* his comparative measure,
the tick barcode *is* his quantitative scale. The missing component was the qualitative range,
and it is the one that frees the fill.

```
   +--------------------------------------------------+
   |  track  = qualitative range, keyed to PACE       |   <- state
   |  +--------------------------+                    |
   |  | fill = seat identity hue |   <- permanent     |
   |  +--------------------------+                    |
   |             | edge line = session head           |
   +--------------------------------------------------+
        ^ tick barcode below = quantitative scale
```

### 3.2 The bands are isoluminant — Few's polarity inverted, his mechanism kept

Few prescribes ranges as intensities of one hue, dark for poor. **On `#16191f` that fails in
both directions**, measured in `pace.py` and `pace2.py`:

```
   scheme                        adjacent step   worst fill   verdict
   HOT  brighten toward red      1.15-1.40:1       1.03:1     fill destroyed
   DEEP deepen toward red        1.01-1.07:1       2.19:1     bands invisible
   ISOLUMINANT hold Y, shift hue   dE 6.3-8.6      2.04:1     works
```

Luminance is the one axis that is already spent — the fill needs all of it. So the band holds
luminance at the track's and moves in hue only. Contrast ratio is **blind** to this by
construction (it is luminance-only), which is why band separation is specified in CIE Lab dE
and the check asserts both halves:

```
   B0  #20242c   on pace or better
   B1  #2b2230   slightly over
   B2  #36202e   over
   B3  #431d29   will not last

   invariant: no band differs from the track by more than 1.15:1   (fill stays readable)
   invariant: adjacent bands differ by dE >= 4                     (bands stay distinct)
```

Both are scripted checks in round P, not prose.

### 3.3 Palette — and the defect this cycle finally fixes

`#31598f` (pro weekly) sat at **2.19:1** on the track, below the 3.05:1 large-graphic floor,
and was knowingly carried for six rounds as a palette decision left to Chirag. Making identity
permanent in the fill removed that option: every identity tone must now clear the floor on the
*hottest* band.

```
   tone      was        now        on track   on hottest band   floor 3.05
   uni wk    #3f8579    #3f8579      3.59:1        3.35:1          clears
   uni se    #97cdbb    #97cdbb      8.71:1        8.13:1          clears
   pro wk    #31598f -> #5475a8      3.32:1        3.10:1          clears   <- FIXED
   pro se    #4c79bc -> #8fb4e8      7.30:1        6.82:1          clears   <- lifted to
                                                                               keep the pair
                                                                               spread
```

Identity now lives permanently in hue, which promotes colour-vision deficiency from polish to
correctness. Simulated with Viénot/Brettel/Mollon 1999 in `pace3.py`:

```
   uni vs pro, deuteranopia   dE 32.5 (wk)  36.4 (se)
   uni vs pro, protanopia     dE 35.2 (wk)  37.9 (se)
   pair spread                uni dE 27.9   pro dE 23.8
```

A warmer pro pair (`#6d6fb8`/`#a3a2ef`) measured better still under CVD (dE 41-50) but shifts
pro from blue to violet. Rejected as a larger identity change than this cycle needs; recorded
here because it is the upgrade path if CVD separation ever has to improve.

**Still carried, still not fixed:** `#4a505c`, the kind tag (`scoped` / `all`), sits at
**2.17:1** against the panel — below the 4.5:1 floor for small text. It is small, secondary,
and deliberately quiet, and fixing it is a legibility decision Chirag has not made. Logged, not
silently inherited.

### 3.4 Texture — D2 grey checkerboard

4px tile, two 2x2 squares on the diagonal, 16% tonal gap against the band beneath.

```
   D2 = {gap: 0.16, tile: 4, rects: [[0,0,2,2],[2,2,2,2]]}
```

Chosen from eight dither patterns in round D (*"makes it feel like original macintosh os
vibes"*), and it is the only pattern that stayed consistent across both the bar and the
circular forms.

The finding that made it legal: true 1-bit Macintosh patterns are pure black, and every
canonical density fails the contrast floor (ltGray 2.83, gray 2.14, dkGray 1.44). With colour,
**density and darkness are separate knobs** — each pattern gets its own tonal gap, so all
eight land at 3.10:1. That is also why the sparse dot grid reads as crisp stipple: 16%
coverage buys an 84% tonal gap, and the extreme two-tone contrast is the crispness.

**One source, two consumers.** The CSS background tile and the SVG `<pattern>` are generated
from the same `rects` list by `tileURL()`, because in round D they were written twice and
diverged — D7's CSS drew 25% coverage while its SVG drew a different set.

### 3.5 Numbers — N3 per gauge, N2 per seat, P3 pace per gauge

```
   N3   percent, per gauge row, 8.5px tabular        locked round X
   N2   one headline number per seat, 19px           locked round X; carries PACE, not
        percent -- D1 (d), 2026-10-02
   P3   pace multiple, per gauge row, 8px            locked round P, this cycle
   FULL replaces the number at >=100%                locked round Y
```

`FULL` exists because red is spent at that point — the terminal state cannot be *more* red, so
it changes the glyph instead.

Pace renders as `--` below the §3.6 floor. **D4 is open on that glyph** — `--` currently reads
as missing data rather than "too early to say."

### 3.6 The early-window floor

```
   if elapsed < 10%:  band = B0, pace displays "--"
```

Pace is unstable early by construction: two hours into a weekly window, any usage at all reads
as a huge multiple. Round P's own demo data produces `52.1x` for a window that is 1.19%
elapsed. Without a floor the widget screams every Monday morning, which is how a real alarm
gets ignored.

This is the single-window simplification of SRE's multi-window technique, and it is a
simplification, not an equivalent. `ponytail:` one window plus a floor, where the source
prescribes a short window confirming a long one. Ceiling: a genuine fast burn inside the first
10% of a window is invisible until the floor lifts. Upgrade path: a second short window over
the last 30 minutes, which needs usage *history* — and no history exists, because
`get_claude_quota()` returns an instantaneous reading with no ledger behind it.

Band thresholds ship as below and are expected to move once there is real usage to tune
against. They were chosen by judgment, not measurement, and this cycle should not pretend
otherwise.

```
   pace < 1.00  -> B0      1.00-1.25 -> B1      1.25-1.60 -> B2      >= 1.60 -> B3
```

### 3.7 Both forms ship, as two separate pipeline runs

Decided by Chirag 2026-10-02, with the reasoning recorded because it changes the build shape:
it exercises the pipeline twice, both forms get real use so suitability is decided by use
rather than argument, and the backend is shared so only the frontend differs.

**Sequential, bar first.** Not a preference — local (Qwen3 via Ollama) writes all
implementation code and Ollama is effectively a single slot, which is already a recorded
constraint in this project's memory. Two pipelines cannot run concurrently.

```
   w3v1  bar form     round P, P3, 179px, fully designed and measured   -> build first
   w3v1  ring form    round E geometry, 195px, PACE PLACEMENT UNDESIGNED -> needs round H
```

Few's own argument is that a linear form reads more efficiently than a radial one, and
Cleveland & McGill (1984) rank aligned position on a common baseline above angle and area —
which bears on four gauges compared at once. That argument lost to shipping both and finding
out, which is a legitimate answer and the reason this is recorded rather than re-litigated.

### 3.8 Settled elements — the regression list

Round P enforces 21 of these as scripted checks that re-run on every state change. Any later
round or build must keep passing them; this is the list a new render gets diffed against.

```
both seats always rendered · seat kind from limits[].kind, never a folder name · weekly AND
session gauge per seat · weekly and session never share a lane · session edge line on every
session gauge · N3 on every gauge · N2 once per seat · tick barcode per seat · D2 on every
live fill · identity hue permanent, not only below 60 · every identity tone >= 3.05:1 on the
hottest band · no band >1.15:1 from the track · adjacent bands dE >= 4 · early-window floor
holds · floor is not a blanket mute · no row exceeds 202px (§2.4) · exactly one seat marked active ·
widget fits 232px · the widget never touches the network
```

The two worth naming as *why*: the calendar in Cycle 79 was studied in isolation across six
rounds and the next assembled widget shipped **without a calendar at all**, caught by Chirag
and not by any review. And round D once shipped a check whose body was `return true;`.

---

## 4. Open decisions — Chirag's to make, flagged not guessed

| id | decision | status | recommendation |
|----|----------|--------|----------------|
| ~~D1~~ | **N2 ranking** | **LOCKED 2026-10-02: (d), N2 *is* the pace** | see below for the record |
| **D2** | Mount: rails cockpit, or flag-gated Orbit | OPEN | rails — it is the surface in daily use |
| **D3** | Poll cadence | **OPEN, but the key is NOT optional** | 180s TTL, but `_cached` **must be keyed per seat** — see below |
| **D4** | Young-window glyph — now renders in the **loudest** position (see D1) | **OPEN, escalated** | show elapsed instead, e.g. `2h in` |
| **D5** | `scoped` / `all` label placement | OPEN | L5 — move it onto the weekly countdown line |
| **D6** | Kind-tag contrast `#4a505c` at 2.17:1 (§3.3) | OPEN | leave; it is deliberately quiet |

Resolved by standing constraint, recorded so they are not re-asked: never auto-refresh a 401
(§2.3) · `reaches_network: true`, the first widget for which this is true · fills run in the
usage direction while countdowns count down · the active seat is the LED, because depth is
parked (§5.1).

### D3 — a one-word trap that would ship a real bug

`webapi._cached(key, compute)` is called today as `_cached("claude", _fetch)` — **one key for
one provider** — and its own ponytail at `webapi.py:49` says *"cache key is provider-only, not
identity-scoped."* A twin-seat reader calls the endpoint **twice in one cycle with two
different keychain slots.** Reuse that key literally and the second seat is served the first
seat's payload for up to 180s — and since §2.2 derives the *label* from the response, both
seats then render as the **same seat**. That is §2.2's own failure mode, manufactured by
kage's cache instead of by a login state.

```
   WRONG   _cached("claude", ...)              -> seat B gets seat A's data
   RIGHT   _cached("claude:" + seat_id, ...)   -> one entry per seat
```

The audit record needs the same treatment: `get_claude_quota` writes
`{"type":"quota_check","provider":"claude","outcome":"ok"}` with **no seat field**, so two
seats produce two indistinguishable records. Add the seat.

### D1 — the record of why

Locked to **(d)** by Chirag on 2026-10-02. Kept in full because the four answers produce
materially different widgets, and a later reader needs to know the other three were considered
rather than missed.

N2 is the widget's only **loud** element. The band was made isoluminant on purpose, which
buys flat fill contrast at the cost of pre-attentiveness: dE 6-9 is clearly visible when
looked at and does not catch the eye across a desk. Drop N2 and the largest remaining element
is the seat name at 12px, every number falls to 8.5px, and the widget stops being something
noticed and becomes something read.

```
   a) drop N2            frees the header, kills the mismatch, leaves nothing loud
   b) rank by pace       names the window that will actually run out first;
                         headline (41) will not match the longest bar (93)
   c) rank by percent    headline always matches the longest bar;
                         now the number and the band colour disagree
   d) N2 IS the pace     "1.7x" as the headline -- no unit collision with any bar,
                         answers the widget's question in its loudest position;
                         costs a convention the reader has to learn
```

**LOCKED: (d).** It is the only option where the loud element and the widget's purpose are the
same thing, and it dissolves the headline-vs-longest-bar mismatch by changing the unit rather
than by explaining it away. The runner-up was (b) with a louder `se`/`wk` suffix.

**Consequence, and it is not cosmetic.** Below §3.6's early-window floor, pace renders `--`.
With (d) locked, that `--` now occupies the 19px headline — the loudest element on the widget
shows nothing at the exact moment a window is young. **This is what escalates D4.** Whatever
D4 chooses has to read well at 19px, not just at 8px, which rules out a bare dash. The leading
candidate is the elapsed time itself (`2h in`), because it is honest, it is never empty, and it
tells the reader precisely why there is no pace yet.

---

## 5. Explicitly NOT decided, NOT built

### 5.1 Depth is parked

Chirag, 2026-10-02: *"lets work on the depth later we are not getting it right."* Rounds F and
G (`w3-quota-depth.html`, `w3-quota-depth-levels.html`) stay on disk as the measurement
record, not as pending work. What they established and what survives them:

A surface tone step is invisible on this panel (1.03-1.16:1) and any step large enough to see
swallows the track. **Only highlights carry depth** (1.29-1.52:1 against shadow's 1.08-1.11:1).
Never press the fill — it breaks at 12% opacity; press the *track*, which raises fill contrast
3.53 -> 4.07. Measure plate-against-plate, not plate-against-panel, because the two seats are
adjacent. Round F's apparent ceiling was an artefact of getting both of those wrong.

Consequence for this cycle: the active-seat marker is the plain LED, and nothing in §3 depends
on depth.

### 5.2 The elapsed marker was not chosen, and its concern is unresolved

P2 was recommended and lost to P3. The concern recorded against it still stands if it ever
returns: on a 5-hour window the tick advances ~0.3% per minute while the fill barely moves,
so it may read as drift rather than as a reference. If it comes back, it likely belongs on the
weekly gauge only, where it moves 33.6x slower (§2.5).

### 5.3 No ring pace design exists

The ring already uses four elements — centre number, one satellite number per arc, arc fill,
tick rim. A pace number is a fifth and the centre is the obvious home but it is occupied. The
ring pipeline is therefore gated on **round H**, a labelled-alternates pass on *what gives way
in the centre*. That is a design round, not a tweak, and it has not been done.

### 5.4 No usage history, so no burn trend

`get_claude_quota()` returns an instantaneous reading. There is no ledger, so the widget cannot
show a trend, a sparkline, or SRE's confirming short window (§3.6). Not a gap in this cycle —
a gap in the data, named so it is not mistaken for an oversight.

### 5.5 Nothing is committed

Fifteen mockup rounds, 8,237 lines (`cat docs/mockups/w3-*.html | wc -l`), all untracked. Whether they are committed, and whether as
one commit or alongside the implementation, is Chirag's call. They are the argument record for
every decision in §3 and a superseded round is the evidence for why the surviving one won.

---

## 6. Cross-reference — where each decision was actually made

| round | file (`docs/mockups/`) | lines | what it settled | state |
|-------|------------------------|-------|-----------------|-------|
| Q | `w3-quota-timeline-forms.html` | 412 | shared timeline rejected | superseded |
| R | `w3-quota-single-bar-sweep.html` | 559 | single-bar encodings swept | superseded |
| S | `w3-quota-concentric.html` | 449 | concentric rings explored | superseded |
| T | `w3-quota-noncircular.html` | 549 | non-circular forms | superseded |
| U | `w3-quota-simple-shapes.html` | 481 | simple shapes | superseded |
| V | `w3-quota-shortlist.html` | 388 | shortlist narrowed | superseded |
| W | `w3-quota-colour.html` | 590 | palette survey; found `#31598f` | superseded by P |
| X | `w3-quota-ramp-and-numbers.html` | 844 | **N2 + N3 locked**; XC edge line | live (§3.5) |
| Y | `w3-quota-full-widget.html` | 740 | red-only ramp; split track; `FULL` | ramp superseded by P |
| Z | `w3-quota-shading.html` | 393 | eight textures surveyed | superseded by D |
| D | `w3-quota-dither.html` | 506 | **D2 checkerboard locked** | live (§3.4) |
| E | `w3-quota-pair.html` | 556 | **both forms, 171/195px**; seat markers | live (§3.7) |
| F | `w3-quota-depth.html` | 619 | depth treatments; row overrun found | parked (§5.1) |
| G | `w3-quota-depth-levels.html` | 483 | five depth levels | parked (§5.1) |
| **P** | **`w3-quota-pace.html`** | **668** | **pace; Few structure; isoluminant bands; palette fix** | **current** |

Artifacts: round P is <https://claude.ai/artifact/GepYVx3Ps1fkt5u7ZdkRqg>. Earlier rounds have
their own URLs in the session record; the files on disk are authoritative.

---

## 7. Build plan

### 7.1 The gate applies — this is not handoff-to-any-agent work

Per CLAUDE.md's Implementation Workflow HARD GATE, per slice, in order:

```
   1 PLAN code   -> cloud        2 WRITE code  -> local (Qwen3)    3 REVIEW code -> cloud
   4 PLAN tests  -> cloud        5 WRITE tests -> local (Qwen3)    6 REVIEW tests-> cloud
   7 RUN tests   -> local
```

Cloud never writes implementation code or tests with Edit/Write; local's output is applied via
Bash with a uniqueness assert (`assert s.count(old) == 1`). That assert is load-bearing and has
already refused three bad anchors in this widget's design work alone — most recently blocking
a mutation test whose anchor matched twice, which meant the check it was validating was
*unverified* until the anchor was made unique.

Local's output ceiling is **~140-150 lines per completion regardless of prompt size**, so each
slice is scoped to <=110 expected output lines. Dispatch flags are all load-bearing:
`--identity scratch --limit 1 --no-sources`, and the prompt says **"Output"**, never "Reply",
because `reply` is a registered gmail-arm trigger.

A mistake-log entry goes to `kage remember --project kage-corrections` after every cloud
correction of local's output, bidirectionally. That log is the deliverable; the code is the
byproduct.

### 7.2 Slices

**Slice 0 — resolve §2.1. Gated on Chirag running the shape probe.** Nothing else starts
until the response shape is known. If `limits[]` is the only shape, this slice also fixes
`get_claude_quota()` and `cockpit.html:1370`, which is a live-bug fix with its own blast
radius and deserves its own review.

```
   S1a backend: PURE functions, no I/O -- _seat() + _normalize_quota() + _same_seat()
       -- reads limits[] first, falls back to flat keys, FAILS LOUD if neither
          yields a weekly (§2.1). Detects one-seat-read-twice (§2.2).
       -- mechanical: cloud-inline review is enough. No credentials touched.
       -- SHIPPED 2026-10-02, 8 tests. TWO KNOWN DEFECTS OPEN -- see S1a-fix.
   S1a-fix  the two defects the second cold review found
            -- SHIPPED 2026-10-02, 8 tests, 7 mutations (5 caught at once, 2
               surfaced genuine test gaps that were then closed). Also fixed
               two things the review had not found: `source` could not tell a
               limits-filled slot from a flat-filled one (new value "mixed"),
               and `_same_seat`'s final comparison raised on a slot missing a
               key, against its own never-raises contract.
   S1cred   credential hardening -- SHIPPED 2026-10-02, 5 tests (unplanned,
            found while reading the path S1b will use)
   F1  SECURITY, SHIPPED 2026-10-03, 3 tests in a new tests/test_http_redirect.py
       -- src/kage/http.py: urllib's default opener replays Authorization across a
          CROSS-HOST redirect. Reproduced with two loopback servers. Affected all
          three credentialed callers (claude, gemini, openrouter), polling
          unattended every 180s. New _NoCredentialRedirect drops Authorization,
          Proxy-Authorization and Cookie on any change of scheme, host or port;
          same-origin redirects keep them. Found by a subagent cold review of the
          S1b credential path -- it predates this cycle entirely.
   S1b-1  _claude_slot -- SHIPPED 2026-10-02, 3 tests. See the s1b plan 3.1.
          NOTE: a later review found it fail-OPEN (a non-str argument returns the
          DEFAULT account's slot) and its normalisation wrong against the vendor.
          Both OPEN -- see "what the second S1b review found" below.
   S1b backend: the two-seat fetcher -- two config dirs, PER-SEAT cache key (D3),
       seat field in the audit record
       -- SECURITY-CRITICAL: touches credentials and a network egress path.
          Gets a subagent cold review against the real repo, not only cloud-inline.
   S2  backend: honest seams -- 401, null resets_at, unknown seat, partial failure
   S3  frontend: the bar form, round P + D1's answer
   S4  mount + registry row + in-code manifest (§7.3)
   S5  round H: ring pace placement  (DESIGN, not code -- cloud authors it)
   S6  frontend: the ring form
```

S1 and S2 are shared by both forms, which is the §3.7 reasoning: one backend, two frontends.

#### What the second S1b review found — 4 OPEN, decisions already taken

Two independent subagent cold reviews, 2026-10-02/03. Everything below was re-verified by my
own execution before being written here. **All four are now fixed — F1, then OPEN-1 + OPEN-2,
then OPEN-3 + OPEN-4, all on 2026-10-03.**

```
OPEN-1  _claude_slot is fail-OPEN, and its ponytail comment says the opposite.
        A non-str argument -- a pathlib.Path is the obvious one -- hits .startswith,
        raises, is swallowed by the bare `except Exception`, and returns
        "Claude Code-credentials": the DEFAULT ACCOUNT'S REAL SLOT, not nothing.
        A wrong suffix finds nothing and is safe; the unsuffixed name finds a
        different account. Same reachable via os.path.abspath when the cwd has been
        removed (getcwd raises).
          Measured: _claude_slot(Path('/Users/mokashi/.claude-pro'))
                      -> 'Claude Code-credentials'   == _claude_slot(None)
        DECIDED: the error path must never return a name that can match a real item.
        test_unconfigured_or_invalid_input_returns_bare_name currently PINS the bug
        and has to change with it.
        FIXED 2026-10-03. A non-str now returns "Claude Code-credentials-invalid".
        That name can never collide with a real derivation (a real suffix is 8
        lowercase hex characters, and "invalid" is not hex) and matches no real
        keychain item, so the failure is a false "not logged in" rather than
        another seat's credential.

OPEN-2  The normalisation is wrong against the vendor. DECIDED: go vendor-exact and
        reject "~" loudly. See "the vendor algorithm" below.
        FIXED 2026-10-03. expanduser/abspath are gone; the hash is over
        unicodedata.normalize("NFC", raw) and nothing else, and a config_dir
        containing "~" returns the same non-matching sentinel. Confirmed against the
        vendor independently: the fix reproduces 314d7697 for
        /Users/mokashi/./.claude-pro, the value read out of the binary, which was
        never given to the model that wrote the code. The three absolute literals in
        test_known_real_item_names are unchanged by the fix and still pass.
        The LOUD half of this decision is not here -- a sentinel fails closed but says
        nothing. It lands with D11's claude_seats validation in S1b, which is the only
        place a human sees a reason. Do not consider "reject ~ loudly" done until then.

OPEN-3  _redact fails on exactly the exception it exists for. http.client formats the
        bad header with %r, which escapes a newline to the two characters backslash-n.
        The ONLY thing that makes a header invalid is a newline IN THE VALUE, so the
        literal str.replace never matches and the credential is written to
        audit.jsonl and returned to the caller.
          Measured: secret 'NOT-JSON\naccessToken=sk-ant-oat01-FAKE\n...'
                    -> survives redaction intact
        Why the shipped test misses it: tests/test_webapi.py's credential test
        hand-writes the exception string with a newline-FREE secret, a case that
        cannot occur. The fix and its test both need rewriting against a REAL
        http.client failure, not a prose-written specimen.
        FIXED 2026-10-03, in two layers.
        Root cause: a new _usable_token rejects any value carrying a control
        character, so the claude token can no longer reach http.client's
        rejection path at all. That is the real fix -- the credential never gets
        near an exception message.
        Defence in depth: _redact now also strips the unicode_escape rendering
        and each line of a multi-line secret, longest form first.
        The test is built by provoking a REAL ValueError from http.client with a
        fabricated multi-line token, under a monkeypatched socket.create_connection
        that raises if anything tries to connect. It asserts the secret IS in the
        captured message before redacting, so it cannot pass vacuously.
        NOT fixed, and bounded on purpose: the escaped-form pass matches the
        latin-1 rendering http.client itself produces. A utf-8 rendering of a
        non-ASCII secret is NOT matched. Measured, not assumed. Real tokens are
        ASCII, and the ponytail comment names the ceiling.
        FIXED TOO, after the mandatory security review raised it: gemini and
        openrouter now route their credentials through _usable_token as well,
        so all three paths carry the root-cause guard, not just the redaction.

OPEN-4  _claude_oauth_token's `except (json.JSONDecodeError, TypeError): return raw`
        sends a whole garbled keychain blob -- refreshToken and third-party mcpOAuth
        tokens included -- as a bearer. Kept deliberately (a bare token is a
        legitimate stored shape), but it COMPOSES with OPEN-3: the blob is multi-line,
        which triggers the exception, which writes the blob to disk unredacted.
        Not yet decided whether to drop the fallback or constrain it.
        DECIDED AND FIXED 2026-10-03: constrain it, do not drop it. A bare
        single-line token is a legitimate stored shape and dropping the fallback
        would break it, so all four token-returning paths now go through
        _usable_token. A garbled multi-line blob returns None and produces an
        honest seam; a bare token still works. Both shapes are tested.
```

**The vendor algorithm, recovered from the shipped binary** — this is rank-1 evidence and
beats the "matched three item names on this machine" provenance the ponytail comment claims.
`/opt/homebrew/lib/node_modules/@anthropic-ai/claude-code/bin/claude.exe`, v2.1.280, read with
`dd`/`strings` (no keychain touched, no token read):

```js
var we = Yo(() => (s() ?? a(g(), ".claude")).normalize("NFC"), s);   // s() = CLAUDE_CONFIG_DIR
function RD(n = "") {
  let e = process.env.CLAUDE_SECURESTORAGE_CONFIG_DIR,
      t = e !== void 0 ? !e : !process.env.CLAUDE_CONFIG_DIR,
      r = e !== void 0 ? e.normalize("NFC") : we(),
      c = t ? "" : `-${a("sha256").update(r).digest("hex").substring(0, 8)}`;
  return `Claude Code${nn().OAUTH_FILE_SUFFIX}${n}${c}`;
}
```

So the hash is over the **raw env value, NFC-normalised, and nothing else** — no `expanduser`,
no `abspath`, no trailing-slash or `./` collapsing. kage's three literals matched only because
they were already absolute. Real divergences:

```
   ~/.claude-pro                  kage d1cbf149   vendor 46d01ad7
   /Users/mokashi/./.claude-pro   kage d1cbf149   vendor 314d7697
   /Users/mokashi/.claude-pro/    kage d1cbf149   vendor f3e85e33
   NFD-spelled path               kage a41f759c   vendor 1f34fe06
```

All fail closed (wrong suffix finds nothing), so the cost is a false "not logged in", not a
wrong token. Two further vendor inputs kage does not model, both inert by default today:
`OAUTH_FILE_SUFFIX` is inserted *before* `-credentials`, and `CLAUDE_SECURESTORAGE_CONFIG_DIR`
overrides `CLAUDE_CONFIG_DIR` entirely. The vendor also passes `-a $USER`; kage omits `-a`.

**Consequence for the fix, already decided with Chirag:** hash the raw value NFC-normalised,
and have `claude_seats` validation **reject a config_dir containing `~` with a clear reason**
rather than expanding it — turning a silent "not logged in" into an actionable error.
`test_equivalent_paths_produce_same_name` asserts the inverse invariant and must be re-pointed:
two spellings must give two names.

#### The OPEN-3/OPEN-4 security review — 3 findings, all acted on

Mandatory subagent cold review of the credential change, 2026-10-03. It executed every attack
rather than reading, installed a network guard that self-tested before each probe, and proved
the new tests genuinely fail pre-fix by reverting a COPY of `src/` rather than the repo. Clean
on: ten credential shapes against real `putheader` exceptions, `_redact` raising or going
quadratic (0.30s on a 20k-line secret over 200KB), `_usable_token` bypass (it enumerated the
seven `return` statements itself rather than trusting my list), and any pre-redaction leak to
disk or response across seven end-to-end scenarios.

```
F1  MEDIUM, reachable. http.client's real validator is b'\n(?![ \t])|\r(?![ \t\n])'.
    A FOLDED newline -- newline followed by space or tab -- is ACCEPTED, and so is a
    NUL. Re-measured independently here; both confirmed reaching the outbound
    request buffer. _usable_token happens to block them by being stricter, but
    gemini and openrouter had no such guard, so a corrupted creds file or env var
    injected a header with no diagnostic anywhere.
    FIXED: both paths now validate. ALSO FIXED: the ponytail comment on
    _usable_token claimed "a newline is the only thing http.client rejects",
    which is measurably false in both directions -- the THIRD confidently-wrong
    fail-safety comment this repo has produced, after arm_reaches_network's
    "fail-closed" and orbit's "never crash the cockpit".

F2  LOW/MEDIUM, reachable. The length floor applied only to the per-line forms, so
    a short value redacted ordinary words out of the message:
      secret "or" -> "urlopen err<redacted> nodename n<redacted> servname..."
    Reachable by ordinary misconfiguration, and it lands in audit.jsonl. This is
    the cycle's own goal inverted: the diagnostic becomes unreadable.
    FIXED: the floor now applies to every form.

F3  LOW. The per-line pass is dead for all three real credentials, which are
    single-line; the only multi-line shape is the keychain blob _usable_token now
    rejects. Kept rather than deleted -- it is defence for a caller that does not
    validate -- and it stays mutation-covered.

F4-F7  Informational, pre-existing, recorded not fixed: truncated renderings are
    inherently unmatchable (no producer found); _gemini_oauth_token's docstring
    says "never raises" but a non-numeric expiry_date raises TypeError OUTSIDE
    get_gemini_quota's try, escaping to serve.py (no credential in the traceback);
    get_openrouter_usage writes no audit record where claude and gemini do.
```

**One correction the review did not catch, found by the full suite afterwards.** The F2 fix
was first written as a length floor inside `_usable_token` as well, which broke three existing
openrouter tests using a one-character fake key. That floor was over-reach: `_usable_token`
answers *can this be sent as a header*, and a short key can. Folding a plausibility check into
a safety check also produced a wrong reason string for a legitimate input. Reverted there,
kept in `_redact` where F2 actually lives. **The FULL-SUITE VERIFICATION RULE caught this, not
the review and not the targeted run** -- the three broken tests were nowhere near the change.

**Also disclosed, for the record:** the security-review subagent made one unintended request to
api.anthropic.com with a fabricated multi-line token (two spaces after each newline made it a
legal obs-fold header rather than the local `ValueError` it expected). HTTP 401, no real
credential, no keychain read; it installed an offline guard immediately after. It is also an
accidental live demonstration of F1.

#### S1a's two open defects — found by cold review AFTER S1a was reported complete

Both verified by execution, both still in the shipped code. **S1a is not done.** It was
reported complete, and a mutation test passing proved only that a test *can* fail, not that
the right case was chosen.

```
D-A  The flat fallback OVERWRITES a limits-derived session.
     With limits[] carrying only a session and seven_day: null -- which is close to
     the live shape in §2.1 -- the stale flat value wins over the limits truth.
     Step 3's "only take a slot from shape B if that slot is still empty" is the rule
     the code does not actually honour for the session slot.
     Why the tests missed it: every normalize test supplied a weekly INSIDE limits[],
     so the fallback branch never ran at all.

D-B  _same_seat() calls two genuinely different seats a duplicate.
     uni and pro, both idle at 0% with null resets, returns True -- it compares
     percentages and ignores the "seat" field entirely. Two idle seats is not a rare
     state; it is the state every morning before either seat is used.
```

Fix direction, from the same review: de-duplicate on the **derived slot name** first (two
config dirs hashing to one slot is a real duplicate and is knowable without any payload), and
only then on payload identity — using `organizationUuid` from the keychain blob as a
deterministic signal rather than percentages. That reads a credential blob field, so it is
**security-critical**, not mechanical, and inherits S1b's subagent review.

#### S1cred — two live credential bugs, found and closed 2026-10-02

Unplanned slice. Found while reading the exact code path S1b extends, both proved by
execution, and they **chain**:

```
1  _claude_oauth_token()'s trailing `or raw` shipped the WHOLE keychain blob as a
   Bearer token whenever the stored JSON parsed but carried none of the three known
   field names -- one upstream field rename away. That blob holds refreshToken and
   unrelated third-party mcpOAuth tokens.
2  str(exc) from a failed header build wrote the Bearer value VERBATIM into
   audit.jsonl, which has no redaction of its own. 3 sites: claude, gemini,
   openrouter.
```

Fixed with a `_redact(text, secret)` helper at the three sites and a rewritten token tail
that returns `None` rather than the blob. A bare non-JSON token still works (the store
legitimately holds one), and the diagnostic survives redaction:
`Invalid header value b'Bearer <redacted>\nX-Evil: 1'`. 5 tests, mutation-tested four ways.
This closes nothing in §4 and adds nothing to the widget — it is the cost of S1b's path
being read carefully before being extended.

### 7.3 The version has to live in the code

```javascript
quota:{ id:"w3", v:1, title:"QUOTA", width:232, reaches_network:true, ... }
```

And a `w3` row in `docs/widget-registry.md`, which `release-ritual` artifact 6b cross-checks.
That check greps for `widget_id:` / `version:` — **not this repo's field names** — and reaches
the right answer only via its second grep against the registry table. Noted so the mismatch is
not mistaken for a passing check.

### 7.4 Definition of done

```
[x] §2.1 resolved: both shapes coexist, per the live 2026-08-29 capture at
    docs/backlog.md:1661, plus the 2026-10-02 localhost read of the uni seat
[x] S1a D-A fixed: a limits-derived session survives the flat fallback
[x] S1a D-B fixed: two idle seats are not reported as one
[x] F1 fixed: Authorization is not replayed across a cross-origin redirect
[x] OPEN-1: _claude_slot's error path cannot return the default account's slot
    -- fixed 2026-10-03, 4 mutations caught
[~] OPEN-2: slot derivation is vendor-exact (raw NFC); config rejects "~" loudly
    -- derivation fixed 2026-10-03; the loud rejection is D11, still open
[x] OPEN-3: _redact survives the real http.client exception, tested against a REAL
    failure rather than a hand-written string -- fixed 2026-10-03, 5 mutations caught
[x] OPEN-4: decide whether _claude_oauth_token's non-JSON fallback stays
    -- decided 2026-10-03: KEPT, constrained by _usable_token
[x] gemini and openrouter credentials go through _usable_token too -- fixed 2026-10-03
    after the security review measured the gap as reachable header injection
[ ] severity / is_active reconciled against §3.6's invented pace bands
[ ] N2 renders the pace multiple (D1 = d), and reads well at 19px when pace is floored
[ ] both seats render from ONE real response, labels derived from limits[].kind
[ ] a 401 shows an honest seam and mints nothing -- tested, not asserted
[ ] null resets_at renders an honest unknown
[ ] unknown seat renders "unknown", never a real seat name
[ ] all 22 round-P settled checks still pass against the built widget
[ ] no row exceeds 202px -- the REAL content box (§2.4) -- measured in the rendered DOM,
    not by arithmetic. P3 fits at 198px; the mockup's own 204.5 assertion must be
    tightened to 202 (it is currently unfirable).
[ ] every identity tone >= 3.05:1 on the hottest band, computed in a test
[ ] registry row + in-code manifest agree (§7.3)
[ ] README + CLAUDE.md test counts recomputed, never typed from memory
[ ] mistake log written for every cloud correction, both directions
[ ] one consolidated subagent cold review of the whole feature before the PR
```

---

## 8. Next steps, in order

~~1. **Chirag runs the §2.1 shape probe.**~~ **Done** — settled from the existing backlog
   capture plus one localhost read. No probe was needed.

~~2. **Fix S1a's two defects.**~~ **Done** — plus 7 more a second review found (S1a-fix,
   S1a-fix-2). ~~3. **Revise the S1b plan.**~~ **Done** — F-3 settled, §6 Q1/Q2/Q3 answered.
   ~~4. **F1, the cross-origin Authorization replay.**~~ **Done, shipped 2026-10-03.**

**Resume here:**

~~1. **OPEN-1 + OPEN-2 together.**~~ **Done, 2026-10-03.** Both test changes landed as
   predicted: `test_unconfigured_or_invalid_input_returns_bare_name` was pinning the bug and
   was replaced, and `test_equivalent_paths_produce_same_name` asserted the inverse of the
   vendor's behaviour and is now `test_two_spellings_of_one_directory_give_two_names`. Four
   tests for two, all four mutations caught. **D11 inherits the unfinished half** — the
   sentinel fails closed silently, and nothing yet tells a human why a seat went missing.

~~2. **OPEN-3 + OPEN-4.**~~ **Done, 2026-10-03.** The leak was reproduced offline against a
   real `http.client` rejection before anything was changed, which is the step the previous
   attempt skipped — that fix was written from prose and did not work. Fixed in two layers
   (reject the token up front; harden `_redact` behind it), 5 mutations all caught. One
   mutation initially SURVIVED and that was the useful part: dropping the escaped-form pass
   changed nothing, because the per-line pass already covered every multi-line case. The
   branch is real but only for a *single-line* non-ASCII secret, so it earned a test rather
   than deletion. **Found on the way: gemini and openrouter never validate their credentials**
   — carried below, not fixed here.
3. **S1b — piece 1 of 3 DONE 2026-10-06 (`b7df74a`).** `_claude_token_from_slot(slot)` carries
   the old body with the item name parameterised; `_claude_oauth_token()` keeps its zero-arg
   signature exactly, `_claude_oauth_token_for(dir)` is the new entry point. Separate function,
   not a parameter — a default value protects none of the 7 patching tests, because the
   monkeypatched replacement is what gets called. 3 mutations caught, including the one where
   the new reader falls back to the default slot and returns the WRONG SEAT'S credential.
   No keychain was read: every test patches `subprocess.check_output`.

   **RESUME HERE — the two remaining pieces, in this order:**
   - **3a. `claude_seats` config + validation (D11).** This is also the unfinished half of
     OPEN-2: `_claude_slot` fails closed for a `~` path but says nothing, so a misconfigured
     seat goes silently missing. Validation is where a human finally sees a reason. Default
     `[{"config_dir": null}]` so a fresh install is unchanged (§6 Q1). A non-list, a non-dict
     entry, a non-string config_dir and a `~` path each fail closed WITH a reason.
   - **3b. `get_claude_quota_seats()`** per §3.3, with ONE cache key for the whole result
     (§6 Q2 supersedes D3 — a per-seat dict has no `available`, so `_cached` would silently
     give every success the 30s error TTL), a per-seat `seat` field in the audit record, and
     `duplicate: true` when both seats resolve to one account.
   - **Watch D8 when 3b lands:** the default seat becomes reachable through BOTH
     `get_claude_quota()` and `get_claude_quota_seats()`, so the cockpit must call exactly one
     of them or it fetches the same seat twice per poll.
4. **Answer D4**, now load-bearing because D1 locked to (d) — it owns the headline whenever a
   window is young.
4. Build bar: S1b -> S2 -> S3 -> S4, seven steps each.
5. Round H (ring pace placement), then S5 -> S6.
6. Decide the mockup-commit question (§5.5).

Carried from the cold reviews — status as of 2026-10-06:

| item | state |
|---|---|
| D7 — `Authorization` replayed across a cross-host redirect | **DONE**, `af20fda` |
| D12 — name the exact path-normalisation call | **DONE** — premise falsified; the hash is over the raw NFC value, so there is no normalisation call and symlinks are moot |
| D13 — do not modify `get_claude_quota` | **SATISFIED**, `b7df74a` — separate function, all 7 patching tests untouched |
| D8 — the default seat gets fetched twice once S1b lands | **OPEN**, becomes live with 3b |
| D11 — `claude_seats` validation | **OPEN**, is step 3a |

#### Credential guards — the whole map, and the two sites still open

The header-literal grep that produced "three of eight" could not see a site that hands a
credential to a library as a *parameter*. Real count is **eleven**; nine are guarded.

```
GUARDED  webapi.py x3 (claude keychain, gemini file, openrouter env)   S1cred + 60007ce
GUARDED  cloud.py  x3 via CloudClient.complete                         1ded631
GUARDED  scout/librarian/monitor _litellm_target x3                    385f5bc
GUARDED  scout.py:173 GitHub token (degrades to unauthenticated)       385f5bc
OPEN     arms.py:69 SSE arm Authorization -- marked DORMANT in-file,
         inert until a refresh_token exists. Not fixed; if that arm is
         ever revived, it needs _usable_token before the header is built.
OPEN     _usable_token admits a NON-LATIN-1 token, which http.client then
         refuses with UnicodeEncodeError -- not in complete()'s except
         clause, so it still reaches serve.py as an uncaught 502. No
         credential in that message (only the codepoint and offset), so
         this is a crash-path defect, not disclosure. The docstring was
         corrected to stop claiming otherwise (e427b7a); the check itself
         is not added.
OPEN     the claude path's reason string for a rejected blob is still
         "no Claude Code OAuth token (run: claude login)" -- wrong cause,
         wrong remedy. gemini and openrouter got real reasons in 60007ce;
         claude did not, because _claude_oauth_token returns str | None
         with no room for one. Structural, not a one-liner.
```

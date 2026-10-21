# Cycle 79 — W1v1: the todo list widget, design closed

*Status: PITCH, not started. Drafted 2026-09-27. Zero cold reviews — this doc has not been
reviewed by an independent context. No backend exists. Every render referenced below is a
static/interactive HTML mockup in `docs/mockups/`, not shipped code.*

*Every number in this doc was measured on 2026-09-27 against the real files it describes —
`src/kage/static/cockpit.html`'s actual CSS, and the mockup's own DOM via a headless
Chromium (Playwright) — not recalled from earlier in the design session. Two numbers
changed between an earlier draft state and this one after being re-measured; both
corrections are noted inline where they occur, not silently folded in.*

---

## 1. What this is

kage's first widget — a per-identity todo list, colour-coded, with a rolling 7-day
lookahead calendar. First registry entry: [docs/widget-registry.md](widget-registry.md).
This doc closes the **design** phase across one long session of iterative mockups; it does
not open the build phase. See §5 for exactly what still blocks that.

## 2. Requirements this was designed against

Traced back to what was actually asked for, in the order they came up:

1. Today's list visible at a glance.
2. Awareness of items **3–4 days out**, not just today — this is the requirement that
   later *forced* a real design correction (§4.6): a fixed Sun–Sat calendar strip only
   satisfies this on Sunday/Monday, and fails it by Thursday.
3. **Colour = identity.** Four identities (personal / school / family / burner) plus an
   unassigned/default state, each with its own hue, used consistently everywhere.
4. A checklist that **never auto-closes** — items from a previous day stay visible until a
   new day is explicitly acknowledged.
5. Carry-over from previous days must be surfaced, not silently dropped.
6. Dates should be visible and helpful.
7. **Short, clean, minimalistic** — the whole point of a widget is fitting real information
   into a small area (stated explicitly as the general UI vision for all future kage
   widgets, not just this one — see `project_ui_vision_density` in memory).
8. Alternates for every visual decision, not single renders — this rule was itself derived
   *from* this session and is now `.claude/skills/render-alternates/SKILL.md`.

## 3. Locked decisions

### 3.1 Palette

```css
--id-personal: #4c79bc;   /* dusty azure, matte */
--id-school:   #97cdbb;   /* sage */
--id-family:   #b6917d;   /* tan */
--id-burner:   #d1554f;   /* brick */
--id-none:     #828890;   /* grey — deliberately distant from every real identity colour */
```

`--id-none` matters beyond aesthetics: `cockpit.html`'s registered `@property --accent` had
`initial-value: #8d94b0`, byte-identical to personal's own accent (`#8d94b0` — distance
0.0), meaning an unresolved or popped-out widget silently rendered as *personal*. Grey
closes that — found only because the palette was reviewed as a set with a "what should the
default be" alternate on the board, not a single swatch (this is the second of the four
proof-points in `feedback_never_show_one_render`).

**Contrast, measured against the real cockpit surfaces** (WCAG relative luminance):

| identity | vs `--bg` #0b0c0f | vs `--panel` #101219 |
|---|---|---|
| personal | 4.44 | 4.25 |
| school | 10.96 | 10.48 |
| family | 6.83 | 6.53 |
| burner | 4.77 | 4.56 |
| none | 5.47 | 5.23 |

All five clear WCAG 1.4.11's 3:1 non-text-contrast floor with room to spare; these are used
as ring fills, not body text, so 4.5:1 is not the bar, but every colour clears it anyway.

**CVD separation, measured, not assumed** (Viénot 1999 deuteranopia/protanopia simulation,
Lab ΔE distance) — and this is where the design session's second real correction lives.
The five colours above were assembled from candidates picked at *different* points in the
session (blue chosen after sage, tan, and brick were already locked) and were never
verified together as one set. Running that check on 2026-09-27 found every pairwise
distance healthy **except one**, and it wasn't just a weak pair in the abstract — it was a
structural adjacency. The segmented ring's fixed clockwise order was `school → personal →
family → burner → none`; that puts *school* and *none* touching at the seam where the ring
wraps back to 12 o'clock, and that exact pair measured the weakest in the whole palette
(ΔE ≈ 17 under both deuteranopia and protanopia, next-lowest pair was ≈27–31).

**Fix, verified, zero colour changes:** reorder to `personal → family → school → burner →
none`. Every adjacent pair now clears ΔE ≈ 28:

```
personal-family   34.74 / 28.16 (deut/prot)
family-school     34.74 / 28.16
school-burner     65.44 / 54.51
burner-none       60.77 / 53.38
none-personal     43.67 / 41.11
```

Confirmed live in the mockup (`docs/mockups/w1-week-strip.html`) via a headless-browser
read of the ring's actual computed `conic-gradient` — the first stop is `rgb(76,121,188)`
(`#4c79bc`, personal), matching the new order, not asserted from the source.

### 3.2 Layout — the week strip

Six layout variants were rendered (`G1`–`G6`) against the **real** cell budget, itself a
correction worth keeping: an earlier pass had quoted 232px/33.7px cell, which was actually
the *right* cockpit rail measured at the *left* rail's constrained width. Recomputed
directly from `src/kage/static/cockpit.html`:

| placement | rail | widget inner (`.widget` padding subtracted) | cell @ 2px gap |
|---|---|---|---|
| left rail | 256px | 204px | **27.43px** |
| right rail | 300px | 248px | 33.71px |
| narrow ≤1120px | 220px | — right rail is `display:none` here | n/a |

The narrow-viewport fact is an argument for the left rail independent of density: below
1120px the right rail doesn't shrink, it *disappears*, so a right-rail-only widget vanishes
entirely at that breakpoint.

**Locked: G1 — shared day-name band.** One `SUN MON TUE …` row across the whole strip
(not stacked inside every cell), date inside the ring, count communicated by the ring's
own segmented fill rather than a separate digit. Rejected alternates and why: G2
(single-letter days) is ambiguous (`S`/`S`, `T`/`T`); G4/G5 (day name inside the ring)
clip below ~7px type; G3 (day name only on today) was a genuine contender but loses
weekday-at-a-glance for the other six days.

### 3.3 Sizing — locked at "H2"

Day letters 8→9.5px, ring number 10→12px, ring diameter 23→**24px** (not 25px — see the
halo correction below). All measured, not eyeballed, via `getBoundingClientRect()` in a
real Chromium instance.

**A geometry bug was found and fixed during this pass, and it's worth recording precisely
because it wasn't where it first appeared to be.** At 25px ring diameter, *today's halo*
(the ring's outline, `inset:-3px` on every side) was measured overlapping the neighbouring
cell's ring by ~1px. The rings themselves never touched anywhere — the halo did. Two
independent fixes were needed, not one: the ring was trimmed 25→24px, and the halo's own
inset was tightened `-3px → -1.5px`. A **second**, unrelated layout bug surfaced while
verifying this: the "Rolling window" demo section's `.stage` container had no explicit
width set, and because `<section>` is a flex column with `align-self:flex-start`, it was
silently shrink-wrapping to 180px instead of the intended 204px rail width — meaning that
section's geometry had never actually been tested at the real target width until this was
caught and fixed. Final, re-verified state: all four rendering contexts (`H2` card, `H4`
card, the rolling-window demo, and the full assembled widget) now render at an identical
width, with a consistent 5.14px ring-to-ring gap and 3.64px halo clearance everywhere.

### 3.4 Zones and the acknowledgement flow

Three zones are actually built and interactive in the current mockup — **not four**. This
is stated plainly because an earlier design conversation referenced a fourth ("Other" /
undated-items) zone that was never given its own visual treatment; see §5.3.

1. **Pending from before** — carried-over items from a prior day, each showing its age
   (`−3d`, `−1d`). Never auto-clears.
2. **Today** — the active checklist. Click-to-check, strikethrough on done.
3. **Coming up** — future items with a countdown (`2d`, `4d`, `6d`), never a colour-coded
   urgency signal — urgency is always the number, never hue, so hue stays reserved for
   identity with no second meaning competing for it.

**ACK** folds Pending-from-before into Today, keeping each item's carried-over age intact.
This is interactive in the mockup and wired to the ring (§3.5), not just a class swap.

Read-only identities (family, burner are `ro: true` in the identity registry — kage cannot
write to them) render as a **hollow dot with no checkbox**, never a checkbox a click could
silently fail to persist against. Verified present in every zone via an automated
regression check, re-run after every subsequent edit to this file's mockup.

### 3.5 Ring semantics — locked: remaining, not total, and live

**Decision:** the ring counts remaining (undone) items, not all items regardless of
completion state. This was not just decided in prose — it's wired. Checking off Today's
last remaining item live-updates the ring to its empty state (`background: none`,
`.empty` class applied); acknowledging Pending-from-before live-adds those items' colours
into the ring. Both confirmed via a scripted click in a real browser, not assumed from the
initial (coincidentally-correct) hardcoded demo data.

**Scope of what's wired:** only *today's* own ring responds to Today-zone interactions.
Coming-up's due-badges are **not** wired to any ring — extending that would mean guessing
which future day's ring a "due in 4d" item should affect, a connection the design never
specified, so it was deliberately left unbuilt rather than invented.

### 3.6 Calendar — rolling window, not fixed week

**Locked, and it's a correctness fix, not a preference:** the strip is a rolling 7-day
window anchored on today (today always leftmost), not a fixed Sunday-start calendar week.
A fixed week satisfies requirement #2 (3–4 days lookahead) only on Sunday/Monday; by
Thursday it shows 2 days of lookahead, not 3–4. The rolling window satisfies it every day.

Built on native `Date` arithmetic, not a hand-rolled index cycle — verified by sweeping
**2,964** real anchor-date/offset combinations (two separate anchor years, including a
leap year and both directions across two DST transitions), checking four invariants:
leftmost cell always flagged today, weekdays run sequentially with correct wraparound,
every cell is exactly one calendar day after the previous, and the month header matches
the window's real distinct months. **One bug was found in the verification itself, not the
render:** the first "one day apart" check compared a fixed 86,400,000ms delta, which is
wrong across a DST fall-back (a real 25-hour night). The actual render was already correct
throughout (confirmed: Oct 28 → Nov 3, 2025 rendered as seven perfectly sequential days
across a real US fall-back transition) — only the check's own arithmetic was fixed, by
comparing calendar-day adjacency instead of a millisecond delta.

**Month header** collapses to a single word when the 7-day window shares one month, and
reads as a range (`Sep – Oct`) only when it genuinely crosses a boundary — computed
generically from the window's own distinct months, not a hardcoded string.

## 4. Cross-reference — where each decision lives

All of the following are real, on-disk artifacts, not descriptions:

- `docs/mockups/w1-week-strip.html` — the file every locked decision in §3 lives in; the
  four rendering contexts described in §3.3 are all in this one file.
- `docs/mockups/w1-todo-layouts.html`, `w1-todo-refined.html` — the earliest layout sweeps
  (18, then 5 requirement-driven variants) that led to the four-zone shape.
- `docs/mockups/identity-palettes.html`, `identity-palette-shortlist.html`,
  `personal-blues.html`, `matte-azure.html` — the palette candidate rounds that preceded
  the final five-colour lock.
- `docs/mockups/w1-final-layouts.html`, `w1-zones-and-strip.html`, `w1-assembled.html` —
  the zone-and-calendar assembly rounds, including the point where the calendar was
  dropped from an assembled render and had to be put back (the origin case for
  `feedback_never_show_one_render`'s regression-check rule).
- `docs/mockups/w1-calendar-forms.html`, `w1-calendar-multiident.html`, `w1-final-ring.html`,
  `w1-ring-dates.html` — the calendar-encoding sweep that produced the segmented-ring
  decision and its date treatment.
- `.claude/skills/render-alternates/SKILL.md` — the process rule this whole design pass
  produced as a side effect, now a standing skill.

## 5. What is explicitly NOT decided, NOT built

Stated plainly rather than silently absorbed into "design complete":

### 5.1 Where W1 actually mounts — undecided

Two live paths, neither chosen:

- **A real cockpit rail slot**, per the measured left-rail budget in §3.2 (204px inner,
  27.43px cell) — the smaller, faster-to-ship path, using panel machinery the cockpit
  already has.
- **The not-yet-built widget-hub / docking system** — `docs/backlog.md`'s
  "Idea 2026-09-22 — the cockpit as an ever-changing widget hub" entry, explicitly
  recorded there as *"nothing decided, nothing sized."* W1 is the first widget with a
  finished design that this idea would need to actually host; it does not resolve which
  mechanism (Dockview vs. Gridstack vs. a hand-rolled grid) that idea should use.

This pitch does not choose between them. See the matching backlog note added alongside
this doc, dated 2026-09-27.

### 5.2 Whether W1 needs a "drawer" — undecided, but not greenfield

The cockpit already has this pattern built twice — the Scout digest drawer (Cycle 45.3)
and the Queue drawer (`docs/backlog.md` line ~451) — so if W1's compact rail view needs an
expanded/full view (all days, not just the current 7-day window; full item text rather
than a synthetic count), the existing drawer mechanism is the smaller lift versus
inventing a new one. Whether W1 *needs* this at all is unresolved — the current mockup's
tap-a-day reveal already surfaces one day's items inline, which may be sufficient.

### 5.3 The fourth zone was discussed, never built

Earlier in the design conversation, undated items were described as belonging to an
"Other" zone, with the explicit rule that an undated item can never be pending-from-before
(no date means no "yesterday" to compare against). **That rule was confirmed as design
intent this session, but no "Other" zone exists anywhere in the mockup** — every demo item
across every round carries a real date. Where an undated item actually renders is
unverified.

### 5.4 The ack action means v1 is not purely read-only

This is the one item with real architectural weight, not polish. "Last acknowledged day"
is state that must persist somewhere between sessions — a small piece of write-side
storage, not just calendar reads. Every other locked decision in §3 is presentation over
data that could, in principle, come from a read-only source; this one can't. Whatever
build plan follows this pitch has to name where that state lives before writing code.

### 5.5 No backend of any kind

Every render in this pitch runs on synthetic, hand-authored data. No calendar arm
integration, no real todo storage, no connection to `webapi.py`. This is a frontend design
artifact end to end.

## 6. Next steps, in order

1. Cold review of this pitch, independent context, per the HARD RULE — not done yet.
2. Resolve §5.1 (mount location) — likely needs its own small decision doc, since it's
   gated on the widget-hub idea's own unresolved sizing question, not on anything in this
   pitch.
3. Resolve §5.4 (ack persistence) as part of the build plan, not deferred past it.
4. Design §5.3 (the Other zone) with at least one undated item in the mockup before this
   is called visually complete.
5. Only then: Dev Workflow's 7-step gate for actual implementation — this pitch is
   planning, authored by cloud per that gate's own rule; the code and tests that follow it
   are local's, reviewed by cloud, same as everywhere else in this repo.

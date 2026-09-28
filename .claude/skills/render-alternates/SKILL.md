---
name: render-alternates
description: Never show one render. Any time a visual artifact is produced or improved — a widget, a cockpit panel, a palette, a chart, a layout, a calendar form — ship a set of labelled alternates varying on one named axis, with a stated recommendation, so the decision is made by comparison instead of by default. Covers how many alternates, how to pick the axis, how to label them so a decision is recordable, the measure-before-you-offer rule, and the settled-element regression that iterating in isolation causes. Use whenever rendering, mocking up, restyling, or revising anything visual in this repo.
compatibility: Requires a browser to view the output and the Artifact tool to publish it. The mockup-file conventions (`docs/mockups/`) are kage-specific; the alternates method is general. No dependencies — mockups are hand-written HTML with no build step, matching `cockpit.html`.
---

# Render Alternates

**One render is a decision made silently.** A single mockup does not read as "here is
option A" — it reads as "this is what it looks like," and the axis it silently picked
(how a day cell encodes four identities, whether urgency is hue or number, where the date
sits) never becomes a question anyone gets to answer. The alternates are not politeness.
They are how the axis becomes visible at all.

This is CLAUDE.md's **"Options over suggestions"** applied to pixels, and it pairs with
**"Bold recommendation first"** — both, never either. A neutral menu abdicates; a lone
render forecloses. The shape that works is *a set, plus a pick, plus the one concern*.

**The rule fires on improvements too, not just first drafts.** "Make the ring bigger" is
still a visual decision with an unexplored axis — how much bigger, and what gets displaced.

---

## Why this exists — four real outcomes from Cycle 79's W1 design pass

Every one of these is a decision that would have gone the other way with a single render.

**1. The recommendation lost, and that was correct.** Offered six multi-identity calendar
forms (D1–D6) with D2 recommended and an explicit argument that segmented arcs are the
hardest encoding to compare across cells. Chirag chose **D4, the segmented ring**. With
one render that argument would never have been testable against his own eye — and the
research's own fix (a fixed clockwise segment order from 12 o'clock) made D4 work anyway.
**The recommendation is input to the decision, not the decision.**

**2. An alternate Chirag added found a real code bug.** Mid-palette-review he said *"I'm
thinking grey for something that is not assigned"* — an alternate not on the board. Chasing
it surfaced that `cockpit.html`'s registered `@property --accent` carries
`initial-value: #8d94b0`, **byte-identical to personal's accent (distance 0.0)** — so an
unresolved or popped-out widget silently renders as *personal*. That is Cycle 75's
"default to unknown, never a real value" rule, violated in colour, found only because the
palette was a comparison surface instead of a single swatch.

**3. Side-by-side made the status quo measurable.** Five palettes rendered together with
WCAG contrast and Viénot-1999 deuteranopia/protanopia simulation showed the **existing**
palette was the worst measured of the five — worst identity pair at **22.6** separation
against **58.0** for the best candidate. Nobody suspected it. One palette on screen cannot
produce that finding; it has no baseline to be worse than.

**4. A rejected recommendation was rejected on content, not taste.** Dominant-hue heat
blocks (C3/S5/S6) got the reply *"where you have recommended one bold color for a whole
day doesn't make any sense because we have multiple things or multiple identities."*
Correct, and load-bearing: stacked encodings share only **one** baseline, so only the
bottom category is comparable across cells. The fix — fixed position per category, which
is what matrix, waffle and grouped forms all give — is a real information-visualization
constraint, and it arrived because there was a set to argue about.

---

## The method

```
Render alternates — <artifact>, round <n>
- [ ] 1 AXIS       name the ONE thing that varies; everything else held constant
- [ ] 2 MEASURE    compute the space/contrast budget BEFORE drawing options
- [ ] 3 COUNT      4-6 on a known axis · 8+ only for a first broad sweep
- [ ] 4 LABEL      stable id + a name ("D4 segmented ring"), never a bare number
- [ ] 5 CONTEXT    each variant renders inside the full artifact, not in isolation
- [ ] 6 REGRESS    diff against the settled-element list before publishing
- [ ] 7 RECOMMEND  one pick, the argument, and the one concern — stated once
- [ ] 8 PUBLISH    docs/mockups/<slug>.html on disk, then as an Artifact
```

### 1 — AXIS: one variable, everything else frozen

The first W1 pass rendered **18 layout variants** that varied on everything at once —
zones, density, checkbox style, date placement, colour role. The feedback it produced was
mushy, because no variant isolated a question. A later pass rendered **7 calendar forms**
that varied on exactly one thing (how a day cell encodes counts across four identities)
and the reply was immediate and specific.

Name the axis in the page itself, as a subhead. If you cannot state it in one clause, you
are running a broad sweep (see COUNT) and should say so rather than pretend it is a
comparison.

### 2 — MEASURE before you offer

**An alternate that cannot physically fit is not an option, and saying so is worth more
than rendering it.** Compute the budget first, from the real container:

- W1's rail widget content width: **~232px** (left rail) / **~276px** (right)
- A week-strip day cell: **33.7px** — which is the number that settles most W1 questions
- At 33.7px: 10px dots at 1.5px gaps → **3 across** with a legible digit; 5px pips at 2px
  gaps → **5 max**; 9px waffle squares → 3 across → **9 items**
- Date treatment **E3** (`Sat 27` inline under the ring) was rejected by arithmetic, not
  taste: 6 characters at 8px does not fit 33.7px

Colour alternates get the same treatment — WCAG relative luminance contrast for legibility
and a CVD simulation (Viénot 1999) for identity separation, because **identity is encoded
as colour here, so two identities that collapse under deuteranopia is a correctness bug,
not an aesthetic one**. Measured, not eyeballed: muted personal-blues cap at ~53 separation
against ~87 for saturated, which is why `--accent #9aa1c4` being itself a muted slate-blue
constrains the whole family.

### 3 — COUNT: 4–6, or 8+ and say why

From this session's own results: **18 was too many to review carefully**; **3 is too few**
when the axis has never been explored; **5–7 was the sweet spot** every time feedback came
back sharp (7 calendar forms, 6 multi-identity forms, 6 layouts, 5 date treatments).

- **Known axis, narrowing a choice → 4–6.** Each one must be a genuinely different answer,
  not the same answer at three sizes.
- **First look at an unexplored axis → 8+, labelled as a sweep.** Expect the reply to be
  "I like this bit of 16 and that bit of 19," not a pick. That is the sweep working.
- **Two alternates is not a set.** It reads as a binary the artifact does not actually have.

### 4 — LABEL: id plus name, because that is how the decision gets recorded

Chirag's pick arrived as *"let's go with number four segmented ring."* The **number alone
would have been ambiguous** — it depends on scroll position and survives no reordering —
and the decision has to land in a pitch doc months later. Give every variant a stable
prefixed id **and** a short name: `D4 · segmented ring`, `E2 · date inside the ring`,
`F6 · segmented zones`. Prefix per round (`C` calendar forms, `D` multi-identity, `E` date
treatments) so ids never collide across rounds of the same artifact.

### 5 — CONTEXT: vary the part, render the whole

**Iterating on a part in isolation is how a settled element silently disappears.** Cycle 79
did exactly this: the week calendar was studied alone across six dot iterations (A1–A6),
and the next assembled widget shipped **without a calendar at all** — caught by Chirag
(*"Where's the calendar? You just remove the calendar."*), and confirmed by script:
`strip inside the assembled F1+ widget: False`. Worse, the tap-a-day-to-reveal interaction
had been missing even from the version that *did* have a strip.

So: each variant renders inside the full artifact wherever that is affordable. When an
isolated study is genuinely cheaper (comparing six dot treatments at 33.7px does not need
the whole widget around it), the isolated round is fine — but the **next** assembled render
is gated on step 6.

### 6 — REGRESS: diff against the settled-element list

Keep a running list of what is already decided for this artifact, and check the assembled
render against it by **script, not by looking**. W1's list at the end of the design pass:

```
four zones (pending-before · today · coming-up · other) · ack folds pending into today
keeping the −3d age · click-to-check · strikethrough for done · hollow dot + no checkbox
= read-only identity · urgency is the countdown number, never hue · calendar at the bottom
· three-letter day labels · segmented ring, large, halo on today · fixed clockwise segment
order school→personal→family→burner→unassigned from 12 o'clock · tap-a-day reveals (never
filters)
```

A `grep -c` for each settled element's marker in the file is enough, and it is the check
that would have caught the missing calendar before Chirag had to.

### 7 — RECOMMEND: the pick, the argument, the one concern

Lead with the recommendation and why (CLAUDE.md). State a real concern **once** — then
respect the override without re-arguing it. When the override lands, apply the research's
own mitigation rather than sulking: D4's hard-to-compare-arcs problem was answered by the
fixed clockwise order, which is what the literature prescribes for exactly that failure.

Cite what a claim rests on when it is not obvious — Okabe–Ito (Okabe & Ito 2008, the
"Wong palette", *Nature Methods*), Paul Tol's SRON bright/muted schemes, waffle charts
being countable and best at 2–4 categories. A recommendation with a source behind it
survives a month; "this one looks better" does not.

### 8 — PUBLISH: on disk first, then as an Artifact

```
docs/mockups/<artifact>-<axis>.html     e.g. w1-calendar-forms.html, personal-blues.html
```

Hand-written HTML, no build step, matching `cockpit.html`'s own constraint. Keep every
round — the 13 files from Cycle 79's pass are the argument record for every W1 decision,
and a superseded round is the evidence for *why* the surviving one won. Then publish as an
Artifact so it is viewable without a local server, and **carry the finalized tokens into
every later round** so a comparison is never against a stale palette:

```css
--id-personal:#4c79bc; --id-school:#97cdbb; --id-family:#b6917d;
--id-burner:#d1554f;   --id-none:#828890;
```

**Make the variants interactive where the decision depends on interaction.** Tap-a-day,
click-to-check and the `ack` fold cannot be judged from a still frame; a static render of
an interactive decision is a fourth silent choice.

---

## Surfacing a finding the alternates expose

Alternates routinely reveal a problem that is not about any variant — and that finding is
worth more than the pick. Say it plainly, separately from the options:

> Showing dates exposes a month-boundary problem the day-name-only version hid — a rolling
> week from Sat 27 Sep runs to Fri 3 Oct, so a bare `1` is ambiguous. E2 handles it via a
> `Sep – Oct` header; E5 sidesteps it by having no date at all, which is why E5 stays a
> genuinely reasonable answer rather than a strawman.

Note the last clause. **Keep the honest baseline in the set** — "the current thing,
unchanged" and "the simplest thing that has no problem to solve" both belong on the board.
Dropping them turns a comparison into a sales pitch, and finding #3 above only exists
because the status quo was *on* the board.

---

## When this does not apply

- **A bug with one correct answer.** A clipped column, an unreadable contrast ratio, a
  wrong colour token — fix it. There is no axis.
- **A choice already locked.** Re-offering a settled decision is churn. If new evidence
  reopens it, say *that* explicitly and reopen it by name.
- **Implementation of an already-chosen design.** Once `D4 + E2` is locked, the code has
  one target. Alternates belong in the design pass, not in the pitch's execution.

---

## Ceiling

`ponytail:` nothing enforces this — it is a discipline, like the mistake log, and it fails
the same way (silently, by producing one render that looks finished). The settled-element
regression in step 6 is the only part that is mechanizable today, and it is hand-run.
Upgrade path if that bites: a `scripts/probes/mockup_settled_check.py` reading a per-artifact
settled-elements list from the pitch doc's own frontmatter and grepping the newest mockup
for each marker, so a dropped calendar fails a check instead of needing to be noticed. Not
built — one observed failure (the W1 calendar) is not yet a pattern, and the list currently
lives in prose rather than anywhere parseable.

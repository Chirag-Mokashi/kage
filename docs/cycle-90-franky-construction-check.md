# Cycle 90 — Franky's construction check: a variant reaches Chirag fully built

*Status: **PARTIAL: S1b SHIPPED 2026-11-23 in v0.76.0**, the UI-first lifecycle (§5b, §6), with
one fresh-context cold review of its agent code (7 defects, all fixed with tests). The rest is
still a **pitch, draft 3, one cold review; S0 partly run** (12 of 39 marked, results in §4);
S1–S5 are not built. Draft 3 adds the S0 scores, a prototype bug the marks exposed (SVG text
contrast), K9 (values without labels), and Chirag's UI-first flow (§5b: no backend work
until the UI is decided). Until S1b, no production code was written.*

*Draft 2 note:* Draft 1 was
reviewed in a fresh context the same day, against the code and with its own Playwright
measurements of the real variants (scripts in the session scratchpad, `rev/check.py`,
`rev/check2.py`). It found three HIGH defects: the checks were placed where they cannot run;
the legibility rule would fail the theme kit itself; the alignment rule would fail every
horizontal layout. It also falsified four claims. All are corrected below, with the
correction stated in §9 rather than overwritten. Decisions D1–D5 are open and are Chirag's.
The evidence in §2 was extracted read-only from this machine's transcripts; the work files
are in the session scratchpad (`wf/`) and are not committed.*

---

## 1. Problem

Franky keeps a variant when its data is right: the sealed test proves every field is
carried, and since `7ea639a` that every number is readable in the card's text. (Small values
are checked loosely: `_shown_number` matches any "0" on the card, its own ponytail comment
says so at `franky.py:1099`, so status v5 and v6 pass while showing "Uptime: --" for 0.) It
does not check that the card is **built**. The 2026-11-21 status round kept 10 of 14 and
the usage round 6 of 8. At actual size:

```
  status v3   field text black on the dark card — unreadable
  status v5   text runs off the card ("Sourc", "Mask |")
  status v6   values in the label column, "--" where the values belong
  status v12  a black disc; its text sits at x=−121 and x=459 in a 303px frame
  status v14  the same label/value split as v6
  usage  v1   values at x=268–424 in a 204px frame
```

All passed, correctly, because the text exists. Chirag's verdict on the gallery: *"none of
them are completely built."*

What he asked for (2026-11-23, said in this session; not in the extraction file): a
front-end bot alongside the back-end one, both knowing what is happening, judging **not**
"what do you think" but whether the result is *"at least complete constructed… so that we
can actually only remove the small things or correct the small things. Like how we used to
do manually."* And the criterion is to be learned from that manual work: *"that's the reason
why I told you to record the entire workflow"*, the learning-from-demonstrated-workflows
idea of 2026-09-15.

**Not in scope:** taste. Picking among alternates, colour, type and motion stay Chirag's.
This cycle narrows the standing rule *"no machine judges looks"* to *"no machine judges
taste; construction defects are checkable"*. That is on Chirag's explicit criterion above,
and is recorded as his decision (D0), to be confirmed in writing, not inferred.

## 2. Evidence: what Chirag corrected by hand

**Method.** The extraction picked every message Chirag sent while a design render was on the
table. It searched 11 Claude Code sessions that touched `docs/mockups/` or render-alternates
and found messages in **9** of them, spanning **2026-06-09 → 2026-11-23**: 335 messages.
Local Qwen3 14B labelled each one, deterministically (`temperature 0`, JSON format), with:
- whether it is visual feedback or not;
- up to three kinds;
- what was asked for, in under 15 words.

**Instrument check.**
- All 112 messages labelled visual were read by hand. About 105 are genuinely visual; the
  rest are process talk.
- The other 223 were scanned for misses by keyword. Three matter: #109 (a pick, "B four is
  good"), #236 and #302.
- The cold review recomputed every count below and they reproduce.

The kinds are multi-label, so they overlap. "Other visual" (28) is not shown.

```
  picked an alternate            39      ┐
  color / contrast               31      │ mostly CHOICE (stays human)
  typography                     19      │
  animation / motion             16      │
  asked for more alternates      16      ┘
  position / layout              24      ┐
  consistency with existing      21      │ mostly CONSTRUCTION (this cycle)
  missing element or state       17      │
  size / scale, spacing          20      │
  alignment                       6      ┘
```

**The construction defects, grouped by hand, in Chirag's words (verbatim, typos kept):**

| # | Kind | Chirag | Checkable by script? |
|---|---|---|---|
| K1 | Dropped between versions | "why did we drop monitor toggle?"; "Where's the calendar? You just remove the calendar." | yes, against a base (refine and spec rounds only) |
| K2 | Duplicated | "There are two places where time and dead shown."; "we still can see two bars for session in every bar like version" | yes, and it also catches the label/value split (§9, M1) |
| K3 | Overflow / overlap | "lets fix the spacing for 93WK … in the bar style widget as its exceding the limits and doesnt look clean"; "they are overlapping some are overlapping" | yes |
| K4 | Not legible | "I still can't uh, uh, see the kage button also the personal text is also not visible clearly" | only against the real card background (§3) |
| K5 | Misaligned | "I want every bar to start at the same point"; "why does everything ffeel latched to the left" | heuristic, vertical stacks only |
| K6 | Wasted space | "clean up both so they occupy space afficiently" | NOTE only (§4) |
| K7 | Number missing beside a graphic | "we need percentage or some other way to see number" | **done**, `7ea639a` (small values loose, §1) |
| K8 | Meaning unclear | "There is nothing that makes sense. I don't really understand what means what." | no — layer 2 |

A ninth, identity colours too close ("personal or school as they are simmilar and hard to
distinguish"), is a theme property, not a widget's. It belongs to `franky_theme.md`, not
here.

**The procedure, as performed:**
1. Intent stated.
2. Labelled alternates. Chirag asked for more variety 16 times, sometimes "10 to 15".
3. A pick, usually a mix: "I like l1 for info, l4 for the cool animation".
4. Alternates around the pick.
5. A numbered tweak list.
6. One fully built render, with all states, at actual size ("discard the enlarged
   version").

And where the human sits (#236): *"I want hitl but only before the widgeet goes live tilll
then let it rebuild till it is one better then gate."*

## 3. Design

Two roles share one ledger:
- **Back end:** today's loop. Qwen writes, and the sealed test proves the data.
- **Front end:** a construction check after the sealed test. Its failures go back to Qwen as
  the next try's defect, exactly as sealed-test failures do now.

A variant reaches the gallery only when both pass, and Chirag still picks every one.

```
  try ─▶ shape ─▶ safety (gate) ─▶ sealed test (_child) ─▶ CONSTRUCTION ─▶ kept
                                          │                     │
                                          └──── defect ─────────┴──▶ next try
```

**Where it runs (D4).** Draft 1 put the checks in `widget_gate`'s render pass. That pass
cannot run them: `render_checks` (`widget_gate.py:1136–1265`) has no fixture. It answers
the endpoint with `stubs.get(path, {})`, so it renders an empty body only, and it measures
only the parent `.w` boxes, never inside the frame. It also runs as Franky's **safety** step,
*before* the sealed test. Two code paths already render all three states with the real
fixture:

- **(a) A new step in the shots child (`_orbit_shots_child`, `franky.py:1433`).**
  **Recommended.**
  - It has the real Orbit card, so the parent background is available for K4, and it has
    the real fixture and all three states.
  - It leaves the seal untouched.
  - Cost: a new verdict path. Today the shots step "never fails a variant", so it gains a
    pass/fail, and its own tests must prove each check can fail.
- **(b) Inside the sealed run (`_child`).**
  - It changes `_test_hash` (`franky.py:1525`), which invalidates every existing seal.
  - `seal()` would need every known-good to pass the new checks, plus one mutant per new
    assertion.
  - Stronger proof; much larger change.

Under (a), `widget_gate.py` is not touched, so the gate's `RENDER_EXPECTED` and
`ROW_GROUPS` plumbing, its `safety` profile, and standalone `--render` against the live
`orbit.html` (where w1/w4 are not iframes and w15/w17 use the theme's low-contrast tokens)
are all out of scope. If (b) or a gate home is chosen instead, those become an
INVARIANT ENUMERATION item and must be listed first.

**Layer 1 — deterministic, no model.** These checks are measured inside the widget's frame,
with the parent card composited in, at the data, empty and failed states:

```
  nothing dropped    K1  refine and spec rounds only: every data-field carrier in the
                         base is still present and visible. Menu rounds have no base.
  no duplicates      K2  a non-array field's visible carriers number at most one.
                         Measured: catches status v5, v6, v14; clean variants show 0
  inside the card    K3  no visible text box outside the widget root. Measured: catches
                         status v5, v12 and usage v1
  text fits          K3  no text leaf with scrollWidth > clientWidth unless it ends in
                         an ellipsis. Measured: catches usage v8 ("7527")
  no overlap         K3  no two visible text leaves intersect; a "leaf" is the innermost
                         element owning a text node, so nested inline spans are one leaf
                         with their parent (draft 1's definition false-flagged usage v2/v4)
  legible            K4  contrast of the text against the rendered pixel behind it, with
                         the parent card composited (the frame's own body is
                         transparent: 12 of 14 status variants have no background of
                         their own). Threshold set in S0 (D5)
  aligned            K5  vertically stacked siblings sharing a class share a left edge
                         within 1px. Rows, grids and segment bars are exempt: draft 1's
                         rule failed the theme kit's own .k-lane segments
```

**The legibility threshold is a finding, not only a parameter (D5).** Measured on the real
card pixel (11,13,16):

| Token | Class | Contrast | Size |
|---|---|---|---|
| `--muted` | `.k-val` | 3.38:1 | 9px |
| `--faint` | `.k-note` | 2.22:1 | 8px |

Both fall below WCAG's 4.5:1. `franky_theme.md` tells Qwen to use them, and the shipped
w15/w17 do. Black text (status v3) measures 1.08:1. A 4.5:1 rule would reject the theme
itself.

**Layer 2 — Claude, for K8 only.**
- **Input:** the three state screenshots, the contract's field list, and the K-table as the
  rubric.
- **Output:** JSON `[{element, defect, fix}]`, restricted to those kinds. No adjectives, no
  score, no opinion. An empty list passes.
- It runs only on variants that passed layer 1.

**Defect text and the try budget.**
- `run_variant` stops early on an exact repeat of the defect text (`franky.py:1835`). So the
  construction defects carry **no measured numbers** in their text: "status v5: text
  outside the card: Source, Mask". A repeat then stops the loop as intended, and numbers go
  to the ledger, not the defect.
- A construction failure **counts** toward `MAX_TRIES`. The budget is already tight: usage
  v4 was kept on try 5 of 5, and usage v3 and status v12 on try 4. S0 reports how many
  tries the checks would have cost.

**Authorship.** Under D4 (a), all of this is agent code under the AGENT-CODE EXCEPTION, one
`/gate-unlock` per edit, plus one fresh-context review before it ships.

## 4. Measure before building (S0) — must finish before S1 starts

The cold review's own numbers show the uncalibrated checks would reject theme-compliant
widgets. So nothing ships until S0 is scored.

1. A read-only prototype runs over the 39 variants kept since 2026-11-18: status r1 (10),
   usage r1 (6), and the 23 of the first ladder.
2. **Chirag marks, in the gallery, which ones are not fully built.** Those marks are the
   ground truth, and the prototype is scored against them:
   - a check that rejects a variant Chirag would keep is a false rejection, so it gets tuned
     or dropped;
   - a variant Chirag rejects that no check catches names the next check, or layer 2's job.

K6 (wasted space) is shown as a NOTE in the gallery, never a failure, until S0 shows a
threshold that agrees with Chirag.

### S0 results so far (2026-11-23, 12 of 39 marked)

**How it ran.** A read-only prototype (`s0/measure.py` in the session scratchpad) rendered
all 39 variants the way `_orbit_shots_child` does: real Orbit card, real fixture, three
states. Chirag marked 12 in a blind page (`s0/mark.py`) that did not show the checks:
**7 "not built" and 5 "built"**. One more variant got a note and no verdict. The other 26
are unmarked, so every number below is from 12 variants and is a lead, not a calibration.

**One bug in the prototype, found by the marks and fixed.** Status-20261118 v12 ("color and
text can't see anything") passed contrast at 2.22:1. Its "0" and "Uptime" are SVG `<text>`,
which is painted with `fill`, not `color`, and the check read only `color`. Fixed: SVG text
now uses its `fill` (times fill-opacity), and its glyphs are hidden too when the background
pixel is sampled. After the fix it measures **1.08:1**. Five variants' minimum contrast
changed, all of them SVG-text widgets.

**Scored against the 12 marks:**

| Check | Caught (of 7 not built) | Wrongly flagged (of 5 built) | Across all 39 |
|---|---|---|---|
| no duplicates (K2) | 4: r1 v1, v6, v10, usage-1121 v7 | 0 | — |
| contrast < 1.5:1, data state (K4) | 3: r1 v10 (1.01), v12 (1.08), usage-1121 v8 (1.07) | 0 | 8 |
| **K2 or K4 together** | **6 of 7** | **0** | — |
| overlap (K3) | 0 | 1: r1 v2 | — |
| text under 8px | 1: r1 v8 | 1: r1 v3 | — |
| outside the card, text fits, aligned | none of the 12 triggered them | 0 | — |

What it settles, provisionally:
- **D5 is answered by measurement.** The floor that separates the marks is about 1.5:1.
  1.2 and 1.5 give identical results; 2.0 flags two more variants across the 39, neither of
  them marked. Every variant Chirag marked built has grey text at 2.22:1, the theme's
  `--faint`. So the check's floor is **1.5:1 on the data state**, and the theme stays as
  it is.
- **Overlap and text under 8px become NOTEs, not failures.** Each wrongly rejected one
  variant Chirag kept.
- **The one miss is r1 v8** ("incoherent and incomplete widget"). It is "meaning unclear"
  (K8), which is layer 2's job, as §3 expected.

**Two kinds the notes added, not in the K-table until now:**
- **K9, values without labels.** Examples: r1 v10 ("no names in all, some have numbers
  instead"), and r1 v12's bottom list, "personal, --, fallback, 8, 86.8, true, 0", with
  nothing saying what each value is. This is checkable: each field's visible carrier should
  have a text label beside it (same row, or directly above) that is not itself a field
  value. Not yet prototyped.
- **Size.** On r1 v2 and v11 the note was "size incorrect", but both were marked built. So
  size is a NOTE for Chirag, not a construction failure, unless he says otherwise.

**Still open in S0:** the 26 unmarked variants; K9 prototyped and scored; "outside the
card" has caught real defects (status-1121 v5, v12, usage-1121 v1) but none of them is
among the 12 marked yet, so it is unscored.

## 5. Decisions (Chirag's)

- **D0 — the rule change.** "No machine judges taste; construction is checkable." Given in
  conversation; confirm to record it.
- **D1 — who makes the fix.**
  - (a) Claude lists, Qwen fixes. This keeps "local writes widgets". **Recommended.**
  - (b) Claude fixes small things itself. Faster, but Claude then writes widget code.
- **D2 — how Claude is reached.**
  - (a) Headless `claude -p` on the existing subscription: jugaad, but **untested with
    images in this pipeline**.
  - (b) An API key.
  - (c) No layer 2 yet.

  **Recommended:** (c) first, then (a).
  **Seat (Chirag, 2026-11-23): every Franky call to Claude goes to the uni seat.** Both seats
  are signed in at once (measured with `claude auth status`: `~/.claude-uni` and
  `~/.claude-university` are Northeastern, `~/.claude` and `~/.claude-pro` are Pro). So (a)
  runs as `CLAUDE_CONFIG_DIR=~/.claude-uni claude -p ...`, never on the default folder, which
  holds whichever account was signed into it last. Check the account with `claude auth status`
  before each batch, not by folder name: folder names have been wrong four times before.
  Until layer 2 exists, Franky's pipeline makes no Claude calls at all (every model call is
  local Qwen through Ollama).
- **D3 — what leaves the Mac.** Layer-2 screenshots show the fixture, which is real
  endpoint data.
  - (a) Send it as is.
  - (b) Re-shoot with a synthetic fixture of the same shape. **Recommended.**
- **D4 — where the checks run.**
  - (a) A new verdict step in the shots child. **Recommended, and now required by §5b:**
    in the UI-first flow no seal exists yet when the check runs.
  - (b) Inside the sealed run, which re-seals every job. Ruled out by §5b.
- **D5 — what "legible" means.**
  - (a) Fix the theme kit: raise `--muted` and `--faint` to 4.5:1 and keep WCAG. This
    changes how every Franky widget looks, which is a taste call.
  - (b) Keep the theme, and make the check's floor "clearly unreadable", set in S0 (v3's
    1.08:1 fails; the theme's 2.22:1 passes). **Recommended** for this cycle, with (a)
    recorded as a separate question about the theme. **S0 measured it:** a floor of 1.5:1
    on the data state separates the 12 marks with no false rejections (§4).

## 5b. The flow changes: UI decided first, backend only then (Chirag, 2026-11-23)

While grading S0, Chirag set the order this cycle must build to:

> *"i only want to see one latest version per widget that i grade and few version with
> different taste and styles so we finished refined image before we start working on
> finilising the backend and deploying"* — and then: *"so backend is not initiated until ui
> is decided."*

Today a job runs backend first. `kage franky new` checks feasibility against the live
endpoint, `go` seals a test, and only then does Qwen draw anything. The new order is:

```
  UI PHASE                                    BACKEND PHASE (starts only after the pick)
  contract + fixture (shape only)             seal the sealed test against the picked UI
  → variants drawn against the fixture        → sealed run, readable numbers, wiring
  → construction check (this cycle)           → pick writes the diff into orbit.html
  → gallery: ONE latest version per widget       (still never committed by Franky)
    + a few alternates that differ in taste
  → Chirag refines until he decides  ──────▶
```

What it means for the design:
- **The gallery stops showing every kept variant of every round.** It shows the latest
  version of each widget being graded, plus about three alternates chosen to differ in
  taste or style. Earlier rounds stay in the ledger and on disk, but not on the page.
- **The construction check belongs to the UI phase.** It runs on the fixture before any
  seal exists, so D4 (a), the shots child, fits and D4 (b), inside the sealed run, does
  not: there is no sealed run yet in the UI phase.
- **Sealing moves after the decision.** The seal is then proven against the UI Chirag
  picked, not against a brief. Whether a re-seal is needed when he refines after picking is
  a question for S2.
- **"Decided" is Chirag's pick of one version.** Nothing in the backend phase starts on a
  shortlist or a refine.

This changes `run_round` and the job lifecycle (`new` → `go` → `seal`). Those are agent
code, so the change is scoped in a slice of its own (S1b below) and is not folded into the
check.

## 6. Slices

```
  S0  prototype layer 1 read-only; Chirag marks the 39; score it          (gate for S1)
      — 12 marked, partial results in §4
  S1  construction step in the shots child, layer 1, a verdict and tests  agent code
      that each check fails on its defect and passes on a clean page
  S1b UI-first lifecycle (§5b): variants and the construction check run   agent code
      before any seal; the gallery shows one latest version per widget
      plus a few taste alternates; sealing starts only on Chirag's pick
  S2  Franky feeds construction defects to the next try; ledger rows      agent code
  S3  gallery: construction NOTEs, failed variants with screenshots,      agent code
      the gallery redesign (docs/mockups/franky-gallery-forms.html, A)
  S4  layer 2, if D2 ≠ (c): Claude punch-list on survivors                agent code
  S5  re-run the status and usage jobs; Chirag picks                      live
```

### S1b, decided and planned (Chirag, 2026-11-23)

Three choices, settled before any code:
- **The data test still runs in the UI phase, unsealed.** Only the seal, the ~10-minute proof
  that the test catches mutants, moves to after the pick. Each try still checks that the
  widget shows the fixture's values and escapes hostile text, because Chirag's "not fully
  built" marks were often about missing or duplicated data.
- **A refine round is the latest version plus 3 taste alternates.** Chirag shortlists a base
  and may add a note. The next round is one brief that applies only that note (`role:
  latest`, first in the gallery) plus three edits of the same base along a taste axis
  (palette, type, shapes, mood). Round 1 defaults to 4 variants, with the menu dealt one tier
  at a time so the 4 differ in taste. `--batch` still overrides.
- **The backend is queued on the pick.** In the UI phase `pick` records a `decided` row and
  queues the job. The worker then seals against the fixture the UI was drawn on, runs the
  sealed test on the exact bytes, and writes the diff as `pick` did before. A failure blocks
  the job with its reason.

How the code tells the phases apart: a job with no `sealed` row is in the UI phase. Jobs
sealed at `go` before S1b keep the old flow unchanged, and so do their tests.

```
  edit  where                          what
  A     try_variant                    check_seal only when a seal record exists
  B     round1_briefs                  deal the menu one tier at a time
  C     run_round                      results carry the brief's role
  D     write_gallery                  the latest version first, labelled
  E     refine                         note -> one latest brief; UI axis = taste
  F     go, seal_job                   go reads the fixture and queues, no seal;
                                       seal_job gains queue= and refetch=
  G     refine_job + two helpers       note validated; _ui_phase, _pending_decision
  H     run_once                       a pending decision runs the hand-over
  I     pick                           UI phase: record and queue; else hand over
                                       (body moved to _hand_over, unchanged)
  J     recover                        a crash mid-seal after a pick re-queues
  T     tests                          test_franky_jobs keeps the old flow by sealing
                                       in its helper; new tests/test_franky_uifirst.py
  CLI   go / refine --note / pick      7-step gate: Qwen writes, cloud reviews
```

Cold review of the S1b code (2026-11-23, fresh context): 7 defects, all fixed with a test each
(a sealed job with a missing `seal.json` ran unsealed; a blocked `go` could only exit by sealing;
an incurable hand-over failure looped; every contract was cut to 4 briefs; spec jobs refined on
taste; a decided variant could be rejected alone; a missing graded fixture was silently
refetched). Two left and recorded: a crash between the `picked` row and "handed over" re-runs
the hand-over and writes the precedent twice (same bytes); a pre-S1b job resumed mid round 1
gets its menu briefs in the new dealt order (no such job exists today).

The `may_be_empty` defect from Cycle 88's S9 list, fixed 2026-11-23 after the first UI-first
status run lost v2 to it: the data test required a visible `data-value="null"` for a field the
contract allows to be empty, while the theme kit forbids showing a raw null. A `may_be_empty`
field whose fixture value is null or empty is now skipped by the value check. Found on the way
and left: a data fixture whose `may_be_empty` fields are all empty is shown as empty by the
widget runtime (`FRANKY.allEmpty`), while the sealed test's `_expected_state` expects data, so
such a job cannot seal. The mutants also target only a contract's first field, so a contract
whose first field is null in the fixture fails to seal loudly (a surviving mutant), never
silently.

Known and left: the feasibility estimate at `new` still counts every round-1 brief (18 for
the menu), not the default batch of 4, so it overstates the time.

## 7. Definition of done

- [ ] S0 is scored: every layer-1 check's false rejections against Chirag's marks are
      stated
- [ ] each check has a test that fails on a page with its defect and passes on a clean one
      (mutation-tested)
- [ ] the full suite passes, and the release ritual's counts are computed
- [ ] a re-run of status and usage puts no variant with a K1–K5 defect in front of Chirag
- [ ] one fresh-context review of the agent code before it ships
- [ ] corrections are logged to `kage-corrections`, in both directions

## 8. Known limits, stated now

- **K5 alignment** is a heuristic for vertical stacks of same-class siblings. A widget
  built from unclassed elements is not checked.
- **K4** samples the rendered pixel behind the text. Text over an animated canvas or a
  gradient is measured at one frame.
- **Small numbers stay loosely checked** (§1). The fix is to match inside the field's own
  carriers first. That belongs to the sealed test and is recorded, not done here.
- **K1 does nothing on a menu round.** The first round of any job has no base.

## 9. What the cold review changed (draft 1 → 2)

- **H1 — placement.** The gate's render pass has no fixture, no states and no in-frame
  measurement, and it runs before the sealed test. Placement became decision D4.
- **H2 — legibility.**
  - The theme's own `--muted` (3.38:1) and `--faint` (2.22:1) fail a 4.5:1 rule.
  - Draft 1's ancestor-walk background misses the parent card for every widget.
  - The threshold became decision D5, and the background is now the rendered pixel.
- **H3 — alignment.** The rule failed every row, grid and segment bar. It is now limited to
  vertical stacks.
- **M1.** Draft 1 said layer 1 could not tell a value from a label. False: K2's duplicate
  carriers catch v6 and v14.
- **M2.** Status v12, v14 and usage v1 were missing from §1. "Every number is readable" is
  qualified for small values.
- **M3.** Draft 1 did not say how construction defects interact with the repeated-defect
  early stop and the try budget. Now stated (§3).
- **M4/M5.** The gate plumbing is moot under D4 (a) and listed if not. K1 is scoped to
  rounds with a base.
- **Low.**
  - 9 sessions, not 11.
  - The extraction starts 2026-06-09, not 07-13.
  - Quotes are now verbatim.
  - "Other visual" (28) is acknowledged.
  - The S0 set starts 2026-11-18.
  - A text leaf is defined.

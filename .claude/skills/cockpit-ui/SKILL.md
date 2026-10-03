---
name: cockpit-ui
description: The hard facts and invariants for building or restyling kage's cockpit UI — the CSP that disqualifies every CDN-loaded library, the locked token palette and identity colours, the real measured rail budget, the verification instrument (local Playwright, measure don't eyeball), and the five properties no redesign may trade away. Use whenever touching src/kage/static/cockpit.html, designing a widget, picking a layout, or building a mockup under docs/mockups/.
compatibility: Assumes this repo. Playwright + Chromium are installed in .venv (.venv/bin/playwright). Mockups are hand-written HTML with no build step, matching cockpit.html. Pairs with `render-alternates` (how many options to show) and the bundled `artifact-design` skill (general visual craft) — this skill deliberately carries neither.
---

# Cockpit UI

General visual craft — palette construction, type pairing, avoiding templated defaults — is
already covered by the bundled `artifact-design` skill. **This skill carries only what is
true about kage**, which is the part a generic design skill will get wrong, confidently.

Every number below was computed from the real files, and each one names the command that
recomputes it. Recompute rather than trust this file: it goes stale the moment
`cockpit.html` moves.

---

## 1 — The CSP is the first design constraint, not a deployment detail

`src/kage/serve.py:79` sends, on the cockpit response:

```
default-src 'self'; connect-src 'self'; img-src 'self' data:;
style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline';
object-src 'none'; base-uri 'none'; form-action 'none'
```

```bash
grep -n "Content-Security-Policy" src/kage/serve.py
```

**Consequences, before any library is proposed:**

- `default-src 'self'` + `connect-src 'self'` → **no CDN.** React from unpkg, a chart lib
  from jsdelivr, Google Fonts, an icon set over HTTP — all blocked. Any library must be
  vendored into `src/kage/static/` or it does not run. This disqualifies most of what a
  design skill reaches for by default.
- `img-src 'self' data:` → inline SVG and data URIs work; remote images do not.
- `'unsafe-inline'` for style and script is what makes the single-file cockpit legal. It is
  also why §5's escape-before-render invariant is load-bearing rather than belt-and-braces.
- `form-action 'none'` → no `<form>` submission. Every interaction is JS + `fetch`.

A mockup under `docs/mockups/` is opened as a local file and is **not** under this CSP. That
gap is a trap: a mockup that loads a font or a library will look finished and then fail the
moment it is ported. Build mockups to the CSP even though nothing enforces it there.

## 2 — The surface you are editing

```bash
wc -l src/kage/static/cockpit.html      # 2962 lines (2026-09-29; was 2913 on 09-28 --
                                        # +49 from Cycle 59 Stage 59.2 and Cycle 80's date fix)
grep -c "fetch(" src/kage/static/cockpit.html    # 29 call sites
grep -c "setInterval" src/kage/static/cockpit.html   # 4
```

One hand-rolled file, no build step, no framework. Panels are bare IIFEs with **no
visibility gate** — they fetch at parse time whether or not anything is on screen. Before
adding a panel, decide whether it should poll when hidden; nothing in the file will decide
that for you.

## 3 — Tokens and identity colours are locked; read them, don't invent them

```bash
sed -n '8,30p' src/kage/static/cockpit.html
```

| Token | Value | Note |
|---|---|---|
| `--bg` | `#0b0c0f` | sumi-ink; the project is named 影 (shadow) |
| `--ink` | `#d0d2dc` | body text |
| `--accent` | `#9aa1c4` | *"moonlight slate — the cold edge of a shadow"* (the comment is in the file) |
| `--accent-2` | `#626890` | |
| `--muted` / `--faint` | `#616576` / `#474b5e` | |
| `--edge-2` / `--rim` | `#24262f` / `rgba(255,255,255,.08)` | |
| `--mono` / `--sans` | `ui-monospace,"SF Mono",…` / `system-ui,…` | system stacks only — see §1 |

A light theme exists (lines 31–40), defined twice: once under a class and once under
`@media (prefers-color-scheme)`. **Any new colour must be added to both** or it renders one
theme's ink on the other theme's ground.

### The `--accent` initial-value collision — live, unfixed

```bash
grep -n "@property --accent" src/kage/static/cockpit.html   # line 46: initial-value: #8d94b0
grep -n "personal: { label" src/kage/static/cockpit.html    # line 1197: accent: '#8d94b0'
```

The registered property's `initial-value` is **byte-identical** to the `personal` identity's
accent. So anything that reads `--accent` before the identity theme applies renders in
*personal's* colour — including while `burner` is active. It reads as working because
personal is the default identity. Found by an alternate render, not by reading the code.
Do not copy that initial-value into new registered properties; pick a neutral that belongs
to no identity.

## 4 — The rail budget, computed

`.body { grid-template-columns: 256px 1fr 300px }` · `.rail { padding: 12px }` ·
`.widget { padding: 13px 14px }` · at `max-width: 1120px` → `220px 1fr` and
`.rail.right { display: none }`.

```bash
grep -n "grid-template-columns: 256px\|\.rail {\|\.widget {\|max-width: 1120px" \
  src/kage/static/cockpit.html
```

Chaining those gives the real per-cell width for a 7-across strip at a 2px gap:

| Column | Rail content box | Widget inner box | 7 cells @ 2px gap |
|---|---|---|---|
| left, 256px | 232px | **202px** | **27.14px** |
| right, 300px | 276px | 246px | 33.43px |
| left, narrow 220px | 196px | 166px | 22.00px |

**The three mistakes this table exists to prevent**, all made for real:

1. Quoting the *rail* box (232px) as the usable width. `.widget`'s 28px of horizontal
   padding is inside it. The design surface is 202px, not 232px.
2. Quoting the *right* rail's 33.43px for a left-rail widget — a 23% overstatement, which
   is the difference between a legible glyph and an unreadable one.
3. **Forgetting `.glass`'s border — which is what this table itself got wrong until
   2026-10-02.** Every widget is `class="glass widget"`, `.glass` carries
   `border: 1px solid var(--rim)`, and `* { box-sizing: border-box }` puts that border
   *inside* the 232px. So the subtraction is 24 (rail padding) **+ 2 (border)** + 28
   (widget padding), not 24 + 28. The old figures here (204 / 248 / 168) were each 2px
   too generous, and a Cycle 81 pitch inherited the 204 and built a fictitious "P3 must
   shed 4px" work item on top of it. Measure the rendered DOM; the arithmetic alone is
   what went wrong here twice.

Recompute for any other gap or cell count; do not interpolate:

```python
rail = col - 2*12; inner = rail - 2*14; cell = (inner - (n-1)*gap)/n
```

And note the narrow case: **22.00px, with the right rail gone entirely.** A widget designed
only at 27.14px has not been tested at the width the cockpit actually collapses to.

## 5 — Five properties no redesign may trade away

A layout change is allowed to move anything except these. If a direction requires breaking
one, that is the finding — say so rather than shipping it.

1. **The CSP** (§1). Not negotiable for a library's convenience.
2. **The identity wall.** Panels are identity-scoped. A redesign that makes panels
   independent must answer *where identity/project state lives* first — that, not the
   library choice, is the real blocking decision (recorded in `docs/backlog.md`).
3. **The asymmetric masking invariant.** Local answers stream token-live; cloud answers
   buffer → restore → emit once, so a masked token can never leak mid-stream. Any new
   streaming surface inherits this.
4. **Escape before render.** `escapeHtml(raw)` runs before any markdown rule — a one-line
   structurally-provable invariant, and the reason `'unsafe-inline'` is survivable.
   38 references in the file; do not add a `.innerHTML` sink that bypasses it.
5. **Receipts derive "stayed local" from transport, never from a policy flag**
   (`arms.arm_reaches_network`, `src/kage/arms.py:319`). A receipt that overstates what it
   knows is worse than no receipt.
   **Correction, 2026-09-28 — an earlier version of this line called that function
   "fail-closed." It is not.** It reads the transport from `runtime.config.data['arms']`,
   which is **absent entirely** on this machine, so every lookup falls through to the
   `'stdio'` default and returns `False` — including for `browser` and `websearch`, whose
   transports *are* in `_EGRESSING_TRANSPORTS`, and including for arm names that do not
   exist. `register_arm` only ever stores `transport → handler`, never `arm → transport`.
   Verify with:
   ```bash
   uv run python -c "from kage import arms; print(arms.arm_reaches_network('browser','personal'))"
   ```
   Logged in `docs/backlog.md`. **Do not cite this function as evidence that something stays
   local** — check the arm's actual transport.
6. **The "stayed fully local" receipt is client-device-honest** (Cycle 75, `cockpit.html`
   ~2549–2559). It says *"nothing left your machine"* only when `client_device === 'local'`;
   otherwise it names the device or admits it's undeclared, rather than defaulting to the
   reassuring claim. Same principle as item 5, applied one layer up — don't let a redesign
   collapse this back to a single hardcoded "stayed local" string.

## 6 — Verification: measure, never eyeball

Playwright + Chromium are installed locally (`.venv/bin/playwright`). It is the instrument
for every layout claim, and it has repeatedly contradicted what a screenshot appeared to
show.

- **Geometry** → `getBoundingClientRect()`. "The disks are overlapping" was measured and the
  rings never overlapped (2–4.14px gaps); the *halo* did. Fixing the rings would have been
  the wrong fix.
- **Resolved values** → `getComputedStyle()`. A shrink-wrapped flex child reported 180px
  where 204px was assumed, because `align-self: flex-start` was in play.
- **Errors** → capture `pageerror`. A silent JS failure looks like a CSS bug.
- **Validate the instrument before believing a null.** A DPI-unaware screenshot once
  produced three phantom bugs (a "missing" right rail, status bar and header icons), all
  disproven by a DPI-aware recapture. Detailed wrong data is worse than no data because it
  reads as evidence. See `[[feedback_validate_the_instrument_before_diagnosing]]`.
- **A verification script can itself be the bug.** An overlap check compared each halo
  against its own ring; a week-adjacency check used a fixed 86,400,000ms delta and reported
  48 false failures across a DST transition, where the render had been correct all along.
  When a check fails, first ask whether the check is right.

## 7 — Design stance for this project

- **Density is the goal.** Widget-sized space, so encode more than one fact per element —
  concentric/segmented encoding over side-by-side labels. See
  `[[project_ui_vision_density]]`.
- **Empty space is deliberate, not unfinished.** Sparse layouts with visible latch points
  are the design; filling them to make a thumbnail look complete inverts the intent. This
  was corrected once by the user after exactly that mistake.
- **kage already has a committed visual world** — sumi ground, moonlight-slate accent, 影.
  The generic-AI-design tells `artifact-design` warns about mostly do not apply here because
  the palette is locked and earned; the risk in this repo is the opposite one, adding
  decoration that carries no information. Prefer flair that is *also* a fact: an identity
  seal in the active identity's colour beats a decorative one.
- **Never ship one render.** Covered fully in `render-alternates` — labelled alternates on
  one named axis, plus a recommendation.

## Where this skill lives, and why

Project scope: `.claude/skills/cockpit-ui/SKILL.md`, committed to the repo. **Project skills
load from the repository regardless of which account or `CLAUDE_CONFIG_DIR` the session
runs under.** Personal skills (`<config dir>/skills/`) and claude.ai-synced skills
(`<config dir>/skills/synced/<org>_<account>/`) are both tied to the signed-in account, and
this machine runs two. Anything that must survive a mid-session account switch belongs here.
Note the precedence, though: a same-named *personal* skill silently overrides this one.

## Ceiling

`ponytail:` this skill records constraints, not craft — it can stop a direction that breaks
the CSP or the masking invariant, and it cannot tell whether a layout is any good. It is also
a snapshot: every number carries its recompute command precisely because `cockpit.html` is
one 2,962-line file under active edit, and a stale measurement here would be trusted. The
upgrade path if that bites is a test asserting the budget table against the live CSS, the
same way `tests/test_docs_current.py` pins the doc counts. Not built; the numbers have been
wrong twice by recall and zero times by computation.

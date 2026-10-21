# Cycle 80 — w2v1, the Orbit workbench + W1 mounted

*Status: **SHIPPED 2026-09-29, v0.71.0.** All six slices built and green — S1 (palette) was
moved out of this cycle entirely (§5.1), so the shipped set is S2–S6. Final measured state:
**1630 passed / 5 xfailed**, 1625 tests across 43 test files (AST), 1635 collected, `ruff`
clean on `src/kage`, both cockpit pages `node --check` clean. **Three cold reviews:** two on
the pitch before any code (18 and 16 findings, both NEEDS REWORK, both responded to), and one
pre-commit pass that found two real defects — S4 silently dropping a date from the *shipped*
rails cockpit, and a loader comment promising a guarantee the loader did not provide. Both
fixed and mutation-verified before the release commit.*

***Four Definition-of-done items are deliberately left unticked, and each is a real gap, not
an oversight — plus one open question below them that was never a checkbox:*** **(1)** the mandatory subagent cold review on S5 — the cycle's first
untrusted content — **could not run**: a tool-level safety classifier blocked every subagent
spawn for the rest of that session, so S5 got a cloud-inline review instead, which is cold on
the code but **warm on the design**, the weaker of the two shapes CLAUDE.md distinguishes.
**(2)** The consolidated whole-feature review covered S2–S5 only; **S6 was built afterwards
and has had no cold review at all.** **(3)** Browser coverage is 2 of 3 — latch-at-one-gutter
and the two-size layout round trip are covered, rigid cluster drag at a viewport edge is not,
because the catalogue ships one widget and no cluster can exist (§11.15). **(4)**
`backdrop-filter` was never profiled at the real widget count. *Separately, and not a DoD item:* item 9's ring-colour
source was closed (§11.12), but §6.2's multi-identity question it sat on is untouched and
still unanswered.*

*Released together with Cycle 59 Stage 59.2 because commit order forces it: `db15f52` sits
below this cycle's three commits, so no tag can cover one without the other.*

*Review 2's most valuable output was not about this pitch: it surfaced a **live fail-open bug
in `arms.arm_reaches_network`**, now logged in `docs/backlog.md` and corrected in the
`cockpit-ui` skill. Out of scope here.*

*Artifact: **w2** (the cockpit shell / workbench), version **v1**. `w1` is the todo widget
([cycle-79](cycle-79-w1v1-todo-list.md)).*

*Scope was cut by Chirag after review 1: **ship the todo list and the workbench, nothing
else.** That means **exactly one** of the prototype's twelve widgets ships (`w1`); the other
**eleven** `CAT` entries and their `build*` functions are **not** transcribed. (Revision 2
first said "nine of twelve," which was wrong arithmetic and left three widgets unaccounted
for — caught by review 2.) See §9 for what each review finding did to this doc.*

---

## 0 — Decisions taken since review 1

| | Decision | Consequence |
|---|---|---|
| **Scope** | Ship **W1 + the workbench only.** Other widgets added later, as needed. | Review 1's F2 (five of ten widget→endpoint mappings were wrong) **dissolves** — those widgets are gone. Its worst case, wiring a `87%` quota reading to a function whose docstring forbids quota claims, is no longer reachable. |
| **S3 transcription** | **Approved as a logged exception** (§3). | Local does not re-derive 700 lines of spring/latch geometry from prose. Logged here as the record, same pattern as Cycle 55. |
| **Palette** | **Adopt cycle-79's palette**, and land it in *both* surfaces. | Closes F7's misleading split where the same identity had two different colours. |
| **Artifact id** | **Keep `w2`.** | The HARD RULE's own wording is *"widgets **and anything else that ships in generations**"*, so `w` already generalises. One clarifying line goes in the registry instead of a second id-space. |
| **Layout state** | **`localStorage`, not the server.** | §6.1's architecture question is **deferred honestly rather than answered badly**, and review 1's F5 (unbounded write path, no `do_PUT`, no `kind` allowlist) dissolves — there is no new write path at all. |

## 1 — Why

The cockpit works and is not being replaced: `src/kage/static/cockpit.html`, 2,913 lines,
live since Cycle 36. Its layout is fixed — `256px 1fr 300px`, hardcoded panel order, right
rail gone below 1120px.

W1 is design-complete with nowhere to mount (`docs/backlog.md`, 2026-09-27), and the rail it
would mount into gives a 7-across strip **27.43px per cell** — computed: `256 − 2×12` rail
padding `− 2×14` widget padding = 204px usable; `(204 − 6×2)/7 = 27.43`.

The workbench is a second, flag-selected surface where widgets float freely and latch to each
other instead of to a rail.

### What is locked (carried forward from revision 1, unchanged by the scope cut)

Every item was decided against measured alternates, per the `render-alternates` rule. The
live prototype is `docs/mockups/orbit-cockpit.html`; the index of all 21 mockups is
`docs/mockups/index.html`, served on `:8787`.

| # | Decision | How it was chosen |
|---|---|---|
| D1 | **Orbit** over Spine, Rails, Deck, Focus, Console, Ambient, Latch-grid, Edge-dock, Anchor-tile | three rounds, 15 labelled alternates |
| D2 | **P4 rack focus** for the boot settle — clock and ground defocus together while widgets sharpen *into* focus | P1–P4 on one axis |
| D3 | **Per-element blur, scaled to element size** — clock 1.4px, date 0.3px, identity line **0** | one blur on the parent made a 7px identity line illegible |
| D4 | **Whole-slot latching** — one neighbour, one side, both axes at once | per-axis snapping aligned x to one widget and y to another, landing adjacent to neither and structurally defeating clipping |
| D5 | **The leftmost member is a cluster's only handle**; dragging any other member pulls it out | Chirag's rule, verbatim |
| D6 | **Rigid-body clamping** on the cluster's bounding box | per-member clamping tore clusters apart at the viewport edge (92px overlap reproduced) |
| D7 | **Closed-form critically damped spring on the snap correction only** | see below |
| D8 | **No grid, no alignment lines, no latch dots** | all three read as noise; the only cue is the target widget's rim |
| D9 | **Magnet 15px catch / 31px release / 48px gate**, hysteresis ~2:1 | halved from 30/62/78 on request; the 2:1 ratio is what kills snap flicker |
| D10 | **Plain dark ground**, wallpaper undecided | Chirag: "let's keep it dark for now plain dark" |
| D11 | **The listening button is never blurred and is the drawer's handle** | it is live state, so it must stay legible when the anchor recedes |
| D12 | **Two-finger trackpad swipe over a widget moves it**, sharing one session with the pointer drag | one code path, so latch/spring/cluster behaviour cannot diverge between inputs |

#### D7, stated precisely — it is the only decision carrying a correctness claim

```
y  = 2·ln2 / halflife
j0 = x − goal ;  j1 = v + j0·y
x' = e^(−y·dt)·(j0 + j1·dt) + goal
v' = e^(−y·dt)·(v − j1·y·dt)
```

Two independent sources agree on this form — [theorangeduck](https://theorangeduck.com/page/spring-roll-call)'s
`critical_spring_damper_exact` and [Ryan Juckett](https://www.ryanjuckett.com/damped-springs/)'s
ζ=1 case — and the algebra was re-derived rather than copied.

**Frame-rate independence is structural, not empirical.** `x(t) = goal + (j0 + j1·t)·e^(−y·t)`
is the *exact* solution and `v'` is its analytic derivative, so the map has the semigroup
property: stepping `dt` twice equals stepping `2·dt` once. The widely-cited alternative
integrates `v += a·dt; x += v·dt`, which is frame-rate *dependent* — and this machine has a
120Hz ProMotion display. (Measured agreement across 30–240fps was 1e-17–4e-16px, but the
argument above is the reason, and is cheaper to defend than a number.)

**The claim is "no oscillation," not "zero overshoot."** Review 1 corrected this: overshoot
occurs iff `j0` and `j1` have opposite signs, which a **discrete goal change mid-drag** can
produce — reproduced at `halflife=0.065`, goal 48→12, peak 22.17, overshooting by 10.17px,
two-thirds of the entire 15px catch radius. Critically damped guarantees *at most one zero
crossing*, which is the correct property. **S3 must zero the correction velocity when the
latch slot changes**, or that overshoot is visible. (The prototype's own comment was
corrected on 2026-09-28 and now carries this reproduction; it still needs the velocity fix.)

**And "at most one zero crossing" holds only *per fixed goal*.** Review 2 reproduced **7**
crossings by alternating the goal 40↔0 every 20 frames — a pointer resting between two
candidate slots. What prevents repeated crossings across slot changes is the latch hysteresis
(`RELEASE=31`), not the spring.

**Only the snap correction is sprung; raw input is applied 1:1.** Smoothing the whole
position makes the widget trail the cursor. Verified: a −420px pointer move produces exactly
−420px of widget movement.

## 2 — What Orbit v1 is NOT

**Stated plainly, because review 1's sharpest finding was that this was missing.** Measured on
`docs/mockups/orbit-cockpit.html`: `fetch(` **0**, chat **0**, agent mode **0**, identity
switcher **0**, composer **0**.

So Orbit v1 has **no chat, no agent mode, no identity switcher, no privacy approve/reject, no
receipt**. It is a widget field, a drawer, and a boot animation.

Two consequences that must not be glossed:

1. **The rails remain the only usable cockpit.** `cockpit_layout: "orbit"` selects a
   *preview* surface. Anyone switching to it loses chat and — more seriously — loses the
   identity switcher, which is the identity wall's primary control.
2. **§4's invariant list is currently satisfied vacuously**, because the features that carry
   those invariants are absent. That is not compliance; it is absence. Any later slice that
   adds a composer or renders model output to Orbit inherits every one of them at that point.

**§6.2 ("replaces or coexists") is therefore not answerable this cycle** and is not asked.

## 3 — The transcription exception, logged

**Approved by Chirag 2026-09-28.** S3 ports ~700 lines of already-written, cloud-authored
interaction logic from `docs/mockups/orbit-cockpit.html` into `src/kage/static/orbit.html`.

The dev-workflow gate says step 1 must be a natural-language description, never a pre-written
diff, because *"transcription produces no signal `kage learn`'s correction log can act on."*
That rule is being deliberately set aside for **S3 only**, on these grounds:

- The logic is **geometry and motion physics** — local's known weak class. Asking it to
  re-derive whole-slot latching, rigid-body clamping and a closed-form spring from prose
  produces noise in the correction log, not signal.
- The spec is **already complete and executable**. There is nothing left to specify.
- The remaining failure mode is **mechanical delivery**, which is exactly the condition
  Cycle 55 established as legitimate for an exception.

**Bounds of the exception:** S3 only. S1, S2, S4, S5 and S6 all have real natural-language
specs and go through the full 7-step gate with local authoring. The mistake log still gets an
entry for every correction on those.

## 4 — Invariants this cycle must not trade away

From the `cockpit-ui` skill. Read §2 first — several are satisfied by absence right now.

1. **The CSP** (`serve.py:79`): `default-src 'self'` disqualifies every CDN-loaded library.
   Orbit stays hand-rolled, no framework, no build step. **S2 must keep the CSP header on the
   orbit branch** — a sibling `_serve_orbit` method that forgets it is the obvious way to lose
   invariant #1 silently. Assert it in a test, not only in the manual live check.
2. **The identity wall. Corrected after review 2 — the earlier claim here was false.** Orbit
   does not render "whatever identity the server resolves"; it **resolves nothing and
   hardcodes one**: `orbit-cockpit.html:528` states `["identity","personal"]` as a fact with
   no source, and `buildToday`/`buildWall` colour synthetic multi-identity data through
   `HUE[]`. A fabricated identity claim, rendered in the identity signal's own colour, is
   worse than no identity at all. **Orbit v1 declares no identity and must not display one**
   — see S3's deviation list. The precedent to copy is `cockpit.html:1311`'s own seam marker
   (*"memory browser is a SEAM until a wall-scoped endpoint exists — never render fabricated
   notes"*), not a new invention.
3. **Escape before render.** `grep -c escapeHtml src/kage/static/cockpit.html` → **38**.
   Orbit currently has **0 `innerHTML` sinks and 0 untrusted content**, which is why it needs
   none. S5 changes that — see its enumeration.
4. **The asymmetric masking invariant** and **the client-device-honest receipt**
   (`cockpit.html:2549-2559`) — both belong to features Orbit does not have. Recorded so a
   later slice cannot claim they were "already handled."
5. **Receipts derive "stayed local" from transport, never a policy flag.** *Corrected after
   review 2:* an earlier version said `arms.arm_reaches_network()` "stays fail-closed." **It
   does not.** Verified live — `~/.kage/config.json` has **no `arms` key**, the function reads
   transport from that config, and `register_arm` only ever stores `transport → handler`, so
   every lookup falls through to the `'stdio'` default:

   ```
   arm_reaches_network('browser')         -> False   # 'browser' IS an egressing transport
   arm_reaches_network('totally_made_up') -> False
   ```

   That is fail-**open**. Logged in `docs/backlog.md` and corrected in the `cockpit-ui` skill.
   It is **out of scope for this cycle** — recorded so no slice here cites that function as
   evidence of anything.

### Invariant enumeration, done properly

- **A second cockpit HTML duplicates every invariant site.** Escape-before-render is 38 sites
  in `cockpit.html` and 0 in Orbit. Safe *today* only because Orbit renders nothing untrusted;
  S5 changes that. The enumeration: **after S5, escape-before-render has two implementation
  surfaces that can drift independently.**
- **No write-identity sites are touched.** Baseline computed 2026-09-28 —
  `grep -rn "resolve_write_identity" src/kage/` returns **6 hits: 5 call sites**
  (`librarian.py:528,582,666,1191`, `notes.py:46`) **plus the definition**
  (`identity.py:111`). This cycle adds none: layout goes to `localStorage`, W1 is read-only.
  **The reviewer re-runs that grep and confirms 6.** A count, not a list of filenames — a
  filename list cannot fail.

## 5 — Slices

**Execution order: S2 → S3 → S4 → S5 → S6.** Every one lands behind a `cockpit_layout` flag
that defaults to `"rails"`, so nobody who does not opt in sees any change.

**S1 (palette parity) has been moved out of this cycle** — see §5.1.

| # | Slice | Tag | Notes |
|---|---|---|---|
| S2 | **Serve it behind a flag.** | ~~mechanical~~ **BUILT 2026-09-28, uncommitted** | `_serve_index` branches on `cockpit_layout` (default `"rails"`); only `"orbit"` selects `orbit.html`. 4 tests, all mutation-verified — including, after cold review 3, that the **CSP header and token substitution are asserted on the orbit branch** (§4.1 demanded this and revision 4 had not done it; both mutations now bite). An unrecognised value warns once at start-up on stderr rather than degrading silently, and the 404 names the missing file instead of always saying "cockpit UI". `kage doctor` reporting the key is **still not done.** |
| S3 | **The workbench shell** → `src/kage/static/orbit.html`. | **PORTED 2026-09-28** — mechanism changed, see §11.10 | 1097 → 962 lines. **Mechanical diff: 11 hunks, 0 unclassified** — every difference from the prototype is an enumerated deviation. Live-checked under real `kage serve`: 0 JS errors, 0 CSP violations, 0 off-origin requests, token substituted, one widget, one drawer chip, read-only rows. **Browser tests for latch geometry and the numeric constants are still owed.** |
| S4 | **Dates in the brief format.** | **complex** — **BUILT 2026-09-28, uncommitted** | 5 tests, **3 of which are mutation-verified; 2 are not — see §11.6.** The pinned assertion in `test_webapi.py` was updated as predicted. **§5.3 also predicted `test_cockpit_morning_brief.py` would need updating. It did not** — it `page.route`s `/kage/today` and fulfils its own JSON, so it never reaches the parser. Recorded because the prediction was wrong. **The JS parse rule is specified but NOT enforced anywhere — it lands with S5.** |
| S5 | **W1 mounted**, read-only, against `/kage/today`. | **complex** — **BUILT 2026-09-29, uncommitted** | `WEEK`/`TODO` stop being literals: `loadToday()` fetches, `applyToday()` adopts, `repaintTodo()` refills a new `.w1b` container in place. 8 tests (4 static, 4 real-browser), **7/7 mutations detected** — and the 7th was only earned by *adding* a test, see §11.11. **Item 9 is closed, see §11.12.** S4's timezone rule is now enforced by `parseYMD` plus two tests that bite. Three states, never one blank: `loading…` / `no tasks surfaced` / `brief unavailable`. **Not rendered: `brief` and `events`** — §5.4's boundary held. |
| S6 | **Layout persistence in `localStorage`.** | **complex** — **BUILT 2026-09-29** | Positions move from **viewport fractions to pixels**, which is what actually fixes the resize bug (§11.14); key bumped to `.v3`; `validEntry` validates every entry, not just the array wrapper, closing F2's real cause; `clampGroups()` clamps each cluster as **one rigid body at render time**, never rewriting storage. 4 tests, **5 of 6 mutations detected** — the sixth is structurally untestable, see §11.15. |

### 5.1 — Why S1 left this cycle

S1 was the only slice touching the **live shipped cockpit**, it is gated on cycle-79 (still
zero cold reviews), and review 2 established two things that make it a separate problem:

- **Its Orbit half is a no-op.** `orbit-cockpit.html:12-13` already carries cycle-79's palette.
  S1 was therefore 100% a change to production, which the "parity" framing hid.
- **It would regress a contrast floor.** `apply()` sets `--accent` as an inline style on
  `:root` (`cockpit.html:1318`), which beats `:root[data-theme="light"]` — so identity colours
  chosen against the dark ground render unchanged on the light one. Computed against light
  `--bg #e9ebf1`: `school` goes **2.08 → 1.50**, less than half the 3:1 non-text floor.

It also needs four `a2` secondary colours that cycle-79 never specifies. **S1 becomes its own
cycle, after cycle-79 gets a cold review.** It has no dependency on Orbit.

### 5.2 — S3's deviation list (closed — this is what makes the exception legitimate)

§3 justifies setting aside the gate on "nothing left to specify." Review 2 was right that this
was false while deviations existed but were unwritten. The complete list:

1. **The manifest ships exactly ONE row: `w1`.** The other eleven `CAT` entries and their
   `build*` functions are **not transcribed.** This is load-bearing: `orbit-cockpit.html:455`
   still contains the literal `["claude · 5h",87,…]` and `:539` contains `$0.00 free tier
   only`. Transcribing them would put fabricated quota and spend figures into `src/`, under
   the one slice exempt from review.
2. **Strip every fabricated identity claim** (§4.2): `buildWarm`'s `["identity","personal"]`
   row and all `HUE[]`-coloured synthetic multi-identity fills.
3. **Zero the spring's correction velocity when the latch slot changes** — the prototype does
   not do this; without it a discrete goal change overshoots (reproduced: 10.17px, two-thirds
   of the 15px catch radius).
4. **Add `<script>window.KAGE_TOKEN = "__KAGE_TOKEN__";</script>`** — the prototype has no
   such placeholder (`grep -c KAGE_TOKEN` → 0) and S5 needs an authed fetch.
5. **Manifest schema** `w, v, title, size, reaches_network` (`id` dropped — `w1` *is* the id).
   A test asserts each row's `w`/`v` matches `docs/widget-registry.md`, which is the drift
   guard the HARD RULE exists for; the field alone is not.
6. **Decide and record** whether the dev sliders (`gutter`, `pull`, `magnet`, `⇧R`) survive.
   S6 depends on this: a stored px offset encodes `GUTTER` at save time, and `GUTTER` is
   currently live-mutable.

7. **The manifest key `w` must be renamed.** `w` already means *pixel width* in the
   transcription source (`orbit-cockpit.html:371` `todo:{ w:234, …}`, consumed at `:575` by
   `css(w,"width:"+c.w+"px;")`). Revision 4's schema reused `w` for the artifact id, so a
   literal execution either renders `width:w1px` (invalid declaration, dropped, default width)
   or makes the registry-drift test assert `234 === "w1"`. **Corrected schema:**
   `id: "w1", v: 1, title, width, reaches_network` — `width` takes over what `w` meant, `id`
   carries the artifact. Found by cold review 3; revision 4 called this list "closed" and it
   was not.

8. **`buildTodo`'s click handler must go.** `orbit-cockpit.html:416` binds
   `it.done=!it.done; rerenderTodo()`. S5 is read-only against `/kage/today`, which has no
   write path, so verbatim transcription ships a checkbox that visibly flips and silently
   discards the change on the next fetch. **Copy the rails cockpit's treatment verbatim** —
   `cb.disabled = true` plus the title *"From your morning brief (read-only)"*
   (`cockpit.html:1286-1288`) — so the two surfaces agree rather than contradict.

9. **`buildTodo`'s identity colouring is unresolved, not merely unlisted.**
   `orbit-cockpit.html:414` writes `HUE[it.id]` through the `css()` sink §5.4 warns about, and
   `paintRings`/`ringGradient` drives the multi-identity ring §6.2 defers. `/kage/today` returns
   no per-todo identity, so **there is no source for `it.id`.** S5 must state where a segment's
   colour comes from, or render the ring in a single neutral token. Do not transcribe
   `HUE[it.id]` and leave it dangling.

*Revision 4's items 1–6 targeted `buildWarm`, which item 1 deletes anyway. Items 7–9 are in
`buildTodo` — the one widget that actually ships.*

Anything not on this list is verbatim transcription. Anything on it goes through the full
7-step gate.

### 5.3 — S4, specified properly

**Regex** (replacing `webapi.py:913`'s):

```python
_TODO_RE = re.compile(r"^\s*[-*] \[( |x|X)\] (?:(\d{4}-\d{2}-\d{2})\s+(?=\S))?(.+)$")
```

The `(?=\S)` lookahead is deliberate: a bare `- [ ] 2026-09-30` with no text must **not**
produce an empty todo. It falls through and the date string becomes the text.

**Validation.** `datetime.date.fromisoformat()` in a `try/except ValueError`. On failure
(`2026-09-31` — September has 30 days) the line stays a todo with `date: None` and the text is
reconstructed as `"<datestr> <text>"`, because an invalid date is just text.

**`text` loses the date prefix**, and `date` becomes its own field. **This is a visible change
to the shipped rails cockpit**, which renders `t.text` directly at `cockpit.html:1280` — its
todo rows stop showing the date inline. Named here rather than allowed to happen quietly.

**The timezone rule — verified live, not theorised.** The machine is `America/New_York`
(Boston). In JS, `new Date("2026-09-30")` parses as **UTC midnight**:

```
new Date("2026-09-30")  -> Tue Sep 29 2026   getDate() = 29
new Date(2026, 8, 30)   -> Wed Sep 30 2026   getDate() = 30
```

And it corrupts the whole rolling window, not one label:

```
window from UTC-parsed   : 29 30  1  2  3  4  5
window from local-parsed : 30  1  2  3  4  5  6
```

**Rule: W1 must never call `new Date(isoString)`.** Split on `-` and use
`new Date(y, m-1, d)`. "Today" is derived the same way. The *backend* is already correct —
`webapi.py` has 13 `.astimezone()` calls and `warm_producers.produce_timezone` already emits
`EDT` from `macos-tz` — so this is purely a client-side parsing rule.

**Undated is the destination question, and undated is 100% of today's real data.**
cycle-79 §5.3 recorded that the "Other" zone was never built. **Rule: an undated todo goes to
the Today zone, never to Pending-from-before**, and that is a testable assertion, not prose.

**Two existing test files must be updated** — neither was named before:
`tests/test_webapi.py:1301` pins the exact todo dict, and `tests/test_cockpit_morning_brief.py`
(140 lines, real browser, 4 tests) exercises this path.

### 5.4 — S5's untrusted-input enumeration

`/kage/today` returns **three** fields, not one. Review 2 was right that "escape the todo
text" was incomplete:

| field | source | trust |
|---|---|---|
| `todos[].text` | `~/.kage/state/morning/<identity>.md` | file on disk — escape |
| `events[]` | Calendar.app via the calendar arm | **untrusted** — accepts invitations from arbitrary senders |
| `brief` | the file's non-todo remainder | **untrusted**, and rendered through `renderMarkdown` → `.innerHTML` in the rails cockpit (`cockpit.html:1258`). `tests/test_cockpit_morning_brief.py:14`'s fixture literally contains `<img src=x onerror=…>` |

**S5 renders `todos` only.** It does **not** render `brief` or `events` — porting
`renderMarkdown` (~250 lines) is not in this cycle. Stated so a later slice cannot assume it
was handled.

Orbit's `e(tag, cls, text)` helper uses `textContent`, which is already safe. Say that
explicitly in the slice: `grep -c escapeHtml docs/mockups/orbit-cockpit.html` → **0**, and a
reviewer will otherwise read that as a gap rather than as a different, equally valid sink.
**Do not reach for `css(n,s)` (`orbit-cockpit.html:326`, `style.cssText +=`) with any
file-derived value** — that is a CSS-injection sink the moment its input stops being internal.

### 5.5 — S6, specified properly

**The geometry bug is real** (review 1's F6): positions persist as viewport fractions while
latch geometry is absolute px (`GUTTER=12`, `audit` is 296px wide), so a cluster saved at one
window size reopens un-latched.

**Fix:** a cluster's **lead** persists as a fraction; every other member persists as a **px
offset from the lead**, recomputed from live DOM geometry on every `save()` — not carried
forward from stored values. Un-clustered widgets stay fractions.

**Load-time clamp — the case review 2 found has no oracle.** Rigid-body clamping currently
exists only inside `beginMove`'s `paint()`; `render()` has none. A 3-member cluster spanning
850px saved at 1920 and reopened at 1120 puts members off-screen with no recovery. `render()`
must clamp the reconstructed cluster's bounding box, **reusing `beginMove`'s rule rather than
a second copy of it**.

**The loader must validate — `localStorage` reduced the write-path risk, it did not remove
the validation duty.** The prototype's only check is `Array.isArray`. Required:

- **Drop entries whose `kind` is not in the manifest from `layout` itself, not just from
  render.** The prototype skips unknown kinds at paint time (`if(!CAT[p.kind]) return;`) but
  leaves them in the array, where they still participate in `leadOf()`. A phantom leftmost
  member becomes the cluster's lead, so `isLead()` is false for every *visible* member and
  **the whole cluster silently becomes undraggable.** Reachable the first time a widget id
  changes between versions.
- **Require finite numeric `x`/`y`** — a missing `x` currently yields `left:NaN%`, the
  declaration is dropped, and the widget renders at its default position with no warning.
- **Bump the key to `kage.orbit.layout.v3`** — S6 changes the schema and the prototype is
  already on `.v2`.
- **Surface a visible notice when `save()` throws.** The prototype's `catch(err){}` means a
  full origin quota stops persisting layout with zero signal — the silent-failure class
  Cycle 37 exists to close.

**The two-size round-trip test needs both assertions**, or it has no oracle and will be
written to match whatever the implementation does: (i) the gutter is exactly `GUTTER` after
round-trip, and (ii) no member has `left < 0` or `left + width > fieldWidth`.

### 5.6 — On `reaches_network`

Declared in the manifest with a fail-closed *default* (absent ⇒ treated as reaching the
network), but **nothing consumes it yet**, so this cycle claims no enforcement and carries no
security-critical tag. It is a schema decision so later widgets inherit the field.

For W1 the value is `false`, and the **derivation matters because review 2 showed the obvious
one is wrong**: `arm_reaches_network('calendar')` does return `False`, but it returns `False`
for *every* name including nonexistent ones (§4.5), so it is not evidence. The real basis is
that the calendar arm is dispatched through `_call_arm_shell` (osascript), which opens no
socket. **Inspection of the handler, not the function's say-so.**

## 6 — What is NOT decided

1. **Whether the brief is the right store for todos at all.** S4 bolts a date onto a
   hand-authored *briefing document*. Nothing in `src/` or `scripts/` writes it (verified:
   `grep -rn "state/morning" src scripts` → zero hits); Scout writes a *digest*, a different
   artifact. A real task store is a later, larger decision. S4 is deliberately the smallest
   change that makes W1 honest, not the right long-term answer.
2. **W1's multi-identity ring has no data source.** The ring colours segments by identity,
   implying several identities on one day; storage is one file *per* identity and the cockpit
   renders one. **W1v1 ships single-identity segments.** The multi-colour ring may be the
   wrong design rather than an unbuilt one.
3. **No project axis.** `cockpit.html:1201-1218`'s own fixtures carry per-*project* todos;
   W1's zones have no project dimension.
4. **Where cockpit layout state lives long-term** (§0). `localStorage` means it is
   per-browser, not per-identity, and does not survive a different machine — an accepted
   limitation, not a solution.
5. **Whether Orbit replaces the rails** — unanswerable this cycle, see §2.
6. **The wallpaper.** Parked.
7. **Widgets may overlap.** By decision; no repulsion.
8. **Rearranging within a cluster** is impossible by construction — a non-lead drag always
   detaches.
9. **The name.** Chirag said "workbench" for the surface, which is used in this doc's title.
   I still recommend *latching* for the mechanic and *magnetism* for the pull. The code
   currently uses all three plus "cockpit"; not yet reconciled.
10. **Keyboard access.** Widgets are drag-only; only the listening button is focusable.
    CLAUDE.md lists accessibility under "not lazy about," so this is a gap, not a choice.

## 7 — Definition of done

Each item is checkable by running something.

- [x] **A second independent cold review of revision 2** before any code
- [x] S1–S6 through the 7-step gate, **except S3** (logged exception, §3) — cloud plans →
      local writes → cloud reviews → cloud plans tests → local writes tests → cloud reviews →
      local runs
- [ ] Subagent cold review on **S1** (identity signal) and **S5** (first untrusted content in
      Orbit) in addition to cloud-inline
- [ ] One consolidated whole-feature review before the PR — **covered S2–S5 only; S6 is unreviewed**
- [x] Mistake-log entry per correction on S1/S2/S4/S5/S6 via
      `kage remember --project kage-corrections`, each containing an explicit `Pattern:` line
- [x] `uv run pytest -q` all-pass **and** `uvx ruff@0.16.2 check src/kage` clean
- [x] **Doc-count sync**, named as its own step because `tests/test_docs_current.py` enforces
      three separate things: `test_claude_md_test_totals_match_reality`,
      `test_readme_test_totals_match_reality`, and `test_every_test_file_appears_in_readme`.
      A new `tests/test_cockpit_orbit.py` reds the suite until README's tree and both doc
      counts are updated.
- [x] Browser tests use **bare `playwright`, never `pytest-playwright`** — the plugin's
      session-scoped fixtures leave an asyncio loop running and broke 70 unrelated tests
      (Cycle 57). Run the new browser test **ahead of** the `asyncio.run()` tests, per the
      FULL-SUITE VERIFICATION RULE, and then run the full suite.
- [ ] Browser coverage for: latch lands at exactly one gutter · cluster drag is rigid at a
      viewport edge · **layout round-trips at two different viewport sizes** (§5)
- [x] **A live check under `kage serve`, not just `:8787`** — the prototype is served with no
      CSP at all, so anything quietly needing a remote resource works there and fails in
      production
- [ ] **`backdrop-filter` profiled** with the real widget count before glass is committed to — **never run**
      (every widget carries `blur(13px)`; the boot adds two more layers)
- [x] Decide and record whether S3 keeps or strips the prototype's dev sliders
      (`gutter`, `pull`, `magnet`, `⇧R` reset)
- [x] `docs/widget-registry.md`: `w2` row present; a line noting `w` means "versioned cockpit
      artifact," not literally "widget"
- [x] `cockpit-ui` skill: either every number in it recomputed and confirmed unchanged, **or
      the diff named** — not "updated with whatever this proves wrong"

## 8 — Risks

- **S1 is riskier than it looks.** It changes a security-relevant signal on the *shipped*
  cockpit, sourced from a pitch (cycle-79) that still has zero cold reviews. If its contrast
  or CVD tables do not reproduce, S1 stops and cycle-79 gets reviewed first.
- **S3 is ~700 lines and local truncates at ~140 output lines per completion.** Even as
  transcription it needs ≥6 dispatches at natural boundaries (spring, latch geometry, cluster
  rules, drawer, boot, widget render).
- **S5 is where Orbit stops being safe by absence.** First untrusted content on the surface;
  it is the slice most likely to introduce an escape-before-render gap.
- **Scope, honestly.** Review 1 called six slices overscoped against Cycle 48 (re-cut twice)
  and Cycle 66 (four slices, five review passes). This is still six, but S3 is transcription
  and three others are one-function changes. **If it bites, cut S6 and S4** — W1 mounted
  read-only with no dates and no persistence is still the mount that §1 says is missing.
  **Do not cut S5**: revision 1's fallback cut it, which would have left an empty workbench
  and the original problem intact.

## 9 — What review 1 changed

| # | Finding | Disposition |
|---|---|---|
| F1 | Orbit has no chat/agent/identity surface, unstated | **Fixed** — new §2, and §6.2 withdrawn as unanswerable |
| F2 | 5 of 10 widget→endpoint mappings wrong; `limits` would ship a forbidden quota claim | **Revision 2 said "dissolved." Review 2 proved that overstated** — S3 never said *one row*, and the `87` literal is still in the transcription source. **Now genuinely closed** by §5.2 item 1. |
| F3 | S1 manifest omitted the mandatory `v` field | **Partial in revision 2** — the field existed but nothing bound it to the registry, which is the whole point of the rule. **Now closed**: `id` dropped, and a test asserts each row's `w`/`v` against `docs/widget-registry.md`. |
| F4 | `reaches_network` had no consumer, so "fail-closed" was unenforceable | **Fixed** — tag dropped, enforcement not claimed, schema kept |
| F5 | write path: no size cap, no `do_PUT`, no `kind` allowlist | **Revision 2 said "dissolved." Overstated** — the server risk is gone, the *validation duty* is not. **Reduced, not dissolved**; §5.5 now specifies the validated loader. |
| F6 | viewport fractions destroy latch geometry | **Fixed** — lead-relative px offsets + two-size round-trip test |
| F7 | palette divergence on an identity signal | **Fixed** — S1 lands it in both surfaces |
| F8 | invariant-enumeration claim was false, twice | **Fixed** — §4 enumerates honestly |
| F9 | S4 was structurally transcription | **Fixed** — approved and logged, §3 |
| F10 | missing work (`_serve_index`, doc-count sync, tests, arms consumer, dev sliders, CSP check) | **Fixed** — S2 added; four new DoD items; `arms` dropped with the scope cut |
| F11 | §8's fallback cut the cycle's own reason #1 | **Fixed** — inverted, with the reasoning stated |
| F12 | S2-blocked vs slice order incoherent | **Fixed** — explicit execution order; the blocker itself is gone |
| F13 | overscoped | **Partly fixed** — scope cut; §8 keeps the honest caveat |
| F14 | §3 overstated cycle-79 being "wrong" | **Fixed** in both this doc and the registry row |
| F15 | two DoD items unfalsifiable | **Fixed** — both restated as checkable |
| F16 | FULL-SUITE item omitted the constraint that matters | **Fixed** — bare `playwright`, ordering named |
| F17 | `w2` complies; objection is taste | **Accepted** — `w2` kept, registry gains a clarifying line |
| F18 | keyboard access; profile `backdrop-filter` | **Recorded** — §6.10 and a DoD item |
| — | Spring math is *structurally* frame-rate independent, not just measured | **Adopted** — the exactness argument replaces the 2×10⁻¹⁴ measurement |
| — | "ZERO overshoot" is conditionally false (10px reproduced on a discrete goal change) | **Accepted** — D7 should say *no oscillation, at most one zero crossing*; S3 zeroes velocity on a slot change |

## 10 — What review 2 changed

Review 2 verified revision 2's claims against the real files rather than crediting them. Four
of my own statements were false; three findings were build-blocking.

| Finding | Disposition |
|---|---|
| S3 would transcribe fabricated quota/spend (`87`, `$0.00`) into `src/` | **Fixed** — §5.2 item 1: exactly one manifest row |
| Prototype hardcodes `identity: personal` and colours synthetic cross-identity data; §4.2 was false | **Fixed** — §4.2 corrected, §5.2 item 2 strips it |
| Undated todos have no destination, and undated is 100% of real data | **Fixed** — §5.3: undated ⇒ Today zone, as a testable assertion |
| S4 mis-tagged mechanical: breaks a pinned test, no date validation, UTC off-by-one, silent change to rails, bare-date case | **Fixed** — §5.3 is a full spec; re-tagged **complex**. **S4 is kept, not cut** — Chirag confirmed dates are required. |
| S1 unexecutable: no `a2` values, wrong site list, light-theme `school` regresses 2.08 → 1.50 | **Moved out of the cycle** — §5.1 |
| `arm_reaches_network` is fail-open; "a fact about the arm" was an assumption | **Fixed** in §4.5 and §5.6; **the bug itself logged to `docs/backlog.md`** and the `cockpit-ui` skill corrected |
| `localStorage` "dissolved" F5; stale `kind` silently makes a cluster undraggable via `leadOf()` | **Fixed** — §5.5 validated loader |
| F6's fix had no load-time clamp and the two-size test had no oracle | **Fixed** — §5.5 names both assertions |
| §3's "nothing left to specify" was false while deviations were unwritten | **Fixed** — §5.2 is the closed list |
| S5's untrusted-input enumeration missed `events` and `brief` | **Fixed** — §5.4 enumerates all three and states S5 renders only `todos` |
| S2 missed the CSP header and the `KAGE_TOKEN` placeholder | **Fixed** — §4.1 and §5.2 item 4 |
| "at most one zero crossing" still wrong across goal changes (7 reproduced) | **Fixed** — corrected to *per fixed goal*; `RELEASE` does that work |
| §1 claimed the prototype comment still overstates the property | **False, and mine** — it had been corrected in the same batch. Fixed. |
| §0's "nine of twelve" (12−9=3, not 1) | **False, and mine.** Fixed — exactly one widget ships. |
| §6.1's `grep "state/morning"` is a broken instrument (path is constructed) | **Accepted** — conclusion holds, evidence swapped for `grep -rn morning src scripts` |
| Sequencing put the one unreviewed, production-touching, gate-blocked slice first | **Fixed** — S1 moved out; order is S2 → S3 → S4 → S5 → S6 |

**Verified clean by review 2 and left alone:** §2's "what Orbit is NOT", the 38 `escapeHtml`
count, D9's 15/31/48 and its 2.07 hysteresis ratio, D12's single code path for pointer and
two-finger, F14's softened cycle-79 framing, and F1/F7/F8/F10/F11/F15/F16/F17/F18.

## 11 — What building S2 and S4 actually taught

Written after execution, not before. **Five** corrections were logged to `kage-corrections`
during the build (`grep -rl "cycle-80" ~/.kage/memory/` → 5); **two of the five were cloud's
fault, not local's**, and all four are about *how a spec is written*, which makes them
directly load-bearing for S3, S5 and S6.

*Revision 4 first said "three ... two of the three." Cold review 3 counted the notes and found
four. A section about miscounting that miscounts is worth leaving visible rather than quietly
correcting.*

### 11.1 — Spec defects that produced dangerous output

1. **A spec that says "preserve this literal" without including the literal invites
   fabrication.** S2's first dispatch told local to keep the CSP string "verbatim" — a string
   local had never been shown. It invented a plausible one containing
   `script-src 'self' https://cdn.example.com`, which would have opened the exact hole
   invariant §4.1 exists to close, in the one file where that matters most. **Rule for the
   remaining slices: paste every security-relevant constant into the dispatch, or restructure
   so it is never re-emitted.**
2. **Local reproduces bodies more reliably than signatures.** Given an example test to copy,
   it reproduced the body faithfully and dropped the `monkeypatch` parameter, producing a
   `NameError` rather than a failing assertion. **Rule: state a required signature as its own
   numbered requirement, never leave it implicit in an example.**
3. **A spec asking for a positive and a negative assertion about one response must mandate a
   single read.** Local wrote four tests calling `response.read()` twice; the second call
   returns empty, so every negative assertion became unfalsifiable. Same class as Cycle 62's
   returncode-only junk, through a different door.

### 11.2 — A test can name a guard and not test it

The sharpest finding, and cloud's error. A test specified as *"proves the `(?=\S)` lookahead
prevents an entry with empty text"* **still passed with the lookahead deleted**. The chosen
input had no trailing whitespace, and the neighbouring `\s+` already rejected that case alone.
The lookahead actually guards `- [ ] 2026-09-30` followed by *two or more spaces*, where
without it the entry comes out as `date=2026-09-30, text=''`.

**New DoD requirement, applying to S3/S5/S6: every test written to prove a specific guard is
mutation-tested by deleting that guard alone.** If the test still passes, the input is being
handled by something else and the guard is untested. Choosing the input requires diffing what
matches with and without the guard — not picking an example that merely looks related.

### 11.3 — "Mechanical" was wrong once, so the remaining tags are suspect

S4 was tagged mechanical in revision 2, re-tagged complex in revision 3 on review 2's
argument, and execution proved *even that* understated it: it needed a full regex spec, a
validation rule, a text-reconstruction rule, an existing pinned test updated, and a
mutation-derived fifth test that could not be specified correctly without first running the
mutation.

**S5 and S6 are therefore re-tagged complex.** The prior tags were assigned by the same
judgement that got S4 wrong twice, and neither is a one-function change:
S5 carries S4's still-unenforced timezone rule plus the first untrusted content on the
surface; S6 is three distinct behaviours (validated loader, load-time clamp, two-size oracle).

### 11.4 — The doc-count sync has a trap the DoD did not name

Adding 9 tests moved the AST count 1591 → 1600 and reddened two tests, as predicted. What was
**not** predicted: `test_claude_md_test_totals_match_reality` uses `re.search`, which matches
only the **first** occurrence, while `CLAUDE.md` contains **five** (`grep -c` → 5). **Three**
sit inside historical per-cycle paragraphs — Cycle 75's (line 57), Cycle 74's (line 105) and
**Cycle 67's at 1573** (line 164, which revision 4 failed to name) — and **must not be
updated**, the same rule the release ritual states for per-cycle version numbers. A first pass
updated the wrong set and had to be reverted.

**And the amendment itself was insufficient.** It said to update the count, but the two
current occurrences sit inside parentheticals that *explain* the count using other numbers.
Updating 1591→1600 while leaving "collected count of 1601" and "the entire 1591-vs-1601 gap"
made CLAUDE.md assert a gap of 1 and a gap of 10 in one sentence — a
`feedback_stale_copy_grep_after_doc_edits` violation, caught by cold review 3, now fixed to
1610 / 1600-vs-1610. **Amended rule: update the count AND every number in the sentence that
explains it, then grep every old number the batch touched.**

**DoD amendment: the doc-count step updates the first occurrence and the
"Current implemented surface" line only, and leaves every per-cycle historical count alone.**
Verify with `grep -n "tests across" CLAUDE.md` and read each hit before editing it.

### 11.5 — Current measured state

```
1605 passed, 5 xfailed, 0 failed        (was 1596 / 5 / 0 before this cycle)
AST def test_*: 1600 across 41 files    (was 1591; no new test FILES, so the README
                                         tree check never fired)
ruff check src/kage: All checks passed
src/ diff: serve.py +16/-5, webapi.py +17/-4
```

### 11.6 — I shipped §11.2's own failure class in the same batch that documented it

Cold review 3 mutation-tested all five S4 tests. **Three bite. Two do not.**

| mutation | test that fails |
|---|---|
| delete `(?=\S)` | `..._stamp_followed_only_by_spaces_is_not_a_stamp` ✅ |
| delete the `try/except ValueError` | `..._treats_an_impossible_day_as_plain_text` ✅ |
| `\d{4}-\d{2}-\d{2}` → `\d{4}` | `..._parses_a_dated_entry` ✅ |

The two survivors are named for guards they do not test:

- **`test_get_today_text_beginning_with_a_number_is_not_a_stamp`** survives the `\d{4}`
  loosening. Reproduced: the stamp `2026` *is* extracted, `fromisoformat("2026")` raises, and
  the reconstruction `f"{date_str} {text}"` rebuilds `'2026 was a long year'` **byte-identically**.
  The test proves the output is the same either way — not that a bare year is rejected.
- **`test_get_today_entry_that_is_only_a_stamp_keeps_its_text`** survives lookahead deletion
  (the correction note says so), and survives `\s+`→`\s*` and `(.+)`→`(.*)` individually.

This is the exact defect §11.2 describes, committed in the same batch as §11.2, by the session
that wrote §11.2. The rule was not enough on its own: **stating a mutation-testing requirement
is not the same as running it, and it has to run before the batch is called done, not after.**

**Fixed 2026-09-28**, before anything was committed. Both were renamed to what they actually
assert — `test_get_today_text_remains_unchanged_without_stamp` and
`test_get_today_entry_retains_original_text` — with docstrings that claim an outcome rather
than a mechanism. The assertions were already correct; only the names over-claimed. Renaming
is honest; leaving names that promise a guard the test cannot detect is not.

### 11.7 — S3's real failure mode, and the guard it needs

§3 justifies the transcription exception on "the remaining failure mode is mechanical
delivery." Cold review 3 pointed out that this is an argument **for** a mechanical check, not
for skipping one — and measured the actual size: the `<script>` block is **802 lines**, against
local's ~140-line output ceiling.

One unshown constant produced a fabricated CSP with `https://cdn.example.com`. The S3 analogue
is silent, plausible drift in numbers that look correct at any value:
`SNAP_2D=15, RELEASE=31, NEAR=48` (line 304), `HALFLIFE=0.065` (305), `GUTTER=12` (324),
`y=2*Math.LN2/halflife` (319). The DoD's "latch lands at exactly one gutter" catches `GUTTER`
and **nothing catches the rest**. Review-by-eye over 700 lines is precisely the instrument that
already failed on one line.

**New DoD requirement:** after each S3 dispatch, diff the transcribed region against the
prototype mechanically —
`diff <(sed -n 'A,Bp' docs/mockups/orbit-cockpit.html) <(sed -n 'C,Dp' src/kage/static/orbit.html)`
— and require every difference to be an item on the §5.2 list. Plus a test asserting the six
numeric constants **by value**. Without one of those two, the exception's own justification
does not hold.

### 11.8 — Scope, restated because §8's fallback is stale

§8 said "if it bites, cut S6 and S4." **S4 is built**, so that fallback no longer parses.

Live position: S2 and S4 built and green but **uncommitted**; S3, S5, S6 unbuilt. S3 is an
802-line transcription needing ≥6 dispatches plus a mechanical diff each; S5 is the cycle's
only security-critical slice and is **still not specified to §5.3's standard** (its timezone
rule is prose with no named function and no test, and §6.2's ring-colour source is unanswered);
S6 is three behaviours but is the best-specified of the three.

**Current fallback: finish S3 + S5, cut S6.** Layout persistence is the one piece whose absence
leaves a working surface rather than a broken or dishonest one.

### 11.9 — A fifth correction, and the rule that would have prevented it

Fixing cold review 3's findings produced one more. Asked to insert a three-line validation
check into `run()`, and handed the whole current body with "everything else stays byte for
byte identical," local inserted the check correctly and **deleted two adjacent lines it was
never asked to touch** — `server = ThreadingHTTPServer(...)` and `bound_port = ...`. The
result referenced `bound_port` and `server` after removing both, so `kage serve` would have
raised `NameError` at start-up and never bound a port.

The `_serve_index` half of the same dispatch was correct, including reproducing the long CSP
string exactly — so this is not general infidelity. It is specific to **being handed a long
body to reproduce**.

**Rule: never ask local to re-emit an existing body in order to insert something into it.**
The re-emission is the risk and it buys nothing. Ask for the new block alone plus a named
anchor, and let cloud do the insertion with a uniqueness assert. The re-dispatch did exactly
that and came back correct first time, three lines, nothing else touched.

This also sharpens §11.7: if a 17-line reproduction loses two lines, the case for a
**mechanical diff** on S3's 802-line transcription is not theoretical.

### 11.10 — S3 did not need the transcription exception at all

The exception in §3 was granted on the premise that local would have to **re-emit** 802 lines.
It never had to. The prototype is a complete, working, tested file; porting it is a **copy**
plus an enumerated set of deviations.

```
cp docs/mockups/orbit-cockpit.html src/kage/static/orbit.html
```

Nothing re-emits anything, so the failure mode §11.7 warned about — silent drift in
`HALFLIFE`, `SNAP_2D`, the spring coefficient — **cannot occur**. The mechanical diff stops
being a safety net and becomes an exact proof: 11 hunks, every one an enumerated deviation.

The deviations split cleanly, and only the second kind is code anyone authored:

- **Deletions and renames** (items 1, 5, 6, 10) — 11 widget builders, 11 catalogue rows, the
  `DEFAULTS` list, the dev sliders, the `w`→`width` rename, and `rerenderTodo` once item 8
  removed its only caller. Deleting is not authoring, and each was anchor-asserted.
- **New behaviour** (items 3, 8) — the spring-velocity reset and the read-only row. These went
  through the **full 7-step gate**, local authoring, no exception used.

**So the exception was never exercised, and should not have been requested.** The right
question was not "how do we let local retype 800 lines safely" but "why is anything retyping
them." That is ponytail rung 1 — *does this need to be built at all* — applied to a process
step rather than to code.

**Item 6 decided:** the dev sliders (`gutter`, `pull`, `magnet`) **do not ship.** They are
development affordances, and shipping live tuning controls on a production surface is wrong.
This also resolves a dependency cold review 3 flagged: with the sliders gone `GUTTER` is a
constant, so S6's stored pixel offsets can no longer encode a gutter that changed after the
save.

**Item 9 remains open and is S5's**, unchanged: `buildTodo` still colours by `HUE[it.id]`, and
`/kage/today` supplies no per-todo identity. S5 must name the colour source or render a single
neutral token. It is not dangling silently — it is recorded here and in §6.2.

**One more correction, the sixth:** local twice produced `slot !== null && held !== null` for
the velocity-reset guard, which drops exactly the two transitions that matter — acquiring a
latch and releasing one. An explicit five-row acceptance table did not fix it. What fixed it
was removing the opportunity: restating the requirement so both operands are strings that are
never null, leaving one comparison with nothing to guard. **Do not ask local to write a
null-safe comparison; ask it to compare two values that cannot be null.**

### 11.11 — Mutation testing found the one branch three review passes missed

S5's seven mutations were designed against the code as written. Six were detected
immediately. **M7 — deleting `bucket`'s overdue branch, the two lines that make a task dated
in the past land on today rather than falling outside the visible week — survived, and
survived legitimately.** Nothing in the suite exercised it: the timezone test uses a
*tomorrow*-dated task, so the past-dated path was never entered.

Three cloud review passes, a green suite and a clean lint had all read past it. The fix was
to add `test_orbit_w1_surfaces_an_overdue_task_on_today` (a task dated three days ago must
bucket to 0, count in today's ring, and sit in the today zone), after which all 7 bite.

**The generalisable shape, which is worth more than the fix:** the branch most likely to be
untested is the one that exists to stop something *disappearing*. Its absence raises no
exception, returns no wrong-looking value and renders no broken pixel — it produces a missing
row nobody counted. Every other mutation in this batch changed something a reader could see.

**A second, uncomfortable finding about the instrument itself.** M7's first run also printed
`SURVIVED`, for an entirely different reason: the harness pointed it at a test that could not
have covered it. That is *indistinguishable at the terminal* from the real gap. Two anchors
in the same harness were separately wrong, and those failed honestly (`ANCHOR NOT UNIQUE
(0)`) only because the uniqueness assert was in place. So:

> **A `SURVIVED` verdict has two causes — a real coverage gap, and a mis-targeted test id —
> and they look identical. Before believing one, confirm the named test actually reaches the
> mutated line.**

This is the same class as `[[feedback_validate_the_instrument_before_diagnosing]]`, one level
up: the harness here *was* validated against a planted failure (and correctly saw it), and
was still wrong about a specific row. Validating that an instrument can detect *something* is
not validating that it is pointed at the right thing.

### 11.12 — Item 9 closed: the ring's colour source is the path, not a field

§6.2 and item 9 asked where a ring segment's identity comes from, given `/kage/today` returns
no per-todo identity. **Answer: the file path already carries it.** The brief lives at
`~/.kage/state/morning/<identity>.md`, and `_read_morning_brief` resolves that path from the
requested identity — so every todo in the response belongs to that identity, by construction.
The colour is `HUE[IDENTITY]`, resolved from Orbit's own hardcoded `personal` (§4.2's stated
limitation, unchanged), never from a response field.

Two things this buys beyond closing the item:

1. **It removes a CSS-injection sink before it existed.** The prototype wrote
   `css(box, "background:" + HUE[it.id] + ";")`, and `css()` appends to `style.cssText`. The
   moment `it.id` came from a file, that line would have been a sink. Keying on a hardcoded
   constant means the untrusted path never touches it — and a static test now asserts
   `HUE[it.` appears nowhere in the file.
2. **`ringGradient`/`paintRings` keep their multi-segment machinery** and simply render one
   segment today. §6.2's real question — whether Orbit reads more than one identity at once —
   is untouched and still unanswered, which is the honest state.

`paintRings` also lost three lines that recomputed day 0 from `it.zone`/`it.id`. Those fields
do not exist on a fetched todo, so the code would have written `t0[undefined]`. Deleting them
was required for correctness, not tidiness — the loader now computes all seven days in one
pass.

**Known cost — and the recalled number was wrong, so it was measured.** The first draft of
this section, and the comment in the code, both said `/kage/today` costs ~14s because it
calls the calendar arm. **Measured live 2026-09-29: 0.00s.** The arm is not configured on
this machine at all — `runtime.config.data` has no `arms` key, the same absence behind the
`arm_reaches_network` fail-open logged in `docs/backlog.md` — so `_call_arm` fails fast and
`events` comes back empty. The ~14s figure is real but *conditional*: it is what a
**configured** calendar arm measures (CLAUDE.md, Cycle 48's health-timeout fix). Both the
doc and the comment now state both numbers and which condition selects which. The
architectural choice is unchanged and still right — the fetch does not block the boot
animation, and `LOADSTATE` keeps a distinct `loading…` rather than sharing the empty state —
but it is now justified by a cost that *can* be 14s, not one that is.

A `?fields=todos` parameter would remove the conditional cost entirely and is out of scope.

**What the real data exercises, and what it does not.** The live brief holds **5 real todos,
all with `date: null`** — so every one buckets to day 0 and lands in the today zone, and
today's ring renders 5 segments in personal's blue. **S4's date format is therefore shipped
but not yet exercised by any real entry**; the dated, overdue and pending paths exist only in
tests until something writes a stamped line into the brief. Recorded so a later session does
not read "dates work" as "dates are in use."

### 11.13 — The pre-commit cold review, and the rule that should have caught its top finding

Run 2026-09-29, before committing S2–S5. **It could not be an independent context** — the
subagent spawn was blocked by a tool-level safety classifier for the rest of that session, so
the pass was cloud-inline: cold on the code (local wrote it), **warm on the design** (cloud
wrote the spec). Recorded rather than glossed, because it is exactly the weaker of the two
review shapes CLAUDE.md distinguishes. To compensate, the pass *executed* instead of reading
where it could, per `[[feedback_execution_beats_reading_in_review]]`.

**F1 (CONFIRMED, fixed) — S4 silently dropped date information from the *shipped* cockpit.**
`_read_morning_brief` now lifts a `YYYY-MM-DD` prefix out of `text` into a new `date` field.
`/kage/today` has exactly two consumers, and `cockpit.html:1288` rendered `t.text` and
`t.source` — **never `t.date`**. So `- [ ] 2026-09-30 5100 problem set` displayed as
`2026-09-30 5100 problem set` before S4 and as `5100 problem set` after, with the date
nowhere. Latent only because the live brief holds zero dated entries (§11.12).

**This is an INVARIANT ENUMERATION RULE failure, and the rule did not fire because nobody
recognised the invariant.** That rule exists for exactly this: a cycle changing something
multiple call sites depend on must paste the enumerated consumer list into the pitch, and the
reviewer must re-run the grep. It has always been applied to *functions* — write sites, gate
sites, audit sites. **A response dict's field layout is the same kind of invariant**, and S4's
pitch never listed who reads it. One `grep -rn "kage/today" src tests` would have produced
both consumers in under a second.

> **Generalisation worth carrying: an invariant is not only a function. Any shape more than
> one site agrees on — a JSON field set, an audit record's keys, a config key's value
> domain — gets the same enumerate-then-re-grep treatment.**

Fixed in `cockpit.html` by reconstructing the display value inline, which restores the exact
pre-S4 rendering with no new element and no styling decision — deliberate, since no screen
was available to judge a styled date chip against. Guarded by
`test_morning_brief_keeps_a_dated_todos_date_visible`, **mutation-verified in both
directions**: it passes with the fix, fails with the fix reverted, passes again restored.
A styled date treatment remains available later and would need alternates per
`[[feedback_never_show_one_render]]`.

**F2 (CONFIRMED, comment corrected) — the layout loader's comment promised a guarantee the
code does not give.** It read *"corrupt or blocked storage — fall back, never crash the
cockpit."* `load()` validates only `Array.isArray(p)`; entry shapes are unchecked, so
`JSON.parse("[null]")` is valid JSON, passes that check, and then `render()` evaluates
`p.kind` on `null` and throws — blank field, no widgets. Not attacker-reachable (same-origin,
token-gated, and this file has **no markup sink at all**), so the realistic trigger is
hand-editing or a future schema change. **Same class as the `arm_reaches_network`
"fail-closed" claim already corrected in the `cockpit-ui` skill: a confidently wrong comment
is worse than no comment, because it stops the next reader looking.** The comment now states
what the catch actually covers and points at S6.

Also corrected mid-review: a first reading claimed a bad `p.x` would crash on `.toFixed`. It
does not — `NaN.toFixed(3)` returns `"NaN"`, CSS discards the declaration, and the widget
renders at the container origin. Degraded, not fatal. Recorded because the wrong version was
the more alarming one.

**F3 (CONFIRMED weakness, recorded not "fixed") — the four new static tests are tripwires,
not proofs.** They pin *spellings*: `new Date(s)` and `new Date(t.date)` are asserted absent,
but `new Date(t["date"])` would pass; `.innerHTML` is checked while `insertAdjacentHTML`,
`outerHTML` and `document.write` are not (verified absent today — the test would not catch
them arriving); and the load-state test asserts four literals *exist*, which unreachable dead
code would satisfy. **The browser tests are the real proofs.** This is §11.2's own lesson
recurring inside the cycle that documented it, which is the point worth keeping: naming a
guard in a test is not testing it, and a substring test over a 1,147-line HTML file is the
weakest form of that.

**Verified sound, by execution or exhaustive grep:**

- **Zero markup or script sinks in 1,147 lines.** One `setAttribute`, `aria-label`, from a
  catalogue constant. No `innerHTML`/`outerHTML`/`insertAdjacentHTML`/`document.write`/
  `eval`/`new Function`/`href=`/`src=`.
- `it.text` reaches the DOM at **one** site, `createTextNode`. `it.done` is consumed only as
  a boolean, never interpolated. `it.date` is regex-validated before use. All four `css()`
  sites take hardcoded constants or `localStorage` floats — no response value reaches
  `style.cssText`.
- **S2 cannot traverse.** `filename` is one of two literals; config *selects*, never
  *constructs*. CSP and token substitution apply on both branches. The 404 names the
  filename, not the config value, so arbitrary config text is never reflected into a response.
- **S4's regex has no ReDoS** — fixed-length `\d{4}` groups, a single optional group (`?`, at
  most two paths), no nested quantifiers over a shared class. And no text loss on an invalid
  date: `fromisoformat` raises and the prefix is put back.

**The DST boundary — was flagged unverified, now measured.** The review could not run its
harness. It has since been run: `scripts/probes/probe_orbit_dst_window.js`, which **extracts
the real functions out of `orbit.html`** rather than testing a retyped copy, discovers the
actual transitions from the tz database instead of hardcoding them, freezes wall-clock `now`
to every day from −8 to +1 around each one (so the transition lands at every position in the
window), and checks each window against an independently computed, noon-anchored expectation.
43 windows, ~1,247 assertions.

**Result: clean in all 10 zones tried** — `America/New_York` (this machine), `America/Santiago`
(inverted southern DST), `America/St_Johns` (−3:30), `UTC`, `Europe/Dublin`, `Asia/Kolkata`,
`Australia/Lord_Howe` (a **30-minute** DST shift), `Pacific/Chatham` (+12:45), `Pacific/Apia`
and `Antarctica/Troll`.

**Two things about the probe matter more than the clean result.**

First, it carries a **positive control**: it runs the same battery against a deliberately
UTC-parsing `parseYMD` and refuses to report success unless that control *fails*. It fired
with **817 failures** in every western zone. Without it, a clean run would prove only that
the probe ran.

Second — and this is the part worth keeping — **the first version of the control was wrong in
a way that looked right.** In `UTC`, `Asia/Kolkata`, `Lord_Howe`, `Chatham` and `Apia` the
control reported **zero** failures, and the probe correctly declared itself blind and refused
to print a verdict. But "blind" was the wrong diagnosis: the UTC-parse bug can only manifest
**west of Greenwich**, because `new Date("Y-M-D")` is UTC midnight, which at a negative offset
lands on the *previous* local date and at a non-negative offset lands on the same one. The
control was silent because the bug is *unreachable* there, not because the instrument was
broken. Conflating those two would have left five zones — including the two with the most
hostile offsets — permanently unchecked behind a scary-looking guard. The probe now
distinguishes them by sign and checks the window arithmetic in eastern zones regardless,
which is how `Lord_Howe`'s 30-minute shift got covered at all.

> **An instrument reporting nothing has two causes — it cannot see, or there is nothing
> there — and the fix is to name which, not to pick the safe-sounding one.** The sibling of
> `[[feedback_validate_the_instrument_before_diagnosing]]`, running the other way: that rule
> warns against trusting a null from an unvalidated probe; this one warns against discarding
> a null from a valid one.

### 11.14 — S6's real defect was the unit, not the missing validation

S6 was scoped as "layout persistence," and persistence already worked: `localStorage` under
`kage.orbit.layout.v2`, six `save()` call sites, drag a widget and reload and it is where you
left it. Restating that plainly changed what the slice was for.

**The actual defect was the storage unit.** Positions were stored as *fractions of the field*
and rendered as `left: X%`. Two widgets latched exactly `GUTTER` (12px) apart at one window
width come back `12 × (W'/W)` apart at another — so **the one invariant the whole latching
mechanic is built on silently breaks on any resize.** A fraction is the right unit for a
responsive grid and the wrong unit for a spatial arrangement whose gaps are load-bearing.

Fix: store **pixels**. Four sites, all of them a deletion — `commit()` stops dividing by
`field.clientWidth`, the drawer drop stops dividing, `render()` stops multiplying by 100, and
`DEFAULTS` becomes `x:64, y:60`. The gutter is then exact by construction rather than
preserved by arithmetic.

**The key had to move with it.** `.v2` holds values like `0.042`; read as pixels every widget
collapses to the origin. Bumped to `.v3`, so old data is ignored rather than misread — and a
static test now pins that `.v2` appears nowhere, because the failure mode of getting this
wrong is silent and looks like "the layout reset itself."

**Clamp at render, never at load** — the decision the two-size oracle exists to protect. A
load-time clamp would rewrite the stored value, so opening a wide layout once on a laptop
would *destroy* the original position. Clamping only the rendered value keeps storage
pristine, and `test_orbit_layout_survives_a_narrow_window_round_trip` asserts exactly that:
render at 1600 → `offsetLeft == 1200`; render at 700 → clamped inside; **`localStorage` still
reads 1200**; render at 1600 again → back to 1200. The middle assertion is the one that
matters, and mutation M11 (restore the fractional write) kills it.

The clamp is **rigid-body per cluster**, reusing the lesson already paid for during drags:
per-member clamping tore a cluster apart by a measured 92px. Ordering inside it is
load-bearing and now tested — pull the right edge in *first*, then pin the left. For a cluster
wider than the field that leaves it pinned **left**, where the handle is. Swapped, the handle
ends up off-screen and the cluster cannot be dragged back at all. M13 survived until a test
existed at a viewport *narrower than the widget*; at 700px a 234px widget fits and both
orderings agree, so the first version of that test could not see the difference.

### 11.15 — One mutation survives, and the cause is the catalogue, not the test

**M12 — putting the widget kind back into the cluster bucket key — survives, legitimately.**
That mutation gives every clustered widget its own bucket, which reinstates exactly the
per-member clamping the code above it exists to prevent. Nothing detects it because
**`CAT` ships one widget**, so no cluster can exist to tear.

It is not fixable by a better test. It is fixable by a second widget, and until then a
contrived test of a structure that cannot occur would be worse than the honest gap — it would
read as coverage.

**This is the third time in this cycle the one-widget catalogue has blocked a cluster test**
(rigid cluster drag, the two-finger cluster gesture, and now the clamp bucketing). Worth
naming as its own constraint:

> **Catalogue size is a test-coverage constraint, not just a scope decision.** Three
> mechanics — latching, rigid drag, rigid clamp — are each built for N widgets and each
> verifiable only at N ≥ 2. Shipping the second widget retires three gaps at once, and that
> is a real argument for its priority that has nothing to do with what the widget shows.

Also recorded from the same pass: two of the four S6 tests initially selected
`[data-kind="todo"]` **unscoped**, which matches the mounted widget *and* its drawer chip —
`renderChips()` sets `dataset.kind` too. The corrupt-layout test failed loudly on `2 == 1`,
which is how it was found. The round-trip test **passed**, because `#field` happens to precede
`#drawer` in the markup, so `querySelector` returned the widget. A test that measures the
wrong element and passes by document order is the same failure class as §11.2 and F3: it
would have kept passing while silently asserting nothing about the widget. Both are now
scoped to `#field`.

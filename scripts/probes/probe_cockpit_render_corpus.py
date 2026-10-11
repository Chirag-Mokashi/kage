"""Old-vs-new corpus differ for cockpit.html's renderMarkdown.

Backlog item: Cycle 59's Definition-of-done criterion 4 — "render the corpus through
both the old and new renderer and assert no document renders worse." Stage 59.2 ran this
gate from a throwaway Node harness that no longer exists, so the only check that catches
a runtime throw was not reproducible at any commit. Stage 59.3's cold review (#6, §9.11)
made promoting it a precondition rather than a follow-up. This is that promotion.

THIS GATE HAS BEEN WRONG SIX TIMES, ALWAYS IN THE SAME SHAPE: an assertion or a verdict
that could not fail, verified by an instrument whose own coverage was never verified.

  #7  three assertions printed and never compared, or aimed at the wrong artifact.
  #8  the repair of those three left criterion 3 vacuous and nothing checking CONTENT,
      and --selfcheck loaded only the helpers, so two repairs were uncovered by the very
      evidence offered for them.
  #9  the content check was disabled by ONE NEWLINE: renderedTables() counted /<table>/
      while parseRendered() demanded an exact byte shape, and when they disagreed the
      content loop ran zero times and every content assertion evaporated silently. The
      verdict wiring still sat outside --selfcheck, so deleting the PASS term printed ten
      real diffs and still said PASS.
  #10 the repair of #9 left the DEFAULT verdict branch with no non-vacuity floor, so a
      corpus containing no tables at all satisfied every term and PASS meant nothing.
  #11 the repair of #10 armed its floor from a bare literal in DRIVER -- outside the
      surface --selfcheck executes -- while the comment above it claimed the wiring was
      checked. Flipping that one token disarmed the floor with every fixture green.

Hence the shape of this file: the per-document audit, the accumulation across documents,
and the verdict EXPRESSION live in HELPERS and are executed by both the corpus run and
--selfcheck.

THAT IS NOT THE SAME AS "everything that decides PASS", and an earlier version of this
paragraph said so -- wrongly. Measured by the sixth review: appending one line to DRIVER
after the verdict call, `out.verdict.PASS = out.new_throws.length === 0;`, makes the probe
print two real content diffs and still exit 0, with --selfcheck green. That is #9's own
defect, reproduced, under a paragraph asserting it was impossible. DRIVER is NOT covered
by --selfcheck; _selfcheck() pins the SHAPE of the verdict call by literal substring, which
an aliased or renamed call walks straight past.

AND A GREEN --selfcheck IS NOT EVIDENCE ABOUT HELPERS EITHER. An earlier version of this
paragraph said it was. Round 7 mutated 16 points inside HELPERS and 14 survived green at
43/43, including FOUR terms of the PASS expression itself -- drop the new_throws term and a
renderer that THROWS on a corpus document reports PASS: true, measured. The 43 fixtures pin
the behaviours someone thought to pin; they do not cover most of what PASS is made of.

That phrasing was the FOURTH attempt and was falsified too. Round 8 found 6 of 7 further
HELPERS mutations green at 43/43, and two of them break a behaviour a fixture is NAMED for:
restricting the splitter-leak scan to <td> (the same header-vs-body blindness as the XSS, here
inside the probe) leaves all three leak fixtures green, and zeroing splitter_leaks inside
auditDocument severs the checker from the verdict entirely while the fixtures, which call the
checker directly, never notice. A "compare only table 0 of each document" mutation blinds 296
of 398 corpus tables -- 74% -- with PASS: true and 43/43 green.

FIFTH attempt, deliberately the weakest statement that is true: 43 fixtures pin 43 assertions.
Some of those assertions hold while the behaviour they are named for does not, and the wiring
from a checker to the verdict is pinned in exactly one place (corpusVerdict) and nowhere else.
--selfcheck is a smoke test. It is not a coverage claim about HELPERS, DRIVER, or Python, and
every stronger phrasing attempted so far -- five now -- has been falsified by the next review.
A check that only one of those two paths can reach is how this probe got into trouble
three times running, and the two recognizers are now reconciled against each other
(`shape_mismatch`) rather than trusted to agree.

What it CANNOT settle, stated per this folder's convention:
  - XSS / escape-invariant behaviour. No repo document contains an adversarial payload,
    so a clean run here says nothing about injection. That lives in the §4.3 cases.
  - Anything about model output. The corpus is hand-written repo markdown, a different
    population from what the cockpit renders (§9.11 D5). Two of review #7's wrong
    implementations have ZERO corpus effect by construction, and review #9's greedy
    body-swallow bug was invisible here for the same reason: repo markdown always puts a
    blank line after a table. Only unit cases can see those.
  - Whether table DETECTION is right in the first place. The source side mirrors the
    renderer's rule, so a rule wrong the same way on both sides cancels. Differential
    fuzzing (120k random adversarial documents, review #9) found 0 disagreements, which
    bounds the mirror's fidelity but not its correctness.
  - Criterion 4's sixth sub-assertion, "the diff is human-read on the escaped-pipe and
    glued-header documents". That is a human step and is NOT automated here. What IS
    automated: a document containing no table must render byte-identically old-vs-new.

Counts are deliberately NOT pinned to literals. The corpus is `git ls-files '*.md'`,
which includes the Cycle 59 pitch itself, so editing that doc changes the numbers this
probe reports — a trap that already produced two wrong DoD assertions. Re-derive at the
commit under test; compare old-vs-new, never against a remembered number.

Usage:
    uv run python scripts/probes/probe_cockpit_render_corpus.py
    uv run python scripts/probes/probe_cockpit_render_corpus.py --base db15f52
    uv run python scripts/probes/probe_cockpit_render_corpus.py --show-changed
    uv run python scripts/probes/probe_cockpit_render_corpus.py --selfcheck
    uv run python scripts/probes/probe_cockpit_render_corpus.py --expect-zero-tables
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
COCKPIT = "src/kage/static/cockpit.html"
START = "  function escapeHtml(s) {"
END = "  // CYCLE55-RENDERER-END"

HELPERS = r"""
// --- mirrors of the renderer, kept verbatim ----------------------------------------
// These regexes, the fence state machine and the inline rule order are copied from
// cockpit.html. The copying is the point: the source side has to agree with the renderer
// about what a table, a fence and an inline span ARE, or the equality checks compare
// different things. A hand-written approximation measured 368 tables where an
// independent instrument measured 369, because it honoured `~~~`, indented openers and
// arbitrary info strings, none of which the renderer does. Keep these identical if the
// renderer changes.
const TBL_DELIM = /^\s*\|(?:\s*:?-+:?\s*\|)+\s*$/;

function escHtml(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function srcCells(row) {
  let s = row.trim();
  if (s.charAt(0) === '|') s = s.slice(1);
  if (s.slice(-1) === '|' && s.slice(-2) !== '\\|') s = s.slice(0, -1);
  return s.split(/(?<!\\)\|/).map(c => c.trim().split('\\|').join('|'));
}

// The HTML a cell MUST render to, not merely its plain text. Comparing stripped text let
// a renderer hijack every link href in every cell and downgrade <strong> to <em> while
// the gate stayed green (review #9 D5) -- the tags are exactly where a security-adjacent
// defect would live on this surface.
//
// The shield is load-bearing. A version without it applied the five rules sequentially
// to the whole cell and produced ten false alarms on the real corpus: `**bold**` inside
// a code span came back as `bold`, and `_save ... import_` lost underscores the renderer
// correctly leaves alone. That is the Stage 59.1 bug class reintroduced in the instrument
// built to check for it. The token is word characters because the renderer's key is `k` +
// base36, and the `_` rule's `(?<![\w`])` boundary must see the same shape.
function expectedHtml(cell) {
  const shelf = [];
  const key = 'k' + Math.random().toString(36).slice(2) + 'z';
  const park = h => { shelf.push(h); return key + (shelf.length - 1) + key; };
  let t = escHtml(cell);
  t = t.replace(/`([^`]+)`/g, (m, c) => park('<code>' + c + '</code>'));
  t = t.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, (m, a, url) =>
    park('<a href="' + url + '" target="_blank" rel="noopener noreferrer">' + a + '</a>'));
  t = t.replace(/\*\*([^\*]+)\*\*/g, (m, c) => park('<strong>' + c + '</strong>'));
  t = t.replace(/\*([^*\s](?:[^*]*[^*\s])?)\*/g, (m, c) => park('<em>' + c + '</em>'));
  t = t.replace(/(?<![\w`])_([^_\s](?:[^_]*[^_\s])?)_(?![\w`])/g, (m, c) => park('<em>' + c + '</em>'));
  const re = new RegExp(key + '(\\d+)' + key, 'g');
  let prev;
  do { prev = t; t = t.replace(re, (m, i) => shelf[Number(i)]); } while (t !== prev);
  return t;
}

// --- source side -------------------------------------------------------------------
// Returns table STRUCTURE, not just a count, so content can be compared.
// The body loop requires a LEADING pipe, mirroring the renderer's own fix for review
// #9's N1: a plain `indexOf('|') !== -1` swallows a following heading, list item or
// sentence that merely contains a pipe.
function sourceTables(txt) {
  const L = txt.split('\n');
  const out = [];
  let inFence = false, closeRe = null;
  for (let i = 0; i < L.length; i++) {
    const line = L[i];
    if (inFence) {
      if (closeRe.test(line)) { inFence = false; closeRe = null; }
      continue;
    }
    const openM = line.match(/^(`{3,})([A-Za-z0-9_+-]*)\s*$/);
    if (openM) {
      closeRe = new RegExp('^\\s*`{' + openM[1].length + ',}\\s*$');
      inFence = true;
      continue;
    }
    if (line.indexOf('|') !== -1 && L[i + 1] !== undefined && TBL_DELIM.test(L[i + 1])) {
      const head = srcCells(line);
      const rows = [];
      let j = i + 2;
      while (j < L.length && /^\s*\|/.test(L[j])) { rows.push(srcCells(L[j])); j++; }
      out.push({ head: head, rows: rows });
      i = j - 1;
    }
  }
  return out;
}

// --- rendered side -----------------------------------------------------------------
function renderedTables(html) { return (html.match(/<table>/g) || []).length; }

// Criterion 5 is CONTAINMENT, not an opening-tag census. Counting
// `<div class="tablewrap">` against `<table>` passes an unclosed wrapper, which in
// .innerHTML auto-nests the rest of the message inside an overflow-x box -- exactly the
// "page body never scrolls sideways" rule this assertion exists for.
function wrappedTables(html) {
  return (html.match(/<div class="tablewrap"><table>[\s\S]*?<\/table><\/div>/g) || []).length;
}

function parseRendered(html) {
  const out = [];
  for (const m of html.matchAll(
      /<table><thead><tr>([\s\S]*?)<\/tr><\/thead><tbody>([\s\S]*?)<\/tbody><\/table>/g)) {
    const head = [...m[1].matchAll(/<th>([\s\S]*?)<\/th>/g)].map(x => x[1]);
    const rows = [...m[2].matchAll(/<tr>([\s\S]*?)<\/tr>/g)]
      .map(r => [...r[1].matchAll(/<td>([\s\S]*?)<\/td>/g)].map(x => x[1]));
    out.push({ head: head, rows: rows });
  }
  return out;
}

// A cell's own text, with any nested <code> span removed -- preserving a backslash
// inside code is required behaviour, not a splitter leak. ONE artifact, deliberately: a
// trailing-backslash arm was added here and removed again, because a cell documenting
// `C:\Users\` made it report a leak against a CORRECT splitter, and this repo has a
// whole cycle of Windows paths. The naive-split artifact is covered by a unit case.
function cellsWithSplitterLeak(html) {
  let n = 0;
  for (const m of html.matchAll(/<(td|th)>([\s\S]*?)<\/\1>/g)) {
    if (m[2].replace(/<code>[\s\S]*?<\/code>/g, '').includes('\\|')) n++;
  }
  return n;
}

// --- the whole gate ----------------------------------------------------------------
function auditDocument(txt, html) {
  const r = {
    tables: renderedTables(html),
    source_tables: sourceTables(txt).length,
    count_mismatch: false,
    shape_mismatch: false,
    unwrapped: 0,
    non_rectangular: 0,
    content_diffs: [],
    source_cells_dropped: 0,
    splitter_leaks: cellsWithSplitterLeak(html),
    bad_nesting: html.includes('</li><ul>') || html.includes('</li><ol>'),
  };
  const got = parseRendered(html);

  // THE RECONCILIATION. Two recognizers that never met is how one stray newline after
  // `<table>` silently switched off every content assertion below while PASS stayed true
  // (review #9 D1). If the structural parser cannot see every table the counter can, the
  // content checks are not running and the gate must say so rather than report zero.
  if (got.length !== r.tables) r.shape_mismatch = true;

  if (r.tables !== r.source_tables) r.count_mismatch = true;
  r.unwrapped = Math.abs(r.tables - wrappedTables(html));

  const src = sourceTables(txt);
  const n = Math.min(src.length, got.length);
  for (let t = 0; t < n; t++) {
    const s = src[t], g = got[t];
    // Criterion 3, rebuilt. `td === th * tr` on rendered HTML is VACUOUS: Phase C's
    // inner loop is bounded by head.length, so it is true by construction. What matters
    // is whether the rendered shape matches the SOURCE's under the documented clamp.
    if (g.head.length !== s.head.length) { r.non_rectangular++; continue; }
    if (g.rows.length !== s.rows.length) {
      r.content_diffs.push('table ' + t + ': ' + g.rows.length + ' rows rendered, '
                           + s.rows.length + ' in source');
      continue;
    }
    for (let c = 0; c < s.head.length; c++) {
      if (g.head[c] !== expectedHtml(s.head[c])) {
        r.content_diffs.push('table ' + t + ' header cell ' + c + ': '
          + JSON.stringify(g.head[c].slice(0, 50)) + ' != '
          + JSON.stringify(expectedHtml(s.head[c]).slice(0, 50)));
      }
    }
    for (let i = 0; i < s.rows.length; i++) {
      if (s.rows[i].length > s.head.length) r.source_cells_dropped += s.rows[i].length - s.head.length;
      if (g.rows[i].length !== s.head.length) { r.non_rectangular++; continue; }
      for (let c = 0; c < s.head.length; c++) {
        const want = s.rows[i][c] === undefined ? '' : expectedHtml(s.rows[i][c]);
        if (g.rows[i][c] !== want) {
          r.content_diffs.push('table ' + t + ' row ' + i + ' cell ' + c + ': '
            + JSON.stringify(g.rows[i][c].slice(0, 50)) + ' != ' + JSON.stringify(want.slice(0, 50)));
        }
      }
    }
  }
  return r;
}

// --- accumulation and verdict, both inside the self-checked surface ----------------
function newOut(nFiles) {
  return {
    files: nFiles, old_throws: [], new_throws: [], changed: [], identical: 0,
    unreadable: [], mojibake: [], bad_nesting: [], tables: 0, source_tables: 0,
    table_count_mismatch: [], shape_mismatch: [], non_rectangular: 0,
    unwrapped_tables: 0, content_diffs: [], source_cells_dropped: 0,
    cells_with_escaped_pipe: [], changed_without_table: [],
  };
}

function accumulate(out, f, r, changed) {
  if (changed) out.changed.push(f);
  out.tables += r.tables;
  out.source_tables += r.source_tables;
  out.non_rectangular += r.non_rectangular;
  out.unwrapped_tables += r.unwrapped;
  out.source_cells_dropped += r.source_cells_dropped;
  if (r.bad_nesting) out.bad_nesting.push(f);
  if (r.count_mismatch) out.table_count_mismatch.push(f + ' rendered=' + r.tables + ' source=' + r.source_tables);
  if (r.shape_mismatch) out.shape_mismatch.push(f + ' counted=' + r.tables + ' parsed differently');
  if (r.splitter_leaks) out.cells_with_escaped_pipe.push(f + ' x' + r.splitter_leaks);
  for (const d of r.content_diffs) out.content_diffs.push(f + ' ' + d);
  // Criterion 4, the automatable half: a stage that adds TABLES must not change a
  // document that contains none. A renderer replacing every paragraph with garbage used
  // to pass, because `changed` was informational and nothing asserted on it.
  if (changed && r.tables === 0 && r.source_tables === 0) out.changed_without_table.push(f);
}

function verdict(out, expectZeroTables, requireTables) {
  // --expect-zero-tables is for the Phase-B-only intermediate, whose whole claim is
  // that it is BEHAVIOUR-NEUTRAL. So it asserts four things, not one: no tables emitted,
  // the corpus genuinely still contains tables in source (otherwise the assertion is
  // vacuous), no document whose markup shape the parser disagrees about, and no document
  // changed at all. Without that last term a renderer emitting `<table class="md">`
  // satisfies it by going unrecognised -- which is the same can't-fail shape this probe
  // has now shipped three times.
  // The DEFAULT branch needed the same floor and did not have it until the fourth review.
  // `table_count_mismatch` is empty when rendered === source, which is also true when BOTH
  // are zero -- so over a whole corpus containing no tables, every term above is vacuously
  // satisfied and PASS means nothing. `source_tables > 0` is sufficient: with it, an empty
  // `table_count_mismatch` forces rendered === source > 0.
  //
  // It is gated on `requireTables` because this same function judges BOTH a whole corpus
  // (where zero tables means the run proved nothing) and a SINGLE document (where a
  // table-free document is an ordinary, correct pass).
  //
  // Callers must NOT pass that flag from the host script. The fifth review found exactly
  // that defect in the fourth repair: the driver carried a bare `true`, which lives outside
  // the surface `--selfcheck` executes, so flipping that one token disarmed the floor on
  // the real run with every fixture still green. The corpus polarity is therefore bound
  // once, in `corpusVerdict` below, inside the checked surface -- and that binding has its
  // own fixture. A floor whose own wiring is unchecked is the defect this probe shipped
  // four times; a floor bound in the host script is the same defect wearing a parameter.
  const tablesOk = expectZeroTables
    ? (out.tables === 0 && out.source_tables > 0
       && out.shape_mismatch.length === 0 && out.changed.length === 0)
    : (out.table_count_mismatch.length === 0 && (!requireTables || out.source_tables > 0));
  return {
    PASS: (
      out.new_throws.length === 0
      && out.bad_nesting.length === 0
      && out.content_diffs.length === 0
      && out.shape_mismatch.length === 0
      && out.non_rectangular === 0
      && out.unwrapped_tables === 0
      && out.cells_with_escaped_pipe.length === 0
      && out.unreadable.length === 0
      && out.mojibake.length === 0
      && out.changed_without_table.length === 0
      && tablesOk
    ),
  };
}

// The ONE place the corpus polarity is bound. The driver calls this and passes no flag,
// so the floor's POLARITY ARGUMENT cannot be flipped by a token in the host script.
// That is the whole of the claim: the driver can still disarm the verdict by other
// means (aliasing this function, or overwriting out.verdict.PASS after the call) --
// both measured, both leave --selfcheck green. See the header note. Fixture below.
function corpusVerdict(out, expectZeroTables) {
  return verdict(out, expectZeroTables, true);
}
"""

DRIVER = r"""
import { readFileSync } from 'fs';
import { pathToFileURL } from 'url';
const [, , oldPath, newPath, listPath, root, expectZero] = process.argv;
// pathToFileURL, not the bare path: dynamic import() of an absolute filesystem path is
// not portable and throws ERR_UNSUPPORTED_ESM_URL_SCHEME on some platforms.
const Old = await import(pathToFileURL(oldPath).href);
const New = await import(pathToFileURL(newPath).href);
const files = JSON.parse(readFileSync(listPath, 'utf8'));
""" + HELPERS + r"""
const out = newOut(files.length);

for (const f of files) {
  let txt;
  // A tracked-but-unreadable file used to `continue` silently while still counted in
  // `files`, so the probe reported more coverage than it had.
  try { txt = readFileSync(root + '/' + f, 'utf8'); } catch { out.unreadable.push(f); continue; }
  // readFileSync(..., 'utf8') does NOT throw on invalid UTF-8 -- it substitutes U+FFFD,
  // so a latin-1 document was silently mangled and counted as swept.
  if (txt.indexOf('\uFFFD') !== -1) out.mojibake.push(f);

  let a, b;
  try { b = Old.renderMarkdown(txt); } catch (e) { out.old_throws.push([f, String(e.message)]); }
  try { a = New.renderMarkdown(txt); } catch (e) { out.new_throws.push([f, String(e.message)]); }
  if (a === undefined) continue;
  let changed = false;
  if (b !== undefined) { if (a === b) out.identical++; else changed = true; }

  accumulate(out, f, auditDocument(txt, a), changed);
}
out.verdict = corpusVerdict(out, expectZero === '1');
console.log(JSON.stringify(out));
"""

# Fixtures are the OUTPUTS of real wrong implementations -- the nine across reviews #7
# and #8, plus review #9's newline-shape and verdict-wiring defects. A check that cannot
# fail is decoration; this is what proves these can. The accumulation and the verdict are
# exercised here too, because leaving them outside is the defect that recurred three
# times. `checks` is counted at runtime and cross-checked against the source by Python.
SELFCHECK = HELPERS + r"""
const SRC = 'intro\n| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\nouttro';
function tbl(rows, opts) {
  opts = opts || {};
  const open = '<table>' + (opts.newline ? '\n' : '');
  let h = '<div class="tablewrap">' + open + '<thead><tr><th>a</th><th>b</th></tr></thead><tbody>';
  for (const r of rows) h += '<tr><td>' + r[0] + '</td><td>' + r[1] + '</td></tr>';
  h += '</tbody></table>' + (opts.unclosed ? '' : '</div>');
  return '<p>intro</p>' + h + '<p>outtro</p>';
}
const GOOD = tbl([['1','2'],['3','4']]);

let checks = 0; const fail = [];
function eq(name, got, want) {
  checks++;
  if (JSON.stringify(got) !== JSON.stringify(want)) fail.push(name + ': got ' + JSON.stringify(got) + ', want ' + JSON.stringify(want));
}
function one(txt, html, changed, expectZero, requireTables) {
  const o = newOut(1);
  accumulate(o, 'f.md', auditDocument(txt, html), !!changed);
  return { out: o, pass: verdict(o, !!expectZero, !!requireTables).PASS };
}

// --- the candidate is clean -------------------------------------------------------
const ok = auditDocument(SRC, GOOD);
eq('good: count matches',   ok.count_mismatch, false);
eq('good: shape matches',   ok.shape_mismatch, false);
eq('good: wrapped',         ok.unwrapped, 0);
eq('good: rectangular',     ok.non_rectangular, 0);
eq('good: no content diff', ok.content_diffs.length, 0);
eq('good: no leak',         ok.splitter_leaks, 0);
eq('good: verdict PASS',    one(SRC, GOOD).pass, true);

// --- review #9 D1: the two recognizers, reconciled --------------------------------
eq('newline after <table> is a shape mismatch',
   auditDocument(SRC, tbl([['1','2'],['3','4']], {newline:true})).shape_mismatch, true);
eq('newline + dropped row does NOT pass',
   one(SRC, tbl([['1','2']], {newline:true})).pass, false);
eq('newline + every cell corrupted does NOT pass',
   one(SRC, tbl([['XXX','XXX'],['XXX','XXX']], {newline:true})).pass, false);
eq('missing thead is a shape mismatch',
   auditDocument(SRC, GOOD.replace('<thead><tr>','<tr>').replace('</tr></thead>','</tr>')).shape_mismatch, true);

// --- review #8 D1: content blindness ----------------------------------------------
eq('drops last row caught',   auditDocument(SRC, tbl([['1','2']])).content_diffs.length, 1);
eq('duplicates a row caught', auditDocument(SRC, tbl([['1','2'],['3','4'],['3','4']])).content_diffs.length, 1);
eq('reversed cells caught',   auditDocument(SRC, tbl([['2','1'],['4','3']])).content_diffs.length, 4);
eq('untrimmed cell caught',   auditDocument(SRC, tbl([[' 1 ','2'],['3','4']])).content_diffs.length, 1);
eq('wrong header caught',     auditDocument(SRC, GOOD.replace('<th>a</th>','<th>z</th>')).content_diffs.length, 1);
eq('content diff fails the verdict', one(SRC, tbl([['1','2']])).pass, false);

// --- review #9 D5: tag-level defects inside cells ---------------------------------
const LINKSRC = 'x\n| a | b |\n|---|---|\n| [t](https://ok.test) | **b** |';
const LINKOK  = '<p>x</p><div class="tablewrap"><table><thead><tr><th>a</th><th>b</th></tr></thead>'
  + '<tbody><tr><td><a href="https://ok.test" target="_blank" rel="noopener noreferrer">t</a></td>'
  + '<td><strong>b</strong></td></tr></tbody></table></div>';
eq('faithful link+bold cell is clean', auditDocument(LINKSRC, LINKOK).content_diffs.length, 0);
eq('hijacked href caught',
   auditDocument(LINKSRC, LINKOK.replace('https://ok.test','http://evil.test')).content_diffs.length, 1);
eq('strong downgraded to em caught',
   auditDocument(LINKSRC, LINKOK.replace('<strong>b</strong>','<em>b</em>')).content_diffs.length, 1);

// --- criterion 2 ------------------------------------------------------------------
eq('inert stage caught',   auditDocument(SRC, '<p>intro</p><p>outtro</p>').count_mismatch, true);
eq('renamed tag caught',   auditDocument(SRC, GOOD.replace('<table>','<table class="md">')).count_mismatch, true);
eq('double render caught', auditDocument(SRC, GOOD + GOOD).count_mismatch, true);

// --- criterion 5: containment -----------------------------------------------------
eq('unclosed wrapper caught', auditDocument(SRC, tbl([['1','2'],['3','4']], {unclosed:true})).unwrapped, 1);
eq('no wrapper at all caught', auditDocument(SRC,
   '<p>intro</p><table><thead><tr><th>a</th><th>b</th></tr></thead><tbody>'
   + '<tr><td>1</td><td>2</td></tr><tr><td>3</td><td>4</td></tr></tbody></table><p>outtro</p>').unwrapped, 1);
// There is deliberately no "surplus wrapper" fixture: wrappedTables only matches a
// wrapper CONTAINING a <table>, so it can never exceed renderedTables. Asserting on the
// Math.abs would be the "tests JavaScript arithmetic" decoration review #8 flagged.

// --- criterion 4, the automatable half --------------------------------------------
eq('table-free document changed does NOT pass', one('just prose', '<p>DESTROYED</p>', true).pass, false);
eq('table-free document unchanged passes',      one('just prose', '<p>just prose</p>', false).pass, true);
// The corpus-level non-vacuity floor, both polarities. Without the first of these the
// floor could be deleted and every fixture would stay green.
eq('corpus floor: table-free corpus does NOT pass', one('just prose', '<p>just prose</p>', false, false, true).pass, false);
eq('corpus floor: a real table still passes',       one(SRC, GOOD, true, false, true).pass, true);
// The BINDING, not just the logic: corpusVerdict must require tables without being told to.
// Flip the `true` inside corpusVerdict and this fixture is the one that goes red.
eq('corpusVerdict binds requireTables', (() => {
  const o = newOut(1);
  accumulate(o, 'f.md', auditDocument('just prose', '<p>just prose</p>'), false);
  return corpusVerdict(o, false).PASS;
})(), false);

// --- criterion 4's splitter leak, and the shapes that must NOT fire ---------------
eq('no-unescape leak caught',  cellsWithSplitterLeak('<td>str \\| None</td>'), 1);
eq('code span exempt',         cellsWithSplitterLeak('<td><code>a \\| b</code></td>'), 0);
eq('windows path NOT flagged', cellsWithSplitterLeak('<td>C:\\Users\\</td>'), 0);

// --- --expect-zero-tables asserts, and cannot be fooled ---------------------------
eq('inert stage passes --expect-zero-tables', one(SRC, '<p>intro</p><p>outtro</p>', false, true).pass, true);
eq('double render FAILS --expect-zero-tables', one(SRC, GOOD + GOOD, false, true).pass, false);
eq('renamed tag FAILS --expect-zero-tables',
   one(SRC, GOOD.replace('<table>','<table class="md">'), true, true).pass, false);
eq('a changed document FAILS --expect-zero-tables',
   one('just prose', '<p>DESTROYED</p>', true, true).pass, false);

// --- the fence mirror and the body-termination mirror -----------------------------
const T = '| a | b |\n|---|---|\n| 1 | 2 |\n';
eq('backtick fence hides a table',   sourceTables('```\n' + T + '```\n').length, 0);
eq('tilde is not a fence',           sourceTables('~~~\n' + T + '~~~\n').length, 1);
eq('indented opener is not a fence', sourceTables('  ```\n' + T).length, 1);
eq('info string with a space is not a fence', sourceTables('``` js x\n' + T).length, 1);
eq('a heading after a table is not a body row', sourceTables(T + '## A | B').length && sourceTables(T + '## A | B')[0].rows.length, 1);

// --- the GFM clamp is reported, not hidden ----------------------------------------
eq('dropped source cell reported',
   auditDocument('| a | b |\n|---|---|\n| 1 | 2 | 3 |\n',
     '<div class="tablewrap"><table><thead><tr><th>a</th><th>b</th></tr></thead>'
     + '<tbody><tr><td>1</td><td>2</td></tr></tbody></table></div>').source_cells_dropped, 1);

console.log(JSON.stringify({ checks: checks, failures: fail }));
"""


def _selfcheck() -> int:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "selfcheck.mjs"
        p.write_text(SELFCHECK)
        proc = subprocess.run(["node", str(p)], capture_output=True, text=True)
    if proc.returncode != 0:
        print(json.dumps({"error": "selfcheck driver failed", "stderr": proc.stderr[-2000:]}))
        return 1
    r = json.loads(proc.stdout)
    # The floor is COMPUTED from the source, not remembered.
    #
    # What this catches: an assertion that EXISTS but never runs -- unreachable after an
    # early return, inside a dead branch, or skipped by a thrown-and-swallowed error.
    # That is the silent failure mode, and it is the one a self-check must catch.
    #
    # What it does NOT catch: an assertion deleted outright, because the source count
    # falls with the runtime count. Detecting that needs a remembered number, which this
    # file forbids four lines above for good reason. Deletion is visible in a diff;
    # non-execution is not. The counter matches CALLS (`eq('`), not line starts, so
    # prefixing one with `if (false)` is caught rather than quietly recounted.
    declared = SELFCHECK.count("eq('")
    r["assertions_in_source"] = declared
    if r["checks"] != declared:
        r["failures"] = list(r["failures"]) + [
            f"selfcheck ran {r['checks']} assertions but the source contains {declared}"
        ]

    # The one line no JavaScript fixture can reach: how DRIVER asks for the verdict.
    # `corpusVerdict` binds the non-vacuity floor inside HELPERS, where a fixture covers
    # it -- but a rewrite of the driver's call to `verdict(out, x, false)` would bypass
    # that binding and every fixture would stay green. Measured: that mutant survived
    # until this check existed. So the call SHAPE is pinned here, in the host language,
    # which is the layer that can see it.
    #
    # Where the regress stops, stated rather than implied: this check is source-shape,
    # not behavioural, and deleting the check itself is not caught by anything. That is
    # the same boundary the comment above draws -- deletion is visible in a diff,
    # non-execution is not.
    # DRIVER is imports + HELPERS + loop, so it CONTAINS `function verdict(out, ...)`.
    # Grepping DRIVER whole matches that definition and the check can never pass -- the
    # first version of this check did exactly that, which is a can't-pass check inside the
    # repair of a can't-fail one. Strip HELPERS first, and assert the strip did something
    # so the check cannot go vacuous if the composition changes.
    driver_only = DRIVER.replace(HELPERS, "")
    if len(driver_only) >= len(DRIVER):
        r["failures"] = list(r["failures"]) + [
            "DRIVER no longer composes HELPERS -- the driver-shape check below is vacuous"
        ]
    elif "corpusVerdict(out," not in driver_only:
        r["failures"] = list(r["failures"]) + [
            "DRIVER no longer calls corpusVerdict(out, ...) -- floor may be unbound"
        ]
    elif "= verdict(out," in driver_only or "return verdict(out," in driver_only:
        r["failures"] = list(r["failures"]) + [
            "DRIVER calls verdict(out, ...) directly, bypassing corpusVerdict's floor"
        ]
    print(json.dumps(r, indent=2))
    return 0 if not r["failures"] else 1


def _region(text: str) -> str:
    s, e = text.find(START), text.find(END)
    if s < 0 or e < 0 or e <= s:
        raise ValueError("renderer markers not found or out of order")
    return text[s:e] + "\n  export { renderMarkdown };\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="HEAD", help="revision to diff against (default HEAD)")
    ap.add_argument("--show-changed", action="store_true", help="list every changed document")
    ap.add_argument(
        "--expect-zero-tables",
        action="store_true",
        help="assert the renderer emits NO tables, for the Phase-B-only intermediate "
        "where the table branch is deliberately unreachable. It ASSERTS: the corpus must "
        "still contain tables in source, and no document may show a shape mismatch, so a "
        "renderer emitting `<table class=...>` cannot satisfy it by going unrecognised.",
    )
    ap.add_argument(
        "--selfcheck",
        action="store_true",
        help="run every assertion, the accumulation and the verdict expression against "
        "the outputs of known wrong implementations, and exit. Proves the gate can fail.",
    )
    args = ap.parse_args()

    if shutil.which("node") is None:
        print(json.dumps({"error": "node not on PATH"}))
        return 1

    if args.selfcheck:
        return _selfcheck()

    try:
        new_html = (REPO / COCKPIT).read_text()
        old_html = subprocess.run(
            ["git", "show", f"{args.base}:{COCKPIT}"],
            cwd=REPO, capture_output=True, text=True, check=True,
        ).stdout
        # -z + split("\0"): `git ls-files` output was split on whitespace, which shatters
        # any path containing a space and quotes non-ASCII paths by default.
        files = [
            f for f in subprocess.run(
                ["git", "ls-files", "-z", "*.md"],
                cwd=REPO, capture_output=True, text=True, check=True,
            ).stdout.split("\0") if f
        ]
        old_src, new_src = _region(old_html), _region(new_html)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(json.dumps({"error": f"{type(exc).__name__}: {exc}"}))
        return 1

    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "old.mjs").write_text(old_src)
        (d / "new.mjs").write_text(new_src)
        (d / "files.json").write_text(json.dumps(files))
        (d / "driver.mjs").write_text(DRIVER)
        proc = subprocess.run(
            ["node", str(d / "driver.mjs"), str(d / "old.mjs"), str(d / "new.mjs"),
             str(d / "files.json"), str(REPO), "1" if args.expect_zero_tables else "0"],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            print(json.dumps({"error": "driver failed", "stderr": proc.stderr[-2000:]}))
            return 1
        try:
            r = json.loads(proc.stdout)
        except json.JSONDecodeError:
            print(json.dumps({"error": "driver output not JSON", "stdout": proc.stdout[-2000:]}))
            return 1

    # An empty corpus satisfies every table assertion vacuously and used to return PASS
    # -- precisely the "a dead probe prints exactly this" trap this cycle keeps hitting.
    if not r["files"]:
        print(json.dumps({"error": "empty corpus: git ls-files '*.md' matched nothing"}))
        return 1

    # PASS is computed in JS, inside the surface --selfcheck exercises. Python only
    # reports it: a verdict expression living here is what let the probe print ten real
    # content diffs and still say PASS (review #9 D2).
    verdict = {
        "base": args.base,
        "files": r["files"],
        "new_exceptions": len(r["new_throws"]),
        "old_exceptions": len(r["old_throws"]),
        "changed": len(r["changed"]),
        "identical": r["identical"],
        "changed_without_table": len(r["changed_without_table"]),
        "unreadable_files": len(r["unreadable"]),
        "mojibake_files": len(r["mojibake"]),
        "bad_nesting_docs": len(r["bad_nesting"]),
        "tables": r["tables"],
        "source_tables": r["source_tables"],
        "table_count_mismatch_docs": len(r["table_count_mismatch"]),
        "shape_mismatch_docs": len(r["shape_mismatch"]),
        "content_diffs": len(r["content_diffs"]),
        "non_rectangular_tables": r["non_rectangular"],
        "unwrapped_tables": r["unwrapped_tables"],
        "source_cells_dropped": r["source_cells_dropped"],
        "docs_with_escaped_pipe_in_cell": len(r["cells_with_escaped_pipe"]),
        "PASS": r["verdict"]["PASS"],
    }
    if args.expect_zero_tables:
        verdict["criterion_2"] = "asserted tables == 0 with source tables present"
    for key, field in (
        ("new_throws", "new_throws"), ("bad_nesting", "bad_nesting"),
        ("table_count_mismatch", "table_count_mismatch"), ("shape_mismatch", "shape_mismatch"),
        ("content_diffs", "content_diffs"), ("cells_with_escaped_pipe", "splitter_leak_cells"),
        ("unreadable", "unreadable"), ("mojibake", "mojibake"),
        ("changed_without_table", "changed_without_table"),
    ):
        if r[key]:
            verdict[field] = r[key][:10]
    if args.show_changed:
        verdict["changed_docs"] = r["changed"]

    print(json.dumps(verdict, indent=2))
    return 0 if verdict["PASS"] else 1


if __name__ == "__main__":
    sys.exit(main())

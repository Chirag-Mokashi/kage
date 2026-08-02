# Cycle 44: Cockpit quota tracker — dual Claude windows + live polling

*Status: **SHIPPED** (commit `9a67d76`, 2026-07-26; released as v0.44.0; pushed to `origin/main` 2026-08-02).*

## What this fixes

The Model limits widget has two user-visible gaps:

1. **Claude shows one bar only.** `build_quota_map()` uses an `else if` and picks either
   the session window (`five_hour`) or the weekly window (`seven_day`) — never both.
   The user wants to see Session (5h) AND Weekly (7d) as separate labelled bars,
   matching Anthropic's own usage page layout.

2. **No live updates.** The IIFE fires one `Promise.allSettled` on page load and
   then goes silent. The user wants the widget to refresh every 60 s and show
   "updated N s ago" so they know the data is live.

**Not in this cycle:** Gemini OAuth fix (blocked on API key), OpenRouter seam line
text (Cycle 41), `seven_day_opus`/`seven_day_sonnet` sub-model breakdown.

---

## Cold review status

- Cold review 2 (2026-07-26): 2 real bugs found and fixed in this doc.
  - Bug A (`update(win)` scope): pitch said "`update(win)` unchanged" but `update` uses
    local `PROV` which disappears when the `.then()` is wrapped in `fetchAll()`. Fix:
    define `update` at module level referencing `_lastPROV`; track active window in
    `_curWin`; `fetchAll()`'s `.then()` calls `update(_curWin)` at the end.
  - Bug B (`.win` listener duplication): `.win` listeners wired inside `.then()` would
    accumulate on every 60s poll. Fix: wire `.win` listeners and `list.addEventListener`
    ONCE at IIFE init, outside `fetchAll()`.

- Cold review 1 (2026-07-26): 4 blockers found in original pitch. Fixed here.
  - Blocker 1 (Cycle 41 dependency): resolved — Cycle 44 uses `/kage/gemini-quota`
    → `remainingFraction`, NOT `daily_cap` from `/kage/limits`. No hard ordering
    dependency on Cycle 41. Either cycle can land first.
  - Blocker 2 (wrong Gemini source): resolved — the cockpit IIFE already uses
    `remainingFraction` correctly (line 1310). Keep it unchanged. The original
    pitch wrongly proposed `/kage/limits`; this pitch does not touch Gemini logic.
  - Blocker 3 (threshold mismatch): resolved — thresholds stay at `>80% warn /
    >95% crit` (already in the code at lines 1332–1333). The original pitch's
    "70/90" numbers are discarded.
  - Blocker 4 ("port" = rewrite): resolved — this pitch describes an in-place
    rewrite of specific sub-functions. It lists exactly what changes and what stays.

---

## Scope

**File changed:** `src/kage/static/cockpit.html` only.
No backend changes. All data is already served by existing endpoints.

```
GET /kage/claude-quota      → five_hour.utilization, five_hour.resets_at
                              seven_day.utilization, seven_day.resets_at
GET /kage/gemini-quota      → available, quotas[0].remainingFraction  (unchanged)
GET /kage/openrouter-usage  → pct_used_today                          (unchanged)
GET /kage/limits            → PROV array for provider list             (unchanged)
```

---

## Changes — cockpit.html Model limits IIFE (lines 1291–1409)

### 1. HTML — `lim-head` gains an "updated ago" span

In the static HTML at line 761–767, add one span inside `.lim-head`:

```html
<div class="lim-head">
  <span class="lim-local-mini">…</span>
  <span id="limits-ts" class="lim-ts" style="opacity:0.5;font-size:11px"></span>
  <div class="win-toggle">…</div>
</div>
```

No new CSS block needed — inline style is fine for this single element.

### 2. `build_quota_map()` — produce TWO Claude entries

Replace the current `else if` logic:

```js
// BEFORE (picks one window):
if (fh && fh.utilization != null) { m.claude = { ... }; }
else if (sd && sd.utilization != null) { m.claude = { ... }; }

// AFTER (both windows, separate keys):
if (claude_d && claude_d.available) {
  var fh = claude_d.five_hour, sd = claude_d.seven_day;
  if (fh && fh.utilization != null) {
    m.claude_session = { pct_used: fh.utilization, label: 'Session', hint: _fmt_reset(fh.resets_at) };
  }
  if (sd && sd.utilization != null) {
    m.claude_weekly  = { pct_used: sd.utilization, label: 'Weekly',  hint: _fmt_reset(sd.resets_at) };
  }
}
```

Add helper (before `build_quota_map`):

```js
function _fmt_reset(iso) {
  if (!iso) return '';
  var ms = new Date(iso) - Date.now();
  if (ms <= 0) return 'resetting…';
  var h = Math.floor(ms / 3600000), m = Math.floor(ms % 3600000 / 60000);
  return h >= 48 ? Math.round(h / 24) + 'd' : h + 'h' + (m ? m + 'm' : '');
}
```

### 3. HTML builder — dual-bar row for Claude

In the `PROV.forEach(function (p) { … html += … })` loop, add a special case when
`p.provider === 'claude'`:

```js
if (p.provider === 'claude' && (quota_map.claude_session || quota_map.claude_weekly)) {
  // Render provider header without a single top-level bar; bars live in the body
  html += '<div class="prow" data-p="claude">';
  html += '<div class="prow-head single" tabindex="-1">'
        + '<span class="pchev-sp"></span>'
        + '<span class="pn">claude · kage</span>'
        + '</div>';
  html += '<div class="claude-quota-rows">';
  ['claude_session', 'claude_weekly'].forEach(function (key) {
    var q = quota_map[key];
    if (!q) return;
    html += '<div class="cqrow" data-qkey="' + key + '">'
          + '<span class="cql">' + q.label + '</span>'
          + '<span class="ptrack"><i style="width:0%"></i></span>'
          + '<span class="pp">—</span>'
          + '<span class="cqhint">' + escapeHtml(q.hint) + '</span>'
          + '</div>';
  });
  html += '</div></div>';
} else {
  // existing single-bar render path — unchanged
  …
}
```

Add CSS (near existing `.prow` styles):

```css
.claude-quota-rows { padding: 2px 0 4px 24px; display: flex; flex-direction: column; gap: 3px; }
.cqrow { display: flex; align-items: center; gap: 6px; }
.cql   { font-size: 11px; opacity: 0.65; min-width: 48px; }
.cqhint { font-size: 11px; opacity: 0.55; margin-left: 4px; }
```

### 4. `apply_quota_bar` for Claude dual rows

After `list.innerHTML = html`:

```js
// Apply quota bars for claude dual rows
['claude_session', 'claude_weekly'].forEach(function (key) {
  var qr = list.querySelector('.cqrow[data-qkey="' + key + '"]');
  if (!qr) return;
  var q = quota_map[key];
  if (!q || q.pct_used == null) return;
  var pct = Math.min(100, Math.max(0, q.pct_used));
  var pt = qr.querySelector('.ptrack');
  var pp = qr.querySelector('.pp');
  pt.querySelector('i').style.width = pct + '%';
  pt.classList.toggle('warn', pct > 80 && pct <= 95);
  pt.classList.toggle('crit', pct > 95);
  pp.textContent = Math.round(100 - pct) + '% left';
  pp.classList.toggle('warn', pct > 80 && pct <= 95);
  pp.classList.toggle('crit', pct > 95);
});
// (existing apply_quota_bar loop for other providers — _lastPROV, not local PROV)
_lastPROV.forEach(function (p) {
  if (p.provider === 'claude') return; // handled above
  var row = list.querySelector('[data-p="' + p.provider + '"]');
  if (row) apply_quota_bar(row, p, quota_map);
});
```

### 5. Polling — wrap fetch in `fetchAll()`, add ticker

**Critical scoping rules (from cold review 2):**
- `update(win)` must be defined at module level (outside `fetchAll()`), referencing
  `_lastPROV` instead of a local `PROV` variable.
- `_curWin` tracks the active window tab so repoll renders the right window.
- `.win` click listeners and the `list.addEventListener` expand toggle are wired
  ONCE at IIFE init (outside `fetchAll()`). Wiring them inside `fetchAll()` would
  accumulate duplicate listeners on every 60s poll.

Module-level state (declared at the top of the IIFE, before `fetchAll`):

```js
var _lastPROV = [];
var _lastFetch = 0;
var _curWin = 'week';  // tracks active window for repoll renders
var _tsEl = document.getElementById('limits-ts');
```

`update(win)` — now at module level, references `_lastPROV`:

```js
function update(win) {
  _curWin = win;
  var maxModel = 1;
  _lastPROV.forEach(function (p) { p.models.forEach(function (m) { maxModel = Math.max(maxModel, m[win]); }); });
  _lastPROV.forEach(function (p) {
    var row = list.querySelector('[data-p="' + p.provider + '"]');
    if (!row) return;
    var mrows = row.querySelectorAll('.mmrow');
    p.models.forEach(function (m, i) {
      var mr = mrows[i]; if (!mr) return;
      mr.querySelector('.mmt').querySelector('i').style.width = (m[win] / maxModel * 100) + '%';
      mr.querySelector('.mmp').textContent = m[win] + (m[win] === 1 ? ' call' : ' calls');
    });
  });
}
```

`fetchAll()` — only builds HTML and calls `update(_curWin)` at the end:

```js
function fetchAll() {
  Promise.allSettled([
    fetch('/kage/limits', { headers: hdr }).then(function (r) { return r.json(); }),
    fetch('/kage/claude-quota', { headers: hdr }).then(function (r) { return r.json(); }),
    fetch('/kage/gemini-quota', { headers: hdr }).then(function (r) { return r.json(); }),
    fetch('/kage/openrouter-usage', { headers: hdr }).then(function (r) { return r.json(); }),
  ]).then(function (res) {
    if (res[0].status === 'fulfilled') _lastPROV = res[0].value;
    var claude_d = res[1].status === 'fulfilled' ? res[1].value : null;
    var gemini_d = res[2].status === 'fulfilled' ? res[2].value : null;
    var or_d     = res[3].status === 'fulfilled' ? res[3].value : null;
    var quota_map = build_quota_map(claude_d, gemini_d, or_d);
    // … rebuild list.innerHTML using _lastPROV and quota_map …
    // … apply claude dual bars and apply_quota_bar for other providers …
    _lastFetch = Date.now();
    if (_tsEl) _tsEl.textContent = 'updated just now';
    update(_curWin);
  }).catch(function () {
    if (_tsEl) _tsEl.textContent = '! last refresh failed';
    // previous list.innerHTML remains intact
  });
}
```

Wiring — called ONCE at IIFE init, outside `fetchAll()`:

```js
fetchAll();
setInterval(fetchAll, 60000);

// Window selector — wire once, not inside fetchAll
document.querySelectorAll('.win').forEach(function (b) {
  b.addEventListener('click', function () {
    document.querySelectorAll('.win').forEach(function (x) { x.classList.remove('active'); });
    b.classList.add('active');
    var win = b.getAttribute('data-win');
    update(win);
    document.dispatchEvent(new CustomEvent('kage:win', { detail: win }));
  });
});

// Expand toggle — wire once; survives list.innerHTML replacement because list itself is stable
list.addEventListener('click', function (e) {
  var head = e.target.closest('.prow-head'); if (!head || head.classList.contains('single')) return;
  head.closest('.prow').classList.toggle('open');
});

// "updated N s ago" ticker
setInterval(function () {
  if (!_tsEl || !_lastFetch) return;
  var s = Math.round((Date.now() - _lastFetch) / 1000);
  if (s < 5) return;
  _tsEl.textContent = 'updated ' + s + 's ago';
}, 1000);
```

---

## What does NOT change (logic), what moves (location)

- `apply_quota_bar()` — logic unchanged for non-Claude providers
- `update(win)` — logic unchanged but MOVES to module level; `PROV` renamed `_lastPROV`;
  `_curWin` tracking added. The `.win` click listener wiring moves outside `fetchAll()`.
- Gemini bar: `quota_map.gemini` built from `remainingFraction` — unchanged
- OpenRouter bar: `quota_map.openrouter` built from `pct_used_today` — unchanged
- OpenRouter seam line IIFE (lines 1411–1438) — untouched (Cycle 41 scope)
- All backend files — untouched

---

## Verification

1. Open cockpit in browser
2. Model limits widget shows Claude with TWO bars: "Session XX% left · Nh" and "Weekly XX% left · Nd"
3. Other providers (openrouter, gemini) still render their single bar unchanged
4. "updated just now" appears in lim-head; after 60 s it switches to "updated 60s ago"
5. If kage serve is stopped mid-session, existing bars stay visible; header shows "! last refresh failed"

---

## Dev workflow

Step 1 PLAN (cloud) → this doc
Step 2 WRITE code (local Qwen3 via `kage ask`) → `cockpit.html`
Step 3 REVIEW code (cloud inline)
Step 4 PLAN tests (cloud) — frontend only; smoke-test note, no new webapi tests
Step 5 WRITE tests (local Qwen3) — N/A (pure frontend, no pytest surface)
Step 6 REVIEW (cloud inline)
Step 7 OPEN in browser (manual smoke-test)

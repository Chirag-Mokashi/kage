/* probe_orbit_dst_window.js -- Cycle 80 S5
 *
 *   node scripts/probes/probe_orbit_dst_window.js                 # your current zone
 *   TZ=America/New_York node scripts/probes/probe_orbit_dst_window.js
 *
 * Exit 0 = sound, 1 = failures listed, 2 = probe blind (do not trust), 3 = target missing.
 *
 * Not wired into pytest on purpose: it needs Node, and the suite must not grow a
 * JavaScript runtime dependency for one probe. Run it by hand after touching
 * parseYMD / dayKey / bucket / buildWeek in orbit.html.
 *
 * Result 2026-09-29: clean in all 10 zones tried, including America/New_York (the machine's
 * own), America/St_Johns (-3:30), Australia/Lord_Howe (30-MINUTE DST shift), Pacific/Chatham
 * (+12:45) and Pacific/Apia. Positive control fired with 817 failures in every western zone.
 */
/* DST probe for Cycle 80 S5's 7-day window.
 *
 * Extracts the REAL functions out of src/kage/static/orbit.html -- never a retyped copy,
 * so this tests what ships. Freezes "now" to every day around every real DST transition
 * the tz database reports for this zone, and checks the window that buildWeek() produces.
 *
 * The probe validates itself first: it runs the same battery against a deliberately
 * UTC-parsing parseYMD and asserts that it REPORTS FAILURES. A probe that cannot see the
 * bug it exists to find proves nothing when it comes back clean.
 */
const fs = require('fs');
const path = require('path');

const RealDate = Date;
const TARGET = path.resolve(__dirname, '..', '..', 'src', 'kage', 'static', 'orbit.html');
if (!fs.existsSync(TARGET)) {
  console.error('TARGET NOT FOUND: ' + TARGET);
  console.error('This probe resolves orbit.html relative to its own location in scripts/probes/.');
  process.exit(3);
}
const html = fs.readFileSync(TARGET, 'utf8');

function extract(name) {
  const i = html.indexOf('function ' + name + '(');
  if (i < 0) throw new Error('EXTRACTION FAILED: ' + name + ' not found in orbit.html');
  let depth = 0;
  const open = html.indexOf('{', i);
  for (let k = open; k < html.length; k++) {
    if (html[k] === '{') depth++;
    else if (html[k] === '}') { depth--; if (depth === 0) return html.slice(i, k + 1); }
  }
  throw new Error('EXTRACTION FAILED: unbalanced braces in ' + name);
}

const SRC = ['parseYMD', 'dayKey', 'bucket', 'buildWeek', 'zoneOf'].map(extract).join('\n');

/* Build an isolated world with its own copy of the functions, so the broken variant
   cannot contaminate the real one. */
function makeWorld(breakParseYMD) {
  let src = SRC;
  if (breakParseYMD) {
    // the exact bug this rule exists to prevent: parse the whole string as UTC midnight
    src = src.replace('var dt = new Date(y, m - 1, d);', 'var dt = new Date(s);');
    if (!src.includes('new Date(s)')) throw new Error('POSITIVE CONTROL FAILED TO APPLY');
  }
  const w = {};
  new Function('IDENTITY', 'exports', src + '\nexports.parseYMD=parseYMD;exports.dayKey=dayKey;'
    + 'exports.bucket=bucket;exports.buildWeek=buildWeek;exports.zoneOf=zoneOf;')('personal', w);
  return w;
}

/* Freeze wall-clock "now" to local noon on a given calendar day. Noon, not midnight:
   on a spring-forward day local midnight can be a time that does not exist. */
function freeze(y, m, d, fn) {
  const frozen = new RealDate(y, m - 1, d, 12, 0, 0);
  class Frozen extends RealDate {
    constructor(...a) { super(...(a.length ? a : [frozen.getTime()])); }
    static now() { return frozen.getTime(); }
  }
  globalThis.Date = Frozen;
  try { return fn(); } finally { globalThis.Date = RealDate; }
}

/* Independent expectation, computed WITHOUT the code under test and DST-safe:
   anchor every day at noon so a 23h or 25h day cannot shift the calendar date. */
function expectedWindow(y, m, d) {
  const out = [];
  for (let i = 0; i < 7; i++) {
    const t = new RealDate(y, m - 1, d + i, 12, 0, 0);
    out.push({
      key: t.getFullYear() + '-' + String(t.getMonth() + 1).padStart(2, '0') + '-'
         + String(t.getDate()).padStart(2, '0'),
      date: t.getDate(),
      dn: ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'][t.getDay()],
      mon: ['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'][t.getMonth()]
    });
  }
  return out;
}

/* Find the real DST transitions from the tz database rather than hardcoding dates. */
function findTransitions(fromYear, toYear) {
  const hits = [];
  let prev = new RealDate(fromYear, 0, 1, 12).getTimezoneOffset();
  const end = new RealDate(toYear, 11, 31, 12);
  for (let t = new RealDate(fromYear, 0, 2, 12); t <= end; t = new RealDate(t.getTime() + 86400000)) {
    const noon = new RealDate(t.getFullYear(), t.getMonth(), t.getDate(), 12);
    const off = noon.getTimezoneOffset();
    if (off !== prev) {
      hits.push({ y: noon.getFullYear(), m: noon.getMonth() + 1, d: noon.getDate(), from: prev, to: off });
      prev = off;
    }
  }
  return hits;
}

function runBattery(world, label, verbose) {
  const failures = [];
  const days = [];
  for (const tr of findTransitions(2026, 2027)) {
    // put the transition at every position 0..6 in the window, plus two days either side
    for (let shift = -8; shift <= 1; shift++) {
      const anchor = new RealDate(tr.y, tr.m - 1, tr.d + shift, 12);
      days.push([anchor.getFullYear(), anchor.getMonth() + 1, anchor.getDate(),
                 `${tr.y}-${tr.m}-${tr.d} shift${shift >= 0 ? '+' : ''}${shift}`]);
    }
  }
  // plus a leap-year February and two year boundaries as controls
  days.push([2028, 2, 26, 'leap Feb 2028'], [2026, 12, 29, 'year end 2026'], [2027, 1, 1, 'year start 2027']);

  for (const [y, m, d, why] of days) {
    const want = expectedWindow(y, m, d);
    const got = freeze(y, m, d, () => world.buildWeek([]));
    const keys = freeze(y, m, d, () => want.map(w => w.key)); // keys are independent already

    // 1. shape
    if (got.length !== 7) { failures.push(`${why}: window length ${got.length}, want 7`); continue; }
    // 2. every rendered day number / weekday / month matches the independent expectation
    for (let i = 0; i < 7; i++) {
      if (got[i].date !== want[i].date || got[i].dn !== want[i].dn || got[i].mon !== want[i].mon) {
        failures.push(`${why}: slot ${i} rendered ${got[i].dn} ${got[i].date} ${got[i].mon}, want ${want[i].dn} ${want[i].date} ${want[i].mon}`);
      }
    }
    // 3. a task dated on day i must bucket to i, and only day 0 is the "today" zone
    for (let i = 0; i < 7; i++) {
      const b = freeze(y, m, d, () => world.bucket({ date: keys[i] }));
      if (b !== i) failures.push(`${why}: task dated ${keys[i]} buckets to ${b}, want ${i}`);
      const z = freeze(y, m, d, () => world.zoneOf({ date: keys[i] }));
      const wantZone = i === 0 ? 'today' : 'pending';
      if (z !== wantZone) failures.push(`${why}: task dated ${keys[i]} in zone ${z}, want ${wantZone}`);
    }
    // 4. counts land on the right ring across the transition
    const week = freeze(y, m, d, () => world.buildWeek(keys.map(k => ({ date: k, done: false, text: 'x' }))));
    for (let i = 0; i < 7; i++) {
      if (week[i].counts.personal !== 1) {
        failures.push(`${why}: ring ${i} counted ${week[i].counts.personal}, want 1`);
      }
    }
  }
  if (verbose) {
    console.log(`  windows tested: ${days.length}  assertions: ~${days.length * 29}`);
  }
  return failures;
}

console.log('zone:', Intl.DateTimeFormat().resolvedOptions().timeZone);
console.log('transitions found 2026-2027:');
for (const t of findTransitions(2026, 2027)) {
  console.log(`  ${t.y}-${String(t.m).padStart(2,'0')}-${String(t.d).padStart(2,'0')}  offset ${t.from} -> ${t.to}`);
}

console.log('\n--- POSITIVE CONTROL: the same battery against a deliberately UTC-parsing parseYMD ---');
const control = runBattery(makeWorld(true), 'broken', true);
console.log(`  control reported ${control.length} failures`);
/* The UTC-parse bug can only manifest WEST of Greenwich: new Date("Y-M-D") is UTC
   midnight, which at a negative offset falls on the PREVIOUS local date, and at a
   non-negative offset falls on the same one. So a silent control in an eastern zone is
   expected and is NOT evidence the code is fine -- it means this particular bug is
   unreachable there. The window arithmetic still has to be checked, because a 30-minute
   DST shift or a skipped calendar day can break it independently. */
const janOff = new RealDate(2026, 0, 15, 12).getTimezoneOffset();
const julOff = new RealDate(2026, 6, 15, 12).getTimezoneOffset();
const westOfGreenwich = Math.max(janOff, julOff) > 0;
if (control.length === 0) {
  if (westOfGreenwich) {
    console.log('  *** PROBE IS BLIND -- a western zone where the bug SHOULD manifest reported');
    console.log('      nothing. Do not trust the result below. ***');
    process.exit(2);
  }
  console.log('  control silent, and expected to be: this zone is at or east of Greenwich,');
  console.log('  so UTC midnight lands on the same local date and the bug is unreachable here.');
  console.log('  Checking the WINDOW ARITHMETIC anyway -- that is a separate question.\n');
} else {
  console.log('  sample:', control[0]);
  console.log('  instrument validated for this bug class\n');
}

console.log('--- REAL CODE from src/kage/static/orbit.html ---');
const real = runBattery(makeWorld(false), 'real', true);
if (real.length) {
  console.log(`\n*** ${real.length} FAILURES ***`);
  real.slice(0, 25).forEach(f => console.log('  ' + f));
  process.exit(1);
}
console.log('\nall windows sound across every DST transition, a leap February and two year boundaries');

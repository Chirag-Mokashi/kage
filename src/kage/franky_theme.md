Theme kit. Build from these pieces; arrange, combine and restyle them freely, but start here instead of from nothing.

Rules:
- Never show a raw value. No true/false, no null, no ISO timestamps like 2026-11-14T02:40:00+00:00, no long decimals. Booleans become words or a mark; times become "3h 12m" or "9:40 PM"; percents become "33%".
- The raw value belongs only in the data-value attribute. What the person reads is the formatted text.
- Labels are short, uppercase, mono. Numbers use tabular figures.
- Empty and failed states are one plain sentence plus one quiet line saying why or what happens next. Never leave a state blank.
- A status light belongs in the card's header, not the page: call kage.status("on"), kage.status("off") or kage.status("err"). Any other value removes the light.

Pieces (CSS, use as is or adapt):
.k-big{font-family:var(--sans);font-weight:200;font-size:34px;letter-spacing:-1.5px;line-height:.9;color:rgba(246,248,252,.94);font-variant-numeric:tabular-nums}
.k-lab{font-family:var(--mono);font-size:9px;letter-spacing:.6px;text-transform:uppercase;color:rgba(228,234,245,.7)}
.k-val{font-family:var(--mono);font-size:9px;color:var(--muted);font-variant-numeric:tabular-nums}
.k-note{font-family:var(--mono);font-size:8px;letter-spacing:.4px;color:var(--faint)}
.k-msg{font-family:var(--mono);font-size:9.5px;line-height:1.6;color:var(--ink-2)}
.k-msg.err{color:var(--no)}
.k-row{display:grid;grid-template-columns:52px 1fr 30px;column-gap:8px;align-items:center;margin-bottom:4px}
.k-bar{position:relative;height:6px;border-radius:3px;background:rgba(220,228,240,.07)}
.k-bar>i{position:absolute;left:0;top:0;bottom:0;border-radius:3px;background:var(--accent);opacity:.85}
.k-lane{height:6px;border-radius:2px;background:rgba(220,228,240,.07);display:flex;gap:1px;overflow:hidden}
.k-lane>i{flex:1;border-radius:1px}
.k-lane>i.on{background:var(--accent);opacity:.85}
.k-mark{width:7px;height:7px;border-radius:50%;display:inline-block}
.k-mark.on{background:var(--ok)} .k-mark.off{border:1.2px solid var(--muted)} .k-mark.err{background:var(--no)}

Pieces (JavaScript helpers, already defined in the page: call them, do not copy them):
function kPct(n){ return (n == null || !isFinite(n)) ? "--" : Math.round(n) + "%"; }
function kLeft(iso){ var ms = Date.parse(iso) - Date.now(); if (!isFinite(ms)) return "--"; if (ms <= 0) return "now";
  var m = Math.round(ms / 60000), d = Math.floor(m / 1440), h = Math.floor((m % 1440) / 60);
  return d ? d + "d " + h + "h" : h ? h + "h " + (m % 60) + "m" : m + "m"; }
function kClock(iso){ var t = new Date(iso); if (isNaN(t)) return "--";
  return t.toLocaleTimeString([], {hour: "numeric", minute: "2-digit"}); }
function kDay(iso){ var t = new Date(iso); if (isNaN(t)) return "--";
  return t.toLocaleDateString([], {weekday: "short"}) + " " + t.toLocaleTimeString([], {hour: "numeric"}); }
function kBar(pct){ var b = document.createElement("div"), f = document.createElement("i"); b.className = "k-bar";
  f.style.width = Math.max(0, Math.min(100, pct || 0)) + "%"; b.appendChild(f); return b; }

Shapes that worked (pick one, or mix):
- headline: one .k-big value (a countdown or a number), a .k-note under it, then .k-row lines of label, .k-bar and .k-val.
- rows: one .k-row per item, label, bar or lane, value, with a .k-note under each.
- sentence: one short sentence with the key numbers in a brighter weight.

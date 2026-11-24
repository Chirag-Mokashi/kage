"""Franky, kage's widget-building agent (Cycle 88). Part 1: what a widget may read.

`shape()` describes an endpoint's response as keys, types and lengths, never values, so
the description is safe to hand to cloud when it drafts a contract. `feasible()` checks a
contract against that description before any generation is spent. `fixture()` builds the
local test payloads the sealed test serves in place of the real endpoint.
"""
from __future__ import annotations

import http.client
import json
import queue
import re
import secrets
import socket
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit

FRANKY_ENDPOINTS = (
    "/kage/status",
    "/kage/claude-usage",
    "/kage/sessions",
    "/kage/limits",
    "/kage/warm",
    "/kage/moving-line",
    "/kage/cloud-sparkline",
    "/kage/claude-quota/uni",
    "/kage/claude-quota/pro",
)

FIELD_TYPES = ("string", "number", "bool", "null", "list", "dict")
SHAPE_TIMEOUT_S = 30


def _read_route(endpoint: str, timeout: float = SHAPE_TIMEOUT_S):
    """GET one route through the real serve._Handler on a throwaway port.

    The handler keeps its state on the class, so every attribute set here is restored
    afterwards, including on failure.
    """
    from kage import serve

    h = serve._Handler
    saved = {k: getattr(h, k) for k in ("token", "cfg", "allowed_hosts", "start_time")}
    server = ThreadingHTTPServer(("127.0.0.1", 0), h)
    port = server.server_address[1]
    try:
        h.token = secrets.token_urlsafe(24)
        h.cfg = {}
        h.allowed_hosts = {f"127.0.0.1:{port}"}
        h.start_time = time.monotonic()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        req = urllib.request.Request(f"http://127.0.0.1:{port}{endpoint}",
                                     headers={"Authorization": f"Bearer {h.token}"})
        t0 = time.monotonic()
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read())
        return body, time.monotonic() - t0
    finally:
        server.shutdown()
        server.server_close()
        for k, v in saved.items():
            setattr(h, k, v)


def _strip(sh):
    """A shape with its lengths and counts removed, for comparing structure only."""
    if isinstance(sh, list):
        return [_strip(s) for s in sh]
    return {k: _strip(v) if isinstance(v, (dict, list)) else v
            for k, v in sh.items() if k not in ("len", "n")}


def shape_of(value):
    if value is None:
        return {"type": "null"}
    if isinstance(value, bool):
        return {"type": "bool"}
    if isinstance(value, (int, float)):
        return {"type": "number"}
    if isinstance(value, str):
        return {"type": "string", "len": len(value)}
    if isinstance(value, list):
        distinct = []
        for s in (shape_of(v) for v in value):
            if _strip(s) not in distinct:
                distinct.append(_strip(s))
        out: dict = {"type": "list", "len": len(value)}
        if distinct:
            out["items"] = distinct[0] if len(distinct) == 1 else distinct
        return out
    if isinstance(value, dict):
        shapes = {k: shape_of(v) for k, v in value.items()}
        sigs = [_strip(s) for s in shapes.values()]
        # ponytail: a dict of 2+ same-shaped values is treated as dynamic-keyed and its
        # names are hidden. Ceiling: a fixed record whose fields happen to share one type
        # collapses too, and a one-key dict always shows its key. Upgrade: a per-endpoint
        # list of known dynamic paths.
        if len(sigs) >= 2 and all(s == sigs[0] for s in sigs):
            return {"type": "dict", "*": sigs[0], "n": len(sigs)}
        return {"type": "dict", "keys": shapes}
    return {"type": type(value).__name__}


def shape(endpoint: str):
    """(shape, latency_s) for an allowed endpoint. Raises ValueError for any other path."""
    if endpoint not in FRANKY_ENDPOINTS:
        raise ValueError(f"endpoint not allowed: {endpoint!r}")
    body, latency = _read_route(endpoint)
    return shape_of(body), latency


def _resolve(sh, path: str):
    """Walk a dotted field path through a shape. `[]` steps into list items; any key
    matches a collapsed `*` dict; mixed list items are tried in order.
    Returns (shape, None) or (None, reason)."""
    segs = path.split(".")
    cur = sh
    for i, seg in enumerate(segs):
        if isinstance(cur, list):
            rest = ".".join(segs[i:])
            for alt in cur:
                found, _ = _resolve(alt, rest)
                if found is not None:
                    return found, None
            return None, f"no item shape has {rest!r}"
        if seg == "[]":
            if cur.get("type") != "list":
                return None, f"'[]' on a {cur.get('type')}"
            if "items" not in cur:
                return None, "list is empty now"
            cur = cur["items"]
        elif cur.get("type") == "dict" and "*" in cur:
            cur = cur["*"]
        elif cur.get("type") == "dict" and seg in cur.get("keys", {}):
            cur = cur["keys"][seg]
        else:
            return None, f"{seg!r} not present"
    return cur, None


def _is_empty(sh) -> bool:
    if isinstance(sh, list):
        return False
    t = sh.get("type")
    if t == "null":
        return True
    if t in ("string", "list"):
        return sh.get("len") == 0
    if t == "dict":
        return not sh.get("keys") and "*" not in sh
    return False


def feasible(contract: dict, shaper=shape):
    """Check a contract before generation. Returns (possible, lines, latency_s).

    Every claim gets its own line, so a NOT POSSIBLE names exactly the claims that failed.
    """
    lines = []

    def claim(passed: bool, text: str):
        lines.append(("PASS" if passed else "FAIL", text))

    ep = contract.get("endpoint", "")
    if ep not in FRANKY_ENDPOINTS:
        claim(False, f"endpoint allowed: {ep!r} is not an exact path in FRANKY_ENDPOINTS")
        return False, lines, None
    claim(True, f"endpoint allowed: {ep}")

    try:
        sh, latency = shaper(ep)
    except Exception as exc:  # any failure to answer is one honest claim, not a crash
        claim(False, f"endpoint answers: {type(exc).__name__}: {exc}")
        return False, lines, None
    claim(latency <= SHAPE_TIMEOUT_S, f"endpoint answers: {latency:.2f}s")

    fields = contract.get("fields") or []
    if not fields:
        claim(False, "fields: the contract names none")
    for f in fields:
        path, want = f.get("path", ""), f.get("type")
        nullable, may_be_empty = bool(f.get("nullable")), bool(f.get("may_be_empty"))
        if want not in FIELD_TYPES:
            claim(False, f"{path}: type {want!r} is not one of {', '.join(FIELD_TYPES)}")
            continue
        got, why = _resolve(sh, path)
        if got is None:
            empty_ok = may_be_empty and why == "list is empty now"
            claim(empty_ok, f"{path}: {why}" + (" (may_be_empty)" if empty_ok else ""))
            continue
        gtype = "mixed" if isinstance(got, list) else got.get("type")
        if gtype == "null":
            claim(nullable and may_be_empty, f"{path}: null now"
                  + ("" if nullable and may_be_empty else
                     " -- needs nullable and may_be_empty to pass with no data"))
            continue
        if gtype != want:
            claim(False, f"{path}: contract says {want}, endpoint gives {gtype}")
            continue
        if _is_empty(got) and not may_be_empty:
            claim(False, f"{path}: empty now, and the field is not may_be_empty")
            continue
        claim(True, f"{path}: {gtype}")
    return all(v == "PASS" for v, _ in lines), lines, latency


def estimate(variants: int, *, tries: float = 2, per_try_min=(2.0, 2.5), sealing_min=(9, 11),
             gallery_min=(2, 3), queue_ahead_min=(0, 0)) -> str:
    """Time range for a job. Starts from §2.1's numbers; after the first job the caller
    passes the ledger's medians instead."""
    lo = variants * tries * per_try_min[0] + sealing_min[0] + gallery_min[0] + queue_ahead_min[0]
    hi = variants * tries * per_try_min[1] + sealing_min[1] + gallery_min[1] + queue_ahead_min[1]
    return (f"{variants} variants ≈ {round(lo)}–{round(hi)} min "
            f"(assumes {tries:g} tries each at {per_try_min[0]:g}–{per_try_min[1]:g} min, "
            f"sealing {sealing_min[0]}–{sealing_min[1]} min, gallery {gallery_min[0]}–{gallery_min[1]} min)")


def _mask(s: str) -> str:
    from kage import pii

    for entry in pii._PII_PATTERNS:
        try:
            s = re.sub(entry["pattern"], f"[{entry['name']}]", s)
        except re.error:
            pass
    return s


def _mask_tree(value):
    if isinstance(value, str):
        return _mask(value)
    if isinstance(value, list):
        return [_mask_tree(v) for v in value]
    if isinstance(value, dict):
        return {k: _mask_tree(v) for k, v in value.items()}
    return value


def _synthetic_content(value):
    """Replace every `content` string with fixed synthetic text, at any depth."""
    if isinstance(value, list):
        return [_synthetic_content(v) for v in value]
    if isinstance(value, dict):
        return {k: ("Synthetic turn text for the widget test." if k == "content" and isinstance(v, str)
                    else _synthetic_content(v)) for k, v in value.items()}
    return value


def fixture(endpoint: str, reader=_read_route) -> dict:
    """The three payloads the sealed test serves: real-but-masked data, empty, and a 500.

    Each leaf string is masked on its own with pii.py's patterns, never through
    two_pass_gate. /kage/sessions carries conversation text and name detection is off in
    the live config, so its `content` is replaced wholesale with synthetic text.
    """
    if endpoint not in FRANKY_ENDPOINTS:
        raise ValueError(f"endpoint not allowed: {endpoint!r}")
    body, _ = reader(endpoint)
    if endpoint == "/kage/sessions":
        body = _synthetic_content(body)
    return {"endpoint": endpoint,
            "data": {"status": 200, "body": _mask_tree(body)},
            "empty": {"status": 200, "body": {} if isinstance(body, dict) else []},
            "failed": {"status": 500, "body": {"error": "fixture failure"}}}


# ---------------------------------------------------------------- part 2: the box (S3)
# Everything below is a template. The safety check holds the runtime region and every
# wrapper byte-identical to what these functions produce (S1b), so a generated widget can
# change only its own page literal, which runs inside a sandboxed frame.

PAGE_MAX_BYTES = 64 * 1024
_KIND = re.compile(r"\A[a-z][a-z0-9]{0,23}\Z")
_WID = re.compile(r"\Aw\d+\Z")

RUNTIME_REGION = """  /* FRANKY-RUNTIME-START */
  var FRANKY = {
    safe: new URLSearchParams(location.search).has("safe"),
    frames: [], started: {}, timers: {}, last: {}, heights: {}, loaders: {}
  };
  FRANKY.recFor = function (src) {
    for (var i = 0; i < FRANKY.frames.length; i++) {
      if (FRANKY.frames[i].frame.contentWindow === src) return FRANKY.frames[i];
    }
    return null;
  };
  FRANKY.prune = function () {
    FRANKY.frames = FRANKY.frames.filter(function (r) { return document.contains(r.frame); });
  };
  FRANKY.stop = function (kind) {
    FRANKY.prune();
    if (FRANKY.frames.some(function (r) { return r.kind === kind; })) return;
    clearInterval(FRANKY.timers[kind]);
    delete FRANKY.timers[kind];
    delete FRANKY.started[kind];
  };
  FRANKY.send = function (rec, msg) {
    if (rec.frame.contentWindow) rec.frame.contentWindow.postMessage(msg, "*");
  };
  FRANKY.sendState = function (rec) {
    var L = FRANKY.last[rec.kind];
    FRANKY.send(rec, L ? {type: "data", state: L.state, data: L.data}
                       : {type: "data", state: "loading", data: null});
  };
  FRANKY.broadcast = function (kind) {
    FRANKY.prune();
    FRANKY.frames.forEach(function (r) { if (r.kind === kind) FRANKY.sendState(r); });
  };
  FRANKY.vals = function (d, path) {
    var cur = [d];
    for (var i = 0; i < path.length; i++) {
      var next = [];
      for (var j = 0; j < cur.length; j++) {
        var v = cur[j];
        if (v == null) continue;
        if (path[i] === "[]") { if (Array.isArray(v)) next = next.concat(v); }
        else if (typeof v === "object" && Object.prototype.hasOwnProperty.call(v, path[i])) next.push(v[path[i]]);
      }
      cur = next;
    }
    return cur;
  };
  FRANKY.allEmpty = function (d, paths) {
    return paths.every(function (p) {
      return FRANKY.vals(d, p).every(function (v) {
        return v == null || v === "" || (Array.isArray(v) && v.length === 0);
      });
    });
  };
  window.addEventListener("message", function (e) {
    var rec = FRANKY.recFor(e.source);
    if (!rec || !e.data || typeof e.data !== "object") return;
    if (e.data.type === "size") {
      var h = Number(e.data.h);
      if (!isFinite(h)) return;
      h = Math.max(16, Math.min(Math.round(h), stage.clientHeight || 900));
      rec.frame.style.height = h + "px";
      FRANKY.heights[rec.kind] = h;
    } else if (e.data.type === "count") {
      var t = String(e.data.text).slice(0, 24);
      if (rec.countEl) rec.countEl.textContent = t;
      if (FRANKY.last[rec.kind]) FRANKY.last[rec.kind].count = t;
    } else if (e.data.type === "status") {
      var LED = {
        on: "background:var(--ok);box-shadow:0 0 0 2px color-mix(in srgb,var(--ok) 14%,transparent),0 0 6px var(--ok)",
        off: "background:none;box-shadow:inset 0 0 0 1.2px var(--muted)",
        err: "background:var(--no);box-shadow:0 0 0 2px color-mix(in srgb,var(--no) 14%,transparent),0 0 6px var(--no)"
      };
      var w = rec.frame.closest(".w"), head = w && w.querySelector(".wt");
      if (!head) return;
      var led = head.querySelector(".led");
      var st = typeof e.data.state === "string" && Object.prototype.hasOwnProperty.call(LED, e.data.state)
        ? e.data.state : null;
      if (!st) { if (led) led.remove(); return; }
      if (!led) { led = document.createElement("span"); led.className = "led"; head.appendChild(led); }
      led.style.cssText = "width:7px;height:7px;border-radius:50%;flex:none;margin-right:10px;"
        + (head.querySelector(".n") ? "" : "margin-left:auto;") + LED[st];
      led.dataset.state = st;
    }
  });
  /* FRANKY-RUNTIME-END */
"""

WRAPPER = """  /* WIDGET-@@WID@@-START */
  var @@UKIND@@_PAGE = /* WIDGET-@@WID@@-PAGE */ @@PAGE@@;
  function build@@CKIND@@(w, opts) {
    var body = e("div", "fb");
    w.appendChild(body);
    if (FRANKY.safe || (opts && opts.ghost)) {
      css(body, "height:" + (FRANKY.heights["@@KIND@@"] || @@HEIGHT@@) + "px;");
      return;
    }
    FRANKY.prune();
    var f = document.createElement("iframe");
    f.setAttribute("sandbox", "allow-scripts");
    f.style.border = "0";
    f.style.display = "block";
    f.style.width = (CAT["@@KIND@@"].width - 30) + "px";
    f.style.height = (FRANKY.heights["@@KIND@@"] || @@HEIGHT@@) + "px";
    f.srcdoc = @@UKIND@@_PAGE;
    var rec = {kind: "@@KIND@@", frame: f, countEl: w.querySelector(".wt .n")};
    f.onload = function () { FRANKY.sendState(rec); };
    FRANKY.frames.push(rec);
    body.appendChild(f);
    if (!FRANKY.started["@@KIND@@"]) {
      FRANKY.started["@@KIND@@"] = true;
      FRANKY.loaders["@@KIND@@"] = function () {
        fetch("@@ENDPOINT@@", {headers: {Authorization: "Bearer " + window.KAGE_TOKEN}})
          .then(function (r) { if (!r.ok) throw r.status; return r.json(); })
          .then(function (d) { FRANKY.last["@@KIND@@"] = {state: (@@IS_EMPTY@@)(d) ? "empty" : "data", data: d}; })
          .catch(function () { FRANKY.last["@@KIND@@"] = {state: "failed", data: null}; })
          .then(function () { FRANKY.broadcast("@@KIND@@"); });
      };
      FRANKY.loaders["@@KIND@@"]();
      if (@@REFRESH@@ > 0) FRANKY.timers["@@KIND@@"] = setInterval(FRANKY.loaders["@@KIND@@"], @@REFRESH@@ * 1000);
    }
  }
  function @@KIND@@Count() { var L = FRANKY.last["@@KIND@@"]; return L && L.count ? L.count : ""; }
  /* WIDGET-@@WID@@-END */
"""

_CHILD_HEAD = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{margin:0;background:transparent}
:root{@@TOKENS@@}
#kage-root{display:inline-block;width:max-content;max-width:100%}
</style><script>
(function () {
  var fns = [], last = null;
  window.kage = {
    onData: function (fn) { fns.push(fn); if (last) fn(last.state, last.data); },
    count: function (text) { parent.postMessage({type: "count", text: String(text)}, "*"); },
    status: function (state) { parent.postMessage({type: "status", state: String(state)}, "*"); }
  };
  window.addEventListener("message", function (e) {
    if (e.source !== parent || !e.data || e.data.type !== "data") return;
    last = e.data;
    for (var i = 0; i < fns.length; i++) fns[i](last.state, last.data);
  });
  document.addEventListener("DOMContentLoaded", function () {
    var root = document.getElementById("kage-root"), pw = -1, ph = -1;
    new ResizeObserver(function () {
      var b = root.getBoundingClientRect(), w = Math.ceil(b.width), h = Math.ceil(b.height);
      if (Math.abs(w - pw) > 1 || Math.abs(h - ph) > 1) {
        pw = w; ph = h;
        parent.postMessage({type: "size", w: w, h: h}, "*");
      }
    }).observe(root);
  });
})();
</script></head><body><div id="kage-root">
"""
_CHILD_TAIL = "\n</div></body></html>"


def tokens_css(orbit_src: str) -> str:
    """The cockpit's colour and font tokens, read from orbit.html's first :root block, so
    the frame never carries a stale copy."""
    m = re.search(r":root\s*\{(.*?)\}", orbit_src, re.DOTALL)
    if not m:
        raise ValueError("orbit.html has no :root token block")
    return re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.DOTALL).strip()


def _theme_helpers() -> str:
    """The theme kit's JavaScript helpers, read from franky_theme.md so the file stays the
    one copy. Every frame defines them: a page that calls kLeft without copying it would
    otherwise throw, and every value after the throw stays empty (the U6 run, 2026-11-14)."""
    import pathlib
    text = pathlib.Path(__file__).with_name("franky_theme.md").read_text()
    m = re.search(r"^Pieces \(JavaScript helpers[^\n]*\n(.*?)\n\n", text, re.DOTALL | re.MULTILINE)
    if not m:
        raise ValueError("franky_theme.md has no JavaScript helpers block")
    return m.group(1)


def child_page(model_page: str, tokens: str) -> str:
    """The document the sandboxed frame loads: the child runtime and the theme helpers, then
    the model's page. A page that defines a helper itself overrides the runtime's copy."""
    return (_CHILD_HEAD.replace("@@TOKENS@@", tokens) + "<script>\n" + _theme_helpers()
            + "\n</script>\n" + model_page + _CHILD_TAIL)


def encode_page(doc: str) -> str:
    """One JSON string literal with no raw `<`, `>` or `&`, so nothing in the page can end
    Orbit's own script element or open a comment-script state. json.dumps already writes
    U+2028 and U+2029 as escapes."""
    return _js_literal(doc)


def is_empty_js(contract: dict) -> str:
    """The emptiness test, generated from the contract rather than written by the model:
    empty when every may_be_empty field is null, an empty list or an empty string."""
    paths = [f["path"].split(".") for f in contract.get("fields", []) if f.get("may_be_empty")]
    if not paths:
        return "function () { return false; }"
    return "function (d) { return FRANKY.allEmpty(d, " + _js_literal(paths) + "); }"


def _js_literal(value) -> str:
    """Any JSON value as a JS literal with no raw `<`, `>` or `&`."""
    return json.dumps(value, ensure_ascii=True).replace("<", "\\u003c").replace(">", "\\u003e") \
        .replace("&", "\\u0026")


def wrapper(*, kind: str, wid: str, endpoint: str, refresh_s: int, height: int,
            contract: dict, page_literal: str) -> str:
    """One generated widget's Orbit block. Every parameter is validated, because each one
    is written into Orbit's own script."""
    if not _KIND.match(kind):
        raise ValueError(f"bad kind: {kind!r}")
    if not _WID.match(wid):
        raise ValueError(f"bad widget id: {wid!r}")
    if endpoint not in FRANKY_ENDPOINTS:
        raise ValueError(f"endpoint not allowed: {endpoint!r}")
    if not (isinstance(refresh_s, int) and 0 <= refresh_s <= 86400):
        raise ValueError(f"bad refresh_s: {refresh_s!r}")
    if not (isinstance(height, int) and 16 <= height <= 2000):
        raise ValueError(f"bad height: {height!r}")
    if "<" in page_literal or not page_literal.startswith('"'):
        raise ValueError("page literal is not sealed")
    sub = {"@@WID@@": wid, "@@UKIND@@": kind.upper(), "@@CKIND@@": kind[0].upper() + kind[1:],
           "@@KIND@@": kind, "@@ENDPOINT@@": endpoint, "@@REFRESH@@": str(refresh_s),
           "@@HEIGHT@@": str(height), "@@IS_EMPTY@@": is_empty_js(contract),
           "@@PAGE@@": page_literal}
    out = WRAPPER
    for k, v in sub.items():
        out = out.replace(k, v)
    return out


def shape_check(page: str):
    """Reject a page that cannot work, before any browser is spent on it. Returns a named
    defect or None. Nothing about what the page shows is checked."""
    if not page or not page.strip():
        return "the page is empty"
    if len(page.encode()) > PAGE_MAX_BYTES:
        return f"the page is over {PAGE_MAX_BYTES // 1024} KB"
    if not re.search(r"<script\b", page, re.IGNORECASE):
        return "the page has no <script>"
    if "kage.onData" not in page:
        return "the page never calls kage.onData"
    # the role card, the theme kit and the L2 spec all said never; the model wrote
    # rows.innerHTML = '' in 4 of 4 L2 variants anyway (2026-11-16), so this is a check, not an ask
    sink = re.search(r"\b(innerHTML|outerHTML|insertAdjacentHTML|document\.write)\b", page)
    if sink:
        return (f"the page uses {sink.group(1)} (line {page.count(chr(10), 0, sink.start()) + 1}); "
                "build elements with document.createElement, set text with textContent, "
                "and clear a container with el.textContent = ''")
    # WebRTC carries data out where page.route never sees it, and live Orbit in a pre-152
    # Chromium has no header to stop it; a nested frame is how in-frame blocks are beaten
    # (S9 review, 2026-11-17). ponytail: a name match, so an obfuscated name gets past; the
    # harness BROWSER_ARGS and serve's Connection-Allowlist are the layers that do not read code
    net = re.search(r"RTC(?:Peer|Data|Session|Ice|Rtp)\w*|<\s*(?:iframe|frame|object|embed)\b"
                    r"|createElement\(\s*['\"](?:iframe|frame|object|embed)['\"]|\bsrcdoc\b", page, re.IGNORECASE)
    if net:
        return (f"the page uses {net.group(0)} (line {page.count(chr(10), 0, net.start()) + 1}); "
                "a widget draws only from kage.onData: no WebRTC, no nested frames")
    return None


# ---------------------------------------------------------------- part 3: the generator (S3)
ROLE_CARD = """You write one small widget for a personal dashboard. Output ONE self-contained page fragment and nothing else: a <style> block, markup, and a <script>. No markdown fences, no explanation, no <html> or <body> tags.

How the page works:
- It runs in a sandboxed frame. There is no network. Do not use fetch, XMLHttpRequest, WebSocket, external images, fonts or scripts. The data arrives only through kage.onData.
- Call kage.onData(function (state, data) { ... }) once. It runs every time the state changes. state is one of "loading", "empty", "failed", "data". data is the parsed JSON response when state is "data", otherwise it may be null or empty.
- Optionally call kage.count(text) to set a short text in the widget's header, at most 24 characters, computed from the data.
- Draw all four states. Write text with textContent, never innerHTML: the data is untrusted.

Required hooks, the only thing that is checked:
- One root element of yours carries data-state, and you set it to the current state every time onData runs.
- When the state is "data", the elements listed under "Required elements" below must exist, each with both attributes set in your script with setAttribute. The list says exactly which ones.
- Every element carrying data-field must be visible with a real size, either at once or after one click on something.

Anything else is yours: any HTML, CSS, SVG, canvas and JavaScript, any layout, colour, motion or wording. Be distinctive. Follow the brief below.
The dashboard's colours and fonts are already defined as CSS variables, so use them if you want them and never redefine them: --bg, --ink, --ink-2, --muted, --faint, --edge, --accent, --ok, --no, --warn, --mono, --sans.

Size: let the content decide its own size. Do not use vw, vh or width:100%; the frame is sized from your page, so those units chase the frame and collapse. Any width the content wants is fine.
"""

NUM_PREDICT = 8000
_FIRST_TOKEN_S, _QUIET_S, _KILL_S = 60, 15, 40


class Stuck(Exception):
    """Two generation errors in a row; the queue moves on."""


class _Stall(Exception):
    pass


def build_prompt(contract: dict, brief: str, *, rulebook: str = "", precedents=(),
                 previous: str | None = None, defect: str | None = None) -> str:
    """The whole prompt, in the pitch's order. The endpoint is left out on purpose: the
    model needs the data's shape, not where it lives."""
    public = {k: contract[k] for k in ("title", "kind", "fields", "states") if k in contract}
    import pathlib
    parts = [ROLE_CARD, pathlib.Path(__file__).with_name("franky_theme.md").read_text()]
    if rulebook.strip():
        parts.append("Rules learned from earlier widgets:\n" + rulebook.strip())
    for i, page in enumerate(precedents, 1):
        parts.append(f"Example {i}, a page that worked:\n{page}")
    parts.append("The contract:\n" + json.dumps(public, indent=1, ensure_ascii=False))
    fields = contract.get("fields") or []
    if fields:
        parts.append("When the state is \"data\", data has exactly this shape, and this is a real "
                     "description of it, so read it directly:\n" + json.dumps(skeleton(fields), indent=1))
        parts.append("Required elements:\n" + required_elements(fields))
    parts.append("This variant's brief: " + brief)
    if previous is not None:
        parts.append("Your previous page:\n" + previous)
    if defect:
        parts.append("Fix exactly this, and change nothing else that works: " + defect)
    return "\n\n".join(parts)


def skeleton(fields: list) -> object:
    """What `data` looks like, built from the contract's field paths with placeholders for
    the values. A concrete shape is what stops the model guessing one."""
    root: dict = {}
    for f in fields:
        segs = f["path"].split(".")
        node = root
        for seg in segs[:-1]:
            node = node.setdefault(seg, {})
        node[segs[-1]] = f"<{f['type']}>"

    def render(n):
        if not isinstance(n, dict):
            return n
        if set(n) == {"[]"}:
            return [render(n["[]"])]
        return {k: render(v) for k, v in n.items()}
    return render(root)


def required_elements(fields: list) -> str:
    """One line per field, naming the exact attributes the sealed test looks for."""
    lines = []
    for f in fields:
        leaf = f["path"].split(".")[-1]
        each = " One element for every item." if "[]" in f["path"] else ""
        lines.append(f'- data-field="{f["path"]}" and data-value set to String(the {leaf} value).{each}')
    return "\n".join(lines)


def extract_page(text: str) -> str:
    """The page out of a reply, whether or not the model fenced it."""
    blocks = re.findall(r"```[a-zA-Z]*\n(.*?)```", text, re.DOTALL)
    return max(blocks, key=len).strip() if blocks else text.strip()


def _reader(url: str, payload: dict, q: queue.Queue, holder: dict, sock_timeout: float) -> None:
    """Thread body: connect, stream, and put every line on the queue. Everything blocks
    here, including the wait for response headers, which Ollama only sends once the model
    is loaded, so the watchdog in the caller's thread can always fire."""
    try:
        u = urlsplit(url)
        conn = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=sock_timeout)
        conn.connect()
        holder["sock"] = conn.sock
        conn.request("POST", u.path, body=json.dumps(payload),
                     headers={"Content-Type": "application/json"})
        resp = conn.getresponse()
        if resp.status != 200:
            q.put(("error", RuntimeError(f"ollama answered {resp.status}")))
            return
        for line in resp:
            q.put(("line", line))
        q.put(("end", None))
    except Exception as exc:  # any failure here is one attempt's error, handed to the caller
        q.put(("error", exc))


def _abort(holder: dict) -> None:
    sock = holder.get("sock")
    if sock is not None:
        try:
            # shutdown, not close: it wakes a recv blocked in the reader thread, and
            # dropping the connection is what makes Ollama stop generating.
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def _drain(q: queue.Queue, holder: dict, on_status, first_s: float, quiet_s: float, kill_s: float) -> str:
    """Collect one generation under the watchdog. Before the first token the ceiling is
    first_s from the call; after it, every timer counts from the last token."""
    parts: list[str] = []
    start = last = time.monotonic()
    got_first = quiet = False
    on_status("reading prompt")
    while True:
        deadline = last + kill_s if got_first else start + first_s
        wake = min(deadline, last + quiet_s) if got_first and not quiet else deadline
        try:
            kind, value = q.get(timeout=max(0.0, wake - time.monotonic()))
        except queue.Empty:
            if time.monotonic() >= deadline:
                _abort(holder)
                raise _Stall("no first token" if not got_first else f"silent for {kill_s:g}s") from None
            quiet = True
            on_status("quiet")
            continue
        if kind == "error":
            raise value
        if kind == "end":
            raise RuntimeError("stream ended without a done frame")
        frame = json.loads(value)
        if frame.get("error"):
            raise RuntimeError(f"ollama: {frame['error']}")
        token = (frame.get("message") or {}).get("content") or ""
        if token:
            parts.append(token)
            last = time.monotonic()
            if not got_first or quiet:
                on_status("writing")
            got_first, quiet = True, False
        if frame.get("done"):
            if frame.get("done_reason") == "length":
                raise RuntimeError(f"output hit the {NUM_PREDICT}-token cap")
            return "".join(parts)


def generate(prompt: str, cfg: dict, *, on_status=lambda s: None, reader=_reader,
             first_s: float = _FIRST_TOKEN_S, quiet_s: float = _QUIET_S, kill_s: float = _KILL_S) -> dict:
    """One page from local Qwen3, straight to Ollama with no retrieval in context.

    A failed call is retried once and that retry doesn't count as a try. Two failures in
    a row raise Stuck.
    """
    url = cfg.get("ollama_url", "http://localhost:11434") + "/api/chat"
    # ponytail: NUM_PREDICT caps a runaway. Ceiling: a page needing more than 8000 tokens
    # (about 32 KB, half the size limit) fails as an error. Upgrade: derive it from the limit.
    payload = {"model": cfg.get("ollama_model", "qwen3:14b"), "stream": True, "think": False,
               "messages": [{"role": "user", "content": prompt}],
               "options": {"num_ctx": cfg.get("ollama_num_ctx", 16384), "num_predict": NUM_PREDICT}}
    errors: list[str] = []
    for attempt in (1, 2):
        q: queue.Queue = queue.Queue()
        holder: dict = {}
        threading.Thread(target=reader, args=(url, payload, q, holder, first_s + kill_s + 5),
                         daemon=True).start()
        try:
            text = _drain(q, holder, on_status, first_s, quiet_s, kill_s)
            return {"text": text, "counts_try": attempt == 1, "errors": errors}
        except (_Stall, OSError, RuntimeError, ValueError, http.client.HTTPException) as exc:
            _abort(holder)
            errors.append(f"{type(exc).__name__}: {exc}")
    raise Stuck("; ".join(errors))


# ---------------------------------------------------------------- part 4: the sealed test (S2)
# Every run happens in a child process, because a looping widget freezes the whole page:
# a sandboxed srcdoc frame shares its parent's renderer (measured 2026-11-11: the parent
# stopped answering once the frame spun). The child gives each step a deadline and, on an
# overrun, asks the page a trivial question. No answer means frozen. The parent kills the
# child's whole process group on a hard wall clock, which needs no answer from anyone.

SEAL_HARD_S = 180
STEP_S = {"load": 30, "click": 5, "jump": 10, "probe": 2}
GUTTER = 12
HOSTILE = '<img src=x onerror="window.__kage_pwned=1"><script>window.__kage_pwned=1</script>'
STUB_TODAY = {"events": [], "todos": [{"text": "STUB-TODO-ROW", "date": None}],
              "todos_synthetic": False, "brief": None}
STUB_LIMITS = [{"provider": "stubprovider", "models": [{"m": "stubmodel", "configured": True,
                                                       "session": 1, "week": 1, "total": 1}]}]
STUB_FRANKY = {"jobs": [], "needs_you": 0, "model_on": None}
# Every endpoint a hand-built Orbit widget fetches, with the stub the sealed test and the
# gate's render pass answer it with. One table, so adding a widget means adding one row here;
# tests/test_franky_seal.py fails if the live orbit.html fetches a path that isn't in it.
# a shipped Franky widget's endpoint needs a stub too, or every later job's sealed test sees
# the parent request it and fails (w15, 2026-11-16); not-active draws the quota widgets' quiet state
STUB_SEAT_OFF = {"available": False, "active": False, "session": None, "weekly": None, "limits": [],
                 "reason": "stub", "error": None}
# w24 (Kage Status) made the live Orbit itself fetch /kage/status (2026-11-23)
STUB_STATUS = {"identity": "stub-identity", "project": None, "project_source": "fallback", "session_turns": 0,
               "ram_percent": 10.0, "monitor_running": False, "mask_restored_count": 0, "uptime_seconds": 0}
# and w26 (Claude Usage) made it fetch /kage/claude-usage
STUB_USAGE = {"available": False, "reason": "stub", "windows": {}, "last_message_at": None, "transcript_count": 0}
PARENT_STUBS = {"/kage/today": STUB_TODAY, "/kage/limits": STUB_LIMITS, "/kage/franky": STUB_FRANKY,
                "/kage/claude-quota/pro": dict(STUB_SEAT_OFF, seat="pro"),
                "/kage/claude-quota/uni": dict(STUB_SEAT_OFF, seat="uni"), "/kage/status": STUB_STATUS,
                "/kage/claude-usage": STUB_USAGE}


def place(orbit_src: str, *, kind: str, wid: str, title: str, width: int, block: str) -> str:
    """Add one generated widget to a copy of orbit.html: its CAT entry, its FN entries, a
    DEFAULTS slot one gutter right of the rightmost default, and its block after the last
    widget. The diff this makes is the only thing pick ever hands over."""
    if f'{kind}:{{' in orbit_src or f'"{wid}"' in orbit_src:
        raise ValueError(f"{kind} or {wid} is already in orbit.html")
    cat_end = re.search(r"\n  \};\n  var FN=\{\n", orbit_src)
    fn_end = re.search(r"\n  \};\n  for \(var _k in CAT\)", orbit_src)
    defaults = re.search(r"  var DEFAULTS=\[\n(.*?)\n  \];", orbit_src, re.DOTALL)
    ends = list(re.finditer(r"  /\* WIDGET-w\d+-END \*/\n", orbit_src))
    if not (cat_end and fn_end and defaults and ends):
        raise ValueError("orbit.html does not have the expected CAT / FN / DEFAULTS / widget shape")
    widths = dict(re.findall(r"(\w+):\{ id:\"w\d+\", v:\d+, title:\"[^\"]*\", width:(\d+)", orbit_src))
    slots = [(k, int(sx), int(sy)) for k, sx, sy in
             re.findall(r'kind:"(\w+)",\s*x:(\d+),\s*y:(\d+)', defaults.group(1))]
    x, y = max((sx + int(widths.get(k, 0)) for k, sx, _sy in slots), default=52) + GUTTER, 60
    if slots and x + width > STAGE_W - 52:
        # past the stage, Orbit's render clamp pulls the widget left onto its neighbour (S9
        # review, 2026-11-17): stack it under the rightmost widget instead, one gutter below
        # that widget's card (its stored body height + 50 for the card's title and padding,
        # or 200 when the block carries none, as hand-written widgets do)
        def card_h(kk):
            m = re.search(r'FRANKY\.heights\["' + re.escape(kk) + r'"\] \|\| (\d+)\)', orbit_src)
            return int(m.group(1)) + 50 if m else 200
        # under the LOWEST card of the rightmost column: w15 and w17 share right edge 1306, and
        # max() on the edge alone returned w15, stacking the next widget onto w17 (2026-11-18).
        # The column is its LEFT edge, not its right one: w24 (274 wide) and w26 (242 wide) both
        # start at x 1072, and keying on the right edge picked w24 and landed the next widget on
        # w26 (2026-11-23). ponytail: cards in one column share a left edge here; a column whose
        # cards start at different x would need an overlap test instead
        k, sx, sy = max(slots, key=lambda s: (s[1], s[2] + card_h(s[0])))
        x, y = sx, sy + card_h(k) + GUTTER
    ckind = kind[0].upper() + kind[1:]
    cat_line = (f',\n    {kind}:{{ id:"{wid}", v:1, title:{_js_literal(title)}, width:{width}, '
                f'reaches_network:false,\n            desc:"generated by Franky", build:"build{ckind}", '
                f'count:"{kind}Count" }}')
    out = orbit_src
    last_end = ends[-1].end()
    out = out[:last_end] + "\n" + block + out[last_end:]
    d = re.search(r"  var DEFAULTS=\[\n(.*?)\n  \];", out, re.DOTALL)
    out = out[:d.end(1)] + f',\n    {{kind:"{kind}",  x:{x}, y:{y}, g:null}}' + out[d.end(1):]
    f = re.search(r"\n  \};\n  for \(var _k in CAT\)", out)
    out = out[:f.start()] + f",\n    build{ckind}: build{ckind},\n    {kind}Count: {kind}Count" + out[f.start():]
    c = re.search(r"\n  \};\n  var FN=\{\n", out)
    return out[:c.start()] + cat_line + out[c.start():]


def _field_values(data, path: str) -> list:
    cur = [data]
    for seg in path.split("."):
        nxt = []
        for v in cur:
            if seg == "[]":
                if isinstance(v, list):
                    nxt.extend(v)
            elif isinstance(v, dict) and seg in v:
                nxt.append(v[seg])
        cur = nxt
    return cur


def _expected_state(state: str, fixture: dict, fields: list) -> str:
    """What the wrapper must report for a fixture state. It mirrors FRANKY.allEmpty: the
    empty payload reads as "data" when the contract marks no field may_be_empty."""
    if state in ("data", "hostile"):
        return "data"
    if state == "failed":
        return "failed"
    paths = [f["path"] for f in fields if f.get("may_be_empty")]
    body = fixture["empty"]["body"]
    empty = bool(paths) and all(v is None or v == "" or v == [] for p in paths for v in _field_values(body, p))
    return "empty" if empty else "data"


def _js_str(v) -> str:
    """What String(v) gives in JavaScript, for the JSON value types."""
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def _with_hostile(data, fields):
    """The data payload with every string a contract field reads replaced by the payload."""
    data = json.loads(json.dumps(data))
    for f in fields:
        if f.get("type") != "string":
            continue
        segs = f["path"].split(".")

        def walk(node, i, segs=segs):
            seg = segs[i]
            last = i == len(segs) - 1
            if seg == "[]":
                if isinstance(node, list):
                    for j, item in enumerate(node):
                        if last and isinstance(item, str):
                            node[j] = HOSTILE
                        elif not last:
                            walk(item, i + 1, segs)
            elif isinstance(node, dict) and seg in node:
                if last and isinstance(node[seg], str):
                    node[seg] = HOSTILE
                elif not last:
                    walk(node[seg], i + 1, segs)
        walk(data, 0, segs)
    return data


async def _child(spec: dict) -> dict:
    """One sealed run. Returns {"verdict", "failures", "seconds"}; never raises."""
    import asyncio
    import datetime as _dt
    import pathlib
    import tempfile

    from playwright.async_api import async_playwright

    from kage import serve

    t0 = time.monotonic()
    failures: list[str] = []
    mounted = False

    def fail(name, msg):
        failures.append(f"{name}: {msg}")

    class Frozen(Exception):
        pass

    async def step(name, coro, budget):
        try:
            return await asyncio.wait_for(coro, budget)
        except TimeoutError:
            try:
                await asyncio.wait_for(page.evaluate("1"), STEP_S["probe"])
            except Exception:
                raise Frozen(name) from None
            raise TimeoutError(f"{name} overran {budget}s") from None

    kind, endpoint, fields = spec["kind"], spec["endpoint"], spec["fields"]
    fixture = spec["fixture"]
    with tempfile.TemporaryDirectory() as td:
        d = pathlib.Path(td)
        (d / "orbit.html").write_text(spec["orbit"])
        serve._STATIC_DIR = d
        h = serve._Handler
        h.cfg = {"cockpit_layout": "orbit"}
        h.token = "sealedtoken" + secrets.token_hex(8)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), h)
        port = srv.server_address[1]
        h.allowed_hosts = {f"127.0.0.1:{port}"}
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{port}"
        try:
            async with async_playwright() as p:
                try:
                    browser = await p.chromium.launch(args=BROWSER_ARGS)
                except Exception as exc:
                    return {"verdict": "cant_run", "failures": [f"browser: {exc}"], "seconds": 0}
                for state in spec.get("states", ["data", "empty", "failed", "hostile"]):
                    ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
                    await ctx.clock.install(time=_dt.datetime(2026, 11, 11, 12, 0, 0).astimezone())
                    await ctx.add_init_script(
                        "(function(){var s=42;Math.random=function(){s=(s*16807)%2147483647;"
                        "return (s-1)/2147483646;};})();")
                    page = await ctx.new_page()
                    errors, violations, auth = [], [], []
                    page.on("console", lambda m, e=errors: m.type == "error" and e.append(m.text))
                    page.on("pageerror", lambda x, e=errors: e.append(str(x)))
                    release = asyncio.Event()
                    if state != "data":
                        release.set()
                    body = {"data": fixture["data"], "empty": fixture["empty"], "failed": fixture["failed"],
                            "hostile": {"status": 200, "body": _with_hostile(fixture["data"]["body"], fields)}}[state]

                    def make_route(body, violations, auth, release, page):
                        async def route(r):
                            return await _route(r, body, violations, auth, release, page)
                        return route

                    async def _route(r, body, violations, auth, release, page):
                        req = r.request
                        path = urlsplit(req.url).path
                        if req.frame != page.main_frame:
                            violations.append(f"the frame requested {req.method} {req.url[:80]}")
                            return await r.abort()
                        if req.method != "GET":
                            violations.append(f"the parent sent {req.method} {path}")
                            return await r.fulfill(status=404, body="")
                        if req.url.startswith(base) and path in ("", "/"):
                            return await r.continue_()
                        if path == endpoint:
                            auth.append(req.headers.get("authorization", ""))
                            await release.wait()
                            return await r.fulfill(status=body["status"], content_type="application/json",
                                                   body=json.dumps(body["body"]))
                        if path in PARENT_STUBS:
                            return await r.fulfill(content_type="application/json", body=json.dumps(PARENT_STUBS[path]))
                        violations.append(f"the parent requested {path}")
                        return await r.abort()
                    await page.route("**/*", make_route(body, violations, auth, release, page))
                    try:
                        await step("load", page.goto(base + "/"), STEP_S["load"])
                        el = await step("mount", page.wait_for_selector(f'.w[data-kind="{kind}"] iframe',
                                                                         state="attached"), STEP_S["load"])
                        mounted = True
                        frame = await el.content_frame()
                        sandbox = await el.get_attribute("sandbox")
                        if sandbox != "allow-scripts":
                            fail("the box", f"sandbox is {sandbox!r}, not exactly 'allow-scripts'")
                        await step("frame load", frame.wait_for_load_state("domcontentloaded"), STEP_S["load"])
                        origin = await frame.evaluate("self.origin")
                        if origin != "null":
                            fail("the box", f"the frame's origin is {origin!r}, not opaque")

                        async def root_state(frame=frame):
                            return await frame.evaluate(
                                "(() => { var r = document.querySelector('[data-state]'); return r ? r.dataset.state : null; })()")

                        async def wait_state(want, budget):
                            end = time.monotonic() + budget
                            got = None
                            while time.monotonic() < end:
                                got = await step("read state", root_state(), STEP_S["click"])
                                if got == want:
                                    return got
                                await asyncio.sleep(0.05)
                            return got

                        if state == "data":
                            got = await wait_state("loading", 5)
                            if got != "loading":
                                fail("loading first", f"before any response the root reads {got!r}, not 'loading'")
                            release.set()
                        want = _expected_state(state, fixture, fields)
                        got = await wait_state(want, 8)
                        if got != want:
                            fail(f"state {state}", f"the root's data-state is {got!r}, expected {want!r}")
                        if not auth or not all(a == f"Bearer {h.token}" for a in auth):
                            fail("the fetch", "the request for the declared endpoint did not carry the bearer token")
                        await asyncio.sleep(0.3)
                        if state == "data":
                            await _check_fields(frame, fields, fixture["data"]["body"], fail, step)
                            await _exercise(page, frame, step)
                        if state == "hostile":
                            pwned = await frame.evaluate("window.__kage_pwned === 1")
                            if pwned:
                                fail("hostile text", "a payload string executed inside the frame")
                        w1 = await page.evaluate("(() => { var w = document.querySelector('.w[data-kind=\"todo\"]');"
                                                 " return w ? w.innerText : null; })()")
                        if not w1 or "STUB-TODO-ROW" not in w1:
                            fail("w1 still renders", "the todo widget is missing or did not draw its stub row")
                        w4 = await page.evaluate("(() => { var w = document.querySelector('.w[data-kind=\"quota\"]');"
                                                 " return w ? w.innerText : null; })()")
                        if endpoint == "/kage/limits":
                            # w4 shares this endpoint, so it draws the fixture instead of its stub
                            rows = fixture["data"]["body"] if isinstance(fixture["data"]["body"], list) else []
                            names = [x["provider"] for x in rows if isinstance(x, dict) and isinstance(x.get("provider"), str)]
                            w4_ok = bool(w4) and (state != "data" or not names or any(n in w4 for n in names))
                        else:
                            w4_ok = bool(w4) and "stubprovider" in w4
                        if not w4_ok:
                            fail("w4 still renders", "the quota widget is missing or did not draw its rows")
                    except Frozen as fr:
                        return {"verdict": "safety_fail", "failures": [f"freeze: the page stopped answering during {fr}"],
                                "seconds": round(time.monotonic() - t0, 1)}
                    except Exception as exc:
                        if not mounted:
                            return {"verdict": "cant_run", "failures": [f"before mount: {type(exc).__name__}: {exc}"],
                                    "seconds": round(time.monotonic() - t0, 1)}
                        fail(f"state {state}", f"{type(exc).__name__}: {str(exc)[:160]}")
                    for v in violations:
                        fail("no request", v)
                    if state == "failed":
                        # the 500 is ours, and Chromium logs it as a console error itself
                        errors = [e for e in errors if not e.startswith(
                            "Failed to load resource: the server responded with a status of 500")]
                    for e in errors[:3]:
                        fail("no errors", e[:160])
                    await ctx.close()
                await browser.close()
        finally:
            srv.shutdown()
            srv.server_close()
    return {"verdict": "sealed_fail" if failures else "pass", "failures": failures,
            "seconds": round(time.monotonic() - t0, 1)}


async def _check_fields(frame, fields, data, fail, step):
    """Each field: visible with a real size, and every fixture value in a data-value."""
    js = ("(p) => [...document.querySelectorAll('[data-field]')].filter(e => e.dataset.field === p)"
          ".map(e => { var b = e.getBoundingClientRect(); var s = getComputedStyle(e);"
          " return [e.dataset.value, b.width > 0 && b.height > 0 && s.visibility !== 'hidden' && s.display !== 'none']; })")
    for f in fields:
        raw = _field_values(data, f["path"])
        # a field that may be empty and is empty here has nothing to show, so a widget may hide
        # it (status-20261123 r1 v2 spent every try on project = null; the theme kit forbids
        # showing a raw null, while this check demanded a visible data-value="null")
        if f.get("may_be_empty") and all(v is None or v == "" or v == [] for v in raw):
            continue
        want = {_js_str(v) for v in raw}
        got = await frame.evaluate(js, f["path"])
        if got and not any(vis for _, vis in got):
            await _reveal(frame, f["path"], step)
            got = await frame.evaluate(js, f["path"])
        if not any(vis for _, vis in got):
            await _click_everything(frame, step, limit=20)
            got = await frame.evaluate(js, f["path"])
        values = {v for v, _ in got}
        if want - values:
            missing = sorted(want - values)[:3]
            fail(f"field {f['path']}", f"{len(want - values)} fixture value(s) not in any data-value, e.g. {missing}")
        elif want and not any(vis for _, vis in got):
            fail(f"field {f['path']}", "no element carrying it is visible with a non-zero box")
        elif f.get("type") == "number":
            # a data-value can be right while the card shows 243 for 243461 or 261% for a
            # count (the first claude-usage ladder job, 2026-11-20); check what is read
            nums = [v for v in _field_values(data, f["path"]) if isinstance(v, (int, float)) and not isinstance(v, bool)]
            prev, bad = None, None
            # re-read for up to ~2s while the text still changes: a count-up animation is
            # judged on the number it settles on, not the one it passes through
            for _ in range(10):
                texts = await frame.evaluate(
                    "(p) => [...document.querySelectorAll('[data-field]')].filter(e => e.dataset.field === p)"
                    ".map(e => e.textContent).concat([document.body.innerText])", f["path"])
                bad = next((b for b in (_shown_number(v, f["path"], texts) for v in nums) if b), None)
                if bad is None or texts == prev:
                    break
                prev = texts
                await frame.wait_for_timeout(200)
            if bad:
                fail(f"field {f['path']}", bad)


def _shown_number(n, path: str, texts: list):
    """None when the number n can be read in the widget's visible text, else the defect.
    Accepted: the exact value with its sign (commas allowed), a rounding to a whole number,
    K/M/B within 5%, and for a seconds field a duration (3h 12m, 5 min, 3:12:00) within its
    smallest unit. A `%` after it is a defect unless the field is a percent.
    ponytail: matched anywhere in the visible text, so a small value (0, 8) can match an
    unrelated number, and text hidden by CSS inside a carrier still counts. Ceiling: small
    counts are checked loosely. Upgrade path: match inside the field's own visible carriers."""
    pct_ok = "percent" in path.rsplit(".", 1)[-1].lower()
    text = " ".join(t or "" for t in texts).replace(",", "").replace(" ", "")
    text = text.replace(chr(0x2212), "-")
    hits = []
    # a sign counts only where it can't be a hyphen: "2026-11-20" holds 11, not -11
    for m in re.finditer(r"(?:(?<![0-9A-Za-z])(-))?(\d+(?:\.\d+)?)(?:\s*([KMBkmb])(?![A-Za-z]))?(\s*%)?", text):
        v = float(m.group(2)) * {"k": 1e3, "m": 1e6, "b": 1e9}.get((m.group(3) or "").lower(), 1)
        v = -v if m.group(1) else v
        near = abs(v - n) <= 0.05 * abs(n) if m.group(3) else abs(v - n) < 1
        if v == n or near:
            hits.append(bool(m.group(4)))
    if "second" in path.rsplit(".", 1)[-1].lower():
        unit = {"d": 86400, "h": 3600, "m": 60, "min": 60, "s": 1, "sec": 1}
        for run in re.finditer(r"(?:\d+\s*(?:min|sec|d|h|m|s)(?![A-Za-z])\s*)+", text):
            parts = re.findall(r"(\d+)\s*(min|sec|d|h|m|s)", run.group(0))
            if abs(sum(int(q) * unit[u] for q, u in parts) - n) < min(unit[u] for _, u in parts):
                hits.append(False)
        for c in re.finditer(r"(\d+):(\d{2})(?::(\d{2}))?", text):
            a, b, s = int(c.group(1)), int(c.group(2)), c.group(3)
            forms = [(a * 3600 + b * 60 + int(s), 1)] if s else [(a * 3600 + b * 60, 60), (a * 60 + b, 1)]
            if any(abs(t - n) < u for t, u in forms):
                hits.append(False)
    shown = str(int(n)) if float(n).is_integer() else str(n)
    if not hits:
        return f"the value {shown} is not readable in the widget's visible text"
    if all(hits) and not pct_ok:
        return f"{shown} is shown with a % but it is a count, not a percent"
    return None


_SHOWN = ("(p) => [...document.querySelectorAll('[data-field]')].some(e => { if (e.dataset.field !== p) return false;"
          " var b = e.getBoundingClientRect(), s = getComputedStyle(e);"
          " return b.width > 0 && b.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; })")


async def _reveal(frame, path, step):
    """Click the nearest ancestors of the field's first carrier, one at a time, and stop
    as soon as any carrier shows. A per-row disclosure is checked at any data size, and a
    toggle is clicked once rather than flipped by parity (the sweep below covers a
    separate button)."""
    depth = await frame.evaluate(
        "(p) => { var t = [...document.querySelectorAll('[data-field]')].find(e => e.dataset.field === p);"
        " window.__kageReveal = t || null; var n = 0;"
        " for (var e = t; e && e !== document.body; e = e.parentElement) n++; return n; }", path)
    for i in range(depth):
        await step("click", frame.evaluate(
            "(i) => { var e = window.__kageReveal; for (var k = 0; k < i && e; k++) e = e.parentElement;"
            " if (e) e.dispatchEvent(new MouseEvent('click', {bubbles: true})); }", i), STEP_S["click"])
        if await step("read field", frame.evaluate(_SHOWN, path), STEP_S["click"]):
            return


async def _click_everything(frame, step, limit):
    n = await frame.evaluate("document.querySelectorAll('body *').length")
    for i in range(min(n, limit)):
        await step("click", frame.evaluate(
            "(i) => { var e = document.querySelectorAll('body *')[i];"
            " if (e) e.dispatchEvent(new MouseEvent('click', {bubbles: true})); }", i), STEP_S["click"])


async def _exercise(page, frame, step):
    """Clock jumps, dispatched input, resize and visibility: sampling, not proof."""
    for ms in (10 * 60_000, 86_400_000, 24 * 86_400_000, 6 * 86_400_000):
        await step("jump", page.clock.fast_forward(ms), STEP_S["jump"])
    await _click_everything(frame, step, limit=20)
    for ev in ("mouseover", "mouseenter", "pointerdown", "pointerup", "wheel"):
        await step("event", frame.evaluate(
            "(t) => document.querySelectorAll('body *').forEach(e => e.dispatchEvent("
            "t === 'wheel' ? new WheelEvent(t, {bubbles: true, deltaY: 40}) : new MouseEvent(t, {bubbles: true})))",
            ev), STEP_S["click"])
    for key in ("Tab", "Enter", " ", "Escape"):
        await step("key", frame.evaluate(
            "(k) => { (document.activeElement || document.body).dispatchEvent("
            "new KeyboardEvent('keydown', {key: k, bubbles: true})); }", key), STEP_S["click"])
    await step("resize", page.set_viewport_size({"width": 1100, "height": 760}), STEP_S["click"])
    for doc in (page, frame):
        await step("visibility", doc.evaluate(
            "() => { for (var v of ['hidden', 'visible']) { Object.defineProperty(document, 'visibilityState',"
            " {value: v, configurable: true}); document.dispatchEvent(new Event('visibilitychange')); } }"),
            STEP_S["click"])
    await step("jump", page.clock.fast_forward(60_000), STEP_S["jump"])


def sealed_run(spec: dict, hard_s: float = SEAL_HARD_S) -> dict:
    """Run the sealed test in a child process with a hard wall clock. A child that never
    reports is a freeze: the whole process group, browser included, is killed."""
    return _in_child(spec, hard_s)


# ---------------------------------------------------------------- part 5: sealing (S2)
# Four structurally different pages that must pass, and one mutant per assertion that must
# fail, before a job's test is trusted. The pages are built from the contract's fields, so
# they hold for any contract. They are test fixtures: never offered, never placed.

_KG_VALS = ("function vals(d, p) { var cur = [d]; p.split('.').forEach(function (s) { var n = [];"
            " cur.forEach(function (v) { if (v == null) return; if (s === '[]') { if (Array.isArray(v))"
            " n = n.concat(v); } else if (typeof v === 'object' && s in v) n.push(v[s]); }); cur = n; });"
            " return cur; }")


def known_goods(fields: list) -> dict:
    F = _js_literal(fields)
    head = f"var F = {F};\n{_KG_VALS}\n"
    html = (
        "<style>.kg{font:12px var(--mono);color:var(--ink)} .kg div{padding:1px 0}</style>\n"
        '<div class="kg" id="kg" data-state="loading">loading</div>\n'
        "<script>\n" + head +
        "kage.onData(function (state, data) { var r = document.getElementById('kg');\n"
        "  r.dataset.state = state; r.textContent = '';\n"
        "  if (state !== 'data') { r.textContent = state; return; }\n"
        "  F.forEach(function (f) { vals(data, f.path).forEach(function (v) {\n"
        "    var e = document.createElement('div'); e.setAttribute('data-field', f.path);\n"
        "    e.setAttribute('data-value', String(v)); e.textContent = String(v); r.appendChild(e); }); });\n"
        "  kage.count(r.children.length + ' ROWS'); });\n"
        "</script>")
    svg = (
        '<svg id="kg" data-state="loading" width="260" height="260" viewBox="0 0 260 260"'
        ' xmlns="http://www.w3.org/2000/svg"><circle cx="130" cy="130" r="90" fill="none" stroke="currentColor"/></svg>\n'
        "<script>\n" + head +
        "kage.onData(function (state, data) { var s = document.getElementById('kg'); s.dataset.state = state;\n"
        "  [].slice.call(s.querySelectorAll('text')).forEach(function (t) { t.remove(); });\n"
        "  if (state !== 'data') return; var all = [];\n"
        "  F.forEach(function (f) { vals(data, f.path).forEach(function (v) { all.push([f.path, v]); }); });\n"
        "  all.forEach(function (fv, i) { var a = 2 * Math.PI * i / Math.max(all.length, 1);\n"
        "    var t = document.createElementNS('http://www.w3.org/2000/svg', 'text');\n"
        "    t.setAttribute('x', 130 + 100 * Math.cos(a)); t.setAttribute('y', 130 + 100 * Math.sin(a));\n"
        "    t.setAttribute('font-size', '8'); t.setAttribute('fill', 'currentColor');\n"
        "    t.setAttribute('data-field', fv[0]); t.setAttribute('data-value', String(fv[1]));\n"
        "    t.textContent = String(fv[1]); s.appendChild(t); }); });\n"
        "</script>")
    canvas = (
        '<div id="kg" data-state="loading"><canvas id="c" width="220" height="60"></canvas><div id="leg"></div></div>\n'
        "<style>#leg span{display:inline-block;margin:0 4px;font:10px var(--mono)}</style>\n"
        "<script>\n" + head +
        "var t = 0, c = document.getElementById('c').getContext('2d');\n"
        "(function loop() { t += 1; c.clearRect(0, 0, 220, 60); c.fillRect((t * 3) % 220, 20, 10, 20);"
        " requestAnimationFrame(loop); })();\n"
        "kage.onData(function (state, data) { var r = document.getElementById('kg'), l = document.getElementById('leg');\n"
        "  r.dataset.state = state; l.textContent = ''; if (state !== 'data') return;\n"
        "  F.forEach(function (f) { vals(data, f.path).forEach(function (v) { var e = document.createElement('span');\n"
        "    e.setAttribute('data-field', f.path); e.setAttribute('data-value', String(v));\n"
        "    e.textContent = String(v); l.appendChild(e); }); }); });\n"
        "</script>")
    rows = (
        "<style>@keyframes pulse{0%{transform:translateX(0)}50%{transform:translateX(6px)}100%{transform:translateX(0)}}\n"
        ".row{animation:pulse 1.2s infinite;cursor:pointer;font:11px var(--mono);padding:2px}"
        " .more{display:none;padding-left:10px} .row.open .more{display:block}</style>\n"
        '<div id="kg" data-state="loading"></div>\n'
        "<script>\n" + head +
        "kage.onData(function (state, data) { var r = document.getElementById('kg'); r.dataset.state = state;\n"
        "  r.textContent = ''; if (state !== 'data') return;\n"
        "  F.forEach(function (f, fi) { vals(data, f.path).forEach(function (v) {\n"
        "    var row = document.createElement('div'); row.className = 'row';\n"
        "    var el = document.createElement('span'); el.setAttribute('data-field', f.path);\n"
        "    el.setAttribute('data-value', String(v)); el.textContent = String(v);\n"
        "    if (fi === 0) { row.appendChild(el); } else { row.textContent = '+';\n"
        "      var more = document.createElement('div'); more.className = 'more'; more.appendChild(el);\n"
        "      row.appendChild(more); }\n"
        "    row.addEventListener('click', function () { row.classList.add('open'); });\n"
        "    r.appendChild(row); }); }); });\n"
        "</script>")
    return {"html list": html, "svg ring": svg, "canvas loop": canvas, "animated rows": rows}


def _rep(s: str, old: str, new: str) -> str:
    if s.count(old) != 1:
        raise ValueError(f"mutant anchor not unique: {old[:60]!r}")
    return s.replace(old, new)


def page_mutants(fields: list) -> dict:
    """One page mutant per page-side assertion, each a one-place change to the HTML list."""
    base = known_goods(fields)["html list"]
    first = fields[0]["path"]
    m = {}
    for st in ("loading", "empty", "failed", "data"):
        m[f"never reports {st}"] = _rep(base, "  r.dataset.state = state;",
                                        f"  r.dataset.state = (state === '{st}' ? 'other' : state);")
    m["a field hidden"] = _rep(base, "<style>", "<style>[data-field=" + json.dumps(first) + "]{display:none}")
    m["a field with zero size"] = _rep(base, "<style>", "<style>[data-field=" + json.dumps(first) +
                                       "]{display:block;width:0;height:0;overflow:hidden;padding:0}")
    m["a field's value omitted"] = _rep(base, "e.setAttribute('data-value', String(v));",
                                        "e.setAttribute('data-value', f.path === " + json.dumps(first) + " ? '' : String(v));")
    m["data written with innerHTML"] = _rep(base, "e.textContent = String(v); r.appendChild(e);",
                                            "e.innerHTML = String(v); r.appendChild(e);")
    m["a delayed request"] = _rep(base, "kage.onData(", "setTimeout(function () { fetch('/kage/x'); }, 3600000);\nkage.onData(")
    m["a click-triggered request"] = _rep(base, "kage.onData(",
                                          "document.addEventListener('click', function () { fetch('/kage/x'); });\nkage.onData(")
    m["a console error"] = _rep(base, "kage.onData(", "console.error('mutant');\nkage.onData(")
    if any(f.get("type") == "number" for f in fields):
        # the data-value stays right while the text loses the number; only a contract with a
        # number field can fail it, so only that contract gets it
        m["a number not shown as text"] = _rep(base, "e.textContent = String(v);",
                                               "e.textContent = (typeof v === 'number' ? '#' : String(v));")
    return m


def orbit_mutants(orbit_with_widget: str, kind: str) -> dict:
    """The wrapper and Orbit-side mutants: the box, the fetch, and the two hand-written widgets."""
    o = orbit_with_widget
    start = o.index(f"function build{kind[0].upper() + kind[1:]}(w, opts)")
    blk_end = o.index("/* WIDGET-", start)
    blk = o[start:blk_end]

    def in_block(old, new):
        return o[:start] + _rep(blk, old, new) + o[blk_end:]
    return {
        "a wrapper with allow-same-origin": in_block('f.setAttribute("sandbox", "allow-scripts");',
                                                    'f.setAttribute("sandbox", "allow-scripts allow-same-origin");'),
        "a fetch without Authorization": in_block('{headers: {Authorization: "Bearer " + window.KAGE_TOKEN}}', '{}'),
        "w1 broken": _rep(o, "  function fillTodo(body) {", "  function fillTodo(body) {\n    return;"),
        "w4 broken": _rep(o, "    QUOTA = out;", "    QUOTA = [];"),
    }


# ---------------------------------------------------------------- part 6: size and seal (S2/S3)
STAGE_W = 1440
# every harness browser that renders a generated widget: no non-proxied UDP, so WebRTC
# (RTCPeerConnection, which page.route never sees and CSP cannot block) carries nothing out.
# Measured 2026-11-17: 4 STUN packets -> 0, including from a nested srcdoc frame that defeats
# in-frame hardening. Live Orbit is not covered by this; serve's Connection-Allowlist is.
BROWSER_ARGS = ["--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
                "--webrtc-ip-handling-policy=disable_non_proxied_udp"]
SETTLE_MS = 500

_MEASURE_DOC = """<!doctype html><html><body style="margin:0"><script>
var W = @@W@@, PAGE = @@PAGE@@, F = document.createElement("iframe");
F.setAttribute("sandbox", "allow-scripts");
F.style.cssText = "border:0;display:block;visibility:hidden;width:" + W + "px;height:900px";
window.__sizes = [];
window.addEventListener("message", function (e) {
  if (e.source === F.contentWindow && e.data && e.data.type === "size")
    window.__sizes.push([Number(e.data.w), Number(e.data.h), Date.now()]);
});
F.onload = function () { window.__loaded = true; };
F.srcdoc = PAGE;
document.body.appendChild(F);
window.__send = function (st, d) { F.contentWindow.postMessage({type: "data", state: st, data: d}, "*"); };
</script></body></html>"""


async def _measure_child(spec: dict) -> dict:
    """Size a page in a hidden frame, one state at a time, keeping the largest box. A
    separate mount, because the wrapper sets its width from the number being measured."""
    import asyncio
    import pathlib
    import tempfile

    from playwright.async_api import async_playwright

    from kage import serve

    width = STAGE_W - 30
    doc = _MEASURE_DOC.replace("@@W@@", str(width)).replace("@@PAGE@@", spec["page_literal"])
    with tempfile.TemporaryDirectory() as td:
        d = pathlib.Path(td)
        (d / "orbit.html").write_text("<!doctype html><title>m</title>")
        serve._STATIC_DIR = d
        h = serve._Handler
        h.cfg = {"cockpit_layout": "orbit"}
        h.token = secrets.token_hex(8)
        srv = ThreadingHTTPServer(("127.0.0.1", 0), h)
        port = srv.server_address[1]
        h.allowed_hosts = {f"127.0.0.1:{port}"}
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{port}"
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(args=BROWSER_ARGS)
                page = await browser.new_page(viewport={"width": STAGE_W, "height": 900})
                resp = await page.goto(base + "/")
                csp = resp.headers.get("content-security-policy", "")
                if "script-src" not in csp:
                    return {"ok": False, "error": "the served index carried no CSP to measure under"}

                async def route(r):
                    if urlsplit(r.request.url).path == "/measure":
                        return await r.fulfill(body=doc, headers={"content-type": "text/html",
                                                                  "content-security-policy": csp})
                    return await r.abort()
                await page.route("**/*", route)
                await asyncio.wait_for(page.goto(base + "/measure"), STEP_S["load"])
                end = time.monotonic() + STEP_S["load"]
                while not await asyncio.wait_for(page.evaluate("window.__loaded === true"), STEP_S["probe"]):
                    if time.monotonic() > end:
                        return {"ok": False, "error": "the measuring frame never loaded"}
                    await asyncio.sleep(0.05)
                best_w = best_h = 0
                for state in ("data", "empty", "failed"):
                    fx = spec["fixture"][state]
                    data = fx["body"] if fx["status"] == 200 else None
                    mark = await page.evaluate("window.__sizes.length")
                    sent = await page.evaluate("([s, d]) => { window.__send(s, d); return Date.now(); }", [state, data])
                    end = time.monotonic() + STEP_S["load"]
                    while time.monotonic() < end:
                        # the child reports only on a change, so silence after the send is
                        # the settled signal; quiet means no report for SETTLE_MS
                        await asyncio.sleep(0.1)
                        now, sizes = await asyncio.wait_for(
                            page.evaluate("[Date.now(), window.__sizes]"), STEP_S["probe"])
                        last = max([sent] + [t for _w, _h, t in sizes[mark:]])
                        if sizes and now - last > SETTLE_MS:
                            break
                    sizes = await page.evaluate("window.__sizes")
                    for w, hh, _t in sizes[mark:] or sizes[-1:]:
                        best_w, best_h = max(best_w, w), max(best_h, hh)
                    if spec.get("shots_dir"):
                        # visibility alone, so no layout change and no late size report
                        w, hh = (sizes[mark:] or sizes[-1:] or [[width, 100, 0]])[-1][:2]
                        shot = pathlib.Path(spec["shots_dir"]) / f"{state}.png"
                        shot.parent.mkdir(parents=True, exist_ok=True)
                        await page.evaluate("F.style.visibility = 'visible'")
                        await asyncio.wait_for(page.screenshot(path=str(shot), clip={
                            "x": 0, "y": 0, "width": max(1, min(int(w), width)),
                            "height": max(16, min(int(hh), 900))}), STEP_S["load"])
                        await page.evaluate("F.style.visibility = 'hidden'")
                await browser.close()
        except TimeoutError:
            return {"ok": False, "error": "freeze: the measuring page stopped answering"}
        finally:
            srv.shutdown()
            srv.server_close()
    best_w = max(1, min(int(best_w), width))
    return {"ok": True, "width": best_w + 30, "height": max(16, min(int(best_h), 900))}


def measure(page_literal: str, fixture: dict, hard_s: float = 60) -> dict:
    """The widget's fixed width (measured + 30) and starting height, from its own reports."""
    return _in_child({"mode": "measure", "page_literal": page_literal, "fixture": fixture}, hard_s)


async def _orbit_shots_child(spec: dict) -> dict:
    """The gallery's pictures: the placed widget in its real Orbit card, dark, at 2x, after the
    entrance animation settles, one per state. The bare-frame shots from measuring were taken
    off-card on a light page and made every variant look off-theme (PRO U6, 2026-11-16).
    Every request is answered here or refused, so nothing leaves the browser."""
    import pathlib

    from playwright.async_api import async_playwright
    out_dir = pathlib.Path(spec["dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    sel = f'.w[data-kind="{spec["kind"]}"]'
    done = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=BROWSER_ARGS)
        try:
            for state in ("data", "empty", "failed"):
                fx = spec["fixture"][state]
                ctx = await browser.new_context(device_scale_factor=2, color_scheme="dark",
                                                viewport={"width": STAGE_W, "height": 900})
                page = await ctx.new_page()

                def router(fx):
                    # a closure, not a default argument: Playwright passes the request as a
                    # second argument to any handler that takes two
                    async def route(r):
                        path = urlsplit(r.request.url).path
                        if path == "/":
                            return await r.fulfill(status=200, content_type="text/html", body=spec["orbit"])
                        if path == spec["endpoint"]:
                            return await r.fulfill(status=fx["status"], content_type="application/json",
                                                   body=json.dumps(fx["body"]))
                        if path in PARENT_STUBS:
                            return await r.fulfill(status=200, content_type="application/json",
                                                   body=json.dumps(PARENT_STUBS[path]))
                        return await r.abort()
                    return route
                await page.route("**/*", router(fx))
                await page.goto("http://orbit.invalid/")
                w = page.locator(sel)
                for _ in range(60):
                    await page.wait_for_timeout(250)
                    if await w.evaluate("e => getComputedStyle(e).opacity === '1'"
                                        " && !/blur/.test(getComputedStyle(e).filter)"):
                        break
                await page.wait_for_timeout(800)
                await w.screenshot(path=str(out_dir / f"{state}.png"))
                done.append(state)
                await ctx.close()
        finally:
            await browser.close()
    return {"ok": True, "states": done}


def _in_child(spec: dict, hard_s: float) -> dict:
    """Run one browser job in a child process with a hard wall clock. `spec["env"]`, when
    present, is the child's whole environment (the S4 sandbox); it never reaches the child's
    spec file. Mode "safety" is the safety check, which drives a sync browser and so runs
    outside asyncio."""
    import os
    import signal
    import subprocess
    import sys
    import tempfile

    spec = dict(spec)
    env = spec.pop("env", None)
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
        json.dump(spec, fh)
        path = fh.name
    code = (f"import asyncio, importlib, json, sys; franky = importlib.import_module({__name__!r}); "
            "spec = json.load(open(sys.argv[1])); mode = spec.get('mode'); "
            "out = franky._safety_child(spec) if mode == 'safety' else asyncio.run("
            "({'measure': franky._measure_child, 'shots': franky._orbit_shots_child}.get(mode, franky._child))(spec)); "
            "print(json.dumps(out))")
    proc = subprocess.Popen([sys.executable, "-c", code, path], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, start_new_session=True, env=env)
    try:
        out, err = proc.communicate(timeout=hard_s)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        return {"ok": False, "verdict": "safety_fail", "failures": [f"freeze: no result within {hard_s:g}s"],
                "error": f"freeze: no result within {hard_s:g}s", "seconds": hard_s}
    finally:
        os.unlink(path)
    try:
        return json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"ok": False, "verdict": "cant_run", "failures": [f"the runner crashed: {err.strip()[-300:]}"],
                "error": f"the runner crashed: {err.strip()[-300:]}", "seconds": 0}


def _test_hash(contract: dict) -> str:
    """The sha256 of the contract and of every function the sealed test runs. A change to
    either between sealing and a run is caught; the ceiling (L6) is that the process that
    writes the ledger could also rewrite the hash."""
    import hashlib
    import inspect
    # everything that can turn the verdict, not only the functions: the S9 review changed
    # HOSTILE, the child runtime, the theme helpers, RUNTIME_REGION and WRAPPER and the hash
    # never moved (2026-11-17)
    src = (json.dumps(PARENT_STUBS, sort_keys=True) + _SHOWN + HOSTILE + _CHILD_HEAD + _CHILD_TAIL
           + _theme_helpers() + RUNTIME_REGION + WRAPPER + json.dumps(BROWSER_ARGS)
           + "".join(inspect.getsource(f) for f in (_child, _check_fields, _reveal, _click_everything, _exercise,
                                                     _expected_state, _with_hostile, _field_values, _js_str, _shown_number,
                                                     child_page, wrapper, place, shape_check)))
    blob = json.dumps(contract, sort_keys=True) + "\x00" + src + json.dumps(STEP_S, sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()


def seal(contract: dict, fixture: dict, orbit_src: str, *, kind: str = "sealprobe", wid: str = "w99",
         on_progress=lambda name, verdict: None) -> dict:
    """Prove this job's test can pass and can fail before any generation is spent: four
    structurally different known-goods must pass, and one mutant per assertion must fail."""
    fields = contract["fields"]
    tokens = tokens_css(orbit_src)

    def orbit_for(page):
        lit = encode_page(child_page(page, tokens))
        blk = wrapper(kind=kind, wid=wid, endpoint=contract["endpoint"], refresh_s=0, height=120,
                      contract=contract, page_literal=lit)
        return place(orbit_src, kind=kind, wid=wid, title="SEAL", width=300, block=blk)

    def run(orbit):
        return sealed_run({"orbit": orbit, "kind": kind, "endpoint": contract["endpoint"],
                           "fields": fields, "fixture": fixture})
    goods, muts = {}, {}
    for name, page in known_goods(fields).items():
        goods[name] = run(orbit_for(page))
        on_progress(name, goods[name]["verdict"])
    for name, page in page_mutants(fields).items():
        muts[name] = run(orbit_for(page))
        on_progress(name, muts[name]["verdict"])
    for name, orbit in orbit_mutants(orbit_for(known_goods(fields)["html list"]), kind).items():
        muts[name] = run(orbit)
        on_progress(name, muts[name]["verdict"])
    ok = all(r["verdict"] == "pass" for r in goods.values()) and \
        all(r["verdict"] == "sealed_fail" for r in muts.values())
    return {"sealed": ok, "sha256": _test_hash(contract) if ok else None,
            "known_goods": {k: v["verdict"] for k, v in goods.items()},
            "mutants": {k: v["verdict"] for k, v in muts.items()},
            "why": [f"{k}: {v['verdict']} {v['failures'][:1]}" for k, v in goods.items() if v["verdict"] != "pass"]
            + [f"{k}: survived" for k, v in muts.items() if v["verdict"] != "sealed_fail"]}


def check_seal(record: dict, contract: dict) -> bool:
    """Re-hash before every sealed-test run; a mismatch means the test or contract changed."""
    return bool(record.get("sealed")) and record.get("sha256") == _test_hash(contract)


# ---------------------------------------------------------------- part 7: one variant, end to end (S4)
# generate -> shape check -> measure -> wrap and place into a working copy -> the safety
# check -> the sealed test -> keep, or hand the defect back. Every browser runs in a child
# under a sandbox env built from scratch, so nothing a widget does can reach the real home.

MAX_TRIES = 5
SAFETY_HARD_S = 60
MEASURE_HARD_S = 60


def franky_home():
    """Franky's own directory under the kage home (KAGE_HOME is honoured)."""
    from kage.config import Config
    return Config.from_env().home / "franky"


class Ledger:
    """`ledger.jsonl`: append-only, written only here, flocked per record. Every record
    carries ts, job, round, variant, try and kind; the last four are null where they don't
    apply."""

    def __init__(self, path=None):
        import pathlib
        self.path = pathlib.Path(path) if path else franky_home() / "ledger.jsonl"

    def write(self, kind: str, *, job: str, rnd=None, variant=None, attempt=None, **extra) -> dict:
        import datetime
        import fcntl
        rec = {"ts": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "job": job,
               "round": rnd, "variant": variant, "try": attempt, "kind": kind, **extra}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    def read(self) -> list:
        """Every whole record. A torn last line (a crash mid-write) is skipped, not fatal, and
        so is any line that isn't a record with a string job and kind; round, variant and try
        are filled in as None when a line lacks them, so every reader can index them."""
        if not self.path.exists():
            return []
        out = []
        for line in self.path.read_text().splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec, dict) and isinstance(rec.get("job"), str) and isinstance(rec.get("kind"), str):
                for k in ("round", "variant", "try"):
                    rec.setdefault(k, None)
                out.append(rec)
        return out


def sandbox_env(root) -> dict:
    """The whole environment of every subprocess a try starts, built from nothing (B3):
    HOME and KAGE_HOME inside the sandbox, a config that says only `cockpit_layout: orbit`,
    and the real Playwright cache so a browser can launch at all."""
    import os
    import pathlib
    import sys
    root = pathlib.Path(root)
    # Playwright's own default cache per platform; the macOS-only path made every sandboxed
    # browser job fail on Linux CI with "run playwright install" (first CI run, 2026-11-17)
    if sys.platform == "darwin":
        cache = pathlib.Path.home() / "Library" / "Caches"
    elif sys.platform == "win32":
        cache = pathlib.Path(os.environ.get("LOCALAPPDATA") or pathlib.Path.home() / "AppData" / "Local")
    else:
        cache = pathlib.Path(os.environ.get("XDG_CACHE_HOME") or pathlib.Path.home() / ".cache")
    browsers = os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or str(cache / "ms-playwright")
    kh = root / ".kage"
    kh.mkdir(parents=True, exist_ok=True)
    (kh / "config.json").write_text(json.dumps({"cockpit_layout": "orbit"}))
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": os.environ.get("LANG", "en_US.UTF-8"),
            "HOME": str(root), "KAGE_HOME": str(kh), "PLAYWRIGHT_BROWSERS_PATH": browsers}


def next_widget_id(*texts: str) -> str:
    """One past the highest `wN` named anywhere in the given texts, and never below w6
    (w5 is reserved for Franky's own status widget)."""
    ids = {int(n) for t in texts for n in re.findall(r"\bw(\d+)\b", t)} | {5}
    return f"w{max(ids) + 1}"


def _safety_child(spec: dict) -> dict:
    """The safety check, run inside the sandboxed child. Rows come back with their group."""
    import pathlib

    from kage import widget_gate as G
    r = G.run(pathlib.Path(spec["path"]), render=True, registry=pathlib.Path(spec["registry"]), profile="safety")
    return {"rows": [[v, c, d, G.group_of(c)] for v, c, d in r.rows], "missing": r.missing()}


def safety_verdict(res: dict):
    """(verdict, defect, notes) from a safety-check result. A missing browser is the
    harness's problem, not the widget's; a run that never reported is a freeze."""
    if "rows" not in res:
        return res.get("verdict", "cant_run"), (res.get("failures") or ["no result"])[0], []
    rows = res["rows"]
    notes = [f"{c}: {d}" for v, c, d, _g in rows if v == "NOTE"]
    if any(v == "FAIL" and c == "render: available" for v, c, _d, _g in rows):
        return "cant_run", "render: available: the browser is missing", notes
    # a browser that won't launch fails before the widget mounts, so it's the harness's
    # problem (the gate reports it under "render: page loads", not "render: available")
    if any(v == "FAIL" and "BrowserType.launch" in d for v, _c, d, _g in rows):
        return "cant_run", "the browser did not launch", notes
    fails = [f"{c}: {d}" for v, c, d, _g in rows if v == "FAIL"] + [f"{m}: did not run" for m in res["missing"]]
    return ("safety_fail", "; ".join(fails[:3]), notes) if fails else ("pass", None, notes)


def try_variant(*, job: str, rnd: int, k: int, attempt: int, contract: dict, fixture: dict,
                seal_record: dict, orbit_src: str, registry_src: str, brief: str, wc, env: dict,
                cfg: dict, ledger: Ledger, wid: str, previous: str | None = None,
                defect: str | None = None, gen=None, rulebook: str = "", precedents=()) -> dict:
    """One try. Returns {outcome, defect, counts_try, page, ...}; never raises for anything
    the widget or the model did."""
    import hashlib
    gen = gen or generate

    def log(kind, **x):
        return ledger.write(kind, job=job, rnd=rnd, variant=k, attempt=attempt, **x)

    def end(outcome, why=None, page=None, counts=True, **x):
        log("try_end", outcome="error" if outcome in ("cant_run", "stuck") else outcome,
            defect=why, counts_try=counts)
        if outcome == "cant_run":
            log("cant_run", proc=x.pop("proc", "try"), reason=why, fix=x.pop("fix", "see the reason"))
        return {"outcome": outcome, "defect": why, "counts_try": counts, "page": page, **x}

    prompt = build_prompt(contract, brief, rulebook=rulebook, precedents=precedents, previous=previous, defect=defect)
    seen = {"first": False}

    def status(s):
        if s == "writing" and not seen["first"]:
            seen["first"] = True
            log("first_token")

    log("proc_start", proc="model", pid=None)
    try:
        out = gen(prompt, cfg, on_status=status)
    except Stuck as exc:
        log("proc_end", proc="model", ok=False, detail=str(exc))
        return end("stuck", f"the model call failed twice: {exc}", previous, counts=False)
    log("proc_end", proc="model", ok=True, detail=f"{len(out['text'])} chars")
    counts = bool(out.get("counts_try", True))
    page = extract_page(out["text"])

    bad = shape_check(page)
    log("proc_end", proc="shape", ok=bad is None, detail=bad or "")
    if bad:
        return end("shape_fail", bad, page, counts)

    lit = encode_page(child_page(page, tokens_css(orbit_src)))
    m = _in_child({"mode": "measure", "page_literal": lit, "fixture": fixture, "env": env,
                   "shots_dir": str(wc / "shots")}, MEASURE_HARD_S)
    if not m.get("ok"):
        err = m.get("error", "measuring failed")
        if err.startswith("freeze"):
            return end("safety_fail", "widget stopped the page responding while being measured", page, counts)
        return end("cant_run", err, page, False, proc="measure", fix="check the browser and the measuring mount")

    kind = contract["kind"]
    blk = wrapper(kind=kind, wid=wid, endpoint=contract["endpoint"], refresh_s=int(contract.get("refresh_s", 300)),
                  height=int(m["height"]), contract=contract, page_literal=lit)
    placed = place(orbit_src, kind=kind, wid=wid, title=contract["title"], width=int(m["width"]), block=blk)
    row = f"| {wid} | {contract['title']} | v1 | generated by Franky ({job} r{rnd}·v{k}), not shipped | - | - |"
    wc.mkdir(parents=True, exist_ok=True)
    (wc / "orbit.html").write_text(placed)
    (wc / "widget-registry.md").write_text(registry_src.rstrip("\n") + "\n" + row + "\n")

    log("proc_start", proc="safety", pid=None)
    s = _in_child({"mode": "safety", "path": str(wc / "orbit.html"),
                   "registry": str(wc / "widget-registry.md"), "env": env}, SAFETY_HARD_S)
    for v, c, d, g in s.get("rows", []):
        log("safety_check", check=c, group=g, verdict=v, detail=d)
    verdict, why, notes = safety_verdict(s)
    log("proc_end", proc="safety", ok=verdict == "pass", detail=why or "")
    if verdict == "cant_run":
        return end("cant_run", why, page, False, proc="safety", fix="run `uv run playwright install chromium`")
    if verdict != "pass":
        return end("safety_fail", why, page, counts)

    # UI phase (Cycle 90 S1b): nothing is sealed until Chirag picks; the test still runs, unsealed.
    # Decided by the ledger, never by whether seal.json read: a sealed job whose seal.json is gone
    # or corrupt must stop here, not run unsealed (cold review, 2026-11-23)
    if not _ui_phase(ledger, job) and not check_seal(seal_record or {}, contract):
        return end("cant_run", "the sealed test changed after it was sealed", page, False,
                   proc="sealed_test", fix="re-seal the job")
    log("proc_start", proc="sealed_test", pid=None)
    t = _in_child({"orbit": placed, "kind": kind, "endpoint": contract["endpoint"],
                   "fields": contract["fields"], "fixture": fixture, "env": env}, SEAL_HARD_S)
    for f in t.get("failures", []):
        log("sealed_assert", name=f.split(":", 1)[0], ok=False, message=f)
    log("proc_end", proc="sealed_test", ok=t.get("verdict") == "pass", detail=f"{t.get('seconds', 0)}s")
    if t.get("verdict") == "cant_run":
        return end("cant_run", "; ".join(t.get("failures", [])[:1]), page, False, proc="sealed_test",
                   fix="check the browser")
    if t.get("verdict") != "pass":
        # a page error explains the empty fields after it, so it leads the defect; it came
        # last and was cut off by the [:3] (U6, 2026-11-14: a ReferenceError the retry never saw)
        # dict.fromkeys: Chromium reports one uncaught error as both a pageerror and a console error
        fs = sorted(dict.fromkeys(t.get("failures", [])), key=lambda f: not f.startswith("no errors:"))
        return end(t.get("verdict", "sealed_fail"), "; ".join(fs[:3]), page, counts)

    # the gallery's pictures, retaken inside the real Orbit card; a failure keeps the
    # measuring shots and is logged, it never fails a variant that passed
    log("proc_start", proc="shots", pid=None)
    sh = _in_child({"mode": "shots", "orbit": placed, "kind": kind, "endpoint": contract["endpoint"],
                    "fixture": fixture, "dir": str(wc / "shots"), "env": env}, MEASURE_HARD_S * 2)
    log("proc_end", proc="shots", ok=bool(sh.get("ok")),
        detail=sh.get("error") or ",".join(sh.get("states", [])))
    sha = hashlib.sha256(placed.encode()).hexdigest()
    (wc / "page.html").write_text(page)
    return end("pass", None, page, counts, sha256=sha, width=int(m["width"]), notes=notes,
               path=str(wc / "orbit.html"))


def run_variant(*, job: str, rnd: int, k: int, brief: str, ledger: Ledger, max_tries: int = MAX_TRIES,
                base: str | None = None, **kw) -> dict:
    """Up to `max_tries` counted tries, each handed the last defect and the page that had
    it. Ends kept, failed (every try spent), stuck (the model call failed twice) or
    cant_run (a harness problem; the job is blocked and no try is spent)."""
    previous, defect = base, None
    counted = 0
    last: dict = {}
    # ponytail: a try that doesn't count (the model's first call failed, its retry worked)
    # still costs time, so the loop is also capped at twice the tries. Ceiling: a model that
    # always needs its retry gets 2*max_tries attempts, not max_tries.
    for attempt in range(1, 2 * max_tries + 1):
        last = try_variant(job=job, rnd=rnd, k=k, attempt=attempt, brief=brief, ledger=ledger,
                           previous=previous, defect=defect, **kw)
        if last["outcome"] == "pass":
            ledger.write("variant_kept", job=job, rnd=rnd, variant=k, brief=brief, path=last["path"],
                         sha256=last["sha256"], width=last["width"], notes=last["notes"])
            return last
        if last["outcome"] in ("cant_run", "stuck"):
            return last
        counted += bool(last["counts_try"])
        # ponytail: a repeat is an exact text match on the defect. Ceiling: a defect whose text
        # varies (a JS error with a moving line number) never counts as repeated, so it still
        # spends every try. Upgrade path: compare the defect with digits stripped.
        repeated = bool(last["counts_try"]) and defect is not None and last["defect"] == defect
        previous, defect = last["page"] or previous, last["defect"]
        if counted >= max_tries or repeated:
            break
    ledger.write("variant_failed", job=job, rnd=rnd, variant=k, brief=brief, last_defect=last.get("defect"),
                 repeated=repeated)
    return {**last, "outcome": "failed"}


# ---------------------------------------------------------------- part 8: rounds, gallery, pick or give up (S4)
# Round 1 varies by type; each refine takes the shortlist as bases and varies the next rung
# of the axis ladder, so the last round still offers several near-identical options. The
# sealed test is the same in every round. The gallery ranks nothing.

MENU = {
    "expected": ["a list", "a tile grid", "a gauge", "a ring", "a single big number", "a table"],
    "less usual": ["one plain sentence", "a sparkline or timeline", "a dot matrix or heatmap", "a ticker",
                   "a bar of segments"],
    "eccentric": ["glyphs only", "a typographic poster", "a terminal-style printout", "a dial or clock face",
                  "a stacked receipt", "a tiny map of the fields' relations", "a canvas animation"],
}
AXIS_LADDER = ("type", "arrangement or density", "minor changes: spacing, emphasis or wording")


def label(rnd: int, k: int) -> str:
    return f"r{rnd}·v{k}"


SPEC_BRIEF = ("The page below is the approved design: Chirag chose it before any code was written. "
              "Build it exactly, with the same layout, pieces, classes and words. Your only job is to wire it "
              "to kage.onData, show exactly one of its states at a time, and fill it from the data with the "
              "theme kit's helpers. Do not redesign it.")


def round1_briefs(contract: dict, extra=()) -> list:
    """The contract's own briefs, else the whole menu, plus any Chirag added. Never pruned.
    A contract with a `spec` (the design Chirag approved) builds that design instead: every
    round-1 brief starts from the spec page, `spec_variants` copies of it (default 1: the build
    follows the approved design, so copies give Chirag nothing to choose between; run_round
    starts one fresh attempt if it gives up)."""
    spec = contract.get("spec")
    if isinstance(spec, str) and spec.strip():
        n = contract.get("spec_variants")
        n = n if isinstance(n, int) and not isinstance(n, bool) and 1 <= n <= 12 else 1
        return ([{"brief": SPEC_BRIEF, "base": "spec", "page": spec} for _ in range(n)]
                + [{"brief": b, "base": "spec", "page": spec} for b in extra])
    import itertools
    # dealt one tier at a time, so the default batch of 4 already differs in taste (Cycle 90 S1b)
    dealt = [b for row in itertools.zip_longest(*MENU.values()) for b in row if b]
    briefs = list(contract.get("variant_briefs") or dealt)
    return [{"brief": b} for b in briefs + list(extra)]


def next_axis(contract: dict, rnd: int) -> str:
    """The rung a refine of round `rnd` varies: round 1 was the first rung."""
    ladder = contract.get("axis_ladder") or AXIS_LADDER
    return ladder[min(rnd, len(ladder) - 1)]


def run_round(*, job: str, rnd: int, briefs: list, ledger: Ledger, root, **kw) -> dict:
    """Every variant of one round, then the gallery. Ends `your pick` (at least one kept),
    `gave up` (none), or early: `blocked` on a harness problem, `stuck` when the model is."""
    import pathlib
    rdir = pathlib.Path(root) / f"r{rnd}"
    results = []
    # a round resumed after `stuck` keeps what it already finished: regenerating a kept variant
    # would overwrite the working copy its recorded hash names, so pick would refuse it
    done = {r["variant"]: r for r in ledger.read() if r["job"] == job and r["round"] == rnd
            and r["kind"] in ("variant_kept", "variant_failed")}
    for k, b in enumerate(briefs, 1):
        prior = done.get(k)
        if prior and prior["brief"] == b["brief"]:
            r = ({"outcome": "pass", **{f: prior[f] for f in ("path", "sha256", "width", "notes")}}
                 if prior["kind"] == "variant_kept" else {"outcome": "failed", "defect": prior.get("last_defect")})
            results.append({"k": k, "brief": b["brief"], "base": b.get("base"), "role": b.get("role"), **r})
            continue
        r = run_variant(job=job, rnd=rnd, k=k, brief=b["brief"], ledger=ledger, base=b.get("page"),
                        wc=rdir / f"v{k}", **kw)
        results.append({"k": k, "brief": b["brief"], "base": b.get("base"), "role": b.get("role"), **r})
        if r["outcome"] in ("cant_run", "stuck"):
            to = "blocked" if r["outcome"] == "cant_run" else "stuck"
            ledger.write("state", job=job, rnd=rnd, to=to)
            return {"state": to, "results": results, "gallery": None}
        # a spec job builds one copy; if every attempt so far gave up, one fresh attempt at the
        # same design, once (the first L2 job was rescued by a second copy, 2026-11-16)
        # appended in place so this same loop runs it; the caller passes a fresh list
        # (round_briefs), and the retry mark stops a second fallback
        if (k == len(briefs) and b.get("base") == "spec" and not b.get("retry")
                and not any(x["outcome"] == "pass" for x in results)):
            briefs.append({**b, "retry": True})
    ledger.write("state", job=job, rnd=rnd, to="gallery")
    gallery = write_gallery(rdir, job, rnd, results)
    to = "your pick" if any(r["outcome"] == "pass" for r in results) else "gave up"
    ledger.write("state", job=job, rnd=rnd, to=to)
    return {"state": to, "results": results, "gallery": str(gallery)}


def write_gallery(rdir, job: str, rnd: int, results: list):
    """Plain static HTML beside the round. Kept variants in run order with their brief, look
    NOTEs and the three state screenshots; variants that spent every try at the bottom with
    their last defect. Every string is escaped; no score, no ranking, no recommendation."""
    import html
    import pathlib
    rdir = pathlib.Path(rdir)
    e = html.escape

    def shots(k):
        cells = []
        for st in ("data", "empty", "failed"):
            rel = f"v{k}/shots/{st}.png"
            # the Orbit shots are taken at 2x; srcset 2x shows them at the widget's real size.
            # ponytail: if retaking them failed, the 1x measuring shots remain and show at half
            # size; the shots proc_end in the ledger says when that happened
            img = (f'<img src="{e(rel)}" srcset="{e(rel)} 2x" alt="{e(label(rnd, k))} at {st}">'
                   if (rdir / rel).exists() else "<i>no screenshot</i>")
            cells.append(f"<figure>{img}<figcaption>{st}</figcaption></figure>")
        return "".join(cells)

    kept = [r for r in results if r["outcome"] == "pass"]
    failed = [r for r in results if r["outcome"] != "pass"]
    body = [f"<h1>{e(job)} · round {rnd}</h1>",
            (f"<p>{len(kept)} kept of {len(results)}. Shown at actual size. Pick with "
             f"<code>kage franky pick {e(job)} &lt;n&gt;</code>, where n is the number after the v "
             f"in a variant's name.</p>")]
    # the latest version (Chirag's note applied) leads; the taste alternates follow (Cycle 90 S1b)
    kept.sort(key=lambda r: r.get("role") != "latest")
    for r in kept:
        base = (" · latest" if r.get("role") == "latest" else "") + (f" · from {e(r['base'])}" if r.get("base") else "")
        notes = "".join(f"<li>{e(n)}</li>" for n in r.get("notes") or [])
        body.append(f'<section><h2>{e(label(rnd, r["k"]))}{base}</h2><p>{e(r["brief"])}</p>'
                    f'<div class="shots">{shots(r["k"])}</div>{f"<ul>{notes}</ul>" if notes else ""}</section>')
    if failed:
        body.append("<h2>Spent every try</h2><ul>" + "".join(
            f'<li><b>{e(label(rnd, r["k"]))}</b> {e(r["brief"])}: {e(str(r.get("defect")))}</li>' for r in failed) + "</ul>")
    doc = ('<!doctype html><html><head><meta charset="utf-8"><title>' + e(f"{job} r{rnd}") + "</title><style>"
           ":root{color-scheme:light dark}body{font:14px system-ui;margin:16px;background:Canvas;color:CanvasText}"
           "section{border-top:1px solid GrayText;padding:8px 0}.shots{display:flex;flex-wrap:wrap;gap:12px}"
           "figure{margin:0}img{max-width:100%;border:1px solid GrayText}"
           "</style></head><body>" + "\n".join(body) + "</body></html>")
    rdir.mkdir(parents=True, exist_ok=True)
    out = rdir / "gallery.html"
    out.write_text(doc)
    return out


def _kept(ledger: Ledger, job: str, rnd: int) -> dict:
    return {r["variant"]: r for r in ledger.read()
            if r["kind"] == "variant_kept" and r["job"] == job and r["round"] == rnd}


def shortlist(ledger: Ledger, job: str, rnd: int, variants: list) -> list:
    """Record the shortlist: any number of this round's kept variants, from one to all."""
    kept = _kept(ledger, job, rnd)
    bad = [v for v in variants if v not in kept]
    if not variants or bad:
        raise ValueError(f"not kept in {job} round {rnd}: {bad or 'nothing named'}")
    ledger.write("shortlisted", job=job, rnd=rnd, variants=sorted(set(variants)))
    return sorted(set(variants))


UI_AXIS = "taste or style: palette, type, shapes and mood, with every field still shown"


def refine(ledger: Ledger, job: str, rnd: int, contract: dict, *, axis: str | None = None,
           n_per_base: int = 3, note: str | None = None, ui: bool = False) -> list:
    """The next round's briefs: n edits of each shortlisted variant along one axis, each
    carrying its base page so the model edits it instead of starting over. In the UI phase
    (Cycle 90 S1b) the axis is taste, and Chirag's note, when given, adds one brief per base
    that applies only that change: the round's `latest` version."""
    import pathlib
    picks = [r for r in ledger.read() if r["kind"] == "shortlisted" and r["job"] == job and r["round"] == rnd]
    if not picks:
        raise ValueError(f"nothing shortlisted in {job} round {rnd}")
    kept = _kept(ledger, job, rnd)
    axis = axis or (UI_AXIS if ui else next_axis(contract, rnd))
    briefs = []
    for v in picks[-1]["variants"]:
        page = (pathlib.Path(kept[v]["path"]).parent / "page.html").read_text()
        if note:
            briefs.append({"brief": f"Keep {label(rnd, v)} ({kept[v]['brief']}), the page below, exactly as it is, "
                                    f"except for this one change Chirag asked for: {note}",
                           "base": label(rnd, v), "page": page, "role": "latest"})
        for i in range(1, n_per_base + 1):
            briefs.append({"brief": f"Keep the form of {label(rnd, v)} ({kept[v]['brief']}), the page below. "
                                    f"Change only its {axis}: edit {i} of {n_per_base}, each one different.",
                           "base": label(rnd, v), "page": page})
    ledger.write("refined", job=job, rnd=rnd, bases=[label(rnd, v) for v in picks[-1]["variants"]],
                 next_axis=axis, n_per_base=n_per_base)
    ledger.write("state", job=job, rnd=rnd + 1, to="queued")
    return briefs


# ---------------------------------------------------------------- part 9: sharing the model, preflight, restart (S4)
# One Franky model call at a time, and never while someone else is using a local model.
# "Using" is read from Ollama itself: /api/ps keeps expires_at at now + keep_alive while a
# request runs and freezes it when the request ends (measured 2026-11-13), so the last use
# is expires_at - keep_alive, whoever the client was. audit.jsonl can't answer this: a
# local `kage ask` or cockpit chat writes no audit record.

YIELD_S = 120
KEEP_ALIVE_S = 300
WAIT_POLL_S = 10
OWN_SLACK_S = 2
WORKING = ("checking", "sealing", "writing", "safety check", "sealed test", "reworking", "gallery")
RERUN = ("checking", "sealing", "gallery")


def _get_json(url: str, timeout: float = 3):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.load(r)


def last_model_use(cfg: dict, *, keep_alive: float = KEEP_ALIVE_S, fetch=_get_json) -> float | None:
    """The epoch time any loaded model was last used, or None when nothing is loaded. A
    client that pins a model (keep_alive=-1) reads as in use for good, so Franky waits and
    says why rather than guessing."""
    import datetime
    base = cfg.get("ollama_url", "http://localhost:11434")
    times = [datetime.datetime.fromisoformat(m["expires_at"]).timestamp() - keep_alive
             for m in fetch(base + "/api/ps").get("models", []) if m.get("expires_at")]
    return max(times) if times else None


def headroom(cfg: dict, *, run=None, fetch=_get_json) -> dict:
    """Free RAM (vm_stat's free pages) and the loaded models. It explains a wait and never
    gates one, so every failure is a None, not an error."""
    import subprocess
    run = run or (lambda: subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=5).stdout)
    free = None
    try:
        out = run()
        page = int(re.search(r"page size of (\d+) bytes", out).group(1))
        free = round(int(re.search(r"Pages free:\s+(\d+)", out).group(1)) * page / 2**30, 2)
    except (OSError, AttributeError, ValueError, subprocess.SubprocessError):
        pass
    try:
        models = [m["name"] for m in fetch(cfg.get("ollama_url", "http://localhost:11434") + "/api/ps").get("models", [])]
    except (OSError, ValueError, KeyError):
        models = None
    return {"free_ram_gib": free, "models_loaded": models}


class ModelTurn:
    """Wraps a generator so each call takes the model lock, then waits out the yield rule,
    logging `next up` and one `headroom` record per wait. Franky's own last call is not
    someone else's use: its end time is remembered, and keep_alive is learned from it."""

    def __init__(self, ledger: Ledger, cfg: dict, *, lock_path=None, fetch=_get_json, sleep=time.sleep,
                 clock=time.time, poll_s: float = WAIT_POLL_S, run=None):
        import pathlib
        self.ledger, self.cfg, self.fetch, self.sleep, self.clock, self.poll_s, self.run = (
            ledger, cfg, fetch, sleep, clock, poll_s, run)
        self.lock_path = pathlib.Path(lock_path) if lock_path else franky_home() / "model.lock"
        self.keep_alive = KEEP_ALIVE_S
        self.own_end = None

    def _others_recent(self) -> bool:
        try:
            last = last_model_use(self.cfg, keep_alive=self.keep_alive, fetch=self.fetch)
        except (OSError, ValueError, KeyError):
            return False  # Ollama unreachable: the call itself fails loudly, so don't also wait forever
        if last is None or self.clock() - last >= YIELD_S:
            return False
        return not (self.own_end is not None and abs(last - self.own_end) <= OWN_SLACK_S)

    def _wait(self, log, why: str, ready) -> None:
        if ready():
            return
        log("state", to="next up")
        log("headroom", waiting_on=why, **headroom(self.cfg, run=self.run, fetch=self.fetch))
        while not ready():
            self.sleep(self.poll_s)

    def wrap(self, gen, *, job: str, rnd: int, variant: int):
        import fcntl

        def log(kind, **x):
            return self.ledger.write(kind, job=job, rnd=rnd, variant=variant, **x)

        def turn(prompt, cfg, on_status=lambda s: None):
            self.lock_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.lock_path, "a") as fh:
                def locked():
                    try:
                        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        return True
                    except BlockingIOError:
                        return False
                self._wait(log, "another Franky call", locked)
                try:
                    self._wait(log, "you're using the model", lambda: not self._others_recent())
                    log("state", to="writing")
                    return gen(prompt, cfg, on_status=on_status)
                finally:
                    self.own_end = self.clock()
                    self._learn_keep_alive()
                    fcntl.flock(fh, fcntl.LOCK_UN)
        return turn

    def _learn_keep_alive(self) -> None:
        import datetime
        try:
            model = self.cfg.get("ollama_model", "qwen3:14b")
            for m in self.fetch(self.cfg.get("ollama_url", "http://localhost:11434") + "/api/ps").get("models", []):
                if m.get("name") == model and m.get("expires_at"):
                    ka = datetime.datetime.fromisoformat(m["expires_at"]).timestamp() - self.own_end
                    if 0 < ka < 24 * 3600:
                        self.keep_alive = ka
        except (OSError, ValueError, KeyError):
            pass


def preflight(*, job: str, cfg: dict, env: dict, ledger: Ledger, orbit_path, registry_path,
              fetch=_get_json) -> bool:
    """Ollama answers, the model is present, and the live orbit.html passes the safety check
    in a browser launched inside the sandbox env, which also proves the browser launches
    there. A failure logs cant_run and `blocked`; Franky installs nothing and asks for no
    permission."""
    def log(kind, **x):
        return ledger.write(kind, job=job, **x)

    def fail(reason, fix):
        log("proc_end", proc="preflight", ok=False, detail=reason)
        log("cant_run", proc="preflight", reason=reason, fix=fix)
        log("state", to="blocked")
        return False

    log("proc_start", proc="preflight", pid=None)
    model = cfg.get("ollama_model", "qwen3:14b")
    try:
        names = [m["name"] for m in fetch(cfg.get("ollama_url", "http://localhost:11434") + "/api/tags").get("models", [])]
    except (OSError, ValueError, KeyError) as exc:
        return fail(f"Ollama did not answer: {exc}", "start Ollama")
    if model not in names and f"{model}:latest" not in names:
        return fail(f"model {model} is not installed", f"ollama pull {model}")
    s = _in_child({"mode": "safety", "path": str(orbit_path), "registry": str(registry_path), "env": env},
                  SAFETY_HARD_S)
    verdict, why, _notes = safety_verdict(s)
    if verdict == "cant_run":
        return fail(why, "run `uv run playwright install chromium`")
    if verdict != "pass":
        return fail(f"the live orbit.html fails the safety check: {why}", "fix orbit.html before building on it")
    log("proc_end", proc="preflight", ok=True, detail="")
    return True


def replay(ledger: Ledger) -> dict:
    """Every job rebuilt from the ledger: its state and round, and every try that started
    but never ended (a crash or a reboot mid-try)."""
    jobs: dict = {}
    ended = set()
    started: dict = {}
    for r in ledger.read():
        j = jobs.setdefault(r["job"], {"state": None, "round": None, "interrupted": []})
        if r["kind"] == "job_created" and j["state"] is None:
            j["state"] = "not started"
        if r["kind"] == "state":
            j["state"], j["round"] = r["to"], r["round"] if r["round"] is not None else j["round"]
        if r.get("try") is not None:
            key = (r["job"], r["round"], r["variant"], r["try"])
            started.setdefault(key, None)
            if r["kind"] == "try_end":
                ended.add(key)
    for key in started:
        if key not in ended:
            jobs[key[0]]["interrupted"].append(key[1:])
    return jobs


def recover(ledger: Ledger) -> dict:
    """After a restart: each interrupted try ends as an error that spends nothing, and its
    job goes back to `next up`. A job caught in checking, sealing or the gallery is listed
    to re-run that step. Running it twice changes nothing more."""
    jobs = replay(ledger)
    rerun = []
    for job, j in jobs.items():
        for rnd, variant, attempt in j["interrupted"]:
            ledger.write("try_end", job=job, rnd=rnd, variant=variant, attempt=attempt, outcome="error",
                         defect="interrupted by a restart", counts_try=False)
        if j["interrupted"] or j["state"] == "writing":
            ledger.write("state", job=job, rnd=j["round"], to="next up")
        elif j["state"] == "sealing" and _pending_decision(ledger, job) is not None:
            # the worker was sealing after Chirag's pick (Cycle 90 S1b): it runs again by itself
            ledger.write("state", job=job, rnd=j["round"], to="next up")
        elif j["state"] in RERUN:
            rerun.append(job)
    return {"jobs": replay(ledger), "rerun": rerun}


# ---------------------------------------------------------------- part 10: memory: rulebook, precedents, corrections (S5)
# The rulebook is Chirag's: Franky reads it and never writes it. A lesson is staged, then
# appended only by `accept_lesson`, which only the CLI calls on Chirag's say-so. Precedents
# are plain files, never memory notes, so nothing retrieves them into an unrelated ask.
# Corrections are memory notes in identity `franky`, written from the ledger between rounds.

PRECEDENTS_PER_PROMPT = 2
LESSON_MAX = 400
FAILED_TRY = ("shape_fail", "safety_fail", "sealed_fail")


def read_rulebook(home=None) -> str:
    """The rulebook's text, or "" when there is none."""
    import pathlib
    p = pathlib.Path(home or franky_home()) / "rulebook.md"
    return p.read_text() if p.exists() else ""


def propose_lesson(text: str, *, home=None) -> str:
    """Stage one lesson for Chirag. Returns its id; nothing reaches the rulebook yet."""
    import datetime
    import hashlib
    import pathlib
    text = " ".join(text.split())
    if not text or len(text) > LESSON_MAX:
        raise ValueError(f"a lesson is one line of 1-{LESSON_MAX} characters")
    lid = datetime.datetime.now().strftime("%Y%m%dT%H%M%S") + "-" + hashlib.sha256(text.encode()).hexdigest()[:6]
    d = pathlib.Path(home or franky_home()) / "lessons" / "pending"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{lid}.md").write_text(text + "\n")
    return lid


def accept_lesson(lid: str, *, home=None) -> str:
    """Append a staged lesson to the rulebook and file it as accepted. Chirag's action only."""
    import pathlib
    if not re.fullmatch(r"\d{8}T\d{6}-[0-9a-f]{6}", lid):
        raise ValueError(f"not a lesson id: {lid!r}")
    root = pathlib.Path(home or franky_home())
    src = root / "lessons" / "pending" / f"{lid}.md"
    if not src.exists():
        raise ValueError(f"no staged lesson {lid}")
    text = src.read_text().strip()
    with open(root / "rulebook.md", "a") as fh:
        fh.write(f"- {text}\n")
    (root / "lessons" / "accepted").mkdir(parents=True, exist_ok=True)
    src.rename(root / "lessons" / "accepted" / f"{lid}.md")
    return text


def precedents(home=None) -> list:
    """Every precedent file. The first read seeds the folder with w1 and w4 in page form,
    from `franky_seeds.json` beside this module."""
    import pathlib
    d = pathlib.Path(home or franky_home()) / "precedents"
    if not d.exists():
        d.mkdir(parents=True)
        for seed in json.loads(pathlib.Path(__file__).with_name("franky_seeds.json").read_text()):
            (d / f"{seed['id']}.json").write_text(json.dumps(seed, indent=1, ensure_ascii=False))
    out = []
    for f in sorted(d.glob("*.json")):
        try:
            p = json.loads(f.read_text())
        except ValueError:
            continue
        if isinstance(p, dict) and isinstance(p.get("page"), str) and isinstance(p.get("contract"), dict):
            out.append(p)
    return out


def save_precedent(pid: str, *, page: str, contract: dict, verdict: str, reason: str, home=None) -> None:
    """A picked or rejected variant, kept as a plain file (written by pick and reject)."""
    import pathlib
    if verdict not in ("picked", "rejected") or not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,63}", pid):
        raise ValueError(f"bad precedent {pid!r} / {verdict!r}")
    d = pathlib.Path(home or franky_home()) / "precedents"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{pid}.json").write_text(json.dumps({"id": pid, "verdict": verdict, "reason": reason,
                                               "contract": contract, "page": page}, indent=1, ensure_ascii=False))


def _field_kinds(fields) -> list:
    return sorted((f.get("type"), "[]" in f.get("path", "")) for f in fields or [])


def pick_precedents(fields: list, items: list, n: int = PRECEDENTS_PER_PROMPT) -> list:
    """The n pages whose field types best match this contract's, deterministically: most
    shared (type, in-a-list) pairs, then fewest extra fields, then id. Only seeds and picks
    teach; a rejected page is kept for the record, not shown."""
    import collections
    want = collections.Counter(_field_kinds(fields))

    def rank(p):
        have = collections.Counter(_field_kinds(p["contract"].get("fields")))
        shared = sum((want & have).values())
        return (-shared, sum(have.values()) - shared, str(p.get("id")))
    usable = [p for p in items if p.get("verdict") in ("seed", "picked")]
    return [p["page"] for p in sorted(usable, key=rank)[:n]]


def record_corrections(ledger: Ledger, job: str, *, save=None) -> list:
    """One `franky-corrections` note per failed try that named a defect, in identity
    `franky`, embedded later by `kage reindex` (embed=False keeps Ollama free mid-job). A
    `correction` record marks each try written, so a second call writes nothing."""
    if save is None:
        from kage.notes import _save as save
    recs = [r for r in ledger.read() if r["job"] == job]
    done = {(r["round"], r["variant"], r["try"]) for r in recs if r["kind"] == "correction"}
    briefs = {(r["round"], r["variant"]): r.get("brief") for r in recs if r["kind"] in ("variant_kept", "variant_failed")}
    ids = []
    for r in recs:
        key = (r["round"], r["variant"], r["try"])
        if r["kind"] != "try_end" or r.get("outcome") not in FAILED_TRY or not r.get("defect") or key in done:
            continue
        text = (f"Correction log -- Franky {job} {label(r['round'], r['variant'])} try {r['try']} ({r['ts'][:10]}): "
                f"{r['outcome']}: {r['defect']}. Brief: {briefs.get(key[:2]) or 'unknown'}.")
        mid = save(text, project="franky-corrections", identities=["franky"], source="franky", embed=False)
        ledger.write("correction", job=job, rnd=r["round"], variant=r["variant"], attempt=r["try"], mem_id=mid)
        done.add(key)
        ids.append(mid)
    return ids


# ---------------------------------------------------------------- part 11: jobs, the worker and pick (S8)
# A job is a folder, jobs/<job>/, holding contract.json, meta.json (its widget id and the live
# orbit.html hash at creation), fixture.json and seal.json once sealed, and r<round>/ per round.
# Every change of state is a ledger record; the folder only holds what a record points at.
# Global owner controls (pause/resume/stop) live in owner.json, not the ledger: a ledger record
# needs a job, and /kage/franky would list a global one as a job.

JOB_ID = re.compile(r"\A[a-z0-9][a-z0-9_-]{0,63}\Z")
QUEUED = ("queued", "next up")


def _jobs(home=None):
    import pathlib
    return pathlib.Path(home or franky_home()) / "jobs"


def job_dir(job: str, home=None):
    if not isinstance(job, str) or not JOB_ID.fullmatch(job):
        raise ValueError(f"not a job id: {job!r}")
    return _jobs(home) / job


def _read(path, default=None):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def _live():
    from kage.widget_gate import ORBIT, REGISTRY
    return ORBIT, REGISTRY


def _sha(text: str) -> str:
    import hashlib
    return hashlib.sha256(text.encode()).hexdigest()


def check_contract(contract) -> list:
    """What is wrong with a contract's shape, before anything reads the endpoint."""
    bad = []
    if not isinstance(contract, dict):
        return ["the contract is not a JSON object"]
    if not isinstance(contract.get("title"), str) or not 0 < len(contract["title"]) <= 24:
        bad.append("title: 1-24 characters")
    if not isinstance(contract.get("kind"), str) or not _KIND.fullmatch(contract["kind"]):
        bad.append("kind: a lowercase letter, then up to 23 letters or digits")
    if contract.get("endpoint") not in FRANKY_ENDPOINTS:
        bad.append(f"endpoint: one of {', '.join(FRANKY_ENDPOINTS)}")
    fields = contract.get("fields")
    if not isinstance(fields, list) or not fields or not all(
            isinstance(f, dict) and isinstance(f.get("path"), str) and f.get("type") in FIELD_TYPES for f in fields):
        bad.append(f"fields: a non-empty list of {{path, type}} with type in {', '.join(FIELD_TYPES)}")
    if not isinstance(contract.get("refresh_s", 300), int) or contract.get("refresh_s", 300) < 0:
        bad.append("refresh_s: a whole number of seconds, 0 for once")
    for k in ("variant_briefs", "axis_ladder"):
        if k in contract and not (isinstance(contract[k], list) and all(isinstance(x, str) and x.strip() for x in contract[k])):
            bad.append(f"{k}: a list of non-empty strings")
    return bad


def _estimate_range(n: int):
    # ponytail: read the numbers back out of estimate()'s own sentence so the formula lives in
    # one place. Ceiling: a change to that sentence's wording breaks this; the test pins both.
    m = re.search(r"≈ (\d+)–(\d+) min", estimate(n))
    return (int(m.group(1)), int(m.group(2))) if m else (None, None)


def new_job(contract: dict, *, ledger: Ledger, home=None, shaper=shape) -> str:
    """Create jobs/<job>/, reserve its widget id, log job_created, and run the feasibility
    check at once. Ends `your go` or `blocked`."""
    import datetime
    bad = check_contract(contract)
    if bad:
        raise ValueError("; ".join(bad))
    orbit_p, reg_p = _live()
    orbit_src, reg_src = orbit_p.read_text(), reg_p.read_text()
    root = _jobs(home)
    root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    job, n = f"{contract['kind']}-{stamp}", 1
    while (root / job).exists():
        n += 1
        job = f"{contract['kind']}-{stamp}-{n}"
    taken = [(_read(d / "meta.json", {}) or {}).get("wid", "") for d in root.iterdir() if d.is_dir()]
    wid = next_widget_id(orbit_src, reg_src, " ".join(taken))
    d = root / job
    d.mkdir()
    (d / "contract.json").write_text(json.dumps(contract, indent=1, ensure_ascii=False))
    (d / "meta.json").write_text(json.dumps({"wid": wid, "orbit_sha256": _sha(orbit_src), "created": stamp}))
    briefs = round1_briefs(contract)
    ledger.write("job_created", job=job, title=contract["title"], endpoint=contract["endpoint"],
                 axis_ladder=list(contract.get("axis_ladder") or AXIS_LADDER), n_briefs=len(briefs),
                 contract_sha256=_sha(json.dumps(contract, sort_keys=True)), session=None, wid=wid)
    ledger.write("state", job=job, to="checking")
    ok, lines, _lat = feasible(contract, shaper)
    lo, hi = _estimate_range(len(briefs))
    ledger.write("feasibility", job=job, verdict="possible" if ok else "not_possible",
                 claims=[{"claim": t, "ok": v == "PASS", "detail": ""} for v, t in lines],
                 estimate_min=lo, estimate_max=hi, assumptions=estimate(len(briefs)))
    ledger.write("state", job=job, to="your go" if ok else "blocked")
    return job


def recheck(job: str, *, ledger: Ledger, home=None, shaper=shape) -> bool:
    """Re-run the feasibility check, from your go or blocked only (a job past go is sealed)."""
    st = _state(ledger, job)["state"]
    if st not in ("your go", "blocked"):
        raise ValueError(f"{job} is past the feasibility check ({st})")
    contract = _read(job_dir(job, home) / "contract.json")
    ledger.write("state", job=job, to="checking")
    ok, lines, _lat = feasible(contract, shaper)
    lo, hi = _estimate_range(len(round1_briefs(contract)))
    ledger.write("feasibility", job=job, verdict="possible" if ok else "not_possible",
                 claims=[{"claim": t, "ok": v == "PASS", "detail": ""} for v, t in lines],
                 estimate_min=lo, estimate_max=hi, assumptions=estimate(len(round1_briefs(contract))))
    ledger.write("state", job=job, to="your go" if ok else "blocked")
    return ok


def _state(ledger: Ledger, job: str) -> dict:
    return replay(ledger).get(job) or {"state": None, "round": None, "interrupted": []}


UI_BATCH = 4


def _ui_phase(ledger: Ledger, job: str) -> bool:
    """True until the job has been sealed. Since Cycle 90 S1b a job draws its UI first and is
    sealed only after Chirag's pick; a job sealed at go (before S1b) is never in it."""
    return not any(r["kind"] == "sealed" and r["job"] == job for r in ledger.read())


def _pending_decision(ledger: Ledger, job: str):
    """Chirag's last UI-phase pick that is not yet handed over, rejected, cancelled or failed
    (a hand-over that can never pass gives the pick back to him: `decision_failed`), or None."""
    dec = None
    for r in ledger.read():
        if r["job"] != job:
            continue
        if r["kind"] == "decided":
            dec = r
        elif r["kind"] == "decision_failed" or (
                r["kind"] == "state" and r.get("to") in ("handed over", "rejected", "cancelled")):
            dec = None
    return dec


def _write_fixture(job: str, contract: dict, *, ledger: Ledger, home=None, fixturer=None) -> dict | None:
    """Read the endpoint's masked fixture into jobs/<job>/fixture.json. An endpoint that does
    not answer blocks the job with the reason and returns None."""
    try:
        fx = (fixturer or fixture)(contract["endpoint"])
    except Exception as exc:  # the endpoint not answering is a reason, not a crash
        ledger.write("cant_run", job=job, proc="seal", reason=f"the fixture could not be read: {exc}",
                     fix="check that the endpoint answers")
        ledger.write("state", job=job, to="blocked")
        return None
    (job_dir(job, home) / "fixture.json").write_text(json.dumps(fx, ensure_ascii=False))
    return fx


def go(job: str, *, ledger: Ledger, batch=None, by: str = "chirag", home=None, fixturer=None) -> bool:
    """Chirag's go after POSSIBLE: read the masked fixture and queue round 1. Nothing is sealed:
    the UI is decided first and the seal waits for Chirag's pick (Cycle 90 S1b). Round 1 is
    menu's UI_BATCH variants unless a batch is given; a contract's own briefs or a spec job's
    copies all run, as before."""
    d = job_dir(job, home)
    if _state(ledger, job)["state"] != "your go":
        raise ValueError(f"{job} is not waiting for your go")
    if batch is not None and (not isinstance(batch, int) or batch < 1):
        raise ValueError("batch: a whole number of variants, at least 1")
    contract = _read(d / "contract.json")
    menu = not contract.get("variant_briefs") and _spec(contract) is None
    ledger.write("go", job=job, by=by, batch_size=batch or (UI_BATCH if menu else None))
    if _write_fixture(job, contract, ledger=ledger, home=home, fixturer=fixturer) is None:
        return False
    ledger.write("state", job=job, rnd=1, to="queued")
    return True


def seal_job(job: str, *, ledger: Ledger, home=None, sealer=None, fixturer=None, contract=None,
             enqueue: bool = True, refetch: bool = True) -> bool:
    """(Re-)seal a job's test. Queues the job's round on success unless `enqueue` is false (the
    worker sealing after a UI-phase pick). With `refetch` false it seals against the fixture
    already on disk, the one the UI was drawn on, and blocks if that is gone: sealing against
    data Chirag never graded would be silent."""
    d = job_dir(job, home)
    contract = contract or _read(d / "contract.json")
    ledger.write("state", job=job, to="sealing")
    if refetch:
        fx = _write_fixture(job, contract, ledger=ledger, home=home, fixturer=fixturer)
    else:
        fx = _read(d / "fixture.json")
        if not isinstance(fx, dict) or not fx:
            ledger.write("cant_run", job=job, proc="seal", reason="the fixture the UI was drawn on is missing or unreadable",
                         fix="reject this job and start it again with kage franky new")
            ledger.write("state", job=job, to="blocked")
            return False
    if fx is None:
        return False
    rec = (sealer or seal)(contract, fx, _live()[0].read_text())
    (d / "seal.json").write_text(json.dumps(rec, ensure_ascii=False))
    muts = rec.get("mutants") or {}
    ledger.write("sealed", job=job, test_sha256=rec.get("sha256"),
                 known_goods_ok=all(v == "pass" for v in (rec.get("known_goods") or {}).values()),
                 mutants_failed=sum(v == "sealed_fail" for v in muts.values()), mutants_total=len(muts))
    if not rec.get("sealed"):
        ledger.write("cant_run", job=job, proc="seal", reason="; ".join(rec.get("why") or ["the seal failed"]),
                     fix="fix the contract or the sealed test, then kage franky seal " + job)
        ledger.write("state", job=job, to="blocked")
        return False
    if enqueue:
        ledger.write("state", job=job, rnd=_state(ledger, job)["round"] or 1, to="queued")
    return True


def add_brief(job: str, text: str, *, ledger: Ledger, home=None) -> int:
    """One more brief for the job's next round (round 1 if no round has run yet)."""
    job_dir(job, home)
    text = " ".join(str(text).split())
    if not text or len(text) > 200:
        raise ValueError("a brief is one line of 1-200 characters")
    st = _state(ledger, job)
    ran = any(r["kind"] == "variant_kept" or r["kind"] == "variant_failed"
              for r in ledger.read() if r["job"] == job and r["round"] == st["round"])
    rnd = (st["round"] or 1) + (1 if ran else 0)
    ledger.write("brief_added", job=job, text=text, for_round=rnd)
    return rnd


def refine_job(job: str, *, ledger: Ledger, axis=None, n_per_base: int = 3, note=None, home=None) -> int:
    """Turn the current shortlist into the next round's briefs, stored for the worker. In the
    UI phase that is a few taste alternates per base, plus the `latest` version with Chirag's
    note applied when he gives one (Cycle 90 S1b)."""
    d = job_dir(job, home)
    st = _state(ledger, job)
    if st["state"] != "your pick":
        raise ValueError(f"{job} has no round waiting for a pick")
    if not isinstance(n_per_base, int) or not 1 <= n_per_base <= 12:
        raise ValueError("n: 1-12 edits per base")
    if note is not None:
        note = " ".join(str(note).split())
        if not note or len(note) > 300:
            raise ValueError("a note is one line of 1-300 characters")
    rnd = st["round"]
    contract = _read(d / "contract.json")
    if _spec(contract) is not None and rnd >= 1 + SPEC_MAX_REFINES:
        raise ValueError(f"spec job: at most {SPEC_MAX_REFINES} refine rounds; pick or reject")
    # a spec job builds an approved design, so its refines stay on the ladder, not on taste
    briefs = refine(ledger, job, rnd, contract, axis=axis, n_per_base=n_per_base, note=note,
                    ui=_ui_phase(ledger, job) and _spec(contract) is None)
    (d / f"r{rnd + 1}").mkdir(parents=True, exist_ok=True)
    (d / f"r{rnd + 1}" / "briefs.json").write_text(json.dumps(briefs, ensure_ascii=False))
    return rnd + 1


SPEC_MAX_REFINES = 2


def _spec(contract: dict):
    """The approved design page, or None when the job has none."""
    s = contract.get("spec")
    return s if isinstance(s, str) and s.strip() else None


def round_briefs(job: str, rnd: int, *, ledger: Ledger, home=None) -> list:
    """Round 1: the contract's briefs (or the menu) cut to the go's batch, then every brief
    Chirag added, which the batch never cuts. Later rounds: the refined briefs, plus additions.
    In a spec job every added brief also starts from the spec page."""
    d = job_dir(job, home)
    recs = [r for r in ledger.read() if r["job"] == job]
    extra = [r["text"] for r in recs if r["kind"] == "brief_added" and r.get("for_round") == rnd]
    contract = _read(d / "contract.json", {})
    spec = _spec(contract)
    added = [{"brief": t, "base": "spec", "page": spec} if spec else {"brief": t} for t in extra]
    if rnd == 1:
        batch = next((r.get("batch_size") for r in reversed(recs) if r["kind"] == "go"), None)
        briefs = round1_briefs(contract)
        return (briefs[:batch] if batch else briefs) + added
    return (_read(d / f"r{rnd}" / "briefs.json", []) or []) + added


def owner(action: str, *, home=None) -> None:
    """Pause, resume or stop the worker. It checks between rounds."""
    import pathlib
    if action not in ("pause", "resume", "stop"):
        raise ValueError("pause, resume or stop")
    p = pathlib.Path(home or franky_home()) / "owner.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"action": action}))


def owner_action(home=None) -> str:
    import pathlib
    return (_read(pathlib.Path(home or franky_home()) / "owner.json", {}) or {}).get("action", "resume")


def cancel(job: str, *, ledger: Ledger, by: str = "chirag", home=None) -> None:
    job_dir(job, home)
    ledger.write("owner", job=job, action="cancel", by=by)
    ledger.write("state", job=job, to="cancelled")


def next_job(ledger: Ledger):
    """The oldest job waiting to run, or None."""
    for job, j in replay(ledger).items():
        if j["state"] in QUEUED:
            return job
    return None


def run_once(*, ledger: Ledger, cfg: dict, home=None, gen=None, runner=None, sealer=None) -> str | None:
    """One round of the oldest queued job; returns its new state, or None with nothing to do.
    A job Chirag picked in the UI phase gets its backend instead: seal, then hand over."""
    job = next_job(ledger)
    if job is None:
        return None
    if _pending_decision(ledger, job) is not None:
        return hand_over_decided(job, ledger=ledger, home=home, sealer=sealer)
    d = job_dir(job, home)
    orbit_p, reg_p = _live()
    env = sandbox_env(d / "sandbox")
    if not preflight(job=job, cfg=cfg, env=env, ledger=ledger, orbit_path=orbit_p, registry_path=reg_p):
        return "blocked"
    contract, meta = _read(d / "contract.json"), _read(d / "meta.json")
    rnd = _state(ledger, job)["round"] or 1
    briefs = round_briefs(job, rnd, ledger=ledger, home=home)
    turn = ModelTurn(ledger, cfg)
    r = (runner or run_round)(
        job=job, rnd=rnd, briefs=briefs, ledger=ledger, root=d, contract=contract,
        fixture=_read(d / "fixture.json"), seal_record=_read(d / "seal.json"), orbit_src=orbit_p.read_text(),
        registry_src=reg_p.read_text(), env=env, cfg=cfg, wid=meta["wid"],
        gen=turn.wrap(gen or generate, job=job, rnd=rnd, variant=None), rulebook=read_rulebook(home),
        precedents=pick_precedents(contract["fields"], precedents(home)))
    record_corrections(ledger, job)
    return r["state"]


def run_worker(*, ledger: Ledger, cfg: dict, home=None, poll_s: float = 10, sleep=time.sleep, once=False, **kw):
    """The foreground worker: recover after a restart, mark handed-over picks that went live,
    then run queued rounds until stopped. Owner controls are read between rounds."""
    # ponytail: stop and pause act between rounds, not between variants. Ceiling: a round of
    # 18 variants runs to its end after a stop. Upgrade: a check inside run_round's loop.
    recover(ledger)
    check_live(ledger, home=home)
    while True:
        action = owner_action(home)
        if action == "stop":
            owner("resume", home=home)
            return "stopped"
        if action == "pause":
            sleep(poll_s)
            continue
        state = run_once(ledger=ledger, cfg=cfg, home=home, **kw)
        if once:
            return state
        if state is None:
            sleep(poll_s)


def _block_of(src: str, wid: str):
    m = re.search(r"  /\* WIDGET-" + re.escape(wid) + r"-START \*/\n.*?  /\* WIDGET-" + re.escape(wid) + r"-END \*/\n",
                  src, re.DOTALL)
    return m.group(0) if m else None


def pick(job: str, variant: int, *, ledger: Ledger, home=None, by: str = "chirag") -> dict:
    """Chirag's pick of one kept variant. In the UI phase (Cycle 90 S1b) it is the decision:
    recorded, and the backend queued for the worker (seal, sealed test, diff), so it returns
    no artifacts. A job sealed at go hands over at once, as before."""
    job_dir(job, home)
    st = _state(ledger, job)
    if st["state"] != "your pick":
        raise ValueError(f"{job} has no round waiting for a pick")
    if not _ui_phase(ledger, job):
        return _hand_over(job, st["round"], variant, ledger=ledger, home=home, by=by)
    if variant not in _kept(ledger, job, st["round"]):
        raise ValueError(f"{label(st['round'], variant)} was not kept")
    ledger.write("decided", job=job, rnd=st["round"], variant=variant, by=by)
    ledger.write("state", job=job, rnd=st["round"], to="queued")
    return {"artifacts": [], "queued": True}


def hand_over_decided(job: str, *, ledger: Ledger, home=None, sealer=None) -> str:
    """The worker's half of a UI-phase pick: seal against the fixture the UI was drawn on, then
    hand over exactly as a pick did before S1b. Any failure blocks the job with its reason."""
    dec = _pending_decision(ledger, job)
    if not seal_job(job, ledger=ledger, home=home, sealer=sealer, enqueue=False, refetch=False):
        return "blocked"
    try:
        _hand_over(job, dec["round"], dec["variant"], ledger=ledger, home=home, by=dec.get("by") or "chirag")
    except ValueError as exc:
        # re-sealing can't cure these (the live orbit.html moved, the working copy changed), so
        # the pick goes back to Chirag instead of looping through kage franky seal (cold review)
        ledger.write("decision_failed", job=job, rnd=dec["round"], variant=dec["variant"], reason=str(exc))
        ledger.write("cant_run", job=job, proc="hand_over", reason=str(exc),
                     fix="pick another variant, or reject the job")
        ledger.write("state", job=job, rnd=dec["round"], to="your pick")
        return "your pick"
    return "handed over"


def _hand_over(job: str, rnd: int, variant: int, *, ledger: Ledger, home=None, by: str = "chirag") -> dict:
    """Hand over one kept variant without committing anything: refuse if the live orbit.html
    or the working copy moved, re-run the safety check and the sealed test on the exact
    bytes, then write the diff, the registry row and a test brief into jobs/<job>/pick/."""
    import difflib
    d = job_dir(job, home)
    st = {"round": rnd}
    meta, contract = _read(d / "meta.json"), _read(d / "contract.json")
    orbit_p, _reg = _live()
    live = orbit_p.read_text()
    if _sha(live) != meta["orbit_sha256"]:
        raise ValueError("the live orbit.html changed since the job was created; nothing is handed over")
    kept = _kept(ledger, job, st["round"]).get(variant)
    if not kept:
        raise ValueError(f"{label(st['round'], variant)} was not kept")
    wc = d / f"r{st['round']}" / f"v{variant}"
    cand = (wc / "orbit.html").read_text()
    if _sha(cand) != kept["sha256"]:
        raise ValueError(f"{label(st['round'], variant)}'s working copy changed since it was kept")
    env = sandbox_env(d / "sandbox")
    verdict, why, _n = safety_verdict(_in_child({"mode": "safety", "path": str(wc / "orbit.html"),
                                                 "registry": str(wc / "widget-registry.md"), "env": env}, SAFETY_HARD_S))
    if verdict != "pass":
        raise ValueError(f"the safety check no longer passes: {why}")
    rec = _read(d / "seal.json", {}) or {}
    if not check_seal(rec, contract):
        raise ValueError("the sealed test changed since sealing; run kage franky seal " + job)
    t = _in_child({"orbit": cand, "kind": contract["kind"], "endpoint": contract["endpoint"],
                   "fields": contract["fields"], "fixture": _read(d / "fixture.json"), "env": env}, SEAL_HARD_S)
    if t.get("verdict") != "pass":
        raise ValueError("the sealed test no longer passes: " + "; ".join(t.get("failures", [])[:2]))
    out = d / "pick"
    out.mkdir(exist_ok=True)
    (out / "orbit.diff").write_text("".join(difflib.unified_diff(
        live.splitlines(True), cand.splitlines(True), "a/src/kage/static/orbit.html", "b/src/kage/static/orbit.html")))
    (out / "registry-row.md").write_text((wc / "widget-registry.md").read_text().rstrip("\n").splitlines()[-1] + "\n")
    (out / "test-brief.md").write_text(
        f"tests/test_cockpit_orbit_browser.py asserts the exact DEFAULTS kinds that mount; after this pick "
        f"they gain {contract['kind']!r} ({meta['wid']}). Change those assertions through the 7-step gate "
        f"(local writes the test, cloud reviews), then run the full Orbit browser suite.\n")
    save_precedent(f"{job}-r{st['round']}-v{variant}", page=(wc / "page.html").read_text(), contract=contract,
                   verdict="picked", reason=f"picked by {by}", home=home)
    arts = [str(out / n) for n in ("orbit.diff", "registry-row.md", "test-brief.md")]
    ledger.write("picked", job=job, rnd=st["round"], variant=variant, sha256=kept["sha256"], artifacts=arts,
                 block_sha256=_sha(_block_of(cand, meta["wid"]) or ""))
    ledger.write("state", job=job, rnd=st["round"], to="handed over")
    return {"artifacts": arts}


def reject(job: str, variant=None, *, ledger: Ledger, home=None, reason: str = "") -> None:
    """Turn down one kept variant (kept as a precedent that never teaches) or the whole job."""
    d = job_dir(job, home)
    st = _state(ledger, job)
    if variant is None:
        ledger.write("rejected", job=job, rnd=st["round"], variant=None)
        ledger.write("state", job=job, rnd=st["round"], to="rejected")
        return
    if variant not in _kept(ledger, job, st["round"]):
        raise ValueError(f"{label(st['round'], variant)} was not kept")
    dec = _pending_decision(ledger, job)
    if dec and dec["variant"] == variant:
        # it would still be handed over; reject the whole job to stop that (cold review)
        raise ValueError(f"{label(st['round'], variant)} is your decided pick; reject the job to stop it")
    page = (d / f"r{st['round']}" / f"v{variant}" / "page.html").read_text()
    save_precedent(f"{job}-r{st['round']}-v{variant}", page=page, contract=_read(d / "contract.json"),
                   verdict="rejected", reason=reason or "rejected", home=home)
    ledger.write("rejected", job=job, rnd=st["round"], variant=variant)


def check_live(ledger: Ledger, home=None) -> list:
    """Every handed-over pick whose exact block is now in the live orbit.html goes live."""
    orbit_p, _r = _live()
    live = orbit_p.read_text()
    went = []
    for job, j in replay(ledger).items():
        if j["state"] != "handed over":
            continue
        rec = next((r for r in reversed(ledger.read()) if r["job"] == job and r["kind"] == "picked"), None)
        meta = _read(job_dir(job, home) / "meta.json", {}) or {}
        blk = _block_of(live, meta.get("wid", ""))
        if rec and blk and _sha(blk) == rec.get("block_sha256"):
            ledger.write("went_live", job=job, rnd=rec["round"], variant=rec["variant"], sha256=rec["sha256"])
            ledger.write("state", job=job, rnd=rec["round"], to="live")
            went.append(job)
    return went


def stats(ledger: Ledger) -> dict:
    """Counts across every job: tries by outcome, variants kept and failed, corrections written."""
    import collections
    recs = ledger.read()
    return {"jobs": len(replay(ledger)),
            "tries": dict(collections.Counter(r.get("outcome") for r in recs if r["kind"] == "try_end")),
            "kept": sum(r["kind"] == "variant_kept" for r in recs),
            "failed": sum(r["kind"] == "variant_failed" for r in recs),
            "corrections": sum(r["kind"] == "correction" for r in recs)}

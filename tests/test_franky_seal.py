import json
import re

import pytest

from kage import franky as F
from kage.widget_gate import ORBIT

ORBIT_SRC = ORBIT.read_text()
FIELDS = [{"path": "[].provider", "type": "string"},
          {"path": "[].models.[].m", "type": "string", "may_be_empty": True}]
CONTRACT = {"title": "PROVS", "kind": "provs", "endpoint": "/kage/limits", "fields": FIELDS}
FIXTURE = {"endpoint": "/kage/limits",
           "data": {"status": 200, "body": [{"provider": "alpha", "models": [{"m": "a1"}, {"m": "a2"}]},
                                            {"provider": "beta", "models": []},
                                            {"provider": "gamma", "models": [{"m": "g1"}]}]},
           "empty": {"status": 200, "body": []},
           "failed": {"status": 500, "body": {"error": "fixture failure"}}}


def _orbit_with(page, kind="provs", wid="w90"):
    lit = F.encode_page(F.child_page(page, F.tokens_css(ORBIT_SRC)))
    blk = F.wrapper(kind=kind, wid=wid, endpoint="/kage/limits", refresh_s=0, height=120,
                    contract=CONTRACT, page_literal=lit)
    return F.place(ORBIT_SRC, kind=kind, wid=wid, title="PROVS", width=300, block=blk)


def _run(orbit, **extra):
    return F.sealed_run({"orbit": orbit, "kind": "provs", "endpoint": "/kage/limits",
                         "fields": FIELDS, "fixture": FIXTURE, **extra})


# ---------------------------------------------------------------- fast, no browser

def test_place_adds_catalogue_fn_default_and_block():
    """place() writes the CAT entry, both FN entries, a DEFAULTS slot and the block, once each."""
    out = _orbit_with(F.known_goods(FIELDS)["html list"])
    assert out.count('provs:{ id:"w90", v:1, title:"PROVS", width:300,') == 1
    assert out.count("buildProvs: buildProvs") == 1 and out.count("provsCount: provsCount") == 1
    assert out.count("/* WIDGET-w90-START */") == 1 and out.count("/* WIDGET-w90-END */") == 1
    assert out.index("/* WIDGET-w4-END */") < out.index("/* WIDGET-w90-START */")


def test_place_slots_one_gutter_right_of_the_rightmost_default():
    """The new default sits GUTTER px right of the rightmost default widget's right edge."""
    def slot(src, width):
        lit = F.encode_page(F.child_page(F.known_goods(FIELDS)["html list"], F.tokens_css(src)))
        blk = F.wrapper(kind="provs", wid="w90", endpoint="/kage/limits", refresh_s=0, height=120,
                        contract=CONTRACT, page_literal=lit)
        out = F.place(src, kind="provs", wid="w90", title="PROVS", width=width, block=blk)
        d = re.search(r"var DEFAULTS=\[\n(.*?)\n  \];", out, re.DOTALL).group(1)
        m = re.search(r'kind:"provs",\s*x:(\d+), y:(\d+)', d)
        return int(m.group(1)), int(m.group(2))
    # the rightmost column holds w15 (y 60, stored body 111), w17 under it (y 233, body 96) and w24
    # under that (y 391, body 347); one gutter right would run off the 1440 stage, so the new widget
    # stacks under the LOWEST card of that column, w24 -- under any higher card it would land on one
    w15 = ',\n    {kind:"quotapro",  x:1072, y:60, g:null}'
    w17 = ',\n    {kind:"quotauni",  x:1072, y:233, g:null}'
    w24 = ',\n    {kind:"status",  x:1072, y:391, g:null}'
    w26 = ',\n    {kind:"usage",  x:1072, y:800, g:null}'
    assert w15 in ORBIT_SRC and w17 in ORBIT_SRC and w24 in ORBIT_SRC and w26 in ORBIT_SRC
    assert 'FRANKY.heights["quotapro"] || 111)' in ORBIT_SRC and 'FRANKY.heights["quotauni"] || 96)' in ORBIT_SRC
    assert 'FRANKY.heights["status"] || 347)' in ORBIT_SRC and 'FRANKY.heights["usage"] || 135)' in ORBIT_SRC
    # w26 is the lowest card of the column, so the next widget stacks under it
    assert slot(ORBIT_SRC, 300) == (1072, 800 + 135 + 50 + F.GUTTER)
    # without w26, under w24
    assert slot(ORBIT_SRC.replace(w26, ""), 300) == (1072, 391 + 347 + 50 + F.GUTTER)
    # without w24 either, under w17
    assert slot(ORBIT_SRC.replace(w26, "").replace(w24, ""), 300) == (1072, 233 + 96 + 50 + F.GUTTER)
    # a column of one: under w15, below its card (111 + 50)
    assert slot(ORBIT_SRC.replace(w26, "").replace(w24, "").replace(w17, ""), 300) == (1072, 60 + 111 + 50 + F.GUTTER)
    # with none of them, franky (x 580, 480 wide) is rightmost and a 234-wide widget still fits to its right
    assert slot(ORBIT_SRC.replace(w26, "").replace(w24, "").replace(w17, "").replace(w15, ""), 234) == (580 + 480 + F.GUTTER, 60)


def test_every_endpoint_the_live_orbit_fetches_has_a_stub():
    """The sealed test refuses any parent request it has no stub for, so a hand-built widget
    whose endpoint is missing from PARENT_STUBS makes every sealed run fail (w5, 2026-11-13)."""
    from kage.widget_gate import _declared_paths
    paths = _declared_paths(ORBIT_SRC)
    assert paths and paths <= set(F.PARENT_STUBS), sorted(paths - set(F.PARENT_STUBS))


def test_place_refuses_a_kind_or_id_already_present():
    """Placing over an existing kind or widget id raises instead of writing a second one."""
    with pytest.raises(ValueError):
        F.place(ORBIT_SRC, kind="todo", wid="w90", title="X", width=100, block="")
    with pytest.raises(ValueError):
        F.place(ORBIT_SRC, kind="fresh", wid="w4", title="X", width=100, block="")


@pytest.mark.parametrize("state,fields,body,want", [
    ("data", FIELDS, [], "data"),
    ("hostile", FIELDS, [], "data"),
    ("failed", FIELDS, [], "failed"),
    ("empty", FIELDS, [], "empty"),
    ("empty", [{"path": "[].provider", "type": "string"}], [], "data"),
    ("empty", FIELDS, [{"provider": "x", "models": [{"m": "y"}]}], "data"),
])
def test_expected_state_mirrors_the_wrapper(state, fields, body, want):
    """Empty reads as data unless every may_be_empty field is empty, exactly as FRANKY.allEmpty decides."""
    fx = {**FIXTURE, "empty": {"status": 200, "body": body}}
    assert F._expected_state(state, fx, fields) == want


def test_hostile_payload_lands_only_on_string_fields():
    """Every string the contract reads becomes the payload; other values are untouched."""
    data = [{"provider": "a", "n": 1, "models": [{"m": "x"}]}]
    out = F._with_hostile(data, FIELDS + [{"path": "[].n", "type": "number"}])
    assert out[0]["provider"] == F.HOSTILE and out[0]["models"][0]["m"] == F.HOSTILE and out[0]["n"] == 1
    assert data[0]["provider"] == "a"


@pytest.mark.parametrize("v,want", [(None, "null"), (True, "true"), (3.0, "3"), (2.5, "2.5"), ("s", "s")])
def test_js_str_matches_javascript_string(v, want):
    """Fixture values compare as JavaScript's String() would write them."""
    assert F._js_str(v) == want


def test_known_goods_and_mutants_are_well_formed():
    """Four known-goods that pass the shape check, 11 page mutants and 4 Orbit mutants, all distinct."""
    goods = F.known_goods(FIELDS)
    assert len(goods) == 4 and all(F.shape_check(p) is None for p in goods.values())
    pm = F.page_mutants(FIELDS)
    om = F.orbit_mutants(_orbit_with(goods["html list"]), "provs")
    assert len(pm) == 11 and len(om) == 4
    assert len(set(pm.values())) == 11 and goods["html list"] not in pm.values()


@pytest.mark.parametrize("sink", ["rows.innerHTML = ''", "el.outerHTML = s", "el.insertAdjacentHTML('beforeend', s)",
                                  "document.write(s)"])
def test_a_markup_sink_fails_the_shape_check_with_its_line(sink):
    """Asking the model never to use a markup sink did not work (4 of 4 L2 variants cleared rows with
    innerHTML), so the shape check refuses one, names it and its line, and says what to do instead."""
    good = F.known_goods(FIELDS)["html list"]
    anchor = "r.dataset.state = state;"
    assert good.count(anchor) == 1
    bad = good.replace(anchor, anchor + "\n" + sink + ";")
    d = F.shape_check(bad)
    name = sink.split("(")[0].split(".")[-1].split(" ")[0] if "document" not in sink else "document.write"
    line = bad[:bad.index(sink)].count("\n") + 1
    assert d and d.startswith(f"the page uses {name} (line {line})") and "textContent = ''" in d, d
    assert F.shape_check(good.replace(anchor, anchor + " r.textContent = '';")) is None

def test_seal_hash_changes_with_the_contract():
    """check_seal accepts the sealed contract and rejects any change to it."""
    rec = {"sealed": True, "sha256": F._test_hash(CONTRACT)}
    assert F.check_seal(rec, CONTRACT)
    assert not F.check_seal(rec, {**CONTRACT, "fields": FIELDS[:1]})
    assert not F.check_seal({**rec, "sealed": False}, CONTRACT)


@pytest.mark.parametrize("name,change", [
    ("PARENT_STUBS", lambda v: {**v, "/kage/extra": {}}),
    ("HOSTILE", lambda v: v + "x"),
    ("_CHILD_HEAD", lambda v: v.replace("e.source !== parent", "false")),
    ("_CHILD_TAIL", lambda v: v + " "),
    ("RUNTIME_REGION", lambda v: v + " "),
    ("WRAPPER", lambda v: v.replace('"allow-scripts"', '"allow-scripts allow-same-origin"')),
    ("BROWSER_ARGS", lambda v: []),
    ("STEP_S", lambda v: {**v, "load": 1}),
    ("_theme_helpers", lambda v: lambda: v() + "function kExtra(){}"),
])
def test_the_seal_hash_moves_when_anything_that_decides_the_verdict_changes(monkeypatch, name, change):
    """A seal stays valid only while the test it sealed is the same test: the S9 review changed
    HOSTILE, the child runtime, the theme helpers, RUNTIME_REGION and WRAPPER and the hash held."""
    before = F._test_hash(CONTRACT)
    monkeypatch.setattr(F, name, change(getattr(F, name)))
    assert F._test_hash(CONTRACT) != before, name


# ---------------------------------------------------------------- browser

@pytest.mark.parametrize("name", list(F.known_goods(FIELDS)))
def test_known_goods_pass(name):
    """Each structurally different known-good passes the sealed test."""
    r = _run(_orbit_with(F.known_goods(FIELDS)[name]))
    assert r["verdict"] == "pass", r["failures"]


def test_a_page_that_calls_the_theme_helpers_without_copying_them_passes(monkeypatch):
    """The frame defines the theme kit's helpers (U6, 2026-11-14: the model called kLeft
    without copying it and every value went empty). Without them the same page fails."""
    good = F.known_goods(FIELDS)["html list"]
    anchor = "r.dataset.state = state;"
    assert good.count(anchor) == 1
    page = good.replace(anchor, anchor + " r.title = kLeft('2030-01-01T00:00:00Z') + kPct(5)"
                        " + kClock('x') + kDay('x'); kBar(5);")
    assert _run(_orbit_with(page))["verdict"] == "pass"
    monkeypatch.setattr(F, "_theme_helpers", lambda: "")
    assert _run(_orbit_with(page))["verdict"] == "sealed_fail"


@pytest.mark.parametrize("name,assertion", [
    ("never reports loading", "loading first:"),
    ("a field hidden", "field [].provider:"),
    ("data written with innerHTML", "hostile text:"),
    ("a delayed request", "no request: the frame requested"),
])
def test_page_mutants_fail_on_their_own_assertion(name, assertion):
    """A broken page fails, and the hand-back names the assertion it broke."""
    r = _run(_orbit_with(F.page_mutants(FIELDS)[name]))
    assert r["verdict"] == "sealed_fail" and any(f.startswith(assertion) for f in r["failures"]), r


@pytest.mark.parametrize("name,assertion", [
    ("a wrapper with allow-same-origin", "the box:"),
    ("w4 broken", "w4 still renders:"),
])
def test_orbit_mutants_fail_on_their_own_assertion(name, assertion):
    """A broken wrapper or hand-written widget fails on its own assertion."""
    orbit = F.orbit_mutants(_orbit_with(F.known_goods(FIELDS)["html list"]), "provs")[name]
    r = _run(orbit)
    assert r["verdict"] == "sealed_fail" and any(f.startswith(assertion) for f in r["failures"]), r


def test_a_looping_page_is_a_freeze_not_a_hang():
    """A page that spins forever is safety_fail, found by the in-run probe well before the hard clock."""
    loop = F.known_goods(FIELDS)["html list"].replace(
        "kage.onData(function (state, data) {", "kage.onData(function (state, data) { if (state === 'data') { for (;;) {} }", 1)
    r = _run(_orbit_with(loop))
    assert r["verdict"] == "safety_fail" and r["failures"][0].startswith("freeze:")


def test_the_hard_clock_kills_a_run_that_never_reports():
    """With a hard clock shorter than any run, the parent kills the child and calls it a freeze."""
    r = F.sealed_run({"orbit": _orbit_with(F.known_goods(FIELDS)["html list"]), "kind": "provs",
                      "endpoint": "/kage/limits", "fields": FIELDS, "fixture": FIXTURE}, hard_s=0.5)
    assert r["verdict"] == "safety_fail" and "no result within" in r["failures"][0]


def test_measure_reports_size_and_caps_width():
    """measure() returns the page's own width + 30, and caps a very wide page at the stage."""
    tok = F.tokens_css(ORBIT_SRC)
    svg = F.measure(F.encode_page(F.child_page(F.known_goods(FIELDS)["svg ring"], tok)), FIXTURE)
    assert svg["ok"] and svg["width"] == 260 + 30
    wide = "<div id=r data-state=loading>" + "word " * 2000 + \
        "</div><script>kage.onData(function (s) { document.getElementById('r').dataset.state = s; });</script>"
    w = F.measure(F.encode_page(F.child_page(wide, tok)), FIXTURE)
    assert w["ok"] and w["width"] == F.STAGE_W
    liar = "<div id=r data-state=loading>x</div><script>kage.onData(function (s) {" \
        " parent.postMessage({type: 'size', w: 99999, h: 99999}, '*'); });</script>"
    big = F.measure(F.encode_page(F.child_page(liar, tok)), FIXTURE)
    assert big["ok"] and big["width"] == F.STAGE_W and big["height"] == 900


def test_seal_end_to_end():
    """All four known-goods pass and all fifteen mutants fail, so the job's test is sealed."""
    rec = F.seal(CONTRACT, FIXTURE, ORBIT_SRC)
    assert rec["sealed"], rec["why"]
    assert len(rec["known_goods"]) == 4 and len(rec["mutants"]) == 15
    assert json.dumps(rec)


def test_box_refuses_any_extra_sandbox_flag():
    """allow-forms keeps the origin opaque, so only the exact-attribute check catches it."""
    orbit = _orbit_with(F.known_goods(FIELDS)["html list"])
    i = orbit.index("/* WIDGET-w90-START */")
    orbit = orbit[:i] + orbit[i:].replace('f.setAttribute("sandbox", "allow-scripts");', 'f.setAttribute("sandbox", "allow-scripts allow-forms");', 1)
    r = _run(orbit)
    assert r["verdict"] == "sealed_fail" and any(f.startswith("the box: sandbox is") for f in r["failures"]), r


@pytest.mark.parametrize("snippet,named", [
    ("var pc = new RTCPeerConnection({});", "RTCPeerConnection"),
    ("var c = new webkitRTCPeerConnection({});", "RTCPeerConnection"),
    ("var d = new RTCDataChannel();", "RTCDataChannel"),
    ("var f = document.createElement('iframe');", "createElement('iframe'"),
    ("r.innerText = '<iframe src=x>';", "<iframe"),
    ("var f = {}; f.srcdoc = 'x';", "srcdoc"),
])
def test_a_network_route_fails_the_shape_check_with_its_line(snippet, named):
    """WebRTC and nested frames are refused before any browser runs, naming what and where;
    every page Franky has kept so far passes the same check (measured: 20 of 20)."""
    good = F.known_goods(FIELDS)["html list"]
    anchor = "r.dataset.state = state;"
    bad = good.replace(anchor, anchor + "\n" + snippet)
    d = F.shape_check(bad)
    line = bad[:bad.index(snippet)].count("\n") + 1
    assert d and d.startswith(f"the page uses {named}") and f"(line {line})" in d, d
    assert all(F.shape_check(p) is None for p in F.known_goods(FIELDS).values())


def test_no_harness_browser_lets_webrtc_out(tmp_path):
    """page.route never sees WebRTC and CSP cannot block it, so a generated page that opens an
    RTCPeerConnection would reach the network during the sealed test, the gallery shots and the
    gate render. Each launches with BROWSER_ARGS; a STUN target on a local UDP port counts what
    gets out, from the page itself and from a nested srcdoc frame (which beats in-frame hardening)."""
    import socket
    import threading

    from kage import widget_gate as g
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind(("127.0.0.1", 0))
    udp.settimeout(0.2)
    port = udp.getsockname()[1]
    hits, stop = [], threading.Event()

    def listen():
        while not stop.is_set():
            try:
                hits.append(udp.recvfrom(2000)[0][:2])
            except OSError:
                pass
    threading.Thread(target=listen, daemon=True).start()
    rtc = ("try { var pc = new RTCPeerConnection({iceServers: [{urls: 'stun:127.0.0.1:%d'}]}); "
           "pc.createDataChannel('x'); pc.createOffer().then(function (o) { pc.setLocalDescription(o); }); } catch (e) {}") % port
    nested = ("var f = document.createElement('iframe'); f.srcdoc = '<script>' + %s + '<\\/script>'; "
              "document.body.appendChild(f);") % json.dumps(rtc)
    good = F.known_goods(FIELDS)["html list"]
    anchor = "r.dataset.state = state;"
    page = good.replace(anchor, anchor + " if (state === 'data') { " + rtc + " " + nested + " }")
    orbit = _orbit_with(page)
    try:
        r = _run(orbit)
        n_sealed = len(hits)
        F._in_child({"mode": "shots", "orbit": orbit, "kind": "provs", "endpoint": "/kage/limits",
                     "fixture": FIXTURE, "dir": str(tmp_path / "shots")}, 120)
        n_shots = len(hits) - n_sealed
        path = tmp_path / "orbit.html"
        path.write_text(orbit)
        reg = tmp_path / "registry.md"
        reg.write_text(g.REGISTRY.read_text().rstrip("\n") + "\n| w90 | PROVS | v1 | test | - | - |\n")
        g.run(path, render=True, registry=reg)
        n_gate = len(hits) - n_sealed - n_shots
    finally:
        stop.set()
        udp.close()
    assert r["verdict"] in ("pass", "sealed_fail"), r
    assert (n_sealed, n_shots, n_gate) == (0, 0, 0), f"UDP packets out: sealed {n_sealed}, shots {n_shots}, gate {n_gate}"


def test_kage_status_sets_the_header_light_from_three_states_only():
    """A frame's kage.status draws a dot in its own card's header for on/off/err and removes
    it for anything else; the value only picks a fixed style and never reaches the page."""
    import asyncio

    from playwright.async_api import async_playwright
    orbit = _orbit_with("<div>status probe</div>")
    hostile = '<img src=x onerror="window.__pwned=1">'

    async def go():
        async with async_playwright() as p:
            b = await p.chromium.launch()
            pg = await b.new_page(viewport={"width": 1440, "height": 900})

            async def route(r):
                path = "/" + r.request.url.split("/", 3)[3].split("?")[0]
                if path == "/":
                    return await r.fulfill(status=200, content_type="text/html", body=orbit)
                if path in F.PARENT_STUBS:
                    return await r.fulfill(status=200, content_type="application/json",
                                           body=json.dumps(F.PARENT_STUBS[path]))
                return await r.abort()
            await pg.route("**/*", route)
            await pg.goto("http://orbit.invalid/")
            await pg.wait_for_selector('.w[data-kind="provs"] iframe')
            fr = None
            for _ in range(40):
                for f in pg.frames:
                    if f != pg.main_frame and "status probe" in await f.content():
                        fr = f
                if fr:
                    break
                await pg.wait_for_timeout(100)
            assert fr, "the probe frame never loaded"
            head = '.w[data-kind="provs"] .wt'
            seen = {}
            for v in ("on", "off", "err", "bogus", hostile, "__proto__", "toString", "on"):
                await fr.evaluate("v => kage.status(v)", v)
                await pg.wait_for_timeout(150)
                seen[v] = await pg.evaluate(f"""() => {{ var l = document.querySelector('{head} .led');
                    return l ? [l.dataset.state, l.childNodes.length, getComputedStyle(l).borderRadius] : null; }}""")
            others = await pg.evaluate("document.querySelectorAll('.w[data-kind=\"provs\"] .led').length")
            pwned = await pg.evaluate("!!window.__pwned || document.body.innerHTML.includes('onerror')")
            await b.close()
            return seen, others, pwned
    seen, others, pwned = asyncio.run(go())
    assert seen["off"] == ["off", 0, "50%"] and seen["err"] == ["err", 0, "50%"] and seen["on"] == ["on", 0, "50%"]
    for v in ("bogus", hostile, "__proto__", "toString"):
        assert seen[v] is None, v
    assert others == 1 and not pwned


def test_a_number_must_be_readable_not_only_in_a_data_value():
    """The first claude-usage card passed with 261% for a count and 243 for 243461: the
    data-values were right, the visible text was not. Formatted forms still pass."""
    card = ["CLAUDE USAGE\nYES 261% 243\n1423% 7587% 923\nWED 9 PM 757 MESSAGES"]
    assert "with a %" in F._shown_number(261, "windows.five_hour.requests", card)
    assert "not readable" in F._shown_number(243461, "windows.five_hour.output", card)
    assert "not readable" in F._shown_number(9237282, "windows.week.output", card)   # not "757 M"
    assert F._shown_number(757, "transcript_count", card) is None
    for shown in ("243,461 tokens", "243461", "243K", "243.5k out", "0.24M"):
        assert F._shown_number(243461, "x.output", [shown]) is None, shown
    assert F._shown_number(86.8, "ram_percent", ["RAM 87%"]) is None
    assert "not readable" in F._shown_number(7587, "x", ["8K"])


NUM_FIELDS = [{"path": "[].provider", "type": "string", "may_be_empty": True}, {"path": "[].n", "type": "number"}]


@pytest.mark.parametrize("show,failure", [
    ("String(v)", None),
    ("String(v) + (typeof v === 'number' ? '%' : '')", "field [].n: 261 is shown with a %"),
    ("(typeof v === 'number' ? String(v).slice(0, 3) : String(v))", "field [].n: the value 243461 is not readable"),
])
def test_the_sealed_run_reads_the_numbers_the_card_shows(show, failure):
    """A real sealed run: the same page with each number shown whole, with a %, or cut short."""
    page = F.known_goods(NUM_FIELDS)["html list"].replace("e.textContent = String(v);", f"e.textContent = {show};")
    contract = {**CONTRACT, "fields": NUM_FIELDS}
    lit = F.encode_page(F.child_page(page, F.tokens_css(ORBIT_SRC)))
    blk = F.wrapper(kind="provs", wid="w90", endpoint="/kage/limits", refresh_s=0, height=120,
                    contract=contract, page_literal=lit)
    orbit = F.place(ORBIT_SRC, kind="provs", wid="w90", title="PROVS", width=300, block=blk)
    # w4 shares /kage/limits and lists only providers with models, so each row carries one
    fx = {**FIXTURE, "data": {"status": 200, "body": [{"provider": "alpha", "n": 261, "models": [{"m": "a1"}]},
                                                      {"provider": "beta", "n": 243461, "models": [{"m": "b1"}]}]}}
    r = _run(orbit, fields=NUM_FIELDS, fixture=fx)
    if failure is None:
        assert r["verdict"] == "pass", r
    else:
        assert r["verdict"] == "sealed_fail" and any(f.startswith(failure) for f in r["failures"]), r


def test_a_number_may_be_signed_or_a_duration_and_the_boundaries_hold():
    """The cold review's cases: uptime as 3h 12m, a negative value, a hyphen that is not a
    sign, and the boundaries two surviving mutants crossed (all vs any, < 1 vs <= 1)."""
    S = F._shown_number
    for shown in ("UPTIME 3h 12m", "3h 12m 0s", "3:12:00", "192 min", "11520s"):
        assert S(11520, "uptime_seconds", [shown]) is None, shown
    assert S(90061, "uptime_seconds", ["1d 1h 1m 1s"]) is None and S(300, "uptime_seconds", ["5:00"]) is None
    assert "not readable" in S(11520, "uptime_seconds", ["UPTIME --"])
    assert "not readable" in S(11520, "uptime_seconds", ["2h 12m"])
    assert "not readable" in S(11520, "count", ["3h 12m"])
    assert S(-5, "x.delta", ["-5"]) is None and S(-5, "x.delta", [chr(0x2212) + "5"]) is None
    assert "not readable" in S(5, "x", ["-5"]) and "not readable" in S(-11, "x", ["2026-11-20"])
    assert S(261, "w.requests", ["261%  (261 total)"]) is None
    assert "not readable" in S(10, "x", ["11"])
    assert S(1000, "x", ["1" + chr(0x202F) + "000"]) is None


def _num_orbit(page):
    contract = {**CONTRACT, "fields": NUM_FIELDS}
    blk = F.wrapper(kind="provs", wid="w90", endpoint="/kage/limits", refresh_s=0, height=120, contract=contract,
                    page_literal=F.encode_page(F.child_page(page, F.tokens_css(ORBIT_SRC))))
    return F.place(ORBIT_SRC, kind="provs", wid="w90", title="PROVS", width=300, block=blk)


NUM_FX = {**FIXTURE, "data": {"status": 200, "body": [{"provider": "alpha", "n": 261, "models": [{"m": "a1"}]},
                                                      {"provider": "beta", "n": 243461, "models": [{"m": "b1"}]}]}}


def test_a_count_up_is_judged_on_the_number_it_settles_on():
    """Each number counts up from 0 over about 1.2s; the card ends right, so it passes."""
    count = ("if (typeof v === 'number') { e.textContent = '0'; (function (el, t) { var k = 0;"
             " var id = setInterval(function () { k += 1; el.textContent = String(Math.round(t * k / 6));"
             " if (k >= 6) clearInterval(id); }, 200); })(e, v); } else { e.textContent = String(v); }")
    page = F.known_goods(NUM_FIELDS)["html list"].replace("e.textContent = String(v);", count)
    r = _run(_num_orbit(page), fields=NUM_FIELDS, fixture=NUM_FX)
    assert r["verdict"] == "pass", r


def test_the_seal_carries_a_number_mutant_only_for_a_number_contract():
    """A contract with a number field gets a mutant that drops the number from the text, and the
    sealed run fails it on this assertion; a contract without one does not get it."""
    assert "a number not shown as text" not in F.page_mutants(FIELDS)
    r = _run(_num_orbit(F.page_mutants(NUM_FIELDS)["a number not shown as text"]), fields=NUM_FIELDS, fixture=NUM_FX)
    assert r["verdict"] == "sealed_fail" and any(f.startswith("field [].n: the value 261 is not readable")
                                                 for f in r["failures"]), r


@pytest.mark.parametrize("may_be_empty", [True, False])
def test_a_null_field_that_may_be_empty_can_be_hidden(may_be_empty):
    """A real sealed run of a page that hides null values, against a fixture whose [].tag is
    null everywhere. Only a field marked may_be_empty may be hidden; a field that is merely
    nullable must still be shown (status-20261123 r1 v2 failed every try on project = null)."""
    # provider may be empty too but is not, so the response stays "data" (a data fixture whose
    # may_be_empty fields are ALL empty is shown as empty by the runtime; a separate question)
    fields = [{"path": "[].provider", "type": "string", "may_be_empty": True},
              {"path": "[].tag", "type": "string", "nullable": True, "may_be_empty": may_be_empty}]
    page = F.known_goods(fields)["html list"].replace(
        "vals(data, f.path).forEach(function (v) {",
        "vals(data, f.path).filter(function (v) { return v != null; }).forEach(function (v) {")
    blk = F.wrapper(kind="provs", wid="w90", endpoint="/kage/limits", refresh_s=0, height=120,
                    contract={**CONTRACT, "fields": fields},
                    page_literal=F.encode_page(F.child_page(page, F.tokens_css(ORBIT_SRC))))
    orbit = F.place(ORBIT_SRC, kind="provs", wid="w90", title="PROVS", width=300, block=blk)
    fx = {**FIXTURE, "data": {"status": 200, "body": [{"provider": "alpha", "tag": None, "models": [{"m": "a1"}]},
                                                      {"provider": "beta", "tag": None, "models": [{"m": "b1"}]}]}}
    r = _run(orbit, fields=fields, fixture=fx)
    if may_be_empty:
        assert r["verdict"] == "pass", r
    else:
        assert r["verdict"] == "sealed_fail" and any(f.startswith("field [].tag:") for f in r["failures"]), r

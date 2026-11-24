import datetime as dt
import json
import threading
import time
from http.server import ThreadingHTTPServer

import pytest
from playwright.sync_api import sync_playwright

from kage import franky, serve, webapi


@pytest.fixture
def orbit_server(monkeypatch):
    """Serves the real orbit page over a real socket, using a threading server to avoid stalls."""
    monkeypatch.setattr(webapi, "get_franky", lambda limit_jobs=None: franky.PARENT_STUBS["/kage/franky"])
    monkeypatch.setattr(webapi, "get_claude_seat_quota", lambda seat: franky.PARENT_STUBS[f"/kage/claude-quota/{seat}"])
    monkeypatch.setattr(webapi, "get_status", lambda cfg: {"identity": "personal", "project": None, "project_source": "fallback", "session_turns": 8, "ram_percent": 42.0, "monitor_running": True, "mask_restored_count": 0})
    monkeypatch.setattr(webapi, "get_claude_usage_summary", lambda: franky.PARENT_STUBS["/kage/claude-usage"])
    serve._Handler.cfg = {"cockpit_layout": "orbit"}
    serve._Handler.token = "orbittoken123"
    serve._Handler.destination = "ollama"
    serve._Handler.start_time = time.monotonic()
    server = ThreadingHTTPServer(("127.0.0.1", 0), serve._Handler)
    port = server.server_address[1]
    serve._Handler.allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        thread.join(timeout=2)


def test_orbit_boots_under_the_real_server_without_errors(orbit_server):
    """Proves the orbit page boots without errors under the real server."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        errors = []
        console_messages = []
        page.on("pageerror", lambda error: errors.append(error))
        page.on("console", lambda msg: console_messages.append(msg.text) if any(x in msg.text for x in ["Refused to", "Content Security Policy"]) else None)
        page.goto(orbit_server)
        page.wait_for_timeout(6000)
        assert not errors, f"JavaScript errors: {errors}"
        assert not console_messages, f"Console messages: {console_messages}"
        assert page.evaluate("() => window.KAGE_TOKEN") == "orbittoken123"
        assert page.evaluate("() => document.querySelectorAll('.field .w').length") == 7
        assert page.evaluate("() => [...document.querySelectorAll('.field .w')].map(w => w.dataset.kind)") == ["todo", "quota", "franky", "quotapro", "quotauni", "status", "usage"], "all seven DEFAULTS widgets mount, in DEFAULTS order"
        browser.close()


def test_orbit_every_latch_slot_sits_exactly_one_gutter_away(orbit_server):
    """Proves every latch slot sits exactly one gutter away from the neighbour."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(orbit_server)
        page.wait_for_timeout(6000)
        result = page.evaluate(
            """() => {
                const K = window.__kage;
                const rects = K.rects(null);
                const neighbour = rects[0];
                const pretend = { width: neighbour.width, height: neighbour.height };
                const slots = K.latchSlots(pretend, [neighbour]);
                const gutter = K.GUTTER;
                const nonAdjacentCount = slots.reduce((count, slot) => {
                    const rect = { left: slot.x, top: slot.y, width: pretend.width, height: pretend.height, right: slot.x + pretend.width, bottom: slot.y + pretend.height };
                    return count + (K.adjacent(neighbour, rect) ? 0 : 1);
                }, 0);
                return { slotCount: slots.length, nonAdjacentCount, gutter };
            }"""
        )
        assert result["slotCount"] > 0
        assert result["nonAdjacentCount"] == 0, "Latch slots must be adjacent to the neighbour to prevent clipping."
        assert result["gutter"] == 12
        browser.close()


def test_orbit_latch_hysteresis_holds_past_the_catch_radius(orbit_server):
    """Proves latch hysteresis holds past the catch radius."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(orbit_server)
        page.wait_for_timeout(6000)
        result = page.evaluate(
            """() => {
                const K = window.__kage;
                const rects = K.rects(null);
                const neighbour = rects[0];
                const gutter = K.GUTTER;
                const pretend = (extra) => ({
                    left: neighbour.right + gutter + extra,
                    top: neighbour.top,
                    width: neighbour.width,
                    height: neighbour.height,
                    right: neighbour.right + gutter + extra + neighbour.width,
                    bottom: neighbour.top + neighbour.height
                });
                const getSlots = (extra) => K.latchSlots(pretend(extra), [neighbour]);
                const pickSlot = (extra, slot) => K.pickSlot(pretend(extra), getSlots(extra), slot);
                const acquired = pickSlot(5, null);
                const holds = pickSlot(25, acquired) !== null;
                const releases = pickSlot(80, acquired) === null;
                const noColdGrab = pickSlot(25, null) === null;
                return { acquired: acquired !== null, holds, releases, noColdGrab };
            }"""
        )
        assert result["acquired"], "Latch must be acquired at 5 extra pixels."
        assert result["holds"], "Latch must hold past the catch radius to prevent flickering."
        assert result["releases"], "Latch must release at 80 extra pixels."
        assert result["noColdGrab"], "Latch must not be cold grabbed at 25 extra pixels."


def test_orbit_w1_renders_fetched_todos(orbit_server):
    """Test that the w1b renders todos from the fetched payload."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.route("**/kage/today*", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({
                "events": [], "todos": [{"text": "cold review the pitch", "done": False,
                "date": None, "source": "brief"}, {"text": "5100 problem set", "done": True,
                "date": None, "source": "brief"}], "todos_synthetic": False, "brief": None
            })))
        page.goto(orbit_server)
        page.wait_for_timeout(6000)
        assert page.evaluate("() => window.__kage.loadstate()") == "ok", "Load state should be ok after fetching data"
        assert page.evaluate("() => window.__kage.todos().length") == 2, "Todo list should have 2 items"
        assert page.evaluate("() => document.querySelectorAll('.w1b .item').length") == 2, "Two todo items should be rendered"
        assert "cold review the pitch" in page.inner_text(".w1b .zone"), "Todo text should be present in the zone"
        assert page.evaluate("() => document.querySelectorAll('.w1b .item.done').length") == 1, "One todo item should be marked as done"
        assert page.inner_text("[data-kind=todo] .wt .n") == "1 OPEN", "The open count should be 1"
        browser.close()


def test_orbit_w1_parses_dates_in_local_time_not_utc(orbit_server):
    """Test that dates are parsed in local time, not UTC."""
    tomorrow = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.route("**/kage/today*", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({
                "events": [], "todos": [{"text": "due tomorrow", "done": False,
                "date": tomorrow, "source": "brief"}], "todos_synthetic": False, "brief": None
            })))
        page.goto(orbit_server)
        page.wait_for_timeout(6000)
        assert page.evaluate("() => window.__kage.bucket({date: " + json.dumps(tomorrow) + "})") == 1, "Tomorrow-dated task should be on strip day 1"
        assert page.evaluate("() => window.__kage.week()[1].counts.personal") == 1, "Tomorrow-dated task should be counted on strip day 1"
        assert page.evaluate("() => Object.keys(window.__kage.week()[0].counts).length") == 0, "Today's ring should be empty for tomorrow-dated task"
        assert "pending" in page.text_content(".w1b .zone"), "Todo with tomorrow date should show as pending"
        assert page.evaluate("() => document.querySelectorAll('.w1b .strip .cell').length") == 7, "There should be 7 cells in the strip"
        browser.close()


def test_orbit_w1_renders_untrusted_todo_text_inertly(orbit_server):
    """Test that untrusted todo text is rendered inertly, not as HTML."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.route("**/kage/today*", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({
                "events": [], "todos": [{"text": "<img src=x onerror=\"window.__xss=1\"> <b>bold</b>", "done": False,
                "date": None, "source": "brief"}], "todos_synthetic": False, "brief": None
            })))
        errors = []
        page.on("pageerror", lambda error: errors.append(error))
        page.goto(orbit_server)
        page.wait_for_timeout(6000)
        assert len(errors) == 0, "No page errors should be triggered by inert text"
        assert page.evaluate("() => window.__xss") is None, "XSS payload should not execute"
        assert page.evaluate("() => document.querySelectorAll('.w1b img, .w1b b').length") == 0, "Markup should be rendered as text, not as elements"
        assert "<img src=x" in page.inner_text(".w1b .item"), "Inert text should contain the original HTML as text"
        browser.close()


def test_orbit_w1_surfaces_an_overdue_task_on_today(orbit_server):
    """That a task dated before today surfaces on today rather than disappearing from the strip."""
    overdue = (dt.date.today() - dt.timedelta(days=3)).isoformat()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.route("**/kage/today*", lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps({"events": [], "todos": [{"text": "three days late", "done": False, "date": overdue, "source": "brief"}], "todos_synthetic": False, "brief": None})))
        page.goto(orbit_server)
        page.wait_for_timeout(6000)
        assert page.evaluate("() => window.__kage.bucket({date: " + json.dumps(overdue) + "})") == 0, "a task dated in the past is still owed today, so it must land on strip day 0 rather than falling outside the visible week and vanishing"
        assert page.evaluate("() => window.__kage.week()[0].counts.personal") == 1, "an overdue task must still be counted in today's ring"
        assert "today" in page.text_content(".w1b .zone"), "an overdue task belongs to the today zone, not the pending zone"
        assert "three days late" in page.text_content(".w1b .item")
        browser.close()


def test_orbit_layout_survives_a_narrow_window_round_trip(orbit_server):
    """That a layout saved on a wide window, opened on a narrow one, and opened wide again returns to exactly where it was."""
    WIDE = 1600
    NARROW = 700
    FAR = 1200
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': WIDE, 'height': 900})
        try:
            page.goto(orbit_server)
            page.evaluate("v => localStorage.setItem('kage.orbit.layout.v3', v)", json.dumps([{'kind': 'todo', 'x': FAR, 'y': 40, 'g': None}]))
            page.reload()
            page.wait_for_timeout(6000)
            assert page.evaluate("() => document.querySelector('#field [data-kind=todo]').offsetLeft") == FAR, "a pixel position must render at exactly that pixel on the window it was saved on."
            page.set_viewport_size({'width': NARROW, 'height': 600})
            page.reload()
            page.wait_for_timeout(6000)
            narrow_left = page.evaluate("() => document.querySelector('#field [data-kind=todo]').offsetLeft")
            assert narrow_left < FAR, "a widget saved beyond the right edge of a narrower window must be pulled back inside it."
            assert narrow_left >= 0, "it must not be pushed off the left edge instead."
            stored = json.loads(page.evaluate("() => localStorage.getItem('kage.orbit.layout.v3')"))
            assert stored[0]['x'] == FAR, "clamping is a render-time correction and must never rewrite what was stored, or the original position would be destroyed by the act of viewing it on a small screen."
            page.set_viewport_size({'width': WIDE, 'height': 900})
            page.reload()
            page.wait_for_timeout(6000)
            assert page.evaluate("() => document.querySelector('#field [data-kind=todo]').offsetLeft") == FAR, "the round trip must be lossless."
        finally:
            browser.close()


def test_orbit_survives_a_corrupt_saved_layout(orbit_server):
    """that a saved layout which parses as JSON but holds unusable entries falls back to the default instead of rendering nothing."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            errors = []
            page.on("pageerror", lambda error: errors.append(error))
            page.goto(orbit_server)
            page.evaluate("localStorage.setItem('kage.orbit.layout.v3', JSON.stringify([null, 7, 'oops', {kind: 'nonexistent', x: 10, y: 10, g: null}, {kind: 'todo', x: 'left', y: 10, g: null}]))")
            page.reload()
            page.wait_for_timeout(6000)
            assert not errors, "none of those entries may reach the renderer and throw there, which is what used to happen and left the whole field blank."
            assert page.evaluate("document.querySelectorAll('#field [data-kind=\"todo\"]').length") == 1, "every stored entry was unusable, so the default layout must be mounted rather than nothing at all."
            assert page.evaluate("window.__kage.layout().map(p => p.kind)") == ["todo", "quota", "franky", "quotapro", "quotauni", "status", "usage"], "the unusable entries must be dropped, not carried forward in memory."
        finally:
            browser.close()


def test_orbit_clamps_a_too_wide_widget_to_the_left_edge(orbit_server):
    """that when the window is narrower than the widget itself, the widget is pinned to the left margin rather than pushed off the left side."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={'width': 200, 'height': 600})
        try:
            page.goto(orbit_server)
            page.evaluate("v => localStorage.setItem('kage.orbit.layout.v3', v)", json.dumps([{'kind': 'todo', 'x': 64, 'y': 40, 'g': None}]))
            page.reload()
            page.wait_for_timeout(6000)
            left = page.evaluate("() => document.querySelector('#field [data-kind=todo]').offsetLeft")
            assert left == 8, "the widget is wider than the window, so pulling its right edge inside would drag its left edge off screen; the left edge wins, because that is where the widget's title and cluster handle are, and a handle that cannot be reached cannot be dragged back."
            assert left >= 0, "under the opposite ordering this value goes negative and the widget becomes unreachable."
        finally:
            browser.close()


def test_orbit_w4_handles_an_empty_and_a_failed_fetch(orbit_server):
    """Test handling of empty and failed fetches in the quota widget."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            errors = []
            page.on("pageerror", lambda error: errors.append(error))
            page.goto(orbit_server)
            page.wait_for_timeout(3000)
            assert page.inner_text("[data-kind=quota] .w4b") == "no cloud calls recorded yet", "empty fetch should show default message"
            assert page.inner_text("[data-kind=quota] .wt .n") == "0 CALLS", "empty fetch should show zero calls"
            page.route("**/kage/limits", lambda route: route.fulfill(status=500, body="boom"))
            page.reload()
            page.wait_for_timeout(3000)
            assert page.inner_text("[data-kind=quota] .w4b") == "quota unavailable", "failed fetch should show error message"
            assert not errors, "a failed fetch must be caught, not thrown"
        finally:
            browser.close()


def test_orbit_w4_renders_fetched_quota(orbit_server):
    """Test that orbit_w4 renders fetched quota data correctly."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            seen = {}
            def handle(route):
                seen["auth"] = route.request.headers.get("authorization")
                route.fulfill(status=200, content_type="application/json", body=json.dumps([
                    {"provider": "claude", "models": [{"m": "claude", "configured": False, "total": 4}, {"m": "opus", "configured": False, "total": 2}]},
                    {"provider": "mistral", "models": [{"m": "mistral", "configured": True, "total": 7}]},
                    {"provider": "<b>x</b>", "models": [{"m": "<b>x</b>", "configured": True, "total": -3}]},
                    {"provider": 5, "models": [{"m": "x", "configured": True, "total": 1}]}
                ]))
            page.route("**/kage/limits", handle)
            page.goto(orbit_server)
            page.wait_for_timeout(6000)
            assert seen["auth"] == "Bearer orbittoken123", "the fetch must send the bearer token, or the real server answers 401"
            rows = page.locator("[data-kind=quota] .w4b > .qrow")
            assert rows.count() == 3, "the entry whose provider is the number 5 must be dropped"
            assert [rows.nth(i).locator(".ql").inner_text() for i in range(3)] == ["claude", "mistral", "<b>x</b>"]
            assert page.locator("[data-kind=quota] .w4b b").count() == 0, "provider names are text, never markup"
            assert [rows.nth(i).locator(".qv").inner_text() for i in range(3)] == ["6", "7", "0"], "a negative total is clamped to 0"
            assert page.inner_text("[data-kind=quota] .wt .n") == "13 CALLS"
            def filled(row):
                return row.locator(".qlane i:not(.o)").count()
            assert filled(rows.nth(0)) == 9, "scale: the busiest provider, mistral with 7, fills 10 parts; claude's 6 is round(6/7*10) = 9"
            assert filled(rows.nth(1)) == 10, "scale: the busiest provider, mistral with 7, fills 10 parts; claude's 6 is round(6/7*10) = 9"
            assert filled(rows.nth(2)) == 0, "scale: the busiest provider, mistral with 7, fills 10 parts; claude's 6 is round(6/7*10) = 9"
            assert "gone" in rows.nth(0).locator("i.qm").get_attribute("class"), "claude's mark class should contain 'gone'"
            assert "use" in rows.nth(1).locator("i.qm").get_attribute("class"), "mistral's mark class should contain 'use'"
            claude = rows.nth(0)
            sub = page.locator("[data-kind=quota] .qsub").first
            assert claude.get_attribute("aria-expanded") == "false" and sub.is_hidden(), "claude's row should not be expanded and sub should be hidden"
            assert "exp" not in rows.nth(1).get_attribute("class"), "a single-model provider has no dropdown"
            before = page.evaluate("() => document.querySelector('[data-kind=quota]').getBoundingClientRect().left")
            claude.click()
            page.wait_for_timeout(500)
            after = page.evaluate("() => document.querySelector('[data-kind=quota]').getBoundingClientRect().left")
            assert claude.get_attribute("aria-expanded") == "true" and sub.is_visible() and after == before, "clicking a dropdown must not drag the widget"
            assert sub.locator(".qrow").nth(0).locator(".ql").inner_text() == "claude", "sub's first row's name should be 'claude'"
            assert sub.locator(".qrow").nth(1).locator(".ql").inner_text() == "opus", "sub's second row's name should be 'opus'"
            assert filled(sub.locator(".qrow").nth(1)) == 3, "opus's filled count should be 3"
            page.evaluate("() => window.__kage.render()")
            page.wait_for_timeout(300)
            claude2 = page.locator("[data-kind=quota] .w4b > .qrow").nth(0)
            assert claude2.get_attribute("aria-expanded") == "true" and page.locator("[data-kind=quota] .qsub").first.is_visible(), "an open dropdown survives a full re-render"
            row = page.locator("[data-kind=quota] .w4b > .qrow").nth(0)
            box = row.bounding_box()
            x = box["x"] + box["width"] / 2
            y = box["y"] + box["height"] / 2
            start = page.evaluate("() => { const r = document.querySelector('[data-kind=quota]').getBoundingClientRect(); return [r.left, r.top]; }")
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x + 30, y + 20, steps=5)
            page.mouse.up()
            page.wait_for_timeout(1500)
            end = page.evaluate("() => { const r = document.querySelector('[data-kind=quota]').getBoundingClientRect(); return [r.left, r.top]; }")
            assert end == start, "pressing a dropdown row and moving must not drag the widget"
        finally:
            browser.close()


def test_orbit_clock_is_live_and_quota_header_is_honest(orbit_server):
    """Test that the orbit clock is live and quota header is honest."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            errors = []
            page.on("pageerror", lambda error: errors.append(error))
            from datetime import datetime
            page.clock.set_fixed_time(datetime(2026, 3, 9, 0, 5))
            page.route("**/kage/limits", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps([{"provider": "mistral", "models": [{"m": "mistral", "configured": True, "total": 7}]}])))
            page.goto(orbit_server)
            page.wait_for_timeout(6000)
            assert page.text_content("#anchor .t") == "12:05", "midnight shows as 12 on a 12-hour clock, minutes two digits"
            assert page.text_content("#anchor .d") == "mon 9 mar", "the date is today's, not the placeholder"
            assert "key set" in page.inner_text(".w[data-kind=quota] .qkey") and "in use" not in page.inner_text(".w[data-kind=quota] .qkey"), "a configured key is not proof a provider works"
            page.hover(".w[data-kind=quota] .wt")
            page.wait_for_timeout(400)
            badge = page.evaluate("() => document.querySelector('.w[data-kind=quota] .wt .n').getBoundingClientRect().right")
            close = page.evaluate("() => document.querySelector('.w[data-kind=quota] .x').getBoundingClientRect().left")
            assert badge <= close, f"the badge ends at {badge}px but the close button starts at {close}px"
            assert not errors, "no page errors"
        finally:
            browser.close()


def _drag(page, kind, dx, dy):
    """Simulate dragging a widget of the given kind by dx, dy."""
    box = page.locator(f".w[data-kind={kind}] .wt").bounding_box()
    x = box["x"] + 20; y = box["y"] + box["height"] / 2
    page.mouse.move(x, y); page.mouse.down(); page.mouse.move(x + dx, y + dy, steps=12); page.mouse.up()
    page.wait_for_timeout(400)


def test_orbit_w4_latches_onto_w1_and_pulls_back_out(orbit_server):
    """Test that quota latches onto todo and pulls back out."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(reduced_motion="reduce")
        try:
            page.goto(orbit_server); page.wait_for_timeout(6000)
            def groups(): return {e["kind"]: e["g"] for e in page.evaluate("() => window.__kage.layout()") if e["kind"] in {"todo", "quota"}}
            def box(kind): return page.evaluate(f"() => {{ const r = document.querySelector('.w[data-kind={kind}]'); return {{left: r.offsetLeft, top: r.offsetTop, right: r.offsetLeft + r.offsetWidth}}; }}")
            assert groups() == {"todo": None, "quota": None}, "the default layout starts with no cluster"
            _drag(page, "quota", 300, 250)
            assert groups() == {"todo": None, "quota": None}, "a widget dropped in open space stays alone"
            todo = box("todo"); quota = box("quota")
            _drag(page, "quota", todo["right"] + 12 + 4 - quota["left"], todo["top"] + 3 - quota["top"])
            g = groups()
            assert g["todo"] is not None and g["todo"] == g["quota"], "dropped within the catch radius of todo's right slot, quota must join todo's cluster"
            todo = box("todo"); quota = box("quota")
            assert quota["left"] - todo["right"] == 12 and quota["top"] == todo["top"], f"a latched widget sits exactly one gutter away, got gap {quota['left'] - todo['right']} and tops {quota['top']}/{todo['top']}"
            _drag(page, "quota", 300, 250)
            assert groups() == {"todo": None, "quota": None}, "quota is not the handle, so dragging it pulls it out alone, and the cluster of one it leaves behind must be dissolved"
        finally:
            browser.close()


def test_orbit_cluster_drags_as_one_rigid_body(orbit_server):
    """Test that a cluster of widgets drags as one rigid body."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(reduced_motion="reduce")
        try:
            page.goto(orbit_server)
            page.evaluate("v => localStorage.setItem('kage.orbit.layout.v3', v)", json.dumps([{"kind": "todo", "x": 64, "y": 60, "g": 1}, {"kind": "quota", "x": 310, "y": 60, "g": 1}]))
            page.reload()
            page.wait_for_timeout(6000)
            def box(kind): return page.evaluate(f"() => {{ const r = document.querySelector('.w[data-kind={kind}]').getBoundingClientRect(); return {{left: r.left, top: r.top, right: r.right}}; }}")
            start = box("todo")
            handle = page.locator(".w[data-kind=todo] .wt").bounding_box()
            x = handle["x"] + 20
            y = handle["y"] + handle["height"] / 2
            page.mouse.move(x, y)
            page.mouse.down()
            for k in range(1, 7):
                page.mouse.move(x + 40 * k, y + 25 * k, steps=3)
                todo = box("todo")
                quota = box("quota")
                assert abs(quota["left"] - todo["right"] - 12) < 0.5 and abs(quota["top"] - todo["top"]) < 0.5, f"mid-drag step {k}: the cluster must not stretch or shear, got gap {quota['left'] - todo['right']}"
            page.mouse.up()
            page.wait_for_timeout(400)
            todo = box("todo")
            quota = box("quota")
            assert todo["left"] - start["left"] > 200, "dragging the handle must actually move it"
            assert abs(quota["left"] - todo["right"] - 12) < 0.5 and abs(quota["top"] - todo["top"]) < 0.5, "the cluster lands as one body"
            gs = [e["g"] for e in page.evaluate("() => window.__kage.layout()")]
            assert gs[0] is not None and gs[0] == gs[1], "moving the cluster by its handle keeps it a cluster"
        finally:
            browser.close()


def test_orbit_cluster_is_clamped_as_one_rigid_body(orbit_server):
    """Test that a cluster of widgets is clamped as one rigid body."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 900})
        try:
            page.goto(orbit_server)
            page.evaluate("v => localStorage.setItem('kage.orbit.layout.v3', v)", json.dumps([{"kind": "todo", "x": 1000, "y": 60, "g": 1}, {"kind": "quota", "x": 1246, "y": 60, "g": 1}]))
            page.reload()
            page.wait_for_timeout(6000)
            def box(kind): return page.evaluate(f"() => {{ const r = document.querySelector('.w[data-kind={kind}]').getBoundingClientRect(); return {{left: r.left, top: r.top, right: r.right}}; }}")
            assert box("todo")["left"] == 1000 and box("quota")["left"] == 1246, "on the wide window the cluster renders where it was saved"
            page.set_viewport_size({"width": 1000, "height": 900})
            page.reload()
            page.wait_for_timeout(6000)
            todo = box("todo")
            quota = box("quota")
            assert quota["right"] <= 1000 - 8, "the cluster is pulled back inside the narrower window"
            assert abs(quota["left"] - todo["right"] - 12) < 0.5 and abs(quota["top"] - todo["top"]) < 0.5, f"clamped one member at a time, the cluster tears apart; got gap {quota['left'] - todo['right']}"
        finally:
            browser.close()


def test_orbit_clock_sits_behind_the_widgets(orbit_server):
    """Verify the clock sits behind the widgets with correct z-index."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 541, "height": 516})
        try:
            page.goto(orbit_server)
            page.wait_for_timeout(6000)
            z = page.evaluate("() => [getComputedStyle(document.getElementById('anchor')).zIndex, getComputedStyle(document.getElementById('field')).zIndex].map(Number)")
            assert z[0] < z[1], f"the clock is the ground the widgets sit on, so it must stack below them; got clock {z[0]}, widgets {z[1]}"
        finally:
            browser.close()


FRANKY_DATA = {"needs_you": 1, "model_on": "j2", "jobs": [{"job": "j1", "title": "LIMITS", "state": "your pick", "round": 1, "gallery": None, "headroom": None, "variants": [{"round": 1, "variant": 1, "brief": "a list", "kept": True, "tries": [{"try": 1, "outcome": "sealed_fail", "defect": "loading first", "steps": [{"proc": "model", "ok": True}, {"proc": "safety", "ok": True}, {"proc": "sealed_test", "ok": False}]}, {"try": 2, "outcome": "pass", "defect": None, "steps": [{"proc": "model", "ok": True}, {"proc": "safety", "ok": True}, {"proc": "sealed_test", "ok": True}]}]}, {"round": 1, "variant": 2, "brief": "a ring", "kept": False, "tries": [{"try": 1, "outcome": "shape_fail", "defect": "no script", "steps": [{"proc": "model", "ok": True}]}]}]}, {"job": "j2", "title": "<img src=x onerror=\"window.__pwned=1\">", "state": "writing", "round": 1, "gallery": None, "headroom": {"free_ram_gib": 3.5, "models_loaded": ["qwen3:14b"], "waiting_on": None}, "variants": [{"round": 1, "variant": 1, "brief": "a dial", "kept": False, "tries": [{"try": 1, "outcome": None, "defect": None, "steps": []}]}]}]}


def test_orbit_w5_lists_jobs_from_the_ledger(orbit_server):
    """Test job listing with FRANKY_DATA."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            handler = lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(FRANKY_DATA))
            page.route("**/kage/franky*", handler)
            page.goto(orbit_server)
            page.wait_for_timeout(6000)
            assert page.locator(".w[data-kind=franky] .wt .n").inner_text() == "1 FOR YOU"
            assert len(page.locator(".w[data-kind=franky] .f5t tbody tr").all()) == 2
            row1 = page.locator(".w[data-kind=franky] .f5t tbody tr").first
            assert [x.text_content().strip() for x in row1.locator("td").all()] == ["◐", "", "LIMITS", "1/5", "1/2", "bad page", "your pick"]
            loc = row1.locator(".f5s i")
            assert [x.get_attribute("class") for x in loc.all()] == ["ok", None, None]
            row2 = page.locator(".w[data-kind=franky] .f5t tbody tr").nth(1)
            assert row2.locator("td").nth(5).inner_text().strip() == "writing"
            assert row2.locator("td").nth(6).text_content().strip() == "writing"
            loc = row2.locator(".f5s i")
            assert [x.get_attribute("class") for x in loc.all()] == ["run", None, None]
            assert page.locator(".w[data-kind=franky] .f5m").inner_text().find("model →") != -1
        finally:
            browser.close()


def test_orbit_w5_renders_ledger_text_inertly(orbit_server):
    """Test inert rendering of ledger text."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            handler = lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(FRANKY_DATA))
            page.route("**/kage/franky*", handler)
            page.goto(orbit_server)
            page.wait_for_timeout(6000)
            assert page.locator(".w[data-kind=franky] img").count() == 0
            assert page.evaluate("() => window.__pwned") is None
            assert page.locator(".w[data-kind=franky] .f5t tbody tr").nth(1).locator("td").nth(2).inner_text().strip() == "<img src=x onerror=\"window.__pwned=1\">"
        finally:
            browser.close()


def test_orbit_w5_opens_a_job_page_and_goes_back(orbit_server):
    """Test opening a job page and going back."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            handler = lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(FRANKY_DATA))
            page.route("**/kage/franky*", handler)
            page.goto(orbit_server)
            page.wait_for_timeout(6000)
            page.locator(".w[data-kind=franky] .f5t tbody tr").first.click()
            page.wait_for_timeout(300)
            assert page.locator(".w[data-kind=franky] .f5back").is_visible()
            assert page.locator(".w[data-kind=franky] .f5h").inner_text().find("look and pick: kage franky show j1") != -1
            assert page.locator(".w[data-kind=franky] .f5h").inner_text().find("LIMITS · round 1") != -1
            loc = page.locator(".f5z span")
            assert [x.get_attribute("class") for x in loc.all()] == ["ok", None, None, None]
            assert len(page.locator(".f5t tbody tr").all()) == 2
            page.locator(".w[data-kind=franky] .f5back").click()
            page.wait_for_timeout(300)
            assert len(page.locator(".w[data-kind=franky] .f5t tbody tr").all()) == 2
            assert page.locator(".w[data-kind=franky] .f5back").count() == 0
        finally:
            browser.close()


def test_orbit_w5_shows_a_failed_fetch(orbit_server):
    """Test that a failed fetch shows the correct error message and job count."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            page.route("**/kage/franky*", lambda route: route.fulfill(status=500, content_type="application/json", body='{"error": "boom"}'))
            page.goto(orbit_server)
            page.wait_for_timeout(6000)
            assert page.text_content('.w[data-kind=franky] .f5m') == "franky unavailable"
            assert page.text_content('.w[data-kind=franky] .wt .n') == "0 JOBS"
        finally:
            browser.close()


def test_orbit_w5_polls_for_new_state(orbit_server):
    """Test that the widget polls for new state and updates the job count accordingly."""
    state = [FRANKY_DATA]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            page.route("**/kage/franky*", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(state[0])))
            page.goto(orbit_server)
            page.wait_for_timeout(6000)
            assert page.text_content('.w[data-kind=franky] .wt .n') == "1 FOR YOU"
            state[0] = {"needs_you": 0, "model_on": None, "jobs": []}
            page.wait_for_timeout(6000)
            assert page.text_content('.w[data-kind=franky] .wt .n') == "0 JOBS"
            assert page.text_content('.w[data-kind=franky] .f5m') == "no jobs yet"
        finally:
            browser.close()


def test_orbit_w5_says_what_you_can_do_for_every_state(orbit_server):
    """Test that each job's state displays the correct 'you can' text."""
    CASES = [
        ("your go", "start it: kage franky go j0"),
        ("your pick", "look and pick: kage franky show j1"),
        ("blocked", "fix the problem, then kage franky run"),
        ("gave up", "add a brief: kage franky brief j3"),
        ("stuck", "check Ollama, then kage franky run"),
        ("live", "nothing"),
        ("writing", "nothing, Franky is on it")
    ]
    data = {"needs_you": 0, "model_on": None, "jobs": []}
    for i, (state, _) in enumerate(CASES):
        data["jobs"].append({
            "job": "j" + str(i),
            "title": "T" + str(i),
            "state": state,
            "round": 1,
            "gallery": None,
            "headroom": None,
            "variants": []
        })
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            page.route("**/kage/franky*", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(data)))
            page.goto(orbit_server)
            page.wait_for_timeout(6000)
            for i, (state, expected) in enumerate(CASES):
                page.locator(".w[data-kind=franky] .f5t tbody tr").nth(i).click()
                page.wait_for_timeout(200)
                text = page.locator(".w[data-kind=franky] .f5h .v").last.text_content()
                assert text == expected, f"Expected '{expected}' for state '{state}'"
                page.locator(".w[data-kind=franky] .f5back").click()
                page.wait_for_timeout(200)
        finally:
            browser.close()


def test_orbit_w5_says_waiting_only_while_next_up(orbit_server):
    """Test that waiting status is correctly displayed for jobs."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            hr = {"free_ram_gib": 3.5, "models_loaded": ["qwen3:14b"], "waiting_on": "you're using the model"}
            data = {"needs_you": 1, "model_on": None, "jobs": [
                {"job": "j0", "title": "DONE WAITING", "state": "your pick", "round": 1, "gallery": None, "headroom": hr, "variants": []},
                {"job": "j1", "title": "STILL WAITING", "state": "next up", "round": 1, "gallery": None, "headroom": hr, "variants": []}]}
            page.route("**/kage/franky*", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(data)))
            page.goto(orbit_server)
            page.wait_for_timeout(6000)
            page.locator(".w[data-kind=franky] .f5t tbody tr").nth(0).click()
            page.wait_for_timeout(200)
            assert "waiting on" not in page.locator(".w[data-kind=franky] .f5hr").first.text_content()
            assert "free 3.5 GiB" in page.locator(".w[data-kind=franky] .f5hr").first.text_content()
            page.locator(".w[data-kind=franky] .f5back").click()
            page.wait_for_timeout(200)
            page.locator(".w[data-kind=franky] .f5t tbody tr").nth(1).click()
            page.wait_for_timeout(200)
            assert "waiting on you're using the model" in page.locator(".w[data-kind=franky] .f5hr").first.text_content()
        finally:
            browser.close()

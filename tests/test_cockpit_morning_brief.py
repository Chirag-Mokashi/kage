"""Real-browser check of the cockpit morning brief in the Today panel."""
import threading
import time
from http.server import ThreadingHTTPServer

import pytest

pytest.importorskip("playwright")

from playwright.sync_api import sync_playwright  # noqa: E402

from kage import observe, serve, webapi  # noqa: E402

BRIEF = "### Morning brief\nAll checks green.\n<img src=x onerror=\"window.__pwned=1\">\n- [ ] Tap away-on\n- [x] Dock the phone\n- [ ] 2026-09-30 Submit the 5100 problem set\n"


@pytest.fixture
def cockpit_server(webapi_home, monkeypatch):
    monkeypatch.setattr(observe.Path, "home", staticmethod(lambda: webapi_home["home"]))

    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        return "No events today or tomorrow."
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)

    morning = webapi_home["home"] / "state" / "morning"
    morning.mkdir(parents=True)
    (morning / "personal.md").write_text(BRIEF)

    serve._Handler.cfg = {}
    serve._Handler.token = "testtoken123"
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


def test_morning_brief_renders_todos_readonly_and_inert(cockpit_server):
    base_url = cockpit_server
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            page.goto(base_url)
            page.wait_for_selector("#morning-brief:not([hidden])", timeout=10000)
            brief_text = page.inner_text("#morning-brief")
            assert "Morning brief" in brief_text
            assert "All checks green." in brief_text
            assert page.locator("#morning-brief img").count() == 0
            assert page.evaluate("window.__pwned") is None
            boxes = page.locator("#todo-list .todo input")
            assert boxes.count() == 3
            assert boxes.nth(0).is_checked() is False
            assert boxes.nth(0).is_disabled() is True
            assert boxes.nth(1).is_checked() is True
            assert boxes.nth(1).is_disabled() is True
            assert page.inner_text("#todo-list .todo:nth-of-type(1) .tx") == "Tap away-on"
        finally:
            browser.close()


def test_morning_brief_hidden_after_switching_to_identity_without_brief(cockpit_server):
    base_url = cockpit_server
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            page.goto(base_url)
            page.wait_for_selector("#morning-brief:not([hidden])", timeout=10000)
            page.click("#context")
            page.click('#idmenu .mopt[data-id="school"]')
            page.wait_for_selector("#morning-brief[hidden]", state="attached", timeout=10000)
            page.locator("#todo-list", has_text="not wired yet").wait_for(timeout=10000)
            assert page.locator("#morning-brief").inner_html() == ""
        finally:
            browser.close()


def test_late_brief_for_previous_identity_is_not_rendered(cockpit_server):
    base_url = cockpit_server
    pending = {}
    def hold_personal(route):
        pending["route"] = route
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            page.route("**/kage/today?identity=personal*", hold_personal)
            page.goto(base_url)
            for _ in range(200):
                if "route" in pending:
                    break
                page.wait_for_timeout(50)
            assert "route" in pending
            page.click("#context")
            page.click('#idmenu .mopt[data-id="school"]')
            page.locator("#todo-list", has_text="not wired yet").wait_for(timeout=10000)
            pending["route"].fulfill(status=200, headers={"Content-Type": "application/json"}, body='{"events": [], "todos": [{"text": "PERSONAL-LEAK", "done": false, "source": "brief"}], "todos_synthetic": false, "brief": "### PERSONAL-ONLY-BRIEF"}')
            page.wait_for_timeout(1500)
            assert page.locator("#morning-brief").get_attribute("hidden") is not None
            assert "PERSONAL-ONLY-BRIEF" not in page.inner_text("body")
            assert "PERSONAL-LEAK" not in page.inner_text("#todo-list")
        finally:
            browser.close()


def test_previous_brief_cleared_immediately_on_identity_switch(cockpit_server):
    base_url = cockpit_server
    held = {}

    def hold_school(route):
        held["route"] = route

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            page.goto(base_url)
            page.wait_for_selector("#morning-brief:not([hidden])", timeout=10000)
            assert "Morning brief" in page.inner_text("#morning-brief")
            page.route("**/kage/today?identity=school*", hold_school)
            page.click("#context")
            page.click('#idmenu .mopt[data-id="school"]')
            for _ in range(200):
                if "route" in held:
                    break
                page.wait_for_timeout(50)
            assert "route" in held
            assert page.locator("#morning-brief").get_attribute("hidden") is not None
            assert page.locator("#morning-brief").inner_html() == ""
            held["route"].abort()
        finally:
            browser.close()


def test_morning_brief_keeps_a_dated_todos_date_visible(cockpit_server):
    """That a task carrying a date prefix still shows that date once the backend splits it out of the wording."""
    base_url = cockpit_server
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            page.goto(base_url)
            page.wait_for_selector('#morning-brief:not([hidden])', timeout=10000)
            rows = page.inner_text('#todo-list')
            assert "Submit the 5100 problem set" in rows, "the wording itself must survive the split."
            assert "2026-09-30" in rows, "the backend moved the date out of the wording into its own field, so a surface that renders only the wording would silently drop it, and this cockpit is the one in daily use."
            assert "2026-09-30 Submit the 5100 problem set" in rows, "the date must read as part of its own task line rather than appearing somewhere unrelated on the panel."
        finally:
            browser.close()

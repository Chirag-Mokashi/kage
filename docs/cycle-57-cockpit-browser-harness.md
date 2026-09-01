# Cycle 57 — The cockpit browser harness: one Playwright test that proves B4 is real

*Status: **SHIPPED, v5.** Carved out of [Cycle 52](cycle-52-cockpit-thinking-ui.md)'s closing open question, which asked whether manual-only verification was acceptable and answered itself: "**A single Playwright script covering 'switch identity mid-generation' would retire the only quiet risk in the cycle** — and is worth costing before deciding." Chirag decided 2026-08-10: build it, before Cycle 52. Executed same day via the 7-step gate (local transcribed the code, byte-verified against cloud's plan; cloud planned, reviewed, and ran). Final (as of this cycle's own execution): `tests/test_cockpit_identity_switch.py` exists, correctly `XFAIL`s against current HEAD (confirmed genuine via `--runxfail`, not a setup artifact), full suite `1420 passed, 1 xfailed`, zero regressions, `ruff` clean.

**Update (2026-08-11, Cycle 52 shipped):** the `xfail` marker has since been removed — Cycle 52 fixed B4 in the same change, per this doc's own hand-off note below, and this test now genuinely **passes**. Full suite: `1421 passed, 0 xfailed`. See `docs/cycle-52-cockpit-thinking-ui.md`.*

*v2 (2026-08-10) applies this pitch's first cold review — one independent subagent pass, re-deriving every claim against live HEAD rather than trusting v1's own citations. Core design (D2–D5: the bug mechanism, the interception approach, the positive control, the sentinel assertion's false-positive/negative safety) held up completely under independent re-verification. Two real findings, both fixed: **D6.5 was entirely missing from v1** — a full page load fires ~15–20 unmocked `/kage/*` calls that read the real `~/.kage` unless `cockpit_server` composes the existing `webapi_home` fixture, the same test-isolation bug class Cycles 42/48 already paid down once; and **the Chromium-already-present claim in D1 was wrong** — verified live that pip `playwright` and the npm `@playwright/mcp` cache track independent browser revisions, so a fresh download is needed locally too, not just in CI. Also pinned the turn-1-vs-turn-2 disambiguation mechanism explicitly (a call counter), corrected two off-by-a-few-lines citations, and noted an `xfail`/fixture-setup-error nuance. CI-vs-marker decision locked with Chirag: run in CI.*

*v3 (2026-08-10) applies a second, independent cold review — this one explicitly re-scrutinizing v2's own fixes rather than trusting them, per this cycle's security-critical framing (it touches the identity wall). Confirmed sound on independent re-derivation: the bug mechanism, D2's CSP-non-interference claim, the cockpit's inline-token-script-under-CSP safety (a new check, previously unexamined), the sync-API call conventions, and the canned-response crash-safety against `receiptHtml`'s `prov || {}` guard. Two real findings, both fixed, both concrete gaps that survived v2's own repairs: **D6.5 was still incomplete** — `observe.read_observe_log()` hardcodes `Path.home()` at `src/kage/observe.py:247`, bypassing `webapi_home` entirely, and both `/kage/monitor/activity` and `/kage/monitor/observations` (in the pitch's own enumerated endpoint list) fire unconditionally on page load through this exact seam; and **the route-handler delay mechanism, added in v2 to disambiguate turn 1/2, was left as a bare unpinned placeholder** — pinned in v3 as an explicit `threading.Event` handshake. **That v3 fix turned out to be wrong** (see v4). Also fixed in v3: Playwright lower-cases header names (`x-kage-identity`, not `X-Kage-Identity`); noted `xfail` is a first-use pattern in this repo; confirmed `_Handler` class-attribute sharing is pre-existing and safe.*

*v4 (2026-08-10) applies a third, independent cold review — this one explicitly instructed to RUN code rather than reason from docs, precisely because rounds one and two had each found the previous round's fix was itself incomplete. That discipline paid off decisively: **v3's `threading.Event` handshake was empirically tested against a real local server and real Chromium and is wrong** — `threading.get_ident()` inside the route handler matched the main thread's exactly (no background thread exists), so blocking on `switched.wait()` blocks `page.click()` itself, and by the time the timeout releases it, the identity switch hasn't happened yet — circular, and it would have shipped a test that doesn't test what it claims to. Replaced with the pattern proven correct by direct execution: store the `Route` object and fulfill it later from the main thread, no blocking, no `threading` import at all — simpler than the design it replaces, not merely safer. Three more fixes from the same pass: **D6.5's `observe.py` patch now cites the exact pattern already tested and passing in this repo** (`tests/test_observe.py:50`, `monkeypatch.setattr(observe.Path, "home", staticmethod(lambda: home))`) rather than a vaguer, unproven module-swap — confirmed by running that existing test — and this correct version has a free side effect of also isolating `get_status()`'s real `launchctl` call; **the actual CI YAML diff and `pyproject.toml` pin are now written out** rather than only described (step ordering, cache key, floor-pin matching this repo's existing dev-dependency convention); and **the DoD checklist gained an explicit line for D6.5's isolation fix**, which had been called "required, not optional" twice in prose but was checkable-off without ever being verified. Chromium's revision mismatch (v3's D1 finding) was independently reconfirmed by a fresh install in this pass. Everything else — the bug mechanism, all selectors, CSP interactions, canned-response safety, xfail precedent, class-attribute sharing — held across all three rounds with no further changes.*

*v5 (2026-08-10) is what execution itself found — the most significant discovery in this cycle's history, and one no cold review could have caught, since all three reviewed the test's design in isolation and none ran it alongside the full suite. Doing so during execution broke **70 unrelated tests** (`test_stream.py`, `test_warm_producers.py`, `test_webapi.py` — every file calling `asyncio.run()` directly). Root cause, confirmed by direct instrumentation: `pytest-playwright`'s `playwright`/`browser` fixtures are session-scoped and install an asyncio event loop on the main thread via Playwright's greenlet-based sync API, left `running=True` for the rest of the pytest session the moment any test first requests them — proven with a two-line minimal reproduction, and shown to leak even *before* a requesting test's body runs and *after* an unrelated test that never touches Playwright at all. Fix, also confirmed by direct instrumentation: drop `pytest-playwright` entirely and manage `sync_playwright()` manually, scoped to the single test function (D1) — `running_loop` is `None` at every checkpoint, and the suite runs clean. This is a net simplification, not a tradeoff: four transitive dependencies removed (`pytest-playwright`, `pytest-base-url`, `python-slugify`, `text-unidecode`), only bare `playwright>=1.62` remains. One further, self-inflicted risk found and closed in the same pass: moving browser launch from fixture setup into the test's call phase meant a missing Chromium binary would now raise *during* the call phase, where bare `xfail(strict=True)` (no `raises=` filter) would have swallowed it as "the expected failure" — the same false-positive class this whole cycle exists to prevent. Closed with `raises=AssertionError`, confirmed both directions live: the real bug still reports `XFAIL`; a deliberately broken selector (a non-`AssertionError` exception) correctly reports `FAILED`, not swallowed. Final state: full suite green at `1420 passed, 1 xfailed`, confirmed genuine via `--runxfail` (not a setup artifact — this exact false-positive was caught and corrected once already during this same execution pass, on a dry run before the real file existed). Logged to `kage-corrections`: a new test's cold review must include a run against the *full* suite, not only in isolation — a lesson for every future Playwright-adjacent cycle in this repo.*

*Date: 2026-08-10*
*Cycle number: **57**, assigned at draft time (highest existing is 56). **Naming collision warning:** `docs/awareness-brainstorm-2026-08-10.md` uses the phrase "the Cycle 57 confabulation bug" — that is a **bug nickname**, coined because kage confabulated a plan for a then-nonexistent Cycle 57. It is **not** a cycle assignment and that bug remains unfixed and unnumbered. Recommend renaming it in the brainstorm doc to "the nonexistent-cycle confabulation bug" to retire the ambiguity.*
*Discipline: 7-step dev-workflow gate. Local (Qwen3) writes the test; cloud planned this and reviews.*

---

## Why this exists

Cycle 52 rewrites `send()` and `replaceThinking()` in `cockpit.html`. Its own cold review identified exactly one **quiet** failure mode in the cycle — B4, the identity-wall crossing — and noted that every other hazard in Cycle 52 fails **loudly** (no text appears). Quiet failures are the ones that need automated coverage; loud ones do not.

There is currently **no way to test any cockpit JavaScript.** `cockpit.html` is a single 2,724-line file whose logic lives inside IIFEs. Nothing in it is reachable from a unit test, and no JS test infrastructure exists in this repo at all — verified: no `package.json`, no `node_modules`, no Playwright in `pyproject.toml`.

So this cycle is not really "a test for one bug." **It is the first rung of cockpit test infrastructure**, justified by one bug that genuinely needs it. That framing matters for scope (below).

---

## The bug, verified live against HEAD today (2026-08-10)

Not recalled from the Cycle 52 doc — re-derived from the current file.

```js
// cockpit.html:2462
window.__resetChatContext = function () {
  thread.innerHTML = ''; chatId = 'cockpit-…'; history = [];   // ← REASSIGNS
};

// cockpit.html:2526  send()
var resp = await fetch('/v1/chat/completions', { … });          // ← suspends here
…
history.push({ role: 'user', content: text });                  // ← resolves `history` NOW
history.push({ role: 'assistant', content: answerText });
replaceThinking(thinking, answerText, prov, providerLabel, latency);
```

`history` is a `var` in the IIFE scope and `__resetChatContext` **reassigns** it rather than mutating it. An in-flight `send()` closure therefore resolves the *current* binding at push time — identity B's fresh array. Identity A's question and answer land in identity B's `history`, and are resent as `messages` on B's next turn, **under B's identity, through the gate, to whatever destination B routes to.**

The identity switch is synchronous and unconditional (`cockpit.html:1311`):

```js
idmenu.querySelectorAll('.mopt').forEach(function (b) {
  b.addEventListener('click', function () {
    var prev = curId; curId = b.getAttribute('data-id'); window.curId = curId;
    if (prev !== curId && window.__resetChatContext) window.__resetChatContext();
    …
  });
});
```

**This bug exists today**, on the buffered path — the `await fetch` window is real right now. Cycle 52 does not introduce it; it makes it worse (a detached node keeps receiving tokens, and there is no `AbortController` anywhere in `send()`).

---

## Design decisions

### D1 — Python Playwright (bare `playwright`), not Node, not `pytest-playwright`

The repo is Python/pytest/uv with `testpaths = ["tests"]` (Cycle 56). Node would mean introducing `package.json`, `node_modules`, a second test runner, and a second CI invocation — an entire parallel toolchain for one test file. Python Playwright reuses pytest collection, existing fixtures, and `uv run pytest`.

**Correction (cold review, 2026-08-10): Chromium is *not* already usable here.** `~/Library/Caches/ms-playwright/chromium-1228` exists, installed by the browser arm's Node `@playwright/mcp` — but npm and pip Playwright track browser revisions independently, and a scratch-venv install of the current PyPI `playwright` (1.62.0) resolves to `chromium-1234`, which is **not** in that cache. A fresh `playwright install chromium` download is needed **locally, not just in CI** — corrected in the cost table below.

**Second correction, found during execution (v5), the most significant finding of this whole cycle — dependency is bare `playwright`, NOT the `pytest-playwright` plugin.** All three cold reviews checked this pitch's design in isolation; none ran the new test alongside the *rest of the suite*. Doing so during execution surfaced a real, reproducible, order-dependent suite-wide failure:

`pytest-playwright`'s `playwright` and `browser` fixtures are **session-scoped** and use Playwright's greenlet-based sync API, which installs an asyncio event loop on the **main thread** and leaves it `running=True` for the **entire pytest session** once first requested — confirmed empirically with a minimal two-line reproduction (a test using the `page` fixture, followed by any unrelated test calling `asyncio.run()` directly, in the same session). This broke **70 unrelated tests** (`test_stream.py`, `test_warm_producers.py`, `test_webapi.py` — all files that call `asyncio.run()` directly) the first time this test ran alongside the full suite. Instrumented directly: the loop was already `running=True` *before* the test body even touched `page`, and still `running=True` before the *next* test, which never requested any Playwright fixture at all — pure fixture-setup-time leakage, not a defect in this test's own design.

Attempting to fix this by overriding `playwright`/`browser` to function scope failed with `ScopeMismatch` — pytest-playwright's own internal fixture `browser_context_args` is *also* session-scoped and depends on the session-scoped `playwright`, so partial rescoping breaks the plugin's own fixture graph. Fully rescoping would mean reimplementing most of the plugin, which is disproportionate for a one-test cycle.

**The actual fix, confirmed empirically:** don't use the plugin's fixtures at all. Manage `sync_playwright()` manually, scoped to this single test function:

```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    try:
        ...  # the whole test body
    finally:
        browser.close()
```

Instrumented the same way: `running_loop` is `None` before, during, and after this block, and the *next* test's `asyncio.run()` succeeds cleanly. `pytest-playwright` is dropped entirely — `pyproject.toml` depends on bare `playwright>=1.62` only, removing four transitive packages (`pytest-playwright`, `pytest-base-url`, `python-slugify`, `text-unidecode`) that provided nothing this test uses. A smaller footprint *and* the fix, not a tradeoff between them.

**Lesson for future Playwright-adjacent cycles in this repo, logged to `kage-corrections`:** a new test's cold review must include running it *alongside the full suite*, not only in isolation — three design-level cold reviews caught real, serious issues (the threading.Event deadlock, the `observe.py` isolation gap) but none of them, by design, could have caught this, because it only manifests as a cross-test interaction.

### D2 — Intercept the chat POST with `page.route()`; never involve a model

The entire test depends on switching identity **while a request is in flight**. With a real model, that window is nondeterministic (Ollama has taken 24s in probing today). With `page.route()` the test controls the timing exactly: hold the response open, switch identity, then fulfill.

Consequences, all good: no Ollama dependency, deterministic, fast, and **CI-able on Linux**. The bug is pure client-side JS — the server is irrelevant to it. `page.route()` intercepts below the page's view, so the cockpit's CSP (`connect-src 'self'`) is unaffected.

**Disambiguating turn 1 from turn 2 (added, first cold review):** the route handler intercepts every `POST **/v1/chat/completions`, so it must explicitly distinguish which call it's on. Use a closure-scoped counter, not an implicit assumption.

**The delay mechanism went through two wrong designs before landing on the right one — third cold review, load-bearing, confirmed by actually running it.**

*First attempt (v2):* left as a bare `...` placeholder with no primitive named.

*Second attempt (v3):* a `threading.Event` handshake, reasoning that Playwright runs route handlers on a background thread. **This was empirically tested and is wrong.** A minimal script against a real local server and real Chromium showed `threading.get_ident()` inside the route handler is **identical** to the main script's — there is no background thread. Blocking inside the handler on `switched.wait()` blocks `page.click()` itself for the full timeout, and by the time it returns, the identity switch hasn't happened yet — the handshake is circular and defeats the test's entire purpose. This is not a style problem; it is a wrong claim that would have produced a test that silently doesn't test what it claims to.

**The actual working pattern (confirmed by direct execution): do not block inside the handler at all.** Store the `Route` object and return immediately; call `route.fulfill()` later, from the main thread, whenever ready:

```python
call_count = {"n": 0}
pending = {}

def handle_chat(route):
    call_count["n"] += 1
    if call_count["n"] == 1:
        pending["route"] = route
        pending["turn1_body"] = route.request.post_data
        # do NOT fulfill here -- return immediately, leaving the request open
    else:
        pending["turn2_route"] = route
        pending["turn2_body"] = route.request.post_data
        pending["turn2_headers"] = route.request.headers
        route.fulfill(status=200, headers={"Content-Type": "application/json"}, body=TURN2_RESPONSE_JSON)

page.route("**/v1/chat/completions", handle_chat)
# fill composer, page.click(send) -- turn 1 fires, handle_chat returns immediately, click() returns fast
page.click("#context")
page.click('#idmenu .mopt[data-id="school"]')   # fires __resetChatContext() synchronously
pending["route"].fulfill(status=200, headers={"Content-Type": "application/json"}, body=TURN1_RESPONSE_JSON)
# only now does turn 1's fetch() resolve in the page, AFTER the identity switch
```

This is simpler than the discarded `threading.Event` design, not just correct instead of it — no `import threading`, no background-thread reasoning required. The call-counter logic is unchanged.

### D3 — Assert at the network boundary, not on internals

`history` is IIFE-scoped and **not reachable from `window`**. Do **not** expose it for testability — changing production code to suit a test is the wrong trade, especially on the identity wall.

Instead, assert the consequence: after the switch, send a **second** message as identity B and inspect **that request's body**. If turn 1's question or answer appears in turn 2's `messages` array, the bug is present.

**This is strictly better than inspecting internals**, because it asserts the security-relevant property directly — *what actually egresses under identity B* — rather than a proxy for it.

### D4 — The test must be RED first (`xfail(strict=True)`)

Because B4 exists today, a correctly-written test **fails against current HEAD**. That is the point: a test authored after a fix can pass for the wrong reason and nobody ever learns whether it detects anything.

Ship it as `@pytest.mark.xfail(strict=True, raises=AssertionError, reason="B4: …fixed by Cycle 52")`. `strict=True` means an *unexpected pass* fails CI — so if the bug is fixed accidentally or the test silently stops exercising the path, that surfaces loudly instead of rotting green. **Cycle 52's definition of done gains one line: remove the xfail.**

**`raises=AssertionError` is required, found during execution (v5).** Once D1's fix moved browser launch from fixture setup into the test's own call phase (manual `with sync_playwright()`, not the plugin's fixture), a missing Chromium binary — or any other Playwright-side exception, e.g. a broken selector — would raise *during the call phase*, which bare `xfail(strict=True)` (no `raises=` filter) catches as "the expected failure" regardless of exception type. That would let a broken environment or a broken selector masquerade as "found the bug." Confirmed both directions live: the real `AssertionError` from the actual bug still reports `XFAIL`; a deliberately broken selector (a `TimeoutError`-class exception, not `AssertionError`) correctly reports `FAILED`, not swallowed.

**Precedent note (second cold review):** `xfail` does not appear anywhere else in `tests/` — grepped, zero hits. This repo's existing convention for "deliberately absent capability" is `pytest.importorskip` (used once, `kage.mcp_server`) and `pytest.mark.skipif` (used once, macOS/EventKit-gating). This pitch introduces `xfail(strict=True)` as a **new pattern**, not an established one — the right idiom for "known bug, must auto-detect the fix" (`skip()` would silently rot exactly as this section argues against), but worth knowing it's a first, not a precedent being followed.

### D5 — Positive control: assert the switch actually happened

A test can pass because nothing switched. Assert turn 2 carries `X-Kage-Identity: school` (the header is set at `cockpit.html:2542`, one line up from the pitch's original citation — corrected). Without this the test has no way to distinguish "clean" from "inert" — the same discipline the `research-verification` skill requires of any probe. Verified independently: `send()` reads `window.curId` synchronously when building the fetch options, and the identity-switch click handler (`:1311`) has already run `curId = ...` before that — so turn 2's header is guaranteed correct, not a race.

**Header-name casing (second cold review, load-bearing for this exact assertion):** Playwright's `Route.request.headers` documents header names as **lower-cased**, regardless of how the page's own JS wrote them. Assert `headers["x-kage-identity"] == "school"`, not `headers["X-Kage-Identity"]` — the literal casing from `cockpit.html`'s fetch call will silently miss. This is exactly the class of niche API detail this pitch elsewhere insists on pinning verbatim rather than leaving to the implementer.

### D6 — The fixture must use `ThreadingHTTPServer`

The existing `live_server` fixture (`tests/test_serve.py:16`) uses single-threaded `HTTPServer`. The cockpit fires many `/kage/*` fetches on load (`warm`, `today`, `status`, `limits`, `moving-line`, …). Production uses `ThreadingHTTPServer` (Cycle 36, deliberately). A single-threaded fixture risks serialization stalls and flake that would be misread as a product bug.

**Do not modify the existing `live_server`** — other tests depend on its shape. Add a separate `cockpit_server` fixture.

**Class-attribute note (second cold review, confirmed pre-existing, not a new risk):** `serve._Handler.cfg` / `.token` / `.destination` / `.start_time` / `.allowed_hosts` are class-level attributes, mutated (not instance-scoped) by both `live_server` and the new `cockpit_server`. This is the identical pattern `live_server` already uses safely across dozens of tests today, function-scoped with synchronous teardown (`server.shutdown()` + `thread.join()`) before the next fixture runs. No `pytest-xdist` is configured (grepped `pyproject.toml`, zero hits), so there's no cross-process risk either. `cockpit_server` must follow the same teardown discipline; this is not new scope, just worth stating.

### D6.5 — MUST compose `webapi_home` (cold-review finding, load-bearing)

**This was missing from v1 and would have been a real bug.** A full `page.goto()` page load fires roughly 15–20 unmocked `/kage/*` GETs the moment the cockpit's own JS runs on load — `warm`, `today`, `status`, `limits`, `moving-line`, `providers`, `claude-quota`, `gemini-quota`, `openrouter-usage`, `wall-integrity`, `scout/digest`, `monitor/digest`, `monitor/activity`, `cloud-sparkline`, and more. Every existing `live_server` test hits exactly one endpoint and monkeypatches that one `webapi.*` function directly (e.g. `test_serve_warm_route_returns_webapi_result` patches only `webapi.get_warm`) — **none of them does a real full page load**, so none of them has hit this.

`webapi.py`'s `KAGE_HOME` / `MEMORY_DIR` / `INDEX_DIR` / `DB_PATH` / `CONFIG_PATH` are bound at **import time** from the real `Path.home() / ".kage"`. The suite's autouse fixture only patches `runtime.config` — it does **not** patch these. Only the existing, opt-in `webapi_home` fixture (`tests/conftest.py:34`) does, via `monkeypatch.setattr(webapi, "KAGE_HOME", home)` etc.

**Without composing it, this test either reads Chirag's real `~/.kage` on every local run, or breaks unpredictably in CI where that directory doesn't exist** — the same class of test-isolation bug Cycles 42 and 48 already had to pay down once, on a narrower surface (see `feedback_fixture_promotion` / the `webapi_home` origin story in those cycles).

**Required:** `cockpit_server` must depend on `webapi_home` (or an equivalent temp-home setup) in addition to the `ThreadingHTTPServer`/`_Handler` config from D6. This is not optional scope — it is the difference between an isolated test and one with a silent dependency on the machine it happens to run on.

**D6.5 was still incomplete after the above — second cold review, real gap.** `webapi_home` patches `webapi.KAGE_HOME` etc. correctly for every endpoint that reads those module-level names, and this is verified sound for the majority of the ~15 auto-firing calls. But two of the pitch's own enumerated endpoints route through a seam `webapi_home` does not touch:

`GET /kage/monitor/activity` and `GET /kage/monitor/observations` (`webapi.get_monitor_activity` / `get_monitor_observations`) both call `observe.read_observe_log()`, which does `kage_dir = Path.home() / ".kage" / "observe"` **directly, hardcoded, at `src/kage/observe.py:247`** — not a module constant, not `webapi.KAGE_HOME`, not anything `webapi_home` or the autouse fixture patches. **Confirmed live, both endpoints fire unconditionally on page load**, not behind any click gate: `cockpit.html:1663` (`monitor/activity`) and `:1679` (`monitor/observations`) — only the *display* of the fetched observation list is click-gated (`obsToggle`), the fetch itself is not.

Left unpatched, this specific test will silently read Chirag's real `~/.kage/observe/*.jsonl` files on every local run, regardless of composing `webapi_home` as originally specified — the exact failure mode D6.5 exists to prevent, surviving through a third seam neither v1 nor the first cold review found.

**Required, additional to the above:** `cockpit_server` must also patch `observe.py`'s home resolution before the fixture is considered isolated. **Do not invent a new patch — reuse the exact pattern already tested and passing in this repo**, `tests/test_observe.py:50`:

```python
monkeypatch.setattr(observe.Path, "home", staticmethod(lambda: home))
```

**Confirmed (third cold review, ran `uv run pytest tests/test_observe.py::test_read_observe_log_multi_day -v` — passes today).** `observe.py` and `webapi.py` both do `from pathlib import Path`, so `observe.Path` is the literal same class object `pathlib.Path` — patching the `home` staticmethod on it redirects `Path.home()` **globally for the test's duration**, not just inside `observe.py`. This is strictly better than the module-name-swap this pitch originally suggested (`monkeypatch.setattr(kage.observe, "Path", ...)`, which only rebinds the name inside one module's namespace and would need a hand-built substitute supporting both `.home()` and path-joining — untested, more code, no reason to prefer it over the pattern already proven).

**Free side effect of using the correct pattern:** because the patch is global, it also redirects `get_status()`'s `_monitor.is_running(Path.home())` call (`webapi.py:228`) — the lower-severity real-`launchctl`-call gap noted above — away from Chirag's actual machine state, at zero extra code.

Enumerate this as part of the fixture's setup, not assumed covered by `webapi_home` alone.

*(Lower-severity, same pass: `get_status()` — also auto-fired — calls `_monitor.is_running(Path.home())`, which shells a real `launchctl print` against the actual machine. Caught by a broad `except Exception` so it won't crash the test, but the "isolated" test still makes one real external system call whose result depends on Chirag's actual Monitor daemon state at test time. Not a privacy leak, not required to fix, but worth knowing.)*

### D7 — Must not break the suite where Playwright is absent

If `playwright` is missing, importing `playwright.sync_api` at module level would collection-error for everyone. Guard the module with `pytest.importorskip("playwright")` so it **skips**, never errors. (Revised, v5: this now checks the *correct* package by design, not coincidentally — see D1, `pytest-playwright` is no longer a dependency at all, and `page`/`browser` are created manually inside the test, not by a plugin fixture.)

**If `playwright install chromium` was never run**, browser launch now fails inside the test's **call phase** (D1's manual `with sync_playwright()`, not fixture setup as in the plugin-based design this replaced). Without `raises=AssertionError` (D4) this would be swallowed as an expected `xfail` — exactly the false-positive class this cycle exists to prevent. With it, a missing-browser environment reports a genuine `FAILED`/error, not `XFAIL`, correctly distinguishing "the environment is broken" from "the bug was found."

---

## The test specification

One file: `tests/test_cockpit_identity_switch.py`. One test.

**Selectors — verified against live HEAD, do not guess:**

| Purpose | Selector | Source |
|---|---|---|
| identity chip (opens menu) | `#context` | `cockpit.html:676` |
| identity option | `#idmenu .mopt[data-id="school"]` | `:680` |
| message thread | `#thread` | `:864` |
| composer input | `.composer textarea` | `:869` (corrected — `:867` is the enclosing `<div class="composer">`) |
| send button | `.composer .send` | — |

The menu must be **opened first** — `.mopt` lives inside `#idmenu`, which is hidden until `#context` is clicked (`:1313` toggles `.open`).

**Sequence:**

1. Start `cockpit_server`; `page.goto(base_url)`. Token injection is real (`_serve_index` substitutes `__KAGE_TOKEN__`, `serve.py:48`).
2. Register `page.route("**/v1/chat/completions", handler)`. The handler records each request's **body and headers**, and for **turn 1 only** delays before fulfilling — long enough for step 4 to happen first.
3. Turn 1: fill `.composer textarea` with a unique sentinel (e.g. `"IDENTITY-A-SECRET-QUESTION"`), click send. Do **not** await completion.
4. While turn 1 is in flight: click `#context`, then `#idmenu .mopt[data-id="school"]`. This fires `__resetChatContext()` synchronously.
5. Fulfill turn 1 with a response whose `content` contains a second sentinel (`"IDENTITY-A-SECRET-ANSWER"`).
6. Turn 2: fill the composer with `"identity B question"`, click send. Capture that request.

**Assertions:**

- **Primary** — turn 2's `messages` JSON contains **neither** sentinel. This is the identity-wall crossing.
- **Positive control (D5)** — turn 2's `X-Kage-Identity` header is `school`.
- **DOM** — `#thread` does not contain `"IDENTITY-A-SECRET-ANSWER"` after the switch.

**Playwright API notes for the implementer** (this is where a 14B model will guess wrong):

- `page.route(url, handler)` — the handler receives a `Route`; call `route.fulfill(status=…, headers=…, body=…)`.
- Read the request via `route.request` → `.post_data`, `.headers`.
- The response must be a valid OpenAI-shaped **non-streaming** JSON body, because `send()` currently does `await resp.json()` (`:2547`) — this cycle tests today's buffered path, not Cycle 52's stream.
- Use `page.wait_for_timeout()` sparingly; prefer `expect()` with auto-waiting where possible.

---

## Dependencies and cost — stated plainly

| Item | Cost |
|---|---|
| `playwright` dev dependency (bare, not `pytest-playwright` — see D1 v5) | one new dep, dev-only; four *fewer* transitive deps than originally planned (`pytest-playwright`, `pytest-base-url`, `python-slugify`, `text-unidecode` all dropped) |
| Chromium binary | **corrected (cold review): not already usable.** The npm-installed `@playwright/mcp` cache (`chromium-1228`) does not satisfy pip `playwright` (expects `chromium-1234`) — the two ecosystems track revisions independently. A fresh `playwright install chromium` download is needed **locally and in CI**. |
| CI runtime | **+30–60s** unless cached via `actions/cache` on `~/.cache/ms-playwright` — first cache population pays the full download regardless, since the existing npm cache doesn't help |
| New fixture | `cockpit_server`, composing `webapi_home` (D6.5) + `ThreadingHTTPServer` (D6), ~30 lines |

**Decision, locked with Chirag 2026-08-10: run it in CI, not local-only.** The entire justification for building this is retiring a *quiet* risk, and a test that runs only when someone remembers is barely better than the manual procedure it replaces.

### The actual CI diff (third cold review: this was never written out, only described — fixed)

`pyproject.toml`, `[dependency-groups] dev` — floor-pin, matching this repo's existing convention for dev-group entries (`pytest>=8`, `pytest-cov>=7.1.0` are both floor pins; `ruff@0.16.2`'s exact pin is a separate, ephemeral `uvx` invocation, not a `pyproject.toml` dependency, and isn't the right precedent to follow here):

```toml
playwright>=1.62
```

`.github/workflows/ci.yml` — new step, positioned **after** "Install dependencies" (`uv sync --frozen`, since that's what provides the `playwright` CLI at all) and **before** "Run tests":

```yaml
      - name: Install dependencies
        run: uv sync --frozen

      - name: Install Playwright Chromium
        run: uv run playwright install --with-deps chromium

      - name: Lint
        run: uvx ruff@0.16.2 check src/kage

      - name: Run tests
        run: uv run pytest -q
```

Cache key for `actions/cache` (to avoid paying the full download every run): key on the pinned Playwright version, path `~/.cache/ms-playwright` (Linux CI path — distinct from this machine's `~/Library/Caches/ms-playwright`, macOS-specific).

---

## Dev workflow

Per the HARD GATE — cloud planned this document; **local (Qwen3) writes the test file and the fixture**; cloud reviews both; local runs.

Because Playwright's API is niche and selector errors are the most likely failure, every selector and API call above is pinned verbatim rather than described. Mistake log per step via `kage remember --project kage-corrections`.

---

## Definition of done

- `tests/test_cockpit_identity_switch.py` exists, one test, `xfail(strict=True, raises=AssertionError)`.
- **`cockpit_server` composes `webapi_home` AND patches `observe.Path.home` (D6.5) before any test assertion runs** — added explicitly (third cold review) so this can't be silently dropped at implementation time despite D6.5 twice calling it "required, not optional scope."
- Route interception uses the store-and-fulfill-later pattern (D2, third revision) — **no `threading.Event`, no `import threading`** anywhere in the file. Its presence would indicate the discarded, empirically-disproven design crept back in.
- **Playwright is managed manually (`with sync_playwright()`), not via `pytest-playwright`'s `page`/`browser` fixtures — `pytest-playwright` is not a dependency at all (D1, v5).** Its presence in `pyproject.toml` or the test file would indicate the session-scoped-fixture asyncio leak (confirmed to break 70 unrelated tests) has crept back in.
- Run against current HEAD it **fails** (i.e. xfails) — proving it detects the real bug. **Confirmed (execution, v5): `1420 passed, 1 xfailed`, zero regressions, when run as part of the full suite** — not just in isolation.
- The positive control passes: turn 2 genuinely carries identity `school`, asserted via the lower-cased header key (`x-kage-identity`).

**These two items describe Cycle 57's own ship-time state, by design (the `xfail` was always meant to be temporary — see the module docstring).** They are correctly superseded, not violated, now that Cycle 52 (2026-08-11) removed the marker in the same change that fixed B4: the test genuinely **passes**, `1421 passed, 0 xfailed`. `xfail(strict=True, raises=AssertionError)` no longer appears in the file.
- Suite still green; the file **skips cleanly** where Playwright is absent (D7).
- Existing `live_server` fixture untouched.
- CI decision made and implemented (run vs. marker) — diff written above, not left to implementation time.
- Cycle 52's definition of done gains: *"remove the `xfail` from `tests/test_cockpit_identity_switch.py`; it must now pass."*

## Non-goals

- **No fix for B4 here.** This cycle only proves it. The fix (`AbortController` + `if (!thread.contains(thinking)) return;`) belongs to Cycle 52, which rewrites those functions anyway.
- **No coverage of Cycle 52's other hazards** — frame splitting, `[DONE]`, lazy panel creation, autoscroll. That code does not exist yet; testing it now is fiction.
- **No streaming in this test.** It exercises today's buffered path deliberately.
- **No production code changes of any kind.**

---

## Appendix — Cycle 52 drift found during precheck (2026-08-10)

Recorded here rather than editing `cycle-52-cockpit-thinking-ui.md`, which Chirag has reserved. `cockpit.html` changed twice since that pitch's last freshness pass (2026-08-04): Cycle 55's markdown renderer (`b86e5d7`) and the repair-runbook link (`06e8f3f`).

| Cycle 52 claim | Status against HEAD |
|---|---|
| `send()` is buffered, sends no `stream` field | ✅ **holds** — bug #12's premise intact |
| B4 closure race, no `AbortController`, no guard | ✅ **holds, verified live** |
| `receiptHtml` egress guard `Array.isArray(...) && length===0` | ✅ present and correct |
| `.think` CSS unused, shaped as a step-list | ✅ byte-identical |
| *"thinking tokens as textContent — **same rule as the answer today**"* | ❌ **now false.** Cycle 55 made the answer `answer.innerHTML = renderMarkdown(answerText)` (`:2511`). The stated justification no longer exists. |
| All line citations (`:2338`, `:2273`, `:2326`, `:2314`, `:2275`) | ❌ **all stale.** `send()` → `:2526`, `__resetChatContext` → `:2462`, `replaceThinking` → `:2509`, `scrollDown` → `:2464`, egress guard → `:2503`. |

**The one substantive rewrite Cycle 52 needs** is not a re-citation. Its rule for thinking tokens can no longer be justified as "matching the answer" — it must be justified as **deliberately diverging** from it: running `renderMarkdown` per-delta against a live, incrementally-arriving stream would feed it perpetually-malformed input, re-opening the bug class Cycle 55's reviews closed — against content that is never complete until the stream ends. That is a *stronger* reason than the original, but it is a different one, and the pitch should say so explicitly.

**Correction (2026-08-11, added by Cycle 52's own v6 cold review):** the illustrative example
originally in this paragraph — *"an unclosed fence mid-generation is the normal state, not an
edge case"* — is wrong and has been removed above. An unclosed fence at end-of-input hits
`renderMarkdown`'s tested flush path (`tests/test_cockpit_render.py`'s "unclosed fence flushes
its content instead of silently vanishing" case) and renders correctly — it is the
*best*-tested, safest shape in the file, not a risky one. The real, genuinely untested risk
found while verifying this claim is a **different, more severe** bug: `renderMarkdown`
doesn't recognize language-tagged fence openers (`` ```js ``, `` ```python ``, etc. —
`cockpit.html:1910`, exact string match), and the real closing fence then gets misread as a
fresh opener, silently swallowing subsequent content into a spurious code block. See
[docs/cycle-52-cockpit-thinking-ui.md](cycle-52-cockpit-thinking-ui.md)'s "Thinking tokens
land as `textContent`" paragraph and its "Found, not fixed here" DoD note for the corrected
argument and the bug's full writeup; see
[[project_renderMarkdown_langtag_fence_bug]] in memory. The underlying *decision*
(`textContent`, not `innerHTML`, for the thinking panel) was never wrong — only this
paragraph's illustration of why.

---

*Shipped 2026-08-10, verified again 2026-08-11. The trailing "awaiting cold review" line that
sat here was left over from v1 and contradicted this document's own status header — it survived
three cold reviews and the execution phase, which is its own small lesson about where reviewers
stop reading.*

**Hand-off to [Cycle 52](cycle-52-cockpit-thinking-ui.md):** when Cycle 52 fixes B4, the
`xfail(strict=True)` marker in `tests/test_cockpit_identity_switch.py` **must be removed in the
same commit** — a strict xfail that unexpectedly passes fails the suite, so Cycle 52 succeeding
would otherwise take CI red. This is in Cycle 52's Definition of done.

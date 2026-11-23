import json

import pytest

from kage import franky as F
from kage.widget_gate import ORBIT, REGISTRY

FIELDS = [{"path": "[].provider", "type": "string"},
          {"path": "[].models.[].m", "type": "string", "may_be_empty": True}]
CONTRACT = {"title": "PROVS", "kind": "provs", "endpoint": "/kage/limits", "fields": FIELDS}
FIXTURE = {"endpoint": "/kage/limits",
           "data": {"status": 200, "body": [{"provider": "alpha", "models": [{"m": "a1"}]},
                                            {"provider": "beta", "models": []}]},
           "empty": {"status": 200, "body": []},
           "failed": {"status": 500, "body": {"error": "fixture failure"}}}


def _gen(pages, prompts):
    """A stand-in for the model: hands back the given pages in order and keeps every prompt."""
    def gen(prompt, cfg, on_status=lambda s: None):
        prompts.append(prompt)
        on_status("writing")
        return {"text": pages[min(len(prompts), len(pages)) - 1], "counts_try": True, "errors": []}
    return gen


def _kw(tmp_path, gen, env=None):
    orbit, reg = ORBIT.read_text(), REGISTRY.read_text()
    return {"contract": CONTRACT, "fixture": FIXTURE, "seal_record": {"sealed": True, "sha256": F._test_hash(CONTRACT)},
            "orbit_src": orbit, "registry_src": reg, "wc": tmp_path / "wc",
            "env": env or F.sandbox_env(tmp_path / "sandbox"), "cfg": {}, "wid": F.next_widget_id(orbit, reg),
            "gen": gen}


# ---------------------------------------------------------------- fast, no browser

def test_ledger_appends_whole_records_and_skips_a_torn_line(tmp_path):
    """Every record carries the six common fields; a half-written last line is skipped, not fatal."""
    led = F.Ledger(tmp_path / "l.jsonl")
    led.write("job_created", job="j", title="T")
    led.write("try_end", job="j", rnd=1, variant=2, attempt=3, outcome="pass")
    with open(led.path, "a") as fh:
        fh.write('{"kind": "torn"')
    recs = led.read()
    assert [r["kind"] for r in recs] == ["job_created", "try_end"]
    assert {"ts", "job", "round", "variant", "try", "kind"} <= set(recs[0])
    assert recs[0]["round"] is None and recs[1]["try"] == 3


def test_sandbox_env_is_built_from_nothing(tmp_path, monkeypatch):
    """Exactly five keys, home inside the sandbox, a fresh orbit-only config, nothing copied from the caller."""
    monkeypatch.setenv("FRANKY_LEAK_PROBE", "secret")
    env = F.sandbox_env(tmp_path / "sb")
    assert set(env) == {"PATH", "LANG", "HOME", "KAGE_HOME", "PLAYWRIGHT_BROWSERS_PATH"}
    assert env["HOME"] == str(tmp_path / "sb") and env["KAGE_HOME"] == str(tmp_path / "sb" / ".kage")
    assert json.loads((tmp_path / "sb" / ".kage" / "config.json").read_text()) == {"cockpit_layout": "orbit"}
    assert "secret" not in json.dumps(env)


@pytest.mark.parametrize("texts,want", [((), "w6"), (("w1 w4",), "w6"), (("w1", "| w9 |"), "w10"), (("w12x",), "w6")])
def test_next_widget_id_never_reuses_and_never_takes_w5(texts, want):
    """One past the highest id named anywhere, and w6 at the lowest."""
    assert F.next_widget_id(*texts) == want


@pytest.mark.parametrize("res,verdict", [
    ({"verdict": "safety_fail", "failures": ["freeze: no result within 60s"]}, "safety_fail"),
    ({"verdict": "cant_run", "failures": ["the runner crashed"]}, "cant_run"),
    ({"rows": [["FAIL", "render: available", "playwright not installed", "integrity"]], "missing": []}, "cant_run"),
    ({"rows": [["FAIL", "no markup sinks", "innerHTML", "reach"]], "missing": []}, "safety_fail"),
    ({"rows": [["PASS", "no markup sinks", "", "reach"]], "missing": ["render: boxes fit"]}, "safety_fail"),
    ({"rows": [["NOTE", "render: boxes fit", "off-screen", "look"], ["PASS", "x", "", "reach"]], "missing": []}, "pass"),
])
def test_safety_verdict(res, verdict):
    """A missing browser blocks the job; a FAIL or a row that never ran is handed back; a NOTE never is."""
    assert F.safety_verdict(res)[0] == verdict


def _scripted(outcomes, calls):
    def fake(**kw):
        calls.append(kw)
        o = outcomes[min(len(calls), len(outcomes)) - 1]
        return {"outcome": o[0], "counts_try": o[1], "defect": f"d{len(calls)}", "page": f"p{len(calls)}",
                "path": "x", "sha256": "s", "width": 100, "notes": []}
    return fake


@pytest.mark.parametrize("outcomes,want,n", [
    ([("sealed_fail", True)], "failed", 5),
    ([("sealed_fail", True), ("pass", True)], "pass", 2),
    ([("shape_fail", False), ("pass", True)], "pass", 2),
    ([("shape_fail", False)], "failed", 10),
    ([("stuck", False)], "stuck", 1),
    ([("safety_fail", True), ("cant_run", False)], "cant_run", 2),
])
def test_run_variant_spends_only_counted_tries(tmp_path, monkeypatch, outcomes, want, n):
    """Five counted tries at most; a try that doesn't count is free but capped; stuck and cant_run stop at once."""
    calls = []
    monkeypatch.setattr(F, "try_variant", _scripted(outcomes, calls))
    led = F.Ledger(tmp_path / "l.jsonl")
    r = F.run_variant(job="j", rnd=1, k=1, brief="b", ledger=led)
    assert r["outcome"] == want and len(calls) == n
    assert all(c["defect"] == f"d{i}" and c["previous"] == f"p{i}" for i, c in enumerate(calls[1:], 1))
    kinds = [x["kind"] for x in led.read()]
    assert kinds == (["variant_kept"] if want == "pass" else ["variant_failed"] if want == "failed" else [])


def test_a_stalled_model_is_stuck_and_spends_no_try(tmp_path):
    """Stuck from the generator ends the try as stuck, counts nothing, and starts no browser."""
    def gen(prompt, cfg, on_status=lambda s: None):
        raise F.Stuck("no first token; no first token")
    led = F.Ledger(tmp_path / "l.jsonl")
    r = F.try_variant(job="j", rnd=1, k=1, attempt=1, brief="b", ledger=led, **_kw(tmp_path, gen))
    assert r["outcome"] == "stuck" and r["counts_try"] is False
    assert not any(x.get("proc") in ("safety", "sealed_test") for x in led.read())


def test_a_page_with_no_script_is_a_shape_fail(tmp_path):
    """The shape check runs before any browser and its defect is the one handed back."""
    led = F.Ledger(tmp_path / "l.jsonl")
    r = F.try_variant(job="j", rnd=1, k=1, attempt=1, brief="b", ledger=led, **_kw(tmp_path, _gen(["<p>hi</p>"], [])))
    assert r["outcome"] == "shape_fail" and r["defect"] == "the page has no <script>" and r["counts_try"]
    assert not (tmp_path / "wc" / "orbit.html").exists()


# ---------------------------------------------------------------- browser

def test_a_variant_is_kept_after_one_hand_back(tmp_path):
    """A page that breaks a sealed assertion is handed back with its defect and page; the fixed page is kept."""
    prompts = []
    pages = [F.page_mutants(FIELDS)["never reports loading"], F.known_goods(FIELDS)["html list"]]
    led = F.Ledger(tmp_path / "l.jsonl")
    r = F.run_variant(job="j", rnd=1, k=1, brief="a plain list", ledger=led, **_kw(tmp_path, _gen(pages, prompts)))
    assert r["outcome"] == "pass" and len(prompts) == 2
    assert "Fix exactly this, and change nothing else that works: loading first:" in prompts[1]
    assert pages[0] in prompts[1]
    ends = [x for x in led.read() if x["kind"] == "try_end"]
    assert [e["outcome"] for e in ends] == ["sealed_fail", "pass"]
    kept = [x for x in led.read() if x["kind"] == "variant_kept"]
    assert kept and kept[0]["sha256"] == r["sha256"] and (tmp_path / "wc" / "orbit.html").exists()
    assert __import__("re").search(r"\| w\d+ \| PROVS \| v1 \|", (tmp_path / "wc" / "widget-registry.md").read_text())


@pytest.mark.parametrize("platform,env,want", [
    ("darwin", {}, "{home}/Library/Caches/ms-playwright"),
    ("linux", {}, "{home}/.cache/ms-playwright"),
    ("linux", {"XDG_CACHE_HOME": "/x/cache"}, "/x/cache/ms-playwright"),
    ("win32", {"LOCALAPPDATA": "/w/local"}, "/w/local/ms-playwright"),
    ("linux", {"PLAYWRIGHT_BROWSERS_PATH": "/explicit"}, "/explicit"),
])
def test_the_sandbox_finds_the_browser_cache_on_each_platform(tmp_path, monkeypatch, platform, env, want):
    """The macOS-only default made every sandboxed browser job fail on Linux CI; each platform
    gets Playwright's own default, and an explicit PLAYWRIGHT_BROWSERS_PATH still wins."""
    import pathlib
    import sys
    for k in ("PLAYWRIGHT_BROWSERS_PATH", "XDG_CACHE_HOME", "LOCALAPPDATA"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(sys, "platform", platform)
    got = F.sandbox_env(tmp_path / "box")["PLAYWRIGHT_BROWSERS_PATH"]
    assert pathlib.Path(got) == pathlib.Path(want.format(home=pathlib.Path.home()))


def test_the_sandbox_env_replaces_the_callers(tmp_path):
    """A sandbox env without a browser cache cannot launch a browser, so the env really is the child's whole env.
    That is a harness problem: cant_run, no try spent."""
    env = F.sandbox_env(tmp_path / "sandbox")
    env["PLAYWRIGHT_BROWSERS_PATH"] = str(tmp_path / "no-browsers")
    led = F.Ledger(tmp_path / "l.jsonl")
    r = F.try_variant(job="j", rnd=1, k=1, attempt=1, brief="b", ledger=led,
                      **_kw(tmp_path, _gen([F.known_goods(FIELDS)["html list"]], []), env=env))
    assert r["outcome"] == "cant_run" and r["counts_try"] is False
    assert [x for x in led.read() if x["kind"] == "cant_run"]

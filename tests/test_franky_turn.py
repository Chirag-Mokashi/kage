import datetime
import fcntl

import pytest

from kage import franky as F
from kage.widget_gate import ORBIT, REGISTRY

T0 = 1_800_000_000.0


def _iso(t):
    return datetime.datetime.fromtimestamp(t).astimezone().isoformat()


class Ollama:
    """A stand-in for /api/ps and /api/tags: `last` is when the model was last used."""

    def __init__(self, last=None, keep_alive=300, tags=("qwen3:14b",), down=False):
        self.last, self.keep_alive, self.tags, self.down = last, keep_alive, tags, down

    def __call__(self, url, timeout=3):
        if self.down:
            raise OSError("connection refused")
        if url.endswith("/api/tags"):
            return {"models": [{"name": n} for n in self.tags]}
        if self.last is None:
            return {"models": []}
        return {"models": [{"name": "qwen3:14b", "expires_at": _iso(self.last + self.keep_alive)}]}


class Clock:
    def __init__(self, t=T0):
        self.t = t

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


VM = "Mach Virtual Memory Statistics: (page size of 16384 bytes)\nPages free:     65536.\n"


def _turn(tmp_path, ollama, clock, **kw):
    led = F.Ledger(tmp_path / "l.jsonl")
    return led, F.ModelTurn(led, {}, lock_path=tmp_path / "model.lock", fetch=ollama, sleep=clock.sleep,
                            clock=clock, run=lambda: VM, **kw)


def _gen(calls, clock=None, ollama=None):
    def gen(prompt, cfg, on_status=lambda s: None):
        calls.append(prompt)
        if ollama is not None:
            ollama.last = clock()  # the call itself is a use of the model
        return {"text": "page", "counts_try": True, "errors": []}
    return gen


# ---------------------------------------------------------------- reading Ollama

def test_last_use_is_expiry_minus_keep_alive_for_the_newest_model():
    ps = {"models": [{"name": "a", "expires_at": _iso(T0 + 300)}, {"name": "b", "expires_at": _iso(T0 + 360)},
                     {"name": "c"}]}
    assert F.last_model_use({}, fetch=lambda u: ps) == pytest.approx(T0 + 60, abs=1e-3)
    assert F.last_model_use({}, fetch=lambda u: {"models": []}) is None
    ns = {"models": [{"name": "a", "expires_at": "2026-11-13T01:01:56.771464123-05:00"}]}
    assert F.last_model_use({}, fetch=lambda u: ns, keep_alive=0) > 0  # Ollama prints nanoseconds


def test_headroom_reads_free_ram_and_never_raises():
    assert F.headroom({}, run=lambda: VM, fetch=Ollama(last=T0)) == {"free_ram_gib": 1.0, "models_loaded": ["qwen3:14b"]}
    assert F.headroom({}, run=lambda: "garbage", fetch=Ollama(down=True)) == {"free_ram_gib": None, "models_loaded": None}


# ---------------------------------------------------------------- the yield rule

def test_franky_waits_out_someone_elses_recent_use(tmp_path):
    """Used 30s ago by someone else: wait until 120s have passed, saying why once, then write."""
    clock, calls = Clock(), []
    led, mt = _turn(tmp_path, Ollama(last=T0 - 30), clock)
    mt.wrap(_gen(calls), job="j", rnd=1, variant=2)("p", {})
    assert calls == ["p"] and clock.t >= T0 + 90 and clock.t < T0 + 90 + F.WAIT_POLL_S + 1
    recs = led.read()
    assert [(r["kind"], r.get("to") or r.get("waiting_on")) for r in recs] == [
        ("state", "next up"), ("headroom", "you're using the model"), ("state", "writing")]
    assert recs[1]["free_ram_gib"] == 1.0 and recs[1]["variant"] == 2


@pytest.mark.parametrize("ollama", [Ollama(last=T0 - F.YIELD_S - 1), Ollama(), Ollama(down=True)])
def test_no_recent_use_or_no_answer_means_no_wait(tmp_path, ollama):
    """Idle past the window, nothing loaded, or Ollama down (the call itself will say so): go now."""
    clock, calls = Clock(), []
    led, mt = _turn(tmp_path, ollama, clock)
    mt.wrap(_gen(calls), job="j", rnd=1, variant=1)("p", {})
    assert calls == ["p"] and clock.t == T0 and [r["to"] for r in led.read()] == ["writing"]


def test_a_request_in_flight_is_use(tmp_path):
    """While a request runs, expires_at keeps moving to now + keep_alive, so last use is now."""
    clock, calls = Clock(), []
    ollama = Ollama(last=T0)
    led, mt = _turn(tmp_path, ollama, clock)
    gen = mt.wrap(_gen(calls), job="j", rnd=1, variant=1)

    def ticking(s):  # the other client finishes 25s in
        clock.t += s
        ollama.last = min(clock.t, T0 + 25)
    mt.sleep = ticking
    gen("p", {})
    assert clock.t >= T0 + 25 + F.YIELD_S


def test_frankys_own_last_call_is_not_someone_elses(tmp_path):
    """Back-to-back Franky calls don't wait on each other, and keep_alive is learned from them."""
    clock, calls = Clock(), []
    ollama = Ollama(keep_alive=600)
    led, mt = _turn(tmp_path, ollama, clock)
    gen = mt.wrap(_gen(calls, clock, ollama), job="j", rnd=1, variant=1)
    gen("a", {})
    clock.t += 5
    gen("b", {})
    assert calls == ["a", "b"] and clock.t == T0 + 5 and mt.keep_alive == pytest.approx(600, abs=1e-3)
    assert not [r for r in led.read() if r["kind"] == "headroom"]
    ollama.last = clock.t + 3  # someone else, after Franky's last call
    gen("c", {})
    assert clock.t >= T0 + 8 + F.YIELD_S


def test_one_franky_call_at_a_time(tmp_path):
    """A second worker waits on the file lock and says it is waiting on Franky, not on you."""
    clock, calls = Clock(), []
    led, mt = _turn(tmp_path, Ollama(), clock)
    held = open(tmp_path / "model.lock", "a")
    fcntl.flock(held, fcntl.LOCK_EX)

    def release(s):
        clock.t += s
        fcntl.flock(held, fcntl.LOCK_UN)
    mt.sleep = release
    mt.wrap(_gen(calls), job="j", rnd=1, variant=1)("p", {})
    assert calls == ["p"] and [r.get("waiting_on") for r in led.read() if r["kind"] == "headroom"] == ["another Franky call"]
    held.close()


# ---------------------------------------------------------------- restart

def _try(led, job, rnd, v, t, end=True):
    led.write("proc_start", job=job, rnd=rnd, variant=v, attempt=t, proc="model", pid=None)
    if end:
        led.write("try_end", job=job, rnd=rnd, variant=v, attempt=t, outcome="sealed_fail", defect="x", counts_try=True)


def test_replay_and_recover(tmp_path):
    """An interrupted try ends as an error that spends nothing and its job goes to next up;
    a job caught sealing is listed to re-run; a job with no state yet is `not started`."""
    led = F.Ledger(tmp_path / "l.jsonl")
    for j in ("a", "b", "c"):
        led.write("job_created", job=j, title=j)
    led.write("state", job="a", rnd=1, to="queued")
    _try(led, "a", 1, 1, 1)
    _try(led, "a", 1, 1, 2, end=False)
    led.write("state", job="b", to="sealing")
    jobs = F.replay(led)
    assert jobs["a"]["interrupted"] == [(1, 1, 2)] and jobs["c"]["state"] == "not started"
    out = F.recover(led)
    assert out["rerun"] == ["b"] and out["jobs"]["a"]["state"] == "next up" and out["jobs"]["a"]["interrupted"] == []
    ends = [r for r in led.read() if r["kind"] == "try_end" and r["try"] == 2]
    assert ends == [{**ends[0], "outcome": "error", "counts_try": False, "round": 1, "variant": 1}]
    n = len(led.read())
    F.recover(led)
    assert len(led.read()) == n


# ---------------------------------------------------------------- preflight

@pytest.mark.parametrize("ollama,fix", [(Ollama(down=True), "start Ollama"), (Ollama(tags=("llama3:8b",)), "ollama pull qwen3:14b")])
def test_preflight_blocks_without_ollama_or_the_model(tmp_path, ollama, fix):
    led = F.Ledger(tmp_path / "l.jsonl")
    ok = F.preflight(job="j", cfg={}, env=F.sandbox_env(tmp_path / "sb"), ledger=led, orbit_path=ORBIT,
                     registry_path=REGISTRY, fetch=ollama)
    recs = led.read()
    assert ok is False and [r["fix"] for r in recs if r["kind"] == "cant_run"] == [fix] and recs[-1]["to"] == "blocked"


def test_preflight_passes_the_live_orbit_in_the_sandbox_and_blocks_without_a_browser(tmp_path):
    led = F.Ledger(tmp_path / "l.jsonl")
    kw = {"job": "j", "cfg": {}, "ledger": led, "orbit_path": ORBIT, "registry_path": REGISTRY, "fetch": Ollama()}
    assert F.preflight(env=F.sandbox_env(tmp_path / "sb"), **kw) is True
    env = F.sandbox_env(tmp_path / "sb2")
    env["PLAYWRIGHT_BROWSERS_PATH"] = str(tmp_path / "none")
    assert F.preflight(env=env, **kw) is False
    assert [r["fix"] for r in led.read() if r["kind"] == "cant_run"] == ["run `uv run playwright install chromium`"]


def test_a_browser_that_will_not_launch_is_the_harness_problem():
    """The gate reports a missing executable under `render: page loads`; that is cant_run, never a spent try."""
    res = {"rows": [["FAIL", "render: page loads", "Error: BrowserType.launch: Executable doesn't exist at /x", "integrity"]],
           "missing": ["render: widgets mount"]}
    assert F.safety_verdict(res)[0] == "cant_run"
    assert F.safety_verdict({"rows": [["FAIL", "render: page loads", "net::ERR_ABORTED", "integrity"]], "missing": []})[0] == "safety_fail"

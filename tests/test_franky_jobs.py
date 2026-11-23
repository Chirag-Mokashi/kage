import json

import pytest

from kage import franky as F
from kage.widget_gate import ORBIT, REGISTRY

FIELDS = [{"path": "[].provider", "type": "string"},
          {"path": "[].models.[].m", "type": "string", "may_be_empty": True}]
CONTRACT = {"title": "PROVS", "kind": "provs", "endpoint": "/kage/limits", "fields": FIELDS,
            "variant_briefs": ["a list", "a ring", "a gauge"]}
FIXTURE = {"endpoint": "/kage/limits",
           "data": {"status": 200, "body": [{"provider": "alpha", "models": [{"m": "a1"}]},
                                            {"provider": "beta", "models": []}]},
           "empty": {"status": 200, "body": []},
           "failed": {"status": 500, "body": {"error": "fixture failure"}}}
SHAPE = ({"type": "list", "len": 2, "items": {"type": "dict", "keys": {
    "provider": {"type": "string"}, "models": {"type": "list", "items": {"type": "dict", "keys": {
        "m": {"type": "string"}}}}}}}, 0.01)  # the form shape() really returns (/kage/limits, 2026-11-13)


@pytest.fixture
def live(tmp_path, monkeypatch):
    """Copies of the live orbit.html and registry stand in for the real ones, so pick and
    check_live can move them without touching the repo."""
    o, r = tmp_path / "orbit.html", tmp_path / "widget-registry.md"
    o.write_text(ORBIT.read_text())
    r.write_text(REGISTRY.read_text())
    monkeypatch.setattr(F, "_live", lambda: (o, r))
    return o


def _ok_shaper(ep):
    return SHAPE


def _sealed(contract, fx, orbit_src):
    return {"sealed": True, "sha256": F._test_hash(contract), "known_goods": {"html list": "pass"},
            "mutants": {"m": "sealed_fail"}, "why": []}


def _new_and_go(tmp_path, live, batch=None):
    led = F.Ledger(tmp_path / "l.jsonl")
    job = F.new_job(dict(CONTRACT), ledger=led, home=tmp_path, shaper=_ok_shaper)
    F.go(job, ledger=led, batch=batch, home=tmp_path, fixturer=lambda ep: FIXTURE)
    # sealed straight after go, as every job was before Cycle 90 S1b: these tests keep that flow
    F.seal_job(job, ledger=led, home=tmp_path, sealer=_sealed, fixturer=lambda ep: FIXTURE)
    return led, job


# ---------------------------------------------------------------- contract and creation

@pytest.mark.parametrize("change,word", [({"kind": "Bad"}, "kind"), ({"endpoint": "/kage/today"}, "endpoint"),
                                         ({"fields": []}, "fields"), ({"fields": [{"path": "x", "type": "date"}]}, "fields"),
                                         ({"title": ""}, "title"), ({"refresh_s": -1}, "refresh_s"),
                                         ({"variant_briefs": ["ok", " "]}, "variant_briefs")])
def test_a_bad_contract_is_refused_before_anything_runs(change, word):
    assert F.check_contract(dict(CONTRACT)) == []
    assert any(b.startswith(word) for b in F.check_contract({**CONTRACT, **change}))


def test_the_estimate_range_is_estimate_s_own_numbers():
    lo, hi = F._estimate_range(18)
    assert f"≈ {lo}–{hi} min" in F.estimate(18) and lo < hi


def test_new_job_reserves_distinct_ids_and_checks_feasibility(tmp_path, live):
    led = F.Ledger(tmp_path / "l.jsonl")
    a = F.new_job(dict(CONTRACT), ledger=led, home=tmp_path, shaper=_ok_shaper)
    b = F.new_job(dict(CONTRACT), ledger=led, home=tmp_path, shaper=lambda ep: (_ for _ in ()).throw(OSError("down")))
    wa, wb = (json.loads((F.job_dir(j, tmp_path) / "meta.json").read_text())["wid"] for j in (a, b))
    assert a != b and wa != wb and int(wa[1:]) >= 6 and int(wb[1:]) == int(wa[1:]) + 1
    st = F.replay(led)
    assert st[a]["state"] == "your go" and st[b]["state"] == "blocked"
    feas = [r for r in led.read() if r["kind"] == "feasibility"]
    assert [f["verdict"] for f in feas] == ["possible", "not_possible"] and feas[0]["estimate_min"] > 0
    with pytest.raises(ValueError):
        F.new_job({**CONTRACT, "endpoint": "/kage/audit"}, ledger=led, home=tmp_path, shaper=_ok_shaper)


def test_recheck_turns_a_blocked_job_around_and_refuses_after_go(tmp_path, live):
    led = F.Ledger(tmp_path / "l.jsonl")
    job = F.new_job(dict(CONTRACT), ledger=led, home=tmp_path, shaper=lambda ep: (_ for _ in ()).throw(OSError("down")))
    assert F.replay(led)[job]["state"] == "blocked"
    assert F.recheck(job, ledger=led, home=tmp_path, shaper=_ok_shaper) is True and F.replay(led)[job]["state"] == "your go"
    F.go(job, ledger=led, home=tmp_path, fixturer=lambda ep: FIXTURE)
    with pytest.raises(ValueError):
        F.recheck(job, ledger=led, home=tmp_path, shaper=_ok_shaper)


def test_job_ids_never_escape_the_jobs_folder(tmp_path):
    for bad in ("../x", "a/../b", "", "A", 7):
        with pytest.raises(ValueError):
            F.job_dir(bad, tmp_path)


# ---------------------------------------------------------------- go and sealing

def test_go_seals_then_queues_round_one(tmp_path, live):
    led, job = _new_and_go(tmp_path, live, batch=2)
    d = F.job_dir(job, tmp_path)
    assert F.replay(led)[job] == {**F.replay(led)[job], "state": "queued", "round": 1}
    assert json.loads((d / "fixture.json").read_text()) == FIXTURE and json.loads((d / "seal.json").read_text())["sealed"]
    with pytest.raises(ValueError):
        F.go(job, ledger=led, home=tmp_path, fixturer=lambda ep: FIXTURE)  # only from your go


@pytest.mark.parametrize("sealer,fixturer,why", [
    (lambda c, f, o: {"sealed": False, "why": ["svg ring: sealed_fail"], "mutants": {}}, lambda ep: FIXTURE, "svg ring"),
    (_sealed, lambda ep: (_ for _ in ()).throw(OSError("refused")), "fixture could not be read"),
])
def test_a_failed_seal_blocks_with_its_reason(tmp_path, live, sealer, fixturer, why):
    led = F.Ledger(tmp_path / "l.jsonl")
    job = F.new_job(dict(CONTRACT), ledger=led, home=tmp_path, shaper=_ok_shaper)
    assert F.seal_job(job, ledger=led, home=tmp_path, sealer=sealer, fixturer=fixturer) is False
    assert F.replay(led)[job]["state"] == "blocked"
    assert why in [r for r in led.read() if r["kind"] == "cant_run"][-1]["reason"]


def test_go_takes_only_a_positive_batch(tmp_path, live):
    led = F.Ledger(tmp_path / "l.jsonl")
    job = F.new_job(dict(CONTRACT), ledger=led, home=tmp_path, shaper=_ok_shaper)
    for bad in (0, -1, "3"):
        with pytest.raises(ValueError):
            F.go(job, ledger=led, batch=bad, home=tmp_path, fixturer=lambda ep: FIXTURE)


# ---------------------------------------------------------------- briefs and rounds

def test_added_briefs_survive_the_batch(tmp_path, live):
    led, job = _new_and_go(tmp_path, live, batch=2)
    assert F.add_brief(job, "  a  haiku ", ledger=led, home=tmp_path) == 1
    assert [b["brief"] for b in F.round_briefs(job, 1, ledger=led, home=tmp_path)] == ["a list", "a ring", "a haiku"]
    led.write("variant_kept", job=job, rnd=1, variant=1, brief="a list", path="p", sha256="s", width=1, notes=[])
    assert F.add_brief(job, "a dial", ledger=led, home=tmp_path) == 2
    with pytest.raises(ValueError):
        F.add_brief(job, "x" * 201, ledger=led, home=tmp_path)


def test_refine_stores_the_next_round_for_the_worker(tmp_path, live):
    led, job = _new_and_go(tmp_path, live)
    v1 = F.job_dir(job, tmp_path) / "r1" / "v1"
    v1.mkdir(parents=True)
    (v1 / "page.html").write_text("PAGE1")
    led.write("variant_kept", job=job, rnd=1, variant=1, brief="a list", path=str(v1 / "orbit.html"), sha256="s",
              width=1, notes=[])
    led.write("state", job=job, rnd=1, to="your pick")
    F.shortlist(led, job, 1, [1])
    F.add_brief(job, "a dial", ledger=led, home=tmp_path)
    assert F.refine_job(job, ledger=led, n_per_base=2, home=tmp_path) == 2
    b = F.round_briefs(job, 2, ledger=led, home=tmp_path)
    assert [x.get("page") for x in b] == ["PAGE1", "PAGE1", None] and b[-1]["brief"] == "a dial"


# ---------------------------------------------------------------- the worker

def test_the_worker_runs_the_oldest_queued_job_with_its_memory(tmp_path, live, monkeypatch):
    calls = []
    monkeypatch.setattr(F, "preflight", lambda **kw: True)
    led, a = _new_and_go(tmp_path, live, batch=1)
    _, b = _new_and_go(tmp_path, live)
    F.propose_lesson("draw every state", home=tmp_path)
    F.accept_lesson(next((tmp_path / "lessons" / "pending").glob("*.md")).stem, home=tmp_path)
    state = F.run_once(ledger=led, cfg={}, home=tmp_path, runner=lambda **kw: calls.append(kw) or {"state": "your pick"})
    assert state == "your pick" and calls[0]["job"] == a and [x["brief"] for x in calls[0]["briefs"]] == ["a list"]
    assert calls[0]["wid"] == json.loads((F.job_dir(a, tmp_path) / "meta.json").read_text())["wid"]
    assert "draw every state" in calls[0]["rulebook"] and len(calls[0]["precedents"]) == 2
    F.cancel(b, ledger=led, home=tmp_path)
    assert F.next_job(led) is None or F.replay(led)[F.next_job(led)]["state"] in F.QUEUED
    assert F.replay(led)[b]["state"] == "cancelled"


def test_owner_controls_act_between_rounds(tmp_path, live):
    led = F.Ledger(tmp_path / "l.jsonl")
    F.owner("stop", home=tmp_path)
    assert F.run_worker(ledger=led, cfg={}, home=tmp_path) == "stopped" and F.owner_action(tmp_path) == "resume"
    F.owner("pause", home=tmp_path)
    slept = []
    F.run_worker(ledger=led, cfg={}, home=tmp_path, sleep=lambda s: slept.append(s) or F.owner("stop", home=tmp_path))
    assert slept == [10]
    with pytest.raises(ValueError):
        F.owner("cancel", home=tmp_path)


def test_stats_counts_the_ledger(tmp_path):
    led = F.Ledger(tmp_path / "l.jsonl")
    led.write("job_created", job="j", title="T")
    for o in ("sealed_fail", "pass"):
        led.write("try_end", job="j", rnd=1, variant=1, attempt=1, outcome=o, defect=None, counts_try=True)
    led.write("variant_kept", job="j", rnd=1, variant=1)
    assert F.stats(led) == {"jobs": 1, "tries": {"sealed_fail": 1, "pass": 1}, "kept": 1, "failed": 0, "corrections": 0}


# ---------------------------------------------------------------- pick, end to end (browser)

def _gen(page):
    def gen(prompt, cfg, on_status=lambda s: None):
        on_status("writing")
        return {"text": page, "counts_try": True, "errors": []}
    return gen


def test_pick_hands_over_exact_bytes_and_goes_live_when_they_land(tmp_path, live, monkeypatch):
    monkeypatch.setattr(F, "preflight", lambda **kw: True)
    monkeypatch.setattr(F, "ModelTurn", lambda ledger, cfg: type("T", (), {"wrap": lambda self, g, **kw: g})())
    led, job = _new_and_go(tmp_path, live, batch=1)
    assert F.run_once(ledger=led, cfg={}, home=tmp_path, gen=_gen(F.known_goods(FIELDS)["html list"])) == "your pick"
    wid = json.loads((F.job_dir(job, tmp_path) / "meta.json").read_text())["wid"]
    arts = F.pick(job, 1, ledger=led, home=tmp_path)["artifacts"]
    diff, row, brief = (open(a).read() for a in arts)
    assert f"/* WIDGET-{wid}-START */" in diff and f"| {wid} | PROVS |" in row and "'provs'" in brief
    assert F.replay(led)[job]["state"] == "handed over"
    assert [p["verdict"] for p in F.precedents(tmp_path) if p["id"].startswith(job)] == ["picked"]
    assert F.check_live(led, home=tmp_path) == []
    cand = (F.job_dir(job, tmp_path) / "r1" / "v1" / "orbit.html").read_text()
    blk = F._block_of(cand, wid)
    live.write_text(cand.replace(blk, blk.replace("kage.onData", "kage.onData ", 1)))  # applied, then edited
    assert F.check_live(led, home=tmp_path) == [] and F.replay(led)[job]["state"] == "handed over"
    live.write_text(cand)  # Chirag applied the diff as handed over
    assert F.check_live(led, home=tmp_path) == [job] and F.replay(led)[job]["state"] == "live"


def test_pick_refuses_when_either_file_moved(tmp_path, live, monkeypatch):
    monkeypatch.setattr(F, "preflight", lambda **kw: True)
    monkeypatch.setattr(F, "ModelTurn", lambda ledger, cfg: type("T", (), {"wrap": lambda self, g, **kw: g})())
    led, job = _new_and_go(tmp_path, live, batch=1)
    F.run_once(ledger=led, cfg={}, home=tmp_path, gen=_gen(F.known_goods(FIELDS)["html list"]))
    wc = F.job_dir(job, tmp_path) / "r1" / "v1" / "orbit.html"
    good_wc, good_live = wc.read_text(), live.read_text()
    wc.write_text(good_wc + "\n<!-- edited -->")
    with pytest.raises(ValueError, match="working copy changed"):
        F.pick(job, 1, ledger=led, home=tmp_path)
    wc.write_text(good_wc)
    live.write_text(good_live + "\n")
    with pytest.raises(ValueError, match="live orbit.html changed"):
        F.pick(job, 1, ledger=led, home=tmp_path)
    with pytest.raises(ValueError, match="was not kept"):
        live.write_text(good_live)
        F.pick(job, 9, ledger=led, home=tmp_path)
    assert F.replay(led)[job]["state"] == "your pick"

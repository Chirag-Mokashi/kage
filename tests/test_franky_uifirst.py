"""Cycle 90 S1b: the UI is decided first. go reads the fixture and queues without sealing, each
try still runs the data test unsealed, a refine round is the latest version plus taste
alternates, and Chirag's pick queues the backend (seal, sealed test, diff) for the worker."""
import json

import pytest
from test_franky_jobs import CONTRACT, FIELDS, FIXTURE, _gen, _ok_shaper, _sealed, live  # noqa: F401

from kage import franky as F

pytestmark = pytest.mark.usefixtures("live")  # copies of the live orbit.html and registry

MENU_CONTRACT = {k: v for k, v in CONTRACT.items() if k != "variant_briefs"}


def _job(tmp_path, contract=CONTRACT, batch=None):
    led = F.Ledger(tmp_path / "l.jsonl")
    job = F.new_job(dict(contract), ledger=led, home=tmp_path, shaper=_ok_shaper)
    assert F.go(job, ledger=led, batch=batch, home=tmp_path, fixturer=lambda ep: FIXTURE) is True
    return led, job


def _no_model_gate(monkeypatch):
    monkeypatch.setattr(F, "preflight", lambda **kw: True)
    monkeypatch.setattr(F, "ModelTurn", lambda ledger, cfg: type("T", (), {"wrap": lambda self, g, **kw: g})())
    # a failed try writes correction notes into the memory store; these tests are about the flow
    monkeypatch.setattr(F, "record_corrections", lambda ledger, job, **kw: [])


def test_go_reads_the_fixture_and_queues_four_tastes_without_sealing(tmp_path):
    led, job = _job(tmp_path, MENU_CONTRACT)
    d = F.job_dir(job, tmp_path)
    assert json.loads((d / "fixture.json").read_text()) == FIXTURE and not (d / "seal.json").exists()
    assert not any(r["kind"] == "sealed" for r in led.read()) and F._ui_phase(led, job)
    assert F.replay(led)[job] == {"state": "queued", "round": 1, "interrupted": []}
    assert [b["brief"] for b in F.round_briefs(job, 1, ledger=led, home=tmp_path)] == [
        "a list", "one plain sentence", "glyphs only", "a tile grid"]


def test_go_blocks_when_the_endpoint_cannot_be_read(tmp_path):
    led = F.Ledger(tmp_path / "l.jsonl")
    job = F.new_job(dict(CONTRACT), ledger=led, home=tmp_path, shaper=_ok_shaper)
    assert F.go(job, ledger=led, home=tmp_path, fixturer=lambda ep: (_ for _ in ()).throw(OSError("refused"))) is False
    assert F.replay(led)[job]["state"] == "blocked"
    assert "fixture could not be read" in [r for r in led.read() if r["kind"] == "cant_run"][-1]["reason"]


def test_the_data_test_still_rejects_an_unsealed_variant(tmp_path, monkeypatch):
    _no_model_gate(monkeypatch)
    led, _job_id = _job(tmp_path, batch=1)
    bad = next(iter(F.page_mutants(FIELDS).values()))
    assert F.run_once(ledger=led, cfg={}, home=tmp_path, gen=_gen(bad)) == "gave up"
    assert {r["outcome"] for r in led.read() if r["kind"] == "try_end"} == {"sealed_fail"}


def test_a_pick_is_the_decision_and_the_worker_seals_then_hands_over(tmp_path, monkeypatch):
    _no_model_gate(monkeypatch)
    led, job = _job(tmp_path, batch=1)
    assert F.run_once(ledger=led, cfg={}, home=tmp_path, gen=_gen(F.known_goods(FIELDS)["html list"])) == "your pick"
    assert F.pick(job, 1, ledger=led, home=tmp_path) == {"artifacts": [], "queued": True}
    assert F.replay(led)[job]["state"] == "queued" and not (F.job_dir(job, tmp_path) / "pick").exists()
    assert not any(r["kind"] == "sealed" for r in led.read())
    seen = []
    assert F.run_once(ledger=led, cfg={}, home=tmp_path,
                      sealer=lambda c, fx, o: seen.append(fx) or _sealed(c, fx, o)) == "handed over"
    assert seen == [FIXTURE]  # sealed against the fixture the UI was drawn on
    kinds = [r["kind"] for r in led.read()]
    assert kinds.index("decided") < kinds.index("sealed") < kinds.index("picked")
    assert (F.job_dir(job, tmp_path) / "pick" / "orbit.diff").exists()
    assert F._pending_decision(led, job) is None and F.run_once(ledger=led, cfg={}, home=tmp_path) is None


def test_a_failed_seal_after_the_pick_blocks_and_hands_nothing_over(tmp_path, monkeypatch):
    _no_model_gate(monkeypatch)
    led, job = _job(tmp_path, batch=1)
    F.run_once(ledger=led, cfg={}, home=tmp_path, gen=_gen(F.known_goods(FIELDS)["html list"]))
    F.pick(job, 1, ledger=led, home=tmp_path)
    assert F.run_once(ledger=led, cfg={}, home=tmp_path,
                      sealer=lambda c, fx, o: {"sealed": False, "why": ["list: sealed_fail"], "mutants": {}}) == "blocked"
    assert F.replay(led)[job]["state"] == "blocked" and "picked" not in [r["kind"] for r in led.read()]


def test_a_ui_phase_pick_refuses_a_variant_that_was_not_kept(tmp_path, monkeypatch):
    _no_model_gate(monkeypatch)
    led, job = _job(tmp_path, batch=1)
    F.run_once(ledger=led, cfg={}, home=tmp_path, gen=_gen(F.known_goods(FIELDS)["html list"]))
    with pytest.raises(ValueError, match="was not kept"):
        F.pick(job, 9, ledger=led, home=tmp_path)
    assert F.replay(led)[job]["state"] == "your pick" and F._pending_decision(led, job) is None


def test_a_restart_mid_seal_after_a_pick_queues_the_job_again(tmp_path):
    led = F.Ledger(tmp_path / "l.jsonl")
    led.write("decided", job="j", rnd=1, variant=2, by="chirag")
    led.write("state", job="j", to="sealing")
    led.write("state", job="k", to="sealing")  # sealing at go, no pick: listed to re-run, as before
    out = F.recover(led)
    assert out["jobs"]["j"]["state"] == "next up" and out["rerun"] == ["k"]


def test_a_refine_in_the_ui_phase_is_the_note_applied_plus_taste_alternates(tmp_path):
    led, job = _job(tmp_path)
    wc = F.job_dir(job, tmp_path) / "r1" / "v1"
    wc.mkdir(parents=True)
    (wc / "page.html").write_text("<p>BASE-PAGE</p>")
    led.write("variant_kept", job=job, rnd=1, variant=1, brief="a list", path=str(wc / "orbit.html"),
              sha256="x", width=280, notes=[])
    led.write("state", job=job, rnd=1, to="your pick")
    F.shortlist(led, job, 1, [1])
    for bad in ("   ", "x" * 301):
        with pytest.raises(ValueError, match="a note"):
            F.refine_job(job, ledger=led, note=bad, home=tmp_path)
    assert F.refine_job(job, ledger=led, note="  make the   numbers bigger ", home=tmp_path) == 2
    b = F.round_briefs(job, 2, ledger=led, home=tmp_path)
    assert [x.get("role") for x in b] == ["latest", None, None, None]
    assert b[0]["brief"].endswith("make the numbers bigger") and all(x["page"] == "<p>BASE-PAGE</p>" for x in b)
    assert all(F.UI_AXIS in x["brief"] for x in b[1:])


def test_the_gallery_leads_with_the_latest_version(tmp_path):
    res = [{"k": 1, "brief": "alt", "outcome": "pass", "role": None},
           {"k": 2, "brief": "note applied", "outcome": "pass", "role": "latest"}]
    doc = F.write_gallery(tmp_path, "j", 2, res).read_text()
    assert doc.index("r2·v2 · latest") < doc.index("r2·v1")


# ---------------------------------------------------------------- the cold review's findings (2026-11-23)

def _decided(tmp_path, monkeypatch):
    """A UI-phase job with v1 kept and picked: the decision is pending, nothing is sealed."""
    _no_model_gate(monkeypatch)
    led, job = _job(tmp_path, batch=1)
    assert F.run_once(ledger=led, cfg={}, home=tmp_path, gen=_gen(F.known_goods(FIELDS)["html list"])) == "your pick"
    F.pick(job, 1, ledger=led, home=tmp_path)
    return led, job


def test_a_sealed_job_whose_seal_file_is_gone_stops_instead_of_running_unsealed(tmp_path, monkeypatch):
    _no_model_gate(monkeypatch)
    led, job = _job(tmp_path, batch=1)
    assert F.seal_job(job, ledger=led, home=tmp_path, sealer=_sealed, fixturer=lambda ep: FIXTURE)
    (F.job_dir(job, tmp_path) / "seal.json").unlink()
    assert F.run_once(ledger=led, cfg={}, home=tmp_path, gen=_gen(F.known_goods(FIELDS)["html list"])) == "blocked"
    assert "sealed test changed" in [r for r in led.read() if r["kind"] == "cant_run"][-1]["reason"]
    assert not any(r["kind"] == "variant_kept" for r in led.read())


def test_a_hand_over_that_can_never_pass_gives_the_pick_back(tmp_path, monkeypatch):
    led, job = _decided(tmp_path, monkeypatch)
    live_orbit = F._live()[0]
    live_orbit.write_text(live_orbit.read_text() + "\n<!-- moved -->")
    assert F.run_once(ledger=led, cfg={}, home=tmp_path, sealer=_sealed) == "your pick"
    assert F.replay(led)[job]["state"] == "your pick" and F._pending_decision(led, job) is None
    assert [r["variant"] for r in led.read() if r["kind"] == "decision_failed"] == [1]
    assert "picked" not in [r["kind"] for r in led.read()]


def test_a_contracts_own_briefs_all_run_only_the_menu_is_cut_to_four(tmp_path):
    led, job = _job(tmp_path, {**CONTRACT, "variant_briefs": [f"b{i}" for i in range(6)]})
    assert len(F.round_briefs(job, 1, ledger=led, home=tmp_path)) == 6
    led2, job2 = _job(tmp_path / "m", MENU_CONTRACT)
    assert len(F.round_briefs(job2, 1, ledger=led2, home=tmp_path / "m")) == F.UI_BATCH


def test_a_spec_job_refines_on_the_ladder_not_on_taste(tmp_path):
    led, job = _job(tmp_path, {**CONTRACT, "spec": "<p>APPROVED</p>"})
    wc = F.job_dir(job, tmp_path) / "r1" / "v1"
    wc.mkdir(parents=True)
    (wc / "page.html").write_text("<p>BUILT</p>")
    led.write("variant_kept", job=job, rnd=1, variant=1, brief="spec", path=str(wc / "orbit.html"),
              sha256="x", width=280, notes=[])
    led.write("state", job=job, rnd=1, to="your pick")
    F.shortlist(led, job, 1, [1])
    F.refine_job(job, ledger=led, note="tighter", home=tmp_path)
    b = F.round_briefs(job, 2, ledger=led, home=tmp_path)
    assert b[0]["role"] == "latest" and not any(F.UI_AXIS in x["brief"] for x in b)
    assert all(F.next_axis(CONTRACT, 1) in x["brief"] for x in b[1:])


def test_the_decided_variant_cannot_be_rejected_alone(tmp_path, monkeypatch):
    led, job = _decided(tmp_path, monkeypatch)
    led.write("state", job=job, rnd=1, to="your pick")  # reject reads the round, not the state
    with pytest.raises(ValueError, match="decided pick"):
        F.reject(job, 1, ledger=led, home=tmp_path)
    F.reject(job, ledger=led, home=tmp_path)
    assert F._pending_decision(led, job) is None


def test_sealing_after_the_pick_blocks_when_the_graded_fixture_is_gone(tmp_path, monkeypatch):
    led, job = _decided(tmp_path, monkeypatch)
    (F.job_dir(job, tmp_path) / "fixture.json").unlink()
    seen = []
    assert F.run_once(ledger=led, cfg={}, home=tmp_path, sealer=lambda *a: seen.append(a) or _sealed(*a)) == "blocked"
    assert seen == [] and "missing or unreadable" in [r for r in led.read() if r["kind"] == "cant_run"][-1]["reason"]

"""S8b: a job built to an approved design (spec), the refine cap, and the early stop on a
repeated defect. No model and no browser: the pieces are driven directly."""
import json

import pytest

from kage import franky as F


def _job(tmp_path, contract, rnd, state="your pick"):
    led = F.Ledger(tmp_path / "ledger.jsonl")
    d = F.job_dir("j", tmp_path)
    d.mkdir(parents=True, exist_ok=True)
    (d / "contract.json").write_text(json.dumps(contract))
    led.write("job_created", job="j")
    led.write("state", job="j", rnd=rnd, to=state)
    return led, d


def _kept_and_shortlisted(led, d, rnd):
    wc = d / f"r{rnd}" / "v1"
    wc.mkdir(parents=True)
    (wc / "page.html").write_text("<div>kept</div>")
    led.write("variant_kept", job="j", rnd=rnd, variant=1, brief="b", path=str(wc / "w.html"),
              sha256="s", width=100, notes=[])
    led.write("shortlisted", job="j", rnd=rnd, variants=[1])


def test_a_spec_builds_that_design():
    """Every round-1 brief starts from the spec page; one copy by default (the build follows the
    approved design, so copies give no choice); spec_variants sets how many, bad values give 1."""
    b = F.round1_briefs({"spec": "<div>SPEC</div>"})
    assert len(b) == 1 and b[0]["page"] == "<div>SPEC</div>" and b[0]["base"] == "spec"
    assert b[0]["brief"] == F.SPEC_BRIEF
    assert len(F.round1_briefs({"spec": "s", "spec_variants": 4})) == 4
    for bad in (True, 0, 13, "3", None):
        assert len(F.round1_briefs({"spec": "s", "spec_variants": bad})) == 1


@pytest.mark.parametrize("outcomes,briefs,want_runs,want_state", [
    (["pass"], [{"brief": "b", "base": "spec", "page": "p"}], 1, "your pick"),
    (["failed", "pass"], [{"brief": "b", "base": "spec", "page": "p"}], 2, "your pick"),
    (["failed", "failed", "pass"], [{"brief": "b", "base": "spec", "page": "p"}], 2, "gave up"),
    (["failed", "failed", "pass"], [{"brief": "a"}, {"brief": "b"}], 2, "gave up"),
])
def test_a_spec_job_that_gives_up_gets_one_fresh_attempt(tmp_path, monkeypatch, outcomes, briefs, want_runs, want_state):
    """One copy of the approved design, and one fresh attempt only if it gives up: never a third,
    and a job without a spec runs exactly its own briefs."""
    calls = []

    def fake(**kw):
        calls.append(kw["k"])
        return {"outcome": outcomes[len(calls) - 1], "defect": "d", "path": "x", "sha256": "s", "width": 1, "notes": []}
    monkeypatch.setattr(F, "run_variant", fake)
    monkeypatch.setattr(F, "write_gallery", lambda *a, **k: tmp_path / "g.html")
    r = F.run_round(job="j", rnd=1, briefs=briefs, ledger=F.Ledger(tmp_path / "l.jsonl"), root=tmp_path)
    assert (len(calls), r["state"]) == (want_runs, want_state)


def test_a_resumed_round_keeps_what_it_finished(tmp_path, monkeypatch):
    """A stuck round resumed: v1 kept and v2 failed are carried into the gallery, only v3 calls
    the model, and a brief that changed since is run again. The CLI resumes only a stuck job."""
    from typer.testing import CliRunner

    from kage.cli.commands.franky import _franky_app
    monkeypatch.setenv("KAGE_HOME", str(tmp_path))
    led = F.Ledger()
    led.write("job_created", job="j")
    led.write("variant_kept", job="j", rnd=1, variant=1, brief="a", path="p1", sha256="s1", width=1, notes=[])
    led.write("variant_failed", job="j", rnd=1, variant=2, brief="b", last_defect="bad", repeated=False)
    led.write("variant_failed", job="j", rnd=1, variant=3, brief="old", last_defect="x", repeated=False)
    led.write("state", job="j", rnd=1, to="stuck")
    calls = []

    def fake(**kw):
        calls.append(kw["k"])
        return {"outcome": "pass", "path": "p3", "sha256": "s3", "width": 1, "notes": []}
    monkeypatch.setattr(F, "run_variant", fake)
    seen = {}
    monkeypatch.setattr(F, "write_gallery", lambda rdir, job, rnd, results: seen.update(r=results) or tmp_path)

    run = CliRunner().invoke
    assert run(_franky_app, ["resume", "j"]).exit_code == 0
    assert F.replay(led)["j"]["state"] == "next up"
    assert run(_franky_app, ["resume", "j"]).exit_code == 1          # next up is not stuck
    r = F.run_round(job="j", rnd=1, briefs=[{"brief": "a"}, {"brief": "b"}, {"brief": "c"}], ledger=led, root=tmp_path)
    assert calls == [3] and r["state"] == "your pick"
    assert [(x["k"], x["outcome"], x.get("sha256"), x.get("defect")) for x in seen["r"]] == [
        (1, "pass", "s1", None), (2, "failed", None, "bad"), (3, "pass", "s3", None)]
    led.write("state", job="j", rnd=1, to="blocked")
    assert run(_franky_app, ["resume", "j"]).exit_code == 1


def test_a_blank_spec_is_no_spec():
    """A blank or non-string spec falls back to the contract's briefs, with no base page."""
    for spec in ("  ", 7, None):
        b = F.round1_briefs({"spec": spec, "variant_briefs": ["one", "two", "three"]})
        assert [x["brief"] for x in b] == ["one", "two", "three"] and all("page" not in x for x in b)


def test_a_spec_job_stops_refining_after_two_rounds(tmp_path):
    """Round 3 of a spec job can't be refined; round 3 of an ordinary job can."""
    led, d = _job(tmp_path, {"spec": "<div>S</div>"}, rnd=3)
    _kept_and_shortlisted(led, d, 3)
    with pytest.raises(ValueError, match="at most 2 refine rounds"):
        F.refine_job("j", ledger=led, home=tmp_path)

    plain = tmp_path / "plain"
    led2, d2 = _job(plain, {}, rnd=3)
    _kept_and_shortlisted(led2, d2, 3)
    assert F.refine_job("j", ledger=led2, home=plain) == 4


def test_a_spec_job_refines_within_the_cap(tmp_path):
    """Round 2 of a spec job still refines, into round 3."""
    led, d = _job(tmp_path, {"spec": "<div>S</div>"}, rnd=2)
    _kept_and_shortlisted(led, d, 2)
    assert F.refine_job("j", ledger=led, home=tmp_path) == 3


def test_an_added_brief_in_a_spec_job_starts_from_the_spec(tmp_path):
    """A brief Chirag adds carries the spec page; in an ordinary job it carries none."""
    led, _ = _job(tmp_path, {"spec": "<div>S</div>"}, rnd=1, state="queued")
    led.write("brief_added", job="j", for_round=1, text="ADDED")
    added = [b for b in F.round_briefs("j", 1, ledger=led, home=tmp_path) if b["brief"] == "ADDED"]
    assert added == [{"brief": "ADDED", "base": "spec", "page": "<div>S</div>"}]

    plain = tmp_path / "plain"
    led2, _ = _job(plain, {"variant_briefs": ["one"]}, rnd=1, state="queued")
    led2.write("brief_added", job="j", for_round=1, text="ADDED")
    assert F.round_briefs("j", 1, ledger=led2, home=plain)[-1] == {"brief": "ADDED"}


def _scripted(defects):
    calls = []

    def fake(**kw):
        calls.append(kw)
        return {"outcome": "sealed_fail", "counts_try": True, "defect": defects[len(calls) - 1],
                "page": "p", "path": "x", "sha256": "s", "width": 1, "notes": []}
    return fake, calls


@pytest.mark.parametrize("defects,tries,repeated", [
    (["same"] * 5, 2, True),
    (["a", "b", "b", "c", "d"], 3, True),
    (["a", "b", "c", "d", "e"], 5, False),
])
def test_a_repeated_defect_stops_the_variant(tmp_path, monkeypatch, defects, tries, repeated):
    """The same defect twice in a row ends the variant and says so; distinct defects spend every try."""
    fake, calls = _scripted(defects)
    monkeypatch.setattr(F, "try_variant", fake)
    led = F.Ledger(tmp_path / "l.jsonl")
    r = F.run_variant(job="j", rnd=1, k=1, brief="b", ledger=led)
    assert r["outcome"] == "failed" and len(calls) == tries
    assert [x["repeated"] for x in led.read() if x["kind"] == "variant_failed"] == [repeated]

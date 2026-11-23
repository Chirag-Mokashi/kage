import re
import struct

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


def _kw(tmp_path, gen):
    orbit, reg = ORBIT.read_text(), REGISTRY.read_text()
    env = F.sandbox_env(tmp_path / "sandbox")
    return {"contract": CONTRACT, "fixture": FIXTURE, "seal_record": {"sealed": True, "sha256": F._test_hash(CONTRACT)},
            "orbit_src": orbit, "registry_src": reg, "env": env, "cfg": {}, "wid": F.next_widget_id(orbit, reg),
            "gen": gen}


# ---------------------------------------------------------------- fast, no browser

def test_round_one_is_the_whole_menu_unless_the_contract_names_briefs():
    """No pruning: all 18 menu briefs, or the contract's own, plus whatever Chirag added."""
    assert len(F.round1_briefs({})) == 18 and F.round1_briefs({}, ["a haiku"])[-1] == {"brief": "a haiku"}
    assert F.round1_briefs({"variant_briefs": ["x", "y"]}) == [{"brief": "x"}, {"brief": "y"}]


@pytest.mark.parametrize("rnd,ladder,want", [(1, None, "arrangement or density"),
                                             (2, None, "minor changes: spacing, emphasis or wording"),
                                             (9, None, "minor changes: spacing, emphasis or wording"),
                                             (1, ["type", "colour"], "colour")])
def test_each_refine_steps_one_rung_down_the_ladder_and_stays_on_the_last(rnd, ladder, want):
    assert F.next_axis({"axis_ladder": ladder} if ladder else {}, rnd) == want


def _scripted(outcomes, calls):
    def fake(**kw):
        calls.append(kw)
        o = outcomes[len(calls) - 1]
        return {"outcome": o, "counts_try": True, "defect": f"d{len(calls)}", "page": "p", "notes": []}
    return fake


@pytest.mark.parametrize("outcomes,state,n", [(["pass", "failed"], "your pick", 2), (["failed", "failed"], "gave up", 2),
                                              (["cant_run", "pass"], "blocked", 1), (["pass", "stuck"], "stuck", 2)])
def test_a_round_ends_on_whether_anything_was_kept(tmp_path, monkeypatch, outcomes, state, n):
    """Kept at least one -> your pick; none -> gave up; a harness problem or a stuck model ends it early, with no gallery."""
    calls = []
    monkeypatch.setattr(F, "run_variant", _scripted(outcomes, calls))
    led = F.Ledger(tmp_path / "l.jsonl")
    r = F.run_round(job="j", rnd=1, briefs=[{"brief": "a"}, {"brief": "b"}], ledger=led, root=tmp_path)
    assert r["state"] == state and len(calls) == n
    assert [x["to"] for x in led.read() if x["kind"] == "state"][-1] == state
    assert (tmp_path / "r1" / "gallery.html").exists() == (state in ("your pick", "gave up"))
    assert [c["wc"] for c in calls] == [tmp_path / "r1" / f"v{i}" for i in range(1, n + 1)]


def test_the_gallery_escapes_everything_and_ranks_nothing(tmp_path):
    """Briefs and defects are text; failed variants sit at the bottom with their last defect."""
    res = [{"k": 1, "brief": "<script>alert(1)</script>", "outcome": "pass", "notes": ["<b>note</b>"]},
           {"k": 2, "brief": "dial", "outcome": "failed", "defect": "loading first: <img onerror=x>"}]
    doc = F.write_gallery(tmp_path, "j", 1, res).read_text()
    assert "<script>alert" not in doc and "&lt;script&gt;" in doc and "<img onerror" not in doc
    assert "<b>note" not in doc and "&lt;b&gt;note" in doc
    assert doc.index("r1·v1") < doc.index("Spent every try") < doc.index("r1·v2")
    assert doc.count("<i>no screenshot</i>") == 3
    assert not re.search(r"\b(best|recommended|score|ranked|rank)\b", doc.lower())


def _kept(led, *ks):
    for k in ks:
        led.write("variant_kept", job="j", rnd=1, variant=k, brief=f"brief {k}", path=f"/nowhere/v{k}/orbit.html",
                  sha256="s", width=100, notes=[])


def test_a_shortlist_names_only_kept_variants(tmp_path):
    led = F.Ledger(tmp_path / "l.jsonl")
    _kept(led, 1, 3)
    assert F.shortlist(led, "j", 1, [3, 1, 3]) == [1, 3]
    for bad in ([2], []):
        with pytest.raises(ValueError):
            F.shortlist(led, "j", 1, bad)


def test_refine_makes_n_edits_of_each_base_carrying_its_page(tmp_path):
    led = F.Ledger(tmp_path / "l.jsonl")
    for k in (1, 3):
        (tmp_path / f"v{k}").mkdir()
        (tmp_path / f"v{k}" / "page.html").write_text(f"PAGE{k}")
        led.write("variant_kept", job="j", rnd=1, variant=k, brief=f"brief {k}", path=str(tmp_path / f"v{k}" / "orbit.html"),
                  sha256="s", width=100, notes=[])
    with pytest.raises(ValueError):
        F.refine(led, "j", 1, CONTRACT)
    F.shortlist(led, "j", 1, [1, 3])
    b = F.refine(led, "j", 1, CONTRACT, n_per_base=2)
    assert [(x["base"], x["page"]) for x in b] == [("r1·v1", "PAGE1")] * 2 + [("r1·v3", "PAGE3")] * 2
    assert all("arrangement or density" in x["brief"] for x in b) and "edit 2 of 2" in b[1]["brief"]
    recs = led.read()
    assert recs[-2]["kind"] == "refined" and recs[-2]["next_axis"] == "arrangement or density"
    assert recs[-1] == {**recs[-1], "kind": "state", "round": 2, "to": "queued"}


# ---------------------------------------------------------------- browser

def _png_size(p):
    head = p.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", head[16:24])


def test_two_rounds_end_to_end(tmp_path):
    """Round 1 keeps two variants with three screenshots each; round 2 refines one, and its
    first prompt carries the base page so the model edits instead of starting over."""
    prompts = []
    goods = F.known_goods(FIELDS)
    pages = {"a list": goods["html list"], "a ring": goods["svg ring"]}

    def gen(prompt, cfg, on_status=lambda s: None):
        prompts.append(prompt)
        on_status("writing")
        brief = prompt.split("This variant's brief: ", 1)[1].split("\n", 1)[0]
        return {"text": pages.get(brief, goods["html list"]), "counts_try": True, "errors": []}

    led = F.Ledger(tmp_path / "l.jsonl")
    kw = _kw(tmp_path, gen)
    r1 = F.run_round(job="j", rnd=1, briefs=[{"brief": "a list"}, {"brief": "a ring"}], ledger=led, root=tmp_path / "jobs/j", **kw)
    assert r1["state"] == "your pick" and [x["outcome"] for x in r1["results"]] == ["pass", "pass"]
    for k in (1, 2):
        shots = tmp_path / "jobs/j/r1" / f"v{k}" / "shots"
        sizes = {st: _png_size(shots / f"{st}.png") for st in ("data", "empty", "failed")}
        assert all(w >= 1 and h >= 16 for w, h in sizes.values())
        assert len({(shots / f"{st}.png").read_bytes() for st in sizes}) >= 2  # states differ: not one blank frame
    doc = (tmp_path / "jobs/j/r1/gallery.html").read_text()
    assert doc.count("<img ") == 6 and "no screenshot" not in doc

    F.shortlist(led, "j", 1, [2])
    briefs = F.refine(led, "j", 1, CONTRACT, n_per_base=1)
    n = len(prompts)
    r2 = F.run_round(job="j", rnd=2, briefs=briefs, ledger=led, root=tmp_path / "jobs/j", **kw)
    assert r2["state"] == "your pick"
    assert "Your previous page:\n" + goods["svg ring"] in prompts[n] and "Fix exactly this" not in prompts[n]
    assert "from r1·v2" in (tmp_path / "jobs/j/r2/gallery.html").read_text()

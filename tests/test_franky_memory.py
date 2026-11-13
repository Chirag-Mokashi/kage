import json
import sqlite3

import pytest

from kage import franky as F
from kage.widget_gate import ORBIT, REGISTRY

LIST2 = [{"path": "[].provider", "type": "string"}, {"path": "[].models.[].m", "type": "string", "may_be_empty": True},
         {"path": "[].models.[].total", "type": "number", "may_be_empty": True}]
TODO2 = [{"path": "todos.[].text", "type": "string"}, {"path": "todos.[].date", "type": "string", "nullable": True}]


# ---------------------------------------------------------------- the rulebook

def test_a_lesson_reaches_the_rulebook_only_when_accepted(tmp_path):
    assert F.read_rulebook(tmp_path) == ""
    lid = F.propose_lesson("  Draw every\nstate, including   failed.  ", home=tmp_path)
    assert F.read_rulebook(tmp_path) == "" and (tmp_path / "lessons/pending" / f"{lid}.md").exists()
    assert F.accept_lesson(lid, home=tmp_path) == "Draw every state, including failed."
    assert F.read_rulebook(tmp_path) == "- Draw every state, including failed.\n"
    assert (tmp_path / "lessons/accepted" / f"{lid}.md").exists() and not (tmp_path / "lessons/pending" / f"{lid}.md").exists()
    with pytest.raises(ValueError):
        F.accept_lesson(lid, home=tmp_path)  # once only
    assert F.read_rulebook(tmp_path).count("- ") == 1


@pytest.mark.parametrize("text", ["", "   ", "x" * (F.LESSON_MAX + 1)])
def test_a_lesson_is_one_line_of_bounded_length(tmp_path, text):
    with pytest.raises(ValueError):
        F.propose_lesson(text, home=tmp_path)


@pytest.mark.parametrize("lid", ["../rulebook", "20261113T010101-abcdef/../../x", "x"])
def test_accept_takes_only_a_lesson_id(tmp_path, lid):
    with pytest.raises(ValueError):
        F.accept_lesson(lid, home=tmp_path)


def test_accept_cannot_reach_a_file_outside_the_staged_lessons(tmp_path):
    """A traversal to a file that does exist must not land it in the rulebook."""
    (tmp_path / "lessons/pending").mkdir(parents=True)
    (tmp_path / "notes.md").write_text("not a lesson")
    with pytest.raises(ValueError):
        F.accept_lesson("../../notes", home=tmp_path)
    assert F.read_rulebook(tmp_path) == "" and (tmp_path / "notes.md").exists()


# ---------------------------------------------------------------- precedents

def test_the_first_read_seeds_w1_and_w4_and_later_reads_keep_what_is_there(tmp_path):
    ps = F.precedents(tmp_path)
    assert sorted(p["id"] for p in ps) == ["w1", "w4"] and all(p["verdict"] == "seed" for p in ps)
    (tmp_path / "precedents/w1.json").unlink()
    (tmp_path / "precedents/junk.json").write_text("{not json")
    (tmp_path / "precedents/odd.json").write_text(json.dumps({"page": 3}))
    assert [p["id"] for p in F.precedents(tmp_path)] == ["w4"]  # no re-seeding, junk skipped


def test_save_precedent_writes_picks_and_rejects_and_nothing_else(tmp_path):
    F.save_precedent("j1-r1-v2", page="<p>", contract={"fields": LIST2}, verdict="picked", reason="clear", home=tmp_path)
    p = json.loads((tmp_path / "precedents/j1-r1-v2.json").read_text())
    assert p == {"id": "j1-r1-v2", "verdict": "picked", "reason": "clear", "contract": {"fields": LIST2}, "page": "<p>"}
    for pid, verdict in (("j1", "seed"), ("../x", "picked"), ("A", "picked")):
        with pytest.raises(ValueError):
            F.save_precedent(pid, page="", contract={}, verdict=verdict, reason="", home=tmp_path)


def test_precedents_are_chosen_by_field_types_and_rejects_never_teach():
    def p(pid, fields, verdict="seed"):
        return {"id": pid, "verdict": verdict, "contract": {"fields": fields}, "page": pid}
    items = [p("w1", TODO2), p("w4", LIST2), p("bad", LIST2, "rejected"), p("num", [{"path": "n", "type": "number"}], "picked")]
    assert F.pick_precedents(LIST2, items) == ["w4", "w1"]
    assert F.pick_precedents([{"path": "a.[].b", "type": "string"}], items, n=1) == ["w1"]
    assert F.pick_precedents([{"path": "n", "type": "number"}], items, n=1) == ["num"]
    assert F.pick_precedents(LIST2, list(reversed(items))) == ["w4", "w1"]  # order-free
    wide = p("a-wide", LIST2 + [{"path": "x", "type": "bool"}], "picked")  # same overlap, one extra field
    assert F.pick_precedents(LIST2, [wide, *items], n=2) == ["w4", "a-wide"]


def test_the_prompt_carries_rulebook_then_precedents_then_contract(tmp_path):
    prompts = []

    def gen(prompt, cfg, on_status=lambda s: None):
        prompts.append(prompt)
        return {"text": "<p>no script</p>", "counts_try": True}
    contract = {"title": "T", "kind": "t", "endpoint": "/kage/limits", "fields": LIST2}
    F.try_variant(job="j", rnd=1, k=1, attempt=1, contract=contract, fixture={}, seal_record={}, orbit_src="",
                  registry_src="", brief="b", wc=tmp_path, env={}, cfg={}, ledger=F.Ledger(tmp_path / "l.jsonl"),
                  wid="w6", gen=gen, rulebook="- RULE-ONE", precedents=["PAGE-A", "PAGE-B"])
    s = prompts[0]
    assert s.index("RULE-ONE") < s.index("PAGE-A") < s.index("PAGE-B") < s.index("The contract:")


# ---------------------------------------------------------------- corrections

def _ledger(tmp_path):
    led = F.Ledger(tmp_path / "l.jsonl")
    for t, outcome, defect in ((1, "sealed_fail", "loading first: never set"), (2, "shape_fail", "no <script>"),
                               (3, "error", "interrupted by a restart"), (4, "safety_fail", None), (5, "pass", None)):
        led.write("try_end", job="j", rnd=1, variant=2, attempt=t, outcome=outcome, defect=defect, counts_try=True)
    led.write("try_end", job="other", rnd=1, variant=1, attempt=1, outcome="sealed_fail", defect="x", counts_try=True)
    led.write("variant_kept", job="j", rnd=1, variant=2, brief="a ring", path="p", sha256="s", width=1, notes=[])
    return led


def test_each_failed_try_with_a_defect_becomes_one_note_once(tmp_path):
    calls = []

    def save(text, **kw):
        calls.append((text, kw))
        return f"m{len(calls)}"
    led = _ledger(tmp_path)
    assert F.record_corrections(led, "j", save=save) == ["m1", "m2"]
    assert all(kw == {"project": "franky-corrections", "identities": ["franky"], "source": "franky", "embed": False}
               for _t, kw in calls)
    assert "r1·v2 try 1" in calls[0][0] and "loading first: never set" in calls[0][0] and "Brief: a ring." in calls[0][0]
    assert "Correction log" in calls[1][0] and "shape_fail: no <script>" in calls[1][0]
    assert F.record_corrections(led, "j", save=save) == [] and len(calls) == 2
    assert [r["mem_id"] for r in led.read() if r["kind"] == "correction"] == ["m1", "m2"]


def test_corrections_land_in_identity_franky_waiting_to_be_embedded(tmp_path, webapi_home):
    """Real notes._save against a real init_schema() database (REAL-SCHEMA TEST RULE)."""
    led = _ledger(tmp_path)
    ids = F.record_corrections(led, "j")
    conn = sqlite3.connect(webapi_home["db_path"])
    try:
        for mid in ids:
            assert conn.execute("SELECT project FROM memories WHERE id=?", (mid,)).fetchone() == ("franky-corrections",)
            assert conn.execute("SELECT identity FROM memory_identities WHERE mem_id=?", (mid,)).fetchall() == [("franky",)]
            assert {r[0] for r in conn.execute("SELECT needs_embed FROM chunks WHERE note_id=?", (mid,))} == {1}
    finally:
        conn.close()
    assert len(ids) == 2 and all((webapi_home["home"] / "memory" / f"{m}.md").exists() for m in ids)


# ---------------------------------------------------------------- the seeds work

FIXTURES = {
    "w1": {"events": [], "todos": [{"text": "pay rent", "date": "2020-01-01"}, {"text": "call home", "date": None}],
           "todos_synthetic": False, "brief": None},
    "w4": [{"provider": "alpha", "models": [{"m": "a1", "configured": True, "total": 7},
                                            {"m": "a2", "configured": False, "total": 0}]},
           {"provider": "beta", "models": []}],
}


@pytest.mark.parametrize("pid", sorted(FIXTURES))
def test_every_seed_passes_the_whole_pipeline(tmp_path, pid):
    """A seed that fails teaches failure. Each one goes through shape, measure, the safety
    check and the sealed test for its own fields. The page never sees the endpoint, so one
    Franky may not build for (w1's /kage/today) is served under an allowed path."""
    assert sorted(p["id"] for p in F.precedents(tmp_path / "home")) == sorted(FIXTURES)
    seed = next(p for p in F.precedents(tmp_path / "home") if p["id"] == pid)
    contract = {**seed["contract"], "kind": seed["contract"]["kind"] + "seed"}
    if contract["endpoint"] not in F.FRANKY_ENDPOINTS:
        contract["endpoint"] = "/kage/warm"
    body = FIXTURES[pid]
    fixture = {"endpoint": contract["endpoint"], "data": {"status": 200, "body": body},
               "empty": {"status": 200, "body": [] if isinstance(body, list) else {**body, "todos": []}},
               "failed": {"status": 500, "body": {"error": "fixture failure"}}}
    orbit, reg = ORBIT.read_text(), REGISTRY.read_text()
    r = F.try_variant(job="seed", rnd=1, k=1, attempt=1, contract=contract, fixture=fixture,
                      seal_record={"sealed": True, "sha256": F._test_hash(contract)}, orbit_src=orbit, registry_src=reg,
                      brief="seed", wc=tmp_path / "wc", env=F.sandbox_env(tmp_path / "sb"), cfg={},
                      ledger=F.Ledger(tmp_path / "l.jsonl"), wid=F.next_widget_id(orbit, reg),
                      gen=lambda p, c, on_status=None: {"text": seed["page"], "counts_try": True})
    assert r["outcome"] == "pass", r["defect"]

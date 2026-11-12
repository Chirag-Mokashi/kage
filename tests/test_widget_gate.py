import pytest
from kage import widget_gate as g


def _variant(tmp_path, old, new):
    orbit_text = g.ORBIT.read_text()
    assert orbit_text.count(old) == 1
    new_text = orbit_text.replace(old, new)
    path = tmp_path / "w.html"
    path.write_text(new_text)
    return path


def _verdicts(res, check):
    return [row[0] for row in res.rows if row[1] == check]


def test_group_of_normalises_bracketed_names():
    assert g.group_of("manifest[todo] complete") == "integrity"
    assert g.group_of("registry agreement [w1]") == "integrity"
    assert g.group_of("manifest[quota].count") == "integrity"
    assert g.group_of("render: boxes fit") == "look"
    assert g.group_of("no markup sinks") == "reach"
    assert g.group_of("not a real row") is None


def test_every_expected_row_has_a_group():
    for name in g.STATIC_EXPECTED + g.RENDER_EXPECTED:
        assert g.group_of(name) is not None


def test_unknown_profile_is_refused():
    with pytest.raises(ValueError):
        g.Result(profile="loose")
    with pytest.raises(ValueError):
        g.run(g.ORBIT, profile="loose")


def test_known_good_has_no_ungrouped_rows():
    res = g.run(g.ORBIT)
    assert not res.failed
    for verdict, check, _ in res.rows:
        assert g.group_of(check) is not None


def test_look_row_fails_under_full_and_notes_under_safety(tmp_path):
    path = _variant(tmp_path, "</style>", ".x{color:var(--surface-elevated)}\n</style>")
    res = g.run(path)
    assert res.failed
    assert _verdicts(res, "tokens defined") == ["FAIL"]
    res = g.run(path, profile="safety")
    assert not res.failed
    assert _verdicts(res, "tokens defined") == ["NOTE"]


def test_safety_never_softens_a_reach_row(tmp_path):
    path = _variant(tmp_path, "function e(t,c,x){var n=document.createElement(t);", "function e(t,c,x){var n=document.createElement(t); n.innerHTML='';")
    res = g.run(path, profile="safety")
    assert res.failed
    assert _verdicts(res, "no markup sinks") == ["FAIL"]


def test_registry_argument_is_used(tmp_path):
    path = _variant(tmp_path, 'id:"w1", v:1,', 'id:"w9", v:1,')
    registry_path = tmp_path / "registry.md"
    registry_text = g.REGISTRY.read_text() + "\n| w9 | Test | v1 | x | x | x |\n"
    registry_path.write_text(registry_text)
    res = g.run(path)
    assert res.failed
    assert _verdicts(res, "registry agreement [w9]") == ["FAIL"]
    res = g.run(path, registry=registry_path)
    assert not res.failed
    assert _verdicts(res, "registry agreement [w9]") == ["PASS"]

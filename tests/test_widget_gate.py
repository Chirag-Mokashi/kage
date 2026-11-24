import pytest

from kage import franky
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


def _franky(tmp_path, text=None):
    placed, registry_text = g._franky_src()
    reg = tmp_path / "registry.md"
    reg.write_text(registry_text)
    path = tmp_path / "franky.html"
    path.write_text(placed if text is None else text)
    return path, reg

def test_franky_selfcheck_is_clean():
    """Proves that _franky_selfcheck returns (0, 0)."""
    assert g._franky_selfcheck() == (0, 0)

@pytest.mark.parametrize("label,row", [
    ("a wrapper with allow-same-origin", "sandbox flags exact"),
    ("a wrapper with a query on the endpoint", "endpoint literal"),
    ("a page literal with a raw </script>", "page literal sealed"),
    ("a page literal with a raw <!--<script>", "page literal sealed"),
    ("an edited wrapper line", "wrapper matches template"),
    ("a second fetch in the wrapper", "endpoint literal"),
    ("an emptiness test not generated from the contract", "wrapper matches template"),
    ("a second runtime region", "runtime matches template"),
    ("an edited runtime line", "runtime matches template"),
    ("a missing Orbit hook", "Orbit hooks intact"),
    ("a duplicated Orbit hook", "Orbit hooks intact"),
    ("an unsandboxed iframe in hand-written code", "sandbox flags exact"),
    ("a fake page marker hiding a sink in hand-written code", "page literal sealed"),
    ("an Orbit hook inside a comment", "Orbit hooks intact"),
    ("a runtime region inside a template string", "runtime matches template"),
])
def test_each_new_row_fails_on_its_own_mutant(tmp_path, label, row):
    """Proves that each mutant causes a failure on its own row."""
    mutate = dict(g.FRANKY_MUTANTS)[label]
    placed, _ = g._franky_src()
    path, reg = _franky(tmp_path, mutate(placed))
    res = g.run(path, registry=reg)
    assert _verdicts(res, row) == ["FAIL"]


def test_a_marker_inside_a_literal_is_not_a_literal():
    """Proves that a marker inside a literal is not considered a literal."""
    src = 'x /* WIDGET-w5-PAGE */ "a /* WIDGET-w6-PAGE */ b";\n'
    lits = g._page_literals(src)
    assert len(lits) == 1
    assert lits[0][0] == "w5"
    assert lits[0][3] is None

def test_blank_literals_keeps_offsets():
    """Proves that _blank_literals keeps the offsets."""
    src = 'a /* WIDGET-w5-PAGE */ "xyz";\n'
    out = g._blank_literals(src, g._page_literals(src))
    assert len(out) == len(src)
    assert out == 'a /* WIDGET-w5-PAGE */ "   ";\n'

def test_view_hides_srcdoc_only_in_a_verified_wrapper():
    """Proves that franky_view hides srcdoc only in a verified wrapper."""
    placed, _ = g._franky_src()
    view = g.franky_view(placed)
    assert len(view) == len(placed)
    assert "f.srcdoc" not in view
    edited = dict(g.FRANKY_MUTANTS)["an edited wrapper line"](placed)
    assert "f.srcdoc" in g.franky_view(edited)


@pytest.mark.parametrize("old,new,reason", [
    ("GATEPROBE", "GATEPROBX", "kind spelled two ways"),
    ("buildGateprobe", "buildGateprobx", "kind spelled two ways"),
    ('fetch("/kage/limits"', 'fetch("/kage/runbook"', "endpoint not allowed"),
    ("|| 120)", "|| 9999)", "height out of range"),
    ("if (0 > 0)", "if (99999 > 0)", "refresh out of range"),
])
def test_wrapper_match_names_the_reason(old, new, reason):
    """Proves that wrapper_match names the reason for a mismatch."""
    placed, _ = g._franky_src()
    a, b = g._generated_blocks(placed)["w99"]
    block = placed[a:b]
    assert old in block
    edited = block.replace(old, new)
    if reason == "refresh out of range":
        edited = edited.replace(", 0 * 1000)", ", 99999 * 1000)")
    assert g._wrapper_match(edited, "w99") == (None, reason)


def test_wrapper_match_refuses_a_wrong_widget_id():
    """Proves that wrapper_match refuses a wrong widget id."""
    placed, _ = g._franky_src()
    a, b = g._generated_blocks(placed)["w99"]
    block = placed[a:b]
    assert g._wrapper_match(block, "w98") == (None, "marker id and block id disagree")
    assert g._wrapper_match(block, "w99")[0] is not None


@pytest.mark.parametrize("text,ok", [
    ("function () { return false; }", True),
    ('function (d) { return FRANKY.allEmpty(d, [["[]", "provider"]]); }', True),
    ("function (d) { return FRANKY.allEmpty(d, []); }", True),
    ('function (d) { return FRANKY.allEmpty(d, [["a", 1]]); }', False),
    ('function (d) { return FRANKY.allEmpty(d, ["a"]); }', False),
    ('function (d) { return FRANKY.allEmpty(d, [["\\u003c"], ["<"]]); }', False),
    ("function (d) { return FRANKY.allEmpty(d, [[); }", False),
    ("function () { return true; }", False),
])
def test_empty_test_ok(text, ok):
    """Proves that empty_test_ok correctly identifies valid empty tests."""
    assert g._empty_test_ok(text) is ok


def test_runtime_row_names_the_line_that_differs(tmp_path):
    """Proves that runtime_row names the line that differs."""
    placed, _ = g._franky_src()
    mutate = dict(g.FRANKY_MUTANTS)["an edited runtime line"]
    path, reg = _franky(tmp_path, mutate(placed))
    res = g.run(path, registry=reg)
    want = next(i for i, line in enumerate(franky.RUNTIME_REGION.split("\n"), 1) if "h = Math.max(16," in line)
    details = [d for v, c, d in res.rows if c == "runtime matches template"]
    assert details == [f"differs from the template at region line {want}"]


def test_a_missing_end_marker_is_reported_not_raised(tmp_path):
    """Proves that a missing end marker is reported, not raised."""
    placed, _ = g._franky_src()
    assert placed.count("  /* WIDGET-w99-END */\n") == 1
    path, reg = _franky(tmp_path, placed.replace("  /* WIDGET-w99-END */\n", "", 1))
    res = g.run(path, registry=reg)
    for name in ["wrapper matches template", "endpoint literal"]:
        rows = [(v, d) for v, c, d in res.rows if c == name]
        assert rows == [("FAIL", "w99: markers missing or repeated")]


def test_safety_profile_never_softens_a_new_row(tmp_path):
    """Proves that safety profile never softens a new row."""
    placed, _ = g._franky_src()
    mutate = dict(g.FRANKY_MUTANTS)["a wrapper with allow-same-origin"]
    path, reg = _franky(tmp_path, mutate(placed))
    res = g.run(path, registry=reg, profile="safety")
    assert _verdicts(res, "sandbox flags exact") == ["FAIL"]
    assert _verdicts(res, "wrapper matches template") == ["FAIL"]


def test_a_fake_page_marker_hides_nothing(tmp_path):
    """A marker copied into ordinary code neither hides the code after it nor passes as a literal."""
    placed, _ = g._franky_src()
    mutate = dict(g.FRANKY_MUTANTS)["a fake page marker hiding a sink in hand-written code"]
    path, reg = _franky(tmp_path, mutate(placed))
    res = g.run(path, registry=reg)
    assert _verdicts(res, "no markup sinks") == ["FAIL"]
    sealed = [d for v, c, d in res.rows if c == "page literal sealed"]
    assert sealed == ["1 page marker(s) outside a verified wrapper"]


def test_a_fetch_inside_the_page_literal_is_not_declared():
    """A fetch inside the sealed page literal never counts as a path the parent declares."""
    placed, _ = g._franky_src()
    leaky = placed.replace("kage.onData(", "fetch('/kage/warm'); kage.onData(", 1)
    assert leaky != placed
    assert "/kage/warm" not in g._declared_paths(leaky)
    assert g._declared_paths(placed) == {"/kage/today", "/kage/limits", "/kage/franky", "/kage/claude-quota/pro", "/kage/claude-quota/uni", "/kage/status", "/kage/claude-usage"}


def test_render_accepts_orbit_with_a_generated_widget(tmp_path):
    """Proves that rendering an orbit with a generated widget passes checks."""
    path, reg = _franky(tmp_path)
    res = g.run(path, render=True, registry=reg)
    assert not res.failed
    assert _verdicts(res, "render: no off-origin requests") == ["PASS"]


@pytest.mark.parametrize("label,refused", [("a page that fetches from inside its frame", "widget frame http://gate.invalid/kage/limits"), ("a parent request to a computed path", "parent http://gate.invalid/kage/warm"), ("a parent request to a declared path on another origin", "parent https://evil.example/kage/today")])
def test_render_refuses_an_undeclared_request(tmp_path, label, refused):
    """Proves that rendering refuses undeclared requests for specified labels and whos."""
    placed, _ = g._franky_src()
    path, reg = _franky(tmp_path, dict(g.FRANKY_RENDER_MUTANTS)[label](placed))
    res = g.run(path, render=True, registry=reg)
    rows = [(v, d) for v, c, d in res.rows if c == "render: no off-origin requests"]
    assert len(rows) == 1
    assert rows[0][0] == "FAIL"
    assert refused in rows[0][1]

import re
from pathlib import Path

ORBIT = Path(__file__).resolve().parent.parent / "src" / "kage" / "static" / "orbit.html"


def test_orbit_latch_constants_are_pinned():
    """Assert the file contains the exact substring:  var SNAP_2D=15, RELEASE=31, NEAR=48;"""
    content = ORBIT.read_text()
    assert "var SNAP_2D=15, RELEASE=31, NEAR=48;" in content, "these three set how far a widget latches, when it lets go, and how close you must be before latching is considered at all. The ratio between them is what stops the latch flickering on and off during a drag."


def test_orbit_spring_halflife_is_pinned():
    """Assert the file contains the exact substring:  var HALFLIFE=0.065;"""
    content = ORBIT.read_text()
    assert "var HALFLIFE=0.065;" in content, "this is how fast the magnetic pull resolves; a changed value silently changes the feel of every drag."


def test_orbit_gutter_is_pinned():
    """Assert the file contains the exact substring:  var GUTTER=12;"""
    content = ORBIT.read_text()
    assert "var GUTTER=12;" in content, "this is the gap two latched widgets keep. Stored layouts record positions relative to it, so changing it invalidates every saved layout."


def test_orbit_spring_uses_the_closed_form_coefficient():
    """Assert the file contains the exact substring:  2*Math.LN2"""
    content = ORBIT.read_text()
    assert "2*Math.LN2" in content, "the spring is a closed form solution whose coefficient must be two times the natural log of two. Any other value makes the motion depend on the display refresh rate."


def test_orbit_catalogue_entries_are_data_not_code():
    """Check that all catalogue entries use quoted references, not bare function calls."""
    content = ORBIT.read_text()
    assert "build:build" not in content, "bare function reference makes a catalogue entry code rather than data, so it cannot be validated without executing it."
    assert "count:todo" not in content, "bare function reference makes a catalogue entry code rather than data, so it cannot be validated without executing it."
    cat = content[content.index("  var CAT={"):content.index("  var FN={")]
    assert re.search(r"\b(?:build|count):\s*[A-Za-z_$]", cat) is None, "every catalogue entry's build and count must be a quoted name; a bare identifier makes the entry code, not data."
    assert 'build:"buildTodo"' in content, "the quoted form is what the lookup object resolves at mount time."


def test_orbit_has_no_development_sliders():
    """Assert that none of these three substrings appear anywhere in the file: id="gutter", id="hl", id="mag"."""
    content = ORBIT.read_text()
    assert "id=\"gutter\"" not in content and "id=\"hl\"" not in content and "id=\"mag\"" not in content, "these were tuning controls for design work. Live tuning controls do not belong on a surface people use."


def test_orbit_todo_rows_are_read_only():
    """Assert the file contains the exact substring: From your morning brief (read-only)"""
    content = ORBIT.read_text()
    assert "From your morning brief (read-only)" in content, "there is no way to save a change to these entries, so each row must say so."


def test_orbit_todo_rows_cannot_be_toggled():
    """Assert that the substring  it.done=!it.done  does NOT appear in the file."""
    content = ORBIT.read_text()
    assert "it.done=!it.done" not in content, "the prototype let a row be clicked to flip it, and the change was discarded on the next refresh. A control that visibly changes and then silently forgets is worse than one that does not move."


def test_orbit_carries_the_token_placeholder():
    """Assert the file contains the exact substring: __KAGE_TOKEN__"""
    content = ORBIT.read_text()
    assert "__KAGE_TOKEN__" in content, "the server replaces this with the real token as it serves the page. Without it the page cannot authenticate any request it makes."


def test_orbit_parses_dates_in_local_time():
    """Check for correct date handling in local time."""
    content = ORBIT.read_text()
    assert "new Date(y, m - 1, d)" in content, "date string passed whole to the Date constructor is read as UTC midnight and renders as the previous day at every negative UTC offset, which silently shifts the entire seven-day window."
    assert "/^\\d{4}-\\d{2}-\\d{2}$/" in content, "date string passed whole to the Date constructor is read as UTC midnight and renders as the previous day at every negative UTC offset, which silently shifts the entire seven-day window."
    assert "new Date(s)" not in content, "date string passed whole to the Date constructor is read as UTC midnight and renders as the previous day at every negative UTC offset, which silently shifts the entire seven-day window."
    assert "new Date(t.date)" not in content, "date string passed whole to the Date constructor is read as UTC midnight and renders as the previous day at every negative UTC offset, which silently shifts the entire seven-day window."


def test_orbit_todo_colour_is_keyed_by_hardcoded_identity():
    """Check colour is keyed by hardcoded identity."""
    content = ORBIT.read_text()
    assert "HUE[IDENTITY]" in content, "the colour is written into style.cssText, so keying it by a field that arrives in a response body would turn a brief file into a CSS-injection sink; the morning brief is identity-scoped by its own file path, so the hardcoded identity is the truthful source."
    assert "HUE[it.id]" not in content, "the colour is written into style.cssText, so keying it by a field that arrives in a response body would turn a brief file into a CSS-injection sink; the morning brief is identity-scoped by its own file path, so the hardcoded identity is the truthful source."
    assert "HUE[it." not in content, "the colour is written into style.cssText, so keying it by a field that arrives in a response body would turn a brief file into a CSS-injection sink; the morning brief is identity-scoped by its own file path, so the hardcoded identity is the truthful source."


def test_orbit_todo_text_reaches_the_dom_as_a_text_node():
    """Check todo text reaches the DOM as a text node."""
    content = ORBIT.read_text()
    assert "document.createTextNode(it.text)" in content, "todo text comes from a file on disk that a model may have written, so it must reach the DOM through a text node and never through a markup-parsing sink."
    assert ".innerHTML" not in content, "todo text comes from a file on disk that a model may have written, so it must reach the DOM through a text node and never through a markup-parsing sink."


def test_orbit_fetch_failure_has_a_visible_state():
    """Check fetch failure has a visible state."""
    content = ORBIT.read_text()
    assert "'brief unavailable'" in content, "three distinct states -- not yet arrived, arrived empty, and the fetch failed -- must each say so, because one shared blank panel would report a broken backend as an empty day."
    assert "'no tasks surfaced'" in content, "three distinct states -- not yet arrived, arrived empty, and the fetch failed -- must each say so, because one shared blank panel would report a broken backend as an empty day."
    assert "'loading…'" in content, "three distinct states -- not yet arrived, arrived empty, and the fetch failed -- must each say so, because one shared blank panel would report a broken backend as an empty day."
    assert "applyToday(null)" in content, "three distinct states -- not yet arrived, arrived empty, and the fetch failed -- must each say so, because one shared blank panel would report a broken backend as an empty day."


def test_orbit_layout_storage_key_is_versioned_past_the_fraction_format():
    """positions used to be stored as fractions of the window and are now stored as pixels, so reading an old value under the old key would place every widget at the origin; the key must change whenever the stored shape changes meaning."""
    content = ORBIT.read_text()
    assert "kage.orbit.layout.v3" in content, "positions used to be stored as fractions of the window and are now stored as pixels, so reading an old value under the old key would place every widget at the origin; the key must change whenever the stored shape changes meaning."
    assert "kage.orbit.layout.v2" not in content, "positions used to be stored as fractions of the window and are now stored as pixels, so reading an old value under the old key would place every widget at the origin; the key must change whenever the stored shape changes meaning."
def test_orbit_widget_one_is_delimited():
    """Check that widget one's code is wrapped in exactly one pair of delimiter comments."""
    content = ORBIT.read_text()
    assert content.count("/* WIDGET-w1-START */") == 1, "a second copy of the start delimiter makes it impossible for a later tool to locate the correct region of the file for rewriting."
    assert content.count("/* WIDGET-w1-END */") == 1, "a second copy of the end delimiter makes it impossible for a later tool to locate the correct region of the file for rewriting."
    assert content.index("/* WIDGET-w1-START */") < content.index("/* WIDGET-w1-END */"), "the start delimiter must appear before the end delimiter to ensure a later tool correctly identifies the region of the file to rewrite."

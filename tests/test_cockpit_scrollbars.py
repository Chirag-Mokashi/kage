import re
from pathlib import Path

COCKPIT_PATH = Path(__file__).resolve().parent.parent / "src" / "kage" / "static" / "cockpit.html"


def test_mbrief_wraps_unbreakable_strings():
    content = COCKPIT_PATH.read_text()
    start = content.find(".mbrief {")
    assert start != -1, "mbrief rule opening could not be located"
    end = content.find("}", start)
    assert end != -1, "mbrief rule was never closed"
    body = content[start:end]
    assert "overflow-wrap: anywhere" in body, "without it the element's minimum content width stays as wide as a long unbreakable filesystem path, so the card overflows horizontally"


def test_scrollbar_width_applies_to_all_elements():
    content = COCKPIT_PATH.read_text()
    index = content.find("scrollbar-width: thin")
    assert index != -1, "declaration was not found anywhere in the file"
    last_opening_brace = content.rfind("{", 0, index)
    assert last_opening_brace != -1, "last opening brace not found"
    last_closing_brace = content.rfind("}", 0, index)
    selector_start = last_closing_brace + 1
    selector = content[selector_start:last_opening_brace].strip()
    assert selector == "*", f"scrollbar-width is not inherited, so a rule on the root element alone would leave nested scrolling elements with thick default scrollbars; selector found was {selector!r}"


def test_scrollbar_color_is_theme_aware():
    content = COCKPIT_PATH.read_text()
    pattern = r':root\s*\{([^}]*)scrollbar-color:\s*([^;}]*)'
    match = re.search(pattern, content)
    assert match is not None, "no root rule declaring scrollbar-color was found"
    value = match.group(2)
    assert "var(" in value, "scrollbar-color value does not use a CSS variable"
    assert "#" not in value, "scrollbar-color value contains a hex color code"

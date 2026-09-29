import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest


def _extract_renderer():
    cockpit_path = Path(__file__).resolve().parent.parent / "src" / "kage" / "static" / "cockpit.html"
    cockpit_content = cockpit_path.read_text()

    escape_html_match = re.search(r"function escapeHtml\(s\) \{.*?\n  \}", cockpit_content, re.DOTALL)
    render_markdown_match = re.search(
        r"// CYCLE55-RENDERER-START\n(.*?)// CYCLE55-RENDERER-END", cockpit_content, re.DOTALL
    )

    assert escape_html_match is not None, "Could not find escapeHtml function in cockpit.html"
    assert render_markdown_match is not None, "Could not find renderMarkdown function in cockpit.html"

    return escape_html_match.group(0), render_markdown_match.group(1)


# (js_input, must_contain, must_not_contain) -- verified against the real, shipped renderMarkdown
CASES = [
    (
        "multiline paragraph keeps all lines",
        "line one\\nline two\\nline three",
        ["line one", "line two", "line three"],
        [],
    ),
    (
        "two paragraphs both survive separately",
        "para one\\n\\npara two",
        ["<p>para one</p>", "<p>para two</p>"],
        [],
    ),
    (
        "heading then prose is its own paragraph",
        "## heading\\n\\nmore text",
        ["<h3>heading</h3>", "<p>more text</p>"],
        [],
    ),
    (
        "safe https link renders as a real link",
        "see [kage](https://github.com/example/kage) here",
        ['<a href="https://github.com/example/kage"'],
        [],
    ),
    (
        "javascript: url does not render as a link",
        "see [x](javascript:alert(1)) here",
        [],
        ["<a ", 'javascript:alert(1)"'],
    ),
    (
        "italic renders without literal asterisks leaking through",
        "this is *italic* text",
        ["<em>italic</em>"],
        ["<em>*italic*</em>"],
    ),
    (
        "bold and italic together both work",
        "*italic* and **bold**",
        ["<em>italic</em>", "<strong>bold</strong>"],
        [],
    ),
    (
        "three bullets merge into one ul, no trailing empty li",
        "- one\\n- two\\n- three",
        ["<ul><li>one</li><li>two</li><li>three</li></ul>"],
        ["<li></li>"],
    ),
    (
        "xss attempt via raw tag stays inert (escape-first invariant)",
        "<img src=x onerror=alert(1)>",
        ["&lt;img"],
        ["<img "],
    ),
    (
        "bold payload does not become a live tag",
        "**<img onerror=x>**",
        [],
        ["<img onerror"],
    ),
    (
        "fenced code renders verbatim, not inline-substituted",
        "```\\nlet x = **not bold** here;\\n```",
        ["let x = **not bold** here;"],
        ["<strong>"],
    ),
    (
        "unclosed fence flushes its content instead of silently vanishing",
        "before\\n```\\ncode line one\\ncode line two\\n",
        ["before", "code line one", "code line two"],
        [],
    ),
    (
        "link text/url containing underscore or asterisk is not mangled by bold/italic",
        "repo: [my_repo](https://github.com/a/snake_case_repo)",
        ['<a href="https://github.com/a/snake_case_repo"', ">my_repo</a>"],
        [],
    ),
    (
        'tagged fence, dominant bug (D1)',
        "before\\n```python\\ndef f(x):\\n    return x + 1\\n```\\nafter",
        ['before', 'def f(x):', 'return x + 1', 'after'],
        ['```python', '```'],
    ),
    (
        'js tagged fence',
        "```js\\nconst x = 1;\\n```",
        ['const x = 1;'],
        ['```js'],
    ),
    (
        'tagged fence with trailing space (D2)',
        "```python \\nx = 1\\n```",
        ['x = 1'],
        ['```python'],
    ),
    (
        '4-backtick fence containing a literal 3-backtick line (D3)',
        "````\\ncode with ``` inside\\n````",
        ['code with ```', 'inside'],
        [],
    ),
    (
        'two tagged fences in one message, no desync',
        "```python\\ncode1\\n```\\n\\ntext\\n\\n```js\\ncode2\\n```",
        ['code1', 'text', 'code2'],
        ['```python', '```js'],
    ),
    (
        'unclosed tagged fence still flushes at EOF',
        "before\\n```python\\ncode line one\\ncode line two\\n",
        ['before', 'code line one', 'code line two'],
        [],
    ),
    (
        'D9 regression, real corpus text (no-worse-than-before check)',
        "- **Electron App**: Open Antigravity via the app icon or terminal command:\\n  ```bash\\n  open /Applications/Antigravity.app\\n  ```\\n- **Observation Loop**: The app uses VNRecognizeTextRequest for OCR.",
        ['Electron App', 'Observation Loop'],
        [],
    ),
    (
        'D9 flush, heading variant (closes coverage gap found in cold review 2)',
        "### Setup\\n```bash\\necho hi\\n```\\nafter",
        ['Setup', 'echo hi', 'after'],
        [],
    ),
    (
        'D9 flush, list-item variant (closes coverage gap found in cold review 2)',
        "- item one\\n```bash\\necho hi\\n```\\n- item two",
        ['item one', 'echo hi', 'item two'],
        [],
    ),
    ("inline code with underscore is not italicized (D4)", "see `pii_type_counts` here", ["<code>pii_type_counts</code>"], ["<em>"]),
    ("inline code with dunder is not italicized (D4/D5)", "the `__init__.py` file", ["<code>__init__.py</code>"], ["<em>"]),
    ("dunder in plain prose is not italicized (D5)", "check the __main__ block", ["__main__"], ["<em>"]),
    ("spaced asterisks as multiplication are not italicized (D6)", "compute a * b * c here", ["a * b * c"], ["<em>"]),
    ("real asterisk italic still works", "this is *real italic* text", ["<em>real italic</em>"], []),
    ("real underscore italic still works", "this is _real italic_ text", ["<em>real italic</em>"], []),
    ("link with underscores in text and URL is not mangled", "see [a_b](https://example.com/x_y) here", ['<a href="https://example.com/x_y"', ">a_b</a>"], ["<em>"]),
    ("nested shielded restore: bold wrapping inline code", "**see `x_y` here**", ["<strong>see <code>x_y</code> here</strong>"], []),
    ("sibling (non-nested) shielded spans in one segment", "`a` and `b`", ["<code>a</code>", "<code>b</code>"], []),
    ("known limitation pin: italic touching a shielded token with no space (out of scope for 59.1)", "`code`_italic_", ["<code>code</code>", "_italic_"], ["<em>"]),
    ("bare snake_case in prose is not italicized, extra guard beyond dunder case", "the mask_pii function", ["mask_pii"], ["<em>"]),
    ("italic and bold combination unaffected", "*italic* and **bold**", ["<em>italic</em>", "<strong>bold</strong>"], []),
    ("triple-asterisk bold-italic unaffected", "this is ***both bold and italic*** here", ["<em><strong>both bold and italic</strong></em>"], []),
    ("link wraps inline code", "[see `x` here](https://example.com)", ['<a href="https://example.com"', "<code>x</code>"], []),
    ("italic wraps a link", "*see [text](https://example.com) here*", ["<em>see <a", "</a> here</em>"], []),
    ("two adjacent italic spans are not merged", "*a* *b*", ["<em>a</em>", "<em>b</em>"], []),
    ("single-character italic content, both delimiters", "*a* and _b_", ["<em>a</em>", "<em>b</em>"], []),
    ("empty delimiters do not crash the renderer", "** ** and __ __", [], []),
    ("59.2 nested ul sits inside the parent li, exact structure", "- a\\n  - x\\n- b", ["<ul><li>a<ul><li>x</li></ul></li><li>b</li></ul>"], []),
    ("59.2 nested ol keeps parent-level numbering, exact structure", "1. a\\n   - x\\n2. b", ["<ol><li>a<ul><li>x</li></ul></li><li>b</li></ol>"], []),
    ("59.2 three-level nesting generalizes", "- a\\n  - b\\n    - c", ["a", "b", "c"], []),
    ("59.2 dedent below the outermost frame never underflows the stack", "  - a\\n- b", ["<ul><li>a</li><li>b</li></ul>"], []),
    ("59.2 dedent across two levels returns to the outermost list, numbering intact", "1. a\\n  - b\\n    1. c\\n2. d", ["<ol><li>a<ul><li>b<ol><li>c</li></ol></li></ul></li><li>d</li></ol>"], []),
    ("59.2 hr from dashes, no delimiter leak", "---", ["<hr>"], ["---"]),
    ("59.2 hr from asterisks, no delimiter leak", "***", ["<hr>"], ["***"]),
    ("59.2 hr from underscores, no delimiter leak", "___", ["<hr>"], ["___"]),
    ("59.2 paragraph immediately followed by hr keeps source order", "some text\\n---", ["<p>some text</p><hr>"], []),
    ("59.2 paragraph immediately followed by blockquote survives", "some text\\n> quoted", ["<p>some text</p><blockquote>quoted</blockquote>"], []),
    ("59.2 heading immediately followed by blockquote survives", "## Note\\n> quoted", ["<h3>Note</h3><blockquote>quoted</blockquote>"], []),
    ("59.2 marker-type change at equal depth makes two lists", "- a\\n1. b", ["<ul><li>a</li></ul>", "<ol><li>b</li></ol>"], []),
    ("59.2 blockquote single line", "> quoted", ["<blockquote>quoted</blockquote>"], []),
    ("59.2 blockquote multi-line merges, space-joined", "> a\\n> b", ["<blockquote>a b</blockquote>"], []),
    ("59.2 blockquote still gets the inline phase", "> **bold** here", ["<strong>bold</strong>"], []),
    ("59.2 blockquote XSS renders inert", "> <img src=x onerror=alert(1)>", ["&lt;img"], ["<img"]),
    ("59.2 dedent to a depth never opened keeps all content", "- a\\n    - x\\n  - y", ["a", "x", "y"], []),
]


def test_render_markdown_matches_verified_cases():
    node_path = shutil.which("node")
    if node_path is None:
        pytest.skip("node is not installed, skipping JS-backed renderer tests")

    escape_html_js, render_markdown_js = _extract_renderer()

    lines = ["let failures = [];", "function check(label, input, mustContain, mustNotContain) {"]
    lines.append("  const out = renderMarkdown(input);")
    lines.append("  const problems = [];")
    lines.append("  mustContain.forEach(s => { if (!out.includes(s)) problems.push('missing ' + JSON.stringify(s)); });")
    lines.append("  mustNotContain.forEach(s => { if (out.includes(s)) problems.push('contains forbidden ' + JSON.stringify(s)); });")
    lines.append("  if (problems.length) failures.push(label + ': ' + problems.join('; ') + ' (output: ' + JSON.stringify(out) + ')');")
    lines.append("}")

    for label, js_input, must_contain, must_not_contain in CASES:
        mc = json.dumps(must_contain)
        mnc = json.dumps(must_not_contain)
        lines.append(f'check({json.dumps(label)}, "{js_input}", {mc}, {mnc});')

    lines.append("if (failures.length) { console.error(failures.join('\\n')); process.exit(1); }")
    lines.append("console.log('all cases passed');")

    script = escape_html_js + "\n" + render_markdown_js + "\n" + "\n".join(lines) + "\n"

    with tempfile.NamedTemporaryFile(mode="w", suffix=".mjs", delete=False) as f:
        f.write(script)
        temp_path = f.name

    try:
        result = subprocess.run(
            [node_path, temp_path], capture_output=True, text=True, timeout=30
        )
    finally:
        Path(temp_path).unlink(missing_ok=True)

    assert result.returncode == 0, (
        f"renderMarkdown test cases failed:\n{result.stdout}\n{result.stderr}"
    )


def test_render_markdown_escapes_before_any_replace():
    _, render_markdown_js = _extract_renderer()

    escape_pos = render_markdown_js.find("escapeHtml(")
    replace_pos = render_markdown_js.find(".replace(")

    assert escape_pos != -1, "Could not find escapeHtml( call in renderMarkdown"
    assert replace_pos != -1, "Could not find .replace( call in renderMarkdown"
    assert escape_pos < replace_pos, (
        "escapeHtml must be called before any .replace() in renderMarkdown -- "
        "this is the invariant the whole function's safety depends on"
    )

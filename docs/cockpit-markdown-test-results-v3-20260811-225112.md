# Cockpit markdown live-test results v3 — 20260811-225112

Angles v1/v2 did not reach: real visual/CSS rendering, deliberately nasty edge constructs, render performance, and whether other cockpit surfaces share the problem. Everything runs against the real, served cockpit page in real Chromium.


## A. Visual / CSS rendering

- answer column width: **778px**

- tags emitted: `{"h3": 1, "p": 3, "strong": 3, "ol": 2, "li": 4, "ul": 1, "code": 2, "pre": 1}`

- page body scrolls horizontally: **False** (must be False)

- no element overflows its column without a scroll container

- computed styles: `{"h3": "15px / weight 700", "p": "14.5px / weight 400", "li": "14.5px / weight 400", "code": "12.5px / weight 400", "pre": "14.5px / weight 400", "strong": "14.5px / weight 600"}`

- constructs present in the input that produced **no element at all**: `<table>` (markdown table), `<blockquote>` (blockquote), `<hr>` (horizontal rule)


Screenshot: `cockpit-markdown-visual-20260811-225112.png`


## B. Edge constructs

### FAIL — 4-backtick fence

**input:** `'````\ncode with ``` inside\n````'`

**output:** `'<p>```<code> code with </code>`<code> inside </code>```</p>'`

**leaked:** unconverted fence (```)

### ok — fence with trailing spaces

**input:** `'```   \ncode here\n```   '`

**output:** `'<p>``<code>    code here </code>``   </p>'`

### FAIL — fence tagged with trailing space

**input:** `'```python \nx = 1\n```'`

**output:** `'<p>```python  x = 1</p><pre><code></code></pre>'`

**leaked:** unconverted fence (```)

### ok — triple-asterisk bold-italic

**input:** `'this is ***both bold and italic*** here'`

**output:** `'<p>this is <em><strong>both bold and italic</strong></em> here</p>'`

### ok — underscores inside a URL

**input:** `'see [docs](https://ex.com/a_b_c/d_e) now'`

**output:** `'<p>see <a href="https://ex.com/a_b_c/d_e" target="_blank" rel="noopener noreferrer">docs</a> now</p>'`

### ok — inline code containing HTML

**input:** `'use `<script>alert(1)</script>` carefully'`

**output:** `'<p>use <code>&lt;script&gt;alert(1)&lt;/script&gt;</code> carefully</p>'`

### ok — CJK + emoji + RTL

**input:** `'**日本語** and *العربية* and 🎉 emoji **bold**'`

**output:** `'<p><strong>日本語</strong> and <em>العربية</em> and 🎉 emoji <strong>bold</strong></p>'`

### ok — link with nested brackets in text

**input:** `'[the [inner] link](https://ex.com/x)'`

**output:** `'<p>[the [inner] link](https://ex.com/x)</p>'`

### ok — bold spanning a line break

**input:** `'**bold start\nbold end** rest'`

**output:** `'<p><strong>bold start bold end</strong> rest</p>'`

### ok — empty fence

**input:** `'```\n```'`

**output:** `'<pre><code></code></pre>'`

### ok — heading with trailing hashes

**input:** `'## Heading ##'`

**output:** `'<h3>Heading ##</h3>'`

### ok — list item with only bold

**input:** `'- **just bold**'`

**output:** `'<ul><li><strong>just bold</strong></li></ul>'`

### FAIL — consecutive underscores (dunder)

**input:** `'the `__init__.py` and __main__ files'`

**output:** `'<p>the <code>_<em>init</em><em>.py</code> and </em><em>main</em>_ files</p>'`

**leaked:** mid-identifier italic corruption

### ok — asterisk used as multiplication

**input:** `'compute a * b * c here'`

**output:** `'<p>compute a <em> b </em> c here</p>'`


## C. Performance

- rendered **29,440 chars** (Scout-digest scale) in **0.2 ms** → 30,500 chars of HTML

- verdict: fine, no perf slice needed


## D. Other cockpit surfaces showing model-written markdown

- **chat answer (replaceThinking)**: uses renderMarkdown

- **agent-mode answer**: uses renderMarkdown

- `scout` mentioned 55 times in cockpit.html

- `monitor` mentioned 20 times in cockpit.html

- `digest` mentioned 20 times in cockpit.html


Scout and Monitor digests are model-written markdown (confirmed by the corpus measurement: 8 Scout + 9 Monitor documents). Whether their cockpit drawers render markdown or escape it determines if they inherit the same defects — see the pitch for the scope call.


## Summary

- edge constructs: 11/14 clean

  - FAIL — 4-backtick fence

  - ok   — fence with trailing spaces

  - FAIL — fence tagged with trailing space

  - ok   — triple-asterisk bold-italic

  - ok   — underscores inside a URL

  - ok   — inline code containing HTML

  - ok   — CJK + emoji + RTL

  - ok   — link with nested brackets in text

  - ok   — bold spanning a line break

  - ok   — empty fence

  - ok   — heading with trailing hashes

  - ok   — list item with only bold

  - FAIL — consecutive underscores (dunder)

  - ok   — asterisk used as multiplication

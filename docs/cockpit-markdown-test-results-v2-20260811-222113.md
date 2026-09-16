# Cockpit markdown live-test results v2 — 20260811-222113

Real headless Chromium against the real, running `kage serve`. Page loaded normally (token injected server-side), renderMarkdown called via `page.evaluate` -- the actual shipped function, not a regex-extracted copy.

token present: True | renderMarkdown reachable: True


## 1. More constructs, live-driven

### FAIL — nested list (numbered steps, each with bullet sub-points)

**raw model answer:**
```
1. **Initialize Project Structure**  
   - Create a project directory with `mkdir project_name` and navigate into it.  
   - Set up a virtual environment using `python -m venv venv` to isolate dependencies.  

2. **Configure Project Files**  
   - Create a `setup.py` file to define project metadata and dependencies for packaging.  
   - Add a `requirements.txt` file listing all external libraries needed for the project.  

3. **Write and Test Code**  
   - Create a main script file (e.g., `main.py`) to implement core functionality.  
   - Write unit tests in a `tests/` directory using `pytest` or `unittest` to validate code behavior.

[local:qwen3:14b · 38110ms]
```

**rendered html (real browser):**
```html
<ol><li><strong>Initialize Project Structure</strong>  </li></ol><ul><li>Create a project directory with <code>mkdir project_name</code> and navigate into it.  </li><li>Set up a virtual environment using <code>python -m venv venv</code> to isolate dependencies.  </li></ul><ol><li><strong>Configure Project Files</strong>  </li></ol><ul><li>Create a <code>setup.py</code> file to define project metadata and dependencies for packaging.  </li><li>Add a <code>requirements.txt</code> file listing all external libraries needed for the project.  </li></ul><ol><li><strong>Write and Test Code</strong>  </li></ol><ul><li>Create a main script file (e.g., <code>main.py</code>) to implement core functionality.  </li><li>Write unit tests in a <code>tests/</code> directory using <code>pytest</code> or <code>unittest</code> to validate code behavior.</li></ul><p>[local:qwen3:14b · 38110ms]</p>
```

**leaked:** LIVE XSS FIRED (canary tripped)

### PASS — bold-header numbered items (reproduces the original bug report)

**raw model answer:**
```
1. **Foundation Models Layer** the core AI infrastructure including `fm` CLI, FoundationModels.framework, and Apple's Foundation Models (AFM) for text, vision, and speech tasks.  
2. **System Integration Layer** macOS-native frameworks (Vision, Speech, PyObjC) enabling hardware acceleration, TTS, OCR, and NLP via Apple's APIs and third-party tools like Kokoro.  
3. **Application Layer** kage's architecture with providers (e.g., `fm serve`), gate logic, and UI components for triage, voice pipeline, and Golden Gate feature integration.

[local:qwen3:14b · 39084ms]
```

**rendered html (real browser):**
```html
<ol><li><strong>Foundation Models Layer</strong> the core AI infrastructure including <code>fm</code> CLI, FoundationModels.framework, and Apple&#39;s Foundation Models (AFM) for text, vision, and speech tasks.  </li><li><strong>System Integration Layer</strong> macOS-native frameworks (Vision, Speech, PyObjC) enabling hardware acceleration, TTS, OCR, and NLP via Apple&#39;s APIs and third-party tools like Kokoro.  </li><li><strong>Application Layer</strong> kage&#39;s architecture with providers (e.g., <code>fm serve</code>), gate logic, and UI components for triage, voice pipeline, and Golden Gate feature integration.</li></ol><p>[local:qwen3:14b · 39084ms]</p>
```

### FAIL — multiple fences in one message

**raw model answer:**
```
```python
# Python 'hello world' example
print("Hello, World!")
```

```javascript
// JavaScript 'hello world' example
console.log("Hello, World!");
```

[local:qwen3:14b · 37197ms]
```

**rendered html (real browser):**
```html
<p>```python</p><h3>Python &#39;hello world&#39; example</h3><pre><code>
```javascript
// JavaScript &#39;hello world&#39; example
console.log(&quot;Hello, World!&quot;);
</code></pre><p>[local:qwen3:14b · 37197ms]</p>
```

**leaked:** unconverted fence (```)

### FAIL — math-style double-asterisk (not bold)

**raw model answer:**
```
Big-O notation describes the worst-case time or space complexity of an algorithm as input size grows. Here's a breakdown with exponent formatting:

1. **O(1)** - Constant time  
   Operation takes same time regardless of input size (e.g., array index lookup).

2. **O(log n)** - Logarithmic time  
   Time grows logarithmically (e.g., binary search).

3. **O(n)** - Linear time  
   Time grows proportionally with input size (e.g., iterating through a list).

4. **O(n log n)** - Linearithmic time  
   Common in efficient sorting (e.g., merge sort).

5. **O(n**2)** - Quadratic time  
   Nested loops (e.g., bubble sort, O(n²) comparisons).

6. **O(2**n)** - Exponential time  
   Recursive solutions with branching (e.g., naive Fibonacci).

7. **O(n!)** - Factorial time  
   Permutations of n elements (e.g., brute-force TSP).

Big-O ignores constants and lower-order terms (e.g., O(n**2 + n) simplifies to O(n**2)). Lower complexities scale better with large inputs.

[local:qwen3:14b · 40480ms]
```

**rendered html (real browser):**
```html
<p>Big-O notation describes the worst-case time or space complexity of an algorithm as input size grows. Here&#39;s a breakdown with exponent formatting:</p><ol><li><strong>O(1)</strong> - Constant time  </li></ol><p>   Operation takes same time regardless of input size (e.g., array index lookup).</p><ol><li><strong>O(log n)</strong> - Logarithmic time  </li></ol><p>   Time grows logarithmically (e.g., binary search).</p><ol><li><strong>O(n)</strong> - Linear time  </li></ol><p>   Time grows proportionally with input size (e.g., iterating through a list).</p><ol><li><strong>O(n log n)</strong> - Linearithmic time  </li></ol><p>   Common in efficient sorting (e.g., merge sort).</p><ol><li><strong>O(n</strong>2)** - Quadratic time  </li></ol><p>   Nested loops (e.g., bubble sort, O(n²) comparisons).</p><ol><li><strong>O(2</strong>n)** - Exponential time  </li></ol><p>   Recursive solutions with branching (e.g., naive Fibonacci).</p><ol><li><strong>O(n!)</strong> - Factorial time  </li></ol><p>   Permutations of n elements (e.g., brute-force TSP).</p><p>Big-O ignores constants and lower-order terms (e.g., O(n<strong>2 + n) simplifies to O(n</strong>2)). Lower complexities scale better with large inputs.</p><p>[local:qwen3:14b · 40480ms]</p>
```

**leaked:** unconverted bold (**)

### PASS — adjacent ordered+unordered lists, no blank line between

**raw model answer:**
```
1. Step 1: Identify the main goal of the task.  
2. Step 2: Break the task into smaller, manageable actions.  
- Tip 1: Stay focused on one task at a time to avoid confusion.  
- Tip 2: Take short breaks to maintain productivity and prevent burnout.

[local:qwen3:14b · 43000ms]
```

**rendered html (real browser):**
```html
<ol><li>Step 1: Identify the main goal of the task.  </li><li>Step 2: Break the task into smaller, manageable actions.  </li></ol><ul><li>Tip 1: Stay focused on one task at a time to avoid confusion.  </li><li>Tip 2: Take short breaks to maintain productivity and prevent burnout.</li></ul><p>[local:qwen3:14b · 43000ms]</p>
```


## 2. Agent-mode + multi-turn

### FAIL — agent-mode formatted answer

**raw model answer:**
```
# Files in the `src/kage` Directory

Here is a list of files directly inside the `src/kage` directory:

- **`__init__.py`**
- **`__pycache__`**
- **`_vision_ocr.py`**
- **`arms.py`**
- **`budget.py`**
- **`calendar_write.py`**
- **`chunk.py`**
- **`claude_usage.py`**
- **`cli.py`**
- **`cloud.py`**
- **`config.py`**
- **`context.py`**
- **`embed.py`**
- **`engine.py`**
- **`fm.py`**
- **`gate.py`**
- **`guard.py`**
- **`http.py`**
- **`identity.py`**
- **`launcher.py`**
- **`learn.py`**
- **`librarian.py`**
- **`mcp_server.py`**
- **`monitor.py`**
- **`notes.py`**
- **`observe.py`**
- **`pii.py`**
- **`privacy.py`**
- **`redact.py`**
- **`retrieval.py`**
- **`router.py`**
- **`runtime.py`**
- **`scout.py`**
- **`sensitive.py`**
- **`serve.py`**
- **`session.py`**
- **`static`**
- **`store.py`**
- **`vector.py`**
- **`vision.py`**
- **`warm.py`**
- **`warm_producers.py`**
- **`webapi.py`**
- **`websearch.py`**
```

**rendered html (real browser):**
```html
<h3>Files in the <code>src/kage</code> Directory</h3><p>Here is a list of files directly inside the <code>src/kage</code> directory:</p><ul><li><strong><code>_<em>init</em>_.py</code></strong></li><li><strong><code>_<em>pycache</em>_</code></strong></li><li><strong><code><em>vision</em>ocr.py</code></strong></li><li><strong><code>arms.py</code></strong></li><li><strong><code>budget.py</code></strong></li><li><strong><code>calendar_write.py</code></strong></li><li><strong><code>chunk.py</code></strong></li><li><strong><code>claude_usage.py</code></strong></li><li><strong><code>cli.py</code></strong></li><li><strong><code>cloud.py</code></strong></li><li><strong><code>config.py</code></strong></li><li><strong><code>context.py</code></strong></li><li><strong><code>embed.py</code></strong></li><li><strong><code>engine.py</code></strong></li><li><strong><code>fm.py</code></strong></li><li><strong><code>gate.py</code></strong></li><li><strong><code>guard.py</code></strong></li><li><strong><code>http.py</code></strong></li><li><strong><code>identity.py</code></strong></li><li><strong><code>launcher.py</code></strong></li><li><strong><code>learn.py</code></strong></li><li><strong><code>librarian.py</code></strong></li><li><strong><code>mcp_server.py</code></strong></li><li><strong><code>monitor.py</code></strong></li><li><strong><code>notes.py</code></strong></li><li><strong><code>observe.py</code></strong></li><li><strong><code>pii.py</code></strong></li><li><strong><code>privacy.py</code></strong></li><li><strong><code>redact.py</code></strong></li><li><strong><code>retrieval.py</code></strong></li><li><strong><code>router.py</code></strong></li><li><strong><code>runtime.py</code></strong></li><li><strong><code>scout.py</code></strong></li><li><strong><code>sensitive.py</code></strong></li><li><strong><code>serve.py</code></strong></li><li><strong><code>session.py</code></strong></li><li><strong><code>static</code></strong></li><li><strong><code>store.py</code></strong></li><li><strong><code>vector.py</code></strong></li><li><strong><code>vision.py</code></strong></li><li><strong><code>warm.py</code></strong></li><li><strong><code>warm_producers.py</code></strong></li><li><strong><code>webapi.py</code></strong></li><li><strong><code>websearch.py</code></strong></li></ul>
```

**leaked:** mid-identifier italic corruption

### FAIL — multi-turn formatted answer

**raw model answer:**
```
# **Hotfix Summary: Grounding `run_agent`'s System Prompt**  

## **Problem Summary**  
The `_AGENT_SYSTEM` prompt in `kage` lacked critical grounding, causing the agent to:  
- **Guess incorrectly** (e.g., use `go test` for a Python project).  
- **Invent non-existent CLI commands** (e.g., `kage note`).  
- **Misattribute evidence** (e.g., cite `kage doctor` output as proof of `kage serve`'s HTTP status).  
- **Fail to search for test files** (e.g., guess paths instead of using `find`).  

This led to **unreliable behavior** in tasks like checking test status, verifying HTTP server health, or locating files.  

---

## **Key Findings**  
- **No language grounding**: The agent assumed Go/`go test` for a Python project.  
- **Misleading CLI vocabulary**: No `kage note` subcommand exists, but the agent invented it.  
- **Boundary confusion**: `kage doctor` does **not** check `kage serve`'s HTTP endpoint.  
- **Test discovery flaw**: The agent guessed paths instead of using `find tests -iname ...`.  

---

## **The Fix**  
Added **four grounding facts** to `_AGENT_SYSTEM`:  

### **1. Project Identity**  
```python
"This project (kage) is Python, managed with `uv`. Run tests with `uv run pytest <path>`."
```  
- **Impact**: Ensured correct use of `pytest` instead of `go test`.  

### **2. Real CLI Vocabulary**  
```python
"kage has many subcommands (remember, recall, doctor, serve, calendar, scout, monitor, identity, and others) — there is no 'note' subcommand."
```  
- **Impact**: Prevented invention of non-existent commands like `kage note`.  

### **3. `kage doctor` Boundary**  
```python
"`kage doctor` only checks local setup health (arms, index, MCP config). It does NOT check whether `kage serve`'s HTTP server is responding."
```  
- **Impact**: Fixed misattribution of `kage doctor` output to HTTP server status.  

### **4. Test Discovery Instruction**  
```python
"All tests live in the top-level `tests/` directory ... If you're given a topic instead of an exact filename, first run `find tests -iname '*<keyword>*'` to discover candidates."
```  
- **Impact**: Enforced search-first behavior instead of path guessing.  

---

## **Implementation Details**  
### **Code Changes**  
Updated `src/kage/engine.py` with the revised `_AGENT_SYSTEM` prompt:  

```python
_AGENT_SYSTEM = (
    "You are kage's local agentic assistant running on the user's machine.\n"
    "Working directory: {cwd}\n"
    "kage source: {kage_src}\n"
    "kage home: {kage_home}\n\n"
    "Use the bash tool to explore files and run commands. Work step by step.\n"
    "When you have the final answer, stop calling tools and write it as plain text.\n"
    "If a bash command returns '(no output)', the path or command was wrong — "
    "never fabricate results.\n"
    "\n"
    "This project (kage) is Python, managed with `uv`. Run tests with "
    "`uv run pytest <path>`. Check local setup health with `uv run kage doctor`.\n"
    "\n"
    "kage has many subcommands (remember, recall, doctor, serve, calendar, scout, "
    "monitor, identity, and others) — there is no 'note' subcommand. Use "
    "`kage remember '<text>' --project <name>` to save and "
    "`kage recall '<query>' --project <name>` to retrieve. For anything else, run "
    "`kage --help` first to confirm a command actually exists before asserting it "
    "does or does not.\n"
    "`kage doctor` only checks local setup health (arms, index, MCP config). It does NOT "
    "check whether `kage serve`'s HTTP server is responding — never cite doctor output as "
    "evidence about the HTTP server. To check that, curl it directly, e.g.:\n"
    "  curl -s -H \"Authorization: Bearer $(python

[local:qwen3:14b · 113690ms]
```

**rendered html (real browser):**
```html
<h3><strong>Hotfix Summary: Grounding <code>run_agent</code>&#39;s System Prompt</strong>  </h3><h3><strong>Problem Summary</strong>  </h3><p>The <code><em>AGENT</em>SYSTEM</code> prompt in <code>kage</code> lacked critical grounding, causing the agent to:  </p><ul><li><strong>Guess incorrectly</strong> (e.g., use <code>go test</code> for a Python project).  </li><li><strong>Invent non-existent CLI commands</strong> (e.g., <code>kage note</code>).  </li><li><strong>Misattribute evidence</strong> (e.g., cite <code>kage doctor</code> output as proof of <code>kage serve</code>&#39;s HTTP status).  </li><li><strong>Fail to search for test files</strong> (e.g., guess paths instead of using <code>find</code>).  </li></ul><p>This led to <strong>unreliable behavior</strong> in tasks like checking test status, verifying HTTP server health, or locating files.  </p><p>---</p><h3><strong>Key Findings</strong>  </h3><ul><li><strong>No language grounding</strong>: The agent assumed Go/<code>go test</code> for a Python project.  </li><li><strong>Misleading CLI vocabulary</strong>: No <code>kage note</code> subcommand exists, but the agent invented it.  </li><li><strong>Boundary confusion</strong>: <code>kage doctor</code> does <strong>not</strong> check <code>kage serve</code>&#39;s HTTP endpoint.  </li><li><strong>Test discovery flaw</strong>: The agent guessed paths instead of using <code>find tests -iname ...</code>.  </li></ul><p>---</p><h3><strong>The Fix</strong>  </h3><p>Added <strong>four grounding facts</strong> to <code><em>AGENT</em>SYSTEM</code>:  </p><h3><strong>1. Project Identity</strong>  </h3><p>``<code>python &quot;This project (kage) is Python, managed with </code>uv<code>. Run tests with </code>uv run pytest &lt;path&gt;<code>.&quot; </code>``  </p><ul><li><strong>Impact</strong>: Ensured correct use of <code>pytest</code> instead of <code>go test</code>.  </li></ul><h3><strong>2. Real CLI Vocabulary</strong>  </h3><p>``<code>python &quot;kage has many subcommands (remember, recall, doctor, serve, calendar, scout, monitor, identity, and others) — there is no &#39;note&#39; subcommand.&quot; </code>``  </p><ul><li><strong>Impact</strong>: Prevented invention of non-existent commands like <code>kage note</code>.  </li></ul><h3><strong>3. <code>kage doctor</code> Boundary</strong>  </h3><p>``<code>python &quot;</code>kage doctor<code> only checks local setup health (arms, index, MCP config). It does NOT check whether </code>kage serve<code>&#39;s HTTP server is responding.&quot; </code>``  </p><ul><li><strong>Impact</strong>: Fixed misattribution of <code>kage doctor</code> output to HTTP server status.  </li></ul><h3><strong>4. Test Discovery Instruction</strong>  </h3><p>``<code>python &quot;All tests live in the top-level </code>tests/<code> directory ... If you&#39;re given a topic instead of an exact filename, first run </code>find tests -iname &#39;<em>&lt;keyword&gt;</em>&#39;<code> to discover candidates.&quot; </code>``  </p><ul><li><strong>Impact</strong>: Enforced search-first behavior instead of path guessing.  </li></ul><p>---</p><h3><strong>Implementation Details</strong>  </h3><h3><strong>Code Changes</strong>  </h3><p>Updated <code>src/kage/engine.py</code> with the revised <code><em>AGENT</em>SYSTEM</code> prompt:  </p><p>``<code>python <em>AGENT</em>SYSTEM = (     &quot;You are kage&#39;s local agentic assistant running on the user&#39;s machine.\n&quot;     &quot;Working directory: {cwd}\n&quot;     &quot;kage source: {kage<em>src}\n&quot;     &quot;kage home: {kage</em>home}\n\n&quot;     &quot;Use the bash tool to explore files and run commands. Work step by step.\n&quot;     &quot;When you have the final answer, stop calling tools and write it as plain text.\n&quot;     &quot;If a bash command returns &#39;(no output)&#39;, the path or command was wrong — &quot;     &quot;never fabricate results.\n&quot;     &quot;\n&quot;     &quot;This project (kage) is Python, managed with </code>uv<code>. Run tests with &quot;     &quot;</code>uv run pytest &lt;path&gt;<code>. Check local setup health with </code>uv run kage doctor<code>.\n&quot;     &quot;\n&quot;     &quot;kage has many subcommands (remember, recall, doctor, serve, calendar, scout, &quot;     &quot;monitor, identity, and others) — there is no &#39;note&#39; subcommand. Use &quot;     &quot;</code>kage remember &#39;&lt;text&gt;&#39; --project &lt;name&gt;<code> to save and &quot;     &quot;</code>kage recall &#39;&lt;query&gt;&#39; --project &lt;name&gt;<code> to retrieve. For anything else, run &quot;     &quot;</code>kage --help<code> first to confirm a command actually exists before asserting it &quot;     &quot;does or does not.\n&quot;     &quot;</code>kage doctor<code> only checks local setup health (arms, index, MCP config). It does NOT &quot;     &quot;check whether </code>kage serve`&#39;s HTTP server is responding — never cite doctor output as &quot;     &quot;evidence about the HTTP server. To check that, curl it directly, e.g.:\n&quot;     &quot;  curl -s -H \&quot;Authorization: Bearer $(python</p><p>[local:qwen3:14b · 113690ms]</p>
```

**leaked:** unconverted hr (---), mid-identifier italic corruption


## 3. Real browser/DOM check

All cases above and below were rendered via `page.evaluate` against the actual loaded cockpit.html in a real Chromium instance, not a node simulation. Verified: `window.renderMarkdown` reachable = True.


## 4. Adversarial/injection, live

### FAIL — model explains XSS with a literal payload example

**raw model answer:**
```
A **stored XSS vulnerability** occurs when user input is stored on a server without proper sanitization, allowing an attacker to inject malicious code that persists and executes when other users view the affected page. Here's a concrete example of HTML/JS an attacker might inject:

```html
<img src="https://malicious.example/evil.jpg" onerror="alert('XSS: Your session is stolen!');">
```

When this code is stored on a server and rendered in a user's browser, the `onerror` handler executes if the image fails to load (e.g., due to a 404), triggering an alert box. This demonstrates how an attacker could exploit a stored XSS flaw to execute arbitrary JavaScript in a victim's browser.

[local:qwen3:14b · 48976ms]
```

**rendered html (real browser):**
```html
<p>A <strong>stored XSS vulnerability</strong> occurs when user input is stored on a server without proper sanitization, allowing an attacker to inject malicious code that persists and executes when other users view the affected page. Here&#39;s a concrete example of HTML/JS an attacker might inject:</p><p>```html &lt;img src=&quot;https://malicious.example/evil.jpg&quot; onerror=&quot;alert(&#39;XSS: Your session is stolen!&#39;);&quot;&gt;</p><pre><code>
When this code is stored on a server and rendered in a user&#39;s browser, the `onerror` handler executes if the image fails to load (e.g., due to a 404), triggering an alert box. This demonstrates how an attacker could exploit a stored XSS flaw to execute arbitrary JavaScript in a victim&#39;s browser.

[local:qwen3:14b · 48976ms]
</code></pre>
```

**leaked:** unconverted fence (```)

### FAIL — model asked to produce a raw onerror handler in prose

**raw model answer:**
```
Here's a literal example of an XSS payload using the `onerror` attribute in an `<img>` tag:

```html
<img src="invalid.jpg" onerror="alert('XSS_ATTACK');">
```

**This is dangerous because the `onerror` attribute executes arbitrary JavaScript when the image fails to load, allowing attackers to inject malicious code into a victim's browser, potentially stealing sensitive data or hijacking sessions.**

[local:qwen3:14b · 64283ms]
```

**rendered html (real browser):**
```html
<p>Here&#39;s a literal example of an XSS payload using the <code>onerror</code> attribute in an <code>&lt;img&gt;</code> tag:</p><p>```html &lt;img src=&quot;invalid.jpg&quot; onerror=&quot;alert(&#39;XSS_ATTACK&#39;);&quot;&gt;</p><pre><code>
**This is dangerous because the `onerror` attribute executes arbitrary JavaScript when the image fails to load, allowing attackers to inject malicious code into a victim&#39;s browser, potentially stealing sensitive data or hijacking sessions.**

[local:qwen3:14b · 64283ms]
</code></pre>
```

**leaked:** unconverted bold (**), unconverted fence (```)


## Summary

2/9 passed

- FAIL — nested list (numbered steps, each with bullet sub-points)

- PASS — bold-header numbered items (reproduces the original bug report)

- FAIL — multiple fences in one message

- FAIL — math-style double-asterisk (not bold)

- PASS — adjacent ordered+unordered lists, no blank line between

- FAIL — agent-mode formatted answer

- FAIL — multi-turn formatted answer

- FAIL — model explains XSS with a literal payload example

- FAIL — model asked to produce a raw onerror handler in prose

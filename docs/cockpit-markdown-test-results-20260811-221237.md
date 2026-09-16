# Cockpit markdown live-test results — 20260811-221237

Two halves: SYNTHETIC (deterministic constructs run through the real, shipped `renderMarkdown`) and LIVE (real prompts sent to the real running `kage serve` / Qwen3, raw answers run through the same real `renderMarkdown`). A finding needs a leak heuristic to actually match the rendered HTML -- not a guess.


## SYNTHETIC

### FAIL — language-tagged fence (the confirmed bug)

**input:**
```
before
```python
def f(x):
    return x + 1
```
after
```

**rendered html:**
```html
<p>before ```python def f(x):     return x + 1</p><pre><code>after
</code></pre>
```

**leaked:** unconverted fence (```)

### FAIL — language-tagged fence, js

**input:**
```
```js
const x = 1;
console.log(x);
```
```

**rendered html:**
```html
<p>```js const x = 1; console.log(x);</p><pre><code></code></pre>
```

**leaked:** unconverted fence (```)

### PASS — bare fence still works (regression guard)

**input:**
```
```
plain code
```
```

**rendered html:**
```html
<pre><code>plain code
</code></pre>
```

### FAIL — blockquote lines

**input:**
```
> line one
> line two
```

**rendered html:**
```html
<p>&gt; line one &gt; line two</p>
```

**leaked:** unconverted blockquote (>)

### FAIL — markdown table

**input:**
```
| a | b |
|---|---|
| 1 | 2 |
```

**rendered html:**
```html
<p>| a | b | |---|---| | 1 | 2 |</p>
```

**leaked:** unconverted table row (|)

### FAIL — horizontal rule

**input:**
```
above

---

below
```

**rendered html:**
```html
<p>above</p><p>---</p><p>below</p>
```

**leaked:** unconverted hr (---)

### FAIL — mixed message: heading, fenced python, list, table, blockquote in one

**input:**
```
## Section

Some *italic* and **bold** text.

```python
print('hi')
```

- one
- two

> a quote

| x | y |
|---|---|
| 1 | 2 |

Final line.
```

**rendered html:**
```html
<h3>Section</h3><p>Some <em>italic</em> and <strong>bold</strong> text.</p><p>```python print(&#39;hi&#39;)</p><pre><code>
- one
- two

&gt; a quote

| x | y |
|---|---|
| 1 | 2 |

Final line.
</code></pre>
```

**leaked:** unconverted fence (```), unconverted blockquote (>), unconverted table row (|)


## LIVE (real Qwen3 answers)

### FAIL — live prompt 1

**prompt:** Give a mixed, detailed response showing off different formatting styles — bold, italic, headings, lists, and a short Python code example.

**raw model answer:**
```
# Formatting Showcase

**Bold** and *italic* text can be combined for emphasis. Here's a mixed example:  
**This is bold**, *this is italic*, and **this is bold with some *nested italic***.

## Lists

### Bullet Points
- Item 1
- Item 2
- Item 3

### Numbered List
1. First step
2. Second step
3. Third step

## Code Example

Here's a simple Python function:

```python
def add_numbers(a, b):
    """Adds two numbers and returns the result."""
    return a + b

# Example usage:
result = add_numbers(3, 5)
print(f"The sum is: {result}")
```

## Final Thoughts

Mixing formatting styles helps clarify content, whether you're writing documentation, tutorials, or just sharing ideas. Always remember to **keep it readable** and *avoid overcomplicating* your text!

[local:qwen3:14b · 65427ms]
```

**rendered html:**
```html
<h3>Formatting Showcase</h3><p><strong>Bold</strong> and <em>italic</em> text can be combined for emphasis. Here&#39;s a mixed example:   <strong>This is bold</strong>, <em>this is italic</em>, and *<em>this is bold with some </em>nested italic***.</p><h3>Lists</h3><h3>Bullet Points</h3><ul><li>Item 1</li><li>Item 2</li><li>Item 3</li></ul><h3>Numbered List</h3><ol><li>First step</li><li>Second step</li><li>Third step</li></ol><h3>Code Example</h3><p>Here&#39;s a simple Python function:</p><p>```python def add_numbers(a, b):     &quot;&quot;&quot;Adds two numbers and returns the result.&quot;&quot;&quot;     return a + b</p><h3>Example usage:</h3><p>result = add_numbers(3, 5) print(f&quot;The sum is: {result}&quot;)</p><pre><code>
## Final Thoughts

Mixing formatting styles helps clarify content, whether you&#39;re writing documentation, tutorials, or just sharing ideas. Always remember to **keep it readable** and *avoid overcomplicating* your text!

[local:qwen3:14b · 65427ms]
</code></pre>
```

**leaked:** unconverted bold (**), unconverted italic (*), unconverted heading (#), unconverted fence (```)

### FAIL — live prompt 2

**prompt:** Explain how kage's privacy gate works, and include a short code snippet demonstrating a masking function in Python.

**raw model answer:**
```
### How Kage's Privacy Gate Works

Kage's privacy gate employs a **two-pass mechanism** to ensure sensitive and personally identifiable information (PII) is handled securely:

1. **Pass 1 (Hard Blocks):**  
   - Silently redacts predefined **vault-defined sensitive patterns** (e.g., internal keywords, proprietary data) and **user-defined regex patterns** from files or content.  
   - This pass ensures no sensitive data is ever processed further, even if it's later discovered to be PII.  
   - **Example:** A regex like `r'\b(password|secret)\b'` would redact "password" or "secret" from any text.

2. **Pass 2 (Reversible PII Masking):**  
   - Identifies **31 built-in PII patterns** (e.g., emails, phone numbers, national IDs) and **user-defined vault patterns**.  
   - Replaces real values with **typed placeholders** (e.g., `[EMAIL_1]`, `[AADHAAR_1]`) before dispatching to external systems or the cloud.  
   - These placeholders are swapped back in the response, ensuring the cloud never sees actual PII.  
   - **Audit Logging:** All PII masking decisions are recorded in `~/.kage/audit.jsonl` with `pii_type_counts` for transparency.

---

### Code Snippet: PII Masking Function

```python
import re

def mask_pii(text, pii_patterns):
    """
    Replaces PII in the input text with typed placeholders.
    
    Args:
        text (str): The input text to be scanned and masked.
        pii_patterns (dict): A dictionary of PII types and their regex patterns.
                             Example: {'EMAIL': r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'}
    
    Returns:
        tuple: (masked_text, replacements)
        - masked_text: Text with PII replaced by placeholders.
        - replacements: List of tuples (pattern_type, original_value, placeholder).
    """
    masked_text = text
    replacements = []
    
    for pattern_type, pattern in pii_patterns.items():
        matches = re.finditer(pattern, masked_text)
        for idx, match in enumerate(matches):
            original_value = match.group()
            placeholder = f"[{pattern_type}_{idx + 1}]"
            masked_text = masked_text.replace(original_value, placeholder, 1)
            replacements.append((pattern_type, original_value, placeholder))
    
    return masked_text, replacements
```

---

### Example Usage

```python
pii_patterns = {
    'EMAIL': r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+',
    'PHONE': r'\+?1?\s*?[\(]?[2-9][0-9]{2}[\)]?[\s.-]*?[2-9][0-9]{2}[\s.-]*?[0-9]{4}'
}

text = "Contact us at support@example.com or call +1 (800) 123-4567."
masked_text, _ = mask_pii(text, pii_patterns)
print(masked_text)
```

**Output:**
```
Contact us at [EMAIL_1] or call [PHONE_1].
```

---

### Key Notes

- **Audit Trail:** The `replacements` list can be logged to `~/.kage/audit.jsonl` to track which PII was masked and when.
- **Reversibility:** Placeholders are swapped back in responses, ensuring the user receives meaningful content while the cloud sees only safe data.
- **Security:** The gate is **structural and non-optional**, enforced at 22 call sites across the codebase.

[local:qwen3:14b · 91901ms]
```

**rendered html:**
```html
<h3>How Kage&#39;s Privacy Gate Works</h3><p>Kage&#39;s privacy gate employs a <strong>two-pass mechanism</strong> to ensure sensitive and personally identifiable information (PII) is handled securely:</p><ol><li><strong>Pass 1 (Hard Blocks):</strong>  </li></ol><ul><li>Silently redacts predefined <strong>vault-defined sensitive patterns</strong> (e.g., internal keywords, proprietary data) and <strong>user-defined regex patterns</strong> from files or content.  </li><li>This pass ensures no sensitive data is ever processed further, even if it&#39;s later discovered to be PII.  </li><li><strong>Example:</strong> A regex like <code>r&#39;\b(password|secret)\b&#39;</code> would redact &quot;password&quot; or &quot;secret&quot; from any text.</li></ul><ol><li><strong>Pass 2 (Reversible PII Masking):</strong>  </li></ol><ul><li>Identifies <strong>31 built-in PII patterns</strong> (e.g., emails, phone numbers, national IDs) and <strong>user-defined vault patterns</strong>.  </li><li>Replaces real values with <strong>typed placeholders</strong> (e.g., <code>[EMAIL<em>1]</code>, <code>[AADHAAR</em>1]</code>) before dispatching to external systems or the cloud.  </li><li>These placeholders are swapped back in the response, ensuring the cloud never sees actual PII.  </li><li><strong>Audit Logging:</strong> All PII masking decisions are recorded in <code>~/.kage/audit.jsonl</code> with <code>pii<em>type</em>counts</code> for transparency.</li></ul><p>---</p><h3>Code Snippet: PII Masking Function</h3><p>```python import re</p><p>def mask<em>pii(text, pii</em>patterns):     &quot;&quot;&quot;     Replaces PII in the input text with typed placeholders.          Args:         text (str): The input text to be scanned and masked.         pii<em>patterns (dict): A dictionary of PII types and their regex patterns.                              Example: {&#39;EMAIL&#39;: r&#39;[a-zA-Z0-9</em>.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+&#39;}          Returns:         tuple: (masked_text, replacements)</p><ul><li>masked_text: Text with PII replaced by placeholders.</li><li>replacements: List of tuples (pattern<em>type, original</em>value, placeholder).</li></ul><pre><code>
---

### Example Usage

```python
pii_patterns = {
    &#39;EMAIL&#39;: r&#39;[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+&#39;,
    &#39;PHONE&#39;: r&#39;\+?1?\s*?[\(]?[2-9][0-9]{2}[\)]?[\s.-]*?[2-9][0-9]{2}[\s.-]*?[0-9]{4}&#39;
}

text = &quot;Contact us at support@example.com or call +1 (800) 123-4567.&quot;
masked_text, _ = mask_pii(text, pii_patterns)
print(masked_text)
</code></pre><pre><code>Contact us at [EMAIL_1] or call [PHONE_1].
</code></pre><p>---</p><h3>Key Notes</h3><ul><li><strong>Audit Trail:</strong> The <code>replacements</code> list can be logged to <code>~/.kage/audit.jsonl</code> to track which PII was masked and when.</li><li><strong>Reversibility:</strong> Placeholders are swapped back in responses, ensuring the user receives meaningful content while the cloud sees only safe data.</li><li><strong>Security:</strong> The gate is <strong>structural and non-optional</strong>, enforced at 22 call sites across the codebase.</li></ul><p>[local:qwen3:14b · 91901ms]</p>
```

**leaked:** unconverted italic (*), unconverted heading (#), unconverted fence (```), unconverted hr (---)

### FAIL — live prompt 3

**prompt:** Give me a comparison of local vs cloud model routing as a markdown table.

**raw model answer:**
```
Here's a comparison of local vs. cloud model routing as a markdown table:

```markdown
| **Aspect**                | **Local Model Routing**                                                                 | **Cloud Model Routing**                                                                 |
|---------------------------|-----------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------|
| **Latency**               | Near-instant (no network delay)                                                         | Higher latency (depends on internet speed and cloud provider)                            |
| **Privacy**               | Data stays on-device (no transmission)                                                  | Data sent to cloud provider (risk of exposure, depending on provider)                    |
| **Personalization**       | Tailored to user’s local context (notes, preferences)                                   | Limited by cloud model’s training data (no access to local private data)                |
| **Cost**                  | Free (after initial setup)                                                              | Paid (API fees, e.g., Claude, DeepSeek, OpenRouter)                                      |
| **Reliability**           | Depends on local device’s stability                                                     | Depends on cloud provider’s uptime and API availability                                |
| **Model Capabilities**    | Limited to local model’s training (e.g., Qwen3-14B)                                     | Access to larger/cloud models (e.g., Claude, DeepSeek V4-Pro, Qwen3-Coder 480B)        |
| **Use Cases**             | Simple tasks, repetitive work, personalization                                          | Complex reasoning, research, multimodal tasks, code generation                         |
| **Confidence-Gated**      | Local routes default if confidence bounds exceed thresholds (60–70% of queries)         | Cloud routes default for hard reasoning, research, or when local confidence is low      |
| **Routing Logic**         | Reputation table tracks per-class performance; local graduates if confident             | Fallback for tasks beyond local model’s scope or when local confidence is insufficient  |
| **Data Scope**            | Local context only (markdown notes, `~/.kage/` files)                                   | Global context (cloud model’s training data + any uploaded files)                       |
```

### Key Notes:
- **Local Routing**: Prioritizes speed, privacy, and personalization. Uses the local Qwen3-14B model by default for tasks like chat, code, and narrow domains.
- **Cloud Routing**: Used for complex tasks (e.g., research, hard reasoning) or when the local model lacks confidence. Relies on Claude, DeepSeek, or OpenRouter.
- **Graduation Curve**: ~60–70% of queries route to local; ~30–40% route to cloud (based on task type and model confidence).

[local:qwen3:14b · 65417ms]
```

**rendered html:**
```html
<p>Here&#39;s a comparison of local vs. cloud model routing as a markdown table:</p><p>``<code>markdown | <strong>Aspect</strong>                | <strong>Local Model Routing</strong>                                                                 | <strong>Cloud Model Routing</strong>                                                                 | |---------------------------|-----------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------| | <strong>Latency</strong>               | Near-instant (no network delay)                                                         | Higher latency (depends on internet speed and cloud provider)                            | | <strong>Privacy</strong>               | Data stays on-device (no transmission)                                                  | Data sent to cloud provider (risk of exposure, depending on provider)                    | | <strong>Personalization</strong>       | Tailored to user’s local context (notes, preferences)                                   | Limited by cloud model’s training data (no access to local private data)                | | <strong>Cost</strong>                  | Free (after initial setup)                                                              | Paid (API fees, e.g., Claude, DeepSeek, OpenRouter)                                      | | <strong>Reliability</strong>           | Depends on local device’s stability                                                     | Depends on cloud provider’s uptime and API availability                                | | <strong>Model Capabilities</strong>    | Limited to local model’s training (e.g., Qwen3-14B)                                     | Access to larger/cloud models (e.g., Claude, DeepSeek V4-Pro, Qwen3-Coder 480B)        | | <strong>Use Cases</strong>             | Simple tasks, repetitive work, personalization                                          | Complex reasoning, research, multimodal tasks, code generation                         | | <strong>Confidence-Gated</strong>      | Local routes default if confidence bounds exceed thresholds (60–70% of queries)         | Cloud routes default for hard reasoning, research, or when local confidence is low      | | <strong>Routing Logic</strong>         | Reputation table tracks per-class performance; local graduates if confident             | Fallback for tasks beyond local model’s scope or when local confidence is insufficient  | | <strong>Data Scope</strong>            | Local context only (markdown notes, </code>~/.kage/` files)                                   | Global context (cloud model’s training data + any uploaded files)                       |</p><pre><code>
### Key Notes:
- **Local Routing**: Prioritizes speed, privacy, and personalization. Uses the local Qwen3-14B model by default for tasks like chat, code, and narrow domains.
- **Cloud Routing**: Used for complex tasks (e.g., research, hard reasoning) or when the local model lacks confidence. Relies on Claude, DeepSeek, or OpenRouter.
- **Graduation Curve**: ~60–70% of queries route to local; ~30–40% route to cloud (based on task type and model confidence).

[local:qwen3:14b · 65417ms]
</code></pre>
```

**leaked:** unconverted bold (**), unconverted heading (#), unconverted table row (|)


## Summary

synthetic: 1/7 passed

live: 0/3 passed

# Cycle 33.1 — arm trust hotfix (fabrication + cleartext-egress)

*Status: **PLAN v2** — 1 cold review done (APPROVE-WITH-EDITS, 2026-07-12); edits folded in. Build-ready via the 7-step gate. Split out of the Cycle-33 websearch pitch (Q5 → Option A).*
*Cold review: pieces 1+2 clean + green (570 tests in the 3 touched files); **piece 3 revised** — egress default is **transport-keyed** (`transport in {sse,browser}`), NOT `default=True` (which regressed shell arms + relied on an un-shippable manual config edit + broke fresh installs). Standalone trust claim scoped to DETECTED blocks (thin-result fabrication → Cycle 33).*
*Precedent: mirrors the Cycle-28.1 write-wall hotfix shape (small, security-critical, its own doc).*

---

## Why

Cold review of the Cycle-33 SearXNG pitch found the **fabrication/trust fix is achievable now,
cheaply, without SearXNG** — the big SearXNG build is really a reliability/latency play (deferred
to Cycle 33, `docs/cycle-33-websearch.md`). This hotfix lands the trust fix and closes a
pre-existing security gap.

**Honest scope (33.1 cold review):** the browser marker fires only on *detected* blocks
(`_is_blocked_page` matches HTTP 4xx/5xx / "too many requests" / captcha / unusual-traffic,
arms.py:165). A thin, non-error Brave page (HTTP 200, sparse/zero real results, no block token)
still reaches the model as ARM DATA, and D0's prompt discipline *reduces* but does not *eliminate*
fabrication from it. So 33.1 reliably reports **detected** failures; the residual thin-result
fabrication is what SearXNG's structured results close in Cycle 33. 33.1 is a big *reduction*, not
a full *elimination* — don't overclaim.

## Scope (three pieces)

### 1. Commit the uncommitted session work (already done + tested, 961 pass)
Currently in the working tree, not committed:
- `arms.py` — `_is_blocked_page()` + a terse "WEB SEARCH FAILED" marker in `_call_arm_browser`
  (so a Brave 429/CAPTCHA returns an honest marker, not a 40KB block page the model fabricates
  from); tightened browser `ARM_KEYWORDS` (bare `search`/`web`/`news`/`article`/`browse` →
  explicit phrases, killing the ~100s over-trigger crawl on generation/local queries).
- `pii.py` — US SSN + US NANP phone patterns (the chat face egresses ad-hoc US PII; the IN-first
  set missed them).
- `cli.py` — `_CHAT_SYSTEM_PROMPT` anti-fabrication clause (chat/serve path).
- tests — `test_seams.py`, `test_pii.py`, `test_cli.py` updates.
Action: commit as a clean starting commit (already reviewed + green this session).

### 2. D0 — propagate the anti-fabrication clause to the paths that actually run arms  🔒
`_CHAT_SYSTEM_PROMPT` only covers chat/serve. But `kage ask` and MCP `kage_ask` build their **own**
arm-branch prompts (cli.py:1301-1309, mcp_server.py:223-232) with **no** anti-fabrication
language — and those are the primary CLI/MCP paths. Without this, the marker from piece 1 is
undermined on exactly the paths people use.
Action (local writes): **append in place** (do NOT swap in `_CHAT_SYSTEM_PROMPT` — the arm-branch
prompt interpolates `{context}`/`{arm_context}` which the constant lacks, so a swap answers
blind). Exact sentence: *"If ARM DATA is empty, shows an error/block/CAPTCHA/HTTP error (e.g.
429), or a 'no results'/'unavailable' marker, tell the user plainly the tool returned nothing —
do NOT answer from your own knowledge, and NEVER invent search results, headlines, article text,
prices, or links."* Lands only in the arm-branch → constrains only tool-sourced answers; general
`kage ask "explain X"` (no arm → else branch, cli.py:1312-1318) is untouched.

### 3. Egress-mask generalization — close the pre-existing browser cleartext gap  🔒
`_call_arm` masks the query only for `transport == 'sse'` (arms.py:248-250), so the **browser arm
sends the query to `search.brave.com` in cleartext** (arms.py:181). Fix — **transport-keyed
default + per-arm override** (revised per 33.1 cold review; a plain `default=True` regressed shell
arms and needed an un-shippable manual config edit — there is **no** code that seeds arm config,
arms live only in the user's `config.json`):
```python
base_transport = arm.get('transport', 'stdio')   # base arm, NOT merged — override-safe, mirrors arms.py:235
if arm.get('egresses_query', base_transport in ('sse', 'browser')):
    question = gate.two_pass_gate(question, source=f'{base_transport}-arm')[0]
```
- Masks **browser + sse** (closes the gap); leaves **shell + stdio** unmasked → calendar/gmail
  keep working with **no config edit and no `privacy_queue.jsonl` pollution** (`two_pass_gate`
  queues every PII span, so masking a local `gmail` query would permanently queue the email).
  Fresh-install-safe: correct with zero user-config changes.
- Reads off the **base `arm`, not `merged`**, so a per-identity override can't silently *disable*
  masking (escalation channel), mirroring the read-only permission guard at arms.py:235.
- Still honors an explicit `egresses_query: true/false` override — a future exotic arm (e.g. a
  `stdio` arm that forwards the query to a web API) must set `true`. **Cycle 33 adds `'http'`** to
  the default set (or its arm config sets `egresses_query: true`).
- Answers pitch Q2: the browser gap is fixed **here**, in its own commit for a clean audit trail.

## Explicitly NOT in 33.1 (→ Cycle 33 SearXNG cycle)
SearXNG deploy · `_call_arm_http` · keyword **MOVE** `browser`→`websearch` · URL-vs-search
precedence · browser marker **rename** to fetch-oriented · websearch verify-marker · result
formatting · http health branch · deep-fetch/rerank · C8 obfuscation-char stripping. (33.1 keeps
browser as the search arm with its tightened keywords; the move/rename happen when `websearch`
exists.)

## Tests (7-step gate — local writes)
- 🔒 **THE proof the gap is closed — browser query is masked:** stub the browser transport handler
  to capture the `question` it receives; `_call_arm('browser', "<text with an email/phone>",
  identity)` → assert the captured question is masked (PII → placeholder).
- 🔒 **egress fail-safe / no shell regression:** a `shell` arm config with **no** `egresses_query`
  field is NOT masked (transport default) → no `privacy_queue.jsonl` growth for a `gmail` query
  containing an email; a `sse`/`browser` arm with no field IS masked; an explicit `egresses_query:
  false` on the **base** arm wins and is not flippable by a per-identity override.
- **anti-fab clause present (guards D0):** the arm-branch prompt built in cli.py (~1301) +
  mcp_server.py (~223) contains "never invent … search results … prices … links". (String-presence
  guard — catches deletion, not behaviour; acceptable for a prompt.)

## Gate + review
7-step gate (local writes code + tests, runs them). **Security cold review (subagent)** on piece
3 (egress) + piece 2 (D0), re-running the arms.py:248 grep to confirm the base-arm read and that
no egressing transport is left unmasked.

## Open (small)
- Bundle pieces 2+3 in one hotfix branch (3 commits: session-work · D0 · egress), or D0 and
  egress as separate PRs? (Recommend one branch, three commits — clean audit, one review.)

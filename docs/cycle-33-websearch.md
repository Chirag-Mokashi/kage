# Cycle 33 — `websearch` arm: local SearXNG-backed web search

*Status: **DRAFT v4** — 3 cold reviews done (all APPROVE-WITH-EDITS); all edits folded in. Build-ready via the 7-step gate once the §11 decisions are made — including the review-3 scoping question (Q5).*
*Author: cloud (session). Date: 2026-07-12.*
*Cold reviews: 2 (independent subagents, 2026-07-12, both APPROVE-WITH-EDITS).*
*— Review 1 (6 findings): required-fail-safe egress field; `http` health = new code; keyword-test enumeration; fabrication scope + answers/infoboxes; `_rerank` adapter; obfuscation-strip already partial.*
*— Review 2 (3 blocking + 4): (B1) anti-fabrication clause is absent on the `ask`/`mcp` prompts where `websearch` actually runs — slice 1 must add it; (B2) `egresses_query` must be read from the BASE arm (not `merged`) or an override silently disables masking, and it's default-mask/opt-out not "required"; (B3) the keyword move orphans the browser arm (`_detect_arms` has no URL detection) — needs a residual trigger; (4) SearXNG-down must return an honest marker, not `None` (else a misleading notes-refusal); (5) deployment needs a real `kage websearch install` spec; (6) blocking urlopen must pass `timeout=`; (7) test-enum fix + add a websearch over-trigger negative test.*
*— **SPLIT DECIDED 2026-07-12 (Q5 → Option A):** the fabrication/trust fix is extracted to a small hotfix **Cycle 33.1** (`docs/cycle-33.1-arm-trust-hotfix.md` — commit session work + D0 + egress-mask fix). **THIS doc is now the deferred RELIABILITY/LATENCY cycle** (native SearXNG + `_call_arm_http` + keyword MOVE + verify-marker + deep-fetch/rerank), to build after 33.1 lands. Re-frame §1/§2 accordingly: SearXNG kills the block *rate* + gives clean JSON + sub-10s latency; it is NOT the fabrication cure (33.1 is). Slice 1 here drops D0 (moved to 33.1) and inherits the `egresses_query` mechanism 33.1 introduces.*
*— Review 3 (in-depth, 2 must-fix I introduced in v3): (#1) §6↔§9 contradiction — shell arms MUST set `egresses_query: false` (default-True would mask + POLLUTE the privacy queue for local gmail/calendar queries); (#2) D0's "swap in `_CHAT_SYSTEM_PROMPT`" alternative would drop all MEMORY/ARM DATA (it has no `{context}` placeholders) — append in place instead; (#3) test-flip list was stale vs the uncommitted `test_browser_fires_on_explicit_web_queries`; (#4) add an anti-fab-clause regression test; (#5) URL+search query needs precedence (browser-only). Plus the **Q5 scoping challenge** (§11): the committed block-marker + D0 already deliver most of the fabrication fix — SearXNG may be a separate reliability/latency cycle, and slice 1 is over-scoped for one 7-step gate.*

---

## 1. Problem

kage's `browser` arm is the only "web search" path, and it is broken in a way that
breaks trust:

- It drives a **headless Playwright browser to scrape `search.brave.com`**, which
  intermittently returns a **429 / CAPTCHA / soft-block** page.
- On a block, qwen3 **fabricates** plausible attributed results (invented NASA
  headlines with fake Space.com/Reuters sources) — verified live, and **non-deterministic**
  (2 of 3 runs fabricated even after a prompt fix + an arm-layer block marker).
- It is **slow** (~40–100s: browser cold-start + a ~40KB block page bloating context).
- It **over-triggers** (loose keywords fired a web crawl on generation/local queries —
  since tightened in the Cycle-32 hotfix).

Root cause is structural: we **scrape a bot-hostile HTML page** and hand the model an
ambiguous blob. The fix is to (a) get **clean structured results from a source we control**,
and (b) make "no real results" a **deterministic** marker the model cannot fabricate *from* — thin/irrelevant results are handled
by the existing anti-fabrication prompt clause (an honest partial guarantee; see §5-D2).

## 2. Solution (one line)

A new **`websearch` arm** that queries a **self-hosted SearXNG** (native `uv` process on
`127.0.0.1`, no Docker) over **direct JSON HTTP**, verifies result presence deterministically,
and feeds ranked summaries into kage's existing gated answer path — with the `browser` arm
kept only for fetching a *specific* URL.

This is a **broker building block**, not a drop-in answer stack (Perplexica/Vane were
rejected — they replace kage's brain; kage *is* the brain).

## 3. Non-goals

- Not replacing kage's engine with an answer stack (no Perplexica/Firecrawl-as-service).
- Not a managed search API as primary (deliberate local-first / no-vendor / no-rug-pull
  choice — Brave killed its free tier Feb 2026; Jina→Elastic; Tavily→Nebius).
- Not deleting the `browser` arm (it stays for URL-fetch).
- Not production-scale search (personal, single-user, <50/day; occasional all-engine block
  is tolerated and handled gracefully).

## 4. Architecture overview

```
  user query
     |
     v
  _detect_arms  --("search the web"/"browser"/…)-->  websearch arm
     |                                                   |
     |  [mask query via two_pass_gate before egress] 🔒   |
     v                                                   v
  _call_arm_http  --HTTP GET-->  SearXNG (127.0.0.1:8888)  --> Google/DDG/Brave/Qwant/...
     |                               (native uv process, launchd)
     v
  JSON results  --> VERIFY (results==[] ? -> "no results" marker)   <-- fabrication killer
     |
     v  (slice 2: deep-fetch top 1-3 -> Crawl4AI extract -> chunk -> bge-rerank -> budget)
     v
  format: top-5 summaries + "untrusted content" banner
     |
     v
  guard.neutralize (inbound injection)  --> arm_context --> qwen3 (gated answer path)
```

Two-step search/fetch separation is the 2026 standard: **search returns summaries**;
**fetch (browser arm / slice-2) reads a chosen page**.

## 5. Detailed design

### A — Architecture & placement
- **A1** New `websearch` arm, separate from `browser` (browser = fetch-a-URL tool).
- **A2** **Direct JSON HTTP** to self-hosted SearXNG (not the MCP server — path is known;
  MCP adds 300–800ms of JSON-RPC overhead for no benefit here).
- **A3** New `_call_arm_http` transport handler; reuses `_detect_arms` / `_call_arm` /
  `_TRANSPORT_HANDLERS`. The **search** phrases move `browser` → `websearch`; **browser keeps a
  residual trigger** or it becomes dead code (cold-review #2, blocking #3): `_detect_arms`
  (arms.py:255-265) is pure substring match with **no URL detection**, and the browser's
  URL-fetch branch (arms.py:179) only runs if `browser` was already selected. Resolution: add a
  **URL-regex branch to `_detect_arms`** that selects `browser` when the query contains
  `https?://…`, and keep explicit fetch phrases (`browse to`, `open the website`) on `browser`;
  only the ambiguous *search* phrases (`search the web`, `look up online`, `latest news`, …) move
  to `websearch`. Without this, `kage ask "fetch https://…"` fires no arm. **Precedence
  (cold-review #3):** a query with BOTH a URL and a search phrase (`"search the web about
  https://x"`) must fire **browser ONLY**, not both — else double egress (SearXNG *and* Brave) +
  ~110s. Exact predicate: if `re.search(r'https?://', q)` → select `browser`, skip `websearch`;
  the two are mutually exclusive on a URL.
- **A4** Return ranked **summaries (title + snippet)**, not full-page dumps; prefix results
  with an **"untrusted external content" banner** (2026 injection-defense standard).
- **A5** Stable opaque result-IDs **deferred** (only needed for interactive fetch-by-choice).

### B — Deployment (native runtime, no Docker)
- **B1** **Native Python process on `127.0.0.1:8888`. No Docker, no VM, no Valkey, no compose.**
  (Rationale: SearXNG is a Python app; kage is already a uv/launchd project. Dropping Docker
  also avoids the documented "localhost is not universal" container-networking failure. Apple
  `container` 1.0 noted as a container fallback but unneeded.)
- **B2** Sequencing: **SimpleXNG (`uv run simplexng`)** first to validate fast; graduate to
  official SearXNG in a uv venv + granian if it proves flaky as a daemon (SimpleXNG is a
  10★ wrapper — fine to bootstrap, not to lean on long-term).
- **B3** `settings.yml`: `use_default_settings: true`; `secret_key` (`openssl rand -hex 32`);
  `server.limiter: false`; `search.formats: [html, json]`.
- **B4** Engines: broad set (Google, DuckDuckGo, Brave, Qwant, Bing, Wikipedia); prefer
  official-API engines where available. Per-engine transient blocks are expected and absorbed
  by breadth + the empty-marker.
- **B5** Botdetection: kage's HTTP call sends a **browser-like User-Agent** (SearXNG blocks
  curl/python-requests UAs even with the limiter off; localhost is already a trusted proxy).
- **B6** Lifecycle: **launchd LaunchAgent** (`RunAtLoad` + `KeepAlive` + logs), reusing the
  Monitor `ax-daemon` plist pattern. **Bind `127.0.0.1` only** (endpoint-scanning defense).
  kage does **not** manage the process beyond a health-check + graceful fallback.
- **B7** Deployment is a **code deliverable, not a pointer** (cold-review #2, finding #5). Slice 1
  ships **`kage websearch install / uninstall / status`**, mirroring `kage monitor install`
  (cli.py:2402-2430) + `_generate_ax_plist` (monitor.py:459). `install` must, in order:
  (1) install SearXNG (`uv run simplexng` bootstrap) ; (2) generate `settings.yml`
  (limiter off, `formats:[html,json]`, engines) + a `secret_key` (`openssl rand -hex 32`) written
  to a known path ; (3) generate the plist — note it runs an **external** `uv run simplexng`, so
  it needs `SEARXNG_SETTINGS_PATH` (or cwd) in `EnvironmentVariables` (no Monitor-plist precedent
  for env — new) ; (4) `launchctl bootstrap`. Enumerate this sequence in the build.

### C — Integration seams & security
- **C1** `_call_arm_http(arm_name, cfg, question, identity, timeout) -> str | None`; register
  `_TRANSPORT_HANDLERS['http']`. Flow: GET `{url}?q={masked}&format=json` (browser UA,
  **`urlopen(timeout=…)`** — not just `asyncio.timeout`) → parse `{title,url,content}` →
  **count results+answers+infoboxes** → empty → "no results" marker → format top-N summaries +
  banner → return. **On unreachable/timeout/HTTP-error → return a "web search unavailable" marker
  string, never `None`** (see D2 / blocking #4).
- **C2** Config: `arms.websearch = {enabled, transport: http, url, engines, results, timeout,
  permission: read, identity, health_command}`.
- **C3** Keywords: move the tightened web-intent phrase list `browser` → `websearch`.
- **C4** 🔒 **Egress mask** — see §6. The query egresses (SearXNG forwards it to Google et al.
  in cleartext), so it MUST be `two_pass_gate`-masked before dispatch.
- **C5** Inbound neutralize — **no new code**: `guard.neutralize` already covers `arm_context`
  on all four answer paths (`engine.py:51` serve, `cli.py:1270` ask, `mcp_server.py:205` mcp,
  `scout.py:505` scout). `websearch` output rides `arm_context`, so it inherits this.
- **C6** Write-after-search is already safe: write arms (calendar-write) are HITL
  propose→approve→execute and excluded from `_detect_arms`, so a search turn cannot auto-invoke
  a write (matches the 2026 "constrain tools after retrieved content" pattern by construction).
- **C7** Health check: **NEW `http` branch in `_check_arm_health` (arms.py:318)** — cold-review
  found it reads `health_command` only under `transport=='shell'`, so an `http` arm falls to the
  MCP path and always reports "unreachable". This is **new code, not reuse**: add an `http`
  branch that curls `127.0.0.1:8888`. Surfaced via `kage doctor`/`status`; audit via
  `_privacy._write_audit` (`arm_call` success/fail) like every arm.
- **C8** 🔒 Hardening (split): `guard.neutralize` **already** NFKC-normalizes + strips zero-width
  (guard.py:58-59). **Add now** — Unicode Tag (U+E0000–E007F), **bidi override/isolate only**
  (NOT plain RLM/LRM — blanket bidi stripping would mangle legit Arabic/Hebrew content, and
  `guard.neutralize` is shared by all 4 arm paths), and control chars. **Defer** —
  markdown-image / reference-link exfil neutralization (care not to mangle legit markdown; the
  PII egress gate already blocks the main channel).

### D — The pipeline (sliced)

**Slice 1 — snippet-only (validation + the fabrication fix):**
- **D0** 🔒 **Propagate the anti-fabrication clause to the paths `websearch` actually runs on**
  (cold-review #2, blocking #1). `_CHAT_SYSTEM_PROMPT` (cli.py:410-426) is used **only** on
  chat/serve (`engine.py`). But `websearch` fires via the shared `_detect_arms`/`_call_arm`, so
  `kage ask "search the web…"` (the *primary* CLI path) hits the inline prompt at
  **cli.py:1301-1309** and MCP `kage_ask` hits **mcp_server.py:224-231** — **neither has the
  "never invent search results / headlines / prices / links" language.** Fix: **append the
  anti-fab sentence to the existing arm-branch prompt in place** — do NOT swap in
  `_CHAT_SYSTEM_PROMPT` (cold-review #3): the arm-branch prompt *interpolates*
  `{context}`/`{arm_context}`, but `_CHAT_SYSTEM_PROMPT` is a static constant with no such
  placeholders, so swapping it ships the answer with **zero MEMORY and zero ARM DATA** (model
  answers blind). Exact sentence to append at cli.py:1301-1309 and mcp_server.py:224-231: *"If
  ARM DATA is empty, shows an error/block/CAPTCHA/HTTP error (e.g. 429), or a 'no
  results'/'unavailable' marker, tell the user plainly the tool returned nothing — do NOT answer
  from your own knowledge, and NEVER invent search results, headlines, article text, prices, or
  links."* It lands **only** in the arm-branch, so it constrains only tool-sourced answers;
  general `kage ask "explain X"` (no arm → else branch, cli.py:1312-1318) is untouched.
- **D1** SearXNG JSON → **top-5** results.
- **D2** **VERIFY (three states → all honest):**
  - *empty* = **no `results` AND no `answers`/`infoboxes`** (SearXNG JSON carries those too;
    counting `results` alone would discard a Wikipedia infobox) → terse "no results" marker.
  - *unreachable* (SearXNG down/timeout) → `_call_arm_http` returns a **"web search unavailable
    (SearXNG unreachable)" marker string, NOT `None`** (cold-review #2, blocking #4). Returning
    `None` empties `arm_context` and drops the answer into the notes-only branch
    (cli.py:1312-1318) → a misleading *"nothing in your notes covers this"* refusal for a web
    query, tool failure invisible (violates Transparent/Aware). A marker keeps ARM DATA honest.
  - *thin* (1–2 low-relevance non-empty results) → NOT covered by the marker; relies on the
    anti-fabrication prompt clause — **which today lives only in `_CHAT_SYSTEM_PROMPT` (chat/serve
    path).** See D0.
  Honest scope: marker = *hard* guarantee for empty/unreachable; prompt clause = *soft* for thin.
- **D3** Format: numbered summaries + banner, fit to qwen3's context via
  `budget.trim_notes_to_budget` (reuse, Cycle 31).
- **D4** No deep-fetch / no rerank (SearXNG's own ranking suffices for snippets). Proves the
  fabrication-fix + local search + **sub-10s** latency (vs the 100s Playwright path).

**Slice 2 — deep-fetch quality (reuse existing machinery):**
- **D5** Deep-fetch **top 1–3** URLs (selective — fetch, not search, is the latency bottleneck).
- **D6** Fetch+extract: **Crawl4AI (Apache-2.0, local, JS-capable, `fit_markdown`)** as the lead
  candidate; **trafilatura** (static-only, lightest) as fallback. Final pick at slice-2 build.
- **D7** Chunk (`chunk.py`) → rerank vs query (bge-reranker-v2-m3, gated by `cfg.rerank`) →
  budget-trim (`budget.py`). The reranker **model** is reused (no new dependency), but
  `retrieval._rerank(rows,…)` is coupled to the note-row tuple schema (reads `row[3]` path,
  `row[6]/row[7]` offsets) — web chunks need a **thin adapter** (synthetic rows via the `row[4]`
  text fallback), not a drop-in call (cold-review). ~10–20% grounding boost.
- **D8** Inbound `guard.neutralize` already covers fetched content (C5).

Config knobs: `results: 5`, `deepfetch: 0→3`, `rerank: true`. New dependency: Crawl4AI *or*
trafilatura (slice 2 only; reranker/sentence-transformers already present).

## 6. INVARIANT ENUMERATION — egress query-masking (🔒 the load-bearing security change)

**Rule:** any transport whose handler sends the query text off the machine MUST mask it via
`gate.two_pass_gate` first. The mask lives in `_call_arm` (`arms.py:248-250`). Real grep at
draft time:

```
arms.py:248:    if transport == 'sse':
arms.py:250:        question = gate.two_pass_gate(question, source='sse-arm')[0]
```

Enumeration of every registered transport and whether the query egresses:

| transport | handler            | query egresses? | masked today? |
|-----------|--------------------|-----------------|---------------|
| shell     | `_call_arm_shell`  | no (local osascript reads calendar/mail) | n/a |
| stdio     | `_call_arm_mcp`    | no (local subprocess)                    | n/a |
| sse       | `_call_arm_mcp`    | **yes** (remote MCP)                     | ✅ masked |
| browser   | `_call_arm_browser`| **yes** — `arms.py:181` builds `search.brave.com/search?q=` + `quote_plus(question)` | ❌ **UNMASKED (pre-existing gap)** |
| http (new)| `_call_arm_http`   | **yes** (SearXNG → engines)              | ❌ (to add) |

**Finding:** the current `if transport == 'sse'` condition **misses `browser`** — the browser
arm has been sending queries to Brave in cleartext. The fix must **NOT** be another transport
`==` set: egress is a property of *the arm*, not its wire protocol (a future `stdio`/`http` arm
that forwards the query would silently leak; `_call_arm_mcp` already sends `{'query': question}`
to its subprocess). Nor can we mask-*always* — masking a local-by-query arm (e.g. "meetings with
John" → calendar) would degrade it. And an **optional** `masks_query` flag is exactly how the
browser gap happened. **Resolution: the `egresses_query` mechanism lands in Cycle 33.1** (transport-keyed default,
`if arm.get('egresses_query', base_transport in ('sse','browser')):`, read off the **base `arm`,
NOT `merged`** — see 33.1 §3 + its cold review for why `default=True` was wrong). **Cycle 33 just
adds `'http'` to that default set** (or sets `egresses_query: true` on the `websearch` arm config)
— the chokepoint already exists. This mirrors the existing read-only permission
guard (arms.py:235 reads base `arm` "so arm_overrides cannot escalate permission"); reading
`merged` would let a per-identity override set `egresses_query: false` and **silently disable
masking** — an escalation channel. Default `True` = fail-safe on omission; an arm opts out only
by *explicitly* declaring `egresses_query: false`. This covers sse + browser + http + any future
egressing arm at one chokepoint. `shell` arms (calendar/gmail) **MUST
set `egresses_query: false`** — they genuinely don't egress the query (`_call_arm_shell` takes
`_question` unused, arms.py:96), and it is **not** a harmless no-op to mask them: `two_pass_gate`
(gate.py:158) **`append_queue`s every PII span** it finds, so a query like `search inbox from
john@example.com` — which never leaves the machine — would newly mask AND permanently queue the
email for privacy review on every call (a regression vs today, where only `sse` touches the
gate). So `false` on shell arms is *correct*, not cargo-cult (cold-review #3). Cold review must
re-run the grep **and** confirm the read is off base `arm`, not `merged`.

**Cold-review must independently re-run this grep** and confirm no egressing transport is left
unmasked (Cycle-28 shipped a broken invariant because the reviewer trusted the pitch's list; a
list that undercounts reads just as confidently as a correct one).

## 7. Security & egress analysis

- **Query egress (§6):** masked before leaving via `two_pass_gate`. Note SearXNG gives
  *unlinkability* (its IP, no cookies/ID, no logs), **not query secrecy** — Google still sees
  the query *text*, so PII masking is essential, not optional.
- **Inbound (untrusted web content):** `guard.neutralize` (delimiter-wrap + injection patterns)
  on all four paths (C5) + the untrusted banner (A4) + obfuscation-char stripping (C8).
- **Write-after-search:** structurally impossible to auto-trigger a write from a search turn
  (C6).
- **Network exposure:** SearXNG bound `127.0.0.1` only (B6) — not on `0.0.0.0`, per the
  endpoint-scanning threat and kage's localhost-only posture.
- **Licensing:** SearXNG (AGPL-3.0) runs as a **separate process reached over HTTP** — the
  arm's-length boundary keeps kage MIT-clean (same pattern as Odysseus). We do **not**
  `import searx`. Crawl4AI (Apache-2.0) is import-safe if chosen for slice 2.

## 8. Slice plan

- **Slice 1** (this cycle): SearXNG deploy (native + launchd) · `_call_arm_http` · egress-mask
  generalization (§6) · verify-marker · top-5 summary formatting · obfuscation-char stripping ·
  health/audit · keyword move. Ships the fabrication fix + local search.
- **Slice 2** (next): deep-fetch top 1–3 · Crawl4AI/trafilatura extract · chunk → bge-rerank →
  budget. Ships answer quality.
- **Deferred:** managed-API fallback (build the arm **source-agnostic** so it slots in; vendor
  chosen at build-time) · stable result-IDs · markdown-exfil neutralization.

## 9. Testing plan (7-step gate)

Local (Qwen3) writes all code/tests; cloud plans + reviews; local runs. Coverage:
- `_call_arm_http`: JSON parse → summaries; **empty results → marker** (the guarantee);
  browser-UA header set; timeout/`None` on unreachable SearXNG (graceful fallback).
- 🔒 **egress mask**: query is `two_pass_gate`-masked for `http` **and** `browser` **and** `sse`;
  assert `shell`/`stdio` are not masked. (Guards the §6 invariant against regression.)
- verify-marker: block/empty/all-errored SearXNG JSON → marker, never fabricated content.
- `guard.neutralize` still covers `websearch` output (all 4 paths).
- obfuscation-char stripping (C8): zero-width/tag/bidi stripped from inbound.
- keyword move: `websearch` fires on web intent; `browser` fires on a URL / fetch phrase.
  **Tests that MUST flip (cold-review #3 re-grep against the *uncommitted* tests — reviewer: DO
  NOT trust this list, re-grep yourself):**
  - `tests/test_seams.py:137` (`test_browser_keywords_tightened…` asserts "search the web" in
    *browser* kws) → repoint to `websearch`.
  - `tests/test_seams.py` `test_browser_fires_on_explicit_web_queries` (~148-153) asserts
    `browser` fires on "search the web for nasa news" / "look up online the weather" — **both move
    to websearch → this test fails; it was MISSING from the v3 list.** Repoint to `websearch`.
  - `tests/test_cli.py:5559` (`_detect_arms('search the web…') == ['browser']`; line drifted from
    5555/5560 in the uncommitted tree) → repoint to `websearch`.
  - **NOT** `test_browser_arm_keyword_no_overlap_with_gmail` (asserts `'browser' not in` for
    "check my inbox" — stays true).
- 🔒 **NEW regression tests (cold-review #3 — these guard the blocking fixes):**
  - **anti-fab clause present (guards D0/B1):** assert the arm-branch system prompt built in
    cli.py (~1301) AND mcp_server.py (~224) contains "never invent … search results … prices …
    links". Without this, a future edit silently reverts the fabrication fix.
  - **URL precedence (guards B3):** `_detect_arms("… https://x …")` selects `browser`, not
    `websearch`.
  - **over-trigger negative:** `websearch` does NOT fire on the non-web queries
    `test_seams.py:141` guards ("summarize this news article i pasted", …).
  - **egress fail-safe (guards B2):** an arm config omitting `egresses_query` still gets masked;
    a `shell` arm with `egresses_query: false` does not.
- **Cold reviews:** pitch (this doc, ≥1 independent subagent) + a security subagent pass on the
  egress-mask change (C4/§6) and the fabrication guarantee before the PR.

## 10. Ponytail notes / residual risks

- `websearch` keyword match is still substring-based (ceiling: no true intent understanding;
  upgrade path: Layer-4 intent routing). Acceptable — the costly false-positive (browser crawl)
  is already gone.
- Native SearXNG on macOS is community territory (docs are Docker/Linux-first) → small chance
  of a rough edge; mitigated by SimpleXNG and by skipping the Linux-y production bits
  (uwsgi/nginx) for a single-user localhost instance.
- SearXNG is personal-scale only; the occasional all-engine block is *by design* absorbed by
  the deterministic empty-marker (honest "no results", never fabricate).
- Snippet-only (slice 1) answers will be mediocre until slice-2 deep-fetch — set expectations.
  **Be precise (cold-review #2): slice 1 delivers the *fabrication fix* + a *latency proof*, NOT
  usable web answers.** Usable answers are slice 2. Don't imply otherwise.
- Blocking `urlopen` inside async `_prepare`: `asyncio.timeout()` will **not** cancel a blocking
  sync call — pass `timeout=` to `urlopen` directly; a slow SearXNG blocks the single event loop
  up to `timeout`. Tolerable for the sequential single-arm flow (precedent: `_get_google_token`,
  arms.py:56); ceiling → wrap in `asyncio.to_thread` if concurrency ever matters.
- Honest tension (cold-review #2): an always-on SearXNG web server is the **heaviest always-on
  dependency kage carries** — defensible for the capability, but not free against
  Silent/Invisible/minimal. Name it, don't hide it.
- B2 bootstraps a **security-sensitive egress path on SimpleXNG (10★, single-maintainer)**. Fine
  to *validate* on; make the graduation to official-native SearXNG a **slice-1 exit criterion**,
  not a vague "if it proves flaky."
- **Reconcile the three fabrication defenses (cold-review #3).** After this cycle there are: the
  committed browser `_is_blocked_page` marker, the new `websearch` "no results/unavailable"
  marker (D2), and the D0 prompt clause. Keep `_is_blocked_page` (a URL-fetch can also 429) but
  **rename its emitted string `"WEB SEARCH FAILED …"` (arms.py:192) to a fetch-oriented marker** —
  once `browser` = URL-fetch only, "web search failed" is mislabeled. `websearch` owns the search
  markers. Document which layer owns what, don't leave three overlapping defenses undocumented.
- All-engines-blocked (cold-review #3): SearXNG returns empty `results/answers/infoboxes` but a
  populated `unresponsive_engines` — optionally check it to emit the "unavailable" marker rather
  than "no results" (more honest). Minor.
- Arm-query masking is silent + pollutes the privacy queue (cold-review #3): unlike the ask-path
  cloud mask (cli.py:1297) there's no user echo, and `two_pass_gate` queues every PII-bearing
  *search term*. Consider a `source='websearch'` tag and/or not queueing arm-query hits, so a
  transient sensitive query doesn't become a permanent review entry with no notice.

## 11. Open questions for cold review

1. ~~Egress mask: transport set vs flag~~ — **RESOLVED (reviews #1+#2):** `if
   arm.get('egresses_query', True):` at the `_call_arm` chokepoint, read off the **base `arm`**
   (not `merged`), default-mask / explicit opt-out. See §6. Fully settled.
2. Should the `browser` egress gap be fixed **in this cycle** (bundled) or split into its own
   tiny hotfix PR for a clean audit trail?
3. Slice-1 result count (5) and slice-2 deep-fetch depth (1–3) — confirm defaults.
4. SimpleXNG vs official-native venv for the *first* deploy — accept the 10★ wrapper to move
   fast, or start on the robust path?
5. **(cold-review #3 — the big one) Split the cycle?** The committed `_is_blocked_page` marker +
   the D0 prompt clause already convert block-page fabrication into an honest failure on the
   *existing* browser search — i.e. **most of the trust/fabrication fix is achievable as a tiny
   hotfix today**, without SearXNG. SearXNG's real value is then *reliability* (killing the block
   rate), *clean JSON*, and *sub-10s latency* — a quality cycle, not the fabrication cure §1/§2
   imply. And slice 1 as written bundles a lot for one 7-step gate (launchd deploy + install CLI +
   settings/secret gen + `_call_arm_http` + egress generalization + verify-marker + formatting +
   http-health branch + keyword move + D0 + C8). **Option A:** ship *marker + D0 + keyword-tighten
   + egress-mask fix* as a small hotfix now; make SearXNG its own later cycle. **Option B:** keep
   as one cycle but drop C8 (obfuscation-strip, unrelated to fabrication) to a follow-up. This
   reframes §1/§2: SearXNG is the *reliability/latency* play; the *fabrication* fix is largely
   already in hand.

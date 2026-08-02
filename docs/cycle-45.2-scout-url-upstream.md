# Cycle 45.2 — Scout URL upstream fix

**Status:** **SHIPPED** (commit `cf4c7f6`, 2026-07-27; part of the v0.45.0 release; pushed to `origin/main` 2026-08-02). Pitch v3 — 2 cold reviews complete (4 blockers fixed total).
**Depends on:** none (independent of 45.1)
**Blocks:** 45.3 (Scout cockpit drawer needs source URLs to render clickable links)

---

## The gap

Every Scout fetcher (`_fetch_hn`, `_fetch_github`, `_fetch_reddit`, `_fetch_arxiv`, `_fetch_rss`) captures `url` per item. That URL is present in `items` and in `shortlisted` at [scout.py:500](src/kage/scout.py#L500). But it is never rendered to the integrator — [`_corpus_enriched()`](src/kage/scout.py#L449-L460) writes `[{source}] {title}\n{content}` without a URL line. The integrator's output cards (`### [source] Title`) therefore have no way to cite the source. Users reading `~/.kage/scout/YYYY-MM-DD.md` cannot click through to the original article, README, paper, or thread.

Concrete symptom: `~/.kage/scout/2026-07-26.md` shows 8 Tier 1 cards. Each card ends with `**Cycle candidate:** …`. Nowhere in any card is the source URL. To read the original arXiv paper the user must open a browser, retype the title, and hope Google finds it.

This is a data-plumbing bug, not a model bug. The URLs are already fetched; they just fall on the floor between `run()` and `_write_report()`.

## Approach — post-hoc header injection

At the report-write boundary, inject a `**Source:** <url>` line after each `### [source] Title` header. The URL is looked up from a `(source, title) → url` map built in `run()` from `items` (which includes both shortlisted and remaining-headline items — both tiers use the `###` header format per [_INTEGRATE_INSTRUCTION](src/kage/scout.py#L92-L120)).

**Why post-hoc, not upstream in the corpus:**
- LLMs demonstrably rewrite URLs (drop `www.`, add tracking params, hallucinate paths). Post-hoc lookup is deterministic.
- Zero token cost.
- The integrator's format is already locked (`### [source] Title` — stable across runs, driven by the `"use exactly"` clause in the instruction). Header regex is a stable seam.
- Same regex parses cards downstream ([scout.py:564 `line.startswith("### ")`](src/kage/scout.py#L564)) — we're reusing an already-load-bearing pattern.

**Why not modify the integrator instruction to include URLs:**
- Adds prompt-compliance risk (Qwen3 / openrouter-reason both occasionally drop optional fields).
- Doesn't recover URLs that the LLM rewrites.

## Design

### Change 1 — `run()` builds title→url map, injects, then calls `_write_report()`

[scout.py:546](src/kage/scout.py#L546) — injection happens in `run()`, before both `_write_report` and the deposit loop at line 552. This is the only correct placement: `_write_report` returns `None`, so injection inside it cannot update `final` for the deposit loop.

```python
# before
_write_report(mode, final)

# after
title_url_map = {(it["source"], it["title"]): it["url"] for it in items if it.get("url")}
if title_url_map:
    final, misses = _inject_sources(final, title_url_map)
    if misses:
        _privacy._write_audit({
            "type": "scout_url_inject_miss",
            "mode": mode,
            "count": len(misses),
            "cards": misses[:10],  # cap payload
            "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        })
_write_report(mode, final)
```

### Change 2 — module-level `_CARD_HEADER` + `_inject_sources()` helper

`_write_report()` signature stays `(mode: str, final: str) -> None` — no change.

New symbols to add near the top of the module (after imports, before the instruction strings):

```python
import re

# NOTE: [^\]]+ instead of \w+ — defensive against format drift where the model emits
# [full/repo-name] instead of [github]. \w+ would silently drop those cards.
_CARD_HEADER = re.compile(r"^### \[([^\]]+)\] (.+?)\s*$")


def _inject_sources(text: str, title_url_map: dict[tuple[str, str], str]) -> tuple[str, list[str]]:
    """Insert '**Source:** <url>' after each '### [source] Title' header.
    Returns (rewritten_text, cards_with_no_url) — the miss list feeds a fail-loud audit."""
    out, misses = [], []
    for line in text.splitlines(keepends=True):
        out.append(line)
        m = _CARD_HEADER.match(line.rstrip("\n"))
        if m:
            src, title = m.group(1), m.group(2).strip()
            url = title_url_map.get((src, title))
            if url:
                out.append(f"**Source:** {url}\n")
            else:
                misses.append(f"[{src}] {title}")
    return "".join(out), misses
```

**Why the miss list is capped at 10 in the audit:** the LLM can invent tier headers ("### [misc] Roundup") that were never in `items`. Auditing every one bloats `audit.jsonl` on a bad Scout run. Ten is enough to diagnose format drift; fail-loud enough to be visible; small enough not to spam.

**Why title uses `m.group(2).strip()`:** integrator may emit trailing whitespace before `\n`. The `_CARD_HEADER` pattern's `(.+?)\s*$` handles most cases; the `.strip()` is belt-and-suspenders.

### Change 3 — Tighten `_INTEGRATE_INSTRUCTION` source-tag constraint

**Cold review finding (2026-07-27):** A live `~/.kage/scout/2026-07-04.md` report showed the model emitting `### [obra/superpowers] — agentic skills framework` (repo path as source bracket) instead of `### [github] obra/superpowers`. This defeats the map key lookup.

**Cold review 2 finding (2026-07-27):** The first-pass fix code snippet pointed to `"Where [source] is one of: hn, arxiv, github, reddit, rss.\n"` as the insertion anchor. That line is on line 52 inside `_BROAD_INSTRUCTION`, NOT in `_INTEGRATE_INSTRUCTION`. The integrator instruction has `"### [source] Title\n"` at line 98 but no equivalent anchor. Fix: insert the constraint in `_INTEGRATE_INSTRUCTION` immediately after the `"### [source] Title\n"` line at line 98.

```python
_INTEGRATE_INSTRUCTION = (
    ...
    "### [source] Title\n"
    # ADD THIS LINE (after line 98):
    "IMPORTANT: [source] is always exactly one of these five tokens: hn, arxiv, github, reddit, rss — never a repository path, domain, or any other identifier.\n"
    ...
)
```

Note: `_BROAD_INSTRUCTION` (line 52) already has the `"Where [source] is one of:"` enumeration. The IMPORTANT constraint is new and targets the integrator only.

Combined with the `[^\]]+` regex (Change 2), this gives defense-in-depth:
- Instruction locks model behavior for new runs
- Regex catches any residual drift without silently dropping cards (logs a miss instead)

### Change 4 — Librarian card body now includes `**Source:**`

No additional code change. Because injection happens in `run()` at line 546 — before both `_write_report()` AND the deposit loop at line 552 — the modified `final` is what the deposit loop iterates. The `deposit_to_queue()` parser at [scout.py:564-573](src/kage/scout.py#L564-L573) segments cards by `###` headers and joins everything until the next header. The injected `**Source:**` line lands immediately after the header → naturally part of the card body → propagates to `librarian/queue/scout-*.md` for free. Librarian's approval → memory pipeline preserves it because it stores the card body verbatim.

**Why injection must be in `run()`, not `_write_report()`:** `_write_report` returns `None`. Injection inside it would only update the file on disk; the deposit loop at line 552 reads `final` from `run()`'s local scope, so it would see the uninjected text. Moving injection into `run()` before line 546 is the only path that puts URLs in both the `.md` file AND the Librarian queue.

## Cold-review results (2026-07-27, 2 passes, subagent)

### Pass 1 — re-verified all 7 checklist items + 8 code traces

| Check | Result | Evidence |
|---|---|---|
| Regex vs. real headers | ⚠ BLOCKER (fixed) | `[obra/superpowers]` in 2026-07-04 report — `/` fails `\w+`; fixed by `[^\]]+` |
| Title-normalization hazard | ⚠ BLOCKER (fixed) | Same event — map key `("obra/superpowers", "— agentic skills framework")` never matches; fixed by tightening instruction |
| `items` scope at line 546 | ✓ CONFIRMED | No rebinding between lines 469–546 |
| bootstrap/dry-run early-return | ✓ CONFIRMED | `return shortlist_text` at line 494, before `_write_report` at 546 |
| `**Source:**` survives to Librarian | ✓ CONFIRMED | `deposit_to_queue` stores card body verbatim; injected line lands inside body |
| Both tiers use `### [source] Title` | ✓ CONFIRMED | `_INTEGRATE_INSTRUCTION` lines 98 and 113 both specify `### [source] Title` |
| Audit type clash | ✓ CONFIRMED | `scout_url_inject_miss` is unique across all 6 existing audit types |
| Module-level `_CARD_HEADER` collision | ✓ CONFIRMED | No existing compiled regex at module level in scout.py |

### Pass 2 — re-verification + new angles

| Check | Result | Evidence |
|---|---|---|
| Regex vs. live headers (07-04, 07-05) | ✓ CONFIRMED | All `### [source] Title` headers match `[^\]]+` regex |
| GitHub title-rewrite rate | ⚠ WARNING (expected) | 07-04: `### [github] SearXNG` vs. `full_name="searxng/searxng"` — structural miss, fires audit; documented behavior |
| bootstrap/dry-run early-return | ✓ CONFIRMED | Same as pass 1 |
| `title_url_map` from `items` not `shortlisted` | ✓ CONFIRMED | Both tiers use `### [source] Title`; building from `items` covers all |
| `items` in scope at line 546 | ✓ CONFIRMED | Same as pass 1 |
| `_inject_sources` pure line-by-line | ✓ CONFIRMED | Non-matching lines pass through byte-for-byte |
| Audit type clash | ✓ CONFIRMED | Same as pass 1 |
| Change 3 anchor (`_INTEGRATE_INSTRUCTION`) | ⚠ BLOCKER (fixed) | Anchor `"Where [source] is one of:"` is at line 52 in `_BROAD_INSTRUCTION`, not `_INTEGRATE_INSTRUCTION`; fixed to anchor after `"### [source] Title\n"` at line 98 |
| Propagation to deposit loop | ⚠ BLOCKER (fixed) | `_write_report` returns `None`; injection inside it doesn't update `final` at line 552; fixed by moving injection into `run()` before line 546 |
| HN/arXiv/Reddit/RSS title formats | ✓ CONFIRMED | Natural-language titles; LLM typically preserves; GitHub is highest-miss-rate source |
| Tier 2 format confusion | ✓ CONFIRMED | Both tiers use `### [source] Title`; no ambiguity |
| Empty/falsy URL filtering | ✓ CONFIRMED | arXiv/RSS can emit `url=""`; caught by `if it.get("url")` in Change 1 |
| `_write_report` early-return paths | ✓ CONFIRMED | No early returns in `_write_report` body |

---

## What this does NOT do

- **Does not modify the integrator prompt.** No risk of prompt-compliance regression on any of the 5 cloud providers.
- **Does not touch the corpus.** No token-count change.
- **Does not add URL to `- [source] Title` line-item lists** if any survive from the old format. The `_INTEGRATE_INSTRUCTION` (v3) uses `### [source] Title` for both tiers, so this is not a live case; if the LLM regresses to dashed lists, the regex simply won't match those lines (no crash, audit records a miss).
- **Does not resolve URL rewrites by the LLM.** The map key is `(source, title)` — if the LLM invents/mangles a title, it misses. That's the intent: better to log the miss than silently paste a wrong URL.

## Tests — 5 new in `tests/test_scout.py`

All against `_inject_sources` (pure function, no I/O — trivial to test) plus one integration test through `_write_report`.

1. `test_inject_sources_injects_after_card_header` — one `### [github] octocat/hello` header, map has that entry → output line-by-line: header, then `**Source:** https://github.com/octocat/hello`, then rest.
2. `test_inject_sources_miss_records_card` — header exists in text, no entry in map → miss list contains `"[github] octocat/hello"`, output unchanged.
3. `test_inject_sources_multiple_cards` — 3 cards, 2 have URLs, 1 doesn't → 2 injected, 1 miss.
4. `test_inject_sources_ignores_non_card_lines` — text has `# H1`, `## H2`, `#### H4`, `- [source] item`, prose — regex matches only `### [source] title`.
5. `test_inject_sources_audit_miss_path` (unit) — call `_inject_sources` with a text containing 2 cards, map has only 1 entry → verify return value: rewritten text has Source line for the known card, miss list contains `"[github] unknown-repo"`. The `run()` caller writes the audit; this test verifies `_inject_sources` surfaces the miss correctly.

## Cold-review checklist

Independent cold-review pass (subagent) MUST verify:

1. **Regex actually matches every card the integrator emits.** Read the current output of `~/.kage/scout/2026-07-26.md` and re-check every `###` line against `_CARD_HEADER`. Any card the regex misses is a silent gap.
2. **The title→url map key `(source, title)` matches the format the LLM emits.** For `github`, the fetcher stores `item["full_name"]` (e.g. `octocat/hello`) as title. The integrator's card header must use the same string. Grep `~/.kage/scout/*.md` for `### [github]` and eyeball 5 titles vs. the last `_fetch_github` run.
3. **`_write_report` is only called in the run path** (not bootstrap/dry-run). Confirm `run()` early-returns before `_write_report` for those modes.
4. **`title_url_map` builds from `items`, not `shortlisted`.** Non-shortlisted items still appear in Tier 2 via the HEADLINES section and get their own `###` cards. Using `shortlisted` alone would miss half.
5. **`items` list survives to the `_write_report` call site.** Trace [scout.py:469](src/kage/scout.py#L469) → [scout.py:546](src/kage/scout.py#L546) — `items` is in scope; no rebinding, no filtering that would drop URL data.
6. **`_inject_sources` preserves trailing content unchanged.** For a card body containing `>` quote lines, `**bold**`, checkboxes — the function only touches lines matching `_CARD_HEADER`. All other lines pass through byte-for-byte.
7. **Audit event `scout_url_inject_miss` doesn't clash with existing audit types.** Grep `_write_audit` calls in `scout.py` — currently: `scout_fetch`, `scout_report`, `inbound_injection_flagged`, `scout_deposit_parse_error`, `scout_deposit_empty`. New name is unique.

## Dev workflow (per HARD GATE)

1. **PLAN code** → this doc (cloud) ✓
2. **COLD REVIEW pitch** → subagent (checklist above)
3. **WRITE code** → local (`kage ask` → openrouter-reason)
4. **REVIEW code** → cloud inline
5. **PLAN tests** → cloud (already sketched above)
6. **WRITE tests** → local (`kage ask` → openrouter-reason)
7. **REVIEW tests** → cloud inline
8. **RUN tests** → local (`uv run pytest tests/test_scout.py`)

## Rollback

Single-commit revert. No schema change, no migration, no config touch. Pre-existing scout reports on disk are unaffected (they're already written).

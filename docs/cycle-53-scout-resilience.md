# Cycle 53 — Scout resilience: provider fallback + pre-cloud checkpoint

*Status: EXECUTED + consolidated implementation cold review done, uncommitted. One real bug
found in that review (a fail-open promise the code didn't actually keep) and fixed. Tests green
(1411/1411 full suite, up from 1394). Not yet committed or released — see "Execution notes."*
*Date: 2026-08-07, design-reviewed 2026-08-08 (x2), executed 2026-08-08, implementation-reviewed
2026-08-08*
*Discipline: 7-step dev-workflow gate. Local writes code/tests; cloud reviews every slice.*

> **v2 changelog (cold review 1, human-requested — see CLAUDE.md's cross-model rule):** the
> review's one load-bearing finding ("Slice A's real defect") is fixed in this version. Six other
> checks — code citations, checkpoint data-completeness, mode-drift guard, 2 of 3 test-plan
> cases — independently re-verified and confirmed accurate. Two minor unaddressed edge cases
> (date/project drift across the checkpoint TTL window) surfaced and accepted, not fixed.
>
> **v3 changelog (cold review 2, human-requested, scoped to new angles only):** three more real
> gaps found and fixed — no atomic write specified for the checkpoint (now uses
> `warm.atomic_write_json`), no consistent key convention for the new audit events (now all use
> `"type"`, the majority existing convention), and "ordering guidance" being documentation-only
> with no way to notice a misconfigured chain silently favoring a shared-quota provider (now the
> `scout_report` audit event carries a `provider` field). Also corrected the pitch's own
> inaccurate claim that importing `cloud.py` into `scout.py` was a new dependency — it already is
> one (`scout.py:22`).

---

## The problem, from a real failure

`kage scout run -y`, run live 2026-08-06 through the cockpit, died like this:

```
litellm.exceptions.BadGatewayError: OpenAIException - Upstream error from Nvidia:
ResourceExhausted: Worker local total request limit reached (32/32)
```

That is not a kage bug. `openrouter-reason` points at a **free shared NIM pool** whose capacity
was saturated by other users at that moment. The provider was unavailable for maybe sixty
seconds.

The cost of those sixty seconds was the **entire run**:

- all 5 sources re-fetched from the network (HN, arXiv, GitHub, Reddit, RSS — `fetch`, `scout.py:238`)
- local Qwen3's whole shortlisting pass thrown away (`shortlist_text`, `scout.py:505`)
- every shortlisted item's **deep fetch** thrown away (`_fetch_full` per item, `scout.py:526`) —
  the most expensive stage, N more network round-trips plus a `guard._scout_triage` local-model
  call per item
- the seen-cache never advanced (`_update_cache` is at `scout.py:581`, *after* the cloud call),
  so a retry redoes all of the above from zero

Everything local succeeded. Everything local was discarded because one remote call failed.

**Two independent defects, both confirmed by reading the code, not inferred:**

1. **No fallback.** `cloud_provider` is a single scalar string, read at two sites
   (`scout.py:369` in `build_integrate_pipeline`, `scout.py:548` in `run` — the value is read
   twice, independently, for the LiteLLM and shell-llm paths). One string, no list, no loop, no
   try/except anywhere around provider selection in `scout.py`.
2. **No checkpoint.** `run()` (`scout.py:486-635`) is one function in one process. Nothing
   between Stage 1 and Stage 3 touches disk except telemetry (`_token_log`, `scout.py:511`,
   explicitly non-recoverable). If Stage 3 throws, Stages 1-2 are unrecoverable.

Defect 2 is the more serious one, and it is the one that would still hurt after fixing
defect 1 — a fallback chain that is *itself* exhausted still throws away all the local work.

---

## Appetite and shape

**Two slices. Nothing else.** Cycles 48 and 49 were each re-cut after cold review because v1
tried to fix everything at once; this pitch deliberately declines a third good idea (below) to
stay small.

```
   Slice A — provider fallback chain      (scout.cloud_provider: str | list[str])
   Slice B — pre-cloud checkpoint         (resume Stage 3 without redoing Stages 1-2)

   Declined this cycle — parallel source fetch (see "What this cycle does NOT do")
```

Slices are independent: A is useful without B, B is useful without A. Ship in that order —
A is smaller and its failure mode is more visible.

---

## A correction to my own earlier recommendation (recorded deliberately)

Mid-session I told Chirag that Scout should "point at the same router instead of building a
second fallback mechanism," referring to `router._candidates` + the try/on-`CloudError`/next
loop at `cli.py:1383-1403`.

**That was half wrong, and the wrong half matters.**

- `router._ROUTING_TABLE` (`router.py:25-31`) is keyed by **task class** — `code`,
  `reasoning`, `research`, `multimodal`, `chat`. Its whole purpose is matching a *kind of
  question* to models good at that kind. **Scout always performs exactly one task**
  (synthesise a shortlisted corpus into a tiered digest). There is no task class to look up.
  Reusing that table would mean inventing a fake task class to index it by.
- The **fallback loop's shape** (`for p in candidates: try ... except: continue`) is genuinely
  proven and worth copying.
- The loop's `except CloudError` clause is **not** reusable as written. `CloudError`
  (`cloud.py:21`) is raised by kage's own `_call_cloud`. Scout does not use `_call_cloud` —
  it goes through ADK/LiteLLM (`scout.py:560-567`) or `subprocess` (`scout.py:550-558`), which
  raise `litellm.exceptions.*` and `subprocess.*` respectively. Copying the except clause
  verbatim would produce a fallback chain that never catches anything and silently never fires.

So: **copy the pattern, not the table, and pick the exception set deliberately.** Recorded here
because a pitch that quietly builds something other than what was recommended out loud is how a
wrong assumption survives review.

---

## Slice A — provider fallback chain

### Config shape

`scout.cloud_provider` accepts **either** a string (today's shape, unchanged) **or** a list:

```jsonc
// today — still valid, still works
"scout": { "cloud_provider": "openrouter-reason" }

// new — ordered fallback chain
"scout": { "cloud_provider": ["openrouter-reason", "openrouter-claude", "openrouter-general"] }
```

Backwards compatibility is not optional here: `~/.kage/config.json` today holds a string, and
so does every test fixture and doc example.

### The seam

One new function, and the two existing read sites both route through it:

```python
def _provider_chain(cfg: dict) -> list[str]:
    """scout.cloud_provider as an ordered list. Accepts a bare string (legacy) or a list.
    Empty/malformed -> the historical single default, never an empty chain."""
    raw = cfg.get("scout", {}).get("cloud_provider", "openrouter-free")
    chain = [raw] if isinstance(raw, str) else [p for p in (raw or []) if isinstance(p, str)]
    return chain or ["openrouter-free"]
```

**Invariant enumeration** — every site that reads `scout.cloud_provider` today, grepped, not
recalled:

```
$ grep -n 'cloud_provider' src/kage/scout.py
369:    provider = cfg.get("scout", {}).get("cloud_provider", "openrouter-free")
548:    provider = cfg.get("scout", {}).get("cloud_provider", "openrouter-free")
```

Two sites. Both must move to `_provider_chain`. `build_integrate_pipeline` (369) currently
builds the pipeline for one provider — it gains a `provider` parameter so the caller (the
retry loop) picks, rather than the function re-reading config and disagreeing with its caller.
That parameter is the point: today the same key is read twice in two places, which is exactly
how a fallback loop could end up retrying the *same* provider forever.

**The parameter must be optional**, with `None` meaning "resolve `_provider_chain(cfg)[0]`":

```python
def build_integrate_pipeline(cfg: dict, provider: str | None = None) -> Workflow:
```

Verified against the real callers rather than assumed — grepped, not recalled:

```
$ grep -rn "build_integrate_pipeline" src/ tests/
src/kage/scout.py:367:  def build_integrate_pipeline(cfg: dict) -> Workflow:      <- definition
src/kage/scout.py:560:  ... build_integrate_pipeline(cfg) ...                     <- only prod caller
tests/test_scout.py:811: pipeline = scout.build_integrate_pipeline(cfg)           <- direct, 1 arg
tests/test_scout.py:  601, 858, 915, 980, 1040, 1147, 1182  (monkeypatched stubs)
```

`test_scout.py:811` calls it with a single positional argument. A **required** second parameter
breaks that test for no reason; an optional one leaves it passing untouched. The seven
monkeypatch stubs all use `lambda *a, **kw:` or `lambda *a:` signatures, so they already absorb
an extra positional either way — the direct caller at 811 is the only real constraint, and it
is the one that would have been missed by reasoning about this from memory.

### The loop

Stage 3 (`scout.py:541-567`) becomes:

```
for i, provider in enumerate(chain):
    try:
        final = <existing stage-3 body, shell-llm or LiteLLM branch, for THIS provider>
        break
    except Exception as exc:
        audit {"type": "scout_provider_failed", provider, error_class, error_str[:200], attempt: i}
        visible: ⚠ scout: <provider> failed (<class>) — trying <next>
        if provider is the last in chain:
            raise
```

**Audit key convention, resolved explicitly, not left to whichever local copies:** grepping
every `_privacy._write_audit` call already in `scout.py` shows the codebase itself is split —
`scout_fetch`, `scout_report`, `inbound_injection_flagged`, and `scout_url_inject_miss` key the
event name as `"type"`; `scout_deposit_parse_error` and `scout_deposit_empty` key it as
`"event"`. 4 of 6 existing sites use `"type"`. **All new events in this cycle use `"type"`** —
the majority convention, not the outlier. This cycle does not touch the two existing `"event"`
sites; fixing a pre-existing inconsistency is out of scope here.

Three deliberate calls:

- **Catch `Exception`, not a narrow tuple.** The failure surface spans
  `litellm.exceptions.*` (rate limit, bad gateway, auth), `subprocess.TimeoutExpired`,
  `ValueError` from `_litellm_target` on a misconfigured provider, and plain network errors.
  Enumerating that set precisely is guesswork that fails *closed* in the worst way — an
  uncaught type means no fallback at all, which is today's bug. The mitigation for the usual
  broad-except objection is the next two bullets.
- **Every attempt is audited AND visible.** A silent fallback chain is worse than no chain —
  it hides a dead provider for months. This repo has a standing fail-loud discipline
  (Cycle 30.3, Cycle 37); a swallowed exception with no signal violates it.
- **The last candidate re-raises.** A genuine bug (say a `TypeError` from a bad edit) still
  reaches the user with its real traceback rather than being converted into "all providers
  failed." Only the *intermediate* failures are absorbed.

### Slice A's real defect, found by cold review, fixed here

The review's central finding, and it is a real one: Scout's Stage 3 has **two branches**, and
only one of them can actually fail loudly.

The LiteLLM/ADK branch (`scout.py:559-567`) raises on failure — `litellm.exceptions.*`
propagates normally. The **shell-llm branch** (`scout.py:550-558`, used for `claude-opus` /
`claude-sonnet`) does not:

```python
result = _sp.run([command, "-p", instruction + "\n\n" + enriched],
                  capture_output=True, text=True, timeout=300)
final = result.stdout.strip()
```

No `try/except`. No returncode check. A nonzero exit, an auth failure, or — the exact scenario
this whole cycle exists because of — the `claude` CLI hitting its own OAuth quota cap, all
produce `final = ""`, not an exception. A fallback loop wrapped around this branch would never
see a failure to fall back *from*: it "succeeds" on the first provider with an empty report,
and the pre-existing `scout_deposit_empty` warning (`scout.py`, Cycle 30.3) fires instead of a
failover ever triggering. This defeats Slice A specifically for the provider type the pitch's
own "Ordering guidance" section already flags as the realistic risk (`claude-opus`/
`claude-sonnet` sharing this session's OAuth quota).

**Second, related defect, found chasing the first:** the same branch reads `pcfg.get("command")`
but never `pcfg.get("model")` — so `claude-opus-4-8` vs. `claude-sonnet-4-6` in
`~/.kage/config.json` makes **no difference**; the CLI runs with whatever its own last-used/default
model is. Not the cycle's original topic, but the same broken block is responsible for both, and
leaving it half-fixed (raises correctly, still ignores the configured model) would be a strange
place to stop.

**The fix, verified against the real CLI before writing it down (`claude --help`, not assumed):**
`-p`/`--print` and `--model <model>` are both real, current flags. `kage/cloud.py` already has a
correct implementation of exactly this dispatch — `_dispatch_shell_llm` (`cloud.py:78-88`):

```python
def _dispatch_shell_llm(pcfg: dict, key: str, system: str, messages: list[dict]) -> str:
    cmd = pcfg["command"]
    model = pcfg.get("model", "")
    prompt = system + "\n\n" + messages[-1]["content"]
    try:
        result = subprocess.run([cmd, "--print", "--model", model, prompt],
                                 capture_output=True, text=True, timeout=120)
    except (subprocess.TimeoutExpired, subprocess.SubprocessError, OSError) as exc:
        raise CloudError(f"shell-llm '{cmd}' failed: {exc}") from exc
    if result.returncode != 0 or not result.stdout.strip():
        raise CloudError(f"shell-llm '{cmd}' exited {result.returncode}: {result.stderr[:200]}")
    return result.stdout.strip()
```

This raises correctly, threads `model` through correctly, and is already covered by its own
existing tests (`cloud.py`'s dispatcher predates this cycle). The jugaad move is not to patch
Scout's parallel copy — it's to delete the parallel copy and call the one that already works:

```python
# scout.py Stage 3, shell-llm branch — replaces the inline _sp.run block
from kage import cloud as _cloud
# scout.py already imports DEFAULT_PROVIDERS from cloud.py (scout.py:22) — this adds a
# full-module import alongside it, not a new dependency on a previously-untouched module.

final = _cloud._dispatch_shell_llm(
    pcfg, key="", system=instruction, messages=[{"role": "user", "content": enriched}],
)
```

`_dispatch_shell_llm`'s `key` parameter is unused by the shell-llm path (the CLI carries its own
auth) — passed as `""` to match the signature, not read. `CloudError` (`cloud.py:21`) is a
subclass of `Exception`, so the fallback loop's `except Exception:` (below) catches it without
any special-casing — **this is exactly why the loop catches `Exception` broadly rather than a
narrow tuple**: a second exception type, from a second module, needs zero changes to the retry
logic to be handled correctly.

### Ordering guidance (config, not code) — plus one cheap enforcement hook

Chirag's chain should put **separately-billed** providers first and never include
`claude-opus`/`claude-sonnet` implicitly — those are `type: "shell-llm"` running the `claude`
CLI, which shares this session's OAuth quota pool (this is exactly the trap caught live on
2026-08-06, when `scout.cloud_provider` was found set to `claude-sonnet`). This is a
documentation point, not an enforcement point; a hardcoded provider denylist inside Scout would
be the wrong place for that policy. See `project_cycle45_4_agent_provider_policy` in memory —
a quota-pool allowlist is a real, separate, still-undrafted pitch, and this cycle does not
pre-empt it.

**Second cold review's finding, addressed:** documentation-only ordering guidance has a real gap
— nothing currently records *which* provider in a chain actually succeeded. A chain misconfigured
as `["claude-sonnet", "openrouter-reason"]` would succeed silently on the shared-quota provider
**every single run**, with no signal distinguishing it from a run that used the free pool — the
same silent-quota-burn failure mode this cycle exists to fix, just moved one level up the chain.
This violates the pitch's own stated fail-loud standard ("a silent fallback chain is worse than
no chain").

Fix, minimal — no new mechanism, one field on an audit event that already fires on every
successful run: `scout_report` (`scout.py:426-430`) gains `"provider": provider` alongside its
existing `type`/`mode`/`path` fields. This makes "which provider actually ran" visible in
`audit.jsonl` for free, and gives a future quota-policy pitch something real to check against
instead of inferring it from cost.

---

## Slice B — pre-cloud checkpoint

### Where to checkpoint, and why there

The checkpoint goes **after Stage 2, immediately before Stage 3** — not after Stage 1.

```
   fetch (5 sources, network)
        |
   Stage 1  ScoutBroad shortlist          local Qwen3
        |
   Stage 2  deep fetch per shortlisted    network x N + local triage x N   <-- most expensive
        |
   ====== CHECKPOINT HERE ======
        |
   Stage 3  ScoutIntegrate                cloud                            <-- the fragile one
```

Checkpointing after Stage 1 would still discard Stage 2, which is the costliest stage (N deep
fetches plus N `guard._scout_triage` local-model calls). Checkpointing after Stage 2 captures
everything that is expensive and everything that is local, and leaves out exactly the one thing
that is cheap to retry.

### What it holds

Two things, because Stage 3 and everything after it needs both:

```jsonc
{
  "schema": 1,
  "created_at": "2026-08-07T14:22:10+05:30",
  "mode": "run",
  "enriched": "<the full enriched corpus string — Stage 3's entire input>",
  "items": [ { "source": ..., "title": ..., "url": ..., ... } ]
}
```

`enriched` is Stage 3's input (`scout.py:542`). `items` is still needed *after* Stage 3 by
`title_url_map` (`scout.py:569`) and `_update_cache` (`scout.py:581`) — dropping it would
resume into a run that can neither inject source URLs nor advance the seen-cache.

### Path and lifecycle

- **Path:** `runtime.config.home / "scout" / "checkpoint.json"` — deliberately mirrors
  `_cache_path()` (`scout.py:271-273`), which is `home / "scout" / "cache" / "seen.json"`.
  Going through `runtime.config.home` rather than `Path.home()` is what makes it KAGE_HOME-aware,
  and therefore test-isolatable. This is not a style preference: a checkpoint written to the
  real `~/.kage` from a test run would be picked up by a subsequent real run.
- **Written:** after Stage 2, before Stage 3 — **atomically**, via `warm.atomic_write_json`
  (`warm.py:45-63`, already used elsewhere in this codebase: `tempfile.mkstemp` in the target
  dir + `os.replace`, specifically built to prevent a partial write, e.g. from a killed process
  or a sleeping laptop, from landing as truncated JSON). **Second cold review's finding:** this
  is a deliberate choice, not the obvious one — `scout.py`'s *own* `_update_cache`
  (`scout.py:284-290`) writes its seen-cache with a direct `path.write_text(...)`, no temp file,
  no rename, the unsafe pattern. This pitch follows `warm.py`'s convention, not `scout.py`'s
  existing one, precisely because the checkpoint's fail-open read-side (below) only degrades
  gracefully if what it might read is *coherent* JSON or *nothing* — never a half-written file
  that happens to parse into something wrong.
- **Read:** at the top of `run()`, before `fetch()`.
- **Deleted:** on successful completion, after `_update_cache`. A checkpoint that outlives its
  run would replay a stale corpus forever.
- **TTL:** a checkpoint older than `scout_checkpoint_ttl_hours` (default **24**) is deleted and
  ignored, not resumed. Scout is a *news* pipeline; a three-day-old corpus is not a
  time-saver, it is wrong output delivered fast. The mechanism that makes stale data expire is
  the whole reason this is safe to do automatically.
  **Two minor edge cases inside that 24h window, surfaced by cold review, accepted as-is:**
  `today`/the report filename are recomputed at resume time from the resume-moment's clock, not
  the fetch-moment's — a checkpoint written at 11:50pm and resumed after midnight gets dated the
  resume day. And if `kage use` changes the active project between write and resume, the
  deposited cards file under the new project. Both are cosmetic/low-likelihood, not data loss,
  and fixing either means threading `today`/`project` into the checkpoint schema for a case that
  may never occur in practice — deferred rather than speculatively built.
- **Mode-gated:** only `mode == "run"` checkpoints. `dry-run` and `bootstrap` return before
  Stage 3 (`scout.py:508-517`) and never reach the cloud, so they have nothing to protect.
- **Resume must match mode**: a checkpoint records its `mode` and is only resumed by a run of
  that same mode. Cheap guard against a `bootstrap` corpus being served to a `run`.

### Resume: automatic, with a visible receipt

Automatic, not a `--resume` flag. **Seamless** is the North Star characteristic, and a recovery
that requires the user to know a flag exists is a recovery most runs will not get. The TTL is
what makes automatic safe; the visible line is what keeps it **Transparent**:

```
↻ scout: resuming from checkpoint (18 items, 2h ago) — skipping fetch + shortlist
```

Both the resume and the discard-on-stale path emit an audit event (`scout_checkpoint_resumed` /
`scout_checkpoint_expired`), consistent with `scout_deposit_empty` and `scout_url_inject_miss`.

### Corruption

A malformed or unreadable checkpoint is **deleted and ignored**, and the run proceeds normally
from `fetch()` — never a crash. This is a cache, not a source of truth; the source of truth is
the network. Fail-open is correct *here* specifically because the fallback path (a full normal
run) is complete and correct, which is not true of the fail-open carve-outs elsewhere in this
codebase. Audited as `scout_checkpoint_corrupt`, because a checkpoint that is corrupt *every*
run is a bug that would otherwise be invisible.

### One privacy note, stated rather than assumed

`enriched` is fetched public web content that has already been through
`guard.neutralize` per block (`scout.py:528`), written to local disk under `~/.kage`. It is not
an egress site and does not go through `_pii_seam` — that gate applies at the LLM request
boundary (`scout.py:302-309`) and still will, unchanged, on resume, because resume re-enters
Stage 3 through the same path. Writing the corpus to disk is consistent with `_write_report`,
which already writes Scout output to disk today. **No new egress site; the gate count is
unchanged by this cycle.**

---

## What this cycle does NOT do

**Parallel source fetching — considered and declined.** Chirag raised splitting the 5 sources
so they run concurrently. Confirmed against the code: `fetch()` (`scout.py:238-263`) is a
sequential `for name in _SOURCE_ORDER:` loop with **per-source `try/except` already in place** —
so the *resilience* half of that idea already exists (one dead source does not abort the rest).
What is missing is only *speed*, and speed is not what broke: the failure was a cloud call at
the very end, and Slice B makes re-running the fetch unnecessary in the common failure case
anyway. Adding a thread pool would introduce concurrency to a working sequential path in the
same cycle that changes its control flow twice. YAGNI. The seam is left open — `fetch()` is
already a clean per-source loop, so this is a small future change if fetch latency ever becomes
the real complaint.

**A quota-pool provider allowlist.** Real and wanted, already parked as its own pitch
(`project_cycle45_4_agent_provider_policy`). Slice A makes it *easier* by giving Scout a
provider list to police; it does not do the policing.

**B4 (chroma staleness) and the arm over-trigger fix.** Unrelated, separately queued, untouched.

---

## Test plan (cloud plans, local writes, cloud reviews — steps 4-6)

Slice A:

1. `_provider_chain` returns `["x"]` for a bare string `"x"` (legacy shape).
2. `_provider_chain` returns the list verbatim for a list.
3. `_provider_chain` returns the default for missing / empty list / non-string junk.
4. First provider raises → second is tried → run succeeds. **Assert the second provider is a
   *different* one than the first** — this is the test that catches the "both read sites
   disagree and retry the same provider" bug the parameterisation exists to prevent.
5. All providers raise → the exception propagates (does NOT return an empty report). A silent
   empty report would be an invisible failure — the exact class Cycle 30.3 closed.
6. A fallback writes a `scout_provider_failed` audit event.
7. **Shell-llm provider fails over correctly** — mock `_cloud._dispatch_shell_llm` to raise
   `CloudError` for the first provider in the chain and return real text for the second,
   spanning a shell-llm → LiteLLM (or shell-llm → shell-llm) transition. This is the test that
   would have caught the review's finding 1 before it shipped — without it, a stub that mocks
   `subprocess.run` to return a nonzero exit code but doesn't check that Scout's *own* code
   converts that into a raised exception would pass green while the real bug (silent `""`)
   still shipped.

Slice B:

8. Checkpoint written after Stage 2 contains both `enriched` and `items`.
9. Resume with a fresh checkpoint skips `fetch()` entirely — assert via a `fetch` that raises
   if called, not by timing.
10. Checkpoint older than the TTL is ignored and deleted; `fetch()` runs.
11. Corrupt/truncated JSON is ignored and deleted; the run completes normally.
12. Checkpoint is deleted after a successful run.
13. `dry-run` and `bootstrap` write no checkpoint.
14. A `bootstrap` checkpoint is not resumed by a `run`.

Checkpoint tests must use a **temp `KAGE_HOME`**, per the path decision above, and per the
test-isolation fix in Cycle 48 (`tests/conftest.py` redirects `runtime.config`). A test that
writes a checkpoint into the real `~/.kage/scout/` would be picked up by Chirag's next real run.

`scout.py` does execute SQL (`scout_runs`, `scout.py:513-515`), but no slice here touches it, so
the REAL-SCHEMA TEST RULE is satisfied by existing coverage rather than by new tests.

---

## Review status

**Two subagent cold reviews completed 2026-08-08**, both human-requested (Chirag: "go ahead
with cold review," twice) rather than automatic — consistent with CLAUDE.md's cross-model rule
(locked 2026-08-03): the automatic self-check is dropped on Opus 5, but a human asking for a
fresh pass on cloud's own pitch is always a valid call, not the thing that rule removes. The
second pass was deliberately scoped to *new* angles — it did not re-check what the first pass
already verified.

**Review 1 findings:**
1. **Real, load-bearing** — Slice A's shell-llm branch didn't raise on failure, defeating the
   fallback for exactly the provider type most likely to need it. **Fixed**, by deleting
   the parallel reimplementation and delegating to `cloud._dispatch_shell_llm`, which already
   raises correctly and was already tested independently of this cycle.
2. Same investigation surfaced a second bug in the same block (configured `model` silently
   ignored) — fixed by the same delegation, not a separate patch.
3. Pitch's own code citations (line numbers, grep outputs) — independently re-verified,
   all accurate, no corrections needed.
4. Checkpoint data-completeness claim (`enriched` + `items` sufficient) — independently traced
   through the rest of `run()` and confirmed correct.
5. Mode-drift guard (item 6 of the original test-plan concerns) — confirmed not currently
   reachable; `run()` has exactly 3 callers, all in `cli.py`, all passing literal mode strings.
6. Two minor edge cases (date/project drift within the TTL window) — recorded above as accepted,
   not fixed.

**Review 2 findings** (new angles: the v1 fix's own soundness, and areas review 1 didn't reach):
7. Circular-import risk from the new `cloud` import — checked, none exists; `cloud.py`'s own
   imports never reach back into `scout.py`. Caught the pitch's own inaccurate claim that this
   was a wholly new dependency (`scout.py:22` already imports `DEFAULT_PROVIDERS` from
   `cloud.py`) — **corrected above**.
8. **Real gap** — the four new audit events had no specified key convention, and the pitch's own
   claim of consistency with existing events was wrong (the codebase itself is split between
   `"type"` and `"event"` keys). **Fixed**: all new events explicitly use `"type"`, the majority
   existing convention (4 of 6 sites); the two pre-existing `"event"`-keyed outliers are left
   alone, out of scope here.
9. **Real gap** — the checkpoint write was never specified as atomic, and `scout.py`'s own
   nearest precedent (`_update_cache`) is the *unsafe* pattern (direct `write_text`, no temp
   file). **Fixed**: the checkpoint now explicitly uses `warm.atomic_write_json`, an existing,
   already-used-elsewhere primitive built for exactly this failure mode.
10. **Real gap** — "ordering guidance" was documentation-only with no way to ever notice a
    misconfigured chain silently favoring a shared-quota provider every run. **Fixed**: one field
    (`"provider"`) added to the existing `scout_report` success-path audit event — no new
    mechanism, just making an already-fired event carry the fact that matters.

One more consolidated cold review still happens before the PR, per the Cycle 48+ pattern — both
passes so far reviewed the *design*; the implementation gets its own pass once local has written
it.

---

## Execution notes (2026-08-08)

Both slices built end-to-end: local (Qwen3, via cockpit's real `/v1/agent` endpoint — the same
code path the cockpit UI itself calls, driven here over HTTP instead of a browser) wrote every
line of `scout.py` and `test_scout.py`; cloud planned each precise patch, reviewed the applied
diff before proceeding, and reran the actual test suite rather than trusting output.

**Real bugs found and fixed during execution, beyond the two design-review passes:**
- Six *pre-existing* tests (2 shell-llm tests plus, found on a second sweep, 4
  `test_deposit_loop_*` tests) used a bare `MagicMock()` for the shell-llm subprocess result.
  Harmless under the old inline dispatch, which never checked `returncode` — but the Slice A fix
  delegates to `cloud._dispatch_shell_llm`, which does. An unconfigured `MagicMock() != 0`
  evaluates `True`, so all 6 would have failed with an unrelated `CloudError` had this gone
  unnoticed. Fixed by setting `fake_proc.returncode = 0` explicitly in each.
- A new test used `pytest.raises` without importing `pytest` — this file's own convention is a
  *local* `import pytest` inside each test that needs it (not a module-level import), missed on
  the first pass.
- A new test omitted mocking `InMemoryRunner` for Stage 1, so the real ADK `InMemoryRunner`
  ran with `node=None` and raised its own unrelated `ValueError`.

All caught by actually running `uv run pytest`, not by re-reading the generated code — the
"RUN tests → local" step of the dev-workflow gate is what surfaces these, and it did.

**Delivery mechanism, worth recording since it broke twice before working:** patches were
authored as Python scripts (str-replace + `assert` on each anchor, dry-run against a throwaway
copy of the target file before ever touching the real one) and delivered to Qwen3's Agent mode
as a **short task pointing at a file already on disk**, not embedded inline. The first attempt
embedded the ~10KB base64 patch directly in the task prompt and hit `/v1/agent`'s internal 120s
Ollama-request timeout — the model spent its whole budget processing a huge one-off string
instead of just calling the tool. Writing the payload to `/tmp` first and giving Qwen3 a
one-line `cat file | base64 -d > ... && python3 ...` command fixed it. Also hit BSD `base64`
requiring `-i`/`-o` flags rather than positional args (same platform-quirk class as the earlier
BSD `sed -i` gotcha from the `agent_bash_timeout` fix).

**Not done yet, deliberately:** no commit, no CHANGELOG/version bump, no CLAUDE.md update, no
push. Those are a separate, explicit "end rituals" step per established practice this session,
not implied by "start execution."

---

## Consolidated implementation cold review (2026-08-08)

The one this doc already promised — design got 2 passes before code existed; this is the pass
against the actual applied diff, fresh subagent context, told nothing about what to expect.

**One real bug, live-reproduced, fixed:** `_read_checkpoint`'s TTL/age computation
(`age = _dt.datetime.now().astimezone() - created_at`) sat **outside** the try/except guarding
JSON parsing. `datetime.fromisoformat` happily parses an ISO string with no UTC offset into a
*naive* datetime without raising — so a checkpoint whose `created_at` lacks a timezone (any
hand-edited or externally-written file) hit an unguarded `TypeError: can't subtract offset-naive
and offset-aware datetimes`, crashing `run()` instead of degrading. This directly contradicted
the function's own docstring promise ("fail-open on corruption... never a crash"). Not reachable
via kage's own writer (`_write_checkpoint` always calls `.astimezone()`), so low real-world
likelihood — but a promise the code didn't keep is a promise the code didn't keep. **Fix:** moved
the age/TTL computation inside the same try block, so any failure there is treated identically to
a parse failure — deleted, audited `scout_checkpoint_corrupt`, returns `None`. Verified live
before and after (crash reproduced pre-fix, clean `None` + correct cleanup post-fix) plus a new
regression test (`test_run_ignores_checkpoint_with_naive_created_at`).

**Four other angles checked, all confirmed clean:**
- Variable tracing across both `run()` branches (fresh-fetch vs. resume) — no use-before-define,
  no branch-inconsistent redefinition. The only discrepancy (today's date / project recomputed
  at resume time rather than carried from the checkpoint) is the same edge case design review 1
  already disclosed and explicitly accepted, not a new finding.
- The fallback loop's `provider` variable, traced across all four shell-llm/LiteLLM transition
  combinations — always holds the provider whose attempt actually succeeded by the time
  `_write_report` reads it, including single-provider chains.
- Every new/changed test read in full for tautology risk — none found; each would actually fail
  if its target bug were reintroduced (spot-checked by reasoning through what a broken
  implementation would produce against each assertion).
- `_read_checkpoint`'s other three return paths (not-exists, mode-mismatch, TTL-expired) do
  exactly what the pitch promises — no other corners cut.

One nit, not fixed (harmless): a `provider = chain[0]` line before the fallback loop is dead
code, immediately overwritten by the loop's own first iteration.

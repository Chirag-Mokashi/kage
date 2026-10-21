# Cycle 85 — an FM name stage in the two-pass gate

*Status: **SHIPPED 2026-10-18, v0.73.0.** Four cold reviews — one on the pitch (which blocked
revision 1), one scoped to S2's gate wiring, and two whole-cycle passes run in parallel at the
end. The two whole-cycle reviews found **4 HIGH defects, a ship blocker, 12 surviving mutations
and eleven false or stale claims in this document**; every HIGH defect was a design error
rather than generated code, and all four plus the blocker are closed. 1779 passed / 5 xfailed,
1759 AST tests across 45 files, `ruff src/kage` clean. **26 mutations killed. The flag is
default OFF**, so nothing in daily use changes until `gate_name_detection` is turned on.
**12 of 13 Definition-of-Done items are ticked; the exception is stated in §7** — there is no
gate-level test that over-budget text skips the stage and emits the audit record. Five further
findings are recorded in `docs/backlog.md` rather than fixed here.*

*Original status line, kept for the record: PITCH, revision 2, 2026-10-17. Not built. **One cold review, which blocked revision 1
and is the reason this one exists** — see §9. Scope is deliberately one slice: the gate learns
to find person names. Nothing about Claude Code, mods, or the todo widget is in this cycle.*

***All four open decisions are now RESOLVED** (§4: D1 on-device, D2 fail-open, D3 never queue
a PERSON, D4 config read and out-param). **S0 is complete** (§2) — the evidence now measures the
invocation this cycle will actually ship, and the context ceiling is bisected. **S1 is complete**
(§6) — `fm_names` exists, is validated against its own output, and is wired to nothing.
**S2 is complete** (§6) — Pass 3 is wired, behind the flag, and its mandatory subagent cold
review found **six real defects in code that had already passed inline review, 6-of-6 mutation
testing and a live integration run**; four are closed, two are recorded as open in
`docs/backlog.md`, and two of this document's own claims were false and are corrected below
(§3.3, §3.4). **S3 is complete** (§6) — the stage now has an audit record, a provenance field
and a `kage doctor` row, and a degraded state is visible at every one of the 22 call sites.

**All four slices are done. The cycle is feature-complete and the flag is still default off** —
no client has turned `gate_name_detection` on, so nothing in daily use has changed yet. Turning
it on is a deliberate, separate step, and §3.5's inverse-coverage gap (the largest, most
name-dense payloads are exactly the ones that exceed the budget) is the thing to weigh first.*

*Part one of two on the same problem. This cycle gives the gate **depth** — it detects names,
which no regex can. A later cycle gives it **breadth** — it reaches surfaces it currently
cannot see, starting with the Claude Code conversation itself. They are numbered separately,
not as `85.1`/`85.2`, because **either can ship without the other**. The second half also has
an unresolved architecture question (§6) and is not pitchable yet.*

---

## 1. The problem, measured

`gate.two_pass_gate()` is wired at **22 call sites** (`grep -rn "two_pass_gate(" src/kage/`,
that figure already excludes the definition, which is itself the 23rd hit the bare grep
returns. Revision 2 claimed the 23rd hit was "prose in a comment" at `guard.py:60`; it is not —
`guard.py:60` is a **docstring** and is not a hit of that grep at all. The headline 22 is correct).
Coverage of the dispatch paths is good. The detection underneath it has one hole.

**Pass 1 is a no-op on this machine.** `~/.kage/sensitive.json` does not exist, so the vault
has zero patterns and every vault-shim substitution matches nothing.

**Pass 2 cannot find names.** `_PII_PATTERNS` holds **33** regexes (AST-counted; the
`ponytail:` comment at `pii.py:68` still says 28 and is stale — worth the drive-by fix). They
cover Indian identity documents, three phone formats, SSN, card, UPI, and a credential family
added since: OpenAI/Anthropic keys, Google keys, GitHub PAT and OAuth, AWS keys, bearer tokens,
JWTs, SSH private keys, `.env` secrets, DB connection strings.

Every one of the 33 matches a *structured* value. **No regex can find a person's name**, and
names are what a mail, calendar or Canvas feed is mostly made of. Today *"Dr. Meenakshi Iyer
asked about the deadline"* reaches a cloud provider with the name intact; the address beside it
is masked, the person is not.

## 2. Evidence — and what it does NOT yet cover

**S0 COMPLETE, 2026-10-17.** Both invocations were run over the **same 66-case corpus**, 198
calls each, by `scripts/experiments/experiment_fm_invocation_ab.py`. The shipped invocation is
now measured, not assumed.

| | OLD (comma prompt, default sampling) | **SHIPPED** (`-g --no-stream -m system --schema`, prompt B) |
|---|---|---|
| Exact set match | 59/61 (96.7%) | **59/61 (96.7%)** |
| **Names missed** | **2/61** | **0/61** |
| Over-flagged a non-name | 0/61 | 2/61 |
| Run-to-run disagreements | 2 | **0** |
| Latency median / max | 0.24s / 0.59s | 0.34s / 0.55s |

**Identical accuracy, opposite error profiles — and the shipped one is the right profile for a
gate.** OLD misses `Sandeep Kulkarni` in a `From:` header and `Grant Whitfield`; SHIPPED misses
nothing and instead over-flags `mark` and `april`/`summer` in sentences using those words
ordinarily. **A miss is a privacy failure; an over-flag is a utility failure.** Shipped has
perfect recall on this corpus, and greedy eliminated the non-determinism outright (2 → 0).

The ~42% latency cost (0.24 → 0.34s) buys determinism and structured parsing. Worth it.

**A metric correction that matters.** Earlier drafts quoted *"0 false positives"*, which was
**scoped to `family == "negative"` only** — the way `summarise` computes it. Across **all 61
non-ambiguous cases** the real figures are OLD 0 over-flags / 2 misses, SHIPPED 2 over-flags /
0 misses. The headline read better than the truth because the denominator was narrower than it
appeared.

**Context ceiling, bisected:**

```
8,002 tokens  OK          8,994 tokens  FAIL          (10,002 / 12,002 / 14,002 / 16,002 FAIL)
```

**Correction, 2026-10-18 (whole-cycle review): these specific numbers do not reproduce and no
artifact survives.** There is no bisect script, no results file, and no stated token-counting
method — in a document that elsewhere says kage has no tokenizer. An independent re-probe found
41,372 characters (≈8,994 tokens at this section's own 4.6 ratio, so the table implies FAIL)
coming back **OK**, with the real wall between 45,000 and 50,000 characters. The *direction* is
confirmed — there is a ceiling and it is well above the budget — but treat the 8,002/8,994 pair
as unverified. **Nothing downstream is unsafe:** the real ceiling is higher than claimed, so the
20,000-character budget in §3.5 is more conservative than its own justification argued, not less.
This is the Cycle 59 pattern again — a correct-sounding measurement that outlived its instrument.

**Not affected by any of this:** the masking-quality experiment, which measures the *consumer*
rather than the detector. With both controls holding, Qwen3 scored unmasked 0.75 / surrogate
0.875 / **bare placeholder 0.833** — no degradation at 24 observations per arm. That settles
one design question in the cheap direction: **realistic surrogates are not worth building.**

The two detector experiment files carry **18** and **14** table-driven checks (not `assert`
statements — they are `CHECKS`/`MCHECKS` value triples), both mutation-tested.

The companion experiment (`experiment_masking_quality.py`) is **not** affected by the
invocation problem, because it measures the *consumer* not the detector. With both controls
holding, Qwen3 scored unmasked 0.75 / surrogate 0.875 / **bare placeholder 0.833** — no
degradation, at 24 observations per arm. That rules out a large effect and settles one design
question in the cheap direction: **realistic surrogates are not worth building.**

The two experiment files carry **18** and **14** table-driven checks respectively (not
`assert` statements — they are `CHECKS`/`MCHECKS` value triples), both mutation-tested.

## 3. Locked decisions

### 3.1 The invocation, and why every flag is load-bearing

```bash
fm respond -g --no-stream -m system --schema <schema> "<prompt B>"
```

| flag | why |
|---|---|
| `-g` greedy | deterministic by construction (argmax). 3/3 identical on the handle that disagreed 1-in-198 under default sampling. A gate needs a stable detector. |
| `-m system` | pins the on-device model rather than trusting a default |
| `--schema` | returns `{"names": [...]}`, deleting the parsing layer |
| `--no-stream` | subprocess-friendly |
| **prompt B** | **mandatory, not polish** |

**Prompt B is required because the schema biases toward false positives.** The generated
schema marks `names` as `required`, so the model must emit the array and fills it with the
nearest proper noun rather than returning empty. Measured:

| prompt | "…Khoury College." | "…Homebrew…Chromium." | "…Snell Library…" |
|---|---|---|---|
| bare *"Find every person name"* | `["Khoury"]` ✗ | `[]` ✓ | `["Snell"]` ✗ |
| **B**: *"…Organisations, products, places and course codes are NOT person names. If there are none, return an empty array."* | `[]` ✓ | `[]` ✓ | `[]` ✓ |

### 3.2 Position — Pass 3, before the allowlist/queue loop

```
   vault substitute      ->  [REDACTED_N]        (Pass 1, silent)
   _PII_PATTERNS         ->  [EMAIL_1] etc.      (Pass 2)
   FM names              ->  [PERSON_1] etc.     (Pass 3, NEW)
   allowlist / queue loop over every new placeholder
```

Verified mechanically correct by cold review: `pre_keys` is captured before the Pass-2
substitute (`gate.py:192`), so PERSON placeholders land in `list(mapping)` and outside
`pre_keys`; `prefix = ph[1:-1].rsplit("_", 1)[0]` yields exactly `"PERSON"`, which is correctly
absent from `_UN_ALLOWLISTABLE`. **The `[PERSON_1]`/`[PERSON_11]` restore-ordering hazard does
not exist** — the closing bracket prevents the substring collision.

### 3.3 FM's return value is UNTRUSTED INPUT and is validated before it reaches `re.compile`

**This is the correction revision 1 most needed.** `guard.py` exists in this repo because
model-adjacent text is untrusted. Revision 1 took a list of strings from a model and fed them
straight into a regex compiler **inside the security gate**. Three defects followed, each
reproduced live:

| defect | reproduced |
|---|---|
| **Ordering** — FM returns `["Iyer", "Meenakshi Iyer"]`; the surname masks first, consuming the span | `'Meenakshi [PERSON_1] asked about the deadline'` — **first name in cleartext while the mapping reports a successful mask** |
| **Empty string** — `re.escape("")` compiles and matches at every position | `'[PERSON_1]D[PERSON_1]r[PERSON_1] [PERSON_1]I…'` — payload destroyed. The schema permits it: `"items":{"type":"string"}`, no `minLength` |
| **Placeholder collision** — FM returns a token from inside `[EMAIL_1]` | `restore()` expands `[PERSON_1]` back to the literal `[EMAIL_1]`, leaving a permanent unresolvable placeholder. No exception, no audit record |

The ordering one is **worse than not masking**: Cycle 58's provenance reports masking that only
half happened.

**So the conversion is a validation step, not a comprehension.** Before any name becomes a
pattern it must:

1. be a `str`, non-empty after `strip()`, and **at least 2 characters**
2. contain no `[` or `]` (cannot be, or sit inside, a placeholder)
3. not match `^[A-Z0-9_]+$` (cannot be a placeholder's inner token)
4. not already appear as a substring of any existing mapping **key**
5. survive a cap on list length (reject the whole batch above a stated maximum)

and the surviving list must be **sorted by length, descending**, before patterns are built, so
a longer name always consumes its span before a shorter one nested inside it.

**Correction, 2026-10-18 (S2): the pattern is boundary-wrapped, conditionally.** This section
said `re.escape(name)` and that is not what ships. Bare escape over-matches — `re.escape("Ann")`
also masks the `Ann` inside `Announcement` — so the first change was `r"\b" + re.escape(name) +
r"\b"`. **That measurement was one-sided and the cold review caught it.** It covered only
*matches too much* (utility) and never *matches too little* (privacy), and `\b` can only ever
make a pattern stricter. A trailing `\b` after `"Jr."` can never match, because it needs a word
character next — so `["Iyer Jr.", "Iyer"]` on `"Iyer Jr. signed the form"` produced
`[PERSON_1] Jr. signed the form` with `{'[PERSON_1]': 'Iyer'}` and status `"ok"`: **the longest
candidate made unmatchable, the shorter nested one masking in its place, and provenance
reporting success.** That is exactly the failure this section exists to prevent. The same cause
silently dropped `@meenakshi` entirely.

What ships is `\b` **only when the name starts and ends with an alphanumeric**, bare escape
otherwise — the only one of the three forms with zero wrong answers across the measured matrix
(`Iyer Jr.`, `@meenakshi`, `Ann`/`Announcement`, `Rose`/`Rosemary`, `Max`/`Maximum`, `O'Brien`,
`Jean-Luc`, CJK). **Both directions are now mutation-covered**: an always-`\b` mutation and an
always-bare mutation each die by their own test. The always-bare one *survived* when first run —
the over-match behaviour that motivated the whole change had no test at all.

Only then: the pattern goes into the existing `substitute()`,
which supplies typed labels, sequential numbering, same-value-same-token consistency and
cross-turn continuity.

### 3.4 Off by default, behind a config flag

A new `gate_name_detection` key, default `false`, matching `screen_context_enabled` and
`auto_triage_backend`. With it off, `two_pass_gate`'s output is byte-identical to today.

**Correction, 2026-10-18 (S2): the sentence that used to end this paragraph was false.** It
read *"`Config.data` swallows `OSError`/`ValueError` and returns `{}`, so the `.get(...)`
default holds under every failure."* It does not. A `config.json` containing `[]`, `null` or a
bare quoted string **parses cleanly** and returns a non-dict, so `cfg.get(...)` raises
`AttributeError` — and because the config read sits outside the stage's own `try`, it raised
**with the flag off**, on a file `gate.py` had never read before this cycle. That breaks D2's
fail-open and §3.4's own byte-identity claim at once. Fixed with an `isinstance(cfg, dict)`
guard; mutation-covered. The byte-identity claim itself was then *measured* rather than
asserted — old `gate.py` from `HEAD` against the working tree, 10 inputs × 5 config states,
comparing both the returned tuple and the queue rows written: **0 divergences**.

**But reading it is not free, and §3.2 of revision 1 was wrong to imply nothing changes.**
`Config.data` is an **uncached property that re-reads and re-parses `config.json` on every
access** (`config.py:25-30`). Three of the 22 call sites are loop bodies. See D4.

### 3.5 The size ceiling is enforced, visible, and measured before it is set

Above a configured budget the stage is **skipped** and an audit record says so. Skipped is a
reported state, not one that looks like "no names found."

Two corrections to revision 1:

- **kage has no tokenizer.** Every existing size gate uses a character proxy with a ponytail
  note (`session.py:150`, `librarian.py:444`, `scout.py:524`). The budget is expressed in
  **characters**, and the conversion factor is a stated decision, not an assumption.
- **S0 reported a ceiling between 8,002 and 8,994 tokens — unverified, see §2's correction.**
  A re-probe puts the real wall higher (45,000–50,000 characters). The budget is set below
  either figure with real margin, so the conclusion holds on the weaker evidence.

**The budget is 20,000 characters**, and the arithmetic is deliberately pessimistic. The
corpus text measured ~4.6 chars/token, but that is ordinary repetitive English; **dense input
— code, JSON, non-English — tokenizes nearer 3 chars/token.** At that worst case 20,000 chars
is ~6,700 tokens, comfortably under even the lowest claimed ceiling. Sizing to the *observed* 4.6
ratio instead would allow ~38,000 chars, which at 3 chars/token would be ~12,700 tokens and
**would fail** — exactly the kind of average-case sizing that breaks on the inputs that matter.

**The gap this leaves is inverse-coverage and is named rather than hidden:** the largest,
most name-dense payloads — a mail digest, a Canvas feed, an hour of AX text — are exactly the
ones that exceed the budget and get no name protection, while short payloads get full
protection. Chunking is the alternative and is **not** in this cycle (§6).

### 3.6 Determinism comes from greedy sampling, not from the mapping

Revision 1 claimed `existing_mapping` bounded the instability to first sighting. **That was
wrong.** The mapping lookup lives inside `_replacer` (`redact.py:50-58`) and only runs on a
regex match — it gives consistent *labelling* of values FM finds again, and does nothing when
FM **misses** a name on a later turn. A name masked on turn 1 and missed on turn 3 goes to the
cloud in the clear on turn 3.

The real mitigations, in order: `-g` (deterministic by construction), and **carrying every
previously-found name forward as a pattern on subsequent calls in the same mapping chain**,
independent of what FM returns that turn. The carry-forward also reduces cost and bounds the
residual-miss rate instead of re-rolling it per turn.

## 4. Open decisions — Chirag's to make, flagged not guessed

### D1 — raw text to an on-device Apple model — **RESOLVED 2026-10-17: YES, on-device**

Settled by live test: with the Wi-Fi radio off, `fm respond -g -m system` returned **novel
prose**. A cached reply cannot generate new sentences.

Corroborating: `fm models` reports `pcc` unavailable in this context; the daemon is
`TGOnDeviceInferenceProviderService`; and the measured 8k ceiling is inconsistent with PCC's
32k window — if calls escalated, the 16k test would have passed.

**Two honest qualifications.** The offline test trusts `networksetup -setairportpower en0 off`
to have cut the radio, and kage's own notes record `networksetup` as unreliable in both
directions. And revision 1's claim that there is "no configured path off-device" **was too
strong**: `fm respond --model-provider <url>` is a documented feature of the binary. The true
claim is narrower — *this invocation* takes no such path, because `-m system` is explicit.

**What was NOT provable:** an unprivileged socket probe cannot settle this. `lsof` without root
sees only the user's own sockets while inference runs in `_modelmanagerd`/`root` daemons. A
first attempt reported "no sockets" and was **discarded because its own positive control
failed**. It is recorded here so nobody later mistakes it for evidence.

**Hardening applied:** `~/.fm/config.json` pins `{"defaultModel": "system"}`, and every call
passes `-m system` explicitly anyway.

### D2 — behaviour when FM is unavailable — **RESOLVED 2026-10-17: FAIL-OPEN, with indicators**

The stage degrades rather than blocking. The degraded state is visible in an
`gate_name_stage_unavailable` audit record, a provenance field, and a `kage doctor` row.

**What settled it is a failure only a human can clear.** `fm respond` is not a daemon, and the
licence is **versioned** — `fm license --status` reports *"Agreed to license FM1 version 1.1 on
Sep 23, 2026."* An OS bump requires fresh interactive acceptance. Under fail-closed that would
hard-block every gated dispatch in kage until Chirag is at the keyboard.

**Honest correction to the "three places" claim:** **19 of the 22 call sites have no provenance surface at all.** (Revision 2 said "7" and then
listed four paths — `librarian.py:310`, `learn.py:137,221`, `pii.py:63`, the last fanning out to
monitor/scout/observe. Both numbers were wrong: the list is 4 and the reality is 19.) Only
`engine.py`'s three calls pass `stage_status`; `arms.py:357`, all 7 `mcp_server.py` sites, all 4
`ask.py` sites and all 3 `chat.py` sites are equally blind. At every one of those the audit
record is the *only* indicator — which is why S3 writes it inside `two_pass_gate` rather than at
the call sites.

Deferred to `docs/backlog.md`: a notification pipeline, so a degraded state reaches Chirag
rather than waiting to be noticed.

### D3 — should a PERSON hit be written to the privacy queue at all? — **RESOLVED 2026-10-17: NO (option b)**

**A `PERSON` hit is never queued and never allowlistable.** Implemented as its own named set,
`_NEVER_QUEUED`, checked alongside `_UN_ALLOWLISTABLE` in the loop — **not** by adding
`"PERSON"` to `_UN_ALLOWLISTABLE`, whose meaning is *"high-value secret that must never be
un-redacted"* and which would read wrong for a person's name. Two lines instead of one, and
the next reader is not misled. A `ponytail:` comment states that names are detected and
deliberately not recorded, and why.

**Decided on asymmetric reversibility, not on a privacy argument alone.** (b) → (a) later is
trivial: remove one entry. (a) → (b) later is not: the contact graph is already on disk, you
cannot un-write the months it accumulated, and nothing reports that it happened. When one
direction is free to undo and the other is not, take the free one and revisit with evidence.

**Research corroborated the concern and weakened the alternative.** Practitioner guidance names
this exact anti-pattern — *"Audit Trail… Pitfall: audit logs must not contain PII"* — and a
tiered model recommends **dropping** the most sensitive identifiers rather than hashing, since
even a hash carries exposure. Option (c), a salted hash, turned out **weaker than claimed**:
`value` exists in the record for the `norm in queued` dedup check, so hashing keeps dedup
working but means **a reviewer cannot read what they are allowlisting** — it does not buy back
(b)'s only real cost, and it adds salt management kage has no key handling for.

**The cost, stated plainly:** there is no way to allowlist a name. If FM reliably masks a
colleague discussed constantly, `[PERSON_1]` appears every turn with no opt-out short of
disabling the stage. Revisit when that is a real complaint rather than a hypothetical.

**Related, and why (b) also defuses it:** `gate.vault_queue_entry()` (`gate.py:258`) does
`add_pattern(label, re.escape(entry["value"]))` with **no word boundary**, into Pass 1 — the
silent pass. Under (a) that is one keystroke away for a name. (b) removes the keystroke from
existence. The defect itself is **pre-existing and affects every other queued type**, so it is
tracked in `docs/backlog.md` rather than fixed here.

### D3 — the original framing, kept for the record

Cold review found this and it is the sharpest question in the cycle.

A `PERSON` hit is not in `_UN_ALLOWLISTABLE` (that set is entirely credentials), so it falls
through to `append_queue({"value": <the person's name>, "type": "PERSON", "ts": ...})`.
`privacy_queue.jsonl` holds **1 line** today. With names on — and `pii._gate_text` running
inside the Monitor AX daemon — **it becomes a growing, timestamped, cleartext register of
everyone Chirag interacts with, created as a side effect of protecting PII and stored beside
the memory it protects.**

Three options:

- **(a) Queue them.** Consistent with every other type; lets Chirag allowlist a colleague's
  name once. Cost: the contact graph above.
- **(b) Never queue PERSON.** Add it to a new "detected but not queued" class. Cost: no
  allowlisting path, so a frequently-masked name can never be made cleartext.
- **(c) Queue a salted hash, not the value.** Deduplication still works; review shows the
  placeholder and the source, never the name. Cost: a reviewer cannot see what they are
  allowlisting.

**Recommendation: (b) for this cycle**, because it is the only one that creates no new PII
artifact, and the allowlisting need is hypothetical until names are actually in use. (c) is the
better long-term answer and can follow once there is evidence anyone wants to allowlist a name.

**Related, and it makes the choice urgent:** `gate.vault_queue_entry()` (`gate.py:258`) does
`add_pattern(label, re.escape(entry["value"]))` with **no word boundary**, into **Pass 1 — the
silent pass**. Vault the name "Rose" once and every future "Rosemary" in every gated text
becomes `[REDACTED_1]mary` forever, with nothing in the system able to explain why. Under (a)
this is one keystroke away in the review UI.

### D4 — how the gate reads config, and how provenance gets out — **RESOLVED 2026-10-17, by measurement**

**Config: option (a), `runtime.config.data`.** The cold review was right that it is uncached
and right that three call sites are loop bodies. The magnitude settles it:

```
2000 reads in 27.6 ms  ->  13.8 microseconds each
13 reads (worst-case kage ask): 0.18 ms      one FM spawn: ~240 ms
```

Threading `cfg` through 22 call sites to save **180 microseconds** is not a trade worth
making, and option (c)'s module-level cache adds invalidation state for the same nothing.

*Honest caveat:* when the flag is **off** there is no FM spawn to amortise against, so the
config read is the only new cost on every gated dispatch. Still 13.8 µs. The correct framing
is "negligible in absolute terms," not "free because FM dominates."

**Provenance: Cycle 58's out-param, verbatim.** `arms._call_arm` already solved this exact
problem in this exact subsystem:

```python
async def _call_arm(..., *, mask_map: dict | None = None):
    if mask_map is not None:
        mask_map.update(_mask_result)
```

So: `two_pass_gate(..., *, stage_status: dict | None = None)` — keyword-only, defaults to
`None`, caller opts in by passing a dict. **Zero of the 22 existing call sites change.**
Strictly better than a 3-tuple, and it is in-repo precedent that is already tested.

### D4 — the original framing, kept for the record

`two_pass_gate(text, *, source, existing_mapping)` has no `cfg` parameter and gate.py reads no
config today. Every other flag in kage comes from a passed-in `cfg` (`engine.py:318`,
`router.py:79`, `serve.py:289`).

- **(a) `runtime.config.data`** — no signature change, but a disk read and JSON parse **per
  gate call**, and three call sites are loop bodies.
- **(b) Add `cfg` to the signature** — correct, but touches all 22 call sites, which is exactly
  the "small cycle" premise.
- **(c) Module-level cached read** with explicit invalidation — cheap, but introduces state.

The same question applies to getting the D2 provenance marker out: the gate returns a 2-tuple,
so surfacing "stage unavailable" needs a 3-tuple (22 sites) or Cycle 58's `mask_map` out-param
trick. **Revision 1 picked neither. This must be decided before S2.**

## 5. Explicitly NOT in this cycle

- **The Claude Code mod** and **`POST /kage/gate`**. Separate cycle, and its architecture is
  unresolved: a mod that fails closed and calls `kage serve` means a dead server blocks every
  tool result in the editor.
- **The todo widget's real data** — arms config, identities, Canvas, Calendar.app accounts.
- **Populating the vault.** `sensitive.json` still does not exist; Chirag's to create locally.
- **Chunking** text above the budget (§3.5).
- **Replacing any existing pattern.** Pass 2 keeps all **33** regexes unchanged.

## 6. Build plan — 7-step gate

**S0 — re-measure under the shipped invocation. ✅ DONE 2026-10-17.** Re-run the 66-case corpus with
`-g --no-stream -m system --schema` and prompt B, and bisect the 8k–16k ceiling. Publish those
numbers into §2. **Until S0 lands, §2 describes a detector this cycle will not build.** No
model-call changes to `src/` in this slice — it is experiment work. *Measurement.*

**S1 — the detector function. ✅ DONE 2026-10-18.** `fm_names(text, budget)` returning a
validated list per §3.3, empty on any failure.

Built through the full 7-step gate as the second adapter this section argues for: `_call_fm`
is untouched, and `_fm_names_raw` / `_validate_names` / `fm_names` sit beside it, with the
schema at `src/kage/fm_names_schema.json` resolved through `Path(__file__).parent`. 8 tests
in `tests/test_fm.py` (14 in the file); both planned mutations die — deleting the
placeholder-token rejection and replacing the longest-first sort each fail exactly one test
and nothing else. Full suite 1749 passed / 5 xfailed, `ruff` clean, doc counts recomputed by
AST to 1729 across 45 files.

**The one finding worth carrying into S2:** local's first implementation of the placeholder
rejection was `stripped.isalnum() and stripped.isupper()`, and `isalnum()` is **False** for a
string containing an underscore — so the literal token `PERSON_1` passed the filter that
exists to stop FM output from poisoning the gate's own placeholder space. It parsed, it ran,
and only the test case naming that exact input caught it. §3.3's "FM's return value is
UNTRUSTED INPUT" is now a tested property rather than a stated one, which is the precondition
S2's wiring depends on.

**It cannot reuse `fm._call_fm`, and revision 1 was wrong to call it mechanical.** That
function is `subprocess.run(["fm","respond",prompt], ..., check=True)` with no flags parameter,
and it sits on Cycle 34's deliberately **fail-closed** `_triage_simple` path. Changing its
signature makes S1 security-critical; the alternative is a second adapter. **Pick the second
adapter**, and the schema file moves into `src/kage/` resolved via `Path(__file__).parent` —
a relative path under `scripts/` is untracked, not installed with the package, and would
resolve against an arbitrary cwd under launchd, failing silently into the no-names state on
the daemon path that sees the most names. *Complex.*

**S2 — Pass 3 wiring. ✅ DONE 2026-10-18**, per §3.2/§3.3, behind the flag, with D4 answered.

`gate.py` gains `_NEVER_QUEUED`, `_person_patterns()`, a Pass-3 block between Pass 2 and the
allowlist/queue loop, a keyword-only `stage_status` out-param (zero of the 22 call sites
change), and `or prefix in _NEVER_QUEUED` on the loop guard. 14 new tests in `test_gate.py`
(34 in the file); **11 mutations, all killed.** (Revision 2 added "each by exactly one test"; that is false —
removing `_NEVER_QUEUED` from the loop guard kills two.) Full suite 1761
passed / 5 xfailed, `ruff src/kage` clean, doc counts AST-recomputed to 1743 across 45.

**The mandatory subagent cold review earned its cost and then some.** It found **six real
defects** in code that had already passed cloud-inline review, a 6-of-6 mutation run and a live
integration check. Four were independently re-verified by execution before being accepted:

| | defect | disposition |
|---|---|---|
| F1/F2 | `\b` made a name *unmatchable*, so the longest candidate was shadowed by a shorter nested one and provenance still said `ok` | **fixed** — conditional boundary, §3.3 |
| F3 | a valid-JSON non-object `config.json` raised `AttributeError`, **with the flag off** | **fixed** — §3.4 |
| F6 | `add_allow("PERSON", ...)` was accepted and wrote the name in cleartext to `allowlist.json` — D3's "never allowlistable" half was never implemented | **fixed** |
| F4/F7 | carried-forward names bypassed validation rules 1/2/3/5; a bracket-bearing carried value broke `restore()`; the batch cap did not apply | **partly** — re-validated and truncated to the longest 512. The cap itself is disabled by construction: `max_names=len(carried) + 1` makes `len(kept) > max_names` unsatisfiable, so `[:512]` is the only real limit, and it silently drops carried names 513+ under status `ok`. Latent; recorded in `docs/backlog.md` |
| F5 | overlapping *non-nested* names (`"Anna Maria"` + `"Maria Lopez"`) still partial-mask under status `ok` | **open**, `docs/backlog.md` |
| F8 | NFD/NFC mismatch on the AX daemon path | **open**, unmeasured, `docs/backlog.md` |

It confirmed clean, by execution rather than reading, the three things it was asked to attack
hardest: the `pre_keys`/loop interaction across every branch, `restore()` round-tripping for
FM-sourced values, and the `except Exception` leaving no inconsistent state (`substitute`
copies `existing_mapping` into a fresh dict, so a mid-flight raise cannot half-mutate a
caller's mapping).

**Two of the six were errors in this document, not in the code** — §3.3's pattern construction
and §3.4's claim about `Config.data`. Both are corrected in place above rather than only noted
here, because a pitch that still asserts the false version is what the next reader builds on.

**S3 — the honest seam. ✅ DONE 2026-10-18.** Audit record, provenance per D2, `kage doctor`
row using `fm license --status`.

Three indicators, matching D2's own enumeration of where a degraded state can be seen:

- **Audit** — `gate.two_pass_gate` writes a `gate_name_stage_unavailable` record (`ts`,
  `status`, `source`) whenever the status is neither `ok` nor `off`. This is the **only**
  indicator at the 7 call sites D2 identified as having no provenance surface
  (`librarian.py:310`, `learn.py:137,221`, `pii.py:63`). Verified to fire on a degraded call
  and **not** on a healthy one — one audit line for two calls.
- **Provenance** — a new `name_detection` field. **It lands at 3 sites, not the 4 that carry
  `client_device`**, and the difference is real rather than an undercount: `client_device` is
  an *input* threaded through `_prepare`, whereas `name_detection` is an *output* the gate
  produces, and `_prepare` never calls the gate. **This claim was false when first written and is the finding both whole-cycle reviews
  independently caught.** It said the field landed at 3 sites and the only `client_device`
  without it was `_prepare`'s return — but the grep behind it covered **`engine.py` only**.
  `serve.py:280` builds a fourth provenance dict, `kage_provenance`, for the non-streaming
  `/v1/chat/completions` response, and it had no `name_detection`, so any client not setting
  `stream: true` never saw the stage status. Now fixed: **4 provenance sites**, re-grepped
  across `src/kage/` rather than one file. An INVARIANT ENUMERATION failure committed in the
  same sentence that cited the enumeration.
- **`kage doctor`** — an `FM name detection licence (<fm's own first line>)` row, added
  **only when `gate_name_detection` is on**, because most machines have no FM licence and the
  row would otherwise read as a failure on a feature nobody is using. Verified live in both
  flag states on the real machine.

**`"not-gated"` is a fourth status, and it is deliberate.** A local turn never calls
`two_pass_gate` at all, so reporting `off` there would conflate "the flag is disabled" with
"the gate never ran" — the same conflation Cycle 61's `screen_context_used` bug made and that
Cycle 58's receipt-honesty principle exists to prevent. The four values are `ok` / `off` /
`not-gated` / `error-<ExceptionName>`.

**What `fm license --status` actually reports was measured, not assumed**, and two guesses
were wrong before they reached code: there is **no `--accept` flag** (the accept path is the
bare interactive `fm license`, so that is what the fix hint says), and an early check appeared
to show `fm` exiting 0 on an error — the `networksetup` pattern — which turned out to be
`$?` reading a *pipe's* exit code. Measured without the pipe, `fm` is honest: rc=64 on a bad
flag, rc=1 on a bad subcommand.

**One thing is honestly unmeasurable here and is handled rather than guessed:** what
`--status` prints when the licence is **not** agreed has never been observed, because
un-agreeing is destructive. So `"Agreed"` is treated as the single positively-measured success
string and anything else is reported as a failure **carrying fm's own raw first line**, so a
human reads what it actually said instead of kage inventing a verdict. A `ponytail:` comment
states exactly that.

11 new tests (`test_fm.py` +5, `test_gate.py` +3, `test_engine.py` +1, `test_cli.py` +2);
**6 mutations, all killed.** The two doctor tests assert the row's *presence*, never its
verdict — CI runs on Linux where `fm` does not exist, so asserting the verdict would be
machine-dependent.

Each slice: plan → local writes → cloud reviews → plan tests → local writes tests → cloud
reviews → local runs. Mistake log after every step.

## 7. Definition of done

- [x] **S0's numbers are in §2**, measured under the shipped invocation — independently
      re-run (396 live calls, every named miss and over-flag reproduced). **The bisected
      ceiling is the exception: unverified, see §2's correction.**
- [x] Flag off ⇒ `two_pass_gate` output **byte-identical** to today — 600-document differential
      across three flag-off config states, **0 divergences** in both the returned tuple and the
      queue rows written
- [x] Flag on ⇒ a name becomes `[PERSON_N]` and `restore()` round-trips it exactly
- [x] **`["Iyer", "Meenakshi Iyer"]` in either order masks the full name** — the ordering test
- [x] **An empty, whitespace-only, 1-character, bracket-bearing or placeholder-shaped FM return
      is rejected** — covered, though bracket-bearing and 1-character share one test rather than
      having one each as written
- [x] A name overlapping an existing `[EMAIL_1]` cannot corrupt `restore()` — 4,000-iteration
      adversarial fuzz, 0 round-trip failures. **Note:** the gate-level rule-4 filter that was
      meant to guarantee this is provably unreachable (`docs/backlog.md`); what actually
      protects it is `_validate_names` upstream
- [ ] Text above the budget skips the stage and emits the audit record — **NOT DONE.**
      `test_over_budget_never_calls_the_model` tests `fm_names` in isolation; nothing tests the
      gate-level behaviour, and `gate_name_budget` has no test at all
- [x] `fm` missing / timing out / licence-unaccepted behaves per D2 — every branch fails open
      and writes `gate_name_stage_unavailable`; `license_status` has 5 tests
- [x] **Nothing PERSON-shaped ever reaches `privacy_queue.jsonl`** (D3) — asserted directly
      against the file, not inferred from the code
- [x] `_NEVER_QUEUED` is its own set, **not** an addition to `_UN_ALLOWLISTABLE`
- [x] `stage_status` is keyword-only and defaults to `None`, so **all 22 existing call sites (the bare grep returns 23; the 23rd is the definition)
      are untouched** — verified by the suite passing with zero call-site edits
- [x] Every new test mutation-tested — **26 mutations, all killed.** Two caveats: removing
      `_NEVER_QUEUED` kills two tests rather than one, and the whole-cycle review found **12
      further mutations that survive** on axes nothing tests (`docs/backlog.md`)
- [x] Full suite green (**1779 passed, 5 xfailed**); `uvx ruff@0.16.2 check src/kage` clean;
      doc counts recomputed by AST (**1759 across 45**), matching README.md and CLAUDE.md

## 8. Known limits

- **Latency is a multiplier, not an addend.** Revision 1's "0.24s per gated dispatch" badly
  understated it. `ask.py:234-239` fires **4** gate calls per `kage ask`; `engine.py:103` and
  `mcp_server.py:172` iterate the whole conversation history; `pii.py:63` fans out to 9 more
  sites including `monitor.read_observe_log` (up to 4× per AX event) and `observe.py` under
  launchd every 5 minutes. A 10-turn `chat` or `/v1/chat/completions` request is ~12 FM spawns (N+2). (Revision 2 said
"one `kage ask` with 10 turns of history is ~13" — wrong twice: `kage ask` keeps **no**
conversation history and fires at most 4 gate calls, and the history-iterating paths are
`chat.py`, `engine.py` and `mcp_server.py`.) A
  Monitor digest over an hour of AX events is a serial subprocess storm. **S0 must measure the
  aggregate, not the per-call figure.**
- **False assurance.** Once `[PERSON_N]` appears, provenance says names were masked. The
  residual miss rate becomes invisible to someone who has stopped reading for names. The DoD
  wording must say *names checked, coverage not guaranteed* — this is exactly the shape Cycle
  58 exists to prevent.
- **Recall on real data is unmeasured.** The corpus is synthetic by design. Real mail/Canvas
  recall is unknown in both directions; 98% is not transferable.
- ~~**Common-word names in word-reusing sentences.**~~ **RETIRED.** *"Grant Whitfield will
  mark the submissions"* returned no name under the OLD invocation. Re-measured live across
  all 396 calls: the SHIPPED invocation **finds it**, and misses 0 of 61. This limitation
  described a detector this cycle does not build.
- **Handles and URL fragments** are where FM disagreed with itself — mitigated by `-g`.
- **Names inside an email address** are not extracted as persons, but the address is caught by
  Pass 2, so the value is masked anyway under a different label.
- **The `fm` licence is a standing dependency on a human.** A version bump needs interactive
  acceptance; under D2 the feature silently degrades until someone notices.
- **Vaulting a name is irreversible and silent** (D3) — unanchored, into Pass 1.
- **The privacy queue may become a contact graph** unless D3 chooses (b) or (c).

## 9. Review history

**Revision 1 → 2, one independent cold review (2026-10-17), fresh context, instructed to
re-derive every number rather than trust the document.** It blocked S2 and found, among
others: the evidence measured a different invocation than the pitch locked (§2); three distinct
ways an unvalidated model string corrupts the payload (§3.3); the privacy-queue contact graph
(D3); `_call_fm` cannot take the required flags (S1); the determinism argument was wrong
(§3.6); the call-site count was 23, not 22; and §5 still carried the stale "28 regexes" the
document itself diagnoses in §1.

The reviewer's three verified-clean findings are kept in §3.2 rather than discarded, because
"this part is mechanically correct" is evidence too.

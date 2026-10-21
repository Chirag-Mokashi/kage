# Cycle 84 — context preservation across seats, sessions and devices

*Status: **PITCH, draft 2. Not started. Zero cold reviews.** Drafted 2026-10-15; rewritten the
same day after the framing changed twice. Cycle number claimed at draft time per CLAUDE.md's
doc-naming HARD RULE.*

*Draft 1 was scoped as "a handover brief" — a file written at session end. That was too small
and aimed at the wrong thing. **This is not a feature; it is closing the gap between kage's
definition and its reach.** Handover is one consumer of it.*

*Two of Chirag's observations drove the rewrite:*
> *"session switches don't essentially mean anything except model and quota change — context
> needs to be preserved; we had context broker in kage's readme as essential"*
> *"if kage runs locally, can we run both sessions simultaneously"*

---

## 1. The gap, in kage's own words

`README.md:3` — *"**kage** (Japanese — 'shadow') is a local-first personal **context broker**
between you and your AI stack."*
`README.md:413` — *"kage today is a **passive** broker — it answers when called. The target is
an active mediator — it orchestrates."*

**And kage cannot see a Claude Code session at all.** `session.py` records `session_turns` for
kage's own chat/OWUI exchanges only. Claude Code's transcripts live under `~/.claude/projects`,
and nothing in `src/kage/` reads them except `claude_usage.py`, which counts tokens and is
hardcoded to one tree with no seat field.

So the broker is blind to the surface where the work actually happens. That is the cycle.

## 2. What a seat switch actually changes — measured, not assumed

Performed live 2026-10-15 (default folder re-logged from Pro to the Northeastern seat):

| changes | does **not** change |
|---|---|
| **model availability** — `~/.claude-university/settings.json` would impose `sonnet`; the default folder's stays `opus[1m]` | `~/.claude/settings.json` — model, effort, all **154** `permissions.allow` entries survive a default-folder re-login |
| **quota** — `weekly_all` 48% → `weekly_scoped` 0%, with independent reset anchors (Sat 17 Oct vs Thu 22 Oct) | transcripts on disk |
| **capability** — uni's org policy sets `allow_remote_control: false` and `allow_workflows: false` | kage's memory, identity wall, project partition |

**Chirag's framing was right with one correction: there are three axes, not two.** Capability is
the third, and it is the one that bites — Remote Control is *policy-blocked* on the university
seat, so the standing "remote control only on personal" rule is enforcement, not preference.

**None of those three is context.** What should survive a switch — what we decided, what is
half-done, what is blocked and why — survives today only by accident:

- this conversation survived the switch **only because `~/.claude-university/projects` is a
  symlink** back to the default tree. An artifact of filesystem layout, not a design.
- switching to `~/.claude-pro` instead would have lost it outright: separate tree, 5 sessions,
  none of them this one.
- the transcript is **792 MB**; its user-role text alone is **≈4.0M tokens** against
  `ollama_num_ctx` of **16,384**. It is not portable and no local model can read it.
- the one portable artifact that exists — Claude Code's own compaction — is **model-written**,
  and the brief this session inherited carried a fabricated count straight into a pitch.

## 3. The strongest case: two seats at once, not one seat switched

Measured 2026-10-15: **four Claude Code processes were running simultaneously** on this machine.
Concurrency is routine. What has never been done is running them on *different seats* — which is
one launch with `CLAUDE_CONFIG_DIR=~/.claude-pro`.

That is a better strategy than switching, and it reframes Cycle 83:

- **uni session** — bulk work, against a fresh `weekly_scoped` 0%.
- **pro session** — Remote Control and workflows, which uni's policy forbids.
- **kage** — the one local instance both talk to. Exactly the broker role, finally load-bearing.

It sidesteps the `/login` overwrite dance, the switch-back friction, and the capability loss, all
at once. **And it is precisely the configuration that makes this cycle necessary rather than
nice**, because two concurrent sessions share *no* conversation context — separate transcript
trees, no `--resume` between them. The only thing that could carry context across is kage.

**The live blocker:** `~/.claude-pro`'s access token is expired (HTTP 401) and its refresh token
dies **2026-10-17**. Dual-seat operation needs that credential alive, which is a decision for
Chirag (it interacts with Cycle 81 §2.3's HARD no-auto-refresh rule — see §7 D4).

## 4. What already exists — enumerate before designing

Four pitches in this territory have now failed ponytail rung 4 by proposing something already
built (`claude-pool`, `webapi._claude_slot`, `seats.json`, and Layer 3a itself). So:

**`warm.py` + `warm_producers.py` — Layer 3a, built in Cycle 31, WIRED, and switched OFF.**

```python
@dataclass
class WarmFact:
    key: str; value: str | None; identity: str
    valid_from: str; ttl_seconds: int; provenance: str
```

It already provides every property this cycle needs:

| requirement | already in Layer 3a |
|---|---|
| staleness | `ttl_seconds` + `is_expired()`; `refresh_kernel` is a **page-fault** refresh — a producer runs only if its fact is missing or expired |
| the identity wall | `identity` on every fact; `active_facts(path, identity)` |
| provenance | `provenance` field — which instrument produced it |
| concurrency | `fcntl` locking + atomic temp-file write |
| history for mutable keys | `AUDITED_KEYS` with a `superseded_at` trail |
| latency budgeting | `refresh_kernel(keys=…)` so a status bar skips heavy producers |
| consumers | `engine.py` `_prepare` (into answer context), `chat.py`, `scout.py`, `webapi.py`, and the provenance receipt (`warm_facts_count`) |

Six producers exist (`timezone`, `serving_host`, `pending_approvals`, `scout_state`,
`machine_state`, `capability_state`, `interrupt_seed`). **`~/.kage/state/warm.json` does not
exist**, because `warm_context` is absent from config and defaults to `False`.

**`~/.kage/accounts/seats.json`** is the working precedent for the discipline: every field
measured, dated, with a `verify` block naming the instrument and a `do_not_trust` list. It is
why today's seat switch was verified correctly when three cold reviews and I had all reasoned
from the wrong file.

## 5. The architecture, and the line that makes it safe

Chirag: *"we are giving huge responsibility here."* Correct, and it is avoidable at one line:

> **Deterministic producers WRITE. The local model READS. It never authors a fact.**

A producer is a Python function returning a `WarmFact`. `produce_seat` would call the same
`limits[].kind` fingerprint `probe_seat_fingerprint.py` uses. The model's role is to make the
store conversational — *"which seat am I on, what's blocked, what was I doing"* — not to decide
what is true.

This is not a stylistic preference. The evidence is this session:

- the inherited compaction brief asserted *"folder names have lied six times"*; the record says
  four. It reached a pitch.
- a ~12.5-hour clock skew was invented in prose and fed to a reviewer before measurement
  disproved it.
- a correct finding about `allow_remote_control` was **downgraded** because the policy file was
  read while the *other* account was loaded.

Every one of those was prose standing in for a measurement. A ledger whose fields are produced
by code cannot make them.

**It is also forced by mechanics, independently:** `SessionEnd` hooks share a **1.5-second**
budget by default (raisable to 60s), Ollama cannot answer in that, and Ollama is single-slot
here — a per-session model call would contend with daily cockpit use.

## 6. The missing piece: a feed

Layer 3a cannot observe a Claude Code session, so the facts it would need do not reach it.
Claude Code's hook surface supplies the trigger. Confirmed against the installed binary
(v2.1.294 — `strings` contains `executeSessionEndHooks`, `executePostCompactHooks`) and the
[official reference](https://code.claude.com/docs/en/hooks):

- **`SessionEnd`** — fires once when a session terminates; matchers `clear`, `resume`, `logout`,
  `prompt_input_exit`, `other`; **cannot block**; 1.5s shared budget.
- **`PostCompact`** — fires after compaction, i.e. exactly when context is being discarded;
  matchers `manual`/`auto`; cannot block.
- **`SessionStart`** with `source: resume|fork` delivers `seconds_since_last_response`,
  `context_tokens`, `prompt_cache_likely_expired`, `estimated_cache_write_usd` — free
  instrumentation for *how stale* a resumption is.
- **Hook failure is non-blocking by default**; `onFailure: "block"` exists only in v2.1.295+,
  which this machine does not run. So a broken feed cannot break session start.

**Blast-radius caveat:** `~/.claude/settings.json` is **user-global** — any hook added there runs
for every project on this machine. `claude-pool` already sits there at lines 170 and 180, and
Cycle 83's review history is the cautionary tale.

## 7. Open decisions

- **D1. Does `warm_context` get turned on?** It is off by default and has been through ~50
  cycles. Turning it on injects facts into every answer's context on the `ask`/`chat` path — a
  live surface. **The pitch must establish why it was left off before assuming it should be on**;
  that reason is not yet known, and "nobody got to it" is a guess.
- **D2. Where is the boundary between `seats.json` and warm facts?** seats.json holds *stable
  identity* (uuids, org policy, slot names); warm holds *volatile state* (which seat is live
  now, what is half-done). Stating the line is what stops two sources of truth — the exact thing
  this cycle exists to prevent.
- **D3. Which producers?** Candidates: `seat` (fingerprint), `config_dirs`, `active_sessions`,
  `modes` (away/travel), `repo_state`. Each costs latency on the refresh path.
- **D4. Dual-seat operation — is `~/.claude-pro` revived before 2026-10-17?** Required for §3.
  Interacts with Cycle 81 §2.3's HARD rule against minting a token; the rule's stated reason is
  *measuring* quota, and reviving a seat for use is a different purpose. Chirag's call.
- **D5. Does the ledger cross machines?** The Vivobook and the Pixel are real clients. A
  machine-local ledger is simpler; a shared one is what "context survives the device" means.
- **D6. Reconcile with `docs/resume-surface-brainstorm-2026-10-07.md`**, which asked for a
  button that *"pulls up a brief and helps me navigate to my tabs so I can start."* That is this,
  and it should not be built twice.

## 8. Definition of done

1. **No fact in the store is model-authored.** Every producer is a Python function; verified by
   grep plus a test asserting no producer calls a model.
2. kage can answer *"which seat am I on and what is blocked"* without a network call, correctly,
   **including when a seat's credential is blank** (the `local_corroboration` method).
3. Facts are **identity-scoped**; no path merges two identities' state.
4. Every fact carries its **TTL and provenance**, and a stale fact renders as stale — never as
   current.
5. The feed is **non-blocking**, proven by deliberately breaking it and confirming a session
   still starts and ends.
6. Context survives a **seat change** (demonstrated across the Pro/uni pair) and a
   **transcript-tree change** (demonstrated against `~/.claude-pro`, whose tree is separate, so
   `--resume` cannot help).
7. **Failed attempts and corrections survive** into whatever a consumer reads. General handoff
   advice says drop them; CLAUDE.md says the mistake log *is* the deliverable, and this session's
   value was 48 review findings and four of its own errors.
8. Turning the feature off restores today's behaviour exactly.
9. `/export`, `cc-handoff` and `claude-handoff` are evaluated and the decision recorded, so this
   is not built in ignorance of what exists.

## 9. Out of scope

Mode-driven seat selection (Cycle 83). The `claude-pool` label and `exhausted()` fixes
(`cycle-81-slice2`). Automating any SSO/MFA handshake — never. Making kage *act* on the ledger;
this cycle makes it *know*, and acting is the "active mediator" step `README.md:413` names as
the target beyond it.

## 10. Evidence

Measured 2026-10-15: the three-axis switch diff and the policy-file before/after; the 792 MB /
≈4.0M-token transcript sizes; four concurrent Claude Code processes; `warm.json` absent with
`warm_context` unset; `~/.claude-pro` at HTTP 401 with refresh expiring 2026-10-17; the
`seven_day`-is-null shape difference between seats. Reproduce with
`scripts/probes/probe_seat_fingerprint.py` (selfcheck 17/17) and
`scripts/probes/probe_weekly_token_volume.py`. Stable facts are recorded in
`~/.kage/accounts/seats.json` (`quota_response_shape`, `concurrency`, `org_restrictions`).

Memories: [[reference_claude_multi_account_switching]], [[project_quota_shared_memory_walled]],
[[feedback_cockpit_real_usage_priority]], [[feedback_measure_the_deciding_question]],
[[feedback_validate_the_instrument_before_diagnosing]],
[[project_workflow_demonstration_learning]].

**The lesson this draft is built on:** four consecutive pitches in this territory proposed
building something already present. Draft 1 of *this* file proposed a ledger without grepping for
`warm`. The rule that would have caught all four is one line — **enumerate what exists before
designing**, and paste the grep output rather than recalling it.

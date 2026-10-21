# Cycle 81 · S1b plan — the two-seat quota fetcher

*Status: PLAN, cold-reviewed (14 findings), partly revised 2026-10-02. No code written.*
*Revised: F-3 settled, §6 Q1/Q2/Q3 answered, §7 carries the unapplied review items. **D3 in
§3.3 step 4 is superseded by §6 Q2** — cache the whole result under one key, not per seat.*
*Parent: [cycle-81-w3v1-quota-twin-seats.md](cycle-81-w3v1-quota-twin-seats.md). **No longer
blocked** — S1a-fix and S1a-fix-2 have both shipped, closing 9 defects in `_normalize_quota`
and `_same_seat` across two independent cold reviews.*
*Marked **SECURITY-CRITICAL** in the parent's §7.2: touches credentials and a network egress
path. Gets a subagent cold review against the real repo in addition to cloud-inline review.*

---

## 1. What S1b adds

One function returning **both** Claude seats' quota in a single call, so the w3v1 widget has a
data source. S1a already turns one raw payload into a normalized seat; S1b is the part that
fetches two of them safely.

```
   S1a (shipped)   raw payload  ->  {seat, session, weekly, source, error}
   S1b (this plan) config dirs  ->  [ normalized, normalized ]  + honest seams
```

## 2. Facts established before this plan, with evidence

**F-1. The keychain slot is DERIVABLE, not machine-specific.** Verified 2026-10-02 against
three known slots:

```
   CLAUDE_CONFIG_DIR unset         ->  "Claude Code-credentials"
   CLAUDE_CONFIG_DIR = <abs path>  ->  "Claude Code-credentials-" + sha256(<abs path>)[:8]

   /Users/mokashi/.claude-pro         -> d1cbf149   matches the known slot
   /Users/mokashi/.claude-university  -> 43017753   matches the known slot
   /Users/mokashi/.claude             -> 42f967c7   matches, and this slot does NOT exist,
                                                    corroborating claude-pool:27's warning
```

This is what makes S1b portable: nothing machine-specific gets hardcoded into `src/`.

**F-2. Setting `CLAUDE_CONFIG_DIR=~/.claude` is NOT the same as leaving it unset.** Unset reads
the unsuffixed slot; an explicit `~/.claude` computes `-42f967c7`, which does not exist, and
Claude Code reports "not logged in". **Never set it to `~/.claude` explicitly.**

**F-3. Both shapes are live at once — confirmed, not assumed.** The 2026-10-02 localhost read
of the university seat gave `five_hour` real (`utilization: 23.0`) and `seven_day` **null**.
`docs/backlog.md:1661` (a **working-tree** line number — that file is uncommitted) carries a 2026-08-29 live capture showing `limits[]` **and** the 18
flat top-level keys in one response. So S1a reading both is correct for a stronger reason
than caution.

Two fields in that capture S1b should carry through rather than discard: `severity`
(server-computed, so kage stops inventing thresholds) and `is_active` (which limit is
actually binding — live, `session` was `true` and `weekly_all` `false`). Neither is in S1a's
normalized shape today. **Adding them is a change to `_normalize_quota`, which is S1a's
surface, not S1b's** — fold it into S1a-fix rather than widening this slice.

**F-4. The current folder-to-seat mapping is inverted against `claude-pool`'s table** on both
rows: default holds **university**, `~/.claude-university` holds a stale **Pro**. Folder names
have mislabelled seats four times. This is why the label comes only from `limits[].kind`, and
why the duplicate-seat predicate exists.

**F-5. `claude-pool:59-88` refreshes on a 401** by running `claude -p ok`, self-described as
*"Costs one trivial inference call."* That is the forbidden mint. **kage must never call
`claude-pool` to read quota, and must never imitate that path.**

## 3. The three pieces

### 3.1 `_claude_slot(config_dir: str | None) -> str` — **SHIPPED 2026-10-02, 3 tests**

Pure. Returns the keychain item name per F-1. `None`, empty text, or a non-text value all
return the unsuffixed name — an empty setting means "not configured", and hashing an empty
string would otherwise produce a plausible-looking name for a directory nobody chose.

Normalisation is `os.path.abspath(os.path.expanduser(path))` and **deliberately not**
`Path.resolve()` (D12): resolve follows symlinks, and a config dir may legitimately be one,
so it would hash the target instead of the configured path and derive a slot that does not
exist. Verified: the tilde form, a trailing separator, and a redundant `./` step all give
`d1cbf149` for `~/.claude-pro`.

6 mutations, all caught. The three real item names are asserted as **literals** on purpose —
they are the only evidence the derivation is right, and computing them in the test would make
it agree with the code rather than with reality. One test bug worth recording: local's first
version compared a hardcoded `/Users/mokashi/...` against a `Path.home()`-derived path, which
passes here and **fails on `ubuntu-latest`** where home is `/home/runner`.

### 3.2 ~~`_claude_oauth_token(config_dir=None)`~~ → **`_claude_oauth_token_for(config_dir)`**

**SUPERSEDED by §6 Q3, which this section contradicted.** Extending the existing function
with a defaulted parameter does *not* protect the seven tests that patch it, because the
**monkeypatched replacement is what gets called**, not the real function — a zero-argument
lambda raises `TypeError` the moment a caller passes `config_dir`. Two of those seven are
S1cred's credential-redaction tests, so the blast radius includes security tests.

S1b therefore adds a **separate** `_claude_oauth_token_for(config_dir: str) -> str | None`
and leaves `_claude_oauth_token`'s signature and body untouched. The duplication is a few
lines; the alternative is editing a credential path that five tests pin exactly as it is.
Still never raises; still returns `None` on any failure. Must route its result through
`_usable_token` like the original does.

### 3.3 `get_claude_quota_seats() -> dict`

```python
{
  "available": bool,          # true if AT LEAST ONE seat produced a weekly
  "seats": [ <S1a normalized dict, plus "config_dir" and "active"> , ... ],
  "duplicate": bool,          # two configured seats resolved to one account
  "reason": str | None,       # set when available is false
  "fetched_at": float,
}
```

Per configured seat, in order:

1. Resolve the slot (3.1) and read the token (3.2). No token -> that seat gets an entry with
   `error: "not logged in"`, and the loop continues. One unlogged seat must never suppress the
   other.
2. Fetch `https://api.anthropic.com/api/oauth/usage` with the existing `_http._get`, the
   existing `anthropic-beta` header and `_CLAUDE_UA`, timeout 10.
3. Pass the parsed payload through S1a's `_normalize_quota`.
4. ~~**Cache per seat** — `_cached("claude:" + <config_dir or "default">, ...)`~~
   **SUPERSEDED by §6 Q2.** The hazard this step named is real — `_cached`'s own ponytail at
   `webapi.py:49` says the key is provider-only, so a shared key would serve seat B seat A's
   payload for up to the TTL, and since the *label* is derived from the payload, both seats
   would then render as the same seat. But the fix is wrong: a per-seat entry has no
   `available` key, so `_cached`'s TTL branch silently assigns every success the 30s error
   TTL. **Cache the whole `get_claude_quota_seats()` result under one key instead** — it has
   a real top-level `available`, and one call deserves one cache entry.
5. **Audit per seat** — the existing `quota_check` record gains a `seat` field. Today it is
   `{"type":"quota_check","provider":"claude","outcome":"ok"}` with no seat, so two seats
   produce two indistinguishable records.

Then: if two seats normalized to the same identity, or `_same_seat` returns True, set
`duplicate: true`. The widget renders a visible "one seat, read twice" seam rather than two
seats (F-4).

### 3.4 Which seats are configured — the Adoptable question

New config key, default **single-seat**, so a fresh install behaves exactly as today and the
twin-seat view is opt-in:

```json
"claude_seats": [ {"config_dir": null} ]
```

Chirag's machine sets `[{"config_dir": null}, {"config_dir": "~/.claude-pro"}]`.

Recommended over the two alternatives: hardcoding the pair makes a shipped module depend on
one machine's layout, and scanning `$HOME` for `.claude*` directories is magic that would have
picked up the stale `~/.claude-university` and produced exactly F-4's duplicate.

A `config_dir` of `"~/.claude"` must be **rejected with a clear reason**, not silently
accepted, per F-2.

## 4. Non-negotiable constraints

```
[ ] NEVER refresh or mint a token. A 401 sets that seat's error and stops. No retry.          
[ ] Never invoke the `claude` binary, and never call claude-pool (F-5).                       
[ ] Never derive a seat label from a folder name (F-4). Only limits[].kind, via S1a.          
[ ] A seat that cannot be read degrades alone; the other seat still renders.                  
[ ] Never raise. Every failure is a seam in the return value.                                 
[ ] Never log, audit, or return the token or any part of it.                                  
[ ] config_dir "~/.claude" is rejected with a reason (F-2).                                   
[ ] ONE cache key for the whole result (§6 Q2, supersedes D3). Per-seat audit record.         
[x] Authorization is never replayed across a cross-host redirect (D7) -- SHIPPED af20fda.    
[ ] claude_seats is validated; a bad entry fails closed with a reason (D11).                  
[x] The path-normalisation call is named exactly (D12) -- RESOLVED, differently than this  
    item anticipated: the derivation is vendor-exact `unicodedata.normalize("NFC", raw)` with  
    NO expanduser/abspath/resolve at all, so symlinks are moot. Re-verified 2026-10-06.           
[ ] get_claude_quota is NOT modified; 7 tests patch its token reader zero-arg (D13).                
[ ] available is false ONLY when no seat produced a weekly, with a reason.                    
```

## 5. Tests to plan for (step 4; local writes them at step 5)

1. slot derivation: `None` -> unsuffixed; a path -> the sha256-suffixed name, asserted against
   a computed expectation, not a literal
2. `_claude_oauth_token()` with no argument reads the unsuffixed slot — the backwards-compat
   guard for every existing call site
3. two seats, both good -> two entries, `available` true, `duplicate` false
4. one seat has no token -> that seat carries an error, the other still renders, `available`
   stays true
5. a 401 on one seat -> error seam, and **no subprocess invocation of `claude`** (assert the
   mint never happens, by spying)
6. **a successful result gets the 180s TTL, not the 30s error TTL** — the §6 Q2 bug, which
   is invisible without a test that reads the TTL branch's chosen value. Mutation-tested by
   caching a per-seat dict instead and confirming the TTL collapses to 30.
7. two seats resolving to one account -> `duplicate` true
8. `config_dir: "~/.claude"` -> rejected with a reason
9. no seats produce a weekly -> `available` false with a reason, never true-with-nulls
10. **a redirect to a different host does not carry the Authorization header** (D7) — the
    one test here that is about egress rather than correctness
11. a malformed `claude_seats` (not a list / entry not a dict / `config_dir` not a string)
    fails closed with a reason and fetches nothing (D11)
12. the slot hash is stable across a trailing slash and a `~` form of the same directory,
    and is NOT taken through a symlink-following resolve (D12)

## 6. Open questions — three answered 2026-10-02, one still open

**Q2 — ANSWERED, and §3.3 step 4 as written ships a bug.** A per-seat key is **necessary but
not sufficient**. `_cached` (`webapi.py:48-58`; its ponytail comment is at 49) picks its TTL with:

```python
ttl = _QUOTA_TTL_SEC_OK if hit[1].get("available") else _QUOTA_TTL_SEC_ERROR
```

S1a's normalized seat dict has keys `seat`/`session`/`weekly`/`source`/`error` and **no
`available`**, so `.get("available")` returns `None`, which is falsy, and every *successful*
per-seat entry silently gets the **30-second error TTL** instead of 180. The widget would
poll Anthropic six times more often than intended, forever, with nothing failing loudly.

**Revised D3: cache the WHOLE `get_claude_quota_seats()` result under ONE key** — that dict
has a real top-level `available`, so the TTL branch works as written, and one key for one
call is also the simpler thing. Per-seat keys only become right if seats are ever fetched
independently, which nothing asks for. §3.3 step 4 is superseded by this paragraph.

**Q3 — ANSWERED: extend in place, but the existing tests break.** **Seven** tests patch
`_claude_oauth_token` with a **zero-argument** lambda — and **two of the seven are S1cred's
credential-redaction tests**, so the blast radius includes security tests; calling it with a `config_dir`
argument raises `TypeError` in each. A default-valued parameter does not save them, because
the monkeypatched replacement is what gets called, not the real function. So either the
patches get the parameter too, or S1b adds `_claude_oauth_token_for(config_dir)` and leaves
the original's signature untouched. **Recommend the separate function** — it keeps a
credential path that five tests already pin exactly as it is, and the duplication is three
lines. This is cold-review item D13; `get_claude_quota` must not be modified in this slice.

**Q1 — ANSWERED: single-seat default is right.** It is the Adoptable answer (a fresh install
behaves exactly as today) and D8 is the reason to be careful, not to change it: once S1b
lands, the default seat is reachable through both `get_claude_quota()` and
`get_claude_quota_seats()`, so the cockpit must call **one** of them, not both, or it fetches
the same seat twice per poll.

**Q4 — STILL OPEN, Chirag's call.** Is there a cross-identity concern in returning both seats
to one cockpit request? The two Claude accounts are a different axis from kage's
`personal`/`burner` identities, and the parent pitch notes this axis is introduced without
being named. Cycle 61's narrowing of `_VIEW_HANDLERS` to `limits` only is the nearest
precedent, and it went the conservative way.

## 7. Carried cold-review items not yet folded into the sections above

```
D7   DONE, shipped af20fda. `_NoCredentialRedirect` in src/kage/http.py drops
     authorization/proxy-authorization/cookie on any scheme, host or port change,
     and both _get and _post_json go through an opener carrying it. Reproduced with
     two loopback servers before the fix; 7 mutations caught.
D11  claude_seats needs validation -- not a list, an entry that is not a dict, a
     config_dir that is not a string, all fail closed with a reason.
D12  DONE, and the premise was wrong. The hash is NOT over an absolute path string --
     the vendor binary hashes the RAW CLAUDE_CONFIG_DIR value NFC-normalised and
     nothing else. So there is no normalisation call to name: expanduser, abspath,
     normpath and resolve were all REMOVED. A "~" now fails closed rather than being
     expanded. Re-verified against the live code 2026-10-06, and the trailing-slash
     example above still holds exactly:
       /Users/mokashi/.claude-pro    -> d1cbf149
       /Users/mokashi/.claude-pro/   -> f3e85e33
       /Users/mokashi/./.claude-pro  -> 314d7697
       ~/.claude-pro                 -> Claude Code-credentials-invalid
D11  STILL OPEN and is the remaining half of OPEN-2. _claude_slot fails CLOSED for a
     "~" path (returns a non-matching sentinel) but says nothing, so a misconfigured
     seat just goes quietly missing. The loud rejection belongs in claude_seats
     validation, which this slice builds.
```

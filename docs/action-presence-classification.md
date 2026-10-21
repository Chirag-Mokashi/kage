# Action presence classification — who has to be there for what

*Reference doc, not a cycle. Written 2026-10-17. Living — update it when an action is added,
not on a schedule.*

*It answers one question that had never been asked explicitly: **for each thing kage can do,
does a human have to be present, and does it have to be Chirag specifically?** Every
authentication question downstream — Touch ID, hardware keys, confirmations — is unanswerable
until this classification exists, which is why it came first.*

---

## 1. The distinction everything rests on

FIDO's own vocabulary is the right frame, and the two halves are routinely conflated:

| | what it proves |
|---|---|
| **User Presence (UP)** | *someone* touched the authenticator. Proves a human is there — **not which human.** |
| **User Verification (UV)** | the **enrolled person** unlocked it, via biometric or PIN. **Only UV answers "is it Chirag."** |

A touch-only security key can never produce UV — a tap is presence, not identity. In WebAuthn
the UV flag lives in the *signed* authenticator data, so a relying party verifies that it
happened rather than merely requesting it.

## 2. What this machine can actually do — measured, not assumed

| | state (2026-10-17) |
|---|---|
| **Touch ID** | enrolled and active (unlock + ApplePay) — **the only UV-capable authenticator here** |
| FIDO security key | none attached |
| Apple Watch | none paired (`companions = 0`) |

Full mechanics, error codes and the three things that look possible and are not:
[[reference_touchid_local_auth_ceiling]].

## 3. The rule that falls out, and it is the useful part

> **A UV requirement is identical to "this action cannot be performed remotely."**

Touch ID over SSH raises a sheet on the **physical screen** and `evaluatePolicy` has **no
timeout** — so from the Pixel the call does not fail, it **hangs indefinitely**, leaving an
approvable sheet on a Mac whose lid is shut. A launchd *daemon* can never do it at all
(`-1004 notInteractive`; the Secure Enclave is independently inaccessible to daemons).

Two independent measurements agree that a closed lid means no UV: Apple's own
`builtInSensorInaccessible` flag, and a reported Safari bug where macOS in clamshell sets
**UV=false despite `userVerification: "required"`**.

**So the question for each action is not "is it dangerous?" but "would Chirag ever legitimately
need to do this from his phone at work?"** Away mode exists so the Mac works while he is on
shift; a UV gate is a declaration that a given action is *not* part of that.

## 4. Tier 0 — runs with nobody there, by design

```
monitor.observe (every 5 min)   monitor.ax        monitor.digest (07:00)
away.watchdog                   travelmode.watchdog
serve                           websearch         quota.ping
```

Eight launchd jobs. A presence check here is not a trade-off, it is a contradiction.

**The finding worth recording: two of these already take consequential action unattended.**
Monitor deposits distilled notes into the Librarian queue, and Scout's Stage 3 makes a **cloud
dispatch** on a schedule. kage therefore *already* writes to memory and egresses with no human
present. That is deliberate — Scout is proactive by design — but **"nothing consequential
happens unattended" was never true**, and any future policy has to start from that rather than
assume it.

The consequence for anything in Tier 0: it must be **low-consequence or reversible by
construction**, because no check will ever protect it. This is the same reasoning that chose
fail-open in `cycle-85` D2 and "do not write the names" in D3 — neither relies on a human
being there.

## 5. Tier 1 — needs a human today, verifies nothing

Every one of these assumes *whoever typed it is Chirag*. There is no check of any kind.

| action | reversible | what it touches |
|---|---|---|
| `privacy review` → **[v]ault** | **no** | `add_pattern` into **Pass 1, the silent pass** — unanchored, permanent, affects every future gated text |
| `allow add` | no | permanently un-redacts a value in all future gated text |
| `forget` | no | deletes the note **and** the markdown file |
| `identity set-class` | yes, but | moves the wall; read-only to standard opens every write arm |
| `calendar approve` | partly | creates a **real event**; if others were invited they have already seen it |
| `librarian approve` | via `forget` | writes a note |
| `sensitive add` | editable | adds a vault pattern |

## 6. Tier 2 — no human, no consequence

`recall · list · status · where · doctor · queue · scan · show`

## 7. The classification

**UV-gated — and being unable to do these remotely is the point, not a cost:**

- **`privacy review` → [v]ault** — irreversible, silent, and it changes every future dispatch.
  Nobody should vault a pattern one-handed during a shift.
- **`allow add`** — the mirror image: permanently un-redacts PII.
- **`identity set-class`** — moves a security boundary.

**Stays as it is (a human, unverified) — because remote use is legitimate:**

- **`forget`** — irreversible, but *"delete that note I just realised was wrong"* is a real
  away-mode need.
- **`calendar approve`** — the entire point of the propose/approve split is approving from
  wherever you are.
- **`librarian approve`** — reversible via `forget`, and queue triage from the phone is the
  use case.

**Unchanged:** Tier 0 and Tier 2.

Three actions, all of which happen at a keyboard anyway. The availability cost is near zero.

## 8. What is deliberately NOT built, and why

**No UV layer is scheduled.** The classification is the deliverable; the biometric is not.

All three UV candidates are interactive CLI commands that already require a terminal, so the
marginal gain is *"someone with shell access to Chirag's unlocked Mac cannot vault a pattern."*
That is a narrow threat, and [[reference_touchid_local_auth_ceiling]] already records that the
weak joint is **who is allowed to ask**, not the biometric: an ad-hoc-signed interpreter can be
invoked by any local process, so the check is bypassable by the same attacker it defends
against. Closing that properly needs caller-code pinning or a root-owned execute-only binary —
a real piece of work, not a flag.

**The higher-value change this exercise actually surfaced needs no biometric at all:**
`privacy review`'s **[v]ault** is a single keystroke to an irreversible, silent, unanchored
Pass-1 pattern. A typed confirmation **showing the exact pattern that will be added** closes
more real risk than Touch ID would, costs nothing, and works over SSH. Tracked in
`docs/backlog.md`.

**And the honest framing to preserve:** where no check is possible, kage must not *pretend* one
happened. Describing an unverified action as authenticated is the same overclaim class as
`arm_reaches_network` being called fail-closed and the *"never crash the cockpit"* comment —
both caught by cold review.

## 9. Related

- [[reference_touchid_local_auth_ceiling]] — mechanics, error codes, the three dead ends
- `docs/cycle-85-fm-name-stage-in-the-gate.md` §4 D2/D3 — the two decisions that applied the
  Tier 0 reasoning before this doc existed
- [[feedback_away_and_travel_mode_are_distinct]] — away mode is the reason Tier 0 is large

# Cycle 68 — mobile arm foundation + presence-triggered away mode

*Status: **SUPERSEDED 2026-09-12, never built.** A full-day live probe campaign
(2026-09-12, see `docs/backlog.md`'s dated entry) tested this pitch's central mechanism
directly: step-count DELTA is impossible (Android 17 masks step values in `dumpsys`
output), and every distance-gradient candidate tried as a replacement (RSSI, WiFi link
speed, ICMP RTT/loss, classic Bluetooth RSSI) was found dead — either frozen, non-portable
across devices, or overlapping between "docked at the desk" and "at the far edge of range."
Separately, Chirag explicitly rejected any automatic/unattended trigger mechanism ("we still
need a button to switch on and off"), which independently kills Slice 3 regardless of
whether Slice 2's derivation could be made to work. The goal itself was also reframed:
Chirag's actual ask is lid-closed remote OPERATION (phone controls the Mac), not presence
DETECTION (Mac infers where Chirag is) — a different problem needing a different mechanism.
See `docs/cycle-69-lid-closed-remote-control.md` for what replaces this. Kept on disk,
un-deleted, because the sensor research here (21 live Pixel sensors, the step-counter
approach, Doze timing data) is real and citable even though the design built on top of it
is not being pursued.*

*Evidence base: `docs/device-samsung-a17-connectivity.md`,
`docs/device-pixel-8-connectivity.md`, `docs/device-capability-probe-2026-09-09.md`,
`docs/mobile-control-surface-plan-2026-09-11.md`. Every capability claim below was measured
live on 2026-09-09/10/11 — none is inferred from documentation.*

---

## Why now

Two things came together on 2026-09-11.

**1. `scripts/away-mode.sh` exists but nothing decides when to run it.** It is a wifi
watchdog for lid-safe unattended operation, invoked **by hand**. kage has no signal for
"Chirag left." The whole away-mode mechanism is built and sitting idle behind a manual
trigger.

**2. The Pixel turned out to be able to supply that signal, and the A17 cannot.** This was
not obvious and the earlier planning had it backwards. Measured:

| | A17 (Android 16) | Pixel 8 (Android 17) |
|---|---|---|
| Live sensor **values** from `shell` | ❌ **registry only, zero event history** | ✅ **21 sensors, fresh timestamped values** |
| Standard `sensor.proximity` | ❌ absent entirely | ✅ `TMD3719`, `perm: n/a` |
| `wifi.rtt` ranging | ❌ absent | ✅ present, service live |

And the **roles are fixed** (Chirag, 2026-09-11): the **A17 is 95% docked and always within
20 m** — a stationary node whose position is a *constant*, so it can never sense presence.
The **Pixel is carried.** Presence therefore lives on the Pixel; reliability lives on the
A17. See `[[project_two_phone_roles]]`.

**Five presence-relevant sensors are live-readable on the Pixel over plain adb, no APK:**
accelerometer (~6 Hz, freshness verified by two reads 6 s apart), ambient light, proximity,
**step counter**, device orientation.

---

## Standing constraints this cycle must honour

Non-negotiable. Two are Chirag's explicit words.

1. **Presence must NEVER be wired to unlocking.** Verbatim: *"Let's keep it password or
   proximity via my phone thing. Let's not change that."* Nothing in this cycle touches
   authentication.
2. **Weak signals may only RESTRICT, never relax.** A presence signal may **trigger** away
   mode. It may **never** exit away mode — leaving is Chirag's action alone. This cycle is
   one-directional by construction, not by policy.
3. **ToS gate** — no WhatsApp automation is built here (`[[project_layer8_browser_arm]]`).
   Not in scope.
4. **Notification content is out of scope.** The read capability exists and is invasive;
   this cycle does not touch it.
5. **Dev-workflow gate** — cloud plans and reviews; local (Qwen3) writes every line of code
   and tests. Slice 2's derivation logic is marked **security-critical** and takes a
   subagent cold review in addition to inline review, because a wrong verdict there changes
   machine state unattended.

---

## The hard problem, stated honestly

**An unreachable Pixel is ambiguous, and conflating it with "away" is the central design
risk of this cycle.**

The Pixel can go unreachable for two completely different reasons:

- Chirag **left** with it → away is correct
- It is **sitting on the desk in Doze** → away is *wrong*, and the A17's measured behaviour
  (deep Doze in **~90 s**, wireless adb dead at **18 min**) shows how routine this is

From the Mac these are indistinguishable at the moment of disconnection. **So "unreachable"
must never by itself mean "away."**

### The disambiguator: step-count delta before disconnection

The step counter is the one sensor that reports a *person*, not a device. A phone bumped on a
desk moves the accelerometer; only walking moves the step count.

```
last reachable sample:  steps rising   -> then unreachable  =>  WALKED AWAY  (away)
last reachable sample:  steps flat     -> then unreachable  =>  DOZING       (unknown)
```

This is the design's load-bearing idea and it is **untested**. Slice 2 must prove it or
report that it failed — see Risks.

### Three states, never two

`present` · `away` · **`unknown`**

`unknown` is a first-class outcome, not a failure to be coerced into one of the others. A
signal that cannot distinguish two cases must say so. Only `away` acts.

---

## Slice 1 — `phone.py`: the connection layer

*Mechanical. The foundation everything else needs — and the thing Chirag called "the mobile
arm."*

New module `src/kage/phone.py`. No presence logic; purely "reach a phone reliably."

**Discovery must be mDNS-first, and this is not a preference.** Wireless debugging
advertises `_adb-tls-connect._tcp` on an **ephemeral port** (observed `40513` on the Pixel,
`41123` on the A17). A hardcoded port is wrong by construction:

```
adb mdns services
  adb-<DEVICE_SERIAL>-p2Xr1n  _adb-tls-connect._tcp  192.0.2.30:40513   <- Pixel
  adb-<DEVICE_SERIAL>-YgoYiW     _adb-tls-connect._tcp  192.0.2.40:41123    <- A17
```

Functions:

| Function | Behaviour |
|---|---|
| `discover(serial) -> str \| None` | mDNS lookup by serial → `"host:port"`. Returns `None` on miss |
| `resolve(serial) -> str \| None` | `discover()`, else the USB serial if `adb devices` lists it, else `None` |
| `adb(serial, *args, timeout) -> str \| None` | Run one adb command. `None` on any failure — never raises, never a partial string |
| `reachable(serial) -> bool` | Cheap liveness (`shell echo`) |

**Requirements earned from live failures, each stated as behaviour:**

- **A single mDNS miss is not a failure.** Observed once in a 38-sample run, recovered the
  next sample. `resolve()` must tolerate one miss (retry once) before reporting `None`.
- **Every call is deadline-bounded.** Observed RTT ranges from 50 ms to 2.39 s depending on
  Doze. Cycle 66's timeout construction is the precedent: a bare executor with explicit
  `shutdown(wait=False)`, *not* a `with` block — `Executor.__exit__` calls
  `shutdown(wait=True)` unconditionally and blocks the caller past the deadline.
- **`adb connect` before use.** A discovered endpoint is not a connected one.
- **No shared mutable module state.** Per the FULL-SUITE VERIFICATION RULE, state nothing
  re-initialises is what breaks unrelated tests.

**Explicitly NOT in Slice 1:** no arm registration, no `kage` subcommand, no cockpit. Those
are Cycle 69 once this is proven.

---

## Slice 2 — presence derivation (**SECURITY-CRITICAL**)

*This slice decides whether the machine changes state unattended. It gets a subagent cold
review against the real repo in addition to inline review.*

`phone.py` gains sensor reading; a new `presence.py` does the deriving. Split deliberately:
reading is mechanical, deriving is a judgment with a constraint attached.

**Reading.** `dumpsys sensorservice` emits event history for sensors with listeners:

```
ICM45631 Accelerometer: last 50 events
   1 (ts=84758.429820355, wall=21:03:53.245) 0.23, -0.10, 9.79,
```

`read_sensors(serial) -> dict` returns the newest sample per sensor with its `ts`, for:
accelerometer, step counter, ambient light, proximity. Every field independently optional —
**a missing sensor yields `None` for that key, never a zero.** A zero lux reading and an
absent light sensor are different facts and must not render identically.

**Deriving.** `derive(current, previous) -> ("present"|"away"|"unknown", reason)`

| Condition | Verdict |
|---|---|
| Reachable, steps rising | `present` |
| Reachable, steps flat, accelerometer still | `present` (at desk) |
| Unreachable, **last sample had steps rising** | **`away`** |
| Unreachable, last sample steps flat | `unknown` (probably Doze) |
| Unreachable, no previous sample | `unknown` |
| `ts` older than a staleness ceiling | `unknown` |

**`reason` is mandatory**, not decoration: it is the audit record for why state changed, and
Cycle 58's receipt-honesty principle applies — a verdict that cannot say why it fired is not
trustworthy.

**Hard invariants, each needing a test that fails if the invariant is removed:**

- `derive()` **never returns `present` when unreachable.** Absence of evidence is not
  evidence of presence.
- `unknown` **never triggers any action.**
- The function is **pure** — inputs to verdict, no I/O, no clock read. Testable
  exhaustively, which is why it is separated from reading.

**Staleness is a real trap, not a hypothetical.** `ts` is seconds since boot, and the Pixel's
uptime was 84,773 s when probed. A sensor whose listener detached keeps its last event
forever; a 9-hour-old proximity reading (observed: events at `10:48` and `20:02` in the same
buffer) must read as `unknown`, never as fact.

---

## Slice 3 — wire it to away mode, one direction only

*Small by design. The whole point is that it can only restrict.*

A supervisor loop (interval config-driven) calls `derive()` and, **on `away` only**, invokes
`scripts/away-mode.sh`.

| Property | Decision |
|---|---|
| Direction | **Enter only.** No exit path exists in the code |
| Exiting away mode | Chirag, by hand. Unchanged |
| `unknown` | logged, never acted on |
| Audit | every verdict + `reason` to `audit.jsonl`; a **new** event type |
| Default | **OFF** behind a config flag, like `screen_context_enabled` (Cycle 61) |
| Idempotence | already-away must not re-invoke |

**Why enter-only is architecture, not policy:** if the code contains no exit path, the
restrict-only constraint cannot be violated by a later bug, a config mistake, or a future
cycle that forgets the rule. A policy check can be removed; a missing function cannot be
called.

---

## What this cycle does NOT do

Stated so scope cannot drift — the over-scoping that forced Cycles 48/49 to be re-cut.

- **No RTT ranging.** Hardware and service are present on the Pixel, but `cmd wifi` has no
  ranging verb — `WifiRttManager` is app-only. **An APK is a separate decision**, and the
  honest test is whether Slices 1–3 prove insufficient in real use first.
- **No BLE proximity.** `enableBle` needs root (`SecurityException`); no discovery verb
  exists in `cmd bluetooth_manager` at all. Also app-only.
- **No messaging** — read or write. ToS-gated and separately invasive.
- **No unlock integration.** Ever.
- **No cockpit UI.** Backend only, as Cycle 67 did.
- **No A17 involvement.** It cannot sense presence. Its reliable act-channel role is real but
  is Cycle 69's subject.
- **No Mac-side HID idle.** `ioreg -c IOHIDSystem` gives idle seconds for free and is
  probably a *better* presence signal than any phone — but it is a different mechanism with
  no phone dependency, and folding it in here would make this two cycles. **Flagged as
  likely Cycle 69**, and Slice 3's interface should not assume the phone is the only source.

---

## Risks, honestly

| Risk | Severity | Mitigation |
|---|---|---|
| **The step-delta disambiguator does not work** — this is the design's load-bearing untested idea | **HIGH** | Slice 2 must validate it against real walk-away-vs-Doze traces **before** Slice 3 is built. If it fails, the cycle ships Slices 1–2 and `away` is never derived — a real outcome, not a failure to hide |
| Step counter may not update in Doze | **HIGH** | It is a low-power hardware-batched sensor and *should*. **Unverified.** Same gate as above |
| Pixel channel dies on battery like the A17's did | MEDIUM | Wireless-debugging survival was **under test** when this was written. If it dies, `unreachable` becomes the common case and `unknown` dominates — the cycle still ships correct, just quiet |
| False `away` while Chirag is at the desk | MEDIUM | Exactly what three-state + step-delta exists to prevent. The failure mode is a machine locking itself down unnecessarily — annoying, not dangerous, and the restrict-only direction is why |
| `dumpsys sensorservice` output format changes | LOW | Parser must fail to `None`, never raise or guess |
| Pixel leaves the LAN entirely | LOW | Reads as unreachable; handled |

**The honest summary of risk:** the connection layer (Slice 1) is near-certain to work — it is
measured. The presence derivation (Slices 2–3) rests on one untested hypothesis. **Slice 1 is
worth building regardless of whether that hypothesis holds.**

---

## Definition of done

- [ ] Slice 1: `phone.py` — mDNS-first discovery, single-miss tolerance, bounded calls,
      `None` on every failure. Tests against fake `adb` output including a malformed dump
- [ ] Slice 2: `read_sensors()` + pure `derive()`. Invariant tests, each mutation-verified
      (removing the invariant makes its test fail). **Subagent cold review.**
- [ ] Step-delta hypothesis **validated or reported failed**, against real traces from a walk
      away and a desk-Doze. Not asserted from reasoning
- [ ] Slice 3: enter-only supervisor, config-gated default-off, audited with `reason`,
      idempotent
- [ ] One correction-log entry per cloud correction of local's output, with a `Pattern:` line
- [ ] Full suite green (`uv run pytest -q`), `uvx ruff@0.16.2 check src/kage` clean
- [ ] `docs/device-pixel-8-connectivity.md` updated with whatever the validation finds

---

## Cold review

**Not yet reviewed.** This pitch is cloud-authored, so per dev-workflow it needs a review
from an independent context before build. The reviewer should specifically attack:

1. **The step-delta hypothesis** — is walked-away-vs-Doze genuinely separable, or is this
   reasoning that sounds right? Does the step counter update in Doze at all?
2. **The staleness ceiling** — `ts` is boot-relative; is there a reboot case where a stale
   `ts` looks fresh?
3. **Slice 3's enter-only claim** — is there any path, including a future config value, by
   which this exits away mode?
4. **Whether Mac HID idle makes Slices 2–3 unnecessary.** If one `ioreg` read is a better
   presence signal than four sensors across a flaky channel, this cycle should be re-cut to
   Slice 1 plus an HID-idle trigger. **The reviewer should take this seriously rather than
   assume the phone is the answer** — it is the strongest argument against this pitch as
   written.

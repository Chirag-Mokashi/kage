#!/usr/bin/env python3
"""What can Touch ID do on this machine, without prompting for it?

Answers, read-only and with NO biometric sheet:
  - is Touch ID usable, enrolled, locked out, or physically inaccessible
  - the enrollment tamper hash, and which API to read it from
  - whether an interactive sheet could even be presented right now
  - which LAPolicy values this machine will accept

WHY THIS EXISTS AS A PROBE: three claims about this surface were wrong when
asserted from documentation alone (2026-10-13) --
  1. `evaluatedPolicyDomainState` is DEPRECATED since macOS 15.0. The
     replacement is `domainState.biometry.stateHash`. Both return the same
     bytes today, so reading the deprecated one looks fine and is not.
  2. `touchIDAuthenticationAllowableReuseDuration` does NOT give a grace
     window for your own prompts. The header is explicit: it reuses matches
     "from the device lock screen" only, max 300s. It will never observe your
     own evaluatePolicy success. There is no cross-process grace window at any
     entitlement level.
  3. `LAEnvironment.currentUser()` is the entry point, NOT
     `currentEnvironment()`, which does not exist.
  4. MEASURED 2026-10-13, reproduced twice, and it contradicts the widely
     cited documentation: `evaluatePolicy` SUCCEEDS over SSH on macOS 27.2.
     The caller's security session genuinely lacks graphic access --
     SessionGetInfo gives 0x6030 locally (HasGraphicAccess|HasTTY) vs 0x5020
     over SSH (HasTTY|IsRemote), per Apple's own AuthSession.h -- and the
     sheet still draws on the physical screen and the remote caller gets
     success=True. The chain "no graphic access -> -1004 notInteractive" has
     a TRUE premise and a FALSE conclusion here. Do not assume a remote
     caller cannot prompt. The real hazard is the opposite: a remote call
     puts a sheet on a screen nobody may be sitting at, and blocks.

Run: uv run python scripts/probes/probe_localauth_capability.py
Needs no pip install -- the framework loads through pyobjc-core, which kage
already depends on. Run with -u if you pipe it; a native exit() discards a
block-buffered stdout and the output then looks like silence.
"""
import binascii

import objc
from Foundation import NSBundle

NSBundle.bundleWithPath_(
    "/System/Library/Frameworks/LocalAuthentication.framework").load()


def _cls(name):
    try:
        return objc.lookUpClass(name)
    except Exception:
        return None


def main() -> int:
    out = {}

    env = _cls("LAEnvironment").currentUser()
    st = env.state()
    bio = st.biometry()
    for attr in ("localizedName", "iconSystemName", "biometryType", "isUsable",
                 "isEnrolled", "isLockedOut", "builtInSensorInaccessible"):
        try:
            out[f"biometry.{attr}"] = getattr(bio, attr)()
        except Exception:
            out[f"biometry.{attr}"] = None
    sh = bio.stateHash()
    out["biometry.stateHash"] = binascii.hexlify(bytes(sh)).decode() if sh else None
    out["userPassword.isSet"] = st.userPassword().isSet()
    out["companions"] = len(st.companions() or [])

    ctx = _cls("LAContext").alloc().init()
    for pol, name in ((1, "biometrics"), (2, "biometrics_or_password"),
                      (3, "companion"), (4, "biometrics_or_companion")):
        try:
            out[f"canEvaluatePolicy.{name}"] = bool(ctx.canEvaluatePolicy_error_(pol, None))
        except Exception:
            out[f"canEvaluatePolicy.{name}"] = None

    # Is THIS process remote?  kCGSSessionOnConsoleKey was used here until
    # 2026-10-13 and is wrong for the job: it reports whether the MACHINE has a
    # console session, not whether the CALLER has one, so it returned True from
    # an SSH process.  SessionGetInfo(-1, ...) asks about the caller's own
    # security session.  Bits from Apple's AuthSession.h.
    try:
        import ctypes
        sec = ctypes.CDLL("/System/Library/Frameworks/Security.framework/Security")
        sec.SessionGetInfo.restype = ctypes.c_int32
        sec.SessionGetInfo.argtypes = [ctypes.c_int32,
                                       ctypes.POINTER(ctypes.c_int32),
                                       ctypes.POINTER(ctypes.c_uint32)]
        sid, attrs = ctypes.c_int32(0), ctypes.c_uint32(0)
        if sec.SessionGetInfo(-1, ctypes.byref(sid), ctypes.byref(attrs)) == 0:
            a = attrs.value
            out["caller.sessionId"] = sid.value
            out["caller.attrs"] = f"0x{a:04x}"
            out["caller.hasGraphicAccess"] = bool(a & 0x0010)
            out["caller.isRemote"] = bool(a & 0x1000)
    except Exception:
        out["caller.isRemote"] = None

    width = max(len(k) for k in out)
    for k, v in out.items():
        print(f"{k:<{width}}  {v}")

    # Two SEPARATE verdicts. Conflating them is what made the old single
    # PROMPT_POSSIBLE line wrong.
    print()
    usable = bool(out.get("biometry.isUsable"))
    print("BIOMETRY_USABLE:", usable)
    if not usable:
        print("  REASON:", "locked out" if out.get("biometry.isLockedOut")
              else "sensor inaccessible (clamshell?)" if out.get("biometry.builtInSensorInaccessible")
              else "not enrolled" if not out.get("biometry.isEnrolled")
              else "biometry unusable")

    # A remote caller CAN prompt (measured). The question is whether anyone is
    # at the screen to answer, which this probe does not attempt to answer --
    # see cycle-83 D5. Report the fact, not a guess dressed as a verdict.
    # Gate on the POSITIVE capability, not on "not remote". sessionIsRemote is
    # FALSE for launchd daemons, cron and the tmux server -- all of which also
    # have no graphic access -- so "not remote" lets every one of them through.
    # (Bit 0x2000 tracks graphic access in every sample seen so far but is NOT in
    # AuthSession.h. Do not read it.)
    gfx = out.get("caller.hasGraphicAccess")
    print("CALLER_HAS_GRAPHIC_ACCESS:", gfx)
    if gfx is False:
        print("  DECLINE WITHOUT PROMPTING. Prompting from here still succeeds on")
        print("  macOS 27.2 -- the sheet is routed to the CONSOLE session -- but a")
        print("  success then means 'a human touched the sensor', not that this")
        print("  caller was authorized, and with nobody there the call hangs")
        print("  indefinitely leaving an approvable sheet on a physical screen.")
        print("  (corroborated independently on macOS 26: omni-dev PR #1776)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

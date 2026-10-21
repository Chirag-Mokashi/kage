#!/usr/bin/env python3
"""Does a Touch ID sheet actually DRAW for an unbundled, ad-hoc-signed binary?

*** THIS PROBE PUTS A TOUCH ID PROMPT ON SCREEN. *** Cancelling it still
answers the question.

VERDICT, measured 2026-10-13 (macOS 27.2, arm64, Homebrew python 3.14.5,
Signature=adhoc, Info.plist not bound, TeamIdentifier not set):
  the sheet draws and evaluatePolicy returns success=True.
  No .app bundle, no provisioning profile, no Developer account, no entitlements.

THE ONE NON-OBVIOUS PART, which costs an hour to rediscover:
`evaluatePolicy:localizedReason:reply:` takes an Objective-C BLOCK. pyobjc
refuses to marshal a block it has no signature for --
    TypeError: Argument 4 is a block, but no signature available
-- so loading the framework through NSBundle + pyobjc-core is enough to CALL
`canEvaluatePolicy` (plain bool return) but NOT to call `evaluatePolicy`.
The fix is to declare the block, and the encoding matters:
    reply is  void (^)(BOOL success, NSError *error)
    BOOL encodes as 'B' on arm64 (NOT 'c', which is the older 32-bit ABI).
With that one registration there is no need for
pyobjc-framework-LocalAuthentication at all -- which also avoids bumping the
whole pyobjc stack (that package's current release wants pyobjc-core >= 12.2.2
while kage pins 12.2.1 across five pyobjc packages).

POLICY CHOICE: 1 = deviceOwnerAuthenticationWithBiometrics, no fallback.
Policy 2 silently degrades to a typed password, which defeats a presence check.

LIMITS:
  - IT WORKS OVER SSH, and an earlier version of this docstring said it did not.
    Measured 2026-10-13, reproduced twice: from an ssh-to-localhost process the
    sheet draws on the PHYSICAL screen and the caller gets success=True. The
    caller's own security session really does lack graphic access (0x5020
    HasTTY|IsRemote, vs 0x6030 HasGraphicAccess|HasTTY locally), so the premise
    behind the usual "-1004 notInteractive over SSH" claim holds and the
    conclusion still does not on this OS version. Treat that as undocumented
    behaviour that could change, not as a guarantee.
    THE REAL HAZARD IS THE OPPOSITE OF A LOCKOUT: a remote caller can raise a
    prompt that only someone standing at the Mac can answer, so an unattended
    call BLOCKS. Read CALLER_IS_REMOTE from probe_localauth_capability.py and
    decide deliberately; do not assume the call will fail fast.
  - a daemon is a different case and is NOT covered by the measurement above.
  - a local biometric cannot satisfy a REMOTE service's MFA. WebAuthn is the only
    bridge, and it transmits a signature over the relying party's challenge plus
    a one-bit user-verification flag -- never the biometric.

Run: uv run python -u scripts/probes/probe_localauth_prompt.py
"""
import threading

import objc
from Foundation import NSBundle

NSBundle.bundleWithPath_(
    "/System/Library/Frameworks/LocalAuthentication.framework").load()

# Declare the reply block: void (^)(BOOL, NSError *). 'B' is BOOL on arm64.
objc.registerMetaDataForSelector(
    b"LAContext", b"evaluatePolicy:localizedReason:reply:",
    {"arguments": {4: {"callable": {"retval": {"type": b"v"}, "arguments": {
        0: {"type": b"^v"}, 1: {"type": b"B"}, 2: {"type": b"@"}}}}}},
)

POLICY = 1
# LAError codes worth recognising in the output:
#   -2    userCancel          -> the sheet APPEARED. Counts as a pass.
#   -1    authenticationFailed-> appeared, finger not recognised. Pass.
#   -1004 notInteractive      -> UI forbidden here (SSH / daemon). Fail.
#   -6/-7 biometryNotAvailable / biometryNotEnrolled.


def main() -> int:
    ctx = objc.lookUpClass("LAContext").alloc().init()
    if not ctx.canEvaluatePolicy_error_(POLICY, None):
        print("canEvaluatePolicy=False -- not even attempting a prompt")
        return 1

    done, res = threading.Event(), {}

    def reply(success, error):
        res["success"] = bool(success)
        res["error"] = (error.code(), error.localizedDescription()) if error else None
        done.set()

    ctx.evaluatePolicy_localizedReason_reply_(POLICY, "confirm this kage action", reply)
    if not done.wait(60):
        print("TIMEOUT -- no sheet within 60s. SHEET_DREW: False")
        return 1

    err = res.get("error")
    drew = err is None or err[0] in (-1, -2)
    print(f"success={res['success']}  error={err}")
    print(f"SHEET_DREW: {drew}")
    return 0 if drew else 1


if __name__ == "__main__":
    raise SystemExit(main())

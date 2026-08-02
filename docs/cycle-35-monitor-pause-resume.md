# Cycle 35 — Monitor pause / resume (a real on/off switch)

*Pitch. **v2 — one cold review (GO-WITH-CHANGES), 3 fixes folded in** (label→generator mapping, generator-internal-label test, pause self-verify). PLAN authored by cloud; code + tests written by local Qwen3 via the 7-step gate. Backend only — frontend↔cockpit wiring is explicitly OUT of scope (a later pitch).*

> **SHIPPED 2026-07-16** (commit `2f9cd38`; released as v0.35.0; pushed to `origin/main` 2026-08-02 once the Kaggle freeze lifted). `kage monitor pause` / `resume` + `MONITOR_JOBS` de-dup + `watching:` status line. `monitor.py` control functions + `cli.py` wrappers written by local Qwen3 (code dispatches: 0 errors; test dispatch: 4 errors caught in review + fixed by re-dispatch). One cloud-introduced error too: the cold-review misquoted the plist Label format (`<Label>` vs the real `<key>Label</key><string>`), which failed one test at run and was re-dispatched. **11 new tests in `tests/test_monitor_control.py`; 1025 total green, no regressions.** Live `kage monitor status` now reports `watching: yes / no (paused) / not installed`. Mistake log → `kage-corrections`.
>
> **LIVE-TESTED 2026-07-16** on real launchd: baseline `not loaded` → `resume` → `launchctl print` LOADED / `watching: yes` → `pause` → not loaded / `no (paused)`; plists survive pause; double-pause idempotent. Live test surfaced one wart — `launchctl bootout` prints `Boot-out failed: 5` to stderr on an already-unloaded job (harmless, exit 0). Fixed by adding `capture_output=True` to the two `bootout` calls (local Qwen3 dispatch; `bootstrap` left loud). Re-verified live: noise gone, 1025 tests still green. Monitor left in the `not running` state it was found in.

## Problem

The cockpit mockup shows a Monitor **on/off toggle**, but there is no backend command it can call. Today `kage monitor` exposes only:

```
run · ax-daemon · observe · digest · last · status · install · uninstall
```

The **only** way to stop Monitor once installed is `kage monitor uninstall`, which `launchctl bootout`s the jobs **and deletes the three plist files** (`cli.py:2446-2455`). To turn it back on you must fully re-`install` (regenerate plists, re-`bootstrap`). That is a heavy, destructive round-trip — wrong for "pause watching for a bit."

We want a **non-destructive on/off**: stop/start the already-installed jobs without deleting anything.

## Mechanism (why this is small and honest)

Monitor is three launchd jobs; their plists persist on disk at `~/.config/kage/<label>.plist`. `install` already does exactly the load we need:

```
launchctl bootout   gui/<uid> <plist>   # best-effort unload (check=False)
launchctl bootstrap gui/<uid> <plist>   # load (check=True)
```

So:

- **pause (off)** = `launchctl bootout gui/<uid> <plist>` for all three labels — **plists left on disk.**
- **resume (on)** = `launchctl bootout` (best-effort) then `bootstrap` for all three — same as install's load step, minus regenerating the plist files.

No plist regeneration, no `uv`/repo-root resolution, no delete. `resume` requires the plists to already exist (i.e. `install` was run at least once).

## The shared invariant — the three labels (enumerate, don't retype)

The three job labels are a shared invariant that `install`, `uninstall`, and now `pause`/`resume`/`status` must all agree on. The cold review re-ran `grep -rn 'dev.kage.monitor' src/kage/` and found **8** sites, not the 4 a narrow grep shows. Two classes:

```
# cli.py — the command-side lists
cli.py:2431-2433   install: (generator_fn, label) PAIRS   ← label is paired with a plist generator
cli.py:2440        legacy single dev.kage.monitor.plist cleanup   ← stays OUT (not one of the three)
cli.py:2451        uninstall: bare label list

# monitor.py — the label is ALSO baked inside each plist generator's XML
monitor.py:464     <Label>dev.kage.monitor.ax</Label>       in _generate_ax_plist
monitor.py:415     <Label>dev.kage.monitor.observe</Label>  in _generate_observe_plist
monitor.py:439     <Label>dev.kage.monitor.digest</Label>   in _generate_digest_plist
monitor.py:391     <Label>dev.kage.monitor</Label>          legacy _generate_plist — dead, out of scope
```

Two consequences the cold review surfaced:

**(a) install is (generator, label) PAIRS, not bare labels** — a plain `MONITOR_LABELS` tuple can't drive install (it loses which generator makes which plist). So the single source of truth is a **dict**, and the label tuple derives from it:

```python
# monitor.py
MONITOR_JOBS = {                                    # insertion order = ax, observe, digest (today's order)
    "dev.kage.monitor.ax":      _generate_ax_plist,
    "dev.kage.monitor.observe": _generate_observe_plist,
    "dev.kage.monitor.digest":  _generate_digest_plist,
}
MONITOR_LABELS = tuple(MONITOR_JOBS)                # pause / resume / uninstall / is_installed / status
```

`install` iterates `MONITOR_JOBS.items()` (label→generator preserved — behavior identical to today); `uninstall`/`pause`/`resume`/`is_installed` iterate `MONITOR_LABELS`. `MONITOR_LABELS[0]` stays `dev.kage.monitor.ax` (dict order), which `is_running` relies on.

**(b) the `<Label>` baked inside each generator is a *separate* copy** the dict can't dedup (it's inside f-string XML). It happens to match today, and it's load-bearing: `install` writes the file as `{label}.plist` but `bootstrap` registers the job under the generator's *internal* `<Label>`, and `is_running` queries by label — they must stay equal. **Floor fix (ponytail-acceptable): a test that asserts each generator's output contains `<Label>{its MONITOR_LABELS entry}</Label>`** (test #7 below), so a future rename of an internal label fails loudly instead of silently desyncing `is_running`/`bootstrap` from the filename. (Parametrizing the generators to take `label` as an arg would be the fuller fix; deferred — the assertion is the cheap guard.)

## Design — logic in `monitor.py`, CLI is a thin wrapper

The current install/uninstall do `import subprocess as _sp` *inside* the function and call `_sp.run(...)` directly, which makes them hard to unit-test. The new control logic goes in `monitor.py` as pure functions with an **injected runner** (kage's established injectable-seam pattern), so it is testable without touching the real `launchctl`, and so the future cockpit endpoint can call the function directly rather than shelling out:

```python
# monitor.py  (MONITOR_JOBS / MONITOR_LABELS defined above, near the generators)
import os, subprocess
from pathlib import Path

def _plist_path(label: str, home: Path) -> Path:
    return home / ".config" / "kage" / f"{label}.plist"

def _domain() -> str:
    return f"gui/{os.getuid()}"

def is_installed(home: Path) -> bool:
    """True if every Monitor plist exists on disk (install has been run)."""
    return all(_plist_path(l, home).exists() for l in MONITOR_LABELS)

def is_running(home: Path, runner=subprocess.run) -> bool:
    """True if the ax job is loaded in launchd.
    ponytail: probes MONITOR_LABELS[0] (ax) as representative — install/pause/resume always move all
    three together, so a partially-loaded state (only possible if a bootstrap half-failed) reports the
    ax job's status only. Acceptable ceiling; upgrade = probe all three if partial states ever matter."""
    r = runner(["launchctl", "print", f"{_domain()}/{MONITOR_LABELS[0]}"],
               capture_output=True, check=False)
    return r.returncode == 0

def pause(home: Path, runner=subprocess.run) -> bool:
    """Unload all Monitor jobs from launchd WITHOUT deleting their plists (non-destructive off).
    Returns True if Monitor is confirmed stopped afterwards. Self-verifies because bootout uses
    check=False (needed for idempotency) and could otherwise silently no-op on the one command
    whose whole job is to stop watching."""
    dom = _domain()
    for label in MONITOR_LABELS:
        runner(["launchctl", "bootout", dom, str(_plist_path(label, home))], check=False)
    return not is_running(home, runner)   # fail-loud hook for the CLI

def resume(home: Path, runner=subprocess.run) -> None:
    """Reload all Monitor jobs from their existing plists (on). Requires install to have been run.
    Note: bootstrap check=True raises on failure (self-verifying); the loop is NOT atomic — a failure
    on job #2 leaves #1 loaded (identical to install today, so no regression)."""
    dom = _domain()
    for label in MONITOR_LABELS:
        p = str(_plist_path(label, home))
        runner(["launchctl", "bootout", dom, p], check=False)   # idempotent: clear any half-loaded state
        runner(["launchctl", "bootstrap", dom, p], check=True)
```

CLI wrappers:

```python
@_monitor_app.command("pause")
def monitor_pause() -> None:
    """Stop Monitor watching (unload launchd jobs; plists kept). Resume with: kage monitor resume."""
    from kage import monitor as _mon
    if not _mon.is_installed(Path.home()):
        typer.echo("Monitor is not installed. Run: kage monitor install", err=True)
        raise typer.Exit(1)
    if not _mon.pause(Path.home()):
        typer.echo("Warning: Monitor may still be running — launchctl bootout did not stop it.", err=True)
        raise typer.Exit(1)
    typer.echo("Monitor paused — not watching. Resume: kage monitor resume")

@_monitor_app.command("resume")
def monitor_resume() -> None:
    """Resume Monitor watching (reload the installed launchd jobs)."""
    from kage import monitor as _mon
    if not _mon.is_installed(Path.home()):
        typer.echo("Monitor is not installed. Run: kage monitor install", err=True)
        raise typer.Exit(1)
    _mon.resume(Path.home())
    typer.echo("Monitor resumed — watching.")
```

And `monitor status` gains one line so the state is *visible* (and, later, readable by the cockpit toggle):

```python
# inside monitor_status(), before/after the state.json summary:
from kage import monitor as _mon
if _mon.is_installed(Path.home()):
    typer.echo(f"watching:      {'yes' if _mon.is_running(Path.home()) else 'no (paused)'}")
else:
    typer.echo("watching:      not installed")
```

## Naming decision

`pause` / `resume` over `on` / `off` or `start` / `stop`:
- `on`/`off` reads as an ambiguous sibling of install/uninstall.
- `start`/`stop` collides with the mental model of `run` (a one-shot pass).
- **`pause`/`resume`** unambiguously says "temporary, non-destructive, install still intact." The cockpit toggle maps to these two verbs.

*(If Chirag prefers `on`/`off` for the toggle's sake, it's a one-word change — flag in review.)*

## Edge cases

| Case | Behavior |
|---|---|
| Never installed (`pause`/`resume`) | fail loud: "Monitor is not installed. Run: kage monitor install", exit 1 |
| `pause` when already paused | idempotent — `bootout check=False` is a no-op, prints "paused" |
| `resume` when already running | idempotent — `bootout` then `bootstrap` re-seats it (same as install) |
| `resume` but a plist was hand-deleted | `is_installed` returns False → fail loud (don't half-resume) |
| non-macOS | launchctl absent; out of scope (Monitor is macOS-only). **ponytail:** macOS-only ceiling, same as install/uninstall today — no new platform surface added. |

## Test plan (mock the runner, assert the calls)

`launchctl` is a system daemon, so tests inject a fake runner that records calls (this is subprocess mocking, not the DB-schema case the no-mock rule targets — no schema is involved). New `tests/test_monitor_control.py`:

1. `pause` issues exactly one `bootout` per label (in `MONITOR_LABELS` order), no `bootstrap`, no `unlink`; returns True when the post-check runner reports not-running.
2. **`pause` self-verify:** with a fake runner that reports the ax job STILL loaded after bootout, `pause()` returns False, and CLI `monitor pause` exits 1 with the "may still be running" warning.
3. `resume` issues `bootout` **then** `bootstrap` per label; `bootstrap` uses `check=True`.
4. `pause`/`resume` **never** delete a plist file (assert files still exist after — real tmp plists via `tmp_path`).
5. `is_installed` True only when all three plist files exist; missing one → False.
6. `is_running` maps fake-runner returncode (0 → True, non-0 → False) and probes `MONITOR_LABELS[0]`.
7. CLI `monitor pause`/`resume` exit 1 + install hint when `is_installed` is False (**no runner calls made** — asserts it exits before touching launchctl).
8. **generator↔label sync (invariant-enumeration guard):** for each `label, gen` in `MONITOR_JOBS.items()`, the rendered generator output contains `<Label>{label}</Label>` — so a future internal rename fails loudly instead of desyncing `is_running`/`bootstrap` from the filename.
9. `MONITOR_LABELS == tuple(MONITOR_JOBS)` and `MONITOR_LABELS[0] == "dev.kage.monitor.ax"` (the ordering `is_running` relies on).
10. `monitor status` prints a `watching:` line reflecting `is_running`.

All real filesystem via `tmp_path` (`home=tmp_path`), fake launchctl runner — no live `launchctl`, no network.

## 7-step gate mapping

1. PLAN code → **this doc** (cloud). 2. WRITE code → local Qwen3 (`kage ask`). 3. REVIEW code → cloud (+ this touches launchd/process control, so a subagent cold-review against the repo). 4. PLAN tests → cloud. 5. WRITE tests → local. 6. REVIEW tests → cloud. 7. RUN tests → local (`uv run pytest`).

## Out of scope (deliberately)

- Any cockpit/HTTP wiring — the toggle stays a mockup until Chirag's frontend↔backend pitch. This cycle only makes the *command* real.
- Reboot-persistence semantics of the existing plists (unchanged; pre-existing behavior).
- A single `toggle` command — two explicit verbs are clearer and the toggle can pick based on `is_running`.

## Cold review targets

Architecture (injectable-seam fit), invariant enumeration (re-run the label grep independently), completeness (all label sites route through `MONITOR_LABELS`; `install`/`uninstall` behavior truly unchanged after refactor), correctness (idempotency, fail-loud gating), ponytail (no over-build), security (no new egress; process control only, no shell string interpolation — argv lists throughout).

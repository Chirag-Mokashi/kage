# Screenshots

Every image here was captured from a **real running `kage serve`**, driven by a real local
model (`qwen3:14b` via Ollama). Nothing is a mockup.

**Every piece of data on screen is fabricated.** The instance was a throwaway home created
with `KAGE_HOME`, seeded with 13 invented notes across four invented identities belonging to
a fictional person (`alex.rivera@example.com`). No real memory, calendar, mail, quota or
activity data was read — see [Reproducing](#reproducing) for exactly how that isolation was
enforced.

---

## 01 — The cockpit

![The kage cockpit](01-cockpit.png)

`kage serve` serves this at `GET /` on localhost, token-gated, behind a Host-header allowlist
and a Content-Security-Policy header. Left rail: today, the three background agents (Scout,
Librarian, Monitor) and model limits. Right rail: warm context, the privacy gate, identity
wall integrity, and the human-approval queue. Centre: chat.

Two panels in this build render **placeholder copy rather than live data** — the "While you
were away" banner and the Librarian's staged count. They are hardcoded in `cockpit.html`, not
read from the queue endpoint, which returned empty for this instance. Known defect, not a
property of the demo data.

## 02 — A grounded answer, with its receipt

![A grounded answer and its provenance receipt](02-grounded-answer.png)

Asked as the `school` identity. The answer is drawn from a seeded note, and under it sits the
provenance receipt every turn carries:

```
local · qwen3:14b · 0 arms · 0 masked
Stayed fully local on this machine — the device you're using isn't declared,
so this doesn't confirm nothing left it.
```

That second line is the point. kage knows the request stayed on this machine; it does **not**
know which device the person is sitting at unless that device declares itself, so it refuses
to claim more than it can prove. The whole UI also re-themes per identity — accent, account
label, active project, and a `SEPARATE WALL` badge.

## 03 — The identity wall holding

![The same question blocked under a different identity](03-identity-wall.png)

**The same question as 02**, asked as `personal` instead of `school`. The note exists on disk
and kage will not retrieve it, because it is tagged to another identity. The answer is an
honest "I don't have that" rather than a cross-identity leak.

The wall is enforced before retrieval, not after, so the note never enters the prompt at all.
The same behaviour is visible from the CLI below.

## 04 — Orbit

![The Orbit widget workbench](04-orbit.png)

A second, opt-in cockpit layout (`cockpit_layout: "orbit"`) — a magnetic widget workbench
rather than a chat surface. Widgets latch to each other through a closed-form critically
damped spring and drag as rigid clusters. Shown: the todo widget reading a real morning brief,
provider quota, Franky's job queue, two Claude seats, and live status.

---

## The CLI

Same instance, same seeded data:

```
$ kage status

kage status
  context  personal  [fallback]
  client   local console
  store    ~/.kage   (config v0.1.0)
  memory   13 note(s) across 6 project(s)  (1 local-only)
                3  (no project)
                3  atlas
                2  distributed-systems
                2  orbit-migration
                2  thesis
                1  reading
  index    ~/.kage/indexes/kage.db   (112 KB)
  model    qwen3:14b local · claude-sonnet-4-6 via claude (--cloud)
  disk     631 GB free
  ✓ everything local — nothing has left this Mac

$ kage where

  identity : personal
  project  : (none)
  source   : fallback
  client   : local console

  resolved → personal  (no project)  [fallback]

$ kage identity list
  work  [normal]  a.rivera@example-corp.com
  school  [normal]  rivera.a@example-university.edu
  personal  [normal]  alex.rivera@example.com
  burner  [read-only]  signups@example.net
```

`kage recall "deploy window"` run as `personal` returns three personal notes and **not** the
`work`-tagged note that literally contains the phrase — the wall from screenshot 03, in the
terminal.

---

## Reproducing

```bash
export KAGE_HOME=/tmp/kage-demo          # isolates memory, index, audit, config
kage init
kage remember --yes -i school -p thesis "..."   # seed whatever you like
kage serve                               # then open http://127.0.0.1:<port>/
```

Captured with Playwright (already a dev dependency) at `device_scale_factor=2`,
`color_scheme="dark"`, `reduced_motion="reduce"`, then downscaled to 1.5x.

**Two things `KAGE_HOME` does not isolate**, both worked around when capturing these:

- `observe.py` resolves its log through `Path.home() / ".kage" / "observe"` directly rather
  than through `runtime.config.home`, so Monitor's activity panel reads the real user's
  app-usage log regardless of `KAGE_HOME`. `HOME` was overridden as well.
- `cockpit.html` carries a hardcoded identity table, including account labels, rather than
  reading the identity registry. Those labels were replaced with fictional ones.

Both are recorded as defects rather than fixed here.

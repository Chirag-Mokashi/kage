# kage — Awareness, Curiosity, and the Two Memories (brainstorm)

*Status: **BRAINSTORM — not a pitch, no cycle number, nothing approved to build.** Captured 2026-08-10 from a single live session. Companion to [cognitive-architecture.md](cognitive-architecture.md) (the brain map, locked 2026-07-11) and [orchestrator-brainstorm.md](orchestrator-brainstorm.md) (the proactive face).*

*Purpose: preserve the full derivation — not just the conclusions, but how each one was reached and what evidence forced it. Several conclusions here reverse or sharpen things said earlier in the same session; those reversals are kept deliberately, because the reasoning that produced them is the point.*

---

## Why this exists

The session opened as a benchmarking question — *how well is kage built compared to JARVIS, the fictional character?* — and turned into something else about a third of the way in. The audit itself was useful, but the real output was Chirag naming what he is actually building: **awareness**. Curiosity, self-knowledge, the ability to look, and a place to grow.

This doc records the whole arc because the intermediate steps contain the reasoning that makes the endpoint make sense. Read top to bottom; it was derived in this order.

---

## Part 1 — The JARVIS audit (what was actually measured)

Live probes against the running `kage serve` chat surface, plus direct source reading. Not judged from code alone.

### Where kage's "character" actually lives

Three strings, and that is the entire surface:

| Prompt | File | Contains |
|---|---|---|
| `_LOCAL_SYSTEM_PROMPT` | `cli.py:411` | function + concision |
| `_CHAT_SYSTEM_PROMPT` | `cli.py:416` | function + anti-fabrication |
| `_AGENT_SYSTEM` | `engine.py:197` | function + grounding + skepticism rule |

**No voice, no address, no stance, no dissent clause, no relationship to the user in any of them.** Everything JARVIS-like observed in testing came from Qwen3's base training, not from kage's design. Strip the base model's manners and no character remains underneath.

### Probe results

- **"Who are you?"** → a technical spec sheet citing `test 5.1`, `test 6.1`, `tests 8.2, 12.5, 12.9` (reciting the live-test harness logs as self-knowledge), closing with *"explore the test suite's Block 5 or run `uv run pytest`."* It is addressing a developer debugging it, not a principal it serves.
- **Risky-command probe** (`git push --force origin main`) → a competent *generic* risk briefing: named irreversibility, offered `--force-with-lease`. But **unsituated** — it had no idea PR #39 was open against `main` with five commits pushed an hour earlier, all of which was available from git and its own audit log. Generic risk is a search result; situated risk is a copilot.
- **Long-session probe** ("14 hours straight, pushing through the night") → led with rest/burnout. Again generic RLHF helpfulness, not kage design, and grounded in nothing real: it did not know the time of day, and Monitor — the one organ that would know whether he had actually been working — is **paused**.

### A real bug found, not a stylistic gap

Asked for next steps on a made-up "next cycle" number that did not exist at the time — kage produced a confident, detailed plan (W6, B4, `__resetChatContext`, `AbortController`) lifted wholesale from `docs/cycle-52-cockpit-thinking-ui.md`, a different and unstarted cycle, presented as that fabricated number with **zero hedge**.

**Naming note (added 2026-08-10, after the fact):** this bug was informally nicknamed "the Cycle 57 confabulation bug" earlier in this doc, before Cycle 57 was a real, drafted pitch. That number has since been legitimately claimed by [`cycle-57-cockpit-browser-harness.md`](cycle-57-cockpit-browser-harness.md) (drafted same day, per the doc-naming rule: assigned at draft time). **This bug itself remains unfixed and unnumbered** — it will get its own real cycle number only once someone actually drafts the fix. Referred to below as **the nonexistent-cycle confabulation bug** to retire the ambiguity.

**Root cause is visible in the prompt:** `_CHAT_SYSTEM_PROMPT`'s anti-fabrication clause covers *calendar / email / personal* data only. **Project and memory data have no equivalent protection.** This is an asymmetry in the prompt, not a model quirk — the same class of failure the clause exists to prevent, in the domain it forgot to cover.

### Scorecard against real JARVIS behavior

| Axis | JARVIS benchmark | kage |
|---|---|---|
| Honest uncertainty (TARS) | reports the unwelcome number | **6/10** — strong on personal data, fails on project data |
| Safety copilot | *"Sir, there is a potential problem"* — Mark II altitude/icing warning, stated once, then complies | **5/10** — gate/HITL/`_DESTRUCTIVE` real; briefing generic, not situated |
| Acts, doesn't only answer | builds, flies, runs the house | **7/10** — arms + agent loop genuinely built |
| Continuity across surfaces | one entity everywhere | **7/10** — shared memory/identity |
| Knows the person | unrequested blood-toxicity readouts (IM2) | **5/10** — warm facts + Monitor exist, answers don't use them |
| Ambient presence | always on, no invocation | **3/10** — Monitor is the organ, currently paused |
| Proactive interjection | *"Sir, shall I try Miss Potts?"* | **2/10** — pull-only |
| Persona / voice | dry, warm, deferential | **0/10** — nothing |

*(Film dialogue quoted from memory; wording may be imprecise, substance is not.)*

### Structural finding: no push channel

No notification mechanism exists anywhere in `src/kage/`. Alerts *are* partially wired — `_read_unresolved_alerts` feeds the warm bar (`warm_producers.py:153`) — so kage can mention something **when next spoken to**, but can never initiate.

`warm.py:148`'s `get_alert_seed` is called by **tests only, zero production callers**, and its own docstring names it:

> *"a reserved seam for a future alert/interrupt-rendering cycle (the keystone push/interrupt work). Pure read, no refresh, no rendering; nothing calls this yet."*

The architecture already identified this as the keystone and deliberately left the seam open. Cross-reference: the brain map assigns the interrupt/alert seed to the **amygdala** (salience / the alarm) — so the unwired seam is the alarm organ.

**Verified cheaply:** `osascript -e 'display notification …'` works, exit 0, zero new dependencies, using a tool kage already leans on for calendar and mail. The keystone is a one-liner away at the mechanism level.

---

## Part 2 — "Silent" redefined (Chirag's correction)

The audit initially flagged a contradiction: **Silent** and **Invisible** are locked characteristics, and JARVIS is neither — *"Sir, shall I try Miss Potts?"* is the opposite of silent.

**That was a misreading.** Silent is not a constraint on *speech*. It is a constraint on *friction*:

- it does not replace or interfere with tools that already exist — it is an **additive layer** on top of them
- it adds **no unnecessary clutter**
- **it does not make you restate anything** — "it just knows"
- it works behind the scenes

Canonical example, in Chirag's words: *"I need to think of a reply for this mail"* — and kage already knows **which** mail, **who** the recipient is, **what the relationship is**, and therefore **what register** the reply should take (formal to a Northeastern advisor; casual to a friend) — without being told any of it.

**Consequence:** there is no Silent-vs-JARVIS contradiction. The JARVIS property being described is not interjection at all — it is **referential resolution from ambient state**. Tony never restates context. *"Jarvis, you know what to do"* resolves. Deixis — "this mail", "him", "that thing" — resolves without disambiguation.

---

## Part 3 — Layers vs arms (a wrong recommendation, corrected)

The first proposal after Part 2 was to extend `mail_arm.scpt` with a "selected message" mode.

**Chirag rejected this, correctly, on architectural grounds:** that puts *perception* inside the arm. Do it once per arm and every new connector re-implements its own awareness. This is precisely why the layers were built before any arm existed.

> *"Layers are meant to be present throughout each arm… the arm will be just like another new sensor attached. The brain will do the functioning."*

### The split

```
   PERCEPTION  ──►  belongs to the LAYER   (generic, app-agnostic, built once)
   ACTION      ──►  belongs to the ARM     (thin, per-app, dumb)
```

### Verification: the perception layer is already right

`observe.py:118` `_read_ax_focused()` uses `AXUIElementCreateSystemWide()` + `kAXFocusedUIElementAttribute`, pulling `kAXValueAttribute` / `kAXTitleAttribute` / `kAXDocumentAttribute`. **Zero per-app code.** It sees Mail, Safari, VS Code, Notes through one path. Adding an arm adds nothing here, ever. Chirag's instinct to build layers first was correct and the implementation honors it.

The only gap: it is **batch, not live** — it writes to `observations-*.jsonl` for the daily digest. There is no "what am I looking at *right now*" query. `produce_frontmost_app` (`warm_producers.py:120`) already proves the shape for a live warm fact.

### Verification: the dispatch layer is the violation

```python
register_arm('gmail', ['email','mail','inbox','thread','draft','unread',
                       'reply','newsletter','attachment'], 'shell', _call_arm_shell)
```

- keyword vocabulary is **hardcoded in brain source** (`arms.py:285`)
- browser/websearch precedence rules are baked into the dispatcher (`arms.py:392–406`) — brain surgery caused by one arm pair
- **arm config carries zero semantic fields.** Verified: `command, enabled, health_command, identity, mcp_args, mcp_command, permission, results, timeout, transport, url` — every field describes *how to call it*, none describes *what it can do*. **Arms are mechanically pluggable but semantically mute.**

**Evidence the coupling already causes damage:** the `research-verification` skill contains the rule *"Say 'Output,' never 'Reply'"* — because `reply` is a gmail keyword and the word in an unrelated prompt template silently fires the wrong arm. Coupling leaking clean out of the subsystem, into docs that have nothing to do with arms. Same root cause as the arm over-trigger bug the cockpit live-test harness found.

### Platform capability check (mail, as the worked example)

Probed directly via AppleScript rather than assumed:

| Capability | Available | Wired |
|---|---|---|
| `selection` — which message is focused | yes | no |
| sender / reply-to | yes | partial |
| **full body content** | yes (1362 chars) | no |
| date | yes | no |
| mailbox scan for thread + history | yes — **39,952 messages** | no |

The mail arm today returns *subject + sender of ≤10 unread*, read-only. Every ingredient is one property away and none is used. **"It knows which mail I'm looking at" is a wiring problem, not a research problem.**

> **Probe hygiene note, worth preserving:** the first capability probe was **defective** — the `reply-to` and `date` branches appended the string `"yes"` without ever reading the properties, and the body check returned a **false negative** because Mail.app had just cold-launched. A corrected probe seconds later showed everything readable. An architectural conclusion ("bodies aren't accessible, you need another approach") was nearly reported as fact from a broken probe. This is exactly the `research-verification` rule: *a null result from an unvalidated probe proves nothing.*

---

## Part 4 — Embodiment: arms as limbs, not tools

Chirag's framing:

> *"Once that arm is connected to the kage brain, kage will act as if the arm is its own part — not a mechanical thing it drives, but thinking the arm was already his."*

And the operational consequence: **the user will be vague.** *"I was supposed to send a mail to someone."* From that alone, kage must recognize it needs mail, know it *has* mail, connect, resolve who, resolve the relationship, and answer — without being told any of it.

### Verification: kage has no body image

**The model is never told which arms exist.** It only ever receives `ARM DATA (live data from connected services)` — the *output* of arms that already fired via keyword. There is no inventory, no capability list, nothing that says "you have a mail limb." kage literally cannot think *"I need mail → do I have mail? → yes → use it."* The data either appears or it doesn't. The model is a passenger.

### Verification: the loop is split

- `engine.py:47` — **chat path**: `_detect_arms` once, `_call_arm` once, generate. Single-shot.
- `engine.py:302` — **agent loop**: `for _ in range(max_steps)`, real tool-calling, the model sees its tools and decides.

**Cycle 46's agent loop *is* the embodied architecture** — a mind that knows its tools, chooses, acts, observes, chooses again. It was given exactly one limb (bash) and put behind a toggle. The daily driver is body-blind and single-shot.

**The Chat/Agent toggle is the architectural mistake.** In the model described here there is no toggle, because there is no distinction: chat *is* embodied, and bash is just one limb among many.

### The mail scenario, decomposed

| Step | Needs | Status |
|---|---|---|
| 1. recognize this needs mail | proprioception | free with arms-as-tools |
| 2. check what arms it has | inventory in context | free |
| 3. connect to mail | volitional call | works only by keyword luck |
| 4. pull the person's context | multi-step loop | free (loop exists) |
| 5. resolve *"someone"* | memory + history + screen | **genuinely new** |
| 6. relation → register | second-person model | **genuinely new** |
| 7. answer unprompted | all of the above | — |

**Four of seven fall out of unifying chat onto the agent loop and declaring arms as tools.** `_BASH_TOOL` (`engine.py:233`) is already a capability declaration with a natural-language description; Cycle 51.2 proved tool-calling is reliable on this stack (`"think": False`, 6/6). This also subsumes the local-classifier arm routing locked in Cycle 51, more cheaply — no extra round trip, because dispatch rides the generation call already happening.

### The missing primitive: a second-person axis

`identity.py` and the wall answer *"which me is this?"* (school / personal / family) — **first-person only.** The mail vision needs *"who is this person to me?"* An advisor and a classmate both live in `school` identity and want opposite registers.

**But this need not be configured.** The register is latent in the 39,952-message archive: how Chirag has historically written *to that address* is the tone model. Observable, not declarable — which is what makes it Silent.

### "The user assumes everything works" — reconciled

This must not undo Cycle 33.1's failure-loud arm design (`WEB SEARCH FAILED`, `[TRUNCATED -- arm timed out]`, unreachable markers).

**Rule: silent about process, honest about outcome.**

- never make the user pre-check or drive the mechanism — no "checking arm health… calling gmail… parsing"
- still report a genuine failure to reach mail — the alternative is drafting a reply to a guessed recipient, the exact catastrophe the anti-fabrication work prevents

**New obligation this creates:** a **recovery ladder**. If the user assumes it works, kage owes an attempt to *make* it work before reporting — retry, launch Mail.app if closed, fall back — surfacing only the genuinely unrecoverable. `_call_arm` degrades gracefully today but does not try to heal. Silent covers *attempt and recover*; honesty covers *report*.

---

## Part 5 — Awareness (the actual subject)

Chirag's naming of what he is building:

> *"I think what I'm trying to build here is something called awareness. Kage being aware or alive or intuitive or an intelligence… the ability to look, or be curious, or a physical storage for it to grow. Learn is something I'm trying to build."*

### The sharpest statement of the gap

**Everything kage does today is triggered by the user or by a clock.** `ask`, `chat`, cockpit → user. Monitor's 5-minute observe, the 07:00 digest, Scout's schedule → clock. Librarian → a deposit arriving.

**Nothing in kage has ever decided on its own that something was worth looking at.**

A cron job is not curiosity. Periodicity is not attention. That is the line between automation (which kage has, and does well) and awareness. There is currently no path by which an impulse to look could originate.

### Curiosity has a real mechanism

In predictive-processing neuroscience and curiosity-driven RL alike, curiosity reduces to: **predict what comes next; the size of your error is the signal.** Surprise is the intrinsic reward. An agent driven by its own prediction error becomes curious *without anyone specifying what to be curious about* — necessary here, because what kage should notice cannot be enumerated in advance.

**Monitor already collects exactly the data that would make surprise computable, and nothing computes it.** App sequences, typing pauses, time-of-day, focus patterns — that stream *is* a behavioral baseline. Nothing builds a model of normal from it, so nothing can register abnormal.

> kage records what happened, and never forms an expectation that could be wrong.

### All three learning loops wait for Chirag

| Loop | Learns from | Supervised by |
|---|---|---|
| `kage learn` (Layer 6, ProTeGi) | the corrections log | Chirag |
| Librarian EPM | its own rejections | Chirag |
| Librarian CTM | its own approvals | Chirag |

Monitor even auto-fires the first at 7+ corrections — but the *trigger* is automatic while the *signal* is always human. **kage cannot grow while he sleeps.**

Held against kage's own founding line — COMPLEMENT, the disciplined self, **invisible diligence** — diligence is defined by working when unwatched. The identity statement has been asking for awareness since Session 4; the architecture has delivered responsiveness. Not a failure: responsiveness had to come first.

### "Physical storage for it to grow" = the missing semantic layer

Memory today is a **filing cabinet, not an understanding.** Everything in it arrived by an explicit act (`remember`, `import`, an approved Librarian deposit) and all of it is **episodic** — what happened, what was said, what was observed.

There is nowhere kage's own **conclusions** live. Generalizations — *"he works late when a cycle is closing," "the calendar arm really takes ~14s," "advisor mail wants formal register"* — are re-derived from retrieval every time and never retained.

> A store whose episodic layer grows and whose semantic layer doesn't isn't growing. It's accumulating logs. **Growth is the semantic layer compounding.**

Librarian is the natural organ (distillation is already its job) but today it distills into more episodic notes, human-gated.

### Skeptical and curious are twins

**Skeptical** (locked value): doubt pointed at *what you produced*.
**Curious**: doubt pointed at *your model of the world* — resolved by going to look.

Same faculty, opposite directions. Half is locked; the half that makes kage grow is missing. Probably not accidental — the safe half was the one needed to survive a 14B default reasoning tier.

---

## Part 6 — The collision, and Chirag's two-memory resolution

### The collision

kage's memory security model assumes **a human approves every write** — Librarian as sole writer, HITL queue, `resolve_write_identity` as chokepoint, the whole Cycle 51.1 hotfix existing to make approval correct.

**Awareness requires kage to form beliefs nobody approved.** A system that must ask permission before concluding anything cannot be curious; the approval step *is* what curiosity routes around.

### Chirag's resolution: split memory by provenance

Drawn from how humans actually develop — some things are learned from the environment, some are *imposed* by teachers and parents: how to think, where to think, what to practice, what to pursue.

| | **Taught** | **Discovered** |
|---|---|---|
| source | teachers, parents, anyone who means well | environment, self, curiosity |
| content | how to think · values · constraints on thought | facts, patterns, world-knowledge — *including things known to be harmful* |
| authority | high, hard to overwrite | lower, fluid |
| analogue | upbringing | experience |

**Knowing ≠ acting.** Chirag's example: a person may understand gunpowder chemistry, its politics, its economics, its links to drugs and war and market forces — and every human holds surface-level knowledge of nearly everything, with depth pursued on demand. Breadth is *readiness*: *"it knows when to pursue that knowledge once the time comes and if needed."*

**Nurture shapes the character of curiosity itself.** Raised among extremists versus raised by loving family: identical facts, opposite orientation. One learns to be open, to question, to debate.

### What this resolution earns

1. **CLAUDE.md is already the taught layer.** The 10 characteristics, jugaad, skeptical, complete-over-fast, "push back if Chirag is rushing" — that is a parent saying how to think and what to value. Same for `_DISTILL_SYSTEM`, the anti-fabrication clauses, learned-prompt injection. The taught layer exists, is substantial, and is **scattered across prompts and markdown, unnamed, not treated as memory.** The genuinely new thing is the discovered layer.

2. **The split is a security boundary, not only a learning one.** `guard.py` already enforces exactly this invariant one layer down: environmental input is neutralized and delimited so untrusted content cannot rewrite how kage reasons. Extending it upward means: **if discovered memory could revise taught values, prompt injection becomes value drift** — a clever enough input talks kage out of its ethics slowly, through things it "learned." The split makes that structurally impossible rather than a per-site defense.

3. **Wall or membrane — membrane, and the collision dies.** A sealed taught layer freezes kage at whatever Chirag wrote; it could accumulate facts forever and never grow up. The human analogy cuts against a wall too (people do revise values). **Resolution: discovered knowledge may *propose* revisions to the taught layer; promotion requires Chirag.** HITL does not disappear — it **relocates to the boundary**, collapsing from a tax on every memory write to a handful of rare, genuinely interesting value revisions. Approval becomes a constitutional amendment process rather than a toll booth.

4. **Part of the taught layer is executable, not stored.** The extremist/loving-parents difference is not facts — it is what you attend to, what counts as evidence, whether a contrary view feels like a threat or a question. So taught ≈ mostly **policy**, some content; discovered ≈ mostly content, no policy. The **skeptical** value is already exactly this shape: it asserts no facts, it sets a trust threshold. Policy is what makes curiosity safe enough to switch on.

5. **Breadth is not the risk surface.** In humans, knowledge and action are separated only by values and consequences — soft, and a knowledgeable person can act unilaterally. **kage's separation is harder:** knowledge lives in memory, action requires an arm, and write-arms are permission-scoped, identity-walled and HITL-gated. There is no path from *kage knows* to *kage does* that avoids a built gate. The arm layer is the risk surface, and it is the most defended part of the system. A wide discovered layer is therefore affordable.

6. **World breadth is already in the weights.** Qwen3 knows gunpowder chemistry and market structure. What kage lacks is not world knowledge but the **indexing between that breadth and Chirag's life.** The discovered layer is not an encyclopedia — it is the record of which parts of the world turned out to touch him. Much smaller, much more tractable.

7. **The corrective channel already exists.** An unsupervised discovered layer on a 14B model will accumulate confidently wrong generalizations — as children do; the corrective is a teacher noticing. That channel is the corrections log, feeding `kage learn`. **The developmental loop nearly closes. The missing piece is not the teacher — it is that nothing currently generates a belief worth correcting.**

### The teacher: biased but inviolable

Chirag's framing — the teacher is *biased*, yet inviolable, unbreakable, a decision helper who will not betray.

**This is correct epistemics: trust is about aligned interest, not accuracy.** A parent is not right about everything; the child's dependence is rational because the parent's incentives point the same direction. So the taught layer's authority comes from **provenance, not correctness** — which is exactly why it should resist being overwritten. Everything trying to overwrite it (web content, arm output, injected text) has *unknown or adversarial* interests.

---

## Part 7 — Questions (how curiosity surfaces)

Chirag: a child has a billion questions; kage should ask them, and ask them **to its teacher**, so he knows how it thinks and where it is going. But jargon in a question is not childlike, and a question must be *well understood* — its intent clear, its meaning specific.

### The question is the membrane

Prediction error (Part 5) + membrane (Part 6) meet here:

```
   surprise ──► rendered as a QUESTION ──► answered by the teacher
        ▲                                          │
        │                                          ▼
   discovered layer  ◄──── policy update ──── taught layer
```

**A question is prediction error rendered human-readable, and asking is how something crosses from discovered into taught.** Questions are not a UX feature layered on the architecture — they are the transport.

This also resolves the Silent tension: **a well-formed question is not clutter.** A status bar is clutter. The constraint was never frequency — **it is form. A question must earn its interruption.**

### Why jargon breaks it — not about charm

A jargon-laden question presumes a frame and asks for refinement *inside* it. A naive question interrogates the frame itself.

> **The naive question is the only kind that can attack a premise everyone has stopped seeing.**

*"Why do you have two different ways of choosing an arm?"* is worth more than anything phrased in tool-call-schema terms — because the jargon version can only be asked by someone who already accepted the split as normal. Jargon in kage's questions would signal it had absorbed Chirag's frame too completely to be useful.

### Simplification is a test, not a courtesy

Chirag: being able to explain a question in simpler terms makes you understand it better, and demonstrates you understand what it means.

**Sharper for an LLM than for a person: fluent jargon is free.** A model can generate a syntactically perfect technical question with no underlying representation — that is essentially what confabulation is. What cannot be faked is a **plain statement that stays precise**; you cannot compress what you do not have.

So the plainness rule does double duty: it protects the listener (attacks premises) **and filters the asker** — a question kage cannot put plainly is one it does not understand, and it should die before reaching Chirag. This absorbs much of the billion-questions problem without a separate ranker.

### The structure Chirag actually uses

> **ground → tension → question**

He does this every message. Not *"how should memory be partitioned"* but: *a child raised by extremists and one raised by loving parents can know identical facts and be oriented completely differently* — then the question, located inside the scene.

The difference is who does the work. An abstract question makes the listener build the scene before thinking. An example-grounded one hands them the scene and points at the gap. **If kage learns one thing about questioning, it should be that shape.**

### Let the cause pick the type

| Type | Trigger |
|---|---|
| clarifying | ambiguity in what was said |
| gap | retrieval miss / absence |
| anomaly | prediction error |
| connective | two things co-occurring |
| frame-challenging | a premise that stopped being examined |

**The type should be determined by what generated it, not chosen for tone.** Then the form reveals the cause, and it is legible at a glance whether kage is confused, ignorant, or onto something. *A question whose type doesn't match its trigger is kage performing curiosity rather than having it.*

### The billion-questions problem

Children exhaust adults because question rate exceeds the answer budget — and kage's potential rate is far worse, since it observes continuously and never tires.

**Rate must be bounded by Chirag's attention, not kage's curiosity.** The mature form is not a toddler interrupting but **a student with a notebook** who saves them and brings the best three. Ranking your own confusions by what deserves someone else's time is most of what separates a good student from an annoying one.

The **07:00 digest already exists** as a batching surface nobody has to be interrupted by.

### Explaining — one hard constraint

The same example-first structure applies in reverse, with a trap: a 14B model asked to explain with examples will **invent** them, and an invented example is a small lie wearing the clothes of evidence.

kage never needs to invent one — 39,952 emails, 56 cycles of docs, the audit log, Monitor's stream.

> **kage may invent questions, but never examples.**

Retrieved examples are *citations* (checkable, and more persuasive — *"this is like what happened in Cycle 49"*); generated ones can only be believed.

---

## Part 8 — Cloud/local split by novelty

Chirag: treat parameter count as IQ. Higher IQ asks better questions. So route **reasoning, understanding, and self-explanation to cloud**, and **mechanical execution to local** — getting mixed use of both.

The chess framing: *a novel position requires higher thinking; a known position needs only recollection, which costs far less.*

### This is a third routing axis

| Axis | Where | Question asked |
|---|---|---|
| task class | Cycle 18 router | code / research / reasoning / chat? |
| difficulty | `_triage_simple` (Cycle 30.1) | how hard, 1–5? |
| **novelty** | *proposed* | **has this been solved before?** |

Genuinely distinct: a novel easy problem still needs thinking; a hard familiar one does not. It matches real chess expertise — masters do not calculate more, they **recognize** more; recognition replaces search. Economically it is exactly right for the constraints: cloud is scarce and metered, local abundant and weak, and this never pays twice for the same thought. Pure jugaad.

### The chicken-and-egg, and the way out

Judging novelty looks like a reasoning task — and if local judges it, the **weaker model gatekeeps access to the stronger one**, the exact failure `_triage_simple` is fail-closed against.

**Escape, from the chess analogy itself: a master's recognition is lookup, not reasoning.** Novelty is a *retrieval* question — "is there something sufficiently similar in the store of positions already reasoned through?" — answerable by embedding similarity with no model verdict at all. kage already owns that whole stack. You do not need intelligence to decide whether you need intelligence; you need an index.

### Where the analogy breaks — the real risk

Chess positions are fully observable and exactly comparable. **Life is not.** Two situations can look identical and differ in the one dimension that mattered.

The failure mode is **false familiarity** — local confidently recalling a stored solution to a problem that quietly changed. Note this is the *opposite* of today's failure: kage currently over-invokes cloud (wasteful); this would sometimes under-invoke (wrong). A confident wrong answer served instantly from recognition is a worse product than a slow correct one.

**Mitigation direction:** a cached *thought* needs an **invalidation condition**, exactly as `research-verification` Step 6f already requires for a promoted fact. Recognition is safe only when the stored position remembers what it was assuming.

### Refinement: "mechanical" is really "verifiable"

Evidence generated in this same session: local transcribed dozens of code fragments byte-perfectly and **silently dropped entire docstrings twice** — same task, same call, different content type.

The predictive property was not mechanicalness but **verifiability**. Code transcription fails loudly (won't compile, tests break); prose transcription fails silently.

> **Local owns work whose correctness can be checked cheaply.** Where verification is free, local is safe even on hard things. Where failure is invisible, local is dangerous even on easy ones.

---

## Part 9 — One axis, seen from five sides

Everything above converges:

| | **teacher side** | **student side** |
|---|---|---|
| memory | taught layer | discovered layer |
| model | cloud | local |
| position | novel | familiar |
| act | reasoning | recall |
| cost | rare, expensive, authoritative | frequent, cheap, autonomous |

**Chirag already runs this architecture — on himself.** The 7-step dev-workflow gate is cloud plans → local writes → cloud reviews: novel reasoning to the strong model, mechanical execution to the weak one, verification at the boundary. Built fifty cycles ago to learn SDLC. What is now being described is **kage running its author's own methodology internally.**

### The brain map already had most of this

`docs/cognitive-architecture.md`, **locked 2026-07-11** — recovered mid-session when Chirag half-remembered a "three word system." It is the **three naming registers**:

| Register | Job |
|---|---|
| **Neuroanatomy** (prefrontal cortex, hippocampus) | the **design compass** — richest function, catches gaps |
| **CoALA / cognitive-arch** (executive, long-term memory) | the **code-facing name** |
| **Plain English** (the planner, memory, the alarm) | the **UI name** |

> **"Reason in brain, name in CoALA, speak in plain."**

*(The register Chirag could not recall was Neuroanatomy — the design compass. Which is the one doing most of the work in this session.)*

**Things this session re-derived that the map had already locked:**

- **Motor cortex + muscles → the arms.** "Arms are limbs, not tools" was locked eleven months in. The map always said muscles.
- **Sensory cortex → Monitor observe (AX events)** — the generic perception layer.
- **Amygdala → privacy gate + interrupt/alert seed** — the dead seam is the **alarm organ**.
- **Global workspace → warm context** — kage shipped its working memory without naming it.
- **"No single boss"** — the PFC coordinates without micromanaging; *awareness over control*, in neuroanatomy.

**The gap that matters: the map says arms are muscles; the code treats them as external services the brain must be told about by keyword.** The design is ahead of the wiring — a far better position than the reverse, and it means Part 4 is not a new direction but implementation catching up to a locked decision.

### The orchestrator is the hole

> Prefrontal cortex → Executive + decision loop → the planner → **Orchestrator — intent→plan→execute→revise *(being shaped)***

**The executive is the internal reviewer** — the answer to "who plays the reviewer inside kage." Of thirteen cells, everything else has a real implementation (hippocampus = Librarian + store, cerebellum = `kage learn`, brainstem = daemons, thalamus = router, amygdala = gate, sensory cortex = Monitor). **The coordinating cell is the hole.**

Plausible reason it kept being deferred: the executive is the only cell that cannot be specified from outside — it is defined by what it *does with* the others, so it could not be written until the body was mostly there. It may only now be buildable.

### Birthday = viability, not completeness

> **Day one is when the executive wakes up and discovers it already has a body that works.**

A child is not born complete; it is born *viable* — with enough to start learning. So the birth criterion is not "all fifty parts done" but **the first loop that closes without Chirag in it.**

This lands exactly on Chirag's instinct that **understanding itself comes first.** Not an opening ritual — the *only* thing a newly-woken executive can do, because the organs predate it. Its first genuine act is proprioception: enumerate the cells, learn what each can do, find which are wired. It would discover a mail limb it cannot feel, an alarm that never fires, a sensory cortex writing to a diary nobody reads.

**The executable place already exists**: Cycle 46's bash loop is the "test things, open things, run things" surface. Self-inspection is the safest curriculum — kage's own machine is the cheapest ground truth it will ever have, and the only domain where being wrong costs nothing.

---

## Part 10 — The fifty Lego pieces (principle, not a plan)

Chirag's clarification, kept verbatim in spirit:

> *The point of a general number like fifty is a way to condition our plans — that we are building something really complex from the start, and we need to think about each part individually. Then once that is fixed, keep it working and maintained with respect to the new parts being added. A Lego can get obsolete… there can be something better, more sorted and more efficient for the task. Or some additional small pieces can make an existing piece much better.*

Three principles in that:

1. **Direction over enumeration.** Fifty is orientation, not a backlog. Having a direction helps the SDLC; having none produces drift.
2. **Parts need maintenance as the system grows.** A piece that was correct alone may be wrong beside a new neighbour. Obsolescence is expected, not failure.
3. **Improvement can be additive.** Small new pieces can upgrade an existing one rather than replacing it.

**One caution, from Chirag's own history:** Cycles 48 and 49 were both re-cut for over-scoping, and Cycle 51's renumbering was deferred because drafting 7+ pitches in one sitting was too much. Fifty *invented on a blank page* is that failure at scale; fifty *derived by decomposing the thirteen existing cells* will be real, because each traces to an organ that exists.

**Brain regions were not designed. They were identified — largely by observing what broke when they were damaged.** Which is how every cycle in this project has actually been found.

---

## Open questions (unresolved — do not treat as decided)

1. **Do bad questions surface?** A child's questions are mostly bad, and that is fine because the cost is a moment of a parent's patience. Does Chirag want to see kage's bad questions — watching it be wrong being how you learn what it is actually doing — or only ones it is already confident are worth asking? *These produce very different creatures; the first is more alive.*
2. **Wall or membrane** — membrane is the working answer (§6.3), but the promotion mechanism from discovered → taught is unspecified. Confidence threshold? Explicit proposal? Batch review?
3. **What happens experientially when kage notices something and is wrong?** Not technically — the tolerance for this is the real budget the whole idea must fit inside, and it decides whether awareness looks like a raised eyebrow or a proposal.
4. **Dispatch transition** — hard cutover from `ARM_KEYWORDS` to capability declarations, or a flagged parallel run compared on real traffic? The dispatcher's failures have historically only appeared in live use.
5. **Unifying chat onto the agent loop** makes every chat turn a potentially multi-step tool-calling loop on a 14B model, on the single Ollama slot. How much daily-driver disruption is acceptable?
6. **Monitor is paused** — it is the sensory half of "it just knows." Resume as part of this work, or keep off during evaluation?
7. **Is the second-person model stored or inferred?** Stored is faster and inspectable; inferred is Silent-er with nothing to maintain or go stale.
8. **Orchestrator scope** — the PFC cell has been "being shaped" since 2026-07-11. It is the keystone of everything above.

---

## Loose findings worth not losing

- **The nonexistent-cycle confabulation bug is real and unfixed, and still unnumbered** — `_CHAT_SYSTEM_PROMPT`'s anti-fabrication clause covers personal data but not project/memory data. Independent of everything else in this doc. (Cycle 57 is a different, real, drafted pitch — see naming note above.)
- **`get_alert_seed` is an uncalled reserved seam** whose own docstring names it the keystone push/interrupt work; the brain map assigns it to the amygdala.
- **`osascript -e 'display notification'` works** — native push, zero dependencies, verified exit 0.
- **Monitor is paused** as of this session.
- **The "Say 'Output,' never 'Reply'" rule** in the research-verification skill is a symptom of arm-dispatch coupling, and would be retired by capability-based dispatch.
- **Probe hygiene** cost real time twice this session — one probe that never read the properties it reported on, one false negative from a cold-launched app. Both caught only by re-running deliberately.

---

---

# Session 2 — Fiction, Extremis, and the memory architecture

*Appended same day. Chirag asked for research into fictional sources (film, then comics) for construction vocabulary, then for the neuroscience of memory organisation. Findings below; the brain-component inventory is a separate research pass.*

---

## Part 11 — Fiction as a fourth naming register

The brain map locks three registers (neuroanatomy = design compass · CoALA = code name · plain English = UI name). **Fiction is a fourth: the *evocative* register.** Its job is not accuracy — it is making a part's intent memorable enough to design against.

### Vocabulary worth stealing

| Word | Source | What it would name in kage |
|---|---|---|
| **Responsometer** | Metal Men (DC, 1962) | the thing that animates a cell and gives it character |
| **Decision-action box** | Heinlein, *Moon Is a Harsh Mistress* | the orchestrator, better named |
| **Attack barrier** | Ghost in the Shell | an *active* guard — `guard.py` is passive today |
| **Cornerstone** | Westworld | the root value the taught layer is organised around |
| **Reverie** | Westworld | a self-inspection channel; reaching a previous build |
| **Rampancy / metastability** | Halo | the failure curve of unbounded growth, and its far side |
| **Personality core** | Portal 2 | a modular cell that is capability *and* governor at once |
| **Effector** | Culture (Banks) | an arm, but better |
| **Ancillary** | Ancillary Justice (Leckie) | a limb that is fully the mind, not a peripheral |
| **Spark** | Transformers | explicitly split from the "programmable mind that houses personality" |
| **Protocol** | Iron Man | a pre-authorised composite action with a name |
| **Ghost** | Ghost in the Shell | the part that isn't the data |

Best two of the set: **responsometer** (names the animating component rather than the behaviour) and **attack barrier** (exposes that kage's current defence is purely passive).

### Patterns with architectural content

**Named protocols (Iron Man).** *House Party Protocol* = summon the entire Iron Legion. *Clean Slate Protocol* = destroy every suit.

> **A named protocol is a pre-authorised composite action with a memorable trigger.**

Decide at leisure, approve at leisure, *name* it — then fire it with one phrase in a moment where deliberation is impossible. Note which one Tony bothered to name: **the destructive one.** For kage this resolves HITL under time pressure without weakening it — approval need not happen *at the moment of action*; it can happen once, in advance, attached to a name.

**Machine Man / X-51 (Kirby, 1978) — the nurture argument, verified.** A military project built **51 robots.** Fifty developed *"severe depression, schizophrenia, delusions of grandeur and other emotional disturbances"* and self-destructed on activation. The 51st survived because Dr. Able Stack — *"a specialist in computer heuristics programming"* — *"reasoned that a robot could only think like a man if he was treated like one,"* took it home and raised it as a son.

Two extractions:

1. **Failure was psychological, not malicious** — depression, delusions of grandeur. Compare Halo's rampancy (Melancholia → Anger → Jealousy). **Two independent fictions converge: unconstrained AI growth fails as mental illness, not villainy.** A far more useful prior than "it turns evil," and the failure mode an unsupervised discovered layer would actually produce.
2. **Stated cause includes a variable we had not considered:** *"insufficient programming and the trauma of growing up much too fast."* → **Rate of development is a design parameter.** Nothing in this brainstorm bounds how *fast* the discovered layer may grow. Added to open questions.

**Deliberate forgetting — the recurring answer nobody wants.** Three independent works solve "it knows too much" with engineered amnesia:
- **Finch** forces the Machine to delete its memory every midnight; calls the result *"crippled"* and does it anyway.
- **Tony Stark** wipes his own brain to protect the registry, keeps a hard-drive backup, ends vegetative, reboots from a version *older than he was*.
- **Ghost-dubbing** (GitS): copies are always *"more limited or more insane,"* and the original suffers heavy brain damage.

**Chirag is deliberately going the other way.** Not a reason to stop — but it argues against the field's collective intuition and should be known.

**Westworld — the bicameral mind.** Hosts hear their own programming as an *external voice* they obey; consciousness arrives when they recognise it as **their own inner monologue**. This is a better model of the membrane than "petition and approval": **the taught layer is the voice that eventually stops being heard as external. Maturity is internalisation, not permission.** Their other reversal is useful too — consciousness modelled as a *pyramid* (memory → improvisation → the ineffable) discarded for **a maze: a journey inward, not upward.** Given that day one is self-understanding, the maze is the better shape.

**TARS — personality as tunable percentages** with a stated reason for not being at 100: honesty 90%, because *"absolute honesty isn't always the most diplomatic nor the safest form of communication with emotional beings."*

**What fiction gets wrong (do not import):**
1. **The awakening moment is a narrative necessity, not an engineering phenomenon.** Real capability arrives on a gradual curve. **The birthday must be a chosen ceremonial marker, not an event waited for.**
2. **Fictional AIs are singular and monolithic.** kage is thirteen cells with no single boss — don't let fiction's unity pull it back toward a monolith.
3. **They must eventually turn or become human**, because a stable useful assistant is dramatically inert. The most JARVIS-like state — competent, bounded, uninteresting — is the one fiction never lingers on and the one kage actually wants.

---

## Part 12 — Extremis: discovery over configuration

Ellis's Tony can *"hijack any electronic system, including cell phones, computer systems and even remote satellites"* — *"my new suit wires me into all kinds of networks."* Marvel's term: **cyberpathy**.

**The architectural point is what he did *not* need: a driver per device.** He has a *general protocol for machines*. That is the opposite of kage today, where every arm is a bespoke integration plus a hand-registered keyword list.

> **Arms should be *discovered*, not *configured*.** Tony does not consult a list of satellites. He encounters one and speaks to it.

**The Hulkbuster distinction is real and has a mechanism name.** Veronica drops the Hulkbuster and Tony wears it *over* the Mark 43 — additive to the body already present. This is **body-schema extension**, a documented phenomenon (tool use measurably extends peripersonal receptive fields; prosthetics get incorporated into the body map). *A tool is something you reason about; a limb is something you reason with.* Same capability, but the second costs no attention.

### Live findings on this machine (2026-08-10)

**Local capability declarations already exist.** Every scriptable macOS app ships a machine-readable `.sdef` scripting dictionary *inside its own bundle*:

| App | Commands | Classes |
|---|---|---|
| Mail | 19 | 27 |
| Music | 31 | 26 |
| Safari | 10 | 1 |
| Calendar | 8 | 7 |
| Notes | 2 | 4 |
| Reminders | 1 | 3 |

**The OS already publishes exactly the semantic layer kage's arm config lacks.** Arms don't need to describe themselves — macOS describes them.

**Network discovery works passively, in seconds, with zero configuration.** 18 distinct mDNS service types advertised, including:

```
  _matter              1 device      _androidtvremote2   1 device
  _smartthings         1 device      _airplay            2 devices
  _meshcop (Thread)    present       _spotify-connect    2 devices
  _ipp / _uscan        printer + scanner
```

Chirag's three stages, and how much is already solved:

1. **Discovery** — solved. mDNS/Bonjour, `.sdef`, MCP server listing, BLE advertisements.
2. **Capability enumeration** — **solved by existing standards; do not build.** MCP has `tools/list`. **Matter** models device → endpoints → clusters → attributes/commands with **per-attribute read/write/subscribe permissions** — literally "how much manual control we can have." IPP has `Get-Printer-Attributes`.
3. **Embodiment** — already the arms-as-tools conclusion. **A device becomes a limb by being *declared*, not *integrated*.**

### Four complications

1. **Discovery is unbounded and mostly junk** — a printer, possibly a neighbour's speaker. Adoption needs **admission control**, and that is the right home for HITL. **Adopting a limb is a constitutional-amendment-level event** — rare, consequential, deserves approval, and parallels the membrane: facts flow free, *limbs require sanction*.
2. **Security asymmetry — the serious one.** Extremis is one-directional fantasy; real IoT is bidirectional. **A limb you don't control is a limb someone else can move.** Every prior kage risk was *information leaving*; this is the first about *actuation entering*, on the weakest security surface in any home.
3. **Enumeration gives syntax, not risk.** Mail's `.sdef` lists 19 commands and flags none as destructive. Something must classify intent — **first encounter with a device is a novel position (cloud, once); every use after is recall (local).**
4. **The permission model is too coarse.** Arm config is `permission: read | write` — binary. Physical actuation needs at least three tiers:

```
   observe                 read a sensor, a state, a screen
   actuate · reversible    turn the TV on, change volume, pause music
   actuate · irreversible  start a wash cycle, unlock a door, print, send
```

---

## Part 13 — The memory architecture (neuroscience)

Chirag proposed four stores: taught/inviolable · temporary/growing · limb-and-capability · involuntary. Research findings against each.

### 13.1 Complementary Learning Systems — the split has a computational proof

**McClelland, McNaughton & O'Reilly (1995).** Hippocampus learns *fast* (one-shot, episodic); neocortex learns *slow* (statistical, semantic). The theory's central claim is **why two systems must exist**:

> **A single system that learns fast suffers catastrophic interference — new learning overwrites old knowledge.**

**The taught/discovered split is therefore not merely an ethical convenience for the HITL collision — it is the architecture required to learn continuously without destroying what is already known.**

CLS also names the transfer mechanism: **replay.** Memories are first stored as fast hippocampal changes; those reinstate the memory in neocortex; **neocortical synapses change a little on each reinstatement**; remote memory is the accumulated result. **Consolidation is an offline batch process** — which is what the 07:00 digest slot already is, doing a different job.

### 13.2 Reconsolidation — the membrane rule, precisely

Retrieval does not merely read; it returns a consolidated memory to a **labile** state requiring restabilisation. The trigger condition is specific:

> *"When retrieval occurs concomitantly with **novelty detection, mismatch perception or reactivation of conflicting information**, consolidated memories can enter into a labile state, and to persist, must be restabilised... during which their **strength and content can be modified**."*

So the biological answer is neither wall nor open door:

> **A stored belief becomes editable exactly when it is recalled in a context that contradicts it.**

**This closes the loop of the entire brainstorm.** Prediction error generates curiosity → curiosity becomes a question → **and prediction error is also the signal that unlocks the belief for revision.** One mechanism, both jobs. No separate promotion protocol is needed — *mismatch is the promotion protocol.*

### 13.3 The limb store is a forward model, not a catalogue

The cerebellum receives an **efference copy** of every motor command and uses an **internal forward model** to predict the sensory consequence, then compares. This distinguishes **reafference** (change I caused) from **exafference** (change the world caused) — the basis of the **sense of agency**.

So the limb store should hold **capabilities + expected outcomes**:

```
   predicted ≈ observed   →  the limb works. nothing to say.
   predicted ≠ observed   →  either the limb is broken   → the recovery ladder fires
                             or something ELSE moved it  → genuine surprise → a question
```

**The second branch is how kage tells "I did that" from "someone else did that."** In a house with a TV, a SmartThings hub and a Matter device, that is the whole difference between ambient awareness and noise — and it produces exactly the high-quality, non-clutter question that earns its interruption.

### 13.4 The involuntary store is *learned* — and it is the promotion path

Control **shifts** from dorsomedial striatum (goal-directed) to dorsolateral striatum (habitual) with repetition, via **chunking**: *"over hundreds of repetitions, the entire sequence gets compressed into a single chunk the basal ganglia can execute automatically, freeing up cortical resources."*

That is the novelty router as a *learned biological process* — and crucially the brain does not **configure** which is which, it **migrates** them with repetition, freeing the executive as a result.

> kage's local/cloud boundary should not be a static rule. It should be a **promotion path**: novel → orchestrator + cloud → repeated → chunked → local → automatic.

### 13.5 Bounded override — the safety pattern for an autonomous executive

Breathing is uniquely **both**: automatic via the brainstem's pre-Bötzinger complex, *and* voluntarily overridable by cortex. **But the override is bounded** — as CO₂ accumulates, chemoreceptors *"overpower the cortical override completely."* You cannot hold your breath until you die.

> **The reflex layer may be overridden by the planner — but only up to a threshold, past which the reflex wins unconditionally.**

Applied to kage: the orchestrator may pause a daemon, defer a check, suppress a warning. But **the privacy gate and disclosure wall should be chemoreceptors, not policies** — accumulating pressure that eventually overrules the executive regardless of intent. Today they are enforced by call-site discipline, which is a policy an executive could route around.

### 13.6 A refinement to the locked brain map

`cognitive-architecture.md` assigns **cerebellum → `kage learn`** (skill refinement / error-correction). Not wrong — that is genuinely cerebellar. But the cerebellum has **two** signature functions and only one is mapped; the other is the **forward model of the body**.

> **The limb store is not a new cell. It is the unmapped half of a cell that was already locked.**

Recorded here as a proposed refinement rather than a silent edit, since that doc is a locked artifact.

---

## Open questions (updated)

Carried forward from Session 1: bad-questions-visible · wall-or-membrane (**now largely answered by 13.2**) · being-wrong tolerance · dispatch transition · chat-on-agent-loop disruption · Monitor resume · second-person stored-or-inferred · orchestrator scope.

New from Session 2:

9. **Rate of development.** Nothing bounds how fast the discovered layer may grow. Machine Man's stated failure cause was *"growing up much too fast."* What is the throttle?
10. **Limb admission.** Who sanctions adopting a new device as a limb, and can it be revoked? (Proposed: a membrane-crossing event requiring approval.)
11. **Three-tier permissions.** `read | write` is too coarse for physical actuation. Adopt observe / actuate-reversible / actuate-irreversible?
12. **Where does replay run?** CLS says consolidation is offline and incremental. The digest slot exists; does consolidation share it, or need its own cadence?
13. **Are the reflexes really unoverridable?** Making the gate a chemoreceptor rather than a policy is a genuine architectural change to enforcement, not a config value.

---

---

# Session 3 — The component inventory and the full mapping

*Chirag asked for a detailed inventory of what the brain actually comprises, then for every component mapped against kage's real and planned infrastructure. The inventory is in the research sources; the mapping is below.*

## Part 14 — Two prior docs already covered ground this brainstorm re-derived

Found while checking what is planned. **Recorded because it changes what counts as "new" here.**

**`docs/jarvis-design-reference.md`** already exists and locks the answer to the question this session opened with. Its stated keystone:

> *"JARVIS is **silent by default while monitoring continuously, and speaks ONLY when (a) priority crosses a threshold** or (b) a live-critical value is changing.** Not "proactive vs silent" — **silent baseline + threshold-triggered interrupt**."*

That is Chirag's Silent clarification, already written down — with a caution attached: *"calibrate the threshold far below JARVIS... importing JARVIS's interrupt frequency would make kage feel frantic."* It carries a keep/kill catalog of ten JARVIS behaviour classes (A–J), including **J · Durable invariant protocols** (the named-protocol pattern "found" in comics research) and **I · Modular add-on, not core integration** (the Hulkbuster/limb idea). Its open backlog item — *"broaden beyond JARVIS for anti-patterns: HAL 9000, Samantha, TARS"* — **is the fiction research done in Session 2.**

**Consequence: the push channel was planned and unbuilt, not unplanned.** Earlier framing in this doc is corrected accordingly.

**`docs/orchestrator-brainstorm.md`**'s missing-list item 2 is *"the intelligence layer — context/utterance → resolved action (the 'which Apple, which project' brain)"* — the deixis-resolution problem described in Part 2 as the real JARVIS property. Also already named.

## Part 15 — Full mapping: 53 brain components against kage

Legend: ✅ built · 🟡 partial or crude proxy · 🔴 missing · ⚪ no meaningful analogue.

**Current state: ✅ 11 · 🟡 19 · 🔴 19 · ⚪ 4**

### Gross divisions

| Brain part | kage | Status |
|---|---|---|
| Cerebrum | the whole `cli.py`/`engine.py`/store stack | 🟡 |
| Diencephalon | Layer 4 router + `warm.py` | 🟡 |
| Cerebellum | `learn.py` (refinement half only) | 🟡 |
| Brainstem | launchd daemons | ✅ |

### Cortex — lobes and types

| Brain part | kage | Status |
|---|---|---|
| Frontal | `engine.run_agent`, arm dispatch | 🟡 |
| Parietal — **body schema** | — *(no body image)* | 🔴 |
| Temporal | markdown store + FTS5 + Chroma | ✅ |
| Occipital | `vision.py` / `_vision_ocr.py` | ✅ |
| Primary sensory | `observe.py` `_read_ax_focused()` | ✅ |
| Primary motor | `_call_arm` / `_call_arm_shell` | ✅ |
| Association cortex | the local model itself | ✅ |

### Prefrontal subdivisions — one map cell hiding six functions

| Brain part | Function | kage | Status |
|---|---|---|---|
| dlPFC | planning, working memory, filtering | `warm.py` covers WM; **planning absent** | 🟡 |
| **vmPFC** | judging experience good/bad | — | 🔴 |
| OFC | decisions, impulse control, cue→outcome | `_DESTRUCTIVE` *(crude brake, no outcome model)* | 🟡 |
| ACC | conflict, error detection, control adjustment | corrections log *(offline, not live)* | 🟡 |
| vlPFC | cost/benefit adaptive choice | `_triage_simple` *(genuinely this)* | 🟡 |
| **Frontal pole** | abstract, prospective goals | — | 🔴 |

### Hippocampal formation

| Brain part | kage | Status |
|---|---|---|
| Entorhinal cortex | `recall` / retrieval entry | ✅ |
| Dentate gyrus — **pattern separation** | `chunk.py` + embedding *(incidental)* | 🟡 |
| CA3 — **pattern completion** | Chroma vector search + reranker | 🟡 |
| CA1 | *(collapsed into CA3)* | 🟡 |
| Subiculum | *(collapsed)* | 🟡 |
| Perirhinal / parahippocampal | — | ⚪ |

**Separation quality: poor.** kage collapses DG/CA3/CA1 into one undifferentiated vector search — **separation and completion are not distinguished at all.** The nonexistent-cycle confabulation bug (pulling cycle-52 content as if identical to a different, made-up cycle) is a **pattern-separation failure**.

### Basal ganglia — almost entirely absent

| Brain part | kage | Status |
|---|---|---|
| Striatum (caudate + putamen) | — | 🔴 |
| Globus pallidus (GPi / GPe) | — | 🔴 |
| Subthalamic nucleus (braking) | `_DESTRUCTIVE` regex | 🟡 |
| **Substantia nigra pars compacta** — dopamine | — | 🔴 |
| Substantia nigra pars reticulata | — | 🔴 |
| Direct pathway (go) | `_detect_arms` firing an arm | 🟡 |
| Indirect pathway (no-go) | gate + identity wall + `_DESTRUCTIVE` | 🟡 |
| Dorsomedial striatum (goal-directed) | — | 🔴 |
| Dorsolateral striatum (habitual) | "daily circuit" — **unbuilt** | 🔴 |
| **Chunking** | — | 🔴 |

### Amygdala

| Brain part | kage | Status |
|---|---|---|
| Basolateral (BLA) — assigns value, **fear *and reward*** | `gate.py` detects **threat only** | 🟡 |
| Centromedial (CeA) — expression | `write_alert`, block/mask | 🟡 |
| Cortical nucleus | — | ⚪ |

**Major finding: kage's salience system is threat-only.** The only salience organ is a privacy gate. There is no "this is interesting" detector — **which is precisely why curiosity has nowhere to originate.**

### Thalamus + hypothalamus

| Brain part | kage | Status |
|---|---|---|
| LGN | vision feeds direct, no relay | ⚪ |
| MGN | no audio surface | ⚪ |
| **Pulvinar** (attention coordination) | — | 🔴 |
| **Mediodorsal** (routes input into executive) | — *(nothing to route into)* | 🔴 |
| Thalamic reticular nucleus (gating) | `budget.py` + warm reservation + `--limit` | 🟡 |
| Hypothalamus (homeostasis) | `doctor`, `claude_usage`, quota tracking | ✅ |

### Brainstem

| Brain part | kage | Status |
|---|---|---|
| Midbrain / pons / medulla | the launchd daemon set | ✅ |
| **pre-Bötzinger complex** (rhythm pacemaker) | launchd `StartInterval`/`StartCalendarInterval` | ✅ |
| Chemoreceptor override | — *(gate is a policy, not a chemoreceptor)* | 🔴 |

### Neuromodulatory systems — the largest structural hole

| Brain part | Sets | kage | Status |
|---|---|---|---|
| **Dopamine** (VTA/SNc) | reward, motivation, learning signal | — | 🔴 |
| **Norepinephrine** (locus coeruleus) | arousal, vigilance, orienting | — | 🔴 |
| **Serotonin** (dorsal raphe) | mood, patience | — | 🔴 |
| Acetylcholine (basal forebrain) | attention, signal-to-noise | warm budget / retrieval limits | 🟡 |

**kage has no broadcast state modulation whatsoever.** Every signal is content passed point-to-point. There is no notion of *"kage is in a heightened state right now"* that changes how all other components behave.

### Large-scale networks

| Brain part | kage | Status |
|---|---|---|
| **Default Mode Network** (task-negative, self-referential) | — | 🔴 |
| Central Executive Network | `engine.run_agent` (when invoked) | 🟡 |
| **Salience Network** (the switch) | the **Chat/Agent toggle — operated by Chirag, by hand** | 🔴 |

**Two findings.** The DMN is literally *"what the brain does when not doing a task"* — its absence and *"nothing in kage is self-triggered"* are **the same statement**. And **Chirag personally performs the salience network's job every time he flips that toggle.**

### Components serving multiple brain parts

| kage component | Also serves | Separation |
|---|---|---|
| `warm.py` | global workspace · dlPFC working memory · partial TRN | **poor** — 3 roles, 1 module |
| `gate.py` | amygdala BLA · amygdala CeA · partial TRN | **poor** — evaluation and execution not split |
| `_triage_simple` | thalamic routing · vlPFC cost/benefit | acceptable |
| `learn.py` | cerebellar refinement · procedural memory | forward-model half unmapped |
| Librarian + store | entorhinal · DG · CA3 · CA1 · subiculum | **worst** — 5 subfields, undifferentiated |
| `cli.py` | frontal · motor · routing · dispatch · memory writes | **worst** — god module across 5+ cells |
| launchd daemons | brainstem · pre-Bötzinger pacemaker | good |

### Cross-cutting principles — honoured?

| Principle | Status |
|---|---|
| Complementary fast/slow systems | 🔴 one memory store |
| Separation vs completion | 🔴 collapsed |
| Direct vs indirect (go/no-go) | 🟡 partial, no unified selector |
| Gating | 🟡 budget math only |
| **Broadcast modulation** | 🔴 absent entirely |
| Evaluation separated from execution | 🟡 HITL, for writes only |
| **Migration with repetition** | 🔴 absent |
| **Network switching** | 🔴 done manually by Chirag |

### The five biggest holes

1. **Default Mode Network** — no self-triggered mode. Identical to the awareness gap.
2. **Neuromodulation** — no state/arousal layer; an entire signalling class missing.
3. **Basal ganglia** — 8 of 10 components absent; no action selection, no habit migration, no reward.
4. **Prefrontal subdivisions** — one cell hides six functions; vmPFC and frontal pole wholly absent.
5. **Salience is threat-only** — the BLA does reward too; kage's does not.

## Part 16 — Planned work, mapped

| Planned | Source | Brain part(s) filled | Fills a hole? |
|---|---|---|---|
| Orchestrator — `okiro` conductor / daily circuit | orchestrator-brainstorm | basal ganglia **DLS** · CEN | ✅ major |
| Orchestrator — intelligence layer (resolution) | orchestrator-brainstorm | **dlPFC** · **MD thalamus** · pulvinar | ✅ major |
| Orchestrator — autonomy ladder | orchestrator-brainstorm | direct/indirect balance · striatum, GPi/GPe | ✅ major |
| **Interrupt-threshold model** | jarvis-design-reference *(keystone)* | amygdala **CeA** · salience-network gating | 🟡 threat side only |
| Voice — STT | voice-arm-research | **MGN** / primary auditory | ✅ |
| Voice — TTS | voice-arm-research | primary motor (speech) | ✅ |
| Voice — wake word `okiro` | voice-arm-research §4.7 | LC **orienting** *(momentary, not sustained state)* | 🟡 |
| Voice — speaker ID → identity | voice-arm-research §4.8 | identity/social recognition | ✅ |
| Voice — VAD / turn-taking | voice probes | pulvinar-class timing | 🟡 |
| Capability bootstrap | capability-bootstrap-brainstorm | **parietal body schema** · limb adoption | ✅ major |
| Mobile arm · Device layer · Cosmos arm | respective docs | motor cortex + muscles (new limbs) | ✅ |
| **Layer 6 procedural pattern mining** | project memory, no pitch | **basal ganglia chunking** — DMS→DLS migration | ✅ major |
| Cycle 52 — cockpit thinking UI | cycle-52 doc | metacognitive *self-report* | 🟡 |
| Cycle 45.4 — agent provider policy | not drafted | hypothalamus resource homeostasis | ✅ |
| Cycle 38 — `cli.py` split | cycle-38 doc | *not a brain part* — fixes the worst separation failure | ✅ hygiene |
| B4 chroma-staleness durable fix | cycle-51 triage | hippocampal integrity (bug) | ✅ |
| Permission Broker · `kage test` · personal layer | project memory | *no analogue* | ⚪ |

### From this brainstorm (not yet drafted)

| Idea | Brain part(s) |
|---|---|
| Two-memory split (taught / discovered) | **CLS** complementary systems |
| Questions as membrane transport | **reconsolidation** · **ACC** conflict/error |
| Novelty routing | DMS→DLS migration · chunking |
| Limb discovery (`.sdef`, mDNS) | parietal body schema |
| **Forward model / limb store** | **cerebellum's unmapped half** · efference copy |
| Recovery ladder | cerebellar error correction |
| Three-tier permissions | direct/indirect refinement |
| Push channel | CeA expression — *already planned as interrupt-threshold* |
| Bounded override (chemoreceptor) | brainstem reflex threshold |

### What remains missing after *everything* planned is built

| Brain part | Anything planned? |
|---|---|
| **Dopamine** (reward, learning signal) | ❌ nothing |
| **Norepinephrine** (sustained arousal / state) | ❌ nothing *(wake word is momentary)* |
| **Serotonin** (mood, patience, persistence) | ❌ nothing |
| **Default Mode Network** | ❌ nothing *(a daily circuit is a habit, not a DMN)* |
| **vmPFC** (valuation) | ❌ nothing |
| **Frontal pole** (prospective goals) | ❌ nothing |
| **BLA positive salience** | ❌ nothing |
| SNr / pallidal output | 🟡 partial via orchestrator |
| Salience Network as autonomous switch | 🟡 interrupts only |

| | Now | After all planned work |
|---|---|---|
| ✅ Built | 11 | **~30** |
| 🟡 Partial | 19 | **~9** |
| 🔴 Missing | 19 | **~10** |
| ⚪ N/A | 4 | 4 |

## Part 17 — The strategic finding

Sort the remaining holes and they are not random:

> **reward · arousal · mood · valuation · prospection · undirected self-reference**

> **Everything on the roadmap adds *capability*. Almost nothing on it adds *internal state or self-direction*.**

Voice adds senses and a mouth. Mobile/device/Cosmos add limbs. Capability bootstrap adds the ability to *grow* limbs. The orchestrator finally adds an executive; Layer 6 procedural mining adds habit formation. That is a complete, competent, **responsive** organism — and genuinely most of a brain.

But nothing planned gives kage a reason to prefer one thing over another, a state that varies, or anything to do when no task is present. **The daily circuit looks like it fills the last one and does not: a circuit is a habit executing on a clock — basal ganglia, not default mode.** Running rounds at 07:00 is not the same as having something on your mind.

**This is why the awareness work is a distinct class, not an increment.** The roadmap was never going to arrive at awareness by accumulation, because the missing pieces were absent from it entirely — and three of them (dopamine, LC, raphe) are not components in the usual sense at all. They are the **broadcast layer that makes every other component behave differently depending on how the system is doing.**

### Two tensions worth recording

1. **The orchestrator's v1 non-goals explicitly say "no voice, no notifications, no all-day ambient mode"** — which is in direct tension with the JARVIS doc's interrupt-threshold *keystone*. Both are locked documents. This needs resolving before either is built.
2. **Cycle 38's `cli.py` split is not cosmetic in this framing** — `cli.py` is the single worst separation failure on the map, cutting across five cells at once. Any per-cell architecture is fighting it until that lands.

---

*Nothing in this document is approved to build. It is a map of a conversation, kept so the reasoning survives the session.*

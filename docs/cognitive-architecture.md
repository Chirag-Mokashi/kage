# kage — Cognitive Architecture (the Brain Map)

*Status: **naming policy + component mapping LOCKED 2026-07-11** (all cells + the cerebellum→learning cell). Direction doc, not a cycle pitch.*
*Companion: [orchestrator-brainstorm.md](orchestrator-brainstorm.md) (the proactive face) · front-door chat-UI brainstorm (the reactive face).*

---

## Why this exists

We kept thrashing on what to call kage's parts (switchboard? triage? chief of staff?) because we had no reference model. So we borrowed the one with a few hundred million years of R&D — the brain — and researched how the field maps AI agents onto it. The mapping is **not** a cute analogy: it's an active 2025–26 research line (CoALA, BMAS, BMAM, ActiveMem, HiBerNAC, GWT "Theater of Mind"), and the papers converge on almost exactly the mapping below. Two of their findings matter most: **memory is the load-bearing organ** (ablating the hippocampus module was the single biggest accuracy hit in BMAM, −24.6%) — which is literally kage's core thesis; and the **executive (PFC) / memory (hippocampus) split** is the standard shape — which is exactly kage's orchestrator + Librarian.

## Naming policy — three registers, assigned deliberately

We do **not** pick one vocabulary. Each register has a job:

| Register | Role | Where it's used |
|---|---|---|
| **Neuroanatomy** (prefrontal cortex, hippocampus…) | The **design compass** — richest function, catches gaps | brainstorming, this doc, design reasoning |
| **Cognitive-arch / CoALA** (executive, long-term memory, attention router…) | The **canonical code-facing name** — field-standard, instantly legible to engineers (kage's primary work-audience) | module names, ADRs, code |
| **Plain English** (the planner, memory, the router, the alarm…) | The **UI name** — clearest for a human | status output, chat UI, user docs |

Rule of thumb: **reason in brain, name in CoALA, speak in plain.**

## The map (LOCKED)

| Brain (compass) | CoALA (code) | Plain (UI) | kage component |
|---|---|---|---|
| Prefrontal cortex | Executive + decision loop | the planner | **Orchestrator** — intent→plan→execute→revise *(being shaped; see orchestrator-brainstorm.md)* |
| Thalamus + attention router | Attention router / gating | the router | **Layer 4 router + local-model triage** (`_triage_simple`, `_local_eligible`, `_candidates`) |
| Global workspace | Working memory | current context | **Warm-context tier (Cycle 31) + active context / session state** |
| Hippocampus | Long-term memory (episodic + semantic) | memory | **Librarian + markdown memory store + retrieval** (FTS5 + ChromaDB) |
| (procedural memory) | Procedural memory | skills | **Skills + learned prompts (Layer 6) + arm definitions** |
| Cerebellum | Skill refinement / error-correction | the learner | **Layer 6 `kage learn` (ProTeGi) + Librarian EPM (rejections) / CTM (approvals)** |
| Basal ganglia | Habits / routines | routines | **The daily circuit** (the orchestrator's proactive rounds) |
| Brainstem | Autonomic / background | background workers | **Daemons: Monitor AX · Scout schedule · reindex · doctor** |
| Amygdala | Salience / value monitor | the gatekeeper / alarm | **Privacy gate (3e / two-pass) + interrupt/alert seed** |
| Sensory cortex | Perception / observers | senses | **Monitor observe** (AX events) |
| Motor cortex + muscles | External actions / grounding | hands | **The arms** (calendar / mail / browser) |
| Neural tissue | model substrate | the brain-matter | **Local model (Qwen3 14B)** — a swappable brick, upgradeable as hardware/models improve |
| External consult | external tool call | the specialist | **Cloud models** (Sonnet etc.) — consulted when local cognition isn't enough |

## Two organizing axes (underneath the map)

- **Voluntary / involuntary** (somatic vs autonomic nervous system) → the **reactive chat you talk to** vs the **proactive daemons + rounds** that run themselves.
- **Deliberate / habitual** (prefrontal cortex vs basal ganglia — physically *different organs*) → the **orchestrator** (dynamic planning) vs the **daily circuit** (automated routine). This is why "routine" is the wrong word for the orchestrator: in the brain, deliberation and habit are separate structures.

## Derived insights (things the map revealed)

1. **The Global Workspace is already built.** GWT's "limited-capacity model of what's going on now, broadcast into every step" is exactly the Cycle 31 warm-context S-bar. kage shipped its working memory without naming it that.
2. **The cerebellum is not a gap — it's the learning loop.** The cerebellum does predictive error-correction and refines skills through practice; kage's Layer 6 (`kage learn`) + Librarian EPM/CTM refine prompts from corrections/approvals. Locked to that cell 2026-07-11.
3. **The local model is not any one region — it's the tissue the regions run on.** That's why we kept mislabeling it: we confused the *organ* (thalamus = router) with the *matter* (neurons = the model). It is a swappable brick; as it strengthens, the local/cloud line moves and more stays local.
4. **No single boss.** The PFC coordinates but does not micromanage the brainstem or cerebellum — they run autonomously. That is kage's *awareness over control* principle sitting in neuroanatomy: kage is aware of its daemons; it does not steer each heartbeat.

## Reactive vs proactive faces (how this ties to what we're building)

- The **orchestrator brainstorm** describes the **proactive** face (running the daily rounds; it locked "No UI — native apps"). 
- The **front-door chat UI** (current brainstorm) is the **reactive** face — the thing you *talk to*. It puts one asterisk on the orchestrator doc's "No UI": no UI *for the rounds*, plus exactly one chat surface for talking to the brain directly.

Both faces are the **same mediator** (kage). The chat UI is where a human finally sits on the other end of all of the above — which is the whole point of giving kage a face.

## Sources

- [CoALA — Cognitive Architectures for Language Agents (arXiv 2309.02427)](https://arxiv.org/abs/2309.02427)
- [BMAS — Brain-inspired Multi-Agent System (OpenReview)](https://openreview.net/forum?id=YqFLsI44vN)
- [Brain-inspired AI Agent: The Way Towards AGI (arXiv 2412.08875)](https://arxiv.org/pdf/2412.08875)
- [Theater of Mind / GWT (arXiv 2604.08206)](https://arxiv.org/html/2604.08206v1)
- [40 years of cognitive architectures (Springer)](https://link.springer.com/article/10.1007/s10462-018-9646-y)

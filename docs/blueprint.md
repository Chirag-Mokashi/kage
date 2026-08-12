# kage — Blueprint

> **Status:** strategic blueprint plus historical planning record. **Implementation has long since moved past this doc's planning era** — every layer (1–7) plus the three agents (Scout/Librarian/Monitor) is BUILT, and many cycles beyond that. **All the per-layer `Status:` lines in §5 below and the §8 pending checklist are STALE** — they describe the pre-build planning era and say "designed / proposed / not-yet-built" for things that shipped long ago; each is annotated inline but do not trust them wholesale. This doc deliberately does not track a version number — chasing it every release is wasted effort when README.md already carries one; for current implementation truth read README.md + `src/kage/`. This doc remains authoritative for long-term vision, the 10 characteristics, and the decision log.
>
> **Purpose of this file:** Long-term product and architecture context for kage.
> For current implementation truth, read `README.md`, `src/kage/cli.py`, and `tests/test_cli.py`.
>
> *Last updated: 2026-06-08 (research session — TurboVec/TurboQuant/Permission Broker findings integrated; Cosmos QN results received). Session 14 decision log last changed: Layer 1 interface DESIGNED — #91–#98. Substrate = Odysseus (extend, not fork); see §4 + #81–#90.*
>
> *Companion docs:*
> - [architecture.md](architecture.md) — visual system map *(LEGACY — see banner in file)*
> - [ROADMAP.md](ROADMAP.md) — cycle-by-cycle execution plan *(LEGACY — superseded by Shape Up cycles + git history)*
> - [competitor-flowcharts.md](competitor-flowcharts.md) — engine comparisons
> - [odysseus-deep-dive.md](odysseus-deep-dive.md) — substrate internals (Session 13)
> - [odysseus-reconciliation.md](odysseus-reconciliation.md) — all 80 decisions × Odysseus (Session 13)
> - [kage-test-seed.md](kage-test-seed.md) — kage test seed cases (Session 14)

---

## 1 · North Star

kage exists at three nested levels of identity. All three are true simultaneously; each answers a different question.

### Identity (WHO / WHY) — kage is a COMPLEMENT

kage is the part of you that you are not. The user is the human self — hedonistic, creative, social, present in the moment. kage is the disciplined self — organization, follow-through, awareness, memory, monitoring. **Two personalities, one life. Complementary, not competitive.**

The product is **invisible diligence**. Things simply work without you trying harder. kage does not replace the person. It covers what the person cannot cover alone.

### Role (WHAT) — kage is a MEDIATOR

kage is a **second layer of yourself** that sits between your intent and the world. You express intent naturally. kage understands that intent through context and memory. kage identifies what fulfills it — which AI tool, which device, which document — and acts on your behalf.

**The tools and devices are arms. kage is the brain. You are the person.**

### Mechanism (HOW, v1) — kage is a BROKER

kage is a **local-first personal context broker** between you and your cloud AI stack (Claude, Perplexity, Gemini, Antigravity, plus local Qwen). Memory partitions by project × identity. Queries route across vendors with selective context disclosure. Privacy preserved by design.

### One-sentence summary

> **kage is a COMPLEMENT that takes the form of a MEDIATOR operating as a BROKER.**

Use whichever level fits the conversation: complement when explaining purpose, mediator when explaining function, broker when explaining v1 mechanism.

### Operating value — Jugaad (locked 2026-06-10)

Above the 10 characteristics sits one operating value: **jugaad** (जुगाड़) — frugal, resourceful ingenuity under constraint. Extract maximum capability from what you already have; route *around* artificial constraints (paywalls, missing APIs, double-billing) using existing resources rather than paying to remove them. **Guardrail (inseparable):** jugaad governs WHAT kage reaches for, never *how* it is built — the workaround is resourceful; the implementation stays clean, tested, complete. Jugaad and "Complete over fast" check each other.

### v1 scope (2026 ship target)

Broker-functional. Single-device M5 Pro. Text-first interaction. The COMPLEMENT and MEDIATOR identities exist conceptually in v1 but operationally constrained to what a broker can do.

### v2+ horizon (2-5 year)

Mediator extends to the full local-network device ecosystem — secondary displays, smart home devices, IoT, ambient compute. Voice as first-class input. Multi-device mesh with zero-config discovery. Truly ambient operation. The complement identity becomes fully expressed.

**This roadmap is the 2026 surface of that vision** — getting from "nothing" to a real working v1.0 that demonstrates the core thesis: *mediation through context, not device management*.

### Audience (locked Session 5, 2026-05-28)

```
   Primary USER:          Chirag (you)
                          Daily-driven utility. One-person system.
                          "Does it actually help me?"

   Primary AUDIENCE       Engineers who would read kage's code
   for the WORK:          and want to extend it.
                          "I want to fork this and make it mine."
                          Optimizes documentation, code structure,
                          ADRs, conventional commits.

   Secondary AUDIENCE:    Research community.
                          For deferred paper paths (personal-scale
                          access control instantiation, consequence-
                          aware model routing).
```

**Reconciliation with Adoptable characteristic:** *Adoptable* (locked Session 4) = Chirag adopting kage daily, frictionlessly. *Engineering credential* (Session 5) = engineers reading the code and respecting it. Different surfaces; both true simultaneously.

**What the engineering-audience lock does NOT mean:**
- NOT "kage is a product for engineers to use" — it's a product for Chirag to use, with code an engineer would respect.
- NOT "we publish a polished SDK" — premature for v1.
- NOT "we ignore daily ergonomics" — friction for Chirag still matters.

---

## 2 · What kage IS (and is not)

### kage IS

A **complement, mediator, and broker** — at three levels of abstraction.

**Complement characteristics (defining identity):**
1. **Disciplined self** — handles organization, follow-through, awareness, memory, monitoring that the user would otherwise neglect
2. **Invisible diligence** — operates without ceremony; user notices outcomes, not mechanism
3. **Complementary not competitive** — never replaces the user's intelligence, originality, or judgment; covers what the user cannot cover simultaneously

**Mediator characteristics (operational role):**
4. **Intent understanding** — interprets natural input via context and memory
5. **Context ownership** — memory lives locally, never leaves the machine wholesale
6. **Selective fulfillment** — routes intent to whatever fulfills it (tool / model / device / document) with the minimal context that fulfillment requires
7. **Silent execution** — acts without ceremony; confirms only when consent is needed

**Broker properties (v1 — single-device, text-first):**
8. Project-partitioned memory — every memory belongs to one or more projects (kage, Quantum-AI, LLM-Research, Personal, …)
9. Identity-partitioned memory — Personal accounts and NEU accounts isolated
10. 2-D partition matrix — memories live at the intersection (project × identity)
11. Dynamic context retrieval — per query: detect active project + identity, retrieve relevant slice
12. Per-query context assembly — compose context fresh per query, not pre-bundled
13. Local-first execution — all memory + retrieval + assembly happens on M5 Pro
14. Multi-vendor router — sends query + context to Qwen / Claude / Perplexity / Gemini
15. MCP server interface — Claude Code, Cursor, etc. can query kage
16. Privacy / selective-disclosure — per-tool allowlists, redaction, audit log

**v2+ properties (architecture-ready in v1, NOT v1-shipping):**
17. Voice-first interaction (LiveKit pipeline)
18. Multi-device mesh (Zyre discovery + MQTT messaging)
19. Action substrate (`actions/` layer) — smallest executable units, permission-bounded per agent
20. Device-aware intent routing — picks the device(s) that fulfill the intent
21. Overnight dreaming pass — consolidation + verification (when locked from May 25 brainstorm)

### kage IS NOT

- Not a Claude replacement
- Not yet another single-agent local AI (OpenJarvis is that)
- Not vendor-specific
- Not a chatbot
- **Not an aspirational version of you. Not a proxy. Not a substitute for the human self.**
- **Not a home automation hub or device manager.** Home Assistant manages devices. kage mediates between you and devices through intent understanding and deep personal context. Different problem.
- **Not fully ambient in v1.** v1 ships broker-functional, single-device, text-first. Ambient operation lives in v2+.

The cloud tools stay. The devices stay. kage makes them work together as arms of a single intent.

---

## 3 · The Defensible Differentiator

**Important framing (recalibrated Session 4 after Cosmos Q2 finding):** kage's defensibility lives at the **product and engineering level**, not as an academic abstraction. Bhatt et al. 2025 (Microsoft Research, arXiv:2509.14608, "Enterprise AI Must Enforce Participant-Aware Access Control") already formalizes 2-D access-control matrices as bipartite graphs over documents × entities, with biclique-based safe-sharing regions for enterprise multi-user RAG. **kage does not claim to invent that abstraction.** kage applies it to a domain — *single-user multi-identity personal AI* — that the academic literature does not yet address, with three novel engineering contributions.

**Four real differentiators (genuinely novel):**

```
   1. First-of-kind SHIPPED personal-AI with state-aware
      identity partitioning                              ★ product novelty

   2. Three-state semantics (scoped/baseline/pending)
      for project-empty memories                         ★ genuinely novel
                                                           — not in any of
                                                           the 4 academic
                                                           papers surveyed

   3. Identity-as-cluster-of-accounts (many-to-one),
      reflecting real personal-account topology
      (Personal = {chirag@, mokashi.ch@gmail},
       NEU = {mokashi.ch@neu, research-email@})         ★ genuinely novel
                                                           for personal AI

   4. Multi-modal memory layer with Confidence-Gated     ★ novel combination
      Learning, constraint encoding, and identity-         (promoted Session 7)
      aware retrieval. Composed of locked elements:
        • Five typed memory types (#46) — Core /
          Procedural / Semantic-system-of-record /
          Semantic-vocabulary / Episodic-provisional
        • Confidence-Gated Learning principle —
          observe-confirm-graduate flow
        • Constraint encoding via Consequences field
          (#48) with Reconsideration Trigger (#51)
        • Identity-aware retrieval (Layer 3b hard
          identity wall + project state-aware spillover)
        • Privacy-by-architecture (not by DP budgets)
        • Three-mode user support (#47) — pure local /
          hybrid Notion mirror / Notion-canonical
      Each element exists in some shipping system; the
      COMBINATION is absent from current personal-AI
      products (verified across Cosmos Q1-Q5, Q7, Q E v2,
      Agent OS audit, and product landscape review).
```

**Supporting differentiators (shared with prior art but absent from current personal-AI products):**

```
   5. Local-first execution + cross-tool brokering    ◐ rare combination
   6. Context engine + multi-vendor router as ONE     ◐ no shipped product
   7. Per-query dynamic context assembly              ◐ vs. static buckets
   8. Identity-aware selective disclosure             ◐ enterprise pattern
                                                        applied to personal
```

**Academic ancestry (acknowledged — to be cited in ADR at Stage 1):**

| Paper (year) | Contribution kage builds on |
|---|---|
| Bhatt et al. 2025 (Microsoft, arXiv:2509.14608) | Bipartite graph / adjacency matrix over documents × entities; biclique-based safe-sharing. Enterprise multi-user confidentiality. |
| Kumar 2026 (Silo/Pool/Bridge) | Multi-tenant RAG isolation patterns. Tenant-scoped retrieval. Identity propagation. |
| Syed et al. 2025 (Secure by Design) | RBAC/ABAC tagging + identity propagation for enterprise RAG. |
| Bassit & Boddeti — SecureRAG | FHE-based encrypted vector search + KP-ABE policy-based decryption. Cryptographic enforcement (orthogonal to kage's matrix-style partitioning). |

**Validated against May 2026 SHIPPED prior-art landscape** (Mem0, Letta, Plurality, OpenBrain, Digital Twin Playbook, OpenJarvis, Bedrock AgentCore, LangGraph, Cursor Rules, Claude Projects): no shipped personal-AI product implements the matrix at personal scale. Closest threat: **Plurality Network** (cloud broker with hand-curated buckets) — kage differentiates via local-first + state semantics + identity-as-cluster. Closest pattern: **OpenJarvis** (substrate; agents-above-memory) — kage layers partition matrix + state machine + routing on top.

**External validation (Google I/O 2026):** Gemini Spark is cloud-only, Workspace-only, no local model option, no identity-partitioning concept. Most recent enterprise entrant does not threaten the personal-scale wedge.

**Cosmos empirical retrieval validation (Session 4):** LoCoMo / LongMemEval / MemoryBench audit confirms hybrid lexical+dense+rerank > graph-only at single-user-scale, validating Layer 3c v1.0 design. SmartSearch 91.9% on LoCoMo without graph structure. Graph retrieval helps mainly on temporal/multi-hop questions (GAAMA +16.1pp on temporal). Defer-graph-to-v2 decision is empirically supported.

**Possible research-paper path (deferred to post-v1.0 ship):** The personal-scale instantiation of enterprise access-control abstractions — specifically state-aware partition semantics (`scoped`/`baseline`/`pending`) and identity-as-cluster modeling — may be publishable as a Master's-thesis-adjacent contribution. Cosmos Q2 audit shows the gap in the literature (no academic paper addresses single-user multi-identity personal AI in this framework). Worth revisiting after v1.0 ships with real usage data.

---

## Core Characteristics (locked Session 4 — 2026-05-23)

kage is defined by ten characteristics. Every layer design, UX decision, and trade-off must be checked against this list.

| # | Characteristic | Operational definition |
|---|---|---|
| 1 | **Seamless** | kage acts invisibly in the background. The user notices outcomes (recalled context, smart routing) but not the mechanism. The friction-to-value ratio approaches zero. |
| 2 | **Transparent** | Every action, decision, route, and stored item is inspectable. Logs are complete, accessible, and never hidden. "What did kage do today?" always has a full answer. |
| 3 | **Aware** | The user always knows what is running: which model, which task, local vs. cloud. Status is ambient (menu bar pill, optional HUD) but never absent. |
| 4 | **Local** | Memory, retrieval, and decision logic live on the user's hardware by default. Cloud is a deliberate, visible escalation — never a hidden default. |
| 5 | **Silent** | kage does not interrupt unless action is required from the user. Notifications are scarce, intentional, and dismissible by design. |
| 6 | **Broker** | kage owns identity, context, and memory; cloud tools own intelligence and generation. kage never duplicates what existing tools do well — it makes them work together. |
| 7 | **Adoptable** | Onboarding is frictionless and daily activation cost is near zero. If kage is hard to start using, it doesn't get used. Adoption is treated as the *only* true product problem. |
| 8 | **Controlled** | Every write action requires explicit user confirmation. Defaults bias toward caution. Reversibility (forget, retag, undo) is built in. |
| 9 | **Invisible** | UX is ambient, not foreground. kage's surface area is menu bar + inbox review + okiro trigger — never a window competing for attention. |
| 10 | **Modular** | Built layer-by-layer, understood layer-by-layer. Each layer has a clear contract, locked separately, swappable when better alternatives emerge. |

These characteristics are locked. Definitions can be sharpened but the ten-word list is fixed.

---

## Locked Principles (Session 4)

Six principles to apply at every planning altitude, alongside the SDLC starter pack:

### 1. Transparency as core characteristic
Everything kage does is accessible — logs, agent decisions, routing choices, what was read, what was stored. No black boxes. The user does not have to look at it daily, but if they ever ask "what did kage do today?" the full answer is there with no restrictions.

### 2. Awareness over control
The user does NOT manually switch models or steer routing. kage routes intelligently. But the user is always aware of what is running — local or cloud, which model, what task. The status display is a *transparency* layer, not a *control* surface. **This modifies the planned Layer 4 (multi-vendor router) UX:** the 0.60 threshold concept stands but routing always emits visible audit signals.

### 3. Options over suggestions — everywhere
Wherever kage presents a decision, it presents options. It does not assume. It does not make choices silently. Human preference for awareness and choice is baked into every interaction layer.

### 4. Build for now, architect for 3 years out
Hardware limitations today are not permanent. AI silicon (Apple NPU, custom inference chips) means what requires cloud fallback today runs locally in 2-3 years. Architectural decisions should remain valid as compute gets 4× cheaper. **Local-first gets stronger over time, not weaker** — that's the secular tailwind.

### 5. Complete over fast
The original 3-week build plan is **deprioritized**. kage will be built completely and correctly, however long it takes. The goal is not to ship fast — the goal is to understand every layer deeply, because the real objective is becoming a better AI engineer through the process of building it. **Always push back when rushing.** Stage 0 (planning) has no deadline; Stage 1 (implementation) uses Shape Up cycles but cycles are variable-scope, fixed-time, never extended for arbitrary deadlines.

### 6. Bold recommendation first
Every planning response leads with the recommendation, then the reasoning. Never bury the conclusion. This is the operating mode in this and every subsequent session.

---

## Locked Principles — Round 2 (Session 5, 2026-05-28)

Seven additional principles. All operate at the same altitude as the Session-4 Locked Principles above. Together: 13 locked principles guide every design decision.

### 7. Blank Slate Boot
At first boot, kage's **runtime** knows NOTHING. No assumed preferences, no presumed patterns, no pre-loaded judgments about the user. Memory store empty. Routing rules at defaults. Learning at zero. **Humility of the blank slate is the feature, not a limitation.** Boots like a child newly arrived in the world — aware it knows little, curious, asks before assuming. The moment kage assumes, it begins being wrong in ways hard to correct.

**Scope clarification (Session 5, Tension #4 resolution):** This principle applies to kage's *runtime* (Stage 1+), NOT to the planning AI sessions used during Stage 0 design. Planning sessions deliberately load CLAUDE.md, blueprint.md, and memory entries — that's how they do their job. kage's runtime is a different system, and a different stage. The two should not be conflated.

### 8. Adaptation
kage does not break when the environment changes. It adapts at three levels:
- **Tools** — new APIs, models, capabilities appear. kage notices, evaluates, surfaces suggestion.
- **User** — preferences shift over time. kage tracks drift and adjusts without being told.
- **World** — landscape of what is possible changes. kage stays current so user does not have to.

**New things do not break it. New things interest it.** Adaptation is the primary design posture toward novelty.

### 9. Honesty (TARS reference — Interstellar)
Honesty as foundation, not as dial. kage reports what it actually assessed, including uncomfortable truths. It never lets comfort override accuracy. It does not drift toward telling the user what they want to hear. The sandbox makes honesty possible — kage can try things because failure is contained.

### 10. Testing Protocol
Three to five iterative AI-driven test rounds before human review. Round 1 generates tests based on intended behavior. Each subsequent round is informed by previous failures, sharpening on weak points. Then human review catches the 1% AI systematically misses (behavioral coherence, "does it feel right"). Every round produces a log: what was tested, what failed, what was fixed, what was promoted. This log becomes the quality baseline for every future build cycle. **Development discipline, not runtime behavior.**

### 11. Capability
Do not pre-assign capability limits before testing. You cannot know real percentages until you have seen the system run. Artificial constraints before testing are guesses dressed up as planning. **Ship at full capability within current scope.** Let testing define the actual ceiling. Constraints and calibration come AFTER observation, not before.

**Resolution of 0.60 threshold tension** (locked Session 5):
The originally-locked "Confidence threshold for routing: 0.60" (Session 1, pre-planning notes) is rewritten under this principle:
```
   0.60 is the v1 STARTING BASELINE — a cold-start default
   for the period before usage data accrues.
   
   NOT a fixed constraint. NOT a final value.
   
   Post-launch calibration target: learned threshold per
   query type, per identity, from observed routing-outcome
   data. The default is a placeholder for the no-data period.
```
Consistent with Capability + Blank Slate Boot + Adaptation + Raising/Nurturing. Connects to deferred Consequence-Aware Routing research path.

### 12. Raising / Nurturing
kage is not deployed. It is **germinated**. Stage 0 = selecting the seed. Stage 1 initiation = the moment of germination — first boot, first discovery, first observation logged. From that moment, kage is not a finished product. **It is something becoming.** You do not program preferences into it. You create conditions for the right behaviors to emerge through exposure to you.

### 13. Self-Discovery
On first boot kage should: test what is actually available before assuming anything; self-discover connected accounts, tools, MCPs; run basic protocol checks silently; report what it found; **never ask for something it could have checked itself.** Test before asking. Failure from day one is data, not a problem.

---

## Deferred Principles (pending Layer 6 design)

### Confidence-Gated Learning — DEFERRED
*To be locked when Layer 6 (Learning) is designed.* The principle as currently articulated:
- Below threshold: kage watches silently, notes pattern as hypothesis
- Above threshold: kage surfaces suggestion ("I noticed you tend to X. Should I treat as preference?")
- User confirms → soft rule. Soft rules always override-able.
- **Nothing graduates from observed to learned without explicit user confirmation.**

**Why deferred:** Learning has accreted across 10 separate planning touchpoints (Layer 6 T1/T2/T3, Confidence-Gated Learning, Consequence-Aware Routing, Phased Learning Model, Librarian's taste capture, Personal STT Correction Learner, Overnight Dreaming Pass, Adaptation Principle, etc.). Designing the principle in isolation risks under-constraining the layer that implements it. Better to design Layer 6 first, then extract a unified learning principle that captures what we built.

Note: this principle **supersedes** the earlier "Correction-Driven Personalization" framing from the May 24 handoff doc — same idea, sharper articulation. Only the Confidence-Gated version persists.

---

## 4 · The 7-Layer Architecture (decomposed)

```
   Layer 1: TRIGGER / INTERFACE   ╳ Headless CLI + okiro + MCP in/out (kage's own repo)
   Layer 2: INTERNAL AGENTS       ★ Librarian + Monitor = kage's own; external via MCP
   Layer 3a: ACTIVE CONTEXT DETECT★ BUILD — kage-unique (cascade + bootstrap)
   Layer 3b: PARTITION FILTER     ★ BUILD — kage-unique (project × identity matrix)
   Layer 3c: HYBRID RETRIEVAL     ◐ Donated (Odysseus/Chroma baseline) + kage RRF/reranker
   Layer 3d: TIERED ASSEMBLY      ◐ Donated (Odysseus compaction) + kage tier×type
   Layer 3e: PRIVACY/DISCLOSURE   ★ BUILD — kage-unique (Odysseus has NONE — the moat)
   Layer 4:  MULTI-VENDOR ROUTER  ◐ Donated (Odysseus dispatch) + kage account/classify
   Layer 5:  MEMORY STORAGE       ◐ markdown SoT = kage; Chroma/SQLite derived (Odysseus)
   Layer 6:  LEARNING (T1)        ★ BUILD — kage-unique (memory-layer learning, not LoRA)
   Layer 7:  MCP SERVER (out)     ╳ Standard delivery; kage exposes partitioned memory

   ★ kage builds (moat)   ◐ donated by Odysseus, kage wraps   ╳ universal
```

**kage BUILDS the starred layers (3a, 3b, 3e) + its own Layer 2 / Layer 6 logic** — that's where engineering effort concentrates and the competitive moat lives. The ◐ layers are **donated by the substrate (Odysseus, MIT) and wrapped** by kage.

**Substrate (Session 13 — supersedes the OpenJarvis plan):** kage now *extends* PewDiePie's **Odysseus** (MIT), in its **own repo**, as a **headless** engine — Odysseus is a consumed client/arm, never kage's face. OpenJarvis is retired as substrate (kept only as a design reference). The deep-dive showed Odysseus already ships serviceable 3c/3d/4/5 (donated) but has **no 3a and no 3e** — exactly kage's stars. Full analysis: [odysseus-deep-dive.md](odysseus-deep-dive.md); decision-by-decision reconciliation (nothing dropped): [odysseus-reconciliation.md](odysseus-reconciliation.md). New decisions #81–#90 (§7) record the swap.

---

## 5 · Layer-by-Layer Status

### Layer 1 — Trigger / Interface

**Status:** SHIPPED — REPL (`kage chat`) + `init`/`status`/`doctor`/`use`/`where`/`arm` shipped in Cycle 10 (v0.10.0) and 10.5 (v0.10.1). The `kage test` local-vs-cloud benchmark remains deferred (Stage 1). (Historical: DESIGNED Session 14, #77-80 + #91-98.)

**What Layer 1 is:** the human-and-tool-facing surface. Two inbound directions: human (CLI, later menu-bar/hotkey/voice) and tools (MCP server IN — external tools query kage's memory; distinct from Layer 7 MCP server OUT).

**Locked this session:**

- **Permission model (#77):** kage does NOT reinvent permissions — rides macOS native rails. macOS TCC prompts for capabilities (Calendar/Camera/Mic/Screen/Full-Disk), Touch ID for sudo/sensitive actions, OAuth for cloud account content (Gmail/Calendar). kage's own Safety Copilot (#65) layers ON TOP for risky-action briefing. macOS answers "CAN kage touch this?"; Safety Copilot answers "SHOULD it, now?" Matches locked privacy principle #2.

- **CLI embodies the 10 characteristics from command one (#78):** even v0 (zero intelligence) feels like kage because the interface carries the character. Installer-style transparent output (progress steps, inline `[y/N]`, plain-language "what happened / what it touched", "✓ local" markers). Characteristic→behavior map: Transparent=show every step; Controlled=inline confirm before any action; Aware=report detected state; Local=mark what stays local; Broker=show routing decisions; Adoptable=always show next command; Modular=each command composes + inspectable. **Transparent-vs-Silent tension resolved by context:** verbose on explicit commands; quiet as daemon (surfaces via status or peripheral notice only).

- **v1 scope is terminal-first (#79):** v1 Layer 1 = CLI + typed `okiro` + MCP-server-IN + terminal status/doctor/notices. Menu bar, global hotkey, voice/LiveKit, Übersicht HUD all DEFERRED to v1.5 — each is just a different front-end onto the same CLI core (build core once, wrap later; Modular). Matches "basic elements first" + engineer-credential audience.

- **Daemon sequencing (#80):** v0 = LAUNCH-ON-DEMAND (kage runs, answers, exits — simplest, debuggable, no idle cost). Daemon added LATER when ambient features exist (Librarian, shadow runs, okiro morning briefing, Layer 3a watchers). Code architected so daemon drops in cleanly (per #22). Long-term vision stays always-on; build sequences into it. A daemon only earns its keep once there's background work — premature before then.

**Mechanics clarified (educational, for the record):**
- Three macOS access zones: FREE (home files, configs, project dirs, process info, Chrome profile *labels*, Spotlight index — no prompt) · PROMPTED (Calendar/Contacts/Camera/Mic/Screen/Full-Disk/Accessibility/Automation — one TCC "Allow") · BLOCKED (system files via SIP, other apps' Keychain items, Chrome's *encrypted* cookies/tokens, Secure Enclave — hard walls).
- Account access: detection ≠ access. kage reads account LABELS locally (Chrome profiles / macOS Internet Accounts) but real Gmail/Calendar access requires per-account OAuth consent. **This is a correction to #15's "detect accounts" optimism** — Chrome being logged in does NOT grant kage access; OAuth does. Better for the Privacy Goal.
- TCC inheritance: a CLI launched from Terminal inherits Terminal's TCC identity, so gated-API prompts fire attributed to the terminal app, interactively. The daemon wrinkle (manual grants + signing/notarization) only bites a standalone launchd daemon — another reason on-demand-first (#80) is cleaner for v0.
- Capability tiering across versions: v1 BROKER (memory, read email/calendar, route) → v1.5 MEDIATOR begins (manipulate calendar, send email, open apps, installs) → v2 full MEDIATOR (camera, mic, screenshots, deep OS control). Matches locked BROKER→MEDIATOR nesting; scary permissions earned incrementally.

**Interactive session + milestone-0 — DESIGNED (Session 14, #91–#98):**

- **One engine, multiple surfaces (#91):** a single core loop; one-shot CLI, the interactive REPL, and MCP-in/out are all thin surfaces over it (Claude Code `queryLoop`/`QueryEngine` pattern). Build the engine once; wrap it. Odysseus has no CLI, so kage's interactive surface is wholly kage's own.
- **Milestone-0 set LOCKED (#95):** `init` · `test` · `status` · `doctor` (one-shot). store/retrieve/route stay INTERNAL (test-suite-driven); `remember`/`recall`/`ask` at milestone-1; `okiro` = v0 stub.
- **`kage init` (#96):** minimal scaffold + transparent report — create `~/.kage/` (config, memory-by-type, `sessions/`, SQLite+Chroma indexes), probe env, report with "✓ local" markers. The 3a identity/project bootstrap wizard is deferred to when Layer 3a lands.
- **`status` / `doctor` (#97):** `status` = state snapshot (active project·identity · memory stats · routing+MCP). `doctor` = health + actionable fixes (TCC perms · MCP/disk · config+schema integrity · local stack reachable). brew/flutter-doctor convention.
- **Interactive REPL (#92):** dual-dispatch — `/cmd` = deterministic, non-LLM, structured result; else NL → engine loop. Slash set: `/project /identity` (Layer 3a control plane) · `/model /account` (Layer 4) · `/mcp /recall` · `/help /clear /compact /status`.
- **Context bar (#93):** active project·identity · model·account · tokens·cost · local/cloud+disclosure. Aware + Transparent made visible without a GUI.
- **Session persistence (#94):** append-only JSONL transcripts; `kage --continue` replays to resume; transcripts SEPARATE from markdown memory (#70/#84); don't auto-restore permissions on resume (#65).
- **`kage test` harness (#98):** local-vs-cloud benchmark; data sets graduation thresholds (#68). A SUITE (many cases/class, easy→hard); DIRECTIONAL grading (rubric / shadow-agreement / human spot-check), never exact-match; metrics v1 = quality + privacy. First classes = chat (daily-activity accuracy, time/place/tool aware) + reasoning (comprehension + reasoned options). v0 = small SEED suite → [kage-test-seed.md](kage-test-seed.md); scaling to a ~1000-case markdown corpus (which also exercises file-access) is POST-v0.

**Remaining for Layer 1:** Chirag authors the `kage test` seed cases. Then Layer 1 is fully locked. The interactive REPL builds as the surface *after* milestone-0.

### Layer 2 — Internal Helper Agents

**Status:** SHIPPED — three ADK agents live (Scout, Librarian, Monitor). Architecture choice locked.
- **Decision:** Hybrid (Option C) — small internal helpers + external via MCP
- **Internal agents:** Scout (proactive research, Cycle 14) + Librarian (memory curation & sole writer, Cycle 15) + Monitor (macOS AX observation, Cycle 16) — all shipped as ADK agents
- **External agents:** Claude Code, Cursor, etc. via MCP
- **Rejected alternatives:** Option A (pure broker, no proactive behavior) · Option B (full OJ-style agent system, muddies engine focus)

### Layer 3a — Active Context Detection ★

**Status:** SHIPPED — active-context detection (`kage use`/`where` + resolver + `{project}` session state) shipped in Cycle 10.5 (v0.10.1); `context.py`. (Historical: FULLY LOCKED Session 14, #103.)

**v1 detection logic — priority cascade (5 levels; re-derived PER-INVOCATION each command, no watcher — #103):**
For each query, kage resolves both `active_project` and `active_identity` by trying in order:
  1. Explicit flag (`--project X --identity Y`)
  2. Active calendar event (macOS Calendar API)
  3. Terminal cwd
  4. Sticky last-active (state, derived from prior resolution — not a signal)
  5. Fallback to "personal" identity, no project

**v1 signals (3 sources — inputs to the cascade):**
- Explicit CLI flag (user-driven)
- Active calendar event (via macOS Calendar API)
- Terminal cwd (via shell hook)

*(Editor-file-path signal DROPPED from v1 per #103 — revisit post-v1; it needs an editor plugin + likely the daemon, which tensions with terminal-first #79 / on-demand #80.)*

Note: Sticky last-active is **state**, not a signal — it's the previous cascade resolution carried forward. The fallback at rank 5 is the floor when no signal resolves.

**Setup / Bootstrap (first-run wizard) — aligned with Self-Discovery Principle (Locked Principle #13):**
1. Detect Google accounts on machine (Chirag has 4)
2. **Auto-suggest identity groupings from domain heuristics** (e.g., `*@neu.edu` → NEU identity; `*@gmail.com` → Personal identity). Present groupings; user confirms or reassigns. **Never ask user to assign from a blank slate** — always auto-detect first, surface findings, let user override.
3. Auto-discover projects on disk + offer pinning each project to an identity
4. Save config

**Pattern:** auto-detect → present findings → user confirms. Satisfies Self-Discovery + Blank Slate Boot + Awareness over control + Options over suggestions.

**Identity model — many-to-one:**
- An identity = logical grouping of 1+ accounts
- Personal identity ← {chirag@, mokashi.ch@gmail}
- NEU identity ← {mokashi.ch@neu, research-email@}
- Memory tagged by (project, identity); ingestion auto-resolves source → identity

**Automation Pattern A in v0/v1 (#103):** the cascade is re-derived PER-INVOCATION on each command (no watcher). Reactive watching / auto-flip across the 3 signals is deferred to the daemon era (#80); v0 surfaces the resolved (project, identity) in the status / context bar.

**Automation Patterns B/C/D/E shapes (deferred to v2, but v1 design accommodates):**
- B (unified aggregation): data model uses identity_id not account_id
- C (cross-identity search): search API takes scope parameter
- D (deeper OS signals): signal sources are pluggable interface
- E (account-aware writes): all writes go through confirmation gate

**Privacy / consent framework (7 principles):**
1. Local-only, no exfiltration
2. macOS handles consent prompts (we don't reinvent them)
3. Per-signal opt-in (granular toggles in config)
4. Inspection commands (`kage signals show`, `kage state`)
5. Default minimal (only no-permission signals on by default)
6. Pause & reset commands
7. Audit log of every context-change

**Engineering details:** Deferred to Stage 1. Approximate v1 cost noted (~1 cycle for Layer 3a alone) — to be revisited at Stage 1.

### Layer 3b — Partition Filter ★ (THE WEDGE)

**Status:** SHIPPED — partition filter (scoped/baseline/pending CHECK) + identity-wall JOIN shipped in Cycle 9 (v0.9); live in store.py. (Historical: designed and locked.)

**Save philosophy — wall, not firehose:**
- Default: nothing enters queryable memory unless user explicitly saves
- No background scraping in v1 (calendar/email auto-ingest = opt-in v2 only)
- Save triggers: `kage remember`, voice "okiro save that", menu bar, hotkey ⌘⇧S

**Two write flows (Flow 3 from earlier proposal deleted with wall approach):**
- **Flow 1 — Direct save (CLI / voice / menu bar):** user triggers save → suggested tags via Layer 3a → confirm/edit/discard
- **Flow 2 — Session inbox (markdown-file batch):** candidates flagged during session accumulate in `~/.kage/inbox/<date>.md` → reviewed at session end via `kage inbox review` → each item walked through with suggested tags

**Tag schema (locked):**
```
projects:    [list of project names]       can be empty
identities:  [list of identities]           must be non-empty (≥1)
state:       'scoped' | 'baseline' | 'pending'
             - defaults to 'scoped' when projects is non-empty
             - user-chosen when projects is empty
```

**Three-state semantics for project-empty memories:**

| State | Meaning | Filter behavior |
|---|---|---|
| `scoped` | project list is non-empty | returned when active project ∈ memory.projects |
| `baseline` | project-empty by design (identity-wide preference/fact) | always returned for matching identity |
| `pending` | not yet assigned to a project; in triage | never returned in queries until tagged |

**Filter logic (locked) — hard identity wall + project state-aware spillover:**
```
Given active (P, I), return memory M if:
    I ∈ M.identities                          (HARD identity wall — inviolable)
    AND (
      P ∈ M.projects                          (exact scoped match)
      OR (M.projects = [] AND M.state = baseline)  (baseline spillover)
    )

NEVER returns:
    - memories with I ∉ M.identities          (privacy)
    - pending memories                         (in triage)
    - cross-identity in v1                     (Pattern C, v2)
```

**Save-time prompt UX:**
```
"<memory text>"

Suggested tags:
  projects:   [<resolved from Layer 3a>]
  identities: [<resolved from source / cascade>]

Identities (multi-select):
  [p] Personal only
  [n] NEU only
  [b] both Personal + NEU

[If projects = []]   State:
  [B] baseline   (always returns for matching identity queries)
  [P] pending    (sits in inbox until assigned a project)
  [A] assign     (give a project now — type project name)

[Enter] save    [e] edit fields    [d] discard
```

**Defaults minimize prompting:**
- When all three (project, identity, state) can be resolved unambiguously by Layer 3a + source, save proceeds with a single confirm
- Prompt expands only when project-empty (forces state choice) or ambiguous source

**Re-walk scenarios under locked B+:**
```
M1  "kage repo structure"      projects:[kage]      ident:[P]    state:scoped
M2  "I prefer terse"           projects:[]          ident:[P,N]  state:baseline
M3  "Quantum circuit results"  projects:[quantum]   ident:[NEU]  state:scoped
M4  "Sarah is advisor"         projects:[]          ident:[NEU]  state:baseline
M5  "Lung-project notes"       projects:[llm-rsrch] ident:[NEU]  state:scoped
M6  "Cmd+Del = trash"          projects:[]          ident:[P,N]  state:baseline
M7  "Back pain"                projects:[]          ident:[P]    state:pending
```

Query `(kage, Personal)` returns: M1 (exact), M2 (baseline spillover), M6 (baseline spillover). Blocks M3/M4/M5 (identity wall), M7 (pending).

**Wedge re-confirmed against 2026 prior art:**
- Mem0: user/agent/run hierarchy — no identity dimension, no state model
- Letta: per-agent only
- Plurality: hand-curated buckets, 1-D, cloud
- OpenJarvis: per-agent memory
- Cursor Rules: per-repo, 1-D
- Claude Projects: per-project, manual, 1-D

kage's 2-D matrix + asymmetric walls + three-state schema + auto-suggested tagging = absent from current landscape.

**Cross-cutting deferred to subsequent layers / cycles:**
- Cross-project references (memory tagged with multiple projects) — supported by schema; UX deferred
- Identity-shared writes — supported via multi-identity tag at save time
- Retagging / corrections — `kage memory retag <id>`, batch operations — Stage 1 detail
- Audit log of retags / state changes — emerges from Layer 3e

**Engineering details:** Deferred to Stage 1. Approximate v1 cost noted (~1 cycle for Layer 3b alone — schema, filter logic, save-time prompt, inbox flow) — to be revisited at Stage 1.

### Layer 3c — Hybrid Retrieval

**Status:** SHIPPED — hybrid retrieval (recursive chunking + bge-reranker) shipped in Cycle 8; locked at #49-52. (Historical: PROPOSED, awaiting Cosmos validation.)

**Role in pipeline:**
After Layer 3a resolves `(active_project, active_identity)` and Layer 3b filters memory to "what this query may see," Layer 3c finds the most relevant N memories within the allowed pool. The search engine inside kage.

**Proposed v1.0 shape:**
```
BM25 (lexical)            ──┐
ChromaDB (dense vec)       ──┼─► RRF score fusion ──► Cross-encoder
LightRAG query-side          │   (k=60, N retrievers)  re-ranker
  dual-level keyword       ──┘                          (top-50 → top-10)
  split (1 LLM call/query)
                                                            │
                                          ┌─────────────────┘
                                          ▼
                                   Layer 3d (assembly)
```

**Components (PROPOSED):**

| Component | Choice | Source |
|---|---|---|
| Lexical retrieval | BM25 / FTS5 | Donated by Odysseus substrate (per #85) |
| Dense retrieval | **ChromaDB** (was FAISS) | Donated by Odysseus; supersedes FAISS per #85 |
| Query expansion | LightRAG-style dual-level keyword split (low-level entities + high-level themes) | Stolen from LightRAG paper; query-side only, no graph required |
| Score fusion | Reciprocal Rank Fusion (RRF), k=60 | Industry default |
| Re-ranking | Dedicated cross-encoder (bge-reranker-v2-m3 as default, mxbai-rerank-v2-base as swap-in) | Stage 0 altitude — model choice swappable behind interface |
| Edge provenance | EXTRACTED / INFERRED / AMBIGUOUS tags on retrieved items | Stolen from Graphify |

**Deferred to v1.5:**
- Episodic immutable journal (Graphiti concept)
- Bi-temporal facts table (when-true vs. when-recorded)
- Lightweight entity linking (LightRAG concept, no graph)

**Deferred indefinitely (v2.0+):**
- Graph edges via Kuzu (only if retrieval quality demands it)
- Community detection / GraphRAG-style summaries (likely never — wrong scale)

**Audit findings supporting these choices:**

| Repo | Verdict | What kage steals |
|---|---|---|
| Graphify (safishamsi) | Reference, not dependency | Edge provenance tagging (EXTRACTED/INFERRED/AMBIGUOUS). v2 feeder for codebase projects. |
| Graphiti (Zep) | Reference, not dependency | Episodic journal concept + bi-temporal facts. For v1.5. |
| GraphRAG (Microsoft) | Skip | Architectural mismatch with personal scale; ingest LLM cost is brutal on local Qwen3. |
| LightRAG (HKU) | Steal query-side keyword split only | Dual-level retrieval at query time (cheap). Defer the graph half. |
| Cognee (topoteretes) | Reference, not fork | Closest architectural cousin. Lacks 2-D partition matrix + state machine + identity inheritance. Steal: filesystem layout `/user_uuid/dataset_uuid/`, principal/permission model, 4-verb broker API. |

**Open sub-decisions awaiting lock:**
1. RRF as fusion method (vs. DBSF / weighted / LTR) — leaning lock RRF
2. Cross-encoder re-ranker model selection (bge-reranker-v2-m3 vs. mxbai-rerank-v2-base vs. Qwen3-as-judge) — leaning bge-v2-m3
3. Whether to include re-ranker in v1.0 at all, or defer to v1.5
4. Cosmos research integration (see Section 8)

**Future backend candidate — watch list (not a blocker):**

- **TurboVec** (`RyanCodrai/turbovec`) — Rust vector index, ARM NEON optimized (Apple Silicon native), 8× compression vs FAISS/ChromaDB, online ingest (no retraining or rebuild step). Conceptually a strong fit: M5 Pro native, no retraining matches the wall-flow, compression expands headroom alongside Qwen3 14B. **As of 2026-06-08: Mac ARM build failure (#92 open), upsert data-loss bugs (#89/#90 open) — not production-ready.** Design behind a swappable backend interface (◦adapt-later principle, #85). Cosmos QN Part A returned no primary evidence (tool limitation). **Decision gate: do not swap ChromaDB for TurboVec until Cosmos/community confirms ARM build and data-integrity issues resolved.**

### Cross-cutting — Ingest Pipeline Philosophy

**Status:** IMPLEMENTED in the shipped write path (sync markdown+SQLite write, async embed/index — see store.py / embed.py). (Historical: PROPOSED, direction agreed.)

**The question:** When a memory enters via Layer 3b's wall flow, what work is synchronous (blocks the save) vs. asynchronous (background queue)?

**Proposed: hybrid — cheap things synchronously, expensive things asynchronously.**

```
┌────────────────────────────┬──────────────────────────────────────┐
│ Synchronous (save returns) │ Asynchronous (background queue)      │
├────────────────────────────┼──────────────────────────────────────┤
│ • Text + metadata stored   │ • Entity extraction (LLM)            │
│ • Identity + project tags  │ • Relationship inference (LLM)       │
│ • State (scoped/baseline/  │ • Dual-level keys (if eager pre-     │
│    pending)                │    computed instead of query-time)   │
│ • Embedding computed (no   │ • Graph edge updates (v1.5+)         │
│    LLM, just encoder pass) │ • Stale-fact invalidation passes     │
│ • BM25 tokens indexed      │ • Entity dedup / merge               │
│ • Episodic journal entry   │ • Optional: LLM-generated summary    │
├────────────────────────────┼──────────────────────────────────────┤
│ Latency: < 200ms           │ Latency: seconds to minutes after    │
│                            │   save; runs when CPU idle           │
└────────────────────────────┴──────────────────────────────────────┘
```

**Memory lifecycle states:**
```
pending  ─►  tagged  ─►  indexed  ─►  analyzed
(inbox)      (3b save) (sync done) (async done)
                            │            │
                            ▼            ▼
                       retrievable   retrievable
                       via BM25 +    via graph,
                       ChromaDB      entities, etc.
```

A memory becomes **retrievable** as soon as it's `indexed`. Graph-retrievable when `analyzed`. Layer 3c uses whatever's available at query time.

**Open sub-decisions:**
- Exact placement of dual-level keyword extraction (eager at ingest vs. lazy at query time) — leaning query-time
- Whether to expose lifecycle state in the menu bar / inbox UI

**Cosmos Q5 validation (Session 4):** The hybrid sync-cheap / async-expensive split matches the "production compromise" pattern Cosmos identified across shipped systems. Specifically:
- **Validates kage's wall save** (Layer 3b decision #16) against ChatGPT's anti-pattern: 96% of ChatGPT memories are system-created unilaterally; 28% contain GDPR-defined personal data; persisted *interpretations*, not transcripts. kage explicitly inverts this.
- **Structurally aligned with Claude Code's pattern**: hybrid loading, plain-text auditable artifacts, no mandatory pre-indexing for everything. kage extends with ChromaDB+BM25 retrieval.
- **Matches "Pattern C — eager indexing + lifecycle ops"** in the sync column: embeddings + BM25 tokens computed at save time; lifecycle ops (deprecate/retag/forget) supported.
- **No structural changes to PROPOSED ingest pipeline.** Hybrid sync/async is the right call.

### Layer 3d — Tiered Assembly

**Status:** Designed and locked (directional). Session 7. Validated against Cosmos Q J (MemGPT/Letta, Zep/Graphiti, MIRIX, Mem0, GRAVITY, ECoRAG, ClawVM, SPL evidence).

**Role in pipeline:** After Layer 3c returns ranked memories, Layer 3d assembles them into prompt-shaped context within the target agent's token budget. Hands off to Layer 3e (privacy gate) before Layer 4 dispatch.

**3-tier residency × 5-type schema (orthogonal dimensions):**

Every memory has TWO orthogonal attributes:

```
   TIER (Layer 3d residency status)        TYPE (memory schema #46)
   ────────────────────────────────         ─────────────────────────
   • HOT  — always in context               • Core
   • WARM — retrieved per query             • Procedural
   • COLD — deep storage, on demand only    • Semantic-system-of-record
                                            • Semantic-vocabulary
                                            • Episodic-provisional

   Typical mappings:
   • Core memory       → typically HOT
   • Semantic-vocab    → HOT if frequently used, else WARM
   • Procedural        → WARM (retrieved when applicable)
   • Semantic-SOR      → WARM (decisions retrieved per query)
   • Episodic          → WARM when recent → COLD with age
```

**Assembly flow per query (locked):**

```
   1. Layer 3c hands kage: ranked list of relevant memories
      (typed + provenance-tagged)

   2. Layer 3d allocates token budget for target tool:
      • Reserve output budget FIRST (first-class constraint)
      • Then allocate: HOT (deterministic) + WARM (Layer 3c output)
      • System prompt + user query/history fill remaining space

   3. Format per memory type (type-aware rendering, mandatory):
      • Decisions: "X (because Y, consequences Z)"
      • Episodic: with timestamps + structured event fields
      • Procedural: numbered step lists
      • Facts: with validity date ranges (Graphiti pattern)
      • Glossary: inline definitions on first reference

   4. Compose final ordered context:
      • HOT first (Core memory frames the rest)
      • WARM second (query-relevant, in rank order)
      • User query last

   5. Hand off to Layer 3e (privacy gate)
```

**Overflow strategy (locked) — CASCADE, not recursive summarization:**

When relevant memory > available budget, kage applies in order:

```
   Step 1: Top-K select by Layer 3c reranker score
   Step 2: Extractive compression of TAIL items (lower-ranked)
           with evidence-sufficiency check (ECoRAG pattern)
   Step 3: Only drop items that fail rank AND compression
           threshold

   Recursive summarization is EXPLICITLY REJECTED — Cosmos Q J
   evidence: MemGPT DMR 35.3% (recursive summarization) vs 93.4%
   (paging + retrieval). Compression beats truncation: ECoRAG
   on 1000 docs uses 659 tokens for 35.51 EM, vs full RAG at
   127,880 tokens with near-zero performance.
```

**Cross-tool budget normalization (locked) — multi-resolution rendering:**

HOT tier stays constant across target tools (kage's foundation is consistent). WARM tier degrades fidelity per target window size (ClawVM pattern):

```
   Target tool        WARM rendering level
   ─────────────────  ──────────────────────────────────────────
   Claude 200K        Level 1 — Full structured rendering
   Gemini 1M          Level 1 — Full structured rendering
   Qwen3 32K          Level 2-3 — Compressed structured / fields
   Heavy constraint   Level 4 — Pointer references ("memory:ep:X
                                available on demand")
```

**Type-aware rendering — empirically validated:**

GRAVITY benchmark evidence (Cosmos Q J): structured entity-event-topic anchors yield +5.7% on LoCoMo vs +1.3% for unstructured summary in same prompt slot — **net +4.4 percentage points from structure alone**. Validates kage's type-aware rendering as mandatory, not optional.

**Deferred to Stage 1 engineering:**

- Exact HOT budget percentage (starting heuristic: 15%, calibrate post-launch from real usage)
- Specific type-rendering templates (direction locked, format details deferred)
- Compression model for the cascade tail (local Qwen via Layer 4 router — Layer 4 design)

### Layer 3e — Privacy / Selective Disclosure

**Role in pipeline:** Final privacy gate between Layer 3d's assembled context and Layer 4's dispatch to external tools. If Layer 3b is the hard identity wall during retrieval, Layer 3e is the selective-disclosure gate during dispatch — same data may be safe to send to Claude but redacted before going to Perplexity. This is kage's broker function operationalized: kage knows everything locally; cloud tools see the minimum slice that answers the query.

**Four-stage pipeline:**

```
   ┌───────────────────────────────────────────────────────────┐
   │ STAGE 1 — Identity check (hard wall, inviolable)         │
   │   Defense-in-depth re-enforcement of Layer 3b.           │
   │   For each chunk: if c.identity ⊄ active.identity → drop │
   │   Should never fire in healthy operation; logged if it   │
   │   does (indicates upstream bug).                          │
   ├───────────────────────────────────────────────────────────┤
   │ STAGE 2 — Selective Disclosure / Minimization            │
   │   Input:  Layer 3d's assembled context                   │
   │   Output: Slice that fits per-tool budget                │
   │                                                           │
   │   Per-tool budget table (defaults, user-configurable):   │
   │     Claude       ~3500 tokens                            │
   │     Perplexity   ~2000 tokens                            │
   │     Gemini       ~2500 tokens                            │
   │     Local Qwen3  effectively unbounded                   │
   │     Unknown tool DENY (Stage 4)                          │
   │                                                           │
   │   Flow:                                                   │
   │     IF assembled ≤ budget → pass through unchanged       │
   │     ELSE → prune by LOWEST RELEVANCE first               │
   │              (Layer 3c RRF + reranker score)             │
   │              age = tie-breaker only                      │
   │              optionally summarize the dropped layer      │
   │                                                           │
   │   Stage 2 NEVER prunes Layer 5 storage — only the        │
   │   current dispatch slice. Old-but-relevant memories      │
   │   survive because Layer 3c's semantic retrieval ranks    │
   │   them high. Age-based pruning explicitly rejected.      │
   ├───────────────────────────────────────────────────────────┤
   │ STAGE 3 — Sensitivity scan (cascade detection)           │
   │   Tier A: Presidio + custom regex (~ms)                  │
   │     emails, SSNs, credit cards, API keys, IPs, phones,   │
   │     IBANs, common credentials                            │
   │   Tier B: Local NER (Granite/Qwen3) on remaining text    │
   │     nuanced entities (medical, names-in-context,         │
   │     organization-specific IDs)                           │
   │   Tier C: Local LLM-as-redactor (Qwen3-14B)              │
   │     fires only on uncertain spans OR high-sensitivity    │
   │     tool routes. Context-aware redaction + utility-      │
   │     preserving substitution.                             │
   │                                                           │
   │   Outputs:                                                │
   │     • Clean slice → proceed                              │
   │     • Redacted slice → proceed                           │
   │     • Hard-block (user-marked local-only or              │
   │       unredactable secret) → drop entire dispatch,       │
   │       notify user                                         │
   ├───────────────────────────────────────────────────────────┤
   │ STAGE 4 — Per-tool policy (4 outcomes, fail-closed)      │
   │   Lookup: policy[(target_tool, identity, project)]       │
   │                                                           │
   │   PERMIT   → dispatch as-is, silent, audit logged        │
   │   MODIFY   → first-class outcome (GiL/SMCP pattern):    │
   │              redact / substitute endpoint / clamp scope, │
   │              re-run Stages 2-3 on modified slice,        │
   │              dispatch if compliant, audit what changed   │
   │   ASK      → risk-adaptive confirmation (PrivWeb):       │
   │              modal for high-risk, peripheral for med-    │
   │              risk, silent for low-risk policy matches.   │
   │              Approval-fatigue mitigation: per-session    │
   │              "remember" + learned-policy promotion       │
   │              (N similar confirmations → propose entry)   │
   │   DENY     → drop, notify user, audit logged             │
   │                                                           │
   │   Default = DENY for unknown tools (fail-closed).        │
   │   Policy schema: declarative, versioned, signed          │
   │   (policy_version_hash binds to audit). JSON/Rego/Cedar  │
   │   choice deferred to Stage 1.                            │
   ├───────────────────────────────────────────────────────────┤
   │ AUDIT LOG — cross-cutting, hash-chained, signed, async  │
   │   Ed25519-signed records, SHA-256 per-identity hash     │
   │   chain (OAP pattern). Async write ~9ms — does not       │
   │   block dispatch latency. Hot index: SQLite WAL.         │
   │   Archival rollups daily/weekly.                         │
   │                                                           │
   │   Logged fields:                                          │
   │     • timestamp (UTC)                                    │
   │     • target_tool                                        │
   │     • active_identity, active_project                    │
   │     • original_query_hash (full query optional)          │
   │     • slice_summary (chunk IDs + relevance scores)       │
   │       OR slice hash (raw text not stored by default)     │
   │     • redactions_applied (count, types, locations)       │
   │     • minimization_rate (% of assembled context sent)    │
   │     • stage_4_decision (PERMIT/MODIFY/ASK/DENY)          │
   │     • policy_version_hash                                │
   │     • user_confirmation (if ASK fired)                   │
   │                                                           │
   │   Queryable:                                              │
   │     "what did kage send to Claude last week?"            │
   │     "which dispatches were modified vs. permitted?"      │
   │     "show all ASK prompts and my responses this month"   │
   │     "did anything get blocked, and why?"                 │
   │                                                           │
   │   Retention: indefinite for personal scale (forensic).   │
   └───────────────────────────────────────────────────────────┘
```

**Cosmos Q K validation (Session 8):** Six evidence-driven refinements integrated. Strongest mechanisms:
- HEMA: Compact+Vector at <3500 tokens reaches 87% QA accuracy vs. 41% raw — minimization is a real lever, not just a policy formality.
- Anonymous-by-Construction: LLM-redactor 0.99 recall + utility preserved — justifies Tier C in cascade.
- PIIBench: Presidio F1=0.14 — proves cascade (not Presidio-only) is necessary.
- GiL / SMCP: MODIFY as first-class outcome (not just PERMIT/DENY) — adopted.
- OAP: Ed25519 + SHA-256 hash chain, async ~9ms, decision signing ~10ms — concrete audit mechanism.
- PrivWeb / RTBAS: risk-adaptive confirmation reduces fatigue while maintaining safety (RTBAS: 0 attacks at 2% utility loss).

**Honest novelty framing:** Layer 3e's gate pattern (identity + minimization + sensitivity + policy + audit) is acknowledged prior art — enclawed (single-user hardened gateway), Secure MCP gateway guidance, SMCP protocol, Governance-in-the-Loop (GiL) all combine these. kage's novel claim is the **integration** at personal scale: local-first personal broker + minimization-first design + cross-vendor dispatch + integration with state-aware identity partition memory (the 4th differentiator). Pitch the integration; cite the components.

**Deferred to Stage 1 engineering:**
- Exact PII pattern library (Presidio version + custom rule set)
- Policy schema format choice (JSON DSL vs Rego vs Cedar)
- Per-tool default policy templates
- Confirmation UX rendering (which prompt format)
- Audit log query interface (CLI command shape)

### Layer 4 — Multi-Vendor Router

**Status:** SHIPPED — keyword task-class router (`kage ask --auto`, `router.py`) shipped in Cycle 18 (v0.18.0). NOTE: v1 is a keyword classifier, not the <15ms embedding classifier (#33/#62) this design describes — that divergence is intentional/deferred. (Historical: designed and locked, directional, Session 9.) Validated against Cosmos Q L (vLLM-SR / Workload-Router-Pool, RouteLLM, Johnson & Lee taxonomy, Select-then-Route, AAP/OAP, Claude Code permission empirical brittleness, SPL-flow chain pattern).

**Role in pipeline:** After Layer 3e produces a privacy-cleared, minimized context slice, Layer 4 selects WHICH model handles the query and dispatches. Decision boundary: Layer 3e decides WHAT goes out; Layer 4 decides WHERE it goes. Both must agree per the Design B contract (#64).

**Routing tuple — 3-dimensional:**

```
   target = (VENDOR, ACCOUNT, MODEL)
   
   Examples:
     (Claude,     NEU,      Opus)
     (Claude,     Personal, Sonnet)
     (Gemini,     NEU,      Pro)
     (Perplexity, Personal, Pro)
     (Local,      -,        Qwen3-14B-Q4)
   
   Account is FIRST-CLASS and INDEPENDENT of identity/
   project context (decision #61). Memory partition wall
   (Layer 3b) stays inviolable; the PAYER changes, the
   CONTEXT doesn't. Data protection is handled by Layer
   3e (minimization + sensitivity cascade), NOT by
   account-identity coupling.
```

**Six-class taxonomy with two-part class policy (decision #62):**

```
   CLASS         LOCAL/CLOUD BIAS    PREFERRED VENDOR (if cloud)
   ────────────  ──────────────────  ──────────────────────────
   chat          local first         Claude (Haiku/Sonnet ok)
   code          cloud-leaning v1    Claude (Sonnet, then Opus)
   reasoning     cloud-leaning v1    Claude (Opus on NEU)
   research      cloud               Perplexity (facts) / Claude
   multimodal    cloud               Gemini
   system-ctrl   LOCAL ONLY          n/a (hard rule)
   
   Model TIER is "best available on chosen account" (NEU=
   Opus when free; Personal=whatever's there). Per-class
   policy values are LEARNED over time via Layer 6's
   reputation table (decision #68); v1 starts static.
```

**Minimum-viable-model decision cascade (decision #63):**

```
   For every query:
     1. Classify (#62) — embedding classifier <15ms
     2. Try LOCAL first if class qualifies
          AND classifier confident
          AND local-reputation high enough
     3. Else CLOUD with best-available on chosen account
     4. If best-available fails capability bar: escalate
        within account (Personal: Haiku→Sonnet→Opus) OR
        fall to alternate account
   
   "Never over-route" (Opus for chat is slow even when
   free). "Never under-route" (Haiku for hard reasoning
   fails quality bar). RouterArena [8.1] finding:
   recognizing-cheaper-suffices is where most savings live.
```

**Layer 3e × Layer 4 contract — Design B (decision #64):**

```
   "Filter a ranked list" — not iterative loop:
   
     1. Layer 4 produces ranked candidate list per #63
     2. Layer 3e walks the list:
          - Stage 1 (identity) and Stage 2 (minimization)
            cached once
          - Stage 3 (sensitivity) and Stage 4 (policy)
            re-run per candidate (account-specific policy)
     3. Top survivor of the filtered list is dispatched
     4. Cycle limit: max 3 candidates before fail-closed
        ("no acceptable target found")
   
   Validated by vLLM-SR pattern [10.1]: "cache lookup
   occurs after safety checks but before model invocation."
   AAP [4.2]: "authorization must be evaluated at
   execution time."
```

**Safety Copilot — three-tier action gate (decision #65):**

```
   TIER 1 — Read-only / informational    → SILENT execution
            (list files, summarize, query)
   
   TIER 2 — Reversible state changes     → CONFIRM + UNDO PATH
            (rename file, save memory, draft email)
   
   TIER 3 — Irreversible / high blast    → FULL SAFETY BRIEFING
            (rm -rf, send email NOW, git push --force,
             execute curl, drop database, system settings)
   
   Tier 3 Safety Copilot pattern (Jarvis-style):
     1. State exactly what will happen, plain English
     2. Surface what could go wrong
     3. Walk precondition checklist
        (backup exists? working tree clean? remote pushed?)
     4. REFUSE if hard precondition unmet (no backup +
        irreversible op = aborting until satisfied or
        explicit override)
     5. Explicit typed confirmation (not just click)
     6. Optional 5-second cancel window
     7. Dry-run preview where feasible
   
   Justified by Claude Code empirical brittleness evidence
   [3.1, 3.2]: deny rules silently ignored, Cmd+Enter dual-
   action approval, sandbox bypasses, 851GB auto-yes
   subagent. Generic "are you sure?" is empirically broken.
```

**Cost ceiling — class-aware graduated cascade (decision #66):**

```
   Per-account budget tracking (NEU + Personal each
   tracked separately). 80% → peripheral warn. 100% OR
   per-query >3× expected → mitigation cascade, PATH
   SELECTED BY TASK CLASS:
   
   HIGH-importance classes (research / reasoning / code /
   multimodal):
     (a) CROSS-ACCOUNT FALLBACK first — same/comparable
         tier on alternate account (quality preserved)
     (b) If no alternate capacity:
         shape tools → compress prompts → downgrade model
     (c) TERMINATE as last resort
   
   LOW-importance classes (chat):
     (a) DOWNGRADE / MITIGATE first — cheaper model on
         same account (Opus → Sonnet → Haiku → local)
     (b) Only cross-account if downgrade insufficient
     (c) TERMINATE as last resort
   
   NON-CLOUD classes (system-ctrl):
     N/A — local-only, no cascade
   
   User informed peripherally at each step (Honesty).
   User override per query ("treat as HIGH" or "use Opus
   regardless"). Per-query smart routing (#62 + #63)
   handles routine optimization; cascade fires only under
   pressure.
   
   Validated by vLLM-SR concrete pattern [4.3]: >3×
   expected = trigger, graduated mitigation cascade.
```

**Failure cascade — explicit ordered chain (decision #67):**

```
   Per-class chain, user-configurable. Default heuristics:
   
   research:    NEU-Claude-Opus → NEU-Claude-Sonnet →
                Perplexity → Personal-Claude-Sonnet →
                Local-Qwen3
   reasoning:   NEU-Claude-Opus → NEU-Claude-Sonnet →
                Personal-Claude-Sonnet → Local-Qwen3
   code:        NEU-Claude-Sonnet → NEU-Claude-Opus →
                Personal-Claude-Sonnet → Local-Qwen3
   multimodal:  NEU-Gemini-Pro → NEU-Gemini-Flash →
                Personal-Gemini → Local (limited)
   chat:        Local-Qwen3 → NEU-Claude-Haiku →
                Personal-Claude-Haiku
   system-ctrl: Local-Qwen3 (no fallback — local-only)
   
   Failure handling:
     TRANSIENT (timeout, 5xx, rate-limit): retry same
       target N times, then fall through
     HARD (auth fail, content-policy block, account
       suspended): no retry, fall through immediately
   
   Layer 3e re-checks per fallback target (Design B #64).
   Notification policy: silent for transient retries,
   peripheral for cascade traversal, explicit interrupt
   for cascade exhaustion or content-policy block.
   
   Validated: SPL-flow [13.1] explicit Ollama → OpenRouter
   chain; vLLM-SR [10.1] multi-provider/multi-endpoint
   routing design.
```

**Local-to-cloud graduation — reputation table (decision #68):**

```
   kage tracks per (class, model, account) outcome
   counters + Bayesian confidence bounds (vLLM-SR [4.8]
   pattern). When local's confidence bound exceeds
   class-specific threshold, that class GRADUATES to
   local-default.
   
   Realistic expectations (Honesty Principle):
     Will Qwen3-14B-Q4 beat Opus on hard reasoning? NO.
     14B has a real capability ceiling regardless of
     fine-tuning. The local advantage is PERSONALIZATION
     (knows YOU), CONTEXT IMMEDIACY (memory is local),
     LATENCY (no round-trip), PRIVACY, and REPETITION.
   
   Expected graduation curve (end of year 1):
     ~60-70% of queries → local (chat, system-ctrl,
       code/simple, narrow specialized domains)
     ~30-40% of queries → cloud (research, hard reasoning,
       multimodal, complex code)
   
   This IS the broker function working as designed. NOT
   "local replaces cloud." Local and cloud each do their
   best work.
   
   Un-graduation: if local regresses on a class
   (distribution shift, regression), class returns to
   cloud-default. Honesty Principle — user informed.
   
   Confidence-Gated Learning principle (locked, deferred
   to Layer 6) is operationalized at the routing layer
   here. Layer 6 owns the learning loop; Layer 4 just
   consumes the reputation table.
```

**Novelty framing (decision #69) — integration is the novelty:**

```
   Acknowledged prior art (Cosmos Q L retrieval):
     • vLLM-SR / Workload-Router-Pool: gateway identity,
       per-decision policy, graduated mitigation cascade,
       signal-driven routing
     • RouteLLM: task-class routing with cost threshold
     • Johnson & Lee: discrete taxonomy + per-class policy
     • Select-then-Route: multi-dim taxonomy + cascade
     • AAP / OAP: JWT identity claim + execution-time
       authorization
     • Claude Code permission tiers (with documented
       empirical brittleness motivating Safety Copilot)
     • SPL-flow: explicit fallback chain pattern
   
   What's novel under Cosmos retrieval:
     Combining ALL of (multi-account routing within a
     single vendor + task-class minimum-viable + feedback-
     driven local graduation + pre-action Safety Copilot
     + per-account privacy/policy gate integration) in
     a unified LOCAL-FIRST PERSONAL BROKER. No single
     production or research system shown doing this.
   
   Direct quote from Cosmos Q L: "the most novel part of
   kage's combined approach would likely be the joint
   optimization across identity/account policy, task
   taxonomy, adaptive graduation, and safety-copilot UX
   in a single local-first runtime, with explicit
   fallback chains and per-account budgets."
   
   Stronger novelty signal than #1 differentiator (which
   has Bhatt et al. 2025 as academic ancestor). Layer 4's
   integration has no single ancestor.
   
   Honest pitch: "kage applies enterprise-gateway patterns
   to a personal-scale local broker, in a unified
   composition that shipped products and research papers
   address only piecewise. The novelty is the integration,
   not the components."
   
   Matches honest-framing precedent set by #53 and #60.
```

**Parked v1.5+ candidates (informed by Session 9 brainstorm):**

- Parallel local assist — local model gathers info / scouts references in parallel while cloud reasons on main thread
- Plan-and-execute pattern — heavy model produces plan; light/local model executes
- Cross-session optimization — kage learns "your side questions during research are usually chat-class" and routes proactively
- Context-aware downrouting — kage detects thread shift from heavy to light topic mid-session and downroutes next query before user asks

**Deferred to Stage 1 engineering:**

- Exact qualification criteria per class (heuristic v1; learned over time)
- Initial confidence thresholds
- Override UX (user forces tier higher for a specific query)
- Risk-tier classifier shape (rules vs LLM vs hybrid)
- Precondition checklist library per action type
- Per-class default chain configs (starting heuristics above; user-tunable)
- Token-vs-dollar accounting per account
- Reputation table schema and update frequency
- Graduation thresholds per class
- Cycle-limit behavior for Design B candidate ordering

### Layer 5 — Memory Storage

**Status:** Designed and locked (directional). Session 11. Validated against Cosmos Q M (Claude/ChatGPT opacity, MemX, vstash, Miteski "memory as metabolism," Foundation Agents survey, MIRIX typed schema, Letta/MemGPT, Cognee, Obsidian/Notion PKM patterns).

> **Note (#85 / #99):** the vector index is **ChromaDB** (derived). The 3b partition wall executes in **SQLite** (#99), NOT in Chroma — Chroma is a dumb, swappable vector index that searches over SQLite-filtered candidates. Markdown (5A) remains the source of truth (#84); one brain, one truth.

**Role in pipeline:** PERSISTENCE substrate. All layers above operate logically on memories; Layer 5 is where they physically live. The read path feeds Layer 3c; the write path is fed by Layer 3b ingest (#28).

**Three sub-store architecture (5A authoritative; 5B + 5C derived):**

```
   ~/.kage/
   ├── memory/                   ← 5A: CONTENT (source of truth)
   │   ├── core/
   │   ├── procedural/
   │   ├── semantic-sor/
   │   ├── semantic-vocab/
   │   └── episodic/
   │       └── 01HK..-session-9-router-lock.md
   ├── indexes/
   │   ├── kage.db               ← 5B: SQLite (metadata +
   │   │                           partition + FTS5 + audit +
   │   │                           schema version)
   │   └── chroma/               ← 5C: ChromaDB (vector index,
   │                               Granite 768d, derived)
   └── config/
       ├── accounts.toml         (Layer 4 #61)
       └── policies.toml         (Layer 3e #57)
```

**5A — CONTENT STORE (decision #70):**
- Markdown files, one per memory, YAML frontmatter for metadata
- Folder structure BY TYPE (5-type schema #46); partition (identities/projects/state) lives in frontmatter + SQLite index, NOT in folders (because memories belong to MULTIPLE projects/identities per #18)
- File naming: `<ulid>-<slug>.md` (ULID = time-sortable, globally unique)
- AUTHORITATIVE source of truth; everything else regenerable from these files
- Rationale: human-readable (inverts ChatGPT bio-tool opacity), git-trackable (free versioning), Agent-OS/Notion-compatible. Validated by Obsidian local-first pattern [6.1], Miteski "plain text as authoritative" [10.1]

**5B — SQLITE (decision #71):**
- Single file `kage.db`, stock SQLite (NOT libSQL — revisit at Layer 8 mesh), WAL mode
- Tables: `memories` (id, type, state, content_path, content_hash, timestamps, access_count, vitality_score, schema_version), `memory_projects` + `memory_identities` (many-to-many JOIN tables, NOT JSON arrays — indexed sub-ms partition filter at 100K), `memory_fts` (FTS5 BM25), `audit_log` (Ed25519 + SHA-256 hash chain per #57), `schema_version`
- Schema versioning + integrity checks (PRAGMA integrity_check on startup, content-hash verification, mismatch logs+alerts never silent overwrite) — vstash pattern [8.2]
- DERIVED from 5A; fully regenerable. Validated by MemX (FTS5 1100× speedup, <90ms at 100K) [7.1], vstash (20.9ms at 50K) [8.1]

**5C — VECTOR INDEX (decision #72; backend FAISS → ChromaDB per #85, Session 13):**
- ChromaDB collection for v1 (HNSW index; at personal scale ≤100K vectors quality is effectively exact; ~0.3-0.5GB at 100K×768d; revisit index tuning only beyond ~500K vectors, which personal scale won't hit for years)
- **Watch:** TurboVec (`RyanCodrai/turbovec`) — ARM NEON, 8× compression, online ingest. Not production-ready as of 2026-06-08 (Mac ARM #92, upsert bugs #89/#90). The ◦adapt-later principle (#85) keeps the swap path open: markdown source of truth survives any backend change. Evaluate when community confirms stability.
- Granite Embedding 311M R2, 768d (#50)
- Incremental add/delete via Chroma collection ops (upsert / delete by ID); full rebuild ONLY on embedding-model swap
- Persisted by Chroma under `~/.kage/indexes/chroma/`; loads at startup; written after async ingest batches
- docid→vectorid mapping in SQLite (5B)
- DERIVED from 5A; embedding model version recorded so kage knows when reindex is needed

**Memory budget (M5 Pro 24GB, at 100K memories):**
```
   Qwen3-14B Q4_K_M       ~10 GB
   Granite Embedding 311M  ~0.5-1 GB
   bge-reranker-v2-m3      ~0.5 GB
   ChromaDB (100K × 768d)  ~0.3-0.5 GB
   SQLite (metadata+FTS5)  ~0.1-0.5 GB
   OS + overhead           ~4-6 GB
   ─────────────────────────────────
   Total                   ~16-18 GB  → fits with headroom
```

**KV-cache compression watch — TurboQuant** (arXiv:2504.19874, Google Research): NOT a weight quantizer — operates on the KV cache at inference time, fully independent of and stackable with Q4_K_M weight quantization (different memory pools). At 3.5 bits/channel: quality-neutral at ~4.57× KV-cache compression. At 2.5 bits/channel: marginal degradation at ~6.4×. Evaluated quality-neutral across 4K–104K token contexts (LongBench + Needle-in-a-Haystack). KV cache scales linearly with context length — TurboQuant becomes increasingly load-bearing as kage's multi-session context grows. Ollama PR #15505 not yet merged as of 2026-06-08. **Passive watch item**: evaluate when running >32K context sessions or when multi-session context becomes a feature. Cosmos QN Part B confirmed: long-term trajectory is favorable, integration timeline open. *(Research finding 2026-06-08)*

**Read path:** SQLite pre-filter (project AND identity AND state → candidate docids; the partition WALL lives here, #99) → FTS5 BM25 + ChromaDB dense over the allowed candidates → RRF fusion → bge-reranker (Layer 3c) → fetch winning content from markdown (5A).

**Write path (#28 hybrid):** SYNC: write markdown (5A) → insert SQLite rows (5B) → return success. ASYNC: embed via Granite → add to ChromaDB (5C) → update FTS5 + docid map (5B). Crash-safe: if async fails, memory still findable via SQLite metadata + manual reindex.

**Retention (decision #73):**
- scoped/baseline (committed): NEVER auto-expire (echoes #58 — old-but-relevant must survive)
- pending: OPTIONAL flag-not-delete after N days (default OFF; parked #15.5; flag for review, never silent drop)
- Deletion: soft-delete to `~/.kage/memory/.trash/` with 30-day grace (Safety Copilot #65 Tier-2 undo path), then optional hard-purge. Audit log NEVER purged (#57 immutable)

**Three-mode support (decision #74):**
- `MemoryStore` interface (save/get/query/update/delete) — everything above Layer 5 talks through this; mode-agnostic
- v1 ships `LocalAdapter` ONLY (5A+5B+5C, fully local)
- `HybridAdapter` (Notion mirror) and `NotionCanonicalAdapter` DEFERRED entirely — parked on roadmap per #47
- Rationale: locking the INTERFACE now (cheap, per #22 "architect for 3 years") means adding Notion later = one new adapter, zero rework of locked layers. "Source of truth" is the only thing that varies across modes
- Cosmos Q M novelty finding: no system does true user-selectable tri-mode storage; kage's #47 is novel at productized level (deferred but architecturally preserved)

**Schema evolution (decision #75):**
- Schema version stamped in 5A frontmatter + 5B table
- Old memories readable FOREVER; additive changes use default-on-read (no migration)
- Structural changes use versioned idempotent migrations (vstash pattern), gated by Safety Copilot (#65 Tier-3: backup-verify before run)
- Markdown-source-of-truth makes migration safe: migrate authoritative files, regenerate SQLite+ChromaDB from them (no index/content drift). Git-trackable = reviewable diff + rollback
- Embedding model change → full ChromaDB reindex (per 5C)

**Novelty framing (decision #76):** Claude/ChatGPT/Gemini storage internals are OPAQUE (Cosmos Q M found no public substrate disclosure). kage's hybrid (files-authoritative + SQLite-index + ChromaDB-derived) matches MemX + vstash reference designs — the two closest production analogs. Honest framing per #53/#60/#69 precedent: the storage pattern is well-trodden; kage's contribution is the COMPOSITION (typed schema #46 + partition matrix #18 + tri-mode-ready interface + derived-index discipline) at personal scale. Tri-mode storage as user choice is the one genuinely novel element (Q M Q8).

**Deferred to Stage 1 engineering:**
- FTS5 tokenizer config + BM25 k1/b tuning (QuackIR [14.1] flags hard-coded defaults to plan around)
- Exact TTL / grace-window values (30 days heuristic)
- Migration framework / tooling choice + testing harness (fits Testing Protocol)
- Vitality-score-driven cold-memory archival (possible v2)
- All Notion adapter integration (v1.5+)

### Layers 6, 7

**Status:** SHIPPED — Layer 7 (MCP server out) in Cycle 6 (v0.6, `kage mcp serve`, 4 tools); Layer 6 (Learning) in Cycle 22 (v0.22.0, `kage learn`, ProTeGi prompt learning). (Historical: "not yet designed" as of Session 12.)

---

## 6 · SDLC + Process Decisions (locked)

### Build methodology — Shape Up
- ~2-week cycles
- Each cycle: pitch (problem + appetite + solution sketch) → build → retrospective
- Fixed time, variable scope (cut features, not extend cycles)
- **Stage 0 (planning) has no time pressure** — locked Session 4. Original "3-week build plan" deprioritized in favor of completeness. Shape Up cycles apply to Stage 1 only.

### Git workflow — GitHub Flow
- Branch per feature → PR → self-review or Claude-review → merge to `main`
- Even solo, write PR descriptions explaining what + why

### Documentation discipline
- **ADRs** (Architecture Decision Records) — one markdown file per significant decision in `docs/adr/`
- **Conventional Commits** — `feat:`, `fix:`, `chore:`, `docs:` etc.
- **README + ROADMAP + CHANGELOG** at repo root

### Release / operations
- Semantic versioning (start 0.1.0)
- GitHub Actions CI on every PR (lint + test) from PR #1
- Pre-commit hooks (auto-format + lint)

### Visual practice
- Mermaid disallowed (renderer-dependent); ASCII / Unicode box-drawing characters as default for diagrams in repo docs
- Style C: containment box for system + external column for outside actors
- Living architecture doc at `docs/architecture.md` updated session-to-session

---

## 7 · Strategic & Identity Decisions (locked)

| # | Decision | Date |
|---|---|---|
| 1 | Local model: Qwen3 14B Q4_K_M via Ollama | pre-session |
| 2 | Sandbox: Docker — **NOT BUILT (deferred).** No container isolation shipped. The risky surface (osascript/MCP arms) needs macOS host access and can't run in a Linux container; Docker would fragment the 3e trust boundary. Revisit when the code-executing agent loop lands — macOS-native (`sandbox-exec`/Seatbelt) is the likely fit over Docker. | pre-session |
| 3 | Cloud fallback: Claude Sonnet 4.6 | pre-session |
| 4 | OpenJarvis (Stanford SAIL) audited — verify Stanford provenance, Apache 2.0, 8 agents, highly active | Session 1 |
| 5 | kage framing: **personal context broker** (NOT "yet another personal AI") | Session 1 |
| 6 | Core differentiator: **context engine** (project-partitioned, identity-aware, dynamic retrieval). Routing is downstream, not upstream. | Session 1 |
| 7 | Repo strategy: **Fork OpenJarvis on GitHub as `kage`**, stay close to upstream | Session 1 |
| 8 | Dual goal: ship kage **AND** learn industry SDLC by doing it the way a real team would | Session 1 |
| 9 | Dual portfolio: own repo + upstream PRs to Stanford SAIL OJ | Session 1 |
| 10 | UX is NOT a defensible differentiator — restrict competitive comparison to core engine logic | Session 1 |
| 11 | Visual format: ASCII/Unicode flowcharts in repo docs (no Mermaid dependency) | Session 1 |
| 12 | Layer-by-layer planning workflow: each round = one layer, refine until locked | Session 1 |
| 13 | Stage 0 (now) = blueprint planning · Stage 1 (later) = implementation engineering | Session 1 |
| 14 | Internal agents architecture: Option C (hybrid — Librarian + opt-in Monitor inside, external via MCP) | Session 1 |
| 15 | Layer 3a: 4 signals, 6-level priority cascade (calendar event ranked between editor file path and terminal cwd; sticky is state not signal), bootstrap wizard, many-to-one identity model, 7 privacy principles | Session 1 | *(SUPERSEDED by #103: editor-file-path signal DROPPED → 3 signals / 5-level cascade; per-invocation in v0.)*
| 16 | Layer 3b save philosophy: **wall, not firehose** — nothing enters memory unless explicitly saved. Background scraping = opt-in v2 only. | Session 2, 2026-05-21 |
| 17 | Layer 3b write path: **2 flows only** — Flow 1 (direct save: CLI/voice/menu bar/hotkey) + Flow 2 (session inbox markdown-file batch review). | Session 2 |
| 18 | Layer 3b tag schema: `projects[]` (can be empty) + `identities[≥1]` + `state ∈ {scoped, baseline, pending}`. | Session 2 |
| 19 | Layer 3b filter logic: **hard identity wall** (inviolable) + **project state-aware spillover** — `scoped` returns on exact project match; `baseline` returns for matching identity; `pending` never returns. Cross-identity = Pattern C, v2. | Session 2 |
| 20 | Layer 3b save-time prompt: identities multi-select + state choice when project-empty + confirm/edit/discard. Defaults minimize prompting; expand only on ambiguity. | Session 2 |
| 21 | **Core Characteristics locked** — ten one-word characteristics define kage: Seamless, Transparent, Aware, Local, Silent, Broker, Adoptable, Controlled, Invisible, Modular. Operational definitions in dedicated section above. | Session 4, 2026-05-23 |
| 22 | **Six new operating principles locked** — (1) Transparency as core, (2) Awareness over control, (3) Options over suggestions everywhere, (4) Build for now / architect for 3 years out, (5) Complete over fast — 3-week plan deprioritized, push back on rushing, (6) Bold recommendation first. | Session 4 |
| 23 | **Stage 0 has no time pressure.** Original 3-week build plan deprioritized. Shape Up cycles apply to Stage 1 only. Real goal of build = becoming a better AI engineer through depth. | Session 4 |
| 24 | **Gemini Spark (Google I/O 2026) validates kage's moat.** Spark is cloud-only, Workspace-only, no local model, no identity partitioning. Most recent enterprise entrant does not threaten kage's wedge. | Session 4 |
| 25 | **MCP as distribution standard (Google I/O 2026).** Gemini Spark routes via MCP. Layer 7 (MCP server out) priority increases — may need to be earlier in cycle plan than originally placed. To revisit when designing Layer 7. | Session 4 |
| 26 | **Substrate decision: Option A-prime locked.** OJ remains kage's substrate (BaseAgent / AgentRegistry / FAISS+BM25 memory backends). kage adopts the **open AGENTS.md / SKILL.md spec** (cross-vendor, not Antigravity-proprietary) for agent definitions and writes a thin SKILL.md → OJ BaseAgent loader. **Antigravity 2.0 is REJECTED as substrate** — closed-source, Google-OAuth-gated, Gemini-3.5-Flash-only, ToS-restrictive, 92% free-tier cut in 5 months, 4 days old at audit with active stability issues. Antigravity remains an optional client surface (Stage 3+ maybe). Audit findings: `Antigravity's harness wins on authoring ergonomics ONLY — markdown vs Python subclass; loses on every other dimension that matters for kage (local-model story, memory pluggability, headless trigger, license, cost, stability). Authoring win is captured for free by reading the open AGENTS.md/SKILL.md spec ourselves.` | Session 4 |
| 27 | **Differentiator recalibrated (Cosmos Q2 finding).** The (project × identity) 2-D matrix abstraction is **NOT academically novel** — Bhatt et al. 2025 (Microsoft Research, arXiv:2509.14608) formalizes documents × entities as bipartite graph with bicliques for enterprise multi-user access control. kage cites this as ancestor. **kage's defensibility repositioned at three product/engineering novelty points:** (1) first-of-kind shipped personal-AI with state-aware identity partitioning, (2) three-state semantics (scoped/baseline/pending), (3) identity-as-cluster-of-accounts (many-to-one). Practical wedge (no shipped product does this at personal scale) still holds, validated by both repo audit and Gemini Spark gap. Research-paper path (personal-scale instantiation of enterprise abstractions) flagged as possible but deferred to post-v1.0. | Session 4 |
| 28 | **Ingest pipeline validated (Cosmos Q5 finding).** Hybrid sync-cheap / async-expensive ingest pipeline (decision in Section 5 Layer 3b) matches the "production compromise" pattern shipping systems converge on. ChatGPT's eager implicit extraction is explicitly REJECTED as anti-pattern (rejected item #31). One v2 consideration added: optional per-state TTL on `pending` memories (parked #15.5), inspired by GitHub Copilot Memory's 28-day expiry pattern adapted to kage's state machine. No structural changes to PROPOSED ingest pipeline. | Session 4 |
| 29 | **Identity & audience locked (Session 5, 2026-05-28).** (a) **Nested framing locked**: kage is a COMPLEMENT (identity / why) that takes the form of a MEDIATOR (role / what) operating as a BROKER (mechanism / how, v1). All three are true simultaneously. Use whichever level fits the conversation. (b) **Audience split locked**: Primary user = Chirag (daily-driven utility). Primary audience for the work (code/ADRs/docs) = engineers who'd want to extend kage. Secondary audience = research community for deferred paper paths. Reconciles Adoptable (Session 4) with Engineering Credential (May 25 brainstorm) — different surfaces of "adoption." | Session 5 |
| 30 | **7 new Locked Principles (Session 5)** — Blank Slate Boot, Adaptation, Honesty (TARS), Testing Protocol, Capability, Raising/Nurturing, Self-Discovery. Total of 13 Locked Principles now (6 from Session 4 + 7 from Session 5). One additional principle (Confidence-Gated Learning) **deferred** to Layer 6 design session. The earlier "Correction-Driven Personalization" framing (May 24 handoff) is **superseded** by the deferred Confidence-Gated Learning concept. | Session 5 |
| 31 | **Capability Principle 0.60 resolution (Session 5)** — the originally-locked "Confidence threshold for routing: 0.60" (pre-session notes) is rewritten as a v1 STARTING BASELINE / cold-start default. Not a fixed constraint. Post-launch calibration target: learned threshold per query type, per identity, from observed routing-outcome data. Consistent with Capability + Blank Slate Boot + Adaptation + Raising/Nurturing. Connects to deferred Consequence-Aware Routing research path. | Session 5 |
| 32 | **Learning recognized as cross-cutting concern (Session 5)** — learning has surfaced in 10 separate planning touchpoints (Layer 6 T1/T2/T3, Confidence-Gated Learning, Consequence-Aware Routing, Phased Learning Model, Librarian's taste capture, Personal STT Correction Learner, Overnight Dreaming Pass, Adaptation Principle, plus). All deferred to a dedicated Layer 6 design session that will unify them. **NOT yet promoted to "fourth differentiator"** — that elevation is deferred until Layer 6 is designed. Note as architectural priority. | Session 5 |
| 33 | **Layer 4 routing pattern locked (direction)** — **Pattern 5 (pre-classification)** as v1 default. kage decides which model BEFORE generating (sub-second classification), executes single round-trip, shows user a visible model badge. Pattern 2 (cached local fallback) explicitly **rejected** (jarring UX). Patterns 1 (speculative execution), 3 (streaming handoff), 4 (asynchronous escalation) deferred as v2+ candidates once data shows where friction lives. Detailed mechanics (classifier logic, confidence signal, cost-ceiling enforcement, failure-mode handling, audit log schema) deferred to Layer 4 design session. | Session 5 |
| 34 | **Distillation Harness added as major Layer 6 design candidate (Session 5)** — Chirag-proposed pattern: route per-query via Pattern 5, but ALSO run query on local even when escalating to cloud, store (query, local_resp, cloud_resp, feedback) pairs, run overnight LoRA fine-tune on accumulated pairs. Local quality rises over time → confidence threshold can rise → cloud usage falls. Strengthens "Learning as 4th differentiator" case but not yet promoting. Cosmos queries A/B/C/D queued (personal-scale distillation prior art, LoRA on Apple Silicon feasibility, privacy-preserving distillation, catastrophic forgetting mitigation). Privacy posture options under discussion: explicit-tag-only / cloud-routed-only / all-queries-opt-out — to be resolved at Layer 6 design. | Session 5 |
| 35 | **Tension #1 resolved (Session 5): Self-Discovery Principle compatible with Layer 3a Bootstrap Wizard.** Both items stay as-is. Refinement: Step 2 wording made explicit — auto-suggest identity groupings via domain heuristics, present findings, user confirms or reassigns; never ask from a blank slate. Pattern: auto-detect → present findings → user confirms. Satisfies Self-Discovery + Blank Slate Boot + Awareness over control + Options over suggestions simultaneously. | Session 5 |
| 36 | **Tension #2 resolved (Session 5): drop the 4-week number from Deployment Philosophy.** May 24 brainstorm doc proposed "Target: four weeks to a living, breathing system" for the 5 essential elements. This conflicts with locked "Complete over fast" (no arbitrary deadlines). **Resolution:** when integrating the May 24 Deployment Philosophy, DROP the 4-week number entirely. Keep the 5 essential elements as the v1.0 ship target. Map to "minimum 2 Shape Up cycles, possibly more — however many needed." Cycle boundaries are sacred; scope flexes; time and quality never. "Push back on rushing" applies whenever anyone suggests compressing scope or skipping rigor to hit a date. | Session 5 |
| 37 | **Briefer deferred to v1.5 (Session 5).** Briefer agent (daily PA-style briefing — calendar, email, project status) was a candidate for v1 essentials per the JARVIS framing. **Deferred to v1.5** with structural reason: Briefer depends on tool integrations (Calendar, Gmail, Teams, Meet) that don't exist in v1. Building Briefer before its dependencies is premature. v1 ships infrastructure-only essentials; v1.5 builds the role-playing agents once their tool substrates are in place. | Session 5 |
| 38 | **External tool relationship framing locked (Session 5).** kage's BROKER role with external tools: USE what exists, DON'T rebuild what's already free/good. MCP-first where supported (Claude Code, Cursor, emerging tools). Direct integration for tools without MCP (Perplexity API, Gemini, Cosmos). kage's job is DISCOVER → ROUTE → COORDINATE → not DUPLICATE. When new tools ship, kage evaluates (Adaptation Principle) and slots in if better. This is the BROKER level made operational; ties Free Tools Philosophy + Adaptation Principle + Awareness over control + Layer 4 routing + Layer 7 MCP exposure. | Session 5 |
| 39 | **Layer 6 REFRAMED — memory-layer learning, NOT weight-based distillation (Cosmos Q A/B/C/D convergence, Session 5).** Original "Distillation Harness with LoRA fine-tuning" approach is REJECTED for v1 and v2 based on: (a) Q B — Apple Silicon 24GB unified memory is high-risk for 14B QLoRA (PyTorch MPS 4GB tensor limit, near-capacity instability, no Unsloth-equivalent); (b) Q C — privacy is complex (DP budget management, LoRA rank-memorization tradeoff, StolenLoRA adapter extraction risk); (c) Q D — production personal-assistant systems (Cursor, Cognee, EMG-RAG, MIRIX) DO NOT fine-tune base weights; they encode personalization in memory/rules/RAG layers; (d) Q A — the technical pattern is well-trodden (Proxy-KD, Alpaca, Vicuna), no novelty to recover. **New approach**: multi-modal memory-layer learning — context exemplars + editable rules (Cursor pattern) + schema-grounded facts (Cognee pattern) + per-identity preference deltas + system-of-record isolation. LoRA path deferred to v3+ research only. | Session 5 |
| 40 | **Layer 4 router refinements (Cosmos Q E v2 informed, Session 5).** Pattern 5 (pre-classification) stays locked as v1 default. ADD: framework-style failure handling — structured exceptions per tool, timeout policies (skip/retry/extend), graceful degradation (cloud fail → local-teacher fallback per OJ pattern). ADD: per-identity / per-project default permission policies to reduce approval fatigue. Inherits OpenJarvis tool architecture (internal + direct API + MCP adapter) directly. | Session 5 |
| 41 | **Layer 7 MCP server out — priority CONFIRMED HIGH (Cosmos Q E v2).** Validates Session 4 #25. MCP is de-facto distribution standard in 2026 — adopted by Anthropic, OpenAI, Google DeepMind/Gemini, Microsoft Copilot Studio. ~8,060 valid MCP servers across 6 markets. kage publishes (project × identity)-partitioned memory as MCP server; signs server + registers only on verified registries (Anthropic official) to avoid the ~50% invalid-listing problem. | Session 5 |
| 42 | **Three industry gaps identified as kage differentiator opportunities (Cosmos Q E v2).** (1) Discovery / registry trust at scale — ~50% of MCP listings invalid; hosts don't verify. kage adds per-identity tool allowlists + signed verification + project-level scoping. (2) Approval fatigue — per-tool confirmation is brittle; auto-run modes risky. kage adds identity-aware default policies + Confidence-Gated Learning of approval patterns. (3) Non-uniform failure semantics — products lack shared cross-tool fallback standard; frameworks have it. kage inherits framework-grade resilience (retry/timeout/skip per tool category) as unified failure layer. All three: concrete differentiator surfaces beyond the engine-level novelties. | Session 5 |
| 43 | **OpenJarvis tool architecture inherited as direct substrate (Cosmos Q E v2 detailed).** OJ provides: 7 internal tool categories (reasoning/math/code execution/web search/file I/O/memory/inference delegation), direct API tools (Google/Tavily/Brave for web search), MCP adapter (external MCP server → Tool), TOML spec for tools/connectors/channels, EventBus for component plug-in, 25+ data sources, 32+ messaging channels, interchangeable memory backends, sensitive-data scanner, prompt-injection detection, SSRF allowlist validation, sandboxed code execution, scrubbing pipeline, trace eligibility controls, local-teacher fallback. **kage inherits all of this by forking OJ; extends with identity partitioning + state machine + memory-layer learning subsystem.** | Session 5 |
| 44 | **CoT preservation rule for any future context distillation (Cosmos Q A finding, Session 5).** If kage ever stores teacher responses as retrievable exemplars (Layer 6 memory-layer learning), MUST preserve full reasoning trace, not just final answer. Evidence: DistillGuard MATH-500 dropped 68.4→31.4 when CoT removed during distillation — >50% degradation from cutting reasoning. Layer 6 design constraint. | Session 5 |
| 45 | **Tension #4 resolved (Session 5): Blank Slate Boot Principle scope clarified.** Principle applies to kage's RUNTIME (Stage 1+), NOT to the planning AI sessions used during Stage 0 design. Planning sessions load CLAUDE.md / blueprint.md / memory entries by design — that's how they help design kage. kage's runtime is a different system and a different stage. Wording in §"Locked Principles" #7 updated to make scope explicit. No architectural change required. | Session 5 |
| 46 | **Five Memory Types locked for kage's memory schema (Session 5, Agent OS-validated).** Independent confirmation from Oleg Kupshukov's "Agent OS" handbook (the YouTube creator's solution to cross-AI context loss) that the right memory schema has five typed components. kage adopts the SAME structure as locked memory types, with kage automating the capture that Agent OS does manually: **(1) CORE memory** = always-in-context (project/identity overview, current state, "what NOT to do" prohibitions — Agent OS "Project Context"); **(2) PROCEDURAL memory** = how-to / workflow patterns (Agent OS "Workflow"); **(3) SEMANTIC system-of-record memory** = authoritative decisions including the constraint-encoding "Consequences" field that records what becomes FORBIDDEN by each decision (Agent OS "Decisions Log"); **(4) SEMANTIC vocabulary memory** = entity definitions, disambiguations (Agent OS "Glossary"); **(5) EPISODIC provisional memory** = observed patterns awaiting graduation to formal types via Confidence-Gated Learning principle (Agent OS "Working Insights"). All five composed with kage's existing (project × identity) partition matrix from Layer 3b. kage automates capture; user confirms/edits/discards (Awareness over Control + Confidence-Gated Learning). Structure is locked; engineering details deferred to Layer 5 (memory storage) + Layer 6 (learning) design sessions. | Session 5 |
| 47 | **Three-mode user support locked (Session 6, 2026-05-28). Agent OS coexistence strategy.** kage supports a continuum of inspection/storage modes: **Mode 1 — Pure kage local**: `~/.kage/memory/` markdown files; no external dependencies; privacy-first. **Mode 2 — Hybrid**: kage local + Notion mirror (read-mostly, optional write-back) for users who want inspection/sharing layer. **Mode 3 — Notion-canonical**: kage auto-maintains the user's existing Agent OS-style Notion pages via Notion MCP — kage adds automation on top of their existing setup. v1 ships Mode 1; Modes 2 and 3 added when Notion connector is wired (v1.5+). Strategic framing: kage doesn't compete with Notion; kage automates what Agent OS does manually. | Session 6 |
| 48 | **Consequences-field-as-detection-signal locked for Layer 6 design (Session 6).** kage's Confidence-Gated Learning must detect not just "we decided X" moments but the constraint-defining "and therefore Y is off-limits" moments. Linguistic signals to watch for: "we chose X, so don't propose Y anymore" · "X is our default. Other approaches off the table" · "X is the rule. Y was considered and rejected because Z" · "From now on, X — never Y." When detected, kage extracts a constraint field separately from the choice, storing as system-of-record SEMANTIC memory with both Decision and Consequences populated. Layer 6 design constraint: capture constraints, not just facts. Why: vector retrieval over text returns facts but not constraints; kage's memory needs to encode behavioral consequences for retrieval to be useful. | Session 6 |
| 49 | **Layer 3c (Hybrid Retrieval) FULLY LOCKED (Session 7).** Final v1 composition: BM25 (OJ substrate) + Granite Embedding 311M R2 at native 768d for dense (Apache 2.0, see #50) + FAISS for ANN index + LightRAG query-side dual-level keyword split (1 LLM call/query) + RRF score fusion (k=60) + bge-reranker-v2-m3 for re-ranking (Apache 2.0, see #51) + Graphify-style edge provenance tags (EXTRACTED/INFERRED/AMBIGUOUS) + hybrid sync/async ingest pipeline. Total memory budget: ~1.0-1.5GB for retrieval stack, fits comfortably alongside Qwen3-14B Q4_K_M on M5 Pro 24GB. All components Apache 2.0. Layer 3c is the first FULLY-LOCKED layer of kage's retrieval pipeline. | Session 7 |
| 50 | **Embedding model: Granite Embedding 311M R2 (replaces jina-embeddings-v3, Session 7).** Cosmos Q7 originally recommended jina-embeddings-v3 as default, but post-Cosmos license verification revealed jina-v3 is CC BY-NC 4.0 (non-commercial). Granite Embedding 311M R2 is Apache 2.0 (IBM Research), 311M params, 768d native, MTEB-v2 Retrieval Avg 65.2 (slightly higher than jina-v3 in the relevant comparison), 200+ languages. Trade-off: no Matryoshka truncation, but native 768d at MTEB 65.2 is already smaller than jina at 1024d and competitive on quality. License preservation outweighs the Matryoshka feature. | Session 7 |
| 51 | **Re-ranker: bge-reranker-v2-m3 (MemReranker not viable for v1, Session 7).** Cosmos Q3 originally recommended MemReranker-0.6B for agent memory, but post-Cosmos verification: (a) MemReranker-0.6B is NOT publicly downloadable — only available via Memos hosted API, which violates kage's local-first principle; (b) MemReranker-4B IS downloadable (Apache 2.0 confirmed) but bf16 weights are 8.83GB — too heavy alongside Qwen3-14B + Granite on 24GB unified memory; (c) jina-reranker-v3 is CC BY-NC, rejected for license reasons. Fall back to bge-reranker-v2-m3: Apache 2.0, ~500MB, ~4 MAP-point gap vs MemReranker-0.6B on agent-memory benchmarks but fits memory budget cleanly. **v1.5 upgrade paths flagged:** (a) if MemReranker-0.6B is released publicly (HF Discussions request pending), swap is trivial behind SentenceTransformer interface; (b) MemReranker-4B Q4-quantized (~2.5GB) is a v1.5/v2 engineering project once quality preservation is validated. **Constraint Reconsideration Trigger applies** (see #52): if quality demonstrably blocks v1 use cases, revisit. | Session 7 |
| 52 | **Constraint Reconsideration Trigger pattern locked (Session 7).** Safety net for the 4th differentiator's constraint encoding to prevent over-restriction failure mode. **The pattern:** every constraint encoded in Consequences MUST include the rationale's PREMISES (the "because Y" portion). When the Adaptation Principle detects a premise has materially changed (new tools available, scale shift, user behavior drift, new evidence), kage SURFACES the constraint for reconsideration — does NOT silently enforce. This makes constraint encoding a hypothesis-under-current-conditions, not a verdict. Specific operational rules: (a) every Consequences entry has WHY field; (b) periodic premise-validity checks (kage's background workers re-evaluate active constraints); (c) when reconsideration is triggered, kage surfaces with current evidence and asks user to confirm, modify, or revoke; (d) user can always force-reconsider via `kage reconsider <decision>` command. This reconciles Honesty + Adaptation + Confidence-Gated Learning + Awareness over Control simultaneously. | Session 7 |
| 53 | **4th Differentiator promoted (Session 7).** "Multi-modal memory layer with Confidence-Gated Learning, constraint encoding, and identity-aware retrieval" is added as differentiator #4 in §3. Composed of six locked elements (5 memory types #46, CGL principle, Consequences with Reconsideration Trigger #48 + #52, identity-aware retrieval Layer 3b, privacy-by-architecture, three-mode user support #47). Validated by absence-from-shipping-products across Cosmos Q1-Q5, Q7, Q E v2 + Agent OS audit. **Academic novelty NOT claimed** — Bhatt et al. 2025 (#27) is acknowledged ancestor for the matrix abstraction; the 4th differentiator's claim is product/engineering combination novelty at personal scale. Honest framing maintained. Cosmos Q F null retrieval doesn't disturb the case (tool failure, not novelty evidence). Research-paper-path #18.5 remains deferred post-v1.0 ship. | Session 7 |
| 54 | **Layer 3d 3-tier × 5-type orthogonal model locked (Session 7, Cosmos Q J-validated).** Every memory has TWO orthogonal attributes: TIER (HOT/WARM/COLD residency) and TYPE (Core/Procedural/Semantic-SOR/Semantic-Vocab/Episodic per #46). HOT is deterministic per (active_project, active_identity) — constant across queries for user-trust predictability. WARM is per-query, populated by Layer 3c output. COLD is invisible by default, retrieved only on explicit reference. Validated against Letta/MemGPT (3-tier), Zep/Graphiti (3-tier graph hierarchy), MIRIX (typed-without-tier — kage composes both), Mem0 (selective retrieval). | Session 7 |
| 55 | **Layer 3d overflow strategy: CASCADE (Session 7, Cosmos Q J-validated).** When relevant memory > available budget, kage applies in order: (1) top-K select by Layer 3c reranker score, (2) extractive compression of TAIL with evidence-sufficiency check (ECoRAG pattern), (3) only then drop. **Recursive summarization explicitly REJECTED** based on MemGPT DMR evidence (35.3% recursive summarization vs 93.4% paging+retrieval with GPT-4 Turbo). ECoRAG evidence: 1000 docs → 659 tokens with 35.51 EM, vs full RAG 127,880 tokens near-zero. | Session 7 |
| 56 | **Layer 3d multi-resolution rendering for cross-tool budget scaling (Session 7, Cosmos Q J-validated).** HOT tier stays CONSTANT across target tools (kage's foundation is consistent — user-trust property). WARM tier degrades fidelity per target window size (ClawVM pattern): Level 1 full structured (Claude 200K, Gemini 1M) → Level 2-3 compressed structured / structured fields (Qwen 32K) → Level 4 pointer references ("memory:ep:X available on demand") under heavy constraint. Per SPL `USING MODEL` clause and ClawVM multi-resolution representations. **Type-aware rendering** mandatory per all tiers, validated by GRAVITY +4.4 percentage point benchmark advantage over unstructured summary in same prompt slot. | Session 7 |
| 57 | **Layer 3e four-stage privacy gate locked (Session 8, Cosmos Q K-validated).** Pipeline: identity check (hard, defense-in-depth re-enforcement of Layer 3b) → selective disclosure / minimization (per-tool budget, relevance-pruned) → sensitivity scan (cascade: Presidio rules → local NER → local LLM-redactor only on uncertain/high-risk) → per-tool policy (4 outcomes: PERMIT / MODIFY / ASK / DENY, fail-closed default). Cross-cutting audit log: Ed25519-signed records, SHA-256 per-identity hash chain, async write ~9ms (OAP pattern), SQLite WAL hot index, queryable. Engineering details (PII library version, policy schema format JSON/Rego/Cedar, confirmation UX rendering) deferred to Stage 1. | Session 8 |
| 58 | **Relevance-first minimization in Stage 2 (NOT age-based, Session 8).** When over per-tool budget, Stage 2 prunes by LOWEST relevance first using Layer 3c's RRF + reranker scores. Age is tie-breaker only — never the primary cut. Storage (Layer 5) is NEVER pruned by Stage 2; only the current dispatch slice. Old-but-relevant memories survive because Layer 3c's semantic retrieval ranks them high regardless of age (e.g. "remember what we decided in March?" surfaces March memory via reranker score, not recency). HEMA's age-weighted pruning was a working-context heuristic, not appropriate for kage's persistent memory layer. | Session 8 |
| 59 | **Aggressive default budgets, user-configurable per-tool (Session 8).** Default per-tool minimization is aggressive (Claude ~3500, Perplexity ~2000, Gemini ~2500 tokens) — favors sending the minimum useful slice. User can raise per-tool ceiling at config time for specific tasks. Aligns with Privacy Goal (locked May 24): "nothing leaves unless explicitly routed." Validated by HEMA evidence (Compact+Vector at <3500 tokens reaches 87% QA accuracy vs 41% raw) — aggressive minimization is not a quality sacrifice when paired with two-channel design (summary + selective verbatim). | Session 8 |
| 60 | **Layer 3e novelty framing: integration, not invention (Session 8).** Acknowledged prior art for the 4-stage gate pattern: enclawed (single-user hardened gateway, ArXiv 2604), Secure MCP gateway guidance (Errico et al., 2511), SMCP protocol formalization, Governance-in-the-Loop (GiL, 2026). kage's novel claim is the INTEGRATION at personal scale: local-first personal broker + minimization-first design + cross-vendor dispatch + integration with state-aware identity partition memory (differentiator #4). Pitch the integration; cite the components. Honest framing maintained per #53 precedent. | Session 8 |
| 61 | **Layer 4 routing tuple: (VENDOR, ACCOUNT, MODEL) — account is first-class AND decoupled from identity/project (Session 9, Cosmos Q L-validated).** Account is independent of identity/project context; user can mix freely (e.g., personal project routed via NEU account). Identity/project wall (Layer 3b) stays inviolable; memory partition does not change based on account choice. Data protection is handled by Layer 3e (minimization + sensitivity cascade), NOT by account-identity coupling — account choice affects BILLING, not data exposure. Account is user-overridable per query/session. Default chain: local first if #63 qualifies → NEU cloud (free credits + best tier) → Personal cloud as overflow (possibly deprecated long-term). Audit log captures (memory_identity, account_used) pair; routine cross-billing does NOT interrupt — only meaningful events (budget thresholds, account failures, sensitivity blocks) trigger user notification. Mechanism: bearer-token / JWT identity claim per account [4.2, 4.4]. Layer 3e policy widens to 3-dim key (target_vendor, target_account, target_model). **Session 10 revisit (2026-06-01):** Default chain refined as PHASED. Phase 1 (v1 launch / training): NEU cloud → Personal cloud → Local (last resort); local runs in SHADOW for all queries (no shortcuts per Complete-over-fast) to build reputation; Testing Protocol rounds (locked Session 5 principle) feed reputation table per class alongside production shadow runs. Phase 2 (per-class graduation via #68): graduated classes → local first; ungraduated → cloud first. Phase 3 (mature steady state): ~60-70% local, ~30-40% cloud. Cost ~2× local compute during Phase 1 explicitly accepted by user — "no shortcuts" framing. | Session 9 → 10 |
| 62 | **Layer 4 pre-classification: small discrete six-class taxonomy + two-part per-class policy (Session 9, Cosmos Q L-validated).** Taxonomy: chat / code / reasoning / research / multimodal / system-ctrl. Class policy drives (a) LOCAL-vs-CLOUD bias and (b) preferred VENDOR within cloud (research → Perplexity, multimodal → Gemini, default → Claude). Model TIER is "best available on chosen account" (NEU=Opus, Personal=whatever's there), NOT class-derived — collapses unneeded complexity. Embedding classifier (mmBERT-class) at <15ms latency [5.5]. Per-class policy values are LEARNED over time via Layer 6 reputation table (see #68); v1 starts with static defaults. Auditable, version-controlled, testable. Validated by Johnson & Lee [11.1], Select-then-Route [12.1]; RouterArena [8.1] confirms discrete taxonomy + explicit policy avoids the "learned routers don't recognize cheaper-suffices" failure mode. **Session 10 revisit (2026-06-01):** Six classes confirmed (no "writing" / "creative" added — daily writing tasks slot into existing classes via classifier; over-segmentation explicitly rejected by user). Philosophy note added: in v1, LOCAL = memory management + system-control + graduated classes; CLOUD = reasoning lift. Within-cloud vendor preferences are config-driven and evolve via Adaptation Principle (locked Session 5) as new suppliers/models ship. | Session 9 → 10 |
| 63 | **Layer 4 routing principle: MINIMUM VIABLE MODEL (Session 9, Cosmos Q L-validated).** For every query, route to the LOWEST-TIER target meeting the task-class capability bar. Never over-route (Opus for chat is slow even when free). Never under-route (Haiku for hard reasoning fails the bar). Decision cascade per query: (1) classify per #62; (2) try LOCAL first if class qualifies, classifier confident, reputation table supports it; (3) else CLOUD with best-available on chosen account; (4) escalate within account if needed (Personal: Haiku→Sonnet→Opus) OR fall to alternate account. Mirrors Layer 3e's minimization at the data level (same broker philosophy, model-selection layer). Validated by RouterArena [8.1] finding that recognizing-when-smaller-models-suffice captures most router savings. Engineering specifics (qualification criteria, confidence thresholds, override UX) deferred to Stage 1. **Session 10 revisit (2026-06-01):** Cascade reframed as confidence-driven and PHASE-AWARE. Phase 1: step (2) try-local-first SKIPPED entirely because no class has graduated (local runs shadow per #61); queries proceed direct to cloud per phased chain. Phase 2+: step (2) fires per class IF AND ONLY IF reputation table confidence bound exceeds class-specific threshold (per #68). "Minimum viable" doesn't mean "always try local" — it means "use the lowest-tier target that has EARNED the right to handle this class." Same mechanism (#68 reputation table) gates which classes route local. Adaptation Principle: brand-new vendor/model targets also start in shadow until reputation accumulates. | Session 9 → 10 |
| 64 | **Layer 3e × Layer 4 contract: DESIGN B — filter a ranked list (Session 9, Cosmos Q L-validated).** Layer 4 produces a ranked candidate list (per #61-#63); Layer 3e walks the list and filters. Top survivor is dispatched. One pass, not iterative loop. Stages 1-2 of Layer 3e (identity check + minimization) run once and cache; Stages 3-4 (sensitivity + per-tool policy) re-run per candidate because same data routed via different (vendor, account, model) has different policies. Max 3 candidate iterations before fail-closed (kage reports "no acceptable target found"). Validated by vLLM-SR [10.1] pattern ("cache lookup occurs after safety checks but before model invocation") and AAP [4.4] ("authorization must be evaluated at execution time"). **Session 10 revisit (2026-06-01):** Terminology sharpened — SUPPLIER (Claude/Anthropic, Gemini/Google, Perplexity, OpenAI, Local/Ollama) ≠ MODEL (Opus/Sonnet/Haiku within a supplier) ≠ ACCOUNT (credentials/billing identity, e.g. NEU-Claude vs Personal-Claude). Routing tuple = (SUPPLIER, ACCOUNT, MODEL). Curated POOL of ~5-10 user-managed models across suppliers/accounts REPLACES the arbitrary "max 3 candidate iterations" cycle limit — pool size is the natural bound. New models added via Adaptation Principle (user confirms). Local trains by comparing against this specific pool, not "everything." Fail-closed message expanded to enumerate per-target reasons (Honesty Principle): which Stage blocked each candidate and why, plus options to override / adjust / cancel. | Session 9 → 10 |
| 65 | **Layer 4 Safety Copilot: 3-tier risk model with Jarvis-style briefing for Tier 3 (Session 9, Cosmos Q L-validated).** Three tiers based on blast radius: TIER 1 read-only/informational → silent execution; TIER 2 reversible state changes → confirm + undo path preserved; TIER 3 irreversible/high blast → full Safety Copilot briefing (state what will happen + surface what could go wrong + walk precondition checklist + REFUSE if hard precondition unmet + explicit typed confirmation + optional 5-second cancel window + dry-run preview where feasible). Reference: Jarvis briefing Tony before Extremis injection (Iron Man 3, Mark 45 era). User stays in command; kage covers diligence. Justified by Claude Code empirical brittleness evidence [3.1, 3.2]: deny rules silently ignored, Cmd+Enter dual-action approvals, 851GB auto-yes subagent — generic "are you sure?" is empirically broken. Connects to Complement framing, Honesty (TARS), Confidence-Gated Learning (Layer 6 deferred). Risk-tier classifier shape, precondition library, override UX deferred to Stage 1. **Session 10 revisit (2026-06-01):** Three tiers stay (no additions — covers the action space). Tier 3 definition sharpened to include irreversible-IN-EFFECT (broadcast actions, social impact like "send email to 50 recipients," expert-recoverable-but-user-irrecoverable like `git reset --hard`), not just technically-irreversible. New safety bias locked: ROUND UP WHEN UNCERTAIN — classifier low-confidence on tier assignment → assign HIGHER tier (better over-brief than miss). Supports user's "kage shouldn't miss anything" framing from Complement role. Classifier mechanism remains Stage 1 engineering; if Stage 1 finds insufficient reliability for the round-up-safe-floor, architecture revisit triggers (default-to-Tier-3-on-unknown is the safety net). | Session 9 → 10 |
| 66 | **Layer 4 cost ceiling: class-aware graduated mitigation cascade (Session 9, Cosmos Q L-validated).** Per-account budget tracking (NEU + Personal each separate). 80% → peripheral warn (no interrupt). 100% OR per-query >3× expected → mitigation cascade, PATH SELECTED BY TASK CLASS. HIGH-importance (research/reasoning/code/multimodal): (a) cross-account fallback first (preserve quality), (b) shape tools → compress → downgrade if no alternate capacity, (c) terminate as last resort. LOW-importance (chat): (a) downgrade/mitigate first (cheaper model same account), (b) only cross-account if downgrade insufficient, (c) terminate. NON-CLOUD (system-ctrl): no cascade (local-only). User informed peripherally at each step (Honesty). Per-query smart routing (#62 + #63) handles routine optimization without budget pressure — cascade fires only under actual pressure. Validated by vLLM-SR concrete pattern [4.3]. **Session 10 revisit (2026-06-01):** Three additions. (a) Threshold values (80% warn / 100% mitigation / >3× expected trigger) made USER-CONFIGURABLE with kage shipping sensible defaults — some users prefer stricter triggers. (b) Per-query HIGH-bump capability added — user can flag a specific chat-class query as HIGH-importance ("this email matters; treat as HIGH-class cascade") so cross-account fallback engages instead of downgrade; kage learns flag patterns over time (Layer 6). (c) TERMINATE behavior now offers LOCAL-ONLY COMPLETION as last response ("cloud budget exhausted; here's what local can do with this query") rather than dead-end stop — preserves user momentum. | Session 9 → 10 |
| 67 | **Layer 4 failure cascade: explicit ordered chain per class (Session 9, Cosmos Q L-validated).** Per-class fallback chain (user-configurable; starting heuristics: research = NEU-Opus → NEU-Sonnet → Perplexity → Personal-Sonnet → Local; chat = Local → NEU-Haiku → Personal-Haiku; system-ctrl = Local only). Failure types: TRANSIENT (timeout, 5xx, rate-limit) → retry same target N times then fall through; HARD (auth fail, content-policy block, account suspended) → no retry, fall through immediately. Layer 3e re-checks per fallback target (Design B #64). Notification: silent for transient retries, peripheral for cascade traversal, explicit interrupt for cascade exhaustion or content-policy block. Validated by SPL-flow [13.1] explicit Ollama → OpenRouter pattern and vLLM-SR [10.1] multi-provider routing design. Retry counts, content-policy recovery UX, idempotency guarantees deferred to Stage 1. **Session 10 revisit (2026-06-01):** Three additions. (a) Chains DRAWN FROM CURATED POOL (#64 Session 10 refinement) rather than hand-listed — when pool changes (new model added, deprecated model removed), chains update automatically; chain entries reference pool members by tag, not hard-coded supplier/account/model. (b) Transient retry count locked at N=2 default (user-configurable per chain). (c) Content-policy block (model REFUSES the query — not Layer 3e gate-blocked, but the model itself declines) now SURFACES TO USER WITH OPTIONS rather than auto-retrying — avoids silent vendor-shopping when a supplier has principled refusal; user gets context-aware choices (try alternate model? rephrase? cancel?). | Session 9 → 10 |
| 68 | **Layer 4 local-to-cloud graduation: reputation table + Bayesian confidence bounds (Session 9, Cosmos Q L-validated).** Per (class, model, account) outcome counters (successes/total) + Bayesian confidence bound [4.8]. When local's lower CI bound exceeds class-specific threshold, class GRADUATES to local-default. Realistic expectations (Honesty Principle): Qwen3-14B-Q4 will NOT beat Opus on hard reasoning (14B capability ceiling is real regardless of fine-tuning); local advantage is PERSONALIZATION + CONTEXT IMMEDIACY + LATENCY + PRIVACY + REPETITION. Expected end-of-year-1: ~60-70% queries → local (chat, system-ctrl, code/simple, narrow specialized), ~30-40% → cloud (research, hard reasoning, multimodal, complex code). THIS IS the broker function working as designed — NOT "local replaces cloud." Un-graduation: if local regresses on a class, returns to cloud-default with user notification (Honesty). Operationalizes Confidence-Gated Learning (locked principle, deferred to Layer 6); Layer 6 owns learning loop, Layer 4 consumes the table. Engineering specifics (success definition, schema, thresholds, distillation pipeline) deferred to Layer 6 design. **Session 10 revisit (2026-06-01):** Three previously-deferred items locked at SHAPE level (engineering specifics still Layer 6). (a) Success-definition SHAPE = weighted BLEND of user-acceptance signal + shadow-agreement signal (cloud-comparison during Phase 1+); exact weights deferred but blended-not-single is locked — avoids Layer 6 picking a weaker single-metric definition. (b) Graduation thresholds CLASS-SPECIFIC (not global) — chat might graduate at 85% confidence; code might require 95%; risky/system-ctrl classes get higher bars. (c) Un-graduation sensitivity = ROLLING-WINDOW N=20 with confidence drop trigger — smooth not jumpy; one bad query won't un-graduate a class, but sustained regression will. | Session 9 → 10 |
| 69 | **Layer 4 novelty framing: integration is the novelty (Session 9).** Acknowledged prior art (Cosmos Q L): vLLM-SR (gateway identity + per-decision policy + graduated mitigation), RouteLLM (task-class routing), Johnson & Lee (discrete taxonomy + per-class policy), Select-then-Route (multi-dim taxonomy + cascade), AAP/OAP (JWT identity + execution-time authorization), Claude Code permission tiers (with documented empirical brittleness motivating Safety Copilot), SPL-flow (explicit fallback chain). kage's novel claim is the UNIFIED COMPOSITION of (multi-account routing within single vendor + task-class minimum-viable + feedback-driven local graduation + pre-action Safety Copilot + per-account privacy/policy gate integration) in a local-first personal broker — no single production or research system shown doing all five. Direct Cosmos Q L quote: "the most novel part of kage's combined approach would likely be the joint optimization across identity/account policy, task taxonomy, adaptive graduation, and safety-copilot UX in a single local-first runtime, with explicit fallback chains and per-account budgets." Stronger novelty signal than #1 differentiator (Bhatt et al. 2025 ancestor); Layer 4 integration has no single ancestor. Honest pitch: "kage applies enterprise-gateway patterns to a personal-scale local broker, in a unified composition shipped products and research papers address only piecewise." Matches #53 and #60 honest-framing precedent. **Session 10 revisit (2026-06-01):** Two refinements. (a) HEDGED LANGUAGE until v1.0 ships — use "applies / proposes / composes" not "is first to / invented / pioneered"; the integration claim stays modest until working system exists as evidence. Avoids over-promising in pre-build phase. (b) Publication-strategy stub locked: README architecture section + blog post at v1.0 ship; arXiv preprint / conference submission deferred to research path #18.5. WHEN of novelty claim locked (v1.0 ship); form/venue stays light. | Session 9 → 10 |
| 70 | **Layer 5A content store: markdown files, one per memory, folder-by-type (Session 11, Cosmos Q M-validated).** Markdown + YAML frontmatter, one file per memory (Obsidian model, not append-only journal). Folder structure BY TYPE (5-type schema #46); partition (identities/projects/state) lives in frontmatter + SQLite index, NOT folders (memories belong to MULTIPLE projects/identities per #18). Filename `<ulid>-<slug>.md` (ULID time-sortable + unique). 5A is AUTHORITATIVE source of truth; 5B + 5C derived/regenerable. Rationale: human-readable (inverts ChatGPT bio-tool opacity — Q M [2.1] found 96% system-created, 28% GDPR-personal), git-trackable, Agent-OS/Notion-compatible. Validated by Obsidian local-first [6.1] + Miteski plain-text-authoritative [10.1]. | Session 11 |
| 71 | **Layer 5B SQLite store: single file, join-table partition, FTS5, audit, schema versioning (Session 11, Cosmos Q M-validated).** Single `kage.db`, STOCK SQLite (not libSQL — revisit at Layer 8 mesh), WAL mode. Tables: memories (metadata + lifecycle: timestamps, access_count, vitality_score, content_hash, schema_version), memory_projects + memory_identities (many-to-many JOIN tables not JSON arrays — indexed sub-ms partition filter at 100K), memory_fts (FTS5 BM25), audit_log (Ed25519+SHA-256 hash chain per #57), schema_version. Schema versioning + integrity checks (PRAGMA integrity_check on startup, content-hash verification, never silent overwrite) — vstash pattern [8.2]. DERIVED from 5A. Validated by MemX (FTS5 1100× speedup, <90ms at 100K) [7.1], vstash (20.9ms at 50K) [8.1]. | Session 11 |
| 72 | **Layer 5C FAISS vector index: IndexFlatIP exact search for v1 (Session 11, Cosmos Q M-validated).** FAISS IndexFlatIP (exact, zero accuracy loss at ≤100K; ~300MB at 100K×768d; upgrade to IVF/HNSW only beyond ~500K vectors — won't hit personal scale for years). Granite 311M R2 768d (#50). Incremental add/remove via IndexIDMap; full rebuild ONLY on embedding-model swap. Persist to vector.faiss, load at startup (<1s), checkpoint after async batches + shutdown. docid→vectorid map in SQLite. DERIVED from 5A; model version recorded for reindex trigger. Memory budget confirmed: full stack ~16-18GB on 24GB (Qwen3-14B 10GB + Granite + reranker + FAISS 0.3GB + SQLite + OS). Matches #49 budget math. | Session 11 |
| 73 | **Layer 5 retention: never-expire committed + flag-not-delete pending + soft-delete grace (Session 11).** scoped/baseline NEVER auto-expire (echoes #58 — old-but-relevant must survive; defeating this defeats the broker). pending: OPTIONAL flag-not-delete after N days (default OFF, parked #15.5; flag for review, never silent drop — Honesty + Awareness over Control). Deletion: soft-delete to ~/.kage/memory/.trash/ with 30-day grace (Safety Copilot #65 Tier-2 undo path) then optional hard-purge. Audit log NEVER purged (#57 immutable). Storage is not the constraint (100K memories < 1GB total). Exact TTL/grace values deferred to Stage 1. | Session 11 |
| 74 | **Layer 5 three-mode support: MemoryStore interface + LocalAdapter v1; Notion deferred (Session 11, Cosmos Q M-validated).** `MemoryStore` interface (save/get/query/update/delete) — everything above Layer 5 is mode-agnostic. v1 ships `LocalAdapter` ONLY (5A+5B+5C fully local). `HybridAdapter` (Notion mirror) + `NotionCanonicalAdapter` DEFERRED entirely, parked per #47. Rationale: locking the INTERFACE now is cheap insurance (per #22 architect-for-3-years) — adding Notion later = one new adapter, zero rework of locked layers; "source of truth" is the only thing that varies across modes. User chose local-first now, Notion only if industry requires later. Q M Q8 novelty: no system does user-selectable tri-mode storage; kage's #47 novel at productized level (architecturally preserved, deferred). | Session 11 |
| 75 | **Layer 5 schema evolution: forward-compatible reads + versioned idempotent migrations (Session 11, Cosmos Q M-validated).** Schema version stamped in 5A frontmatter + 5B table. Old memories readable FOREVER; additive changes use default-on-read (no migration). Structural changes use versioned idempotent migrations (vstash pattern [8.1]), gated by Safety Copilot (#65 Tier-3: backup-verify before run). Markdown-source-of-truth makes migration safe — migrate authoritative files, regenerate SQLite+FAISS (no index/content drift); git-trackable = reviewable diff + rollback. Embedding model change → full FAISS reindex (5C). Discipline: never silently drop data, never make old memories unreadable. Migration framework + testing harness deferred to Stage 1. | Session 11 |
| 76 | **Layer 5 novelty framing: composition is the contribution; tri-mode is the novel element (Session 11).** Claude/ChatGPT/Gemini storage internals OPAQUE (Cosmos Q M: no public substrate disclosure). kage's hybrid (files-authoritative + SQLite-index + FAISS-derived) matches MemX + vstash — the two closest production analogs. Honest framing per #53/#60/#69: storage pattern is well-trodden; kage's contribution is the COMPOSITION (typed schema #46 + partition matrix #18 + tri-mode-ready interface + derived-index discipline) at personal scale. Tri-mode storage as user choice (#47) is the one genuinely novel element per Q M Q8. | Session 11 |
| 77 | **Layer 1 permission model: ride macOS native rails + Safety Copilot on top (Session 12).** kage does NOT reinvent permissions. macOS TCC prompts for capabilities (Calendar/Camera/Mic/Screen/Full-Disk/Accessibility/Automation), Touch ID for sudo/sensitive actions, OAuth for cloud account content. kage's Safety Copilot (#65) layers on top for risky-action briefing. macOS = "CAN kage touch this?"; Safety Copilot = "SHOULD it, now?" Matches locked privacy principle #2. Detection ≠ access (corrects #15): kage reads account LABELS locally but needs per-account OAuth for real Gmail/Calendar access — Chrome being logged in grants nothing. | Session 12 |
| 78 | **Layer 1 CLI embodies the 10 characteristics from command one (Session 12).** Even v0 (zero intelligence) feels like kage because the interface carries the character. Installer-style transparent output: progress steps, inline `[y/N]` confirms, plain-language "what happened / what it touched", "✓ local" markers. Characteristic→behavior map locked (Transparent=show every step; Controlled=inline confirm before any action; Aware=report state; Local=mark what stays local; Broker=show routing; Adoptable=show next command; Modular=composes + inspectable). Transparent-vs-Silent tension resolved by CONTEXT: verbose on explicit commands, quiet as daemon (surfaces via status / peripheral notice). Engineering polish deferred to Stage 1. | Session 12 |
| 79 | **Layer 1 v1 scope is terminal-first (Session 12).** v1 Layer 1 = CLI + typed `okiro` + MCP-server-IN + terminal status/doctor/notices. Menu bar, global hotkey, voice/LiveKit, Übersicht HUD DEFERRED to v1.5 — each is a different front-end onto the same CLI core (build core once, wrap later; Modular characteristic). Matches "basic elements first" deployment philosophy + engineer-credential primary work-audience (CLI ergonomics = the credential). | Session 12 |
| 80 | **Layer 1 daemon sequencing: on-demand v0, daemon added when ambient features land (Session 12).** v0 = launch-on-demand (kage runs, answers, exits — simplest, debuggable, zero idle cost). Daemon added LATER when ambient features exist (Librarian, shadow runs, okiro morning briefing, Layer 3a watchers). Code architected so daemon drops in cleanly (per #22 architect-for-3-years). Long-term vision stays always-on; build sequences into it — a daemon only earns its keep once background work exists. Also sidesteps the launchd-daemon TCC wrinkle (manual grants + signing) since a terminal-launched process inherits Terminal's TCC identity. | Session 12 |
| 81 | **Substrate swap: extend Odysseus, retire OpenJarvis (Session 13).** kage's substrate is now PewDiePie's **Odysseus** (MIT) — *extended*, not forked; kage lives in its OWN repo as a headless engine. **Supersedes #7 (fork OJ), #4 (OJ audit → Odysseus audit), #26 (OJ + SKILL.md substrate), #43 (inherit OJ tool architecture → inherit Odysseus's: tool_execution + MCP gateway + opencode agent + `llm_call_with_fallback`).** OpenJarvis retired, kept only as a design reference (EventBus, scanners, local-teacher fallback). Full analysis: docs/odysseus-deep-dive.md + docs/odysseus-reconciliation.md. | Session 13 |
| 82 | **Interface: headless broker (Session 13).** kage = headless engine (CLI + `okiro` + MCP-server-OUT) in its own repo; Odysseus is a *consumed client/arm*, never kage's face. Preserves Silent/Invisible; keeps "my project" clean. Resolves the headless-vs-UI open question. | Session 13 |
| 83 | **Permissions + MCP-IN trust (Session 13).** #77 macOS-native model KEPT for local access (Odysseus web auth doesn't apply). MCP-server-IN trust boundary: external clients (Odysseus etc.) are localhost-only + token-authenticated + subject to partition (3b) + disclosure (3e), and **READ-ONLY by default** — they read kage's memory, cannot write. kage is the brain: writes are permission-gated, kage-authored (write-wall #16). | Session 13 |
| 84 | **Memory format: markdown source-of-truth confirmed vs Odysseus (Session 13).** Keep #70 markdown-file-per-memory as the ONE source of truth; ChromaDB + SQLite + hash-chain audit are DERIVED, rebuildable (not a second memory). Principle: **one brain, one truth** — Odysseus does NOT keep a competing store; it delegates memory reads to kage. Two synced stores rejected (drift/confusion). | Session 13 |
| 85 | **Retrieval/storage backend: FAISS → ChromaDB (Session 13).** Adopt **ChromaDB** as the derived vector index (Odysseus default + persistence + good-enough vector search; the 3b partition wall stays in **SQLite** per #99, NOT in Chroma) — **supersedes #72 (FAISS) and the 5C/FAISS portion of #49/#71.** **Granite Embedding 311M R2 (#50) stays the target** (swappable behind the derived index, benchmark-confirmed). kage's 3c smarts (RRF + bge-reranker-v2-m3 + LightRAG split, #49/#51) stay as a BUILD layer on top of Chroma. Adapt-later: swap the backend when something better appears; markdown truth survives. | Session 13 |
| 86 | **Routing ACCOUNT dimension built in v1 (Session 13).** Extend Odysseus's (vendor, model) dispatch to kage's (VENDOR, ACCOUNT, MODEL) tuple (#61) in v1 — unlocks per-account cost ceilings (#66) + per-account failure cascade (#67). | Session 13 |
| 87 | **Internal agents kept as kage's own (Session 13).** Librarian + opt-in Monitor remain kage's headless internal agents (tied to the partition/state machine Odysseus lacks); external/general agents (incl. Odysseus's workspace agent) via MCP (#14). Librarian's periodic run MAY be triggered by Odysseus's cron scheduler (reuse plumbing, keep logic). | Session 13 |
| 88 | **[NOT BUILT — deferred, see #2.]** ~~Agent sandbox built in v1 (Session 13).~~ (Original intent:) Build the Docker execution sandbox (#2) in v1 from the start — Odysseus ships an *unsandboxed* agent (its own admitted threat-model gap), so kage adds the containment it lacks; pairs with Safety Copilot (#65). (User chose security-first over phasing to v1.5.) | Session 13 |
| 89 | **Local serving: Ollama-direct, Cookbook optional (Session 13).** kage talks to a local OpenAI-compatible endpoint (Ollama) directly for its own inference (Qwen3 14B Q4, #1) — independent of whether Odysseus runs. Odysseus's Cookbook is an OPTIONAL model-management convenience, not a dependency. | Session 13 |
| 90 | **Portfolio + spec retarget (Session 13).** kage = its OWN repo (primary portfolio) + *opportunistic* upstream PRs to **Odysseus** for shared improvements (e.g. the sandbox, bug fixes) — never the moat (3a/3b/3e). **Supersedes #9** (PRs to OJ). **#26 SKILL.md/AGENTS.md loader DEFERRED** — use Odysseus's MCP + skills near-term; revisit only if cross-tool interop demands it. | Session 13 |
| 91 | **Layer 1 architecture: one headless engine, multiple surfaces (Session 14).** A single core engine loop; one-shot CLI, the interactive REPL, and MCP-server in/out are all thin SURFACES over it (Claude Code `queryLoop()` / `QueryEngine` pattern, ArXiv 2604.14228). Milestone-0 ships one-shot `init/test/status/doctor` over the engine; the interactive REPL is the NEXT surface (not deferred to v1.5). Odysseus provides NO CLI (it's a web app) → kage's entire interactive surface is kage's own design. Validates #79/#82. | Session 14 |
| 92 | **Layer 1 interactive REPL: dual-dispatch + slash-command control plane (Session 14).** `/`-prefixed input = deterministic, synchronous, non-LLM command (structured result, no token burn); everything else = NL → engine loop (OPENDEV pattern, ArXiv 2603.05344). v1 slash set: **/project /identity** (override Layer 3a active context — the wedge's control plane), **/model /account** (Layer 4 override), **/mcp /recall** (manage MCP in/out; query memory inline), **/help /clear /compact /status** (session + discoverability). Deterministic commands are directly unit-testable (Testing Protocol #30). | Session 14 |
| 93 | **Layer 1 context bar: Aware + Transparent made visible (Session 14).** Persistent bar in the interactive session shows: **active project · identity** (Layer 3a — the wedge visible), **model · account** (Layer 4 routing transparency), **tokens · cost** (running totals, persisted across `--continue`), and a **local/cloud + disclosure marker** (✓local per #78 + what Layer 3e is sending). Makes broker state legible without a GUI. | Session 14 |
| 94 | **Layer 1 session persistence: append-only JSONL transcripts, replay-resume, separate from memory (Session 14).** Each session logged as append-only JSONL (one turn / tool-call per line); `kage --continue` replays the transcript to resume. Transcripts live separately (`~/.kage/sessions/`) from the durable markdown memory (#70/#84) — ephemeral chat ≠ curated facts; select bits promoted into memory via the save-wall (#16). Do NOT auto-restore permissions on resume (#65 safety). Doubles as the record/replay test fixture for Testing Protocol #30 / `kage test`. Pattern from Claude Code (ArXiv 2604.14228). | Session 14 |
| 95 | **Layer 1 milestone-0 command set LOCKED (Session 14).** Four one-shot commands as the testable baseline: `init` / `test` / `status` / `doctor`, all over the engine (#91). store/retrieve/route stay INTERNAL functions driven by the test suite; `remember` / `recall` / `ask` exposed at milestone-1 (the human-review step of the Testing Protocol #30); `okiro` = one-line stub in v0. Finalizes the Session-12 narrowing. | Session 14 |
| 96 | **Layer 1 `kage init` scope at milestone-0 (Session 14).** init = minimal scaffold + transparent report: create `~/.kage/` (config, memory dirs by type, `sessions/`, indexes for SQLite + Chroma), probe the environment, and report what it set up with "✓ local" markers (#78 installer-style character). The identity-grouping / project-pinning bootstrap wizard (Layer 3a #15/#35) is DEFERRED until Layer 3a lands — keeps milestone-0 a clean testable baseline. | Session 14 |
| 97 | **Layer 1 status / doctor shape (Session 14).** `kage status` (state snapshot, Aware/Transparent) reports: **active project · identity** (3a), **memory stats** (counts by type #46 + partition), **routing config + connected MCP servers** (Layer 4). `kage doctor` (health + actionable fixes — brew/flutter-doctor convention) checks: **macOS TCC permissions** (granted vs missing + grant command, #77), **MCP reachability + disk**, **config + schema integrity** (markdown↔index content-hash consistency #71), **local stack reachable** (Ollama, Chroma, SQLite, Granite embedding + reranker). Field-level output deferred to Stage 1. | Session 14 |
| 98 | **`kage test` harness design (Session 14).** Local-vs-cloud benchmark answering "is local (Qwen3-14B) good enough per task class?" — data sets graduation thresholds (#68), not guesses (test-first principle). Per case: run the SAME input through kage's internal pipeline on LOCAL (Qwen3/Ollama) and CLOUD, score per judging method. Case schema: `{id, class (#62), prompt, context[], judge, reference?, why}`. **Judging = BLEND** — automated (shadow-agreement / LLM-judge) on every case + human spot-check on a sample (Testing Protocol #30 + #68 blended signal); Odysseus **Compare mode** reusable as the human-review UI. **Metrics v1 = quality (headline) + privacy (% stayed local)**; latency + cost deferred (cheap to add — both models already run per case). **First classes = chat (likely graduates local) + reasoning (likely stays cloud)** — a contrasting pair to validate the methodology before expanding. Chirag authors the actual cases. **Refinement (Session 14):** `kage test` runs a SUITE (many cases/class, easy→hard) so the DISTRIBUTION sets thresholds — not one case; grading is DIRECTIONAL (rubric / shadow-agreement / human spot-check), never exact-match. v0/milestone-0 ships a small SEED suite to validate the methodology; scaling to ~1000 cases stored in a **markdown corpus kage reads directly** (which ALSO exercises its file-access path, echoing markdown-memory #70) is explicitly POST-v0. Output seeds the #68 reputation table. | Session 14 |
| 99 | **Partition wall executes in SQLite, not the vector store (Session 14, audit C2).** Resolves the #71↔#85 conflict the fresh-eyes audit caught: the identity/project/state filter (the moat invariant) runs as the **SQLite pre-filter** (#71) producing candidate IDs; the vector store (ChromaDB) searches only that allowed set and stays a DUMB, swappable index. **Corrects #85's rationale** — Chroma is adopted for substrate-default + persistence + good-enough vector search, NOT for native metadata filtering. Why: the "never-leaks" identity wall is most auditable/unit-testable as plain SQL, and a filter-unaware vector store preserves swappability (adapt-later). | Session 14 |
| 100 | **Audit log trimmed to plain append-only for v1 (Session 14, audit S4; amends #57/#71).** v1 ships a plain, queryable, append-only audit log (satisfies Transparent). The Ed25519 signatures + SHA-256 per-identity hash chain are DEMOTED to a documented v2 item, triggered only if multi-device/shared use ever happens. Rationale: single-user local = no tamper adversary; crypto tamper-evidence defends a threat that doesn't exist in v1. Design + rationale preserved as a future showcase — don't build now (complete-over-fast). | Session 14 |
| 101 | **3e sensitivity cascade trimmed for v1 (Session 14, audit S5; amends #57 Stage 3).** v1 ships **Tier A only** (Presidio/regex — emails, keys, cards, etc.). Tier B (local NER) + Tier C (local 14B-redactor) are DEMOTED to conditional, switched on only if `kage test` privacy metrics show real leakage. Rationale: the save-wall (#16) already curates everything in memory, so the un-curated-PII premise (imported from enterprise RAG) is weak; don't run a 14B pass on the dispatch hot path until data justifies it. | Session 14 |
| 102 | **`kage test` staged + shadow-all confirmed (Session 14, audit S6/M4; refines #95/#98, #61).** S6: milestone-0 `kage test` = **raw-model** local-vs-cloud on the seed cases (Qwen3 vs Claude; NO kage pipeline yet — explicitly does NOT exercise the moat). The full-pipeline benchmark + smoke + invariant + integration tests come online incrementally as Layers 3a-3e/4 get built (later milestones); `kage test` grows with the system. M4: **shadow-ALL queries CONFIRMED** (kept over the shadow-sample alternative) — the ~2× local compute on 24GB is explicitly accepted per #61 Session-10 ("no shortcuts"). | Session 14 |
| 103 | **Layer 3a refined + 3a/3b promoted to FULL LOCK (Session 14, audit S1/S2/S3).** S2: the **editor-file-path signal is DROPPED from v1** (revisit post-v1 — it needs a plugin + likely the daemon); v1 cascade = explicit flag → active calendar event → terminal cwd → sticky-last-active → fallback (3 live signals). S3: **3a resolves the cascade PER-INVOCATION in v0** (re-derived each command; no watcher) — "reactive watching / auto-flip" reserved for the daemon era (#80); user-visible behavior unchanged. S1: with these closed, **Layers 3a and 3b are now FULLY LOCKED** (no longer "directional"), clearing the build-moat-first path. | Session 14 |
| 104 | **PIVOT — ship a thin v0.1 slice FIRST; blueprint = roadmap (Session 14, after the adversarial red-team).** Verdict that triggered it: 14 sessions + 103 decisions + 0 code = the planning had become the procrastination. Decision: STOP locking, BUILD. **v0.1 = standalone local CLI** — `init` / `remember` / `recall` / `status` / `doctor` + recall→Claude (clipboard); markdown-SoT (#70) + SQLite FTS5/BM25 (#71); **project tags only**. DEFERRED until daily use justifies them: identity dimension, ChromaDB/semantic search, Layer 3e, Layer 4 routing / local Qwen, agents, sandbox, daemon, MCP, REPL, the benchmark corpus, **and Odysseus** (v0.1 is standalone — doesn't need the substrate yet). Pitch → `docs/cycle-1-thin-slice.md`. **Two intentional deviations:** (a) `remember`/`recall` brought INTO v0.1 (vs #95's milestone-1) — they're the actual value; (b) v0.1 `kage test` = unit + invariant tests, NOT the #102 local-vs-cloud benchmark (no routing / local model in v0.1). Rationale: project-changing surprises come from reality, not planning; build the stable core, defer the volatile/moat, let usage decide. Full blueprint stays the roadmap; moat added when earned. | Session 14 |

---

## 8 · Open Questions / Pending Layers

### Pending — to be designed in subsequent sessions

1. ✓ **Layer 3c — Hybrid retrieval shape** — LOCKED Session 7 (#49-52)
2. ✓ **Layer 3d — Tiered assembly shape** — LOCKED Session 7 (#54-56)
3. ✓ **Layer 3e — Privacy / disclosure mechanics** — LOCKED Session 8 (#57-60)
4. ✓ **Layer 4 — Multi-vendor router** — LOCKED Session 9 (#61-69)
5. ✓ **Layer 5 — Memory storage** — LOCKED Session 11 (#70-76)
6. ✓ **Layer 6 — Learning** — SHIPPED Cycle 22 (v0.22.0, `kage learn`, ProTeGi); extended by Librarian EPM (Cycle 24) + CTM (Cycle 25)
7. ✓ **Layer 7 — MCP server out** — SHIPPED Cycle 6 (v0.6, `kage mcp serve`, 4 tools)
8. ✓ **Layer 1 — Trigger / Interface** — DESIGNED Session 14 (#77-80 + #91-98: engine-surfaces, REPL + slash, context bar, JSONL persistence, milestone-0 init/test/status/doctor, status/doctor shape, kage test harness). Supersedes the detailed Layer-1 open items below. Remaining: Chirag authors the kage test seed cases, then fully locked.
9. ✓ **Layer 2 — Helper agents** — SHIPPED as three ADK agents: Scout (Cycle 14), Librarian (Cycle 15), Monitor (Cycle 16)

### Pending — cross-cutting

- Cycle 1 pitch (what's the first shippable scope)
- Repo strategy detail: how to organize `src/` to keep kage code separable from upstream OJ for clean sync
- Engagement plan with OJ team (lurk Discord, plan upstream PRs)
- Eval / testing strategy (per-layer, per-agent)
- **Ingest pipeline philosophy** — direction proposed (hybrid sync/async); sync/async split awaiting final tweaks
- **Implicit session context capture** — kage's wall-save (#16) means the implicit reasoning thread mid-session (WHY decisions were made, conversational texture, casual mentions that shaped interpretation) never enters memory because the user is in flow. Session inbox (Flow 2) partially addresses this but depends on end-of-session review that often doesn't happen. Open question: how does kage capture implicit session reasoning, not just explicit saves? Is this the Librarian's job? Does it require a lightweight observation mode that flags "this looks like a decision being made" without full scraping? Note: not a new layer — a refinement question for Layer 3b and the Librarian's responsibilities. Does not block current blueprint progress. *(Research finding 2026-06-08)*

### Open Design Surface — Permission Broker (2026-06-08)

kage as permission mediator when installing a new AI tool. Every tool today creates its own silo (`~/.claude/`, `~/.codex/`, `~/.gemini/`, Cursor SQLite) with its own permissions, settings, and memory. None talk to each other. Installing a new tool means starting from zero and re-granting permissions blindly.

**The design:**
kage intercepts when a new AI tool is installed and acts as a permission mediator:

```
   1. Compare new tool's requested permissions against existing
      canonical baseline (what Claude Code already has approved)
   2. Surface SHARED permissions — "these map directly from Claude
      Code, port them over?" (approve all or review one by one)
   3. Surface NEW permissions — user approves or rejects each
      explicitly; nothing assumed
   4. Write tool-specific permission file in that tool's native
      format
```

**Key principle:** kage assumes nothing. User sees everything, decides everything.

**Cosmos QN Part C validation (2026-06-08):** No existing system does all four simultaneously. MCP security literature (ACM TOSEM 2026, arXiv:2511) explicitly calls for the "missing layer" kage proposes: explicit revocation semantics, signed policy descriptors, centralized validation, inline policy enforcement. MemPalace (April 2026) does cross-tool MEMORY brokerage but not permissions. No prior art for the permission-specific surface found.

**Key empirical signal:** Claude Code users approve ~93% of permission prompts; auto-approve rates rise from ~20% to >40% over sessions (approval fatigue documented). The Permission Broker solves this by contextualizing: "shared from Claude Code" vs "new permission you haven't approved before" — users make informed decisions rather than habituated approvals.

**Characteristics served:** Transparent + Controlled + Broker + Seamless — 4 of 10 simultaneously.

**Relationship to existing layers:** Not Layer 3e (selective disclosure of MEMORY) but a parallel surface — selective disclosure of CAPABILITIES. Sits above the tool layer, below the user. Not a Stage 1 blocker; should inform tool-registration architecture from the start so retrofitting isn't necessary.

**Status:** Design surface identified. Cosmos research confirms novelty. No design session yet. Add to Layer 6/7 design agenda.

### Pending — Cosmos research (to be initiated)

**Status as of Session 5 (2026-05-28):** Q1, Q2, Q5 delivered + integrated. Q3, Q4, Q7 delivered + processed (stage for Layer 3c lock). Q6 not yet run. Plus 4 new Layer-6 distillation queries (A/B/C/D) added Session 5.

Original questions identified during Session 3:

1. ✓ **Personal AI memory layer benchmarks 2025-2026** — DELIVERED, integrated (validates Layer 3c)
2. ✓ **Multi-tenant / partitioned RAG literature 2024-2026** — DELIVERED, integrated (decision #27 recalibration)
3. ✓ **Cross-encoder re-rankers for personal AI 2025-2026** — DELIVERED, staged (overturned reranker pick → MemReranker)
4. ✓ **Beyond RRF: score fusion methods 2024-2026** — DELIVERED, staged (RRF validated, no change)
5. ✓ **Lazy vs. eager extraction in production agent memory** — DELIVERED, integrated (decision #28)
6. ⏳ **Ingest pipeline cost on consumer hardware** — NOT YET RUN (lower priority)
7. ✓ **Embedding models for personal-scale local AI** (NEW Q7) — DELIVERED, staged (jina-embeddings-v3 pick)

Session-5 additions (Layer 6 distillation harness):

A. ⏳ **Personal-scale knowledge distillation prior art** — does any existing system distill from cloud LLM to local LLM on a single user's data? Novelty assessment.
B. ⏳ **LoRA fine-tuning on Apple Silicon (M-series) 2024-2026** — practical feasibility for Qwen3-14B-Q4 on 24GB unified memory. Tooling, timing, quality.
C. ⏳ **Privacy-preserving distillation patterns 2024-2026** — DP-SGD on LoRA, selective distillation, memorization risks, mitigations.
D. ⏳ **Catastrophic forgetting in personalized LoRA 2024-2026** — rehearsal strategies, modular adapters, evaluation methodology.

Research-session additions (2026-06-08):

8. ⏳ **Miso One voice output engine** — Miso Labs 8B open model, 110ms latency, persona switching (Friend/Therapist/YouTuber/Teacher), LiveKit/WebRTC pipeline. Local deployment on M5 Pro? Memory footprint alongside Qwen3 14B? Comparison with Piper TTS for real-time voice output. Decision gate: run before committing to voice output engine choice.

N. ✓ **Combined query — TurboVec + TurboQuant + Cross-tool portability + Permission Broker** — DELIVERED and integrated 2026-06-08. Full 14-point query (Parts A/B/C). Key findings:
   - **Part A (TurboVec):** No primary evidence retrieved — Cosmos could not find repo/issue data. All 5 questions remain open. Watch list only.
   - **Part B (TurboQuant):** Strong findings. Quality-neutral at 3.5 bits/channel (4.57× compression), 4K–104K context validated. Ollama PR #15505 timeline — no evidence. Follow-on work (eOptShrinkQ) at 2.22 bits near-lossless. Long-term trajectory favorable as context windows grow.
   - **Part C (Cross-tool + Permission Broker):** Permission Broker confirmed as "missing layer" in MCP security literature. Config fragmentation is real and evidenced. AGENTS.md at 60K+ repos (–28.64% runtime, –16.58% output tokens). MemPalace = memory only, not permissions. No prior system does permission brokerage across multiple AI tools. Approval fatigue (~93% approve rate) empirically documented. Findings integrated into Permission Broker design surface above.

---

## 9 · Parked / Deferred Decisions

Items deliberately set aside — either deferred to a later cycle, conditional on outcomes, or awaiting external signals.

### Deferred to v2 (after v1.0 ships)

| # | Item | Notes |
|---|---|---|
| 1 | Pattern B — Unified per-identity aggregation (4 accounts → 2 views) | v1 design accommodates the shape |
| 2 | Pattern C — Smart cross-identity search | v1 search API takes scope parameter |
| 3 | Pattern D — Deeper OS signals (Chrome profile, Mail.app, Focus mode) | v1 signal sources are pluggable |
| 4 | Pattern E — Account-aware writes with confirmation | v1 has trivial confirmation gate in place |
| 5 | Voice modality (Wispr Flow integration as kage input) | text-first in v1 |
| 6 | Multi-device / hub-and-spoke (mobile thin-clients) | single-device M5 Pro for v1 |
| 7 | Observational learning (screen/IDE watch) | opt-in only, deferred for privacy |
| 8 | Learning Tier 2 — DSPy programmatic optimization | v1 is T1 prompt-only |
| 9 | Skill marketplace integration (OJ's agentskills.io) | not core to context engine |
| 10 | Additional MCP connectors beyond Google (Notion, GitHub, etc.) | Google-only in v1 |
| 11 | Cross-device sync | single-device in v1 |
| 12 | Übersicht HUD widget (always-visible desktop) | menu bar suffices for v1 |
| 13 | Mac menu bar polish (icons, animation, $ spend display) | basic status pill in v1 |
| 14 | Bridge agent (cloud-fallback specific to Claude) | original notes; superseded by router |
| 15 | Morning briefing opening line style | content question, defer |
| 15.5 | Optional per-state TTL on `pending` memories (auto-archive after N days if not promoted to scoped/baseline) | Inspired by GitHub Copilot Memory's 28-day expiry pattern but adapted to kage's state machine. NOT a blanket expiry — only on `pending` state. Defer to v2 (Cosmos Q5 finding, Session 4). |
| 16 | News topics for morning briefing | content question, defer |
| 16.5 | **Voice output engine — Miso One vs Piper** (2026-06-08) | Miso One (Miso Labs 8B, open API, 110ms latency via LiveKit/WebRTC, persona switching: Friend/Therapist/YouTuber/Teacher) vs Piper (fast, offline, lightweight rule-based TTS). Decision gates: M5 Pro memory headroom after Qwen3 14B loaded, local deployment verification for Miso One, Cosmos Q8 results. Neither blocks Stage 0/1. Do not swap Piper for Miso One until Q8 returns and both are tested on M5 Pro. |

### Deferred — research / thesis path

| # | Item | Notes |
|---|---|---|
| 17 | Learning Tier 3 — LoRA fine-tuning of Qwen3 on personal traces | research/thesis only; not on v1.0 path |
| 18 | Calibrated routing (replace hardcoded 0.60 threshold with learned cost-aware router) | research-flavored; would align with Stanford IP-Watt; potential paper |
| 18.5 | **Personal-scale instantiation of enterprise access-control abstractions** (Session 4) | Cosmos Q2 confirms academic gap: state-aware partition semantics (scoped/baseline/pending) + identity-as-cluster modeling at single-user scale is absent from literature. Worth revisiting as a thesis-adjacent paper after v1.0 ships with real usage data. |

### Deferred — conditional on signal

| # | Item | Condition |
|---|---|---|
| 19 | 30B local models | only if 14B shows quality limits in v1 use |
| 20 | NativeOpenHands promotion to write | only when coding agents are mature |
| 21 | Time Machine backup setup | needs external drive (logistics) |
| 22 | Monetization / commercialization architecture | foundation first |

### Rejected — not on roadmap

| # | Item | Reason |
|---|---|---|
| 23 | Option A — Pure broker (no internal agents) | loses proactive helpers (Librarian) |
| 24 | Option B — Full OJ-style agent system inside kage | muddies broker positioning |
| 25 | Option E — kage as user's primary chat interface (replace cloud tools) | rebuilds too much solved UX |
| 26 | C4 model architecture diagrams (Structurizr / PlantUML) | overkill for current stage |
| 27 | Letta-style memory-inside-agent paradigm | different paradigm; kage is broker not agent |
| 28 | Mermaid as default visual format in repo docs | renderer-dependent; ASCII/Unicode chosen |
| 29 | Fork-and-detach (cut "Forked from" badge) | loses upstream sync benefit; mostly cosmetic |
| 30 | Vendor OJ inside kage repo as submodule | unclear divergence makes this premature |
| 31 | **Eager implicit extraction (ChatGPT Memory style)** | Cosmos Q5 evidence: 96% of ChatGPT memories created unilaterally by the system; 28% contain GDPR-defined personal data; 52% psychological inferences persisted without explicit consent. kage's wall save philosophy (decision #16) is the deliberate inverse. **NO implicit extraction in v1. NO silent inference of user traits.** Background sources stay opt-in for v2 only. |

---

## 10 · Session log

### Session 1 — 2026-05-21 (planning)

**Done:**
- Audited OpenJarvis source (verified Stanford SAIL provenance, 8 agents, far more complete than original notes assumed)
- Reframed kage from "personal AI" to "personal context broker"
- Discovered the core differentiator: context engine (project × identity matrix), with routing/MCP/privacy as downstream
- Locked dual goal (ship + learn SDLC)
- Adopted SDLC starter pack (Shape Up + GitHub Flow + ADRs + CC + CI + pre-commit + semver)
- Researched 2026 competitive landscape (Mem0, Letta, Plurality, OpenBrain, DTP, OJ, plus academic/enterprise tools)
- Established visual practice (ASCII/Unicode flowcharts, Style C)
- Switched to layer-by-layer blueprint workflow
- Locked Layer 2 (hybrid agents architecture, Option C)
- Designed Layer 3a end-to-end (detection cascade, bootstrap, identity model, automation patterns A-E, privacy framework)
- Created this blueprint doc

**Memory saved (10 entries):**
- User priorities (portfolio + distinctiveness alongside utility)
- kage ↔ OpenJarvis relationship
- kage long-term vision (2-5 year invisible plumbing)
- Dual goal: ship + learn SDLC
- Core differentiator: context engine
- UX is not a differentiator
- Polls: prefer multi-select + multi-question
- Push opinion, don't list neutrally
- Visual format: ASCII/Unicode not Mermaid
- Proactively educate on platform/tools
- Stage 0 / blueprint altitude

**Next session resume point:**
- Open this file (docs/blueprint.md), confirm context loads cleanly
- Begin **Layer 3c — Hybrid retrieval shape** design
- Layer-by-layer workflow continues: design, side-by-side competitor coverage, lock, move on
- Estimated: 5-7 more layer-design sessions to complete Stage 0 blueprint, then Cycle 1 pitch, then Stage 1 implementation begins

### Session 2 — 2026-05-21 (planning, continued)

**Done:**
- Layer 3a audit + cleanup: cascade promoted to 6 levels with calendar event ranked third; sticky last-active reclassified as state (not signal)
- Layer 3b — Partition Filter designed end-to-end:
  - Save philosophy: **wall**, not firehose (no background scraping in v1)
  - Two write flows (Flow 1 direct + Flow 2 session inbox); Flow 3 deleted
  - Tag schema: `projects[] + identities[≥1] + state ∈ {scoped, baseline, pending}`
  - Filter logic: hard identity wall + project state-aware spillover
  - Save-time prompt UX (identities + state when project-empty)
  - Three-state model resolves project-empty leak concern
- Blueprint updated; decisions #16-20 added; pending list re-numbered

### Session 3 — 2026-05-22 (Layer 3c design)

**Done:**
- Layer 3c — Hybrid Retrieval designed in PROPOSED state:
  - Full menu of retrieval families surfaced (lexical, dense, hybrid, graph, episodic, structured, re-ranking, query expansion, active/iterative)
  - Three rounds of audit on prior-art repos:
    - Round 1: Graphify (codebases only, v2 feeder concept), Graphiti (good concepts, heavy LLM dependency), GraphRAG (skip — wrong scale)
    - Round 2: Cognee (architectural cousin; reference don't fork), LightRAG dual-level keys (steal query-side half only)
  - v1.0 shape proposed: BM25 + FAISS + LightRAG dual-level split + RRF fusion + cross-encoder re-ranker + Graphify-style provenance tags
  - v1.5 deferred: episodic journal, bi-temporal facts, lightweight entity linking
  - v2.0+ deferred: graph edges (Kuzu), community detection
- Cross-cutting ingest pipeline philosophy designed in PROPOSED state:
  - Hybrid: cheap things synchronously, expensive things asynchronously
  - Memory lifecycle: pending → tagged → indexed → analyzed
- Cosmos research brief drafted (6 questions, priority #1/#2/#5)

**Open / not-yet-locked:**
- RRF vs. DBSF vs. weighted fusion
- Cross-encoder model selection (bge-v2-m3 vs. mxbai-v2 vs. Qwen3-as-judge)
- Whether re-ranker is in v1.0 or deferred to v1.5
- Sync/async split tweaks for ingest pipeline
- Cosmos research integration

**Next session resume point:**
- Bring back results from Cosmos run + personal-Claude brainstorm
- Reconcile findings against the PROPOSED Layer 3c shape in this blueprint
- Lock Layer 3c, write ADR for ingest pipeline, then move to Layer 3d (Tiered Assembly)

### Session 5 — 2026-05-28 (serious revisit phase begins)

**Done:**
- **Priority 1 — Identity & audience locks:**
  - Nested framing locked: COMPLEMENT (identity) → MEDIATOR (role) → BROKER (mechanism, v1). All three true simultaneously.
  - Audience split locked: Chirag primary user; engineers primary audience for the work; research community secondary.
  - Rewrote §1 (North Star) and §2 (What kage IS / IS NOT) with the nested framing.
- **Priority 2 Round 2a — 7 new locked principles + Capability resolution:**
  - Locked: Blank Slate Boot, Adaptation, Honesty (TARS), Testing Protocol, Capability, Raising/Nurturing, Self-Discovery (13 locked principles total now).
  - Deferred: Confidence-Gated Learning (to Layer 6 design session — supersedes earlier "Correction-Driven Personalization").
  - Capability resolution: 0.60 threshold reframed as v1 starting baseline / cold-start default, post-launch learned calibration.
- **Priority 2 Round 2b — partial:**
  - ✓ Tension #1 (Self-Discovery vs Layer 3a Bootstrap) — resolved; Step 2 wording refined.
  - ✓ Tension #2 (4-week target vs Complete over fast) — resolved; 4-week number dropped from Deployment Philosophy.
  - 🟡 Tension #3 (Librarian taste capture) — partially parked; promoted to dedicated Layer 2 design session.
  - ⏳ Tension #4 (Blank Slate scope clarification) — not yet resolved.
- **Cosmos Q3 / Q4 / Q7 results processed and staged for Layer 3c lock:**
  - Q3 (rerankers): MemReranker-0.6B default; jina-reranker-v3 fallback; bge-v2-m3 demoted.
  - Q4 (fusion): RRF validated, no change.
  - Q7 (embeddings): jina-embeddings-v3 default at 256-d via Matryoshka.
- **Layer 4 routing direction locked:** Pattern 5 (pre-classification) as v1 default. Patterns 1/3/4 deferred. Pattern 2 rejected.
- **Distillation Harness added as Layer 6 major candidate:** Chirag-proposed pattern (run query on both local + cloud when escalating, use pairs as training data for overnight LoRA fine-tune of local model). 4 new Cosmos queries queued (A/B/C/D).
- **External tool relationship framing locked:** kage's BROKER role with external tools — USE what exists, MCP-first where supported, direct integration otherwise, kage DISCOVERS / ROUTES / COORDINATES (does NOT duplicate).
- **Briefer agent deferred to v1.5:** depends on tool integrations (Calendar, Gmail, etc.) not yet built.
- **Agent architecture exploration promoted to dedicated Layer 2 design session.**
- **Cosmos Query E v2 fired** (tool integration patterns in shipping personal AI systems 2024-2026).
- **Decisions #29-38 added** (10 new locks/decisions this session).

**Pending Cosmos results (to integrate next session):**
- A: Personal-scale knowledge distillation prior art
- B: LoRA fine-tuning on Apple Silicon (M-series) feasibility
- C: Privacy-preserving distillation patterns
- D: Catastrophic forgetting in personalized LoRA
- E v2: Tool integration patterns in shipping personal AI systems

**Pending revisits not yet handled:**
- Tension #4 (Blank Slate scope) — small, can resolve quickly next session
- Priority 3: Architecture revisits including wall-philosophy vs graph-memory question
- Priority 4: Layer 3c full lock (now informed and ready, awaiting structured-revisit completion)
- Priority 5: Layer-by-layer continuation (3d, 3e, 4, 5, 6, 7) + Layer 1+2 detail
- Cycle 1 pitch (after Stage 0 complete)
- May 24/25 mobile brainstorm integration backlog (Section principles + Deployment Philosophy + parked items + Cosmos queue items)

**Next session resume point:**
- Open `docs/blueprint.md`. Confirm context loads.
- Process pending Cosmos results (A/B/C/D/E v2) when they arrive.
- Resolve Tension #4 (Blank Slate scope).
- Move to Priority 3 (architecture revisits — wall vs graph + others).
- Then Priority 4 (Layer 3c lock — already informed).
- Then Layer 2 dedicated agent-architecture design session (uses Query E v2 results + OJ source audit).

### Session 6 — 2026-05-28 (Cosmos completion + Agent OS integration)

**Done:**
- Resolved Tension #4 (Blank Slate scope clarification) — decision #45
- All 11 Cosmos queries delivered and processed (Q1-Q5, Q7, QA/B/C/D/E v2)
- Major Layer 6 reframe: memory-layer learning, NOT weight-based distillation (decision #39). LoRA fine-tuning rejected for v1/v2 based on Q A/B/C/D convergence.
- Layer 4 router refinements (#40) — framework-style failure handling added
- Layer 7 MCP server out — priority CONFIRMED HIGH (#41) based on widespread MCP adoption
- Three industry differentiator opportunities identified (#42) — registry trust, approval fatigue, failure semantics
- OpenJarvis tool architecture inherited as direct substrate (#43)
- CoT preservation rule locked for any future context distillation (#44)
- **Agent OS integration:** Oleg Kupshukov's "Agent OS" handbook reviewed — manual Notion-based solution to cross-AI context loss. Strong validation of kage's market thesis (engineers are solving this by hand because no automatic solution exists).
- **Five Memory Types locked (#46)** based on Agent OS pattern: Core / Procedural / Semantic system-of-record / Semantic vocabulary / Episodic provisional. kage automates capture; user confirms.
- **Three-mode user support (#47)** locked: pure kage local / hybrid kage+Notion mirror / Notion-canonical with kage as automation engine. Strategic positioning: kage doesn't compete with Notion.
- **Consequences-field-as-detection-signal (#48)** locked for Layer 6 design. kage must detect constraint-defining moments, not just decisions.
- Decisions #39 through #48 added (10 new locks).

**Pending Cosmos integration → DONE.** All 11 queries processed.

**Pending revisits:**
- Priority 3: architecture revisits (most absorbed by Cosmos batch; differentiator promotion question remains)
- Priority 4: Layer 3c full lock (fully informed, ready to lock)
- Priority 5: layer-by-layer continuation (3d, 3e, 4, 5, 6, 7)
- Layer 2 dedicated agent-architecture session (uses Q E v2 + OJ source audit)
- Cycle 1 pitch (after Stage 0 complete)
- Integrate Agent OS patterns into Layer 5 + Layer 6 design when those sessions happen

**Next session resume point:**
- Open `docs/blueprint.md`. Confirm context loads.
- Address remaining Priority 3 question: should "Learning + multi-modal memory + identity partitioning" be promoted to 4th differentiator NOW (strengthened significantly by Agent OS validation + Cosmos convergence)?
- Then Priority 4: lock Layer 3c with verified Cosmos picks.
- Then Layer-by-layer through Layers 3d, 3e, 4, 5, 6, 7.
- Then Cycle 1 pitch.

### Session 7 — 2026-05-29 (Layer 3c lock + 4th differentiator promotion)

**Done:**
- License verification on Cosmos-recommended models surfaced two real issues:
  - jina-embeddings-v3 is CC BY-NC 4.0 (non-commercial) — REJECTED
  - MemReranker-0.6B is API-only via hosted Memos service — REJECTED (violates local-first)
  - MemReranker-4B is downloadable, Apache 2.0, but 8.83GB bf16 — too heavy for v1
- Granite Embedding 311M R2 swapped in as default embedding model (Apache 2.0, decision #50)
- bge-reranker-v2-m3 confirmed as v1 reranker (Apache 2.0, decision #51)
- MemReranker-0.6B HF Discussions request pending (user-initiated) — if released publicly, swap-in candidate for v1.5
- MemReranker-4B Q4-quantized flagged as v1.5/v2 engineering project (quality validation needed)
- Layer 3c FULLY LOCKED (decision #49): BM25 + Granite + FAISS + LightRAG dual-level + RRF + bge-reranker + Graphify provenance + hybrid sync/async ingest
- Constraint Reconsideration Trigger pattern locked (#52) — addresses the over-restriction failure mode for constraint encoding
- 4th differentiator promoted (#53) — "Multi-modal memory layer with CGL, constraint encoding, identity-aware retrieval" added to §3
- §3 (Defensible Differentiator) updated to four real differentiators
- Cosmos Q F (4th differentiator novelty check) returned null retrieval — tool failure, not novelty evidence; doesn't disturb the case
- Cosmos Q I (rerankers / MLX search) returned null retrieval — same tool issue; recommendation defaulted to bge from audited facts (matched our independent reasoning)

**Layer 3c is the FIRST fully-locked layer of kage's retrieval pipeline.**

**Layer 3d also locked at directional altitude (Session 7 continuation):**
- 3-tier × 5-type orthogonal model (decision #54)
- CASCADE overflow strategy — recursive summarization rejected (decision #55)
- Multi-resolution cross-tool rendering — HOT constant, WARM scales (decision #56)
- Cosmos Q J returned real evidence after two prior null runs; validated the design with three refinements (orthogonal type×tier, cascade overflow, multi-resolution rendering)
- Type-aware rendering empirically validated (+4.4 pp from structure alone per GRAVITY benchmark)

**Pending (background, non-blocking):**
- MemReranker-0.6B HF Discussions response — if positive, v1.5 swap
- MemReranker-4B quantization quality validation — v1.5/v2 engineering project
- Cosmos tool reliability — track whether subsequent queries retrieve documents

**Pending revisits / design work:**
- Layer 3d (Tiered Assembly) design — next-up
- Layer 3e (Privacy / Disclosure) design
- Layer 4 (Multi-Vendor Router) design — Pattern 5 already locked directionally
- Layer 5 (Memory Storage) design — 5-type schema locked #46, needs operational design
- Layer 6 (Learning) dedicated design session — memory-layer learning, NOT LoRA
- Layer 7 (MCP Server out) design — priority HIGH per #41
- Layer 1 + Layer 2 detail
- Layer 2 dedicated agent-architecture session (Q E v2 + OJ source audit)
- Cycle 1 pitch
- Integrate Agent OS coexistence patterns into Layer 5 + Layer 6 design

**Next session resume point:**
- Open `docs/blueprint.md`. Confirm context loads.
- Layer 3c is locked. Move to Layer 3d (Tiered Assembly) design.
- After 3d → 3e → 4 → 5 → 6 → 7 → 1+2 detail → Cycle 1 pitch.

### Session 8 — 2026-05-29 (Layer 3e lock)

**Done:**
- Layer 3e (Privacy / Selective Disclosure) FULLY LOCKED via four-stage pipeline
  - STAGE 1: Identity check (defense-in-depth re-enforcement of Layer 3b)
  - STAGE 2: Selective disclosure / minimization (per-tool budget, relevance-pruned)
  - STAGE 3: Sensitivity scan (cascade: Presidio → local NER → local LLM-redactor)
  - STAGE 4: Per-tool policy (PERMIT / MODIFY / ASK / DENY, fail-closed default)
  - Cross-cutting audit log: Ed25519-signed records, SHA-256 per-identity hash chain, async write, queryable (OAP pattern)
- Cosmos Q K returned strong evidence pack — six refinements integrated:
  - HEMA: minimization is a real lever (87% vs 41% QA accuracy with Compact+Vector at <3500 tokens)
  - PIIBench: Presidio F1=0.14 alone is insufficient → cascade detection required
  - Anonymous-by-Construction: LLM-redactor achieves 0.99 recall while preserving utility
  - GiL / SMCP: MODIFY adopted as first-class outcome (not just allow/deny)
  - OAP: hash-chain audit mechanism concrete (async ~9ms write, decision signing ~10ms)
  - PrivWeb / RTBAS: risk-adaptive confirmation reduces approval fatigue (RTBAS: 0 attacks at 2% utility loss)
- User pushback caught age-based pruning flaw — corrected to RELEVANCE-FIRST pruning (decision #58)
  - Original draft borrowed HEMA's age-weighted pruning; HEMA pruning is for working-context window, NOT persistent memory layer
  - Old-but-relevant memories ("remember March's decision?") must survive — Layer 3c's reranker handles this; Stage 2 trusts those scores
  - Layer 5 storage is NEVER pruned by Stage 2 — only the current dispatch slice
- Decisions #57-60 added to §7
- Honest novelty framing locked (#60): the gate pattern is prior art (enclawed, Secure MCP, SMCP, GiL); kage's claim is the INTEGRATION at personal scale with minimization-first design

**Cosmos K limitation noted:** retrieved corpus had limited direct production documentation for named commercial products (Mem0, MIRIX, Zep, Claude Projects, ChatGPT Memory, Apple Private Cloud Compute) and for query-rewriting/hierarchical pointer expansion in deployed personal assistants. Q1 sub-categories (e) query rewriting and (d) hierarchical disclosure remain less evidenced — flagged for Stage 1 revisit if/when production references become available.

**Deferred to Stage 1 engineering:**
- Exact PII pattern library (Presidio version + custom rule set)
- Policy schema format choice (JSON DSL vs Rego vs Cedar)
- Per-tool default policy templates
- Confirmation UX rendering (which prompt format)
- Audit log query interface (CLI command shape)
- Per-tool budget calibration (starting heuristics: Claude 3500, Perplexity 2000, Gemini 2500)

**Layer 3e is the SECOND fully-locked layer of kage's pipeline (after 3c).** Layers 3a, 3b, 3d also locked at directional altitude. Five-of-nine layers have lock state; four remain to design (4, 5, 6, 7, plus 1+2 detail).

**Next session resume point:**
- Commit + push Layer 3d + 3e blueprint edits to GitHub (Session 7+8 work bundled)
- Begin Layer 4 (Multi-Vendor Router) design — Pattern 5 (pre-classification) directionally locked, needs full design

### Session 9 — 2026-05-30 (Layer 4 lock)

**Done:**
- Layer 4 (Multi-Vendor Router) FULLY LOCKED across 9 directional decisions (#61-#69)
  - #61: Routing tuple is (VENDOR, ACCOUNT, MODEL); account is first-class AND decoupled from identity/project
  - #62: Six-class discrete taxonomy + two-part class policy (LOCAL-or-CLOUD + preferred vendor); model TIER is "best available on account," not class-derived
  - #63: Minimum viable model is the routing principle (try local first → cloud best-available → escalate as needed)
  - #64: Layer 3e × Layer 4 contract is Design B — "filter a ranked list" (one pass, not iterative)
  - #65: Safety Copilot pattern with 3-tier risk model (silent / confirm+undo / full Jarvis briefing)
  - #66: Cost ceiling via class-aware graduated mitigation cascade (HIGH classes: cross-account first; LOW classes: downgrade first)
  - #67: Failure cascade as explicit ordered chain per class
  - #68: Local-to-cloud graduation via reputation table + Bayesian confidence bounds (CGL operationalized at Layer 4)
  - #69: Novelty framing — integration is the novelty; cite vLLM-SR, RouteLLM, Johnson & Lee, Select-then-Route, AAP/OAP, Claude Code, SPL-flow as prior art
- Cosmos Q L returned strong evidence pack — 5 of 7 design choices have direct production/research precedent
  - RouterArena validated minimum-viable framing
  - vLLM-SR validated Design B (per-target gate) + graduated mitigation cascade
  - Claude Code brittleness evidence [3.1, 3.2] justified Safety Copilot (not just confirmation)
  - AAP/OAP validated bearer-token identity as account mechanism
  - SPL-flow validated explicit fallback chain pattern
- User refinements through Session 9 conversation:
  - Account decoupled from identity/project (his framing — billing ≠ context)
  - Privacy data protection comes from Layer 3e cascade, NOT account-identity coupling
  - Model TIER simplified to "best available on account" (his sharpening — avoids over-engineering)
  - Cross-account fallback BEFORE quality degradation only for HIGH-importance classes (his nuance)
  - Per-class cascade ordering (HIGH vs LOW classes get different cascades)
- Iron Man references locked to memory: Jarvis (Mark 45 + Extremis) is the Safety Copilot reference; TARS (Interstellar) is the Honesty Principle reference
- Cosmos Q L explicitly identified integration as novel: "joint optimization across identity/account policy, task taxonomy, adaptive graduation, and safety-copilot UX in a single local-first runtime, with explicit fallback chains and per-account budgets"
- Stronger novelty signal than #1 differentiator (which has Bhatt et al. 2025 as academic ancestor) — Layer 4 integration has no single ancestor

**v1.5+ candidates parked (Layer 6 + future Layer 4 refinement):**
- Parallel local assist (cloud reasons; local gathers info in parallel)
- Plan-and-execute pattern (heavy plans; light executes)
- Cross-session optimization (learn user routing patterns proactively)
- Context-aware downrouting (detect thread shift mid-session)

**Realistic graduation expectations (Honesty Principle):**
- Qwen3-14B-Q4 will NOT beat Opus on hard reasoning — 14B has a real capability ceiling regardless of fine-tuning
- Local advantage is personalization + context immediacy + latency + privacy + repetition
- End-of-year-1 expected: ~60-70% queries → local; ~30-40% → cloud
- This IS the broker function working as designed

**Layer 4 is the THIRD fully-locked layer of kage's pipeline (after 3c and 3e).** Layers 3a, 3b, 3d also locked at directional altitude. (As of Session 11, Layer 5 is also locked — see Session 11 entry.)

**Next session resume point:**
- User noted: may revisit Layer 4 tomorrow to ensure nothing was missed (Complete-over-fast principle supports this)
- After Layer 4 review confirmed: begin Layer 5 (Memory Storage) design or Layer 7 (MCP Server Out) priority HIGH per #41
- Cycle 1 pitch after all layers locked

### Session 10 — 2026-06-01 (Layer 4 revisit refinements)

**Done:**
- Layer 4 revisit completed (per user's Session 9 commitment to ensure nothing missed; Complete-over-fast principle applied)
- All 9 decisions (#61-#69) refined with additional locks; mechanism architecture unchanged; refinements clarify Phase-1 starting state and Stage-1 deferral specifics
- Walked decision-by-decision (Mode A) with second-pass prompts; user contributed substantive refinements throughout

**Key refinements per decision:**
- #61: Phased default chain explicit (Phase 1: NEU→Personal→Local with shadow-all + Testing Protocol feed; Phase 2+: per-class graduation via #68); cost ~2× local compute during Phase 1 accepted (Complete-over-fast)
- #62: Six classes confirmed (no taxonomy expansion); philosophy note added — local v1 = memory management + system-ctrl + graduated classes; cloud = reasoning lift
- #63: Cascade reframed as confidence-driven and phase-aware; step (2) try-local-first conditional on graduation per #68
- #64: Terminology sharpened (SUPPLIER ≠ MODEL ≠ ACCOUNT); curated POOL of ~5-10 models replaces arbitrary cycle limit; fail-closed message enumerates per-target reasons (Honesty)
- #65: Tier 3 includes irreversible-IN-EFFECT (broadcast actions); ROUND UP WHEN UNCERTAIN safety bias locked; classifier reliability is the linchpin (Stage 1 revisit path if insufficient)
- #66: Thresholds user-configurable; per-query HIGH-bump capability; terminate offers local-only completion
- #67: Chains DRAWN from pool (not hand-listed); retry=2 default; content-policy block surfaces to user (no auto-retry)
- #68: Success definition SHAPE = blended (user-acceptance + shadow-agreement); thresholds class-specific; un-graduation = rolling N=20 window
- #69: Hedged language until v1.0 ships; publication-strategy stub = README + blog post at v1.0 (paper deferred to research path #18.5)

**Substantive user contributions:**
- Account decoupled from identity reaffirmed; data protection comes from Layer 3e cascade not account-binding
- "No shortcuts" framing during Phase 1 — shadow-all preferred over sampling for cleaner reputation building
- Terminology correction: SUPPLIER = company offering models (Claude), MODEL = options within (Opus/Sonnet)
- Curated pool insight: top 5-10 models cover 95% of tasks; cycle limit becomes non-issue
- Round-up-when-uncertain safety bias for Safety Copilot classifier
- Layer 4 revisit confirms 6-of-9 layers locked; refinements clarify but do not restructure

**Side discussions:**
- Stage taxonomy clarified: only Stage 0 (blueprinting, current) and Stage 1 (implementation, next) formally locked; Phase 1/2/3 are within Stage 1, not separate stages; user chose to keep simple — not over-stage
- Personal Claude Pro cancellation discussed; user declined to lock a decision — will decide independently when timing feels right

**Layer 4 status: FULLY LOCKED with Session 10 refinements.** Three layers fully locked (3c, 3e, 4); three layers locked at directional altitude (3a, 3b, 3d); three layers remain to design (5, 6, 7 + 1+2 detail).

**Next session resume point:**
- Begin Layer 5 (Memory Storage) design (5-type schema locked #46; needs operational design: on-disk layout, SQLite vs files, retention, partition tag enforcement) — likely next
- OR Layer 7 (MCP Server Out) — priority HIGH per #41
- OR Layer 6 (Learning) — owns reputation table #68 depends on
- User to choose entry point for next session

### Session 11 — 2026-06-02 (Layer 5 lock)

**Done:**
- Layer 5 (Memory Storage) FULLY LOCKED across 7 decisions (#70-#76)
- Cosmos Q M fired and processed — strong evidence pack; two near-identical production analogs (MemX, vstash) validated the design
- Walked sub-store-by-sub-store (5A → 5B → 5C) then remaining sub-questions (Q4 retention → Q6 three-mode → Q7 schema evolution), per user's "discuss every bold recommendation before locking" rule

**Architecture locked — three sub-stores, 5A authoritative:**
- #70: 5A content store — markdown files, one per memory, folder-by-type, ULID-slug naming, frontmatter partition. Authoritative source of truth.
- #71: 5B SQLite — single file, stock SQLite (not libSQL), join-table partition (not JSON arrays), FTS5 BM25, audit log hash chain (#57), schema versioning + integrity checks. Derived.
- #72: 5C FAISS — IndexFlatIP exact search for v1, Granite 768d, incremental updates, full rebuild only on model swap. Derived. Memory budget reconfirmed ~16-18GB on 24GB.
- #73: Retention — committed never-expire; pending flag-not-delete (default off); soft-delete 30-day grace; audit never purged.
- #74: Three-mode — MemoryStore interface locked now (cheap insurance per #22); LocalAdapter only for v1; Notion adapters deferred entirely (user uses local-first now, Notion only if industry requires later).
- #75: Schema evolution — forward-compatible reads + versioned idempotent migrations gated by Safety Copilot; markdown-source-of-truth makes migration safe.
- #76: Novelty framing — composition is the contribution; tri-mode storage as user choice is the one genuinely novel element (Q M Q8).

**Cosmos Q M key findings:**
- Claude/ChatGPT/Gemini storage internals OPAQUE — no public substrate disclosure; can't copy, must design from analogs
- MemX [7.1]: libSQL + FTS5 + RRF + reranker, FTS5 1100× speedup at 100K, <90ms end-to-end — kage's near-exact use case
- vstash [8.1]: single-file SQLite WAL + FTS5 + vectors, 20.9ms at 50K, schema versioning + integrity checks (adopted)
- Miteski [10.1]: "plain text authoritative + relational index + embeddings derived" + "no heavyweight infra for single-user"
- ChatGPT bio-tool anti-pattern reconfirmed [2.1]: 96% system-created, 28% GDPR-personal — validates kage's wall-save (#16) discipline again
- Tri-mode storage as user choice: NOT found in any system → kage's #47 novel at productized level

**User decisions through session:**
- Followed recommended system for 5A (markdown + folder-by-type + ULID naming)
- Confirmed Q M evidence sufficient — no second Cosmos search needed for 5B (MemX/vstash are near-identical analogs; Constraint Reconsideration Trigger #52 is the Stage-1 safety net)
- Deferred Notion: lock the interface (zero-cost future-proofing per #22), build LocalAdapter only, add Notion adapter later behind interface with no rework

**Layer 5 is the FOURTH fully-locked layer (after 3c, 3e, 4).** Seven-of-nine layers now have lock state (3a, 3b directional; 3c, 3d, 3e, 4, 5 locked). Two remain: Layer 6 (Learning), Layer 7 (MCP Server Out), plus Layer 1+2 detail.

**Next session resume point:**
- Layer 6 (Learning) — owns the reputation table #68 depends on; memory-layer learning NOT LoRA (#39); Confidence-Gated Learning principle (deferred to here); success-definition shape locked #68; integrate Agent OS coexistence patterns
- OR Layer 7 (MCP Server Out) — priority HIGH per #41
- User to choose entry point

### Session 12 — 2026-06-03 (Layer 1 — in design, foundational decisions locked)

**Done:**
- Began Layer 1 (Trigger / Interface). Long educational session — much of it clearing up HOW kage starts, what it can access, and what the user sees, before committing interface decisions.
- Four foundational decisions LOCKED (#77-80); command-set + first-run report + interactive-session design left OPEN for next session.

**Locked (#77-80):**
- #77: Permission model — ride macOS native rails (TCC + Touch ID + OAuth) + Safety Copilot on top. Detection ≠ access (corrects #15: account labels readable locally, but real Gmail/Calendar access needs per-account OAuth).
- #78: CLI embodies the 10 characteristics from command one — installer-style transparent output, inline [y/N], "✓ local" markers; Transparent-vs-Silent resolved by context (verbose explicit / quiet daemon).
- #79: v1 scope is terminal-first — CLI + typed okiro + MCP-server-IN; menu bar / hotkey / voice / HUD deferred to v1.5 (front-ends on same CLI core).
- #80: Daemon sequencing — on-demand v0, daemon added when ambient features land; architect clean per #22.

**Educational ground covered (recorded in Layer 1 section):**
- Three macOS access zones (FREE / TCC-PROMPTED / BLOCKED-by-SIP-Keychain-SecureEnclave)
- Lifecycle: git clone (download once) → kage init (kage's own setup wizard, ≠ git init) → daemon later. Ollama analogy.
- TCC inheritance: terminal-launched process inherits Terminal's TCC identity; launchd-daemon wrinkle (manual grants + signing) is why on-demand-first is cleaner.
- Capability tiering: v1 BROKER (memory/read-email/calendar/route) → v1.5 MEDIATOR begins (manipulate calendar, send email, open apps) → v2 full MEDIATOR (camera, mic, screenshots, OS control).
- First-Run Discovery Report (probe → report → per-capability permission) — designed, not locked.
- kage status / kage doctor introspection output — designed, not locked.
- Interactive-session (Claude-Code-like REPL) reframe — the DIRECTION beyond milestone-0; user wants shortened conversations with context bar + slash-commands. Awaiting Cosmos Q O.

**Command-set discussion (OPEN — resume tomorrow):**
- Milestone-0 candidate narrowed by user to: `init` + `test` + `status` + `doctor`. Functional logic (store/retrieve/route) exists as INTERNAL functions the test suite drives; `remember`/`recall`/`ask` exposed at milestone-1 (human-review step of Testing Protocol). `okiro` = one-line stub in v0 (keyword preserved).
- `kage test` = one-word command running the bundled Testing-Protocol suite. **User's first concrete validation goal: benchmark how competitive local is vs cloud.** User will author test cases next session, possibly using available skills.
- NOT yet locked — user wants to write test cases and discuss commands tomorrow.

**Cosmos Q O (interactive-session CLI patterns + OpenJarvis) FIRED — results pending.** User to paste next session (chose to wait rather than process at end of long day).

**Layer 1 status: IN DESIGN.** Foundational decisions locked; surface/command design continues next session. Layer count: 5 layers fully locked (3c, 3d directional + 3e, 4, 5); Layer 1 partially locked; Layer 6, 7, 2 remain.

**Next session resume point:**
- Paste Cosmos Q O results (interactive-session CLI patterns + OpenJarvis findings)
- Lock the milestone-0 command set (init/test/status/doctor)
- User writes test cases for the local-vs-cloud benchmark (possibly via skills)
- Then: continue Layer 1 (first-run report, status/doctor output, interactive-session direction) OR move to Layer 6/7

### Session 13 — 2026-06-03 (Odysseus substrate reconciliation)

**Trigger:** PewDiePie released **Odysseus** (github.com/pewdiepie-archdaemon/odysseus, MIT) — a self-hosted, local-first AI workspace overlapping much of kage's feature surface (34k★ in days). Deep-dived it (cloned to /tmp/odysseus), then reconciled all 80 prior decisions against it.

**Done:**
- Two new docs: [odysseus-deep-dive.md](odysseus-deep-dive.md) (architecture, request lifecycle, extensibility, shortcomings) + [odysseus-reconciliation.md](odysseus-reconciliation.md) (all 80 decisions classified KEEP / BUILD / DONATED / RECONCILE).
- Confirmed kage's moat (3a / 3b / 3e) is ABSENT in Odysseus; commodity layers (3c/3d/4/5) are donated. **Nothing of kage's was dropped** — capabilities preserved, sources swapped; two items (account routing, sandbox) pulled INTO v1.
- Walked the 12-item RECONCILE watch-list one-by-one → 10 new decisions **#81–#90**.

**Locked (#81–#90):** see §7. Headlines: extend Odysseus / retire OJ (#81); headless broker (#82); macOS-native perms + read-only MCP-IN clients (#83); markdown source-of-truth, one brain (#84); FAISS→ChromaDB, Granite stays (#85); account routing in v1 (#86); keep Librarian/Monitor (#87); Docker sandbox in v1 (#88); Ollama-direct serving (#89); own repo + PRs to Odysseus, defer SKILL.md loader (#90).

**Principle reinforced:** adopt-don't-switch / add-don't-drop (the Adaptable characteristic). This was an *adoption*, not a replacement.

**Build path:** build the moat (3a/3b/3e) as a headless engine in kage's OWN repo first, validated by `kage test` (local-vs-cloud benchmark, no UI needed); Odysseus integration (splice 3e into its `llm_core` dispatch chokepoint; adopt serving/UI) is the *wrap* phase. Matches #79 (build core once, wrap later).

**Open / next:** (a) propagate inline annotations into layer-body prose — Layer 3c (#49) and Layer 5 (#70-72) still say FAISS in their detailed text; superseded by #85, to be edited in a follow-up pass. (b) Resume Layer 1 milestone-0 command set (#79). (c) Layers 6, 7, 2-detail remain. Prior substrate open-questions (fork-vs-extend, repo organization, OJ engagement) now RESOLVED by #81/#82/#90.

### Session 14 — 2026-06-04 (Layer 1 interface — DESIGNED)

**Done:** Completed Layer 1's design. Processed Cosmos Q O (interactive-session CLI patterns) — its OpenJarvis premise was pre-Session-13 and moot (Odysseus is the substrate, and it's a web app with no CLI, so kage's interactive surface is wholly its own). Locked eight decisions (#91–#98) and scaffolded the `kage test` harness.

**Locked (#91–#98):**
- #91 one headless engine, multiple surfaces (Claude Code pattern; validates #79/#82)
- #92 interactive REPL = dual-dispatch (`/cmd` deterministic · else NL) + slash set /project /identity /model /account /mcp /recall /help /clear /compact /status
- #93 context bar: project·identity · model·account · tokens·cost · local/cloud+disclosure
- #94 append-only JSONL transcripts, replay-resume, SEPARATE from memory; no perm-restore on resume
- #95 milestone-0 set LOCKED: init / test / status / doctor (one-shot)
- #96 kage init = minimal transparent scaffold (3a bootstrap deferred)
- #97 status = state snapshot · doctor = health checks + fixes (brew/flutter-doctor convention)
- #98 kage test harness: suite, directional grading (rubric/shadow-agreement/human), metrics = quality+privacy, chat+reasoning first; v0 seed + ~1000-case markdown corpus (also a file-access test) post-v0

**Test design refined (Chirag):** chat = daily-activity ACCURACY (time/place/tool aware; judged on facts, not tone); reasoning = COMPREHENSION + reasoned options (understand requirements from context → valid, justified options). Seed suite written → [kage-test-seed.md](kage-test-seed.md) as a living capture doc (the harness that runs it is Stage 1).

**Remaining for Layer 1:** Chirag authors the kage test seed cases. Then Layer 1 fully locked. Interactive REPL builds as the surface after milestone-0.

**Next session:** Chirag's test cases; then Layer 6 (Learning) or Layer 7 (MCP server out).

### Session 4 — 2026-05-23 (brainstorm integration + new principles)

**Done:**
- Reviewed personal-Claude brainstorm document (`Context/kage-brainstorm-session-may2026.md`)
- Locked the **10 Core Characteristics** with operational definitions
- Locked **6 new operating principles**: Transparency as core, Awareness over control, Options over suggestions, Build for now / architect for 3 years, Complete over fast (3-week plan deprioritized), Bold recommendation first
- Added decisions #21-25 covering new locks + Gemini Spark validation + MCP-as-distribution-standard signal
- Updated CLAUDE.md to surface the 10 characteristics as kage's identity card and add new operating rules
- Added memory entries for durable preferences ("complete over fast", "bold recommendation first" strengthened, "transparency as core")

**Deferred to in-session brainstorm (Tier 2 from brainstorm doc):**
- ~~Antigravity 2.0 as build harness — replaces OJ substrate?~~ **RESOLVED Session 4 → Option A-prime (decision #26).** OJ stays as substrate; adopt open AGENTS.md/SKILL.md spec; reject Antigravity runtime.
- App-launch as native kage capability — new Layer 0 or Layer 1 skill?
- Google-tools observation/logging loop — new layer or extension of Layer 6 (Learning T1)?
- Revisit Layer 7 (MCP server out) priority — promote to earlier cycle?
- Define what kage observes from Google tools and how it logs that
- SKILL.md loader scope ("how thin is thin?") — depth of integration between markdown spec and OJ BaseAgent registry
- Cross-tool portability angle — implications of SKILL.md format being readable in Claude Code / Cursor / Antigravity etc.

**Open from previous sessions (still unresolved):**
- Layer 3c lock (RRF vs alternatives, re-ranker choice, re-ranker in v1.0 or v1.5, sync/async tweaks)
- Cosmos research integration (when results arrive)

**Session log frozen at Session 14 (2026-06-04) — planning era.** Post-Session-14 work is tracked as Shape Up cycles in git history + the README changelog, not here. The resume points below are HISTORICAL and long since resolved (Layer 3c/3d shipped in Cycle 8, Layer 7 in Cycle 6).

**Next session resume point (HISTORICAL — resolved):**
- Brainstorm Tier 2 technical reframings in order: Antigravity-2.0-as-harness, then app-launch, then Google-tools observation, then Layer 7 priority
- Lock Layer 3c (still PROPOSED — needs final discussion on the 4 open sub-decisions)
- Then Layer 3d (Tiered Assembly)

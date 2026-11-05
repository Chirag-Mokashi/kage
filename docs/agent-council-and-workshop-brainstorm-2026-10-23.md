# Agent council & the kage workshop — brainstorm (2026-10-23)

*Status: **BRAINSTORM — not a pitch, no cycle number, nothing approved to build.** One live
session (cloud, 2026-10-23), Chirag thinking aloud. Companion to
[cognitive-architecture.md](cognitive-architecture.md) (the locked brain map),
[awareness-brainstorm-2026-08-10.md](awareness-brainstorm-2026-08-10.md) and the
deliberately gitignored `orchestrator-brainstorm.md` (§9). Renamed from
`visionquest-agent-roles-brainstorm-2026-10-23.md` once the session outgrew VisionQuest.*

*Written in a cloud container that could not reach the Mac: no `~/.kage/memory`, kage MCP
"Connection closed". So corrections and memory writes were hand-off steps (§16). The same
day it moved to the Mac, where §2 was verified against the episode and the §16 correction
was logged.*

**More brainstorming is coming.** Chirag has at least two parked thoughts not yet shared
(§15). Extend this doc in place; don't fork it.

---

## 0. The session in one line per thread

```
  1. Prior art: agents improving agents ............................ §14
  2. VisionQuest — one host, a council of role AIs ................. §2
  3. kage's agents as a council, each with its own evidence ........ §4
  4. Learned trust weights per agent ............................... §5
  5. Search broad, then shortlist — never steer first .............. §6
  6. Never "skip what we tried" — rejections are dated ............. §7
  7. A possibility / ambition agent ................................ §8
  8. The orchestrator already exists as an idea — the hole ......... §9
  9. Split the repo: core + optional agents + private personal ..... §10
 10. Private kage, curated public showcase ......................... §11
 11. One project, several resume slots — extract real libraries .... §12
 12. kage as a private workshop that ships public repos ............ §13
 13. Role-designated agents running in parallel ................... §13a
 14. A GPU box on the LAN (vs eGPU, vs cloud) ...................... §13b
 15. Direction: private kage, many small shipped repos ........... §13c
 16. A shipping pipeline (parked for more brainstorming) ......... §13d
 17. Agent roster: jobs, hierarchy, naming (research done) ...... §13e
 18. Smith = one maker engine; ship target A (widgets) first ..... §13f
```

---

## 1. Where it started

Asked: prior art on agents that improve each other — "fresh eyes", a smaller model giving a
bigger one useful tips, agents in conversation. The research answer (§14) had one durable
lesson: **agents improve each other when they are genuinely different and their feedback is
grounded in something checkable.** Same-model conversation mostly converges.

Then Chirag's sharper idea, from Marvel's *VisionQuest*.

## 2. VisionQuest — the roles

*VisionQuest* (Disney+, premiered 2026-10-13, 8 episodes). Vision, hiding in Edinburgh,
works through his memories in a mindspace — a mansion — inhabited by human avatars of
Stark's old AIs.

**✅ VERIFIED against the episode itself (2026-10-23, Mac session).** S01E01 "No Strings"
shows an on-screen **"STARK INDUSTRIES" ID card** for each AI as it is introduced. Read by
Apple Vision OCR across all 3,201 seconds at 1 fps (OCR positive-controlled on a frame with
known text first), then every card confirmed by eye:

```
   STARK INDUSTRIES ID cards — VisionQuest S01E01 "No Strings"

   D.U.M.-E. ... General Maintenance AI · Limb Servo Control · Fire Suppression  07:34
   U. .......... General Maintenance AI · Defragger · Video Analyzer             07:38
   J.A.R.V.I.S.  Security AI · Housekeeping · Encryption                         07:46
   F.R.I.D.A.Y.  Socialization AI · Humor · Tactical Ops                         07:58
   E.D.I.T.H. .. Recreational AI · Game Theory · Weapons                         11:07
   ULTRON ...... • Asshole                                                       16:28
   VISION ...... no card — appears only in the end-credits cast list
```

Dialogue (SDH subtitle track) states the same split, 11:34-11:45 — EDITH: *"Respect is not
my job, Jeeves. My job is fun."* JARVIS: *"Fun is not a job. Security is a job.
Socialization is a job. Maintenance… is a job."* Earlier, 07:42: JARVIS *"All systems
diverted to processing and security"*; FRIDAY *"Increased socialization today. Up 3.5%."*

**Two findings the cards add:**
- **Ultron's card is a joke** — one bullet where every other AI has three. He lives in the
  house but has no function in it. Fits §15 Q2 (a kage Ultron) exactly: a voice that is
  present, adversarial, and *not* one of the working roles.
- **Vision has no card.** Every voice in the room has a designated function except the one
  that decides. That is the orchestrator (§9): the host's job is not one of the roles — it
  is hearing all of them.

**Scorecard of every earlier version:** Chirag's recollection — right on substance
("tactical" is on FRIDAY's card, "explosions" = EDITH's *Weapons*, maintenance =
JARVIS's *Housekeeping*). The fan-explainer lists below — mostly right, **EDITH's wrong**
(card says *Recreational AI · Game Theory*, not *Leisure · Play therapy*). The session's
first answer (FRIDAY = security) — wrong.

**Chirag's recollection (recorded before verification):**

```
   VISION (host — decides)
     ├── JARVIS ...... core: code, maintenance, security
     ├── FRIDAY ...... social: evaluates how Vision interacts with people
     ├── EDITH ....... tactical: explosions, escape, getting out of trouble
     ├── DUM-E, U .... general maintenance robots
     └── ULTRON ...... the attic; the adversarial "father" voice
```

Post-release Episode 1 recaps (sources at end) agree on JARVIS = security (flags a leak as a
"security breach", talks Vision through the mercenary fight), FRIDAY = social (reviews his
day's interactions, coaches social skills), DUM-E/U = helpers. **One open divergence:**
recaps label EDITH "fun", but the scene they describe — steering a grieving Vision out
through a skylight before people arrive — fits Chirag's *escape/tactical* reading equally
well. *(Settled: EDITH's card is Recreational AI · Game Theory · Weapons — see above.)*

**⚠ SUPERSEDED by the verified cards above — kept as the record of what secondhand sources
said.** Designated-role lists (found 2026-10-23, secondhand — fan explainers / recaps, not seen):
the format of these suggests an on-screen readout per AI, consistent with Chirag's memory of
one frame per character. No screenshot was retrievable (Reddit not reachable by the search
tool; the two breakdown sites blocked by this container's network policy).

```
   JARVIS ... Security AI · Housekeeping · Encryption
   FRIDAY ... Socialization · AI humor · Tactical operations
   EDITH .... Leisure / fun · Play therapy · Weapons
   DUM-E .... General Maintenance AI · Limb Servo Control · Fire Suppression
   U ........ General Maintenance AI · Defragger · Video Analyzer (videographer in one source)
   ULTRON ... no staff role — confined to the loft, apart from the household
   VISION ... no list found
```

**This reconciles Chirag's recollection with the recaps:** "tactical" is on FRIDAY's list,
"explosions" matches EDITH's *weapons*, "maintenance" matches JARVIS's *housekeeping*. Both
readings were seeing parts of three-item lists. *(Confirmed against the frames — see the
verified table above; EDITH's first two items were wrong here.)*

**The structural point, not the cast list:** *one host, many inner voices*, each judging the
same situation from its own angle, the host deciding. Unlike the multi-agent literature (a
society of separate peers), this matches kage's COMPLEMENT framing — "the part of me that I
am not" — directly.

## 3. A correction this session produced

The first in-session answer had the roles **wrong** (FRIDAY = security, JARVIS =
socialization), taken from one **pre-release** set-report quote and stated as fact. Chirag,
having watched the episode, said so; five post-release recaps confirmed him.

**Pattern:** a source written *before* the thing it describes existed (set report, trailer,
roadmap, pitch) was trusted over a firsthand witness of the thing itself.

**Gap exposed in `.claude/skills/research-verification/SKILL.md`'s source hierarchy** — two
things it does not rank:
1. The user's own firsthand observation of the primary artifact.
2. Source *timing* — a pre-artifact source is a prediction, not a report.

Proposed skill edit, **not applied** (durable instruction doc → Chirag approves wording).

## 4. kage's agents as a council

Chirag's framing: every agent is already tuned to its scenario, so each reaches a *different
conclusion* about the same problem — and more agents means more angles.

```
   Scout ....... the outside world — what is possible, where things are going
   Monitor ..... Chirag's behaviour — what he actually uses (optimises toward him)
   Librarian ... memory — how information is kept and distributed (currently not active)
   Smith ....... what breaks — what fixes it, what reduces the need to fix
                 (new; building widgets; not in this repo yet — likely uncommitted on the Mac)
   (future) .... more agents = more opinions = more angles to debate
```

**Why this can work where persona-debate fails:** the agents differ in *what they can see*,
not only in how they are told to behave. A JARVIS that merely acts security-minded is a
costume; one that holds the audit log has a real point of view. That is exactly the
heterogeneity the research says matters.

**Three guards:**
1. **Ground each voice in its evidence.** Four agents on one Qwen3 with different system
   prompts blur into one voice. Each argues *from its data* ("Monitor: unopened 3 weeks").
2. **Something must play Vision.** Four conclusions dumped on Chirag breaks Seamless and
   Silent. The host brings a decision — or only the disagreements. Consensus is not news.
3. **Opposed objectives are the feature, if visible.** Smith wants fewer changes, Scout new
   ones, Monitor the familiar. Harmful only if one wins silently by speaking last or loudest.

## 5. Learned trust weights

Chirag's idea, in his words "like a weight or a training term for what an agent recommends":

- Each agent's recommendation enters a decision or a search **weighted by learned trust**.
- **Weights move with outcomes:** recommendations acted on → weight up; ignored → down.
  Close to a mixture-of-experts gate or a bandit, at agent level, with Chirag's choices as
  the training signal.
- Agents also propose **what to look into next**, so each step starts from more than the
  bare prompt.
- **Scout always running** as kage's outward feed — a stream of things to build, weighted.

Fits an existing idea: the awareness doc's **promotion path** (novel → orchestrator + cloud
→ repeated → local → automatic) — trust earned by experience, not configured once.

## 6. Search broad, then shortlist — never steer first

**Question:** should agents shape the search up front, or should kage search generally and
let agents shortlist/rerank? **Answer: shortlist after.**

1. **Steering first narrows before anything is seen.** Monitor-shaped queries drift toward
   current habits — a filter bubble, self-built — and defeat Scout's purpose of surfacing the
   unasked-for.
2. **Shortlisting after is what makes §5 learnable.** Reranking a broad list lets kage see
   what each agent promoted, demoted, and what Chirag picked anyway. Choosing something an
   agent ranked low is that agent's error signal. With early steering the excluded items never
   appear, so the weights can never correct.
3. **It is transparent and already kage's pattern** — retrieval reranks with bge-reranker
   (Cycle 8); Scout shortlists locally before deep fetch.

Cost (more raw results) is handled by Scout's existing two stages: cheap broad pass on
titles/snippets → agent rerank → deep fetch only the shortlist.

```
   broad search ──► agents rerank / shortlist ──► Chirag picks ──► weights update
        ▲                                                  │
        └────── optional 2nd targeted search ◄──── gaps ───┘
```

## 7. Never "skip what we tried" — rejections are dated

The session first proposed letting Librarian prune *"you already tried X, skip it"* before
searching. **Chirag rejected it — "this makes it obsolete in the future" — and he is right.**
It was early steering under another name.

1. **A rejection is a dated observation, not a property of the thing.** "X failed" means X
   at that version, in that context, tried by the person Chirag was then, for the problem he
   had then. Every term changes. Stored as "X is bad", a snapshot becomes a law.
2. **Many good ideas were early ideas.** Neural nets were "tried and abandoned" for decades.
   A system that filters its own past failures loses the *right idea, wrong time* class.
3. **Exclusion cannot self-correct.** A skipped thing is never retried, so never produces the
   evidence that would bring it back.
4. **kage already has the principle.** `research-verification` Step 6f: every stored fact
   names what would invalidate it. A rejection is a fact; it needs an expiry condition.
   Cycle 65 did this right — not "fine-tuning doesn't work" but "not with this training data".
5. **For a COMPLEMENT this is identity-level.** Treating what Chirag rejected at 22 as binding
   at 30 is not complementing him; it is holding him to a past self.

**Rule: agents never remove. They annotate before, and reorder after.**

```
   Librarian:  "tried X on 2026-03 — failed because Y (version 1.2)"
                     │  attached as context, never as a filter
                     ▼
   broad search ──► results carry their history ──► rerank ──► Chirag decides
                     │
   if Y's condition changed (new version, new need) ──► X resurfaces, flagged:
   "failed before — the reason it failed may no longer hold"
```

## 8. A possibility / ambition agent

Chirag: an agent that thinks futuristically and ambitiously — not limited to what is possible
now, but what *could* be possible from available things and resources. Foundation for the
principle that more agents → more opinions → better-directed searches and debates.

A concrete job falls out of §7: it **owns the dated rejections**. It watches the conditions
that made something fail and resurfaces the idea when they change.

```
   Scout ........ what exists
   Smith ........ what breaks
   Monitor ...... what Chirag does
   Librarian .... what Chirag knows
   Possibility .. what could be possible now — including what used to be impossible
```

Name not chosen.

## 9. The orchestrator — already designed as "the hole"

Chirag recalled kage already had an orchestrator idea. It does:

- **`cognitive-architecture.md`** (locked 2026-07-11) maps the orchestrator to the
  **prefrontal cortex** — *intent → plan → execute → revise*, marked "being shaped" since.
- **`awareness-brainstorm-2026-08-10.md`**, section *"The orchestrator is the hole"*:
  > *"The executive is the internal reviewer — the answer to 'who plays the reviewer inside
  > kage.'"*

  It calls the orchestrator the keystone, and suggests why it kept being deferred: it is
  defined by what it does with the other organs, so it may only now be buildable.
- **Bounded override** (same doc, §13.5): the executive may overrule organs, but the privacy
  gate is a breathing reflex — past a threshold it wins unconditionally. Answers "advise or
  veto?": agents advise; the gate is a wall.
- **`jarvis-design-reference.md`** exists — kage has used JARVIS before. The awareness doc
  holds that the real JARVIS property is *resolving "this / him / that thing" from ambient
  state*, not interjecting.

**VisionQuest gives the empty PFC cell a shape:** a host whose voices carry their own
evidence (§4), learned trust (§5), shortlist-not-steer (§6), dated rejections (§7).

> **Correction (Mac session, 2026-10-23):** the cloud session called
> `docs/orchestrator-brainstorm.md` "missing". It is not — it exists on the Mac and is
> **deliberately gitignored** (`.gitignore` line 68), so it is private by choice, not lost.
> It still lives on one disk; whether it needs a private backup is Chirag's call.

## 10. Splitting the repo

Chirag: not everyone needs Smith, Scout or Monitor; much is personalised.
**Conclusion: split into parts, not into many repos — except the personal layer.**

Measured 2026-10-23:
- `src/` ≈ 14.3K lines. Size is not the problem; *optionality* is.
- Modules importing each agent: **Scout 1** (CLI only — nearly standalone), **Monitor 3**
  (+ `observe.py` 4), **Librarian 6** (monitor, scout, webapi, sensitive, warm_producers,
  cli). **Librarian is core** — the sole memory writer, the hippocampus.
- `google-adk` used by only `scout.py`, `monitor.py`, `librarian.py`. Most macOS `pyobjc`
  code (`observe`, `vision`, `screen`) is Monitor-side — a Monitor-less core is lighter and
  closer to Linux (where those deps broke CI for 19 cycles, Cycle 50).

Why not many repos: the INVARIANT ENUMERATION rule depends on one grep seeing every gate /
identity / audit call site; across repos that becomes version coordination, and the privacy
gate is exactly what breaks silently between them. Plus CI × N and release ritual × N.

```
   kage (one repo)
     packages/kage-core      memory · Librarian · gate · identity · router · engine ·
                             serve · CLI shell · orchestrator (future)
     packages/kage-scout     optional
     packages/kage-monitor   optional (owns observe/vision/screen + pyobjc)
     packages/kage-smith     optional

   kage-personal (private)   device scripts (away/travel/net-guard/phone/vivobook/pixel),
                             launchd setups, device docs, personal config
```

Order: orchestrator↔agent contract first (agents as plugins that *register with* the
orchestrator — the "capability declarations replace `ARM_KEYWORDS`" step) → Scout optional →
Monitor → personal repo. Each cycle-sized.

## 11. Private kage, curated public showcase

Chirag: a version to show the public (portfolio), and one that helps him, local, private.
Some things already public about kage he does not like.

1. **Hiding in the current public repo doesn't work** — history, clones, forks, archives keep
   it. A **new public repo with fresh history** starts clean.
2. **A showcase is not a smaller copy.** Readers look at a README, two or three design docs,
   code with tests — not an 85-cycle CLAUDE.md header, backlog notes or the Kaggle result.
3. **Export by allowlist, not blocklist** — only approved files go public; anything new is
   private by default. kage's own fail-closed gate idea applied to itself.

**Do first, separately:** a known network exposure is described in already-public docs
(Cycle 69 / backlog). **Fix the exposure on the Mac itself**; making the repo private does
not un-publish it.

Sequence: fix exposure → make `Chirag-Mokashi/kage` private (check what links to it first:
resume, Kaggle writeup) → new public repo from an allowlist export → a one-way refresh script.

**Open:** what exactly does Chirag not want public? That answer defines the allowlist.

## 12. One project, several portfolio slots

Chirag: kage is several projects' worth of work but reads as one. **Answer: don't describe
one repo several ways — extract the parts that genuinely stand alone**, each installable with
its own README and tests, each showing a different skill, each "used by kage".

| Candidate | Skill shown | Readiness |
|---|---|---|
| **Privacy gate** — reversible PII masking for LLM calls | security engineering | strongest: `gate.py`+`pii.py`+`redact.py` ≈ 445 lines, import-level deps only on each other (lazy imports for audit / FM stage still to check) |
| **Fine-tuning study** (Cycle 65) — 14B QLoRA: +28pp in-distribution, flat on target; loop-guard fixed what tuning didn't; *behaviour vs skill* | ML research | needs write-up + code release, no new building |
| **Fake-test detector** (Cycle 62) — "does this AI-written test test anything?" | AI eval tooling | ~850 lines in `scripts/probes/self_correcting_pipeline.py`; needs packaging |
| **kage** itself | systems / architecture | flagship |

Line drawn against §10: agents sharing kage's invariants stay inside; a library with a stable
interface and life outside kage earns its own repo and becomes a kage dependency.

Guards: each must work **without kage** (pip install, 10-line example, README for a stranger)
or it reads as padding. One at a time, gate first (security code → its own cycle).

## 13. kage as a private workshop that ships public repos

Chirag's latest reframe: kage stops being the context broker and becomes his **private
general support agent**, which researches (what's nice, what works, what's happening —
as kage already does with GitHub repos and web research) and **ships public repos**: the
context broker, skills, the gate. Being known for those is the public face.

```
   kage (private — knows Chirag, never published)
     Scout ........ what's happening, what works, what people need
     Possibility .. what's newly possible, old ideas whose time came
     Smith ........ builds and maintains what ships
     Librarian .... what Chirag already knows and has proven
     Orchestrator . weighs them, brings the decision
          │
          ▼  every release is a write action → Chirag approves, through the gate
   Public repos
     context broker · privacy gate · skills · fine-tune study · ...
```

**Why it works:** CLAUDE.md already calls BROKER "mechanism, **v1**" — shipping the broker
and keeping kage as the COMPLEMENT is the natural v2. Privacy gets simpler (nothing public by
default). The process itself is the story.

**Guards:**
1. **Every shipped repo is a promise** (issues, PRs, deps, security reports). Few and alive
   beats many and abandoned — Smith's maintenance role matters as much as Scout's research.
2. **Trending ≠ where we add something** (skeptical). Ship where there is proven,
   measured work; let trends set the order.
3. **Authorship will be probed.** Repos are largely AI-built; the honest strong answer — Chirag
   designs, reviews every step, keeps a correction log — should be visible in each repo.
4. **Licensing:** no Odysseus (AGPL-3.0) code in anything shipped.
5. **Publishing is irreversible-ish → always human-approved**, as every kage write action is.

Order: fix exposure → private → ship **one** repo (the gate) **by hand** first, to learn
what the pipeline needs before kage automates it.

## 13c. Direction confirmed (2026-10-25): private kage, many small shipped repos

Chirag's own statement of the goal, which refines §10, §11 and §13:

> kage will be a personal thing I keep working on. Meanwhile we open new repositories and
> ship skills and any small parts we can — so (1) we have the whole context thing, and
> (2) we get reach where people only require specific things. My GitHub profile becomes
> multiple repos, and we can show that kage shipped them.

```
   kage (private, ongoing) ─ the personal profile, keeps growing
        │ extracts and ships
        ▼
   public repos ─ each small, standalone, one job
     skill · skill · plugin · mod · privacy gate · context broker
        │
        ▼
   GitHub profile ─ many repos, each "shipped from kage"
```

**Reframes §10:** the split line is **personal vs shippable**, not core-vs-optional-agents.
The broker is pulled *out* as its own project; kage becomes "broker + personal layer".
Dependency direction: gate ← broker ← kage; nothing personal flows down.

**Ship forms and first candidates:**

| Form | What it is | Candidates |
|---|---|---|
| Skill | instruction file for Claude Code | `research-verification`, `test-strategy`, `render-alternates`, cross-model-review rule (each de-kage-d) |
| Plugin | bundle: skills + commands + hooks + MCP config | broker plugin (MCP server + recall/remember); dev-workflow plugin (local writes, cloud reviews, corrections logged) |
| Mod | change to Claude's own interface | quota/seat status line (`claude_usage.py`, Cycle 81); privacy-receipt hook |
| Project | installable repo | privacy gate; context broker (memory + identity×project wall + gate + routing + MCP); fine-tune study; fake-test detector |

**Showing provenance if kage is private:** a profile README (`Chirag-Mokashi/Chirag-Mokashi`)
listing kage and everything it shipped; an "extracted from kage" line + how-it-was-built note
in every shipped repo; a public kage showcase (architecture, brain map, decisions) without
private code.

**Suggested order:** one skill → privacy gate → context broker; other skills/plugins/mods as ready.

**DECIDED 2026-10-26 (Chirag): shipped repos live on the personal account**
(`github.com/Chirag-Mokashi/<repo>`), not a GitHub org — each repo counts on the profile
directly, and the profile README does the grouping. Reversible: repos can move into an org
later with stars and history intact, if contributors join or a product brand is wanted.

**DECIDED 2026-10-26 (Chirag): kage stays public for now.** So "shipped from kage" links
straight to the kage repo, and the §11 private-repo + fresh-history showcase is deferred,
not dropped. Consequence unchanged by this choice: the network exposure described in public
docs must be fixed *on the Mac* (§11, §16 step 5).

**Open:** broker contents (is routing in?).

## 13d. A shipping pipeline — extract, de-personalise, verify clean, publish (2026-10-26)

Chirag: should an agent automatically take small parts of kage, make them ship-ready, and
verify them in a new environment so we know they work separately from kage?
**Status: needs more brainstorming — parked by Chirag, 2026-10-26.**

**Leaning: yes eventually, in three stages** — ship 1-2 by hand, turn the repeated steps into
a script, then hand the script to an agent. Research found nobody automating the full
extract → package → clean-verify → publish loop end to end.

```
   1. pick a part ........ judgement → agent / Chirag
   2. extract ............ Copybara or git-filter-repo (existing tools)
   3. de-personalise ..... strip paths, names, kage imports → kage's own privacy gate
   4. standalone tests ... the part's tests, running without kage
   5. clean environment .. fresh machine, no ~/.kage, no kage installed
   6. skill/plugin check . `claude plugin eval` (with vs without the plugin)
   7. README + provenance  model drafts, Chirag edits
   8. publish ............ always Chirag's approval
```

- **Extract:** Copybara (Google; Dagster runs a private hub → public spokes with it) for
  rule-based export; git-filter-repo `--subdirectory-filter` for one folder with history.
- **De-personalise:** run kage's own gate over the export, plus a hard fail on `import kage`,
  `~/.kage`, personal paths and name.
- **Clean environment:** the **Vivobook** — different OS, no kage, SSH already works — plus
  Linux CI.
- **Skills/plugins:** `claude plugin eval` re-runs each case without the plugin by default,
  which is exactly "does it add anything outside kage".
- **Behaviour vs skill (Cycle 65):** steps 2-6 and 8 are deterministic → a script; only 1
  and 7 need a model.

**Owner options:** (a) Smith — §13 already says Smith "builds and maintains what ships";
(b) a separate shipwright agent; (c) no agent — a skill + script run on demand.
Leaning (c) now, (a) once 2-3 ships went through cleanly.

Sources: [Dagster on Copybara](https://dagster.io/blog/monorepos-the-hub-and-spoke-model-and-copybara) ·
[git-filter-repo subdirectory](https://www.mintlify.com/newren/git-filter-repo/use-cases/extracting-subdirectory) ·
[GitHub: splitting a subfolder](https://docs.github.com/en/get-started/using-git/splitting-a-subfolder-out-into-a-new-repository) ·
[Claude Code plugin evals](https://code.claude.com/docs/en/plugin-evals) ·
[JetBrains agentization cookbook](https://www.jetbrains.com/help/air/agentization-cookbook.html)

## 13a. Can role-designated agents run in parallel?

**Yes — fixed roles are what make parallelism safe; on this hardware the bottleneck is the
model, not the agents.**

1. **Gathering runs in parallel; thinking mostly takes turns.** Most agent time is I/O
   (Scout fetching, Monitor reading AX events, Librarian searching memory, Smith running
   tests) and can run concurrently. Local *thinking* shares one Qwen3 14B in one Ollama on a
   24 GB machine — parallel requests are possible but each slows down and each needs its own
   context memory. Cloud-routed thinking parallelises up to rate limits.
2. **Roles make reading safe; writing stays one at a time.** Read-only roles cannot conflict.
   Writes already funnel through **Librarian, the sole memory writer**; `warm.json` is
   `flock`ed and SQLite has `busy_timeout` (Cycle 39). Many readers, one writer.
3. **The orchestrator is the fan-in.**

```
                 ┌─► Scout ....... fetch the web      ─┐
   question ─────┼─► Monitor ..... read activity       ├─► orchestrator ─► Chirag
   (fan-out)     ├─► Librarian ... search memory       │    (fan-in: weigh,
                 └─► Smith ....... run checks         ─┘     shortlist, decide)
                       │
                 local thinking: queued on the one Qwen3
                 cloud thinking: parallel, within rate limits
                 writes: only through Librarian
```

**Parallel over time, too:** Monitor continuous, Scout scheduled, Smith on demand,
orchestrator only when something needs deciding — the brain map's brainstem/PFC split.

**Open:** when several agents are ready to think at once, who gets the single local model
first? A fixed order lets the last speaker shape the outcome (§4 guard 3). Options: order by
trust weight (§5), by urgency, or let an urgent voice (security) pre-empt the queue.

## 13b. A GPU box on the LAN — more local thinking capacity

Context: the parallel-agents bottleneck (§13a) is one Qwen3 in one Ollama on a 24 GB Mac,
and Cycle 65-type work (fine-tuning) wants NVIDIA compute.

**Options weighed 2026-10-23:**

| Option | Verdict | Why |
|---|---|---|
| eGPU on the Mac (Tiny Corp **TinyGPU**, Apple-approved driver, early April 2026) | **not now** | Compute-only over Thunderbolt/USB4, NVIDIA Ampere+ / AMD RDNA3+. Only **tinygrad** can use it — **not Ollama, llama.cpp or MLX**, i.e. not kage's stack. Experimental; NVIDIA needs Docker Desktop. Revisit if Ollama/llama.cpp gain support. |
| **Separate Linux box with an NVIDIA card on the LAN** | **preferred** | Runs Ollama normally; kage on the Mac calls it over the network. No Thunderbolt limit, standard software, and a second "brain" for parallel agents. Same pattern as the Vivobook thin client (Cycle 74). |
| Rent cloud GPUs | for occasional jobs | Fine-tuning once a cycle, not daily inference. |

**Design questions if pursued:**
- **Privacy:** the box is still "local" (Chirag's LAN), but it is a *second machine* — the
  Cycle 75 device-awareness question ("what does *stayed local* mean?") applies. Receipts and
  the gate must treat it as a declared, known peer, not as the Mac.
- **Routing:** does the Layer 4 router gain a third tier (Mac-local / LAN-GPU / cloud)? Which
  agents get the big box (§13a's queue-order question)?
- **Exposure:** a new always-on LAN host; same key-only SSH, LAN-scoped posture as the Mac and
  Vivobook, and its model endpoint bound to the LAN only.
- **Power/noise/cost** vs renting.

## 13e. The agent roster — jobs, hierarchy, naming (2026-11-03)

**Status: BRAINSTORM, nothing locked.** Chirag: *"we need to build a roster of agents with
small jobs so they can function collaboratively"*, with a hierarchy and **new names for the
agents**. Order agreed: jobs first, then roster and hierarchy, names last — a name describes
a job that already exists. Chirag asked for more web research on jobs and hierarchy (done,
below) and **"our own naming scheme for each agent"** (direction not yet chosen).

### What triggered it — a live example (2026-11-03)
Travel Mode was switched on and the Mac was on the Pixel hotspot. Three small jobs surfaced
that no agent owns: **which network am I on** (macOS shows the SSID as `<redacted>` to CLI
tools; `networksetup -setairportnetwork` failed `-3900` while already associated, and the
internet probe still returned HTTP 200); **a fact went stale** — the hotspot handed out
`172.28.114.229` / gw `.209`, not the `10.98.183.x` the Cycle 72 doc recorded on 2026-09-15
(Android appears to pick a new hotspot range); **reachability changed silently** — every
LAN SSH key is pinned to `192.0.2.0/24`, so Vivobook/phone ↔ Mac SSH died on the hotspot.

### Agents as ID cards (state of the roster before any redesign)

```
   SCOUT ....... the outside world                         BUILT (Cycle 14)
     • fetch from 5 sources  • local shortlist  • cloud digest → Librarian
   LIBRARIAN ... memory                                    BUILT (Cycle 15)
     • distil and judge  • human approval queue  • the ONLY memory writer
   MONITOR ..... your behaviour                            BUILT (Cycle 16), paused
     • watch app switches  • screen OCR fallback  • daily digest
   LEARNER ..... kage learn (Layer 6)                      BUILT (Cycle 22)
     • read kage-corrections  • rewrite prompts  • Librarian learns from approve/reject
   GATE ........ privacy, the reflex                       BUILT (Cycles 27/85)
     • mask secrets  • detect names  • cannot be overruled (bounded override)
   SMITH ....... refines, corrects, upgrades                PROPOSED (Cycle 88), name+scope OPEN
   ORCHESTRATOR  the host, like Vision                      PROPOSED, "the hole" (§9)
   POSSIBILITY . what's newly possible                      IDEA (§8)
   SHIPWRIGHT .. extract and ship parts                     IDEA (§13d), maybe Smith's job
   ULTRON ...... the open adversary                         QUESTION (§15)
```

### Job inventory (draft — Chirag wants more research before it's settled)

| Area | Jobs | Owner today |
|---|---|---|
| Outside world | fetch sources, spot trends, check repo/licence claims | Scout (partly) |
| Memory | distil, approve writes, find stale facts, fix identity tags | Librarian (partly) |
| You | watch activity, daily digest, notice habits | Monitor (paused) |
| Learning | read corrections, improve prompts | Learner |
| Build quality | review local code, run tests, mutation checks, log corrections | by hand in sessions |
| Refining | fix what breaks, reduce future breakage, upgrade | Smith (proposed) |
| Shipping | extract, de-personalise, clean-machine verify, publish | nobody |
| Devices & network | which network, SSH reachability, hotspot fallback, device health | scripts, no agent |
| Privacy & security | masking, name detection, exposure checks (port 22) | Gate (masking only) |
| Inbox & calendar | mail brief, todos, calendar proposals | half-built (Cycle 86) |
| Possibility | dated rejections, resurfacing | nobody |
| Coordination | weigh voices, decide, report disagreements | nobody (the hole) |

**Added by the 2026-11-03 web research:** stall detection + re-planning (Magentic-One's
progress ledger) · idle-time preparation — tidy memory, pre-build the brief, re-index (Letta
sleep-time agents) · reviewer and tester as distinct roles (ChatDev) · a named command-runner
(kage has the agent loop, not the role) · memory transparency — show what's remembered and let
Chirag correct it (a personal-assistant builder's biggest trust win).

### Research findings (2026-11-03)

| System | Roster | What it adds |
|---|---|---|
| Magentic-One (Microsoft) | Orchestrator + WebSurfer, FileSurfer, Coder, ComputerTerminal | **task ledger** (facts, guesses, plan) + **progress ledger** (am I stuck?); re-plans on stall |
| Anthropic research system | lead + parallel subagents | each brief = objective · output format · tools · boundaries (an ID card); +90% vs single agent on internal eval, ~15× tokens; sequential early version was ~10× slower |
| MetaGPT | PM, architect, engineer, QA following SOPs | shared **message pool**, agents subscribe by message type instead of calling each other |
| ChatDev | programmers, reviewers, testers | reviewer/tester as separate roles |
| Letta sleep-time agents | main + background agent sharing memory | work while idle; paper reports ~5× less test-time compute for equal accuracy |
| Two-agent memory designs | chat + memory agent | confirms the Librarian split |
| Brooks subsumption (1986) | layered reactive control | all layers run at once; **lower layers keep working if a higher one fails** |
| HMAS taxonomy (arXiv 2508.12683) | 5 axes | control hierarchy · information flow · role delegation · **timescale** · communication |

Caveat: several figures are from secondary summaries; verify against the primary papers
before any of them drives a decision.

### Hierarchy — three options (none chosen)

- **(a) Brain-map layers** — leaning; derived from the locked `cognitive-architecture.md`, not
  invented. Refined by the research into five layers with timescales:

```
   EXECUTIVE ...... orchestrator: task ledger, progress ledger, re-plans    minutes
        │           (if it fails, everything below keeps running)
   COUNCIL ........ judgement voices, each with its own evidence            minutes–hours
        │           post findings to the board, never call each other
   WORKERS ........ small, scripted, always on                              seconds
        │           network · device health · clean-machine check · runner
   SLEEP-TIME ..... runs when Chirag is idle                                overnight
        │           tidy memory · pre-build brief · re-index · stale facts
   REFLEXES ....... cannot be overruled by anything above                   instant
                    privacy gate · exposure check
```

  Difference from Brooks, kept deliberately: in subsumption higher layers suppress lower
  ones; here the reflex layer must win against everything — the awareness doc's **bounded
  override**.
- **(b) Flat council + host** — simpler; small factual jobs end up "debating".
- **(c) Departments with leads** (e.g. Librarian leads memory workers) — scales, but adds
  middle management early.

VisionQuest mapping: council = JARVIS / FRIDAY / EDITH; workers = DUM-E / U; the reflex is
the one rule even Vision cannot override.

### Naming — Chirag wants "our own naming scheme for each agent"

**DECIDED 2026-11-04 (Chirag): no shared scheme. Each agent is named when it ships, from any
source** — persona names, Japanese words and plain English can sit side by side; *"it's not
necessary everything should be from One Piece."* So §15's "personas vs job titles" is answered
per agent, not globally, and the scheme directions below stay as a pool of ideas, not a rule.
**Smith's front-runner: Franky** (One Piece — the Straw Hats' shipwright, who built and keeps
upgrading the Thousand Sunny, an inventor of small machines, a cyborg who upgrades himself,
trained under master shipwright Tom): one name for maker (A), maintainer and shipper (B).
Confirmed or replaced when Cycle 88 ships. Caution kept: a character name is fine for an
internal agent; anything *published* (target B products) gets a plain name, to avoid
trademark trouble.

Names come after the roster settles; the *scheme* can be picked first. Suggested rules: one
role noun per agent (as Scout/Librarian are); short and CLI-friendly (`kage <name> run`); the
scheme shows the tier (the show names the main AIs, labels DUM-E/U). Directions offered, none
chosen: **(i) shadow theme** (*kage* = shadow); **(ii) the house** — a household like Vision's
mansion (steward, keeper, watchman, smith, groundskeepers); **(iii) Chirag names each one** and
the names are checked against the rules. Earlier-offered Japanese words also stay live:
鍛冶 *kaji* (smithing), 蔵 *kura* (storehouse), 守り *mamori* (protection), 斥候 *sekkō* (scout),
番人 *bannin* (watchman). Smith's own rename is already open (memory
`project_smith_is_the_refiner`: keep Smith / Wright / Temper / Forge).

**Rename cost:** CLI commands, `dev.kage.*` launchd labels, memory project names, docs — one
cycle, so name everything once and rename in a single pass.

**Next:** settle the job inventory → choose hierarchy → choose naming scheme → name each agent.

Sources: [Magentic-One](https://microsoft.github.io/autogen/stable/_sources/user-guide/agentchat-user-guide/magentic-one.md.txt) ·
[Anthropic multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system) ·
[HMAS taxonomy](https://arxiv.org/abs/2508.12683v1) · [MetaGPT](https://www.alphaxiv.org/overview/2308.00352) ·
[Sleep-time compute](https://arxiv.org/html/2504.13171v1) · [Letta sleep-time agents](https://docs.letta.com/guides/agents/sleep-time-agents) ·
[Subsumption architecture](https://en.wikipedia.org/wiki/Subsumption_architecture) · [M2A memory agent](https://arxiv.org/pdf/2602.07624)

## 13f. Smith's purpose decided by the goal, not the name (2026-11-04)

Chirag reframed the Smith brainstorm around what he actually wants: *"something so we can
either make it build cockpit, widgets and anything small that might be useful without our
HITL, or we build an agent that starts shipping small parts of kage as individual products —
so we need to decide everything based on it."*

**DECIDED 2026-11-04 (Chirag: "fine, let's focus and ship A so we always have something
moving"):**
- **One engine, two targets.** Smith = the maker loop: pick a small job → generate → verify →
  fix → verify … → boundary. No HITL inside the loop (already Cycle 87 D2).
- **Target A first — build cockpit widgets and small tools for kage.** Reversible, private,
  fast feedback, and its verifier (gate v2) is being built in Cycle 87.
- **Target B later — ship parts of kage as products (§13d)**, reusing the same loop with a
  stricter verifier (gate scan, clean-machine test, `claude plugin eval`).
- **Path to A:** finish Cycle 87 S3–S6 (w4 provider-quota widget, browser test, registry, doc
  counts) → Cycle 88 Smith. Cycle 88 is blocked on 87 by design: the gate must tell a working
  widget from a broken one (measured 0/5 before) before anything generates unreviewed.

**What this settles for Smith's open scope** (memory `project_smith_is_the_refiner`):
scope = **both, in order** (A then B); his evidence = gate verdicts, failing tests, the
correction log, and which shelf widgets Chirag keeps or removes (→ §5 trust weights);
reviewer/tester become **his verifiers** (worker-tier scripts), not council agents;
shipwright becomes **his second target**, not a separate agent. **Name still open** (§13e
naming pass).

**Still open — Chirag's call:**
1. ~~**Experimental shelf for A**~~ — **DECIDED 2026-11-04 (Chirag): "they don't go live for now."** Cycle 87 D2 stands unchanged: Smith iterates unreviewed, a human approves go-live. Original option, kept for the record: widgets go live automatically into a labelled sandbox area of
   the cockpit, removable in one click; only promotion needs Chirag. Would amend locked
   Cycle 87 D2 (HITL at go-live). Matters for Cycle 88, not 87.
2. **B's boundary:** one approval tap at publish (recommended — public, irreversible, and
   kage's write-action rule) vs none.

## 14. Prior art (from the research pass)

| Line of work | Gist | Caveat |
|---|---|---|
| Multiagent Debate (Du et al., ICML 2024) | instances critique each other over rounds | 2025 re-evaluation: does not reliably beat self-consistency at matched compute; **heterogeneous** models help |
| Mixture-of-Agents (Together AI, ICLR 2025) | layered proposers + aggregators across different LLMs | ~50-line reference impl, Apache-2.0 |
| Multiagent Finetuning (ICLR 2025) | a society of models, each trained on its own interaction data; specialises, keeps improving | weight-level, costly |
| Multi-Agent Evolve / CoMAS (2025) | Proposer/Solver/Judge co-evolution via RL; intrinsic rewards from discussion | small-model results |
| Small critic → large generator (2025-26) | RL-trained small critics beat GPT-4o self-critique; *Steer, Don't Solve* +5.6-16% SWE-bench | critics trained on **execution ground truth**; untrained small-model opinions are noise |
| TextGrad / DSPy / GEPA / AgentGrad | one agent's critique edits another's prompt | kage already does this: `kage learn` (ProTeGi) |

Figures from search-summary reads, not full papers — verify before locking anything.

## 15. Open questions & parked thoughts

**Parked by Chirag (not yet shared):**
- A "bigger concern" held for later (raised while discussing learned weights, §5).
- "Another thought" held for later (raised while asking for this doc update).

**Open:**
1. Who is kage's Vision — the orchestrator, or Chirag? (Workshop model suggests orchestrator
   decides *proposals*, Chirag decides *releases*.)
2. A kage Ultron — a deliberately adversarial voice the gate must out-argue in the open?
3. Personas or job titles? (EDITH-as-fun may be the point.)
4. Name and boundary of the possibility agent; does it subsume dated-rejection tracking?
5. Weight mechanics: per-agent scalar, per-topic, or per-agent × task-class (router classes)?
6. What exactly should never be public (§11 allowlist)?
7. Reconcile with the awareness doc's tension: orchestrator v1 non-goals ("no notifications")
   vs the JARVIS doc's interrupt-threshold keystone.

## 16. Hand-off steps (need the Mac)

1. ~~**Log the correction**~~ — **DONE 2026-10-23** via `kage remember --project
   kage-corrections`, reworded to cover the fan-site EDITH error the frames exposed.
2. ~~**Frame-by-frame pass**~~ — **DONE 2026-10-23.** The episode file was on the Vivobook
   (`Downloads`), copied over SSH to the session scratchpad. SDH subtitles extracted →
   1 fps frames → kage's own `_vision_ocr` (positive-controlled) → visual confirmation. Result
   in §2. Frames and the file stayed out of the repo.
3. ~~**Find and commit `docs/orchestrator-brainstorm.md`**~~ — **withdrawn**: it is
   deliberately gitignored (§9).
4. **Commit Smith** if it exists only locally.
5. **Fix the network exposure** (§11) before any visibility change.
6. **Decide** the `research-verification` edit (§3) and the §11 allowlist.

### Sources

- VisionQuest (Wikipedia) — https://en.wikipedia.org/wiki/VisionQuest
- The Review Geek, S1E1 — https://www.thereviewgeek.com/visionquest-s1e1review/
- Laughing Place, Ep 1 — https://www.laughingplace.com/disney-entertainment/visionquest-episode-1-recap/
- Showsnob, Ep 1 — https://showsnob.com/visionquest-episode-1-recap-and-review
- TVLine, Eps 1-2 — https://www.tvline.com/2286169/visionquest-premiere-recap-episodes-1-2-explained/
- Ready Steady Cut, Ep 1 — https://readysteadycut.com/2026/10/14/visionquest-season-1-episode-1-recap/
- Collider, Ep 1 — https://collider.com/visionquest-episode-1-recap-disney-plus/
- Du et al. — https://arxiv.org/abs/2305.14325v1 · MAD re-evaluation — https://arxiv.org/abs/2502.08788v3
- Mixture-of-Agents — https://github.com/togethercomputer/moa
- Multiagent Finetuning — https://arxiv.org/abs/2501.05707
- Multi-Agent Evolve — https://arxiv.org/html/2510.23595v1 · CoMAS — https://arxiv.org/pdf/2510.08529v2
- Small critic → GPT-4o — https://alphaxiv.org/overview/2506.22157v1 · Steer, Don't Solve — https://arxiv.org/pdf/2606.21811
- TextGrad — https://arxiv.org/pdf/2406.07496 · AgentGrad — https://arxiv.org/pdf/2609.00621

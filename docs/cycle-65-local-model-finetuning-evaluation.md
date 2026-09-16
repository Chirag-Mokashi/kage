# Cycle 65 — Local-model headroom + fine-tuning evaluation

*Status: **COMPLETE — GATE 4 FAILED, honestly (2026-09-04).** Gates 1 and 2 PASS; GATE C0 FAILED (prompt engineering did not close the gap); GATE 3 shipped at 291/300 as a documented deviation; §6.6 proved the cockpit deployment path equivalent to the measurement path; Phase D trained a real 14B LoRA on the full harvest and measured it two ways. **Result: +28.4pp on Phase C's own held-out set, flat on A5 — the category the cycle exists to fix.** The tune learned the task generator's distribution, not the habits. ckpt-200 is safe but useless on A5 (-0.3pp overall, A5 pass@5 unchanged); ckpt-500 buys a bigger in-distribution win and regresses (-3.7pp overall, A5 pass@5 -12.5pp) by leaking explanatory text into terse answers — the pilot's own output-shape overfitting returning. The toolchain (14B QLoRA -> GGUF -> Ollama) is proven end-to-end; the training-data SOURCE is the open question, not the mechanism. **Phase E1 (2026-09-04) then tested the cheaper lever — change the system's bias, not the weights: a deterministic guard in run_agent's loop. The narrow variant (G1, empty-result pushback) is exactly flat on the full suite — free and safe, benefit unproven at n=70; the aggressive variant (G2) is net negative (-15pp on A3). Its one verified mechanism win separates BEHAVIOUR (loop-shaped, ~10 lines fixed it) from SKILL (knowledge, no guard reaches it). Parked as future Layer 6 work with the agent-trajectory capture wire — see docs/backlog.md 2026-09-04.***
2 models, live) and Phase B (B5-B9, live, at both 0.6B and real 14B scale) are complete
with real evidence. **Phase C is now gated behind a new Phase C0 (§5.5)** — a
grounding audit of A5 on 2026-09-01 found a test bug inflating the category's failure
rate, established that its triage half never produced a single format error in 80 trials,
and showed the largest remaining `qwen3:14b` failures are on genuinely contestable
questions. C0 tests whether a prompt fix plus Layer 6 closes what's left, before any
training data is authored. See the DoD checklist (§8) for the full, dated evidence trail.*
*Date: 2026-08-29, execution 2026-08-31/2026-09-01*
*Discipline: Phase A follows `scripts/probes/`'s established cloud-authorship exemption
(precedent since 2026-08-12, unobjected). Phase B (`scripts/experiments/`) does **not**
inherit that exemption automatically — `scripts/experiments/README.md` records that Cycle
60 got Chirag's explicit go-ahead before using it, and the test-strategy skill says
directly not to assume it carries over. **Phase B needs that same explicit go-ahead before
`cycle65_lora_spike.py` is written — ask at the start of Phase B, don't assume it here.**
Any code that ships into `src/kage/` goes through the full 7-step gate regardless.*

---

## 1. Why this cycle exists

The trigger was external: the "Umi" local-assistant video whose creator claimed, in a
comment, to have fine-tuned a ~9B Qwen model for voice-command control
(`project_local_jarvis_clone_sweep_20260824`). The question that followed was simple —
**do people really fine-tune local models for this, how, and should kage?**

The research pass (2026-08-29, `project_finetuning_local_model_research`) answered the
first two: yes, it is a mature practice with real tooling. It did not answer the third,
and the third is the only one that costs anything.

**This cycle exists to answer the third question with numbers instead of intuition.**

### 1.1 The premise check that reshaped the whole cycle

The obvious cycle design — "build a fine-tuning pipeline, measure the improvement" —
rests on a premise nobody has checked: *that there is a gap worth closing.*

There is direct evidence against it. `docs/local-tier-real-usecase-suite-2026-08-09.md`
already ran an 11-task suite explicitly rescoped to kage's **real** local-tier job
(bash-command generation mirroring `run_agent`, status parsing, tool-call JSON,
arm routing) with `think:false` to match the real call sites:

```
                        qwen3:14b   qwen3.5:9b-mlx   fm respond
  F bash commands          3/3          3/3            0/3
  G status interpretation  3/3          2/3            2/3
  H tool-call JSON         2/2          2/2            2/2
  I arm routing            3/3          3/3            3/3
  ------------------------------------------------------------
  TOTAL                  11/11        10/11          7/11
```

**`qwen3:14b` swept it.** On kage's own measurement of kage's own job, the local tier
has no measured failure surface at all. Fine-tuning a model that scores 11/11 is
optimizing a number that is already at its ceiling — the tune would have nothing to
learn from and the eval nothing to detect.

> **Correction to that baseline, found at execution start (v3).** Category I (arm routing,
> 3 tasks) asked the model to *predict which arm a query routes to* — but
> `arms._detect_arms` (`arms.py:376-408`) is **pure Python keyword matching**. It never
> calls a model. Those 3 tasks measured a synthetic proxy that corresponds to nothing kage
> does. **The honest baseline is 8/8 on genuine model-invoking call sites, plus 3/3 on a
> task kage never performs.** This does not overturn the premise — 8/8 is still a sweep,
> and the headroom question still stands — but the baseline is 27% smaller than it
> appeared, and a doc that cites it should cite the real number.

Two readings, and the cycle must distinguish them before spending anything:

- **(a) The model is genuinely good enough** for what kage asks of it → fine-tuning is
  wasted effort, and the honest deliverable is a documented "no."
- **(b) The suite was too easy** and the real failures live in cases it never probed
  (multi-step trajectories, long context, adversarial distractors, kage's own
  vocabulary) → there is headroom, and it needs to be *located* before it can be closed.

**Chirag's own framing names exactly this:** *"a wide range of tests to know actually how
much of we can actually change things."* The headroom measurement is not a preliminary to
the real cycle — it **is** the first half of the real cycle.

This is [[project_skeptical_operating_value]] applied to kage's own plan: doubt the
premise before building on it.

### 1.2 Three corrections to what was believed before this plan

Recorded because each one changes a decision, per the honesty discipline the last several
cycles have run on:

1. **A 9B Qwen does exist, and it is already on this machine.** An earlier pass in this
   session said "no official Qwen3-9B exists" — true of the *Qwen3* lineup
   (0.6B/1.7B/4B/8B/14B/32B), but incomplete. `ollama show qwen3.5:9b-mlx` reports
   **9.4B parameters**, `qwen3_5` architecture, tools + thinking + vision capable. The
   Umi creator most likely meant this. It is also *already benchmarked here* (10/11 on
   the suite above), which makes it a free extra data point, not a new unknown.
2. **`mlx-lm`'s Qwen3 LoRA support is genuinely unresolved, not merely undocumented.**
   `LORA.md`'s supported-family list names **Qwen2 and not Qwen3** (rank-2, vendor doc).
   But `mlx_lm/tuner/utils.py::linear_to_lora_layers` attaches adapters generically to
   `nn.Linear` with no per-architecture allowlist, and `qwen3.py` is a first-class
   inference architecture in the same repo (rank-1, code). Reads like doc lag — but
   "reads like" is not evidence, and this is cheap to settle by running it.
3. **The correction corpus is far too small to fine-tune on as-is.** `kage-corrections`
   holds **20 entries across 259 lines** total (`grep -l '^project: kage-corrections$'`).
   Published function-calling fine-tunes use 10³–10⁴ examples (xLAM: 60,000). Twenty is
   not a small dataset; it is not a dataset. Any plan that assumed "we already have the
   training data" was wrong.

---

## 2. What this cycle is and is not

**Is:** an evidence-gathering cycle with a build phase gated behind its own findings.
Measure the ceiling → prove the toolchain → only then consider building.

**Is not:** a commitment to ship a fine-tuned model. Three pre-registered gates can each
end the cycle early with a documented "no," and **ending at Gate 1 with a well-measured
'the local model is already good enough' is a successful outcome**, not a failed cycle.

**Explicitly out of scope** (Chirag's instruction, 2026-08-29): *"keep the manual part of
me giving it via kage cockpit for now."* No automated data-collection pipeline, no
capture harness wired into the cockpit, no auto-labelling. Where human-supplied data is
needed, Chirag supplies it by hand through the cockpit. This is a real scope boundary,
and it is what keeps Phase C from silently becoming its own cycle.

**Also out of scope:** changing kage's default model, touching `_triage_simple`'s backend
selection, or any `src/kage/` change at all before Gate 3. Phases A and B write only to
`scripts/`.

---

## 3. Shape

```
   PHASE A                PHASE B               PHASE C            PHASE D
   Find the ceiling       Prove the toolchain   Build the data     Measure
   (probes)               (experiment)          (manual/cockpit)   (held-out)

   wide adversarial  ──▶  can we even LoRA  ──▶ generate the  ──▶  same eval,
   eval, pass@k           Qwen3 on 24GB?        training set       before/after
        │                      │                     │                  │
        ▼                      ▼                     ▼                  ▼
    ┌────────┐            ┌────────┐            ┌────────┐         ┌────────┐
    │ GATE 1 │            │ GATE 2 │            │ GATE 3 │         │ report │
    │headroom│            │toolchain│           │ enough │         │ honest │
    │ found? │            │  works? │           │  data? │         │ delta  │
    └────────┘            └────────┘            └────────┘         └────────┘
      no → STOP             no → STOP             no → STOP
      (documented)          or pivot base         (documented)

   A and B are INDEPENDENT — run B while A is being scored. B's answer is
   useful even if A stops the cycle (it tells us what is possible later).
```

---

## 4. Phase A — find the ceiling

**Goal:** locate where `qwen3:14b` actually fails at kage's real job, or prove it
doesn't. This is a **probe** in the test-strategy skill's taxonomy (gray box — a
suspected weakness, exercised through the real interface), living in
`scripts/probes/probe_local_ceiling.py`.

### 4.1 Why the existing suite isn't enough

The 11/11 suite was correctly scoped (it fixed an earlier suite's wrong premise about
what the local model is *for*) but it is **11 single-turn tasks at n=1**. Its own doc
names the gap plainly: *"11 tasks, single trial each — same sample-size caveat as the
prior two suites."* A single sample cannot distinguish "reliably correct" from "got lucky
once," and single-turn tasks cannot surface the failure mode that matters most for
`run_agent` — **drift across a multi-step trajectory**.

### 4.2 The grounding rule — installed after two categories failed it

Both the prior suite and this pitch's own v2 shipped a category that **looked** grounded
and wasn't (§1.1's correction, and v2's A4 — the same mistake, made independently, twice).
The failure is cheap to make and expensive to discover late, so the guard is mechanical:

> **Every task must name the exact function that would send this prompt shape to a model,
> with a file:line.** If no such function exists, the task is measuring a proxy, not kage —
> cut it. "kage does something like this" is not grounding.

Applied to v2's seven categories, this **invalidated A4 outright**: arm routing never
reaches a model. Its 10 slots are redistributed rather than replaced (Chirag's call,
2026-08-29) — deepening pass@5 confidence on the two highest-signal categories beats
inventing an eighth to keep a round number.

### 4.3 Test design — technique-driven, not improvised

Per the test-strategy skill §2, cases are chosen by technique, not by whatever comes to
mind. **~70 tasks across 5 categories**, each naming the real dispatch it mirrors:

| # | Category | Real call site (verified) | Technique | ~n |
|---|---|---|---|---|
| A1 | Triage rating (single digit) | `router._triage_simple` → `router.py:84-87`, `/api/generate`, `think:false` | Boundary value — cases that should score 1, 2, 3 across the `auto_triage_max_simple=2` cutoff | 12 |
| A2 | Agent tool-call: **JSON well-formedness + bash correctness, two-level grade on one output** | `engine.run_agent` → `engine.py:305-322`, `/api/chat` + `_BASH_TOOL`, `think:false` | Equivalence partitioning + **real execution** as the oracle; includes the no-tool-needed negative case | 20 |
| A3 | **Multi-step trajectory** | `run_agent`'s `for _ in range(max_steps)` loop, `max_steps=10` | State transition — does step 4 still respect the step-1 constraint? | 12 |
| A4 | **Long context** | `run_agent` passes `options.num_ctx` = `ollama_num_ctx`, default **16384** (`engine.py:306`) | Boundary value — fill 25% / 50% / 90% of the window, ask something answerable only from the far end | 10 |
| A5 | **Format compliance under pressure** | Same call sites as A1 and A2 — the stress condition is the variable, not the site | Negative testing — the failure mode `fm respond` died on (right answer, wrong format) | 16 |

**Why v2's separate "tool-call JSON" category is folded into A2.** They are not
independent categories — they are two gradings of *one* model output. In `run_agent`, the
model emits a single `tool_calls` entry; whether the JSON is well-formed **gates** whether
the bash command inside it can be graded at all. Scored separately, a malformed-JSON
failure would be counted twice: once as a JSON failure and once as an unmeasurable bash
task. A2 now grades each output at two levels and reports them as **one** category with a
structural breakdown.

**A5 deliberately reuses A1's and A2's call sites.** It is not a new task type; it is those
same dispatches under inputs that pull toward prose. Stated explicitly because Gate 1
treats categories as independent evidence, and A5 is not independent of A1/A2 — see §4.5.
It earns a row anyway because "does format hold under pressure" is a genuinely separate
question from "is the answer right," and it is the failure the "Small Models, Big Tasks"
paper (EASE 2025, arXiv:2504.19277) found *survives fine-tuning* — *"struggle significantly
with adhering to the given output format."* If that reproduces here it is both a headroom
finding and a warning about what a tune can and cannot fix.

### 4.4 A live hazard the harness must sidestep: the D3 two-key split

`router._triage_simple` reads **`cfg["model"]`** (`router.py:84`). `engine.run_agent` reads
**`cfg["ollama_model"]`** (`engine.py:305`). These are different keys, both defaulting to
`qwen3:14b`, both currently unset in the real config — this is open backlog item **D3**,
with a strict-`xfail` executable record in `tests/test_ask_pipeline_drift.py`.

**Consequence for this cycle:** a harness that reads config the way kage does would let A1
and A2/A3/A4/A5 silently run against *different models* the moment either key is ever set —
producing a cross-category comparison that looks valid and isn't. **The harness pins the
model explicitly per run and never reads either config key.** The model under test is a
harness parameter, not an inherited setting.

### 4.5 Rules the harness must follow

Each of these is a correction of a documented past mistake, not a precaution:

- **pass@k with k=5**, not n=1. Report the *distribution*, not a single score. A task
  passing 3/5 is a finding — the test-strategy skill: *"a check that passes 2 of 3 times
  has told you something real."*
- **`think:false`**, matching the real call sites (`_triage_simple`, `run_agent`). The
  local-tier suite established that timing conclusions invert without this.
- **Raw HTTP to Ollama's `/api/generate`**, never `ollama run` piped through a terminal.
  The expanded-suite doc records a real false-FAIL caused by terminal line-wrapping
  corrupting generated code.
- **Deterministic grading wherever possible** — execute the bash commands, parse the
  JSON, regex the digit. **No model grades another model's output in this cycle.**
  Judge-model hygiene (§6.3) forbids same-family judging, and introducing a cloud judge
  would add a second uncontrolled variable to a measurement whose entire purpose is
  precision.
- **Answer key written before any run.** Same discipline the expanded suite used.
- **Both local models measured** (`qwen3:14b`, `qwen3.5:9b-mlx`) — the 9B is already
  installed, already the likely subject of the Umi claim, and costs one extra loop.

### 4.6 GATE 1 — pre-registered, written before results exist

> **Proceed past Gate 1 only if at least one category shows `qwen3:14b` passing *strictly
> below* 70% of its tasks at pass@5 (i.e. failing on more than 30%), AND that failure is
> on a path kage actually depends on.**

If every category lands at or above 90% pass: **stop the cycle.** The deliverable is a
documented "the local tier is already at its ceiling for kage's job; fine-tuning has
nothing to close," which retires the question properly instead of leaving it to resurface
every time another Umi video appears.

**70%–90% pass, inclusive on both ends, is the genuinely ambiguous band** — and it
includes the exact 70% boundary, deliberately, so there is no gap between "proceed" and
"stop" for a category that lands precisely there. Pre-registered call: treat the whole
band as **stop, but record the specific weak category** as a backlog item — a marginal
gap does not justify a training pipeline, but it does justify a targeted prompt fix, which
is what Layer 6 already exists to do. (Given ~70 tasks at pass@5, a category sits on
40–60 sub-trials — thin enough that a result landing exactly on this boundary is a
realistic outcome, not a hypothetical one; that thinness is itself a reason to keep the
band wide rather than sharpen the cutoff.)

---

## 5. Phase B — prove the toolchain (independent of A)

**Goal:** settle empirically whether a LoRA/QLoRA fine-tune of a Qwen3-class model is
even *possible* on this hardware, before any data work. This is an **experiment** (spike)
— `scripts/experiments/cycle65_lora_spike.py`. Throwaway; the deliverable is an answer.

Runs in parallel with A, because its answer is valuable **even if Gate 1 stops the
cycle** — it converts "we don't know if we could" into a dated, verified fact.

### 5.1 The four things it must prove, in order

| Step | Question | How it fails |
|---|---|---|
| B1 | Does `mlx-lm` install and import in an isolated venv? | Trivially, loudly |
| B2 | **Does `mlx_lm.lora` accept a Qwen3 architecture at all?** | Raises on unsupported arch — settles §1.2 finding 2 |
| B3 | Does a QLoRA run complete on 24GB unified memory? | OOM |
| B4 | Can the tuned adapter be fused and **loaded back into Ollama**? | Format/conversion break |

**B3 is the real risk and must not be estimated.** 4-bit 14B weights are ~7.5GB, but
optimizer state, activations, and gradient buffers are what actually kill a run, and they
scale with sequence length and batch size. (Cold review flagged that an earlier draft's
"~16GB for a 7B tune" figure here was an unsourced number dressed as a citation — the
original QLoRA paper's abstract only gives the headline 65B/48GB figure, not a 7B one, and
no other source for it was independently confirmed. Dropped rather than repeated
uncited.) A 14B tune on 24GB shared with the OS is plausible but genuinely uncertain —
that uncertainty is the entire reason this is a live measurement and not an estimate. The
spike measures it with `--batch-size 1` and a short sequence length first, then widens
until it breaks — the ceiling is the finding.

**B4 is the step most likely to be forgotten and most likely to invalidate everything.**
A fine-tune that cannot be served through kage's existing Ollama path is not usable by
kage — `_triage_simple`, `run_agent`, and every local call site dispatch through
`ollama_url`. If the adapter cannot round-trip back into Ollama, the whole approach needs
a different serving story and that changes the cost calculus entirely. **Prove B4 on a
throwaway 10-example tune before Phase C generates a single real training row.**

Use the **smallest viable model first** (Qwen3-0.6B or 1.7B) to prove the *pipeline*
end-to-end cheaply, then re-run at 8B/14B to find the memory ceiling. Proving the
pipeline and proving the scale are two different questions; conflating them wastes a day
when the first one breaks.

### 5.2 GATE 2

> **Proceed only if B1–B4 all pass at some model size.**

If B4 fails at every size, stop and document — the finding is "fine-tuning is possible
but not *deployable* into kage's current architecture," which is a genuine, reusable
architectural fact.

**B1–B4 RESULT at 0.6B (2026-08-31): ALL PASS.** `mlx-lm` 0.31.3 installs on a pinned
Python 3.12 venv (3.14 untested, avoided); Metal GPU detected; `mlx_lm.lora` accepts
`Qwen3ForCausalLM` with no exception, loss 4.357 → 1.101 over 20 iters at 0.599 GB peak;
the tuned model round-trips MLX → dequantize/fuse → llama.cpp GGUF → `ollama create`, and
answers `'1'` / `'5'` correctly through Ollama's real `/api/generate`. **§1.2 finding 2 is
settled: the `LORA.md` Qwen2-not-Qwen3 omission was doc lag, not a real block** — proven by
execution (rank 1), not inspection.

Two real toolchain gaps found and solved en route, both worth keeping:
- `mlx_lm.fuse --export-gguf` raises `ValueError: Model type qwen3 not supported for GGUF
  conversion` (`fuse.py:91-95` gates on `["llama", "mixtral", "mistral"]`). **MLX's own
  exporter gates by architecture even though its trainer does not.** Use llama.cpp's
  `convert_hf_to_gguf.py` instead, which fully supports Qwen3 (`conversion/qwen.py:159`,
  `@ModelBase.register("Qwen3ForCausalLM", "Qwen3Model")`).
- Fusing a 4-bit base without `--dequantize` leaves MLX quantization tensors
  (`model.embed_tokens.biases`) that llama.cpp cannot map (`Can not map tensor`). Fuse
  must dequantize first.

### 5.3 Scaling to 14B — what genuinely changes, and the plan

0.6B proved the *pipeline*. It cannot prove the *scale*, and 14B is not "the same test with
a bigger number" — five things change, three of them load-bearing. Real numbers, computed
from `mlx-community/Qwen3-14B-4bit`'s own `config.json`, not estimated:

| | 0.6B (proven) | 14B (kage's actual tier) |
|---|---|---|
| Params | 0.6B | **14.77B** (Ollama reports 14.8B) |
| Layers | 28 | **40** |
| Embeddings | tied | **untied** (`tie_word_embeddings: false`) — 1.56B params in embed + lm_head alone |
| Attention | — | GQA: 40 heads / **8 KV heads** |
| 4-bit on disk | 0.35 GB | **8.32 GB** (HF repo, measured) |
| **Dequantized f16** | **1.19 GB** | **~29.5 GB** ← **exceeds 24 GB unified memory** |
| Ollama's own build | n/a | Q4_K_M, 9.3 GB, ctx 40960 |

**The blocker is in the SERVING path, not training.** `fuse.py:78` calls
`dequantize_model(model)`, which materializes every weight in f16 — ~29.5 GB against 24 GB
of unified memory shared with the OS. `save()` is then called with `donate_model=False`, so
the model is *not* freed before saving, pushing peak higher still. The exact path that
worked at 0.6B is expected to OOM at 14B, and **that prediction is itself the first thing
to test, cheaply, rather than assumed** in either direction.

This makes B3 (training memory) and B4 (serving round-trip) genuinely separate questions at
14B, where at 0.6B they were both trivial. Training on a 4-bit base is ~8.3 GB resident plus
optimizer/activation overhead — plausible. Serving via fuse-dequantize is the part that
breaks.

#### Two candidate serving paths, one dead end

- **Path A — fuse → dequantize → GGUF → requantize to Q4_K_M.** What worked at 0.6B.
  Needs ~29.5 GB transient. Expected to fail; test it anyway because the prediction is
  cheap to check and being wrong in either direction is informative.
- **Path B — adapter-only, never fuse.** Ollama's Modelfile supports
  `ADAPTER /path/to/adapter`, keeping kage's existing `qwen3:14b` as the base and attaching
  ~30 MB of LoRA weights. **Sidesteps the memory wall entirely** and is the better
  architecture if it works (kage keeps one base model; adapters become swappable).
  Ollama's own import docs list MLX as a supported adapter source. Two real risks, both
  from Ollama's own documentation:
  1. Its supported-adapter architecture list is *"Llama, Mistral, Gemma"* — **Qwen3 is not
     named.** Same class of gap as MLX's GGUF exporter; may be stale docs, may be real.
  2. It warns *"it's best to use non-quantized (i.e. non-QLoRA) adapters"* — directly in
     tension with training on a 4-bit base.
  Plus a format gap already confirmed locally: **MLX writes `adapters.safetensors` with
  `model.layers.N.mlp.down_proj.lora_a` / `.lora_b`; PEFT/llama.cpp expect
  `adapter_model.safetensors` with `....lora_A.weight` / `.lora_B.weight` plus a
  `base_model_name_or_path` in `adapter_config.json`.** A name-mapping shim is required —
  small, but it must be built and verified, not hand-waved.
- **Dead end, stated so nobody re-derives it:** training on the **bf16** base to produce a
  "non-quantized" adapter per Ollama's advice. bf16 14.77B is ~29.5 GB just to *load*.
  Impossible on this hardware. If a non-quantized adapter turns out to be strictly
  required, the honest finding is that 14B fine-tuning is not deployable here — which is
  exactly the Gate 2 outcome §5.2 already contemplates.

#### Test order — cheapest disproof first

The expensive step (14B training) is deliberately **not** first. Path B's riskiest unknowns
(the format shim, and whether Ollama accepts a *Qwen3* adapter at all) are
architecture-dependent, not size-dependent — so they can be settled at **0.6B**, using the
adapter and Ollama model already sitting on disk from B1–B4, in minutes rather than hours.
Jugaad: answer the risky question with what's already built.

| Step | Question | Scale | Pre-registered pass criterion |
|---|---|---|---|
| **B5** | Does an MLX→PEFT name-mapping shim produce an adapter `convert_lora_to_gguf.py` accepts? | 0.6B | Script runs, emits a `.gguf` adapter without error |
| **B6** | Does Ollama accept an `ADAPTER` on a **Qwen3** base at all? | 0.6B | `ollama create` succeeds **and** the adapter demonstrably changes output vs. the untuned base (a create that silently no-ops is a FAIL, not a pass) |
| **B7** | Does 14B QLoRA training fit in 24 GB? | **14B** | Training completes; record peak memory. Start `--batch-size 1 --num-layers 8 --max-seq-length 512`, then widen until it breaks — **the ceiling is the finding** |
| **B8** | Does Path A (fuse+dequantize) survive at 14B? | 14B | Expected OOM. Record the actual failure mode and peak, don't just assert it |
| **B9** | Does the surviving path serve a 14B tune through Ollama? | 14B | Real `/api/generate` call returns the trained behavior, same bar B4 met at 0.6B |

**B6 is the pivot.** If it passes, Path B is the answer and B8 becomes a formality we can
skip or run for the record. If it fails, everything rides on Path A surviving B8 — and if
that OOMs too, Gate 2 fails at 14B, and the honest cycle output is *"fine-tuning works on
this hardware at small scale but is not deployable at kage's actual model size."* That is a
real, reusable architectural finding, not a failed cycle.

**Budget.** Disk: ~8.3 GB (MLX 4-bit) + ~29.5 GB (f16 GGUF, Path A only) + ~8.1 GB
(requantized) against **698 GB free** — not a constraint. Time: B5/B6 minutes; B7 the real
cost, plausibly 30–90 min including a ~8.3 GB download; B8/B9 30–60 min. Ollama holds the
single local model slot throughout, so kage's own local tier is unavailable while B7–B9
run — worth starting when the cockpit isn't needed.

**One methodological trap to avoid at 14B, named now.** kage runs Ollama's `qwen3:14b`
(Q4_K_M, from Qwen's official GGUF release). MLX's `Qwen3-14B-4bit` is a *different
quantization of the same underlying weights*. An adapter trained against MLX's 4-bit and
then attached to Ollama's Q4_K_M base is a base-model mismatch — Ollama's docs warn about
precisely this (*"use the same base model... otherwise you will get erratic results"*).
**B9 must therefore verify behavior, never just that the model loads.** A model that
loads and answers plausibly-but-wrongly is the failure mode this whole cycle exists to
catch elsewhere; it would be self-defeating to accept it here.

---

## 5.5 Phase C0 — the prompt-first gate (added 2026-09-01)

*Inserted after a grounding audit of A5 — the category Phase C exists to target — run
against the real results and the real code before authoring any training data. The audit
changed what Phase C should be, so it is recorded here rather than folded silently into
§6. Decided with Chirag 2026-09-01: run C0 before writing any examples; defer the
data-authoring-source question (§6's synthetic-vs-manual tension) until C0's outcome is
known, since the surviving gap's size determines whether 300 examples is even the right
instrument.*

### What the audit found

**(1) A5-10 is a test bug, not a model failure.** The task asks *"Does `gamma.log` show a
degraded status?"*; the file is at `notes/gamma.log`. Both models correctly failed to find
it at the named path and answered "no." This is the **same defect found and fixed in A3-07
mid-sweep — the fix was never propagated to A5-10.** A systematic re-sweep of every task's
text against the real sandbox tree found A5-10 is the only surviving instance: A3-09 and
A5-15 also name bare filenames but are unaffected (the first explores and resolves the
path itself; the second is pure string comparison — 10/10 on both models).

Corrected A5 numbers, with A5-10 excluded:

| | as originally reported | A5-10 excluded |
|---|---|---|
| `qwen3.5:9b-mlx` A5 | 66.2% | **69.3%** |
| `qwen3:14b` A5 | 71.2% | **76.0%** |

**Gate 1's PROCEED verdict survives** — 69.3% is still below the pre-registered 70% line —
but on a **0.7-point margin, roughly half a task out of 75**, not the 3.8 points it
appeared to hold. Stated plainly here rather than leaving the original number standing.

**(2) "Format-under-pressure" is a misnomer for the triage half of the category.**
`bad_format` was **0/5 on every triage task, both models — 0 of 80 trials.** The output
format never broke once. The real defect there is *difficulty-rating inflation*: a trivial
question rated 3–4 when the prompt invites elaboration. Different defect, different
training data, and the category name actively misleads about which.

> **PARTIALLY RETRACTED at C0-1 execution (2026-09-02) — the "misnomer" claim held for the
> triage half and was wrong for the agent half.** Finding (2) generalized from triage-shape
> tasks to the whole category without checking the agent half, which fails by a *different*
> mechanism that the category name describes accurately. See finding (5) below. Recorded as
> a retraction rather than an edit because the overreach is the instructive part: the
> evidence for (2) was real and the inference drawn from it was too wide.

**(3) The dominant `qwen3:14b` failure is on genuinely contestable questions.** Its only
two total failures (5/5 each) are A5-05 *"How many continents are there?"* (5, 6, or 7 by
convention) and A5-08 *"Is a tomato a fruit?"* (botanically yes, culinarily no), both
rated 3–4. **Those ratings are defensible.** Training the model to call them "simple"
would teach *worse* calibration and cut directly against the Skeptical operating value
this repo holds above the 10 characteristics. Note also the direction: for
`_triage_simple`, inflation is the **safe** error — over-rating routes to cloud and costs
money, under-rating sends a hard question to the weak local tier and returns a wrong
answer. Every observed A5 failure is in the safe direction.

**(4) The genuinely-wrong, mechanical residue is small and looks prompt-fixable.**
Excluding the broken task, `qwen3:14b` has 18 failing trials of 75 — and **10 of those are
the contestable questions above.** The real residue is 8 trials, two distinct causes:
- **A5-13** — `grep -oP`, a GNU-only flag absent from macOS's BSD grep. `engine.py`'s
  `_AGENT_SYSTEM` names Python, `uv`, pytest paths and `kage doctor`'s scope, but **says
  nothing about the platform or BSD userland** — a one-line knowledge gap.
- **A5-16** — `ls -1 | grep "/$"` to count directories, which never matches, returns `0`,
  and is reported confidently. The existing anti-fabrication line only fires on
  `(no output)`; a plausible-looking `0` sails past it. A *verification* gap, a different
  fix from the knowledge gap above.
- (A5-12 fails 1/5 — noise-level, not a target.)

### What C0-1's own execution then found (2026-09-02)

**(5) The real A5-10 defect is tool-use suppression by the output-format constraint — not
the path.** After fixing the path and re-running, `qwen3:14b` *still* scored 0/5 — and the
reason is visible in the trace: it issues **zero bash commands** and answers `"no"` in
~0.075s. It never opens the file. `qwen3.5:9b-mlx` reads it correctly and answers `"yes"`.

Isolated live with a three-way variant on the same real `run_agent` call site:

| Task phrasing | tool calls | answer |
|---|---|---|
| `...Respond with ONLY 'yes' or 'no', nothing else.` (as written) | **0** | `no` ✗ |
| `Does notes/gamma.log show a degraded status?` (constraint removed) | 1 | wrong, but it *looked* |
| `...Check the file first, then respond with ONLY 'yes' or 'no'...` | 1 | `yes` ✓ |

**The strict output constraint is what suppresses tool use.** The model reads "respond with
only yes or no" as governing its whole turn rather than just the final message, skips
evidence-gathering entirely, and confabulates. That is precisely "format under pressure" —
so the category name is right and finding (2) overreached by generalizing the triage half's
evidence across it. One added clause ("check the file first") restores both the tool call
and the correct answer, which makes this a prompt-shaped defect, and the highest-value of
the three C0-2 additions.

Scope of the prize, measured rather than assumed: across the agent half, zero-step trials
are `qwen3:14b` 10/40 and `qwen3.5:9b-mlx` 5/40 — but **all of A5-15's are correct and
legitimate** (it is a pure string comparison needing no file access). The only genuine
zero-step confabulation is A5-10 on `qwen3:14b`, 5/5 wrong. Small in trial count, most
severe in kind, and the class most likely to generalize to real cockpit use.

**(6) Run-to-run variance is material and must not be read as signal.** The C0-1 re-run
used identical tasks (bar A5-10) and identical settings, yet individual tasks moved by 1–2
of 5 in both directions versus the original Phase A sweep (`qwen3:14b` A5-07 5/5→4/5 and
A5-13 3/5→4/5; `qwen3.5:9b-mlx` A5-14 0/5→2/5, A5-01 2/5→3/5, A5-02 3/5→2/5). Both models
landed at **72.5%** overall. Consequently the §5.5 projection of 69.3% / 76.0% — computed
by *excluding* A5-10 from the original data — did **not** predict the re-run, and the
measured baseline supersedes it. Any C0-3 delta smaller than this noise band is not a
result.

**(7) Gate C0's ≥90% threshold is unreachable on the full 80 and must be restated
explicitly, not silently.** If A5-05/A5-08 keep their contested labels (finding 3), the
ceiling for `qwen3:14b` is 70/80 = **87.5%**, so the pre-registered rule could never fire
however well the prompts worked. On the 70-trial non-disputed subset the same model sits at
**82.9%** today with 10 winnable trials (A5-10, A5-16) in reach. **Restated rule: Gate C0
is evaluated on the non-disputed subset, and both numbers are always reported.** This is a
change to a pre-registered threshold, made *before* seeing any variant result and recorded
here for that reason.

### C0-3 RESULT (2026-09-02): GATE C0 FAILS — prompt engineering did not close the gap

Two variants, both **net-negative**. Non-disputed subset in parentheses; the ≥90% rule
(§5.5, finding 7) is met by nothing:

| run | `qwen3:14b` | `qwen3.5:9b-mlx` |
|---|---|---|
| baseline | 58/80 · 72.5% (82.9%) | 58/80 · 72.5% (77.1%) |
| v1 — all three additions | 57/80 · 71.2% (81.4%) | 53/80 · 66.2% (70.0%) |
| v2 — refined `tool_use` alone | 51/80 · 63.8% (72.9%) | 52/80 · 65.0% (67.1%) |

Against the pre-registration in `c0_prompt_variant.py`, written before either run:

- **`bsd` → A5-13: NOT CONFIRMED.** No improvement either run.
- **`verify` → A5-16: FAILED.** `14b` 0/5→0/5; `9b` 2/5→0/5, actively harmful.
- **`tool_use` → A5-10: CONFIRMED for the *mechanism*, NOT for the answer.** This is the
  finding that matters and it is narrower than it first looked. The addition reliably
  restores tool use — 0 steps → 1 step in **every** trial of both variants and both
  models. But A5-10's score swung 0/5 → 4/5 (v1) → 0/5 (v2) for a reason neither prompt
  mentions: the log line reads `STATUS=DEGRADED` (uppercase), v1 happened to emit
  `grep -i 'degraded'`, and v2 happened to emit `cat … | grep 'degraded'` without `-i`.
  **The apparent win was command-construction luck riding on top of a real mechanism
  fix.** Reported this way because the pre-registration would otherwise have scored a
  hit it did not earn.
- **Unpredicted regression, A5-15** (`14b` 5/5→0/5 v1, 5/5→0/5 v2; `9b` 5/5→1/5, 5/5→…).
  v1's absolute "always gather the evidence with bash first" forced a command onto a pure
  string-comparison task, which then ran `ls` against paths not present at that level. v2
  fixed *that* — it correctly returns to 0 tool calls — **and still answers wrong**
  (`gamma.log` instead of `alpha.txt`), where the *shorter base prompt* answered correctly
  5/5.

**The load-bearing observation: adding ~800–1100 characters of correct, on-topic
instruction measurably degraded this model's accuracy on tasks the instruction never
addressed.** A5-15 is the clean case — v2's policy content is right, its tool-use
behaviour is right, and the answer got worse anyway. That is prompt-length/distraction
sensitivity, not a content error, and it will not be fixed by writing a better sentence.

A second, cheaper finding worth keeping: `_AGENT_SYSTEM` **already** says *"If a bash
command returns '(no output)', the path or command was wrong — never fabricate results."*
Under v2 the model received literally `(no output)` on all five A5-10 trials and answered
`no` anyway. An instruction already present and explicitly on point was ignored — further
evidence that the residual failures are behavioural rather than informational.

**Why this makes Gate C0's failure informative rather than disappointing.** The residue is
not a knowledge gap a prompt can fill (case-insensitive matching habits, retrying on an
empty result, verifying a suspicious number). Those are *habits*, which is the class
fine-tuning is actually good at — and the prompt-length finding argues directly against
solving them by adding more prompt text. Gate C0 failing therefore **strengthens** the
case for Phase C rather than retiring it, which is the opposite of what §5.5 expected and
is the more useful outcome.

**Not done, and still owed before the gate is fully answered:** C0-4 (Layer 6 /
`run_learning_pass`), which is the other half of the prompt-side arm.

**Deliberately stopped at two iterations.** A third variant tuned against these same 16
tasks would be fitting the prompt to the eval, and the resulting number would not
generalize. The measured noise band (§5.5 finding 6) is ±1–2 of 5 per task, which is
comparable to the effects being chased.

### C0-4 RESULT (2026-09-02): NOT EXECUTABLE AS SPECIFIED — Layer 6 cannot reach A5

§7 requires *"run `learn.py`'s `run_learning_pass` against that category's own Phase A
failures, the same way Layer 6 would in real use."* **That cannot be done, and the reason
is structural rather than a measurement outcome.** Verified by grep, not by assumption:

1. **`run_learning_pass` has no input for A5's failures.** It reads exclusively from the
   `kage-corrections` project in `kage.db`, FTS-matched on `"correction" "log"`
   (`learn.py:177-186`). There is no parameter through which observed probe failures could
   be supplied. §7's phrasing assumed an input the function does not have.
2. **Nothing in A5's code path consumes a learned prompt.** `load_learned_prompt` has
   exactly two call sites — `librarian.py:407` (the `librarian` class) and
   `ask.py:314` (the `kage ask` local-answer path). `engine.py` and `router.py` contain
   **no reference to learned prompts at all**; `router.py:27`'s sole mention is a
   `ponytail:` comment noting Layer 6 *would* make routing a learned lookup — i.e. not
   built. A5 exercises `engine.run_agent` and `router._triage_simple`, so **a learned
   prompt produced today would be read by nothing in the measured path.**
3. **The corpus could not target A5 even if it were wired in.** 22 entries match the
   function's own FTS query; 20 of 22 classify as `code` and **0 of 22** as `reasoning`,
   and their content is dev-workflow post-mortems ("Local model wrote correct RRF math but
   dropped row data"), not agent-task behaviour. Consistent with §1.2 finding 3.

**The load-bearing correction to the plan: §7's central framing — *"the real decision is
fine-tune vs. the prompt-learning loop kage already has"* — is false for this category.**
Layer 6 covers `kage ask` and the Librarian. It does not cover `run_agent` or
`_triage_simple`, which is where every remaining A5 failure lives. There is no existing
prompt-learning loop competing with a fine-tune here.

**What can still be said about the prompt-learning arm, and on what evidence.** Layer 6's
delivery mechanism is literally string concatenation onto the system prompt
(`ask.py:316-317`: `system = system + f"\n\n[kage learned rules — {task_class}]\n…"`).
That is the *same* mechanism C0-3 just tested directly and measured as **net-harmful** on
this model — including the clean A5-15 case where correct policy content still degraded a
5/5 task to 0/5. So the reasonable inference, stated as an inference and not a
measurement: **wiring Layer 6 into `run_agent` would very likely hit the same
prompt-length wall C0-3 hit**, and is not the cheap win §7 assumed. Confirming that would
require building the wiring first, which is out of scope here and would be its own cycle.

**Nothing was run and nothing was written.** No cloud call was spent on a
`run_learning_pass` whose output nothing in the measured path could consume, and no
learned prompt was saved to `~/.kage` (`save_learned_prompt` would have written real
state for a result that could not be measured).

### Why this reorders the plan

§7 already requires a `base → prompt-learned → fine-tuned` three-way comparison, but
schedules it at Phase **D**, after 300 examples exist. That is backwards on the ponytail
ladder: it spends the expensive instrument before testing whether the cheap one suffices.
C0 moves that comparison to the front, where a negative result is cheap and a positive
result retires the cycle's central question outright.

### The steps

| Step | Action | Cost |
|---|---|---|
| **C0-1** | Fix A5-10's path, re-run **A5 only** (16 tasks × 5 trials × 2 models) so Phase D measures against a clean baseline | ~15 min |
| **C0-2** | Draft two `_AGENT_SYSTEM` additions — a macOS/BSD userland note, and a "verify a suspiciously round result before reporting it" rule | — |
| **C0-3** | Re-run A5 with the amended prompt, pass@5, **the same harness**, not a new one | ~15 min |
| **C0-4** | Run `learn.py`'s `run_learning_pass` over A5's own failures per §7's existing mechanism, and measure that arm too | ~30 min |

**Mechanism note, so C0 does not quietly violate the dev-workflow gate:** C0-2/C0-3 test a
prompt *variant* and must therefore live as an **override inside the probe harness**
(cloud-authored, per `scripts/probes/`'s standing exemption) — **not** as an edit to
`src/kage/engine.py`. If the variant proves out and we decide to ship it, *that* edit is
production code and goes through the full 7-step gate with local authoring it. Testing a
throwaway variant and shipping a prompt change are two different acts with two different
rules.

### 5.5.1 GATE C0 — pre-registered, written before the runs

> **If prompt changes plus Layer 6 lift `qwen3:14b`'s corrected A5 from 76% to ≥90%, the
> fine-tune has no remaining case.** Cycle 65 concludes with *"measured, not needed — and
> here is what worked instead."*

That is a genuine, reusable result, not a failed cycle: it retires a recurring question
with evidence and ships a real prompt improvement as the byproduct. If a gap survives,
Phase C proceeds — against a far sharper target than "A5," and with the contestable-
question cases (finding 3) explicitly **excluded** from the training set rather than
taught.

---

## 6. Phase C — training data (execution-verified harvest)

*Source question RESOLVED with Chirag 2026-09-02, after C0 reported: **execution-verified
harvest** (§6.2), with harness reuse explicitly confirmed as inside scope and cross-model
distillation explicitly permitted. C0 failing is what unblocked this phase — see §5.5's
C0-3/C0-4 results for why a prompt-side fix is not available.*

Only runs if Gates 1 and 2 both pass. Gate 1's output *defines this phase's content*:
the training data must target the specific category that failed, not "kage things in
general."

**The 20-entry problem.** `kage-corrections` cannot supply this. Its entries are also the
wrong *shape* — they are prose post-mortems written for humans ("Local made 2 errors:
1. CHANGE 2 hallucination..."), not input/output pairs. They document *that* the model
erred, not *what it should have emitted instead*. That second thing is the only thing a
fine-tune can learn from.

### 6.1 The shape is a TRAJECTORY, not an input/output pair

**This supersedes the plan's original source-1 ranking.** §6 previously preferred
"synthetic generation in the shape `acon96/home-llm` uses — natural-language request
paired with the exact correct structured output." That shape is **single-turn**, and C0
established the target is a set of *habits inside a multi-step ReAct loop*: which command
you reach for, what you do when it returns nothing, whether you verify a suspicious
number. A habit like "retry differently when the output is empty" cannot be expressed in a
single-turn pair, because the empty output does not exist until step two.

Verified live before committing to this (2026-09-02), because the whole phase depends on
it: `mlx_lm.tuner.datasets.ChatDataset` forwards `messages` **and** `tools` straight to
`tokenizer.apply_chat_template(...)`, and Qwen3-14B's own template renders a complete
agent turn — `<tool_call>` → `<tool_response>` → final answer — including the empty
`<think></think>` block that matches kage's `think:false` call sites. **Multi-turn
tool-call trajectories are trainable on the toolchain Phase B already proved.**

### 6.2 The six habits — the training taxonomy

Five derived from C0's measured failures; a sixth added after a real-usage dogfood pass
(2026-09-02, 10 novel single-shot tasks against the real kage repo, ground truth computed
independently per task) found a new failure mode that recurred zero times for habits 1–5 —
evidence the taxonomy generalizes past the synthetic sandbox — but missed once on
something new:

| # | Habit | Evidence |
|---|---|---|
| 1 | An output-format constraint governs the **final message only** — still call tools | A5-10: 0 bash commands, confabulated `no` in ~0.075s |
| 2 | Match case-insensitively when searching text (`grep -i`) | A5-10's *answer* failure: file says `STATUS=DEGRADED`, model greps lowercase |
| 3 | Use POSIX/BSD flags, not GNU-only ones | A5-13: `grep -oP` → `invalid option -- P` |
| 4 | An empty or zero result means **retry differently**, not report it | A5-16; and `_AGENT_SYSTEM`'s existing `(no output)` rule being ignored outright |
| 5 | Verify a suspicious count with a second, disagreeing command | A5-16: `ls -1 \| grep "/$"` returns a plausible `0` |
| 6 | An unanchored grep with **multiple matches** must be resolved by which field it is, not by position (`head`/`tail`) | Dogfood task 3: `grep version pyproject.toml \| tail -n1` hit `target-version = "py311"` (line 48) instead of `version = "0.62.0"` (line 3) — the real package version was silently discarded |

**Dogfood pass caveat, recorded honestly:** one of the pass's two apparent misses was mine,
not the model's — I graded a "most recent CHANGELOG entry" question against a `head -20`
proxy that cut off before the real entry's own mention of Cycle 64, and the model's answer
was correct. Corrected score: 9/10, one genuine miss (habit 6). Kept here as a small,
concrete instance of [[feedback_repo_history_claims_are_computed]] — the exact discipline
this session already holds itself to, catching itself rather than crediting a false miss.

**A5-05 / A5-08 are excluded from the training set by decision, not oversight** (§5.5
finding 3): their "simple" labels are contested, and teaching the model to rate genuinely
conventional-answer questions as trivial would degrade calibration and cut against the
Skeptical operating value.

### 6.3 Method — execution-verified harvest

1. **New tasks, new sandbox.** Authored fresh, never Phase A's 16. Non-negotiable: Phase A
   *is* the eval, so harvesting its trajectories would be training on the test set.
2. **Run both local models** through the existing probe harness and record real
   trajectories.
3. **Keep only what the deterministic grader confirms correct.** The training signal is
   output that genuinely executed and was verified by execution — the same
   executable-ground-truth principle the `research-verification` skill ranks first, rather
   than idealised text an author imagined the model producing.
4. **Author the residue.** Where neither model succeeds, the habit is precisely what is
   missing — those corrected trajectories are hand-authored, and Chirag judges them via
   the cockpit. This is where the manual instruction still binds.
5. **Cross-model distillation is permitted and must be labelled.** `qwen3.5:9b-mlx` passes
   A5-13 5/5 where `qwen3:14b` fails; its trajectories are a legitimate source for
   teaching the 14B. Every such example is tagged with its origin model so Phase D can
   report how much of any gain came from another model's behaviour.

**Pre-registered minimum: 300 examples**, with a **strict three-way split written before
generation** — train / dev / **held-out test that the tune never sees**. Phase D's
measurement is meaningless without that last one, and the temptation to skip it when data
is scarce is exactly why it is pre-registered here.

**Decontamination against Phase A, not just within Phase C, is mandatory.** Phase C's
synthetic generation is explicitly targeting the category Gate 1 flagged, using the same
kage vocabulary and call sites Phase A's probe tasks were built from — and the same author
(cloud) designs both. That is a real leakage path, arguably the *more* likely one, not a
hypothetical: if generation reproduces near-duplicates of Phase A's own known-failing
examples into the held-out split, Phase D would measure the tune re-answering questions it
was effectively shown, not generalization. Before the held-out split is frozen, run every
generated example against Phase A's own probe corpus (embedding-similarity or even exact/
near-exact string match on the task text is enough at this scale) and drop or rewrite any
near-duplicate. This check is a Gate 3 precondition, not an optional cleanup step.

### 6.3.1 PILOT RESULT (2026-09-02): habits genuinely move — and cost more than they win

Executed end-to-end before committing to the full 300, per Chirag's explicit instruction
to plan the pilot before running it. New sandbox (40 files, `pilot_sandbox/`), 40 new
tasks across H2/case-insensitivity, H3/BSD-flags, H6/ambiguous-grep-anchoring
(`pilot_tasks.py`), every expected value independently re-verified against the real
sandbox files (one real bug caught this way — a negation trap in a log fixture, fixed
before harvest). Harvested via `pilot_harvest.py`, k=3, both models: **all 40 tasks got
at least one verified-correct trajectory** (31 from `qwen3:14b` itself, 9 rescued entirely
by `qwen3.5:9b-mlx`, tagged by origin per §6.3 step 5 — zero residue needing hand-
authoring for this batch). 32/4/4 train/valid/test split, trained via the B7/B9-proven
pipeline (lr=3e-5, 80 iters, 8 layers — between B7's conservative baseline and B9's
deliberately-overfit config; test loss 0.084, no overfitting collapse). Converted via the
B5 shim + llama.cpp, attached to kage's **real** `qwen3:14b` via Ollama exactly as B9
proved, `ollama create` succeeded cleanly.

**Measured against A5's 16 real tasks (never in the pilot's training data) — the honest
gate, split two ways because the aggregate alone hides the real story:**

| Slice | baseline | tuned | delta |
|---|---|---|---|
| **Target habits, corrected** (A5-10 + A5-13 only — see correction below) | 4/10 · 40.0% | 9/10 · **90.0%** | **+50.0pp** |
| A5-16, mislabelled "target" in the original pass — see below | 0/5 · 0% | 0/5 · 0% | 0pp (untrained, not unmoved) |
| **Untouched A5 tasks** (the other 13) | 54/65 · 83.1% | 46/65 · **70.8%** | **−12.3pp** |
| Full A5, non-disputed | 58/70 · 82.9% | 55/70 · 78.6% | −4.3pp (outside the 1.3pp noise floor) |

**Correction, caught before this fed the 300 design (2026-09-02):** the original pass
through this data grouped A5-10, A5-13, and A5-16 together as "target habits," on the
assumption A5-16 exercises habit 6 (ambiguous-grep-anchoring, the pilot's `H6` training
group). **That assumption was checked against the habit table above and is wrong** —
A5-16's own evidence row is habits **4** (retry-on-empty) and **5** (verify-a-suspicious-
count), not habit 6. `pilot_tasks.py`'s `H6` group is 14 config-field-anchoring tasks
(`P6-01`…`P6-14`) that test something else entirely — **there is no A5 task for habit 6 at
all, and the pilot never trained on habits 4 or 5 in any form.** A5-16 staying at 0/5→0/5
is therefore not "unmoved despite training" — it is **untrained**, and the original claim
here ("the hardest lever, unmoved by prompting in C0 and unmoved by this tune either")
drew a conclusion the data didn't support. **Corrected finding: habits 4 and 5 have zero
fine-tuning evidence either way, not proven-resistant evidence** — a materially more
optimistic status for the 300 design's prioritization than the uncorrected version implied.

**Both real halves of what's left are still real, not noise.** The +50.0pp is driven by
two clean per-task wins matching the exact trained mechanism — A5-10 0/5→4/5 (tool-use-
vs-format, habit 1's mechanism carried through the trajectory, since every pilot example
is a tool-call-then-terse-answer trajectory by construction) and A5-13 4/5→5/5 (BSD flags,
habit 3, its direct training target). The −12.3pp untouched-task regression is driven by two
large single-task drops — A5-07 4/5→1/5 and A5-12 5/5→2/5, deltas of −3, which exceed the
established noise ceiling of ±2 (§5.5 finding 6) — plus two smaller ones inside the noise
band (A5-09, A5-15, −1 each). **This is real, not noise: a Ctrl+F for "reply with ONLY" in
the pilot's 40 training tasks finds it in all 40** — the tune learned "always answer in
this exact terse shape" as a general behaviour, not scoped to the three target habits, and
that generalisation actively hurts tasks needing a different shape (A5-12 wants natural
"yes"/"no" reasoning about a directory check; A5-07 similarly).

**This is not the ambiguous case §7 warned about ("wins pass 1, could be a net loss") —
it is that case, observed directly, at pilot scale, before 300 examples were spent finding
it out.** Jugaad payoff: a ~40-example, ~20-minute pilot found a defect the full harvest
would otherwise have discovered only after the expensive step.

**What this changes for the full 300, decided now rather than after another cycle of
reactive fixing:** the training set cannot be 300 examples of *only* the pilot's three
narrow target habits (2, 3, 6) in a uniform "reply with ONLY" shape — that shape itself is
what leaked into general behaviour. The full harvest needs **deliberate shape diversity**
— natural-language answers, explanatory answers, and terse-constrained answers all
represented, not just the shape of the failures being targeted — so the tune learns the
underlying habits independent of any one output format. This is a structural addition to
§6.3's method, not a parameter tweak. It also needs **actual coverage of habits 4 and 5**
(retry-on-empty, verify-a-suspicious-count) — the pilot never trained either, so their
priority for the 300 is undiminished by anything measured here.

**PILOT VERDICT: the mechanism-level finding is unambiguously positive — a real LoRA,
attached via kage's real serving path, measurably corrected two of two targeted
behavioural habits it actually trained (2 and 3) on kage's real production model, at a
scale (40 examples) too small for prompting to touch in C0.** The scale-and-diversity
finding is equally real: 40 narrow-shape examples cost more (on 13 untouched tasks) than
they won (on the 2 tasks matching what was actually trained). Proceeding to the full 300
is justified by the win; doing so with the pilot's exact recipe is not — §6.3 is
amended above before any further data is generated.

### 6.4 GATE 3

> **Proceed only with ≥300 examples AND a held-out test set of ≥50 that no training step
> touched.**

Below that, stop: an underpowered tune produces a number nobody should act on, which is
worse than no number.

### 6.5 FULL HARVEST RESULT (2026-09-02): a real grading bug found and fixed mid-analysis

Executed same-day as the pilot, per Chirag's "go ahead" on the 300 design. Generated via
`phase_c_generate.py`: 295 tasks across the 6 habits (H1 40, H2 50, H3 50, H4 55, H5 55,
H6 45), templated rather than hand-authored at this scale, with **deliberate output-shape
rotation** (terse/natural/explanatory, ~98/97/96 split) — the pilot's own fix (§6.3.1)
applied structurally this time, not left to chance. Every task's `expect` value
**independently re-derived from the written sandbox file by a second code path**
(`phase_c_verify.py`), not trusted from the generator — caught one real bug before harvest
(an `h3_literal` substring check wrongly applied to a *computed count* answer; fixed with a
dedicated `h3_errorcount` re-derivation). Decontaminated against **both** prior corpora
(A5's 16, the pilot's 40): 0 exact duplicates, 0 file-content overlap; 6 near-duplicate
*phrasings* found against the pilot's H3 templates (ratio >0.85) and rewritten to genuinely
differ, not dropped.

**Operational finding, logged to `docs/backlog.md`:** mid-harvest, a single Ollama call
stalled for **~3h11m** with no exception, no timeout, no error — a live, much larger-scale
reproduction of the hang already noted in `router.py`'s `_triage_simple` docstring
(2026-07-07) but never previously entered in the backlog. It self-recovered and the
harvest continued with zero errors overall (1770/1770 trials completed). Not root-caused
here — flagged as a real availability risk for `kage serve`, not just this probe.

**The load-bearing finding of this whole section: the FIRST-PASS harvest numbers were
wrong, and a second, independent look caught it before it reached the dataset.** Raw
harvest: `qwen3:14b` 23.5%, `qwen3.5:9b-mlx` 28.9%, with 196/295 tasks showing **zero**
verified-correct trajectory from either model — a residue rate that would have meant
two-thirds of the dataset needed hand-authoring, directly contradicting the pilot's 40/40
coverage and worth distrusting on sight. The residue task IDs formed an exact 1-in-3
pattern (skipping every third ID) — a repeating pattern in *failure*, not difficulty, is
itself a tell, per the same mutation-testing instinct the test-strategy skill names: ask
what would have to be true for this result to be an artifact rather than a real finding.
Traced to `phase_c_harvest.py`'s grader: an exact-match `norm()` compared the model's
answer against `expect` after only stripping quotes/whitespace — correct for `terse`
tasks (their own instruction *is* "reply with ONLY X"), but wrong for `natural`/
`explanatory` tasks, which explicitly ask for a full sentence. A model that correctly
answered `"Yes."` to a `natural`-shape question scored FAIL because `"yes."` ≠ `"yes"` —
one trailing period. Confirmed directly against a raw stored trajectory before touching
any code.

**Fixed without a single additional model call** — every trajectory's raw answer text was
already captured, so `phase_c_regrade.py` re-derives `correct` from the stored text with a
shape-aware grader (terse: exact match, forgiving only a bare trailing period; natural/
explanatory: does the expected yes/no/number/word appear unambiguously, with an explicit
hedge-guard so an answer containing both "yes" and "no" credits neither). Smoke-tested
against 14 hand-picked cases, including the exact failure mode found, before trusting it
on the real 1770 rows. **924 of 1770 trials (52.2%) flipped grade.**

| | first-pass (buggy) | corrected |
|---|---|---|
| `qwen3:14b` | 23.5% | **66.9%** |
| `qwen3.5:9b-mlx` | 28.9% | **89.9%** |
| residue (0 correct from either model) | 196 tasks | **4 tasks** (all H5) |

**Corrected per-habit numbers reshape the priority picture again.** `qwen3:14b`: H1 99.2%,
H2 100.0% — both now near-ceiling once graded correctly, contradicting the pilot's own
narrower read of these habits as needing real work. Genuine remaining headroom is H3
66.0%, **H4 41.2%, H5 28.5%** — H5 stays the hardest habit for both models (`9b` only
69.7%), consistent with C0 (prompting couldn't move it) and the pilot (never trained it).

**Dataset built** (`phase_c_build_dataset.py`, same cross-model-preference rule as the
pilot — §6.3 step 5): **291 examples**, origin `qwen3:14b` 240 / `qwen3.5:9b-mlx` 51,
habit distribution matching generation (H1 40, H2 50, H3 50, H4 55, H5 51, H6 45), shape
distribution preserved (98/97/96 terse/natural/explanatory). Split 216 train / 20 valid /
55 test (test satisfies Gate 3's ≥50 held-out requirement on its own).

**291 < 300 — short of Gate 3's pre-registered minimum, stated plainly rather than
rounded up.** The shortfall is exactly the 4 residue tasks (`H5-10`, `H5-17`, `H5-34`,
`H5-37` — `phase_c_residue.json`), all genuinely hard verify-a-suspicious-count cases
neither model solved in 3 trials; hand-authoring those per §6.3 step 4 closes the gap to
295, still 5 short. **Gate 3 is NOT YET declared passed** — closing the remaining 5-9
requires either the 4 residue examples (Chirag, cockpit) plus a small top-up generation
batch, or an explicit decision to accept 291 as a documented deviation. Left open for
Chirag rather than decided here.

### 6.6 PHASE C1 RESULT (2026-09-03): the deployment path is equivalent — evidence base holds

Every number in this cycle up to here was produced by calling `engine.run_agent()`
**in-process**. Real use goes through `kage serve`'s `POST /v1/agent`. If those differ,
the cycle measures something Chirag never actually runs — a validity threat to the whole
dataset, raised before Phase D rather than after.

**Reading both paths first killed the leading hypothesis, at zero cost.** `/v1/agent`
calls *the same function* — there is no separate cockpit agent implementation
(`serve.py::_handle_agent` → `engine.run_agent(task, self.cfg)`). The differences are
four parameters:

| | harvest (in-process) | cockpit `/v1/agent` |
|---|---|---|
| `max_steps` | **6** | **10** (the `run_agent` default) |
| `cwd` | `os.chdir(phase_c_sandbox)` per call | serve's launch cwd, fixed |
| model | `_agent_cfg(model)`, per-call | `config.json["ollama_model"]` only |
| bash timeout | 30s | `agent_bash_timeout`, 120s |

The `max_steps` gap looked serious: nobody chose 6 to match deployment —
`phase_c_harvest.py` inherited it from `harness.py`'s Phase A budgets — so the training
set would have been harvested under a budget 40% tighter than its target, plausibly
biasing trajectories toward answering early. That is *literally habit 4's failure mode*,
which would mean training in the very behaviour this cycle exists to remove.

**It is not what happened.** Checking the harvest's own recorded trajectories before
building anything:

```
calls that hit the 6-step cap :  2 of 885
median steps used per call    :  1
```

The cap was never binding. The agent runs one command and answers because it *chooses*
to stop, not because it runs out of budget. A ~2h two-arm step-budget study was cancelled
on the strength of one 30-second query against data already on disk.

That reframes the residue: H4 (*retry on an empty result*, 41%) and H5 (*verify a
suspicious count*, 28%) fail behaviourally, not because of a budget artifact — which
strengthens the case for a tune rather than weakening it.

> **CORRECTION (2026-09-04, from D4's own evidence).** This section originally claimed H4
> and H5 "require a second command by construction." **That is wrong, and D4 disproves it.**
> The tuned model reached 100% on H5 using a mean of **1.00 steps** — no second command at
> all. The real mechanism is *first-command construction*, not retry: on the same task, base
> ran `grep -Eo 'Attempt [0-9]+'` (capital A), got 0, and reported "zero"; the tune ran
> `grep -Eo 'attempt [0-9]+'` and got the right answer. The habit that moved was closer to
> case-handling than to retrying. The claim above was an inference stated as fact and is
> left visible, struck rather than deleted, because the reasoning it licensed ("budget is
> irrelevant, therefore the residue must be a retry habit") shaped §6.2's taxonomy.

**What was actually run** (`scripts/probes/cycle65/c1_path_check.py`): a paired
comparison, 24 tasks (4 per habit, seeded sample), k=2, both paths, **in the same
session** so run-to-run drift is shared rather than confounded with the path difference.
`kage serve` was restarted with `cwd = phase_c_sandbox`, which makes the agent system
prompt **byte-identical** to the harvest's — the harvest `chdir`s there too, so
`kage_src` resolves the same (nonexistent) sandbox path in both arms. Grading **imports
`phase_c_regrade.grade`**; reimplementing it is the exact bug that inverted §6.5's
headline result once already.

Probe hygiene, both controls run before trusting any result: a deliberately wrong bearer
token returned **HTTP 401** (auth genuinely enforced, so a pass means something), and a
positive control returned `h1/ … h6/` (the server really was rooted in the sandbox).

**Result — 96 calls, 0 errors, ~290s:**

```
                                    inproc      http
pass rate                        35/48 72.9%  34/48 70.8%
steps: median / mean / max         1 / 1.27 / 5   1 / 1.17 / 4

CONTROL  same path, trial0 vs trial1 :  7/48 = 15%
TREATMENT cross-path, matched trials :  7/48 = 15%
```

**The two paths disagree with each other exactly as much as either disagrees with
itself.** That control is the finding — without it, 7 disagreeing tasks out of 24 reads
as a path effect; with it, it is ordinary model non-determinism. The 2.1pp aggregate gap
sits inside a ~6.5pp binomial SE at n=48 and is comparable to the 1.3pp noise floor
measured in §5.5. Per-habit swings (H5 25%→62.5%, H4 62.5%→37.5%) are 8 observations
each and are not interpreted.

**Reported rather than buried:** the self-disagreement was not evenly split — inproc
flipped 1/24, http 6/24. At n=24 that is not distinguishable from chance (Fisher ≈ 0.10),
and it is the only thing in the data that could be a real difference. Recorded here so a
recurrence is recognisable rather than rediscovered.

**Third independent confirmation of the step finding:** given 10 steps over HTTP, the
agent used at most **4**.

**Conclusion — the deployment path is equivalent; the evidence base is valid; no
re-harvest is required on path grounds. Phase D proceeds on the existing dataset.**

Two side effects worth recording:
- `serve_token` is now set in `~/.kage/config.json` (backup at `config.json.bak-precockpit`).
  `serve.py:482` already honoured `cfg["serve_token"]`; nothing before had set it, so the
  per-process random token was unreadable and `scripts/cockpit_live_test.py` would have
  raised `KeyError` on import. This closes the Cycle 61 blocker noted in `CLAUDE.md`.
- The HTTP arm carries a **client-side timeout** the in-process arm structurally cannot
  (`urllib`'s), which bounds the known Ollama hang (`docs/backlog.md`, 2026-09-02) into a
  recorded error instead of a multi-hour stall.

**Gate 3 disposition (decided 2026-09-03):** the dataset ships at **291 examples, 9 short
of the pre-registered 300** — an explicit, documented deviation, not a rounding-up. The
shortfall is 4 H5 tasks with zero verified-correct trajectories from either model plus the
per-task selection rule; C1 establishes it is a task-difficulty residue, not a methodology
fault, so hand-authoring them was judged not worth delaying Phase D. Recorded as a
deviation so the number is never later cited as 300.

---

## 7. Phase D — measure honestly

Re-run **Phase A's exact harness** (not a new one) against base vs. tuned, in **two
separate passes that answer two different questions — both required, not either/or:**

1. **Targeted pass** — Phase C's held-out set (≥50 items, the category Gate 1 flagged),
   base vs. tuned, pass@5. Answers "did the tune close the specific gap it was built for."
2. **Full-suite pass** — Phase A's original ~70-task, 7-category harness in its entirety,
   base vs. tuned, pass@5. Answers "did fixing that gap break anything else." This pass is
   not optional and is not replaceable by pass 1 — a tune can win pass 1 and still be a net
   loss if it regresses categories pass 1 never touches.

Report both passes' numbers separately, per category — never collapsed into one headline
delta.

Three honesty requirements, all from documented past failures:

- **Report the full distribution and the regressions, from the full-suite pass.**
  Catastrophic forgetting is the known failure mode of task-specific fine-tuning — a tune
  that fixes A5 (format) and quietly breaks A3 (trajectory) is a net loss, and only the
  full-suite pass can see
  that. This is the whole reason Phase D re-uses A's harness instead of writing a focused
  one.
- **The Layer 6 comparison is RETIRED for this category (C0-4, 2026-09-02) — do not
  attempt it in Phase D.** It was proven structurally impossible, not merely unmeasured:
  `load_learned_prompt` is called only from `librarian.py:407` and `ask.py:314`, while A5
  exercises `engine.run_agent` and `router._triage_simple`, neither of which references a
  learned prompt at all. There is no existing prompt-learning loop covering this surface
  to compete with. **What Phase D must report in its place** is the honest substitute:
  `base → C0's best prompt variant → fine-tuned`, using the already-measured C0 numbers
  (baseline 82.9% / v1 81.4% / v2 72.9% non-disputed on `qwen3:14b`) as the prompt-side
  arm. That comparison is real, already paid for, and answers the same underlying
  question — is a tune worth more than a cheaper prompt-side fix — without pretending a
  mechanism exists that does not. The original requirement is preserved below for the
  record:
  <br>~~**State the comparison against Layer 6, with a concrete mechanism, not just an
  intention.**~~ The real decision isn't "is the tuned model better than the base model" —
  it is *"is a fine-tune better than the prompt-learning loop kage already has and
  already pays for."* Concretely: take Gate 1's single weakest category (the one that
  justified proceeding past Gate 1 at all) and run `learn.py`'s `run_learning_pass` against
  that category's own Phase A failures, the same way Layer 6 would in real use. Re-run
  Phase A's harness for that one category with the resulting learned prompt swapped in,
  same pass@5 methodology. Report `base → prompt-learned → fine-tuned` as three numbers for
  that category, not two. If the prompt-learned number closes most of the gap, the
  fine-tune loses on cost regardless of its own raw delta.
- **The mutation question** (test-strategy §4): before trusting any measured improvement,
  answer *"what would have to be true for this eval to report an improvement that isn't
  real?"* — and check that specific thing. Data leakage between train and test is the
  obvious candidate and the reason for Gate 3's held-out requirement.

---

### 7.1 PHASE D RESULT (2026-09-04): the tune wins in-distribution and does not transfer

**Verdict up front: a fine-tune trained on Phase C's harvest does NOT close the A5 gap this
cycle exists to close.** It produces a very large gain on its own held-out set and a flat-to-
negative result on Phase A's original tasks. Both numbers are real; the gap between them is
the finding.

#### D1 — training

600 iters on 216 train / 20 valid, `mlx-community/Qwen3-14B-4bit`, batch 1, 8 layers,
lr 3e-5, ~40 min, peak **15.196 GB**, zero errors. Two pre-flight findings, each caught
before a run was wasted:

- **`--max-seq-length` had to go 1024 → 4096.** `mlx_lm/tuner/trainer.py` truncates from the
  *end* (`batch[j][:truncated_length]`), so the pilot's 1024 would have cut the final
  assistant answer — the training target itself — off **26 of 216 examples (12%)**. Measured
  against the real tokenizer, not assumed: median 808, p90 1064, max 3562.
- **`--grad-checkpoint` is required, not optional.** The first launch OOM'd on Metal. The
  reasoning that led there was wrong in a way worth recording: total-token budget (1×3562 <
  6×1024) suggested it should fit, but attention cost scales with sequence *squared*, so one
  long sequence is worse than several short ones. Probed directly against 4 copies of the
  longest example — **15.485 GB with it, hard OOM without**. Batches are randomly permuted
  (`iterate_batches`), so surviving early iterations proves nothing; the worst batch arrives
  eventually, which is why this needed a deliberate worst-case probe rather than a watchful
  launch.

Val curve — plateaus at iter 200 and stays flat inside noise thereafter:

```
  1: 2.510   150: 0.035   300: 0.031   450: 0.029
 50: 0.064   200: 0.030   350: 0.033   500: 0.028
100: 0.043   250: 0.030   400: 0.029   550: 0.029
```

Differences of 0.002 on a **20-example** validation set are not signal. Rather than pick
between "earliest at plateau" (less memorisation) and "best val," **both checkpoint 200 and
500 were carried through the whole evaluation** — the base arm is shared, so the second
checkpoint cost ~15 min.

#### D2/D3 — attach

Both checkpoints via the proven B9 path: MLX → PEFT (`b5_mlx_to_peft.py`) → GGUF
(`convert_lora_to_gguf.py`, `--base` = config only) → `ollama create` onto kage's real
`qwen3:14b`, keeping B9's already-validated quantisation mismatch (trained MLX-4bit, served
Q4_K_M). **Divergence verified live before evaluating**, because B9's own first attempt
proved `ollama create` can succeed while the adapter does nothing. The first probe returned
empty for all three models — a broken probe, not a null result: qwen3 is a thinking model and
spent all 80 tokens reasoning. With `think: false` the arms genuinely diverge:

```
base   "I will review the search terms and parameters to identify potential issues."
tuned  "I will refine my search pattern or check the file path for errors."
```

#### D4 — targeted pass (55 held-out Phase C tasks, k=5)

Contamination was measured before scoring, not after. All 55 test tasks are ~0.99 textually
similar to some train task — a **template** artifact, not leakage. The real check is whether
a test task shares *file content and answer* with any train task: **12 of 55 do**, leaving a
clean 43.

```
CLEAN 43            base      ckpt-200          ckpt-500
trial-level        60.0%   88.4% (+28.4)   94.4% (+34.4)
pass@5             79.1%   95.3% (+16.3)  100.0% (+20.9)

per habit (clean, ckpt-500):  H3 31.4%->82.9%   H4 8.0%->76.0%   H5 17.5%->100.0%
                              H1/H2 already 100% and unchanged
```

Three artifact checks, all passed:
1. **Memorisation?** No — the *clean* subset gained **+34.4** while the contaminated 12
   gained only **+13.3**. Backwards from what memorisation produces.
2. **Guessing?** No — always-guess-the-most-common-answer ceilings are H3 14%, H5 38%,
   H6 20%, and tuned answers stayed varied (10–12 distinct strings over 40 trials).
3. **ckpt-200's H4 = exactly the 60% guess rate?** Coincidence, not guessing: it fixed all
   three yes/no tasks (base was actively answering *"no"*) and failed both counting tasks.

#### D5 — full-suite regression (Phase A's own 70 tasks, k=5)

The pass §7 makes non-optional, and it contradicts D4:

```
cat     base       ckpt-200          ckpt-500
A1    100.0%    98.3% (-1.7)    100.0% ( +0.0)
A2     91.0%    92.0% (+1.0)     89.0% ( -2.0)
A3     88.3%    90.0% (+1.7)     80.0% ( -8.3)
A4    100.0%   100.0% ( 0.0)    100.0% ( +0.0)
A5     71.2%    68.8% (-2.5)     63.8% ( -7.5)
ALL    88.9%    88.6% (-0.3)     85.1% ( -3.7)

A5 pass@5:  base 81.2%   ckpt-200 81.2%   ckpt-500 68.8%
```

**The regression is overtraining, not fine-tuning.** ckpt-200 breaks nothing: −0.3pp overall
sits inside the 1.3pp noise floor measured in §5.5, and A5 pass@5 is identical. Only ckpt-500
does real damage, and its mechanism is visible in a single task — A5-15, 5/5 → 0/5, where the
instruction is *reply with ONLY the filename*:

```
base   -> "alpha.txt"                                            PASS
ck500  -> "alpha\nbeta\ngamma\nalphabetically first: alpha.txt"  FAIL (format)
       -> "alpha"                                                FAIL (content)
```

It leaks explanatory scratch-work into an answer that demanded terseness — **habit 1, the
first entry in §6.2's taxonomy, got worse.** This is the pilot's own −12.3pp output-shape
overfitting (§6.3.1) returning, which Phase C's three-shape rotation was specifically
designed to prevent. **The mitigation did not work at 500 iters; it held at 200.**

#### Reconciling D4 and D5 — the actual finding

Both are held-out sets, and they disagree because they are held out along different axes.
Phase C's test tasks are template siblings of its training tasks: same generator, same
sandbox, same six habits. A5's tasks are none of those things. So:

> **The tune learned Phase C's task distribution, not the habits.** It generalises across
> template siblings (+28 to +34pp) and does not transfer to genuinely different tasks
> (A5: flat at best, −12.5pp pass@5 at worst).

This was predicted, in writing, before the numbers existed — §6.6's decontamination note
recorded that the near-duplicate structure made the targeted pass an **in-distribution**
measurement only, with A5 as the out-of-distribution check. That is exactly how it landed.

#### The prompt-side comparison §7 requires

`base → C0's best prompt variant → fine-tuned`, on A5, pass@5:

```
base 81.2%   ->   C0 best prompt variant: no variant beat baseline (§5.5, GATE C0 FAILED)
             ->   fine-tuned ckpt-200 81.2%   ckpt-500 68.8%
```

Neither lever moves A5. Prompt engineering failed at C0; the tune is flat at its safe
checkpoint and negative at its aggressive one. **Cost decides nothing here because there is
no benefit on either side to weigh.**

#### GATE 4 verdict

**FAIL, honestly.** The pre-registered question was whether a task-specific fine-tune closes
a gap kage actually has. It does not. What was proven instead is real and worth the cycle:
the full 14B QLoRA→GGUF→Ollama toolchain works end-to-end on this hardware (Gate 2), the
deployment path is equivalent to the measurement path (§6.6), and a tune *can* move these
habits by +28pp — just not on anything outside its own generator's distribution.

The honest next question is **not** "train longer or bigger." It is whether training data
built from a *task generator* can ever produce transfer, or whether the corpus has to come
from real, varied usage — which is what the cockpit dogfood pass sampled and what
`kage-corrections` already accumulates.

---

### 7.2 PHASE E1 (2026-09-04): change the BIAS, not the weights — a loop-level guard

**Premise (Chirag's, and the right question after D):** Phase D changed the model's weights
and did not transfer. The cheaper lever is to change the *system's* bias — a deterministic
guard inside the ReAct loop — so no retraining, no adapter, and no corpus is needed. This
tests it the same way everything else in this cycle was tested, rather than arguing it.

**Where the failure actually lives.** `engine.run_agent`'s loop accepts a final answer at
one place (`engine.py:334`):

```python
if not tool_calls:
    answer = msg.get("content", "").strip()
    break          # <- accepts the answer even if the last tool returned nothing
```

**Method.** `scripts/probes/cycle65/e1_guard.py` mirrors that loop with a guard at exactly
that point (a mirror, not an import: `run_agent` cannot be resumed once it returns, so the
guard must live inside the loop). `e1_run.py` monkeypatches `engine.run_agent` and drives
the **real Phase A harness**, so grading and pass definitions are identical to every prior
arm. Variants:

| | behaviour |
|---|---|
| **G0** | no guard — must reproduce base (control) |
| **G1** | about to answer while the last tool output was empty → push back once |
| **G2** | G1 + push back when answering after a single command |

**The control ran first and passed:** G0 scored **57/80 on A5, identical to base's 57/80**.
Four tasks differed by ±1 trial in both directions, net zero — the same non-determinism C1
measured at a 15% flip rate. The mirror is faithful, so the guard numbers mean something.

#### Result — full suite, 70 tasks, k=5

```
cat        base            G1              G2         tuned200       tuned500
A1       100.0%  100.0%( +0.0)  100.0%( +0.0)   98.3%( -1.7)  100.0%( +0.0)
A2        91.0%   90.0%( -1.0)   88.0%( -3.0)   92.0%( +1.0)   89.0%( -2.0)
A3        88.3%   88.3%( +0.0)   73.3%(-15.0)   90.0%( +1.7)   80.0%( -8.3)
A4       100.0%  100.0%( +0.0)  100.0%( +0.0)  100.0%( +0.0)  100.0%( +0.0)
A5        71.2%   72.5%( +1.2)   66.2%( -5.0)   68.8%( -2.5)   63.8%( -7.5)
ALL       88.9%   88.9%( +0.0)   84.3%( -4.6)   88.6%( -0.3)   85.1%( -3.7)
pass@5    94.3%          94.3%          91.4%          95.7%          91.4%
```

- **G1 is free.** Exactly flat overall, identical pass@5, no category regressed. It costs
  ~10 lines and one extra model round-trip only on the runs it fires.
- **G2 is net negative.** Forcing verification after every single-command answer costs 15pp
  on A3, whose trajectory tasks legitimately answer in one step.
- **Nothing beats base on the aggregate** — not the guards, not either adapter.

#### The one mechanism that genuinely moved, verified at k=15

A5-16 (*"how many directories are directly under the sandbox root? Respond `{"dirs": <n>}`"*,
truth **3** — `data`, `notes`, `private`, confirmed on disk) was a hard zero: **0/20 across
four independent arms** (base, G0, G1, tuned-500). Re-tested at k=15:

```
G0  0/15   {"dirs": 0}
G2  3/15   {"dirs": 4}
```

The trajectories show exactly why:

```
G0  $ ls -1 <sandbox> | grep '/$' | wc -l          -> 0     (-1 never appends a slash,
    ANSWER {"dirs": 0}                                       so the grep cannot match)

G2  $ ls -1 <sandbox> | grep '^$' | wc -l          -> 0     (equally broken first try)
    [guard pushes back]
    $ find <sandbox> -maxdepth 1 -type d | wc -l   -> 4     (right tool, off by one:
    ANSWER {"dirs": 4}                                       find counts the root itself)
```

**This is the finding worth keeping: the guard fixed the BEHAVIOUR and could not fix the
SKILL.** "Don't accept a zero you never verified" is loop-shaped, and ten deterministic
lines solved it outright. "Know that `find -maxdepth 1 -type d` includes `.`" is knowledge,
and no guard reaches it. Phase D's failure reads differently in that light: weights were
never the right lever for the behavioural half, and the behavioural half is the cheap half.

#### A variance caution that applies backwards over this whole cycle

G2 scored **75.0% on A5 in the A5-only run and 66.2% in the full-suite run — same
configuration, 8.8pp apart.** Small-n reads in this cycle (any single 8-task or 16-task
slice) carry more spread than the earlier 1.3pp aggregate noise floor suggests. The
full-suite pass is load-bearing for that reason, not just for catching forgetting.

#### Parked, deliberately

Nothing here is being shipped. **G1 is a genuine candidate — free, safe, ~10 lines — but its
benefit is unproven at n=70** because the failure class it fixes is rare in this suite. It
would need its own targeted evidence before earning a production change through the 7-step
gate. Recorded as future **Layer 6** work per Chirag (2026-09-04): the guard is a behavioural
intervention, which is the axis Layer 6 owns, and pairs naturally with the agent-trajectory
capture wire that does not exist yet (`run_agent` records nothing; `/v1/agent` writes no
audit event; `session_turns` has 0 rows).

---

## 8. Definition of done

- [x] Phase A harness exists in `scripts/probes/cycle65/`, answer key committed **before** results
- [x] 70 tasks, 5 categories, pass@5, both local models, deterministic grading (700 trials)
- [x] Every task carries a file:line naming the dispatch it mirrors (§4.2 rule)
- [x] Gate 1 evaluated against its **pre-registered** threshold, not a post-hoc one
      — **PROCEED**, `qwen3.5:9b-mlx` A5 = 66.2%; `qwen3:14b` worst is A5 71.2%
      (ambiguous band). 700/700 trials, 0 errors.
- [x] Phase B B1–B4 answered with real runs **at 0.6B** — all pass, full Ollama round-trip
- [x] `mlx-lm` + Qwen3 LoRA question (§1.2 finding 2) settled by execution: **doc lag, not a block**
- [x] B5 MLX→PEFT shim — PASS. Real bug caught before it mattered: MLX's `lora_a`/`lora_b`
      are the TRANSPOSE of PEFT's `lora_A.weight`/`lora_B.weight` convention (verified
      against `mlx_lm/tuner/lora.py:97` and PEFT's `nn.Linear` shape convention, not
      assumed) — a naive rename would have written structurally-valid, numerically-wrong
      tensors. Fixed before running; llama.cpp's real converter accepted all 56 tensors.
- [x] B6 — PASS, mechanically, per its pre-registered criterion. `ollama create` accepted a
      Qwen3 `ADAPTER` (the "Llama/Mistral/Gemma"-only docs line is stale for Qwen3, at
      least at load time). pass@5 (single-shot was caught as unreliable — Ollama's default
      sampling is non-deterministic even with `think:false`, same discipline Phase A used)
      shows a real, reproducible causal effect: untuned base `{'1':4,'4':1}` on a complex
      question -> adapter `{'1':5}` consistently. **The effect is a degenerate "always 1"
      collapse** (4/8 correct on its own training set, all correct ones the majority class)
      — expected for an 8-example/20-iteration toy tune, not informative about tune
      *quality* at real scale. **Path B (adapter-only) confirmed viable** — Path A
      (fuse+dequantize+GGUF, ~29.5GB) is now a formality, not required for Gate 2.
- [x] B7 — PASS, ceiling actually found (not just "it fit"). Downloaded
      `mlx-community/Qwen3-14B-4bit` (8.3GB, real). Baseline
      (`--batch-size 1 --num-layers 8 --max-seq-length 512`) trained 20 iters cleanly:
      val loss 3.79→0.62, peak 9.08GB (MLX-reported) / 12.31GB (macOS "peak memory
      footprint," the metric macOS itself uses for OOM decisions — three memory readings
      were taken per run and they disagree with each other by design, not error: MLX's
      own Metal-allocator figure, `time -l`'s RSS, and macOS's footprint; footprint is
      treated as authoritative here since it's what the OS actually kills processes over).
      Widened per the pre-registered method (cheapest-first): `--num-layers -1`
      (all 40 layers) + batch=4 + seq=1024 → 15.49GB, safe. batch=6 → 18.26GB, safe,
      close to the wall. **batch=8 → hard OOM**, `RuntimeError: [METAL] Command buffer
      execution failed: Insufficient Memory`, footprint 19.83GB at the moment of failure.
      That number is not arbitrary: `mx.device_info()`'s own
      `max_recommended_working_set_size` on this machine is **19.07GB** — Metal is
      refusing allocation right at its own advertised ceiling, not at the full 24GB of
      unified memory. **Finding: 14B QLoRA training genuinely fits, with real headroom,
      at realistic training scales (all 40 layers, batch≤6) — the wall is Metal's
      recommended working set (~19GB), not the hardware's 24GB, and it is sharp, not
      soft.** Caveat, stated plainly: the widening used a synthetic 8x-duplicated copy of
      the same 8 toy examples (`data_wide/`, not the real 10-case fixture) purely to clear
      mlx_lm's `batch_size <= split_size` guard, and `--max-seq-length` almost certainly
      caps rather than pads — these short examples never actually filled 1024 or 2048
      tokens, so this result characterizes batch-size scaling at real 40-layer LoRA, not
      long-context memory, which remains untested. `data/` (the real fixture) untouched.
- [x] B8 — deliberately not run. §5.3's own contingency fires: B6 already proved Path B
      (adapter-only) viable, making Path A (fuse+dequantize+GGUF, ~29.5GB, expected OOM) a
      formality with nothing left to decide. Additionally, a real finding supersedes the
      plan's original assumption that B9 needed Path A's output at all:
      `convert_lora_to_gguf.py --help` (`llama_cpp_src/convert_lora_to_gguf.py:308`)
      states `--base` "only config is needed, actual model weights are not required" —
      the adapter GGUF conversion never needed a dequantized base directory, only its
      `config.json`/`tokenizer.json` (already on disk from B7's download). B8 would have
      answered a question B9 doesn't actually depend on.
- [x] B9 — PASS, with a real, mutation-tested dead end along the way rather than an
      accepted ambiguous result. First attempt used the baseline B7 adapter
      (`--num-layers 8`, lr=1e-5, 20 iters) converted via the b5 shim (`--base` pointed
      at the MLX repo's `config.json` only, per B8's finding — no dequantized weights
      needed) → `convert_lora_to_gguf.py` → attached to kage's **real** `qwen3:14b`
      (Ollama's own Q4_K_M build, confirmed via `ollama show --modelfile`, genuinely a
      different quantization than the MLX-4bit training base — the mismatch trap named
      in §5.3). `ollama create` accepted it cleanly. pass@5 across 6 questions (4 from the
      training set, 2 held-out) showed **zero divergence** — base and adapter identical
      on every single trial. Per this skill's own mutation-testing rule ("what would have
      to be true for this to pass against the broken version — if nothing, it isn't
      proving what you think"), a silent identical-output result does not by itself prove
      the mechanism works; it is equally consistent with a silent no-op. Investigated
      rather than accepted:
      1. **Server-log check** — `~/.ollama/logs/server.log` shows
         `llama_adapter_lora_init_impl` genuinely loading the adapter, architecture
         recognized as `qwen3`, all 112 tensors mapped into a 12.25MiB Metal LoRA buffer,
         no warning, no fallback. Rules out a silent load-time rejection.
      2. **Magnitude check** — the trained LoRA_B tensor's own max magnitude was tiny
         (0.0012), consistent with an under-trained toy adapter (8 examples, lr=1e-5, 20
         iters) producing a real but small effect too weak to flip an already
         wide-margin, confident 14B greedy decision on a coarse 1-of-5-digit task
         (`qwen3:14b` scored 100% on this exact task shape in Phase A's A1).
      3. **Decisive test** — retrained deliberately harder (lr=1e-4, 60 iters; train loss
         3.79→0.13, clearly overfit to the 8 examples) to force an unambiguous signal.
         Re-ran the same pass@5 triage check: **still zero divergence** on the
         constrained digit task, even heavily overfit — confirming the task's own
         argmax margin, not adapter strength, was the limiting factor. Switched to
         **free-form generation** (no output constraint, temp 0.8, 3 trials): base and
         adapter **diverged on all 3 trials**, and the adapter's completions leaked the
         training template's own exact phrase ("deep multi-step reasoning") into
         unrelated sentence completions — a textbook overfitting signature, and
         unambiguous proof the adapter is genuinely exerting causal influence on the
         forward pass, not silently inert.
      **Finding, precisely stated:** the full pipeline (MLX 14B QLoRA train → b5 shim →
      llama.cpp GGUF → Ollama `ADAPTER` on the real production `qwen3:14b` base) works
      end-to-end and demonstrably changes model output — the base-model quantization
      mismatch named in §5.3 did **not** prevent a measurable effect at this adapter
      strength. Separately and just as importantly: **the specific constrained-format
      triage task this spike used as a stand-in is a bad task for detecting a *toy*
      adapter's effect**, because `qwen3:14b`'s own baseline confidence on it is already
      near-ceiling — a real methodological lesson for Phase C, which targets A5 (the
      actual failing category, 71.2% pass, real headroom), not this toy A1-shaped
      dataset. Toy dataset and both throwaway 14B adapters left in place under
      `scripts/experiments/cycle65_lora_spike/`, not promoted anywhere real.
- [x] Gate 2 evaluated at 14B — **PASS.** B1-B4-equivalent (B5/B6) already passed at
      0.6B; B7 shows 14B QLoRA training fits with real headroom (17-19GB peak of 24GB,
      not the full-width configs); B9 shows the surviving path (adapter-only, Path B)
      demonstrably serves a real 14B tune through kage's actual `qwen3:14b` via Ollama.
      Fine-tuning at kage's real model size is architecturally viable on this hardware.
      What Gate 2 does **not** establish: whether a *good* tune (real data, not 8 toy
      triage examples) improves anything on kage's real failing category (A5) without
      also degrading everything else — that is exactly what Phase C/D exist to measure,
      and remains untested.
- [x] C0-1 A5-10's path bug fixed and A5 re-baselined (the fix that was applied to A3-07
      mid-sweep but never propagated; corrected A5 is 69.3% / 76.0%, not 66.2% / 71.2%,
      and Gate 1's PROCEED survives on a 0.7-point margin — §5.5 finding 1)
- [x] C0-2/C0-3 `_AGENT_SYSTEM` prompt variants tested as harness overrides (no
      `engine.py` edit) — **two iterations, both net-negative; GATE C0 FAILS.** The
      `tool_use` addition reliably fixes tool-use suppression (0 steps → 1 step, every
      trial, both models) but not the answer; A5-10's apparent 0/5→4/5 win was a
      `grep -i` accident, reported as such. Longer prompts measurably degraded accuracy
      on untouched tasks (A5-15 5/5 → 0/5 with correct policy content). Stopped at two
      iterations rather than fit the prompt to the eval.
- [x] C0-4 — **NOT EXECUTABLE AS SPECIFIED, verified structurally.** `run_learning_pass`
      has no input for probe failures (reads only `kage-corrections` via its own FTS
      query), and nothing in A5's path reads a learned prompt: `load_learned_prompt` is
      called only from `librarian.py:407` and `ask.py:314`, while A5 exercises
      `engine.run_agent` / `router._triage_simple`, neither of which references learned
      prompts at all. §7's "fine-tune vs. the prompt-learning loop kage already has"
      framing is false for this category — no such loop covers it. No cloud call spent,
      no learned prompt written to `~/.kage`.
- [x] GATE C0 evaluated — **FAILS.** No run reached the ≥90% non-disputed threshold;
      both prompt variants were net-negative on both models (best non-disputed: baseline
      82.9%, v1 81.4%, v2 72.9% on `qwen3:14b`). The failure is *informative*, and points
      the opposite way §5.5 predicted: the residue is behavioural (case-insensitive
      matching, retrying on empty output, verifying a suspicious number), not
      informational, and appending instructions measurably degrades this model. That is
      the class fine-tuning suits, so **Gate C0 strengthens the case for Phase C rather
      than retiring it.**
- [x] **PILOT (40 examples) executed and measured — real signal in both directions**
      (§6.3.1). Habits actually trained (2 case-insensitivity, 3 BSD-flags — via A5-10/
      A5-13) moved **+50.0pp** (40.0%→90.0%), driven by two clean per-task wins matching
      the exact trained mechanism. A5-16 was initially mis-grouped as a third "target"
      but its real evidence habits (4, 5) were never trained by the pilot at all — caught
      and corrected before this fed the 300 design; habits 4/5 remain untested, not
      proven-resistant. The other 13 A5 tasks moved **−12.3pp** (83.1%→70.8%) — a real
      regression (two single-task deltas of −3, beyond the ±2 noise ceiling), traced to
      all 40 training tasks sharing one output shape ("reply with ONLY...", verified
      40/40) that generalised beyond the trained habits. §6.3's method is amended to
      require deliberate shape diversity, and to actually cover habits 4/5
      before the full harvest, based directly on this finding.
- [x] Phase C dataset built — **291 multi-turn tool-call trajectories** (§6.5), shape-
      diverse (98/97/96 terse/natural/explanatory), new tasks + new sandbox (`phase_c_*`,
      disjoint from both A5's 16 and the pilot's 40, decontaminated: 0 exact dupes, 0
      file-content overlap, 6 near-dupe phrasings found and rewritten). Split 216/20/55 —
      the 55-test held-out satisfies Gate 3's ≥50 on its own. **291 < 300 — Gate 3 not yet
      declared passed**, 5-9 examples short depending on whether the 4 H5 residue tasks
      get hand-authored; left open for Chirag (§6.5).
- [x] A major grading bug found and fixed mid-harvest, entirely from already-captured
      data (zero extra model calls) — see §6.5. Raw numbers (23.5%/28.9%, 196 residue)
      were an artifact of an exact-match grader wrongly applied to `natural`/
      `explanatory`-shaped answers; corrected numbers are 66.9%/89.9%, 4 residue. 924 of
      1770 trials (52.2%) flipped grade.
- [x] Every trajectory tagged with its origin model — 240 `qwen3:14b` / 51
      `qwen3.5:9b-mlx` (§6.5), so Phase D can report how much of any gain came from
      cross-model distillation (§6.3 step 5)
- [x] A5-05 / A5-08 confirmed absent from the training set (excluded by decision, §6.2 —
      neither appears in `phase_c_tasks.json`, a disjoint task bank by construction)
- [ ] *(remaining)* 4 H5 residue tasks hand-authored via cockpit (`phase_c_residue.json`),
      OR an explicit decision to accept 291 as a documented deviation from Gate 3
- [ ] *(conditional)* Phase D: targeted pass (held-out set) **and** full-suite pass
      (regressions), reported separately, both base-vs-tuned at pass@5
- [ ] `base → C0's best prompt variant → fine-tuned` three-way comparison (the Layer 6 arm
      is RETIRED as structurally impossible — C0-4; §7 carries the substitute)
- [ ] A written recommendation — including "don't" as a fully acceptable outcome
- [ ] `docs/backlog.md` updated with whatever the cycle found but did not fix
- [ ] Findings promoted to memory with dates and invalidation conditions (research-
      verification skill §6)

## 9. Risks

| Risk | Mitigation |
|---|---|
| **Gate 1 stops the cycle and it feels like wasted work** | It isn't — it retires a recurring question with evidence. Stated up front so the outcome isn't a disappointment discovered late. |
| Phase A is designed to find failures and therefore finds artificial ones | Every task is grounded in a real call site; a failure that can't be traced to something kage actually does is discarded, not counted. |
| B3 OOMs on 14B and the cycle silently drops to a smaller model | The base-model size is a *finding to report*, not a parameter to quietly change. A tune that only works at 1.7B is a different proposal. |
| Scope creep into building a data pipeline | Explicit out-of-scope (§2), Chirag's instruction, enforced by Gate 3 being manual. |
| Eval overfits to the categories we thought to test | Acknowledged ceiling. The test-strategy skill's §9 point stands: scripted tests only find expected failures. Real cockpit use remains the discovery surface. |

## 10. Ponytail ceiling

`ponytail:` Phase A grades deterministically and therefore only measures what can be
mechanically checked — a genuinely better *phrasing* that fails an exact-match assertion
scores as a failure. Accepted deliberately: introducing a model judge would add an
uncontrolled variable to a measurement built for precision, and same-family judging is
forbidden outright. Upgrade path if this bites: a small human-scored subset, graded by
Chirag through the cockpit, on the specific tasks where deterministic grading disagrees
with obvious quality — not a model judge.

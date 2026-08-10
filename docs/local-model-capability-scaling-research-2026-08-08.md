# Local-model capability scaling — research (2026-08-08)

*Reference/investigation doc, not a pitch. No cycle number per the doc-naming rule.*

## Origin

Follow-on from the turbo-fieldfare research (`turbo-fieldfare-gemma4-ssd-moe-research-2026-08-08.md`).
The user's actual question was broader than that one repo: what techniques exist, in general,
for making kage's local tier (currently Qwen3 14B dense, via Ollama) "smarter" — more effective
capability/parameters — without necessarily changing hardware. Two passes, both via the
`research-verification` skill:

1. **Discovery pass** (Step 1a/2b/3d, cloud-side search, deliberately unverified) — survey what
   exists online and in the literature.
2. **Verification pass** (Steps 2-4) — clone the four live/real candidate repos from the survey
   and check them against kage's actual constraint (Apple Silicon, 24GB unified memory, Ollama),
   plus verify what's already sitting on this machine.

## Decision this could affect

kage's Layer 4 local tier (currently `qwen3:14b`, dense, 9.3GB, via Ollama on an M5 Pro/24GB).

## Part 1: Discovery — seven categories of technique

Unverified leads, gathered by category (not exhaustive, not yet checked against kage's hardware):

1. **MoE expert-offloading engines** — KTransformers, PowerInfer/PowerInfer-2, vLLM CPU-offload,
   MoE-Infinity, HOBBIT, FloE, SpecOffload. Run a MoE bigger than fits in RAM/VRAM by caching hot
   experts and offloading cold ones to CPU/SSD.
2. **Sparse upcycling** — convert a dense checkpoint into a cheap MoE by expanding FFN layers into
   experts, reusing the dense model's training investment. Papers: Sparse Upcycling (Google, ICLR
   2023), Drop-Upcycling, BAM, Scaling Laws for Upcycling MoE Models.
3. **Contextual/activation sparsity** — predict which neurons/attention heads matter *per input*
   in an already-dense model and skip the rest. Paper: Deja Vu (2023), 2-6x claimed speedup, no
   architecture change needed.
4. **LoRA-based expert mixtures** — hot-swappable task-specific adapters instead of a bigger base
   model. LoraHub, X-LoRA, MoE-LoRA, HELLoRA.
5. **Speculative / multi-token decoding** — draft several tokens per step, verify in one pass.
   EAGLE-2/3, P-EAGLE, Medusa-style MTP.
6. **Self-speculative / layer-skipping** — a single model drafts with early layers, verifies with
   later ones; no second model needed. LayerSkip (Meta), CLaSp, SWIFT.
7. **Test-time compute scaling** — spend more inference compute per-prompt instead of more
   parameters. "Scaling LLM Test-Time Compute Optimally..." (Snell et al. 2024), s1, T1 — directly
   adjacent to kage's own `_triage_simple` (Cycle 30.1).

## Part 2: Verification — checked against kage's real constraint

Cloned and read the code/docs of the four *live* (non-stale) candidates from category 1, 3, and 6.
Platform fit (Apple Silicon Metal, not CUDA) turned out to be the load-bearing filter — it
eliminated three of four before code quality even mattered.

| Repo | Stars / last push | Evidence (from the actual cloned repo) | Verdict |
|---|---|---|---|
| **kvcache-ai/ktransformers** | 19,201★ / 2026-08-08 (`gh api`) | Build backends in `kt-kernel/setup.py`: CUDA / SYCL / ROCm / MUSA / MACA. No Metal backend; its only two Apple Silicon mentions are build-script comments — *"No AVX/AMX on Apple Silicon; assume none"* — and AMX CPU kernels **are** its whole performance story. No Metal/Apple doc among its 20 docs | ✗ Cannot run on M5 Pro |
| **SJTU-IPADS/PowerInfer** | 9,704★ / 2026-05-11 | Genuinely has Metal (`ggml-metal.m`/`.metal` — it's a llama.cpp fork). But requires ReLU-sparsified weights in a custom "PowerInfer GGUF" format with predictor weights; model zoo is ReluLLaMA/ReluFalcon/Bamboo (2023-24 era). "Qwen" appears once in the README | ✗ Would mean downgrading off Qwen3 entirely |
| **EfficientMoE/MoE-Infinity** | 338★ / 2026-08-07 | 148 files reference CUDA; 0 reference Metal/MPS | ✗ CUDA-only |
| **facebookresearch/LayerSkip** | 377★ / 2026-07-20 | License is **CC BY-NC 4.0 (NonCommercial)** — a real blocker regardless of platform. Checkpoints: Llama2/Llama3/CodeLlama only; applying it to Qwen3 needs the continual-pretraining recipe (real training compute), no pre-trained Qwen3 checkpoint exists | ✗ License + no Qwen3 checkpoint |
| DejaVu, LoraHub, X-LoRA, MoE-LoRA | 359★/2024-04, 671★/2024-07, 284★/2024-08, 89★-no-license | Checked via `gh api` `pushed_at` (not `updated_at`) | ✗ 2+ years stale, not maintained |

**The actual finding was on this machine, not in any repo.** Verified rank-1:

- `ollama --version` → **0.32.6**, installed today, ships an MLX Metal engine
  (`/Applications/Ollama.app/Contents/Resources/mlx_metal_v3` and `_v4` both present on disk).
- Ollama's own release notes (`gh api repos/ollama/ollama/releases`):
  - **v0.32.6**: *"the MLX engine now uses the model's MTP head for speculative decoding
    automatically"*
  - **v0.31.1**: MTP made Gemma 4 *"nearly 90% faster... on by default, requires no
    configuration, and does not change the model's output"*
- What's actually running: `qwen3:14b`, 9.3GB, dense (all 14B params active every token), on the
  plain llama.cpp engine — none of the above applies to it, because it's a GGUF dense model, not
  an MLX/MTP-capable one.

So categories 5 and 6 (speculative/self-speculative decoding) are **already shipped and
installed** on this machine for MLX-format models — nothing to build, only a model-format switch
away.

## Part 3: Real sizes — is a bigger MoE actually loadable on 24GB?

Queried the Ollama registry directly (`registry.ollama.ai/v2/library/qwen3.5/manifests/<tag>`,
summing layers whose `mediaType` contains `model` or `tensor` — MLX-format manifests split weights
per-tensor, which a naive "model"-only filter silently missed on the first attempt, giving false
`0.00 GB` reads; caught before reporting, not after).

| Tag | Verified weight size | Fits in 24GB? |
|---|---|---|
| `qwen3.5:9b-mlx` | 8.27 GB | ✅ comfortably |
| `qwen3.5:9b-mlx-bf16` | 17.53 GB | ⚠️ tight |
| `qwen3.5:27b-mlx` | 18.39 GB | ⚠️ tight |
| `qwen3.5:35b-a3b-int4` | 18.99 GB | ⚠️ tight |
| `qwen3.5:35b-mlx` | 20.39 GB | ⚠️ very tight |
| `qwen3.5:35b-a3b` (bf16) | 22.23 GB | ✗ effectively no headroom |
| `qwen3.5:27b-mlx-bf16` | 50.96 GB | ✗ |
| `qwen3.5:122b-a10b` | 75.78 GB | ✗ |

Current real memory state on this machine (checked live, not assumed): ~6GB RSS in use across all
running processes right now, out of 24GB total unified memory. That leaves real headroom today,
but kage's own footprint (`kage serve` + ChromaDB + Ollama's own overhead + KV cache growing with
context length) plus whatever else is normally open (browser, IDE) will eat into an 18-20GB model
budget fast — this is a genuine constraint, not a formality. None of the MoE tags above are a
comfortable fit; they're a "could work, budget carefully" fit at best.

`qwen3.5:35b-a3b-int4` (35B total / 3B active, int4, 18.99GB) is the closest match to the
"increase parameters, keep active compute low" idea the user asked about, and it's the smallest of
the genuinely-larger options. Quantization level beyond the tag name (e.g. exact int4 scheme) was
not independently re-verified — the 18.99GB figure is real, the "int4" label is Ollama's own tag
naming, taken at rank 2 (vendor artifact), not independently probed further.

## Recommendation

**Don't build or adopt any of the four cloned repos** — three fail on platform (CUDA-only), one
fails on both platform-doc-absence and licensing, and the koRel one that does support Metal
requires abandoning Qwen3 for 2023-era ReLU-sparsified checkpoints.

**Do try what's already installed for free:** pull `qwen3.5:9b-mlx` (safe, comfortable fit) or
`qwen3.5:35b-a3b-int4` (tighter, but the actual MoE/active-parameter case) and A/B them against the
current `qwen3:14b` on real kage prompts — Layer 4 routing decisions, Scout-style reasoning, code
tasks. Ollama's MTP speculative decoding activates automatically on the MLX engine, so this test
also validates category 5/6 (self-speculative decoding) for free, since it's already running for
any MLX-tagged model.

**Test-time compute scaling (category 7)** is worth a second look independent of any model swap —
it's the one category that doesn't touch models or repos at all, and it's already the exact
pattern behind kage's `_triage_simple` (Cycle 30.1). Worth revisiting whether that mechanism could
be extended, rather than treated as a one-off cost-routing check.

## Open / not verified

- Whether `qwen3.5:35b-a3b-int4`'s real-world tok/s and answer quality on kage's actual workloads
  (Layer 4 routing calls, Scout summarization, code tasks) beats `qwen3:14b` enough to justify the
  tighter memory budget — not tested, needs a real local A/B.
- Exact quantization scheme behind the "-int4"/"-mlx" tag names — taken from Ollama's own naming,
  not independently probed.
- Whether `kage serve` + ChromaDB + Ollama's own process overhead, running concurrently with an
  18-20GB model, causes real memory pressure in practice — the ~6GB current-RSS reading is a
  snapshot, not a load test.

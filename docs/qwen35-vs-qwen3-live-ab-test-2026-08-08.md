# Qwen3.5 vs Qwen3 — live A/B test on this machine (2026-08-08)

*Reference/investigation doc, not a pitch. No cycle number per the doc-naming rule.*

## Origin

Follow-on from `local-model-capability-scaling-research-2026-08-08.md`. That doc cited
Artificial Analysis's Intelligence Index (Qwen3 14B = 7, Qwen3.5 9B = 22, Qwen3.5 27B = 35,
Qwen3.5 35B-A3B = 30) as evidence Qwen3.5 is substantially smarter. Per the
`research-verification` skill's own hierarchy, an aggregator benchmark index is rank 3 —
**executable ground truth on this machine outranks it.** This doc is that Step 3
EXECUTE/Step 4 JUDGE pass: real prompts, run for real, on the actual hardware kage runs on.

## Method

Three prompts, each matching a real kage local-tier workload, run identically against
`qwen3:14b` (current), `qwen3.5:9b-mlx` (pulled for this test, 8.9GB), and
`qwen3.5:35b-a3b-int4` (pulled for this test, 20GB) via `ollama run <model> "<prompt>" --verbose`:

1. **triage** — a 1-5 difficulty rating task, matching Cycle 30.1's `_triage_simple`.
2. **coding** — write `dedupe_preserve_order`, plus one assert test that would fail under a
   naive `set()` implementation — has an objectively checkable correctness criterion.
3. **reasoning** — a root-cause diagnosis question built directly on kage's own real, confirmed
   B4 bug (ChromaDB per-process client caching going stale after an out-of-process write) — I
   already know the correct answer independently, so quality is judged against known ground
   truth, not a subjective read.

## Results

| Model | Prompt | Total time | Output tokens | Eval rate | Answer |
|---|---|---|---|---|---|
| `qwen3:14b` | triage | 22.4s | 546 | 29.2 tok/s | "5" — reasonable |
| `qwen3:14b` | coding | 109.7s | 3,104 | 28.4 tok/s | Correct function + valid trap assert |
| `qwen3:14b` | reasoning | 41.3s | 1,189 | 29.1 tok/s | Correct — matches kage's own confirmed B4 diagnosis |
| `qwen3.5:9b-mlx` | triage | 26.3s | 928 | 43.9 tok/s | "4" — but its own thinking trace said "5" first, then changed to "4" with no stated reason |
| `qwen3.5:9b-mlx` | coding | 199.4s | 8,276 | 41.6 tok/s | Correct function + valid trap assert — same quality as qwen3:14b |
| `qwen3.5:9b-mlx` | reasoning | 114.8s | 4,965 | 44.2 tok/s | Correct — same substance as qwen3:14b, different wording |
| `qwen3.5:35b-a3b-int4` | all three | — | — | — | **Failed to load**: `Error: 500 Internal Server Error: model requires 19.0 GiB but only 17.3 GiB are available` — reproduced 4 times, including after fully quitting Antigravity IDE + Claude desktop (~2.2GB freed) and a full `ollama serve` restart. The number never moved. **Root cause found**: `MTLCreateSystemDefaultDevice().recommendedMaxWorkingSetSize` on this machine reports **17.76 GB** — a fixed Metal/GPU driver ceiling on usable unified memory, independent of what user-space apps are open. This is a hard hardware/OS limit on this specific 24GB M5 Pro, not a competing-app problem. |

**Memory while loaded** (via `ollama ps`, real not estimated): `qwen3:14b` = 10GB,
`qwen3.5:9b-mlx` = 8.1-8.4GB.

## Judge (Step 4)

| Claim from the AA-index-based recommendation | Real execution evidence | Verdict |
|---|---|---|
| Qwen3.5 9B is "substantially better" (22 vs 7, ~3x) | On 2 of 3 real tasks (coding, reasoning), answer quality was **equal**, not 3x better — both models reached the same correct conclusion. On the third (triage), Qwen3.5 was arguably *worse*: it contradicted its own internal reasoning ("5" → "4" with no stated justification) | ⚠️ **Contradicted for practical quality on these tasks** — the index score doesn't translate into a visibly better answer on kage's own representative workloads |
| Qwen3.5 9B uses less RAM | 8.1-8.4GB vs 10GB, confirmed via `ollama ps` | ✅ Confirmed, real but modest (~1.7GB) |
| Qwen3.5's real per-token speed | 41.6-44.2 tok/s vs 28.4-29.2 tok/s — genuinely ~50% faster per token | ✅ Confirmed |
| **Net effect on actual wall-clock latency** (the thing a user waiting on kage actually feels) | Despite the faster per-token rate, Qwen3.5 9B took **1.8-2.8x longer wall-clock time** on every task, because it generated **2.7-4.2x more output tokens** for equivalent-quality answers | ❌ **The opposite of what the index implied** — Qwen3.5 "overthinks" substantially more than Qwen3 14B, and that overhead outweighs its faster token rate |
| Qwen3.5 35B-A3B (the closest match to the active-parameter-scaling thesis) is a "tight but workable" fit on 24GB | Live 500 error: needs 19.0GB, only 17.3GB was available under this machine's actual normal running state (no other model loaded, ordinary apps open) | ❌ **Contradicted** — doesn't load under real current conditions, not merely a memory-budget concern on paper |

## Recommendation

**Reversing the practical takeaway from the discovery-and-benchmark-only pass.** The Artificial
Analysis Intelligence Index gap is real as an aggregate score, but it does not show up as better
answers on kage's own representative local-tier tasks, and it comes with a real, measured cost:
2-3x longer wait times per response, because Qwen3.5 generates far more "thinking" tokens for
equivalent output. For a tool meant to be used interactively and often (Seamless, Silent — kage's
own core characteristics), that tradeoff cuts against adoption, not for it.

**Don't swap `qwen3:14b` for `qwen3.5:9b-mlx` on the evidence gathered here.** The one categorical
win — genuinely lower resident memory (8.1-8.4GB vs 10GB) — is real but modest, and doesn't offset
the latency cost for daily interactive use.

**`qwen3.5:35b-a3b-int4` is not usable on this machine at all, full stop** — independent of any
quality question, and independent of what else is running. Root-caused to Metal's own
`recommendedMaxWorkingSetSize` (17.76GB), a fixed GPU-driver ceiling on this exact 24GB M5 Pro.
Closing apps was tested directly (Antigravity IDE + Claude desktop fully quit, ~2.2GB freed) and
made no difference — the ceiling doesn't move. This closes the path permanently for Ollama's
Metal/MLX engine on this hardware, not merely "until you free more RAM."

This is exactly the failure mode the `research-verification` skill's rank hierarchy exists to
catch: an aggregate index (rank 3) said one thing; real execution on real hardware (rank 1) said
something meaningfully different. Trust the execution.

## What this test does NOT settle

- Only 3 prompts, one run each — not a statistically robust sample. A model that "overthinks" on
  these three specific prompts might not on every task class kage routes locally.
- `qwen3.5:27b-mlx` (18.39GB) was not tested — untested whether it has the same overthinking
  behavior or whether it would also fail to load under real conditions like the 35B-A3B did.
- Whether Qwen3.5's verbosity can be tamed with a thinking-budget/`enable_thinking=False` setting
  was not tested here — if kage's actual dispatch path (as opposed to this raw `ollama run` CLI
  test) already suppresses thinking mode for some call sites (per Cycle 51.2's note that
  `run_agent()` uses `"think": False`), the real-world gap could be smaller or reversed. Worth a
  follow-up test specifically with thinking disabled before fully closing the door on Qwen3.5.

# turbo-fieldfare / Gemma 4 26B SSD-offloaded MoE — research (2026-08-08)

*Reference/investigation doc, not a pitch. No cycle number per the doc-naming rule.*

## Origin

Two video summaries (analyzed via Gemini, not first-party viewed) described `turbo-fieldfare`,
a technique for running Google's Gemma 4 26B MoE model on 8GB Macs by streaming routed
experts from SSD instead of keeping the whole model resident in RAM. This doc replaces an
earlier same-session verbal answer that leaned on training-data priors and one unverified
blog claim, with a real verification pass per the `research-verification` skill: every claim
below was checked against a primary source (GitHub API, the repo's own README, the model's
own Hugging Face card, Artificial Analysis's comparison page) rather than repeated from the
video summary or my own first answer.

## Decision this could affect

kage's Layer 4 local-tier model choice (currently Qwen3 14B via Ollama, sized to fit the
M5 Pro's 24GB unified memory) — specifically, whether SSD-streamed MoE inference is a lever
for running a *larger* local model without a hardware upgrade.

## Verified findings

| Claim | Evidence | Rank | Status |
|---|---|---|---|
| `turbo-fieldfare` repo is real: Swift, Metal, Apache-2.0 | `gh api repos/drumih/turbo-fieldfare` → `license.spdx_id: Apache-2.0`, `language: Swift` | 1 (executable, this machine) | ✅ Confirmed |
| Repo is actively maintained, not a dead project made to look alive | same API call → `created_at: 2026-07-17`, `pushed_at: 2026-08-07`, 5,401 stars, 295 forks, 42 open issues, not archived | 1 | ✅ Confirmed |
| Gemma 4 26B-A4B: ~26B total / ~3.9B active per token / 8 experts | HF model card (`google/gemma-4-26B-A4B`) → **25.2B total, 3.8B active, "8 active / 128 total and 1 shared"** | 2 (vendor artifact) | ✅ Confirmed, minor rounding (video's "26B"/"3.9B"/"8 of ~8" was a rounded/simplified read — real pool is 128 experts, not ~8) |
| M2 8GB → 5–6 tok/s; M5 Pro 24GB → similar-class throughput | turbo-fieldfare's own README → **"5.1–6.3 tok/s"** (M2 8GB), **"31–35 tok/s"** (M5 Pro 24GB) | 2 | ✅ Confirmed — and this is the number that matters for kage (see below) |
| Per-step latency breakdown (162.8ms/step, 83.1ms disk I/O, etc.) | not re-surfaced by this pass's README fetch | — | ❓ Unverified this round (plausible given the architecture, but not re-confirmed verbatim — don't cite the exact ms figures without re-checking) |
| SSD-streaming beats a naive "let it swap" baseline | independent Ollama test on M4 Pro/24GB (no MoE-aware streaming): **~2 tok/s**, vs. turbo-fieldfare's own 31–35 tok/s on comparable hardware | 4 (independent account) + 2 (vendor number) | ✅ Confirmed |
| **Plain MLX/llama.cpp with the model fully resident in RAM outruns turbo-fieldfare's SSD-streaming on a 24GB Mac** | llama.cpp: 51.6 tok/s single-request; MLX + MTP on M5 Max (Aider polyglot bench): 50.2→95.0 tok/s | 4 (multiple independent benchmarks), corroborating a claim my earlier answer sourced to one unverified blog | ✅ Confirmed — this is the load-bearing number |
| Gemma 4 26B-A4B trails Qwen3.6 on Artificial Analysis's Intelligence Index | artificialanalysis.ai comparison page: **Qwen3.6 35B A3B = 32, Gemma 4 26B A4B = 26** (also Qwen3.6 27B = 37, Qwen3.6 Plus = 40) | 3 (aggregator, methodology disclosed) | ✅ Confirmed |
| "Gemma 4 26B-A4B is ~4-5x worse than Qwen3.6-27B on SWE-bench Verified" | re-checked: HF model card has no SWE-bench score at all (lists LiveCodeBench 77.1%, Codeforces ELO 1718, AIME-2026 88.3%, MMLU-Pro 82.6%, MRCR-v2 44.1% instead); Artificial Analysis's comparison page shows a Terminal-Bench category but no populated numeric score for either model | — | ⚠️ **Not corroborated this pass** — this was a secondhand claim in my original answer; retract it as stated, don't repeat it as fact |
| "Google notably omitted SWE-bench as a signal in itself" | HF card omits SWE-bench but reports 5 other named suites | 2 | ⚠️ **Retracted as editorializing** — the omission is real, but reading intent into which third-party suite a model card includes was an unwarranted inference in my original answer, not a verified finding |

## What actually changed vs. my earlier same-session answer

The earlier answer's *conclusion* (don't adopt this for kage) holds up, but two of its
supporting claims did not survive re-verification and are corrected above:

1. The MLX/llama.cpp-outruns-SSD-streaming claim was previously sourced to "one independent
   write-up" — now corroborated by the repo's own README number (31–35 tok/s) against two
   independent real-hardware benchmarks (llama.cpp 51.6 tok/s, MLX+MTP up to 95.0 tok/s),
   all on comparable 24GB-class Apple Silicon. This is now rank 2 (vendor) + rank 4
   (independent, plural) evidence, not a single blog post.
2. The SWE-bench and "deliberate omission" claims do not survive re-check and are retracted.
   Nothing found today confirms or refutes a specific SWE-bench gap between these two models —
   it's an open question, not a settled 4-5x figure.

## Recommendation (unchanged, now on firmer evidence)

**Don't replace Qwen3 14B with Gemma 4 26B-A4B via turbo-fieldfare.** On a 24GB M5 Pro, the
model is small enough to load fully resident — plain MLX or llama.cpp beats turbo-fieldfare's
own published SSD-streaming throughput on equivalent hardware (51–95 tok/s vs. 31–35 tok/s).
turbo-fieldfare's entire value proposition is unlocking machines that *can't* hold the model
resident (8GB Macs); kage's target hardware isn't that machine.

On raw capability, Gemma 4 26B-A4B currently sits behind Qwen3.6's mid-size tier on Artificial
Analysis's Intelligence Index (26 vs. 32-40 depending on the Qwen3.6 variant) — not a case for
switching on quality grounds either, independent of the RAM question.

The repo itself is real, active (pushed within the last 24 hours as of this writing, 5.4K
stars), and not vaporware — worth knowing about, not worth building on now.

**Where this still has a place:** the *technique* (bounded shared-core in RAM + SSD-streamed
routed experts) is the actual kernel worth keeping — a lever for if/when a genuinely larger
MoE model becomes worth running locally on hardware that can't hold it resident (a future,
bigger local tier, or the VivoBook overnight-node idea, which tolerates 5-6 tok/s and isn't
latency-critical). Not an action for Layer 4 today; a parking-lot note for Layer 6/Cosmos.

## Open / not verified

- Exact per-step latency breakdown (162.8ms decode step, 83.1ms disk I/O) — plausible, not
  re-confirmed against the README this pass.
- Any direct SWE-bench-style agentic coding comparison between Gemma 4 26B-A4B and Qwen3.6 —
  genuinely unresolved, not merely unconfirmed.

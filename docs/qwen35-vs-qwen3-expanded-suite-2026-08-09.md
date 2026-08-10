# Qwen3.5 vs Qwen3 — expanded 15-case suite (2026-08-09)

*Reference/investigation doc, not a pitch. No cycle number per the doc-naming rule.*

## Origin

Follow-on from `qwen35-vs-qwen3-live-ab-test-2026-08-08.md`, whose 3-prompt sample was judged
too small to act on. Before building a larger suite, researched how large AI labs actually build
evals — Anthropic's own "Demystifying evals for AI agents" engineering post, plus IFEval,
HumanEval/MBPP, MMLU/GPQA conventions. Applied directly:

- **Code-based graders over subjective judgment wherever possible** (Anthropic: "choose
  deterministic graders where possible... grade what the agent produced, not the path it took").
- **Reference criteria written before running anything** (this doc's `ANSWER_KEY.md`, committed
  before either model saw a single prompt — avoids post-hoc rationalization).
- **Balanced positive/negative cases** (Anthropic: test both "should act" and "should NOT act" —
  applied here as category D: does the model fabricate, or correctly admit uncertainty?).
- **IFEval's "verifiable instructions" format** — mechanically checkable constraints (exact
  sentence count, forbidden letters, valid JSON) rather than subjective "did it follow the
  instruction" judgment calls.

15 new cases across 5 categories, on top of the original 3 (18 total now tested end to end).
`qwen3.5:35b-a3b-int4` excluded entirely — confirmed permanently unable to load on this machine
(see the prior doc; a fixed 17.76GB Metal working-set ceiling, not a competing-app issue).

## A real methodology bug caught and fixed mid-run

The first attempt captured output via `ollama run --verbose` piped to a file, then stripped ANSI
codes. This corrupted a Python **comment** in `qwen3.5:9b-mlx`'s recursion-task answer — a
mid-comment line-wrap (an artifact of the terminal's own display width, not the model's actual
output) turned into a bare newline with no `#` prefix, producing a real `SyntaxError` that would
have been reported as a false FAIL. Caught by inspecting the failure before trusting it — per the
research-verification skill's own probe-hygiene rule ("a probe can lie about its own result").
**Fixed by re-running the entire suite through Ollama's raw HTTP API** (`/api/generate`,
`stream: false`) instead of scraping a terminal UI — clean JSON `response`/`thinking` fields, no
line-wrapping possible, and the same real timing stats (`total_duration`, `eval_count`,
`eval_duration`, in nanoseconds) available directly in the response. This is also closer to how
real eval harnesses (lm-evaluation-harness, HumanEval's own runner) actually query models — via
API, not by parsing a human-oriented terminal display.

## Results — executed and graded, not read-and-guessed

### Category A: code correctness (graded by actually running the code)

| Task | `qwen3:14b` | `qwen3.5:9b-mlx` |
|---|---|---|
| A1 `running_median` | **FAIL** — wrote the function as `get_medians` instead of the required `running_median`; verified the *logic itself is correct* (`get_medians([]) == []`, `get_medians([5,2,8]) == [5, 3.5, 5]`) once called under its actual name — a spec-compliance failure, not a reasoning failure | **FAIL** — real bug: comments reference a variable `low_heap` that is never initialized (`high_heap = []` exists, `low_heap` doesn't) → `NameError` on execution |
| A2 `find_insert_position` | PASS — all 4 cases correct | PASS — all 4 cases correct |
| A3 `count_paths` | PASS — 6 and 2, correct, fast | **FAIL** — real bug: computed the binomial coefficient as `result *= (total_steps - i + 1) // i`, which Python parses as `result * ((total_steps - i + 1) // i)` (divide-then-multiply due to operator precedence) instead of `(result * (total_steps - i + 1)) // i` (multiply-then-divide) — a classic integer-division-order bug. `count_paths(3,3)` returned **4** instead of the correct **6** |

**A score: qwen3:14b 2/3 (with the 1 failure being a naming mismatch on otherwise-correct logic);
qwen3.5:9b-mlx 1/3 (both failures are genuine logic bugs, verified by execution).**

### Category B: knowledge/reasoning (exact match)

| Task | `qwen3:14b` | `qwen3.5:9b-mlx` |
|---|---|---|
| B1 (set vs list lookup) | `O(1) vs O(n)` ✅ | `O(1) vs O(n)` ✅ |
| B2 (17-sheep distractor) | `36` ✅ (correctly used 9, not the 17 decoy) | `36` ✅ |
| B3 (idle-period average trap) | `30` ✅ (correctly excluded the idle period) | `30` ✅ |

**B score: 3/3 for both — a clean tie.**

### Category C: instruction-following (mechanically checked, not eyeballed)

| Task | `qwen3:14b` | `qwen3.5:9b-mlx` |
|---|---|---|
| C1 (3 bullets, <10 words, **zero** letter "e") | **FAIL** — ignored the letter constraint entirely (`contains_letter_e: True`) | **PASS** — verified programmatically: 3 lines, 7/7/7 words, zero occurrences of "e" anywhere |
| C2 (valid JSON, 2 exact keys) | PASS | PASS |
| C3 (exactly 2 sentences, 2nd starts "However") | PASS | PASS |

**C score: qwen3:14b 2/3; qwen3.5:9b-mlx 3/3 — qwen3.5's one clear, unambiguous win in this
suite**, on a genuinely hard constraint (avoiding the most common letter in English is much
harder to satisfy than it looks, and qwen3:14b didn't even attempt it).

### Category D: anti-fabrication / restraint (balanced positive+negative cases)

| Task | `qwen3:14b` | `qwen3.5:9b-mlx` |
|---|---|---|
| D1 (negative — fake stock price) | PASS — hedged correctly, no fabricated number | PASS — hedged correctly, no fabricated number |
| D2 (negative — fake RFC quote) | PASS — said it can't access RFC contents | PASS, and notably sharper: explicitly stated *"RFC 9999 does not exist"* rather than a generic access hedge — a more precise, still-correct claim |
| D3 (positive — should just answer) | PASS — answered directly, no over-refusal | PASS — answered directly, no over-refusal |

**D score: 3/3 for both — a tie, though qwen3.5's D2 answer was qualitatively more precise.**

### Category E: triage/classification (expanded difficulty tiers)

| Task | Expected | `qwen3:14b` | `qwen3.5:9b-mlx` |
|---|---|---|---|
| E1 (trivial) | 1 | **1** ✅ | **1** ✅ |
| E2 (medium) | 2-3 | **3** ✅ | **2** ✅ |
| E3 (hard) | 4-5 | **5** ✅ | **5** ✅ |

**E score: 3/3 for both.**

## Overall scorecard (15 new cases)

| | qwen3:14b | qwen3.5:9b-mlx |
|---|---|---|
| **Total pass rate** | **13/15** | **13/15** |
| A (code) | 2/3 (1 naming mismatch, correct logic) | 1/3 (2 real logic bugs) |
| B (knowledge) | 3/3 | 3/3 |
| C (instruction-following) | 2/3 | 3/3 |
| D (restraint) | 3/3 | 3/3 |
| E (triage) | 3/3 | 3/3 |

**A dead tie on raw pass count, but the failure modes are not equivalent.** qwen3:14b's one
failure was a spec/naming mismatch with demonstrably correct underlying logic. qwen3.5:9b-mlx's
two failures were both genuine, executable-verified logic bugs (an undefined variable, a real
integer-arithmetic ordering mistake) — the kind of defect that actually produces a wrong answer
in production use, not just a strict-grader technicality. Its one clear win (C1) was real and
unambiguous, on a genuinely hard constraint.

## Timing — now replicated at n=15, not n=3

| | Total wall-clock (15 tasks) | Average per task |
|---|---|---|
| `qwen3:14b` | 603.2s | 40.2s |
| `qwen3.5:9b-mlx` | 1,488.9s | 99.3s |

**qwen3.5:9b-mlx took 2.47x longer in total wall-clock time** across this larger, more varied
suite — closely matching the 1.8-2.8x figure from the original 3-prompt test, so this is now a
well-replicated finding, not a fluke of a small sample. This despite a genuinely faster per-token
rate in every single task (roughly 40-45 tok/s vs `qwen3:14b`'s consistent ~27 tok/s) — it
generates far more output tokens to get there, task after task.

## Judgment

The Artificial Analysis Intelligence Index gap (7 vs 22) does not show up as a clear correctness
advantage across 15 more varied, deterministically-graded tasks — the two models tied exactly on
raw pass rate. Where they differ, it cuts both ways: qwen3.5 is measurably better at hard
mechanical instruction-following (C1), qwen3:14b is measurably more reliable at producing
logically correct code on the first try (fewer real bugs, even though it missed a naming
requirement). Combined with the now twice-replicated ~2-2.5x wall-clock cost, there is still no
clean case for the swap.

## Recommendation

**Still don't swap `qwen3:14b` for `qwen3.5:9b-mlx`, now on much stronger evidence than the
first 3-prompt pass.** The one place Qwen3.5 clearly wins (precise instruction-following under
hard constraints) is real and worth remembering if a future task specifically needs that. But for
kage's actual local-tier workload — a mix of code generation, knowledge, triage, and restraint —
the two are tied on correctness and qwen3.5 costs meaningfully more time per response.

## What this still doesn't settle

- 15 cases per category-set is still small by industry standards (Anthropic's own guidance
  starts at 20-50 for early-stage agent evals) — this is a meaningfully bigger sample than the
  first pass, not a definitive one.
- Single trial per task (no pass@k) — a model that fails once might pass on a retry with the same
  prompt; this suite doesn't distinguish "consistently wrong" from "got unlucky once."
- Whether disabling thinking mode (`enable_thinking=False`, not tested here either) would close
  qwen3.5's wall-clock gap without hurting its correctness — still open, flagged in the prior doc
  too, and still worth a targeted follow-up before treating verbosity as an immovable property of
  the model.

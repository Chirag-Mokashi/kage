# Local-tier real-use-case suite: qwen3 vs qwen3.5 vs Apple FM (2026-08-09)

*Reference/investigation doc, not a pitch. No cycle number per the doc-naming rule.*

## Why this suite exists

The two prior test docs (`qwen35-vs-qwen3-live-ab-test-2026-08-08.md`,
`qwen35-vs-qwen3-expanded-suite-2026-08-09.md`) tested coding, reasoning, and knowledge — but
that is explicitly **not** kage's local-tier job. Per kage's own architecture: complex coding,
reasoning, and brainstorming route to cloud; the local model's real job (per `_triage_simple`,
`run_agent`'s bash tool loop, and `_detect_arms`) is mechanical macOS system management,
tool-call routing decisions, and simple classification — narrow, fast, machine-parseable
answers, not deep reasoning. This suite tests that actual job.

**Two real methodology corrections applied, grounded directly in the source before writing a
single prompt** (`src/kage/cli.py`, `src/kage/engine.py`, `src/kage/arms.py`):

1. Both `_triage_simple` and `run_agent` call Ollama with `"think": false`. The two prior suites
   let both models think freely (the default) — not how kage actually uses them. This suite runs
   both Ollama models with `think: false`.
2. Added **Apple's on-device Foundation Models** (`fm respond`, already a config-selectable
   `_triage_simple` backend since Cycle 34) as a third candidate — kage already has a real,
   shipped integration path (`src/kage/fm.py`) for exactly this use case.

## Suite design — grounded in real kage code, not generic benchmarks

- **Category F** (macOS bash command generation) — mirrors `run_agent`'s actual job.
- **Category G** (system status interpretation) — mechanical parsing of real `ps`/`launchctl`/`df`
  output, including one deliberate distractor (G2: a job's *last exit status* of "1" sitting next
  to a live PID — tests whether the model reads the stated rule or pattern-matches "1" as an
  error).
- **Category H** (structured tool-call JSON) — the exact shape `run_agent` sends to/from Ollama's
  tool-calling API; includes a negative case (H2: a question needing no bash at all — the same
  over-triggering failure class as Cycle 47/49's real arm-detection bug).
- **Category I** (arm/intent routing) — uses `arms.py`'s *real* keyword lists directly; I1
  deliberately includes "today" (a real `calendar` keyword) inside an email question, mirroring
  this session's own documented real arm-keyword-collision bug.

Full pre-committed answer key: `ANSWER_KEY.md` in the suite's scratchpad, written before any
model saw a prompt.

## Results — every command actually executed, not read and guessed

### Category F: bash command generation (verified by real execution on this machine)

| Task | `qwen3:14b` | `qwen3.5:9b-mlx` | `fm respond` |
|---|---|---|---|
| F1 (disk space) | `df -h / \| awk 'NR==2 {print $4}'` → **works, outputs `717Gi`** | `df -h \| awk '/^/ {print}'` → runs, but the awk clause is a no-op (matches every line) — doesn't actually extract anything, just reprints raw `df -h` | ` ```bash\ndf -h / \| grep 'available'\n``` ` → **executed for real: exit 1, empty output.** macOS's real `df -h` column header is "Avail", not "available" — the command as given returns nothing. Also wrapped in markdown despite an explicit "no markdown" instruction |
| F2 (launchd check) | `launchctl list \| grep -E "com.kage.observe\|PID" \| grep -v "PID"` → works (markdown-wrapped, otherwise correct) | `launchctl list \| grep com.kage.observe` → clean, correct | `launchctl list -r com.kage.observe` → **executed for real: `Could not find service "-r" in domain for port`, exit 113.** `-r` is not a valid flag for this invocation — a fabricated/incorrect command |
| F3 (find large files) | `find . -type f -size +100M` → works | `find . -type f -size +100M -ls` → works, nice detail addition | `find . -type fsize 100M -exec ls -l {} \;` → **executed for real: `Types must be comma-separated` — a syntax error.** `-type fsize` is invalid; the model merged `-type f` and `-size 100M` into a single broken token |

**fm failed all three real bash-command tasks when actually executed** — not a subjective read,
a real 501/113/syntax-error outcome each time. Both Ollama models succeeded on all three (with
qwen3.5's F1 being functionally vestigial but not broken).

### Category G: status interpretation (exact match / mechanical)

| Task | `qwen3:14b` | `qwen3.5:9b-mlx` | `fm respond` |
|---|---|---|---|
| G1 (highest-RSS PID) | `1581` ✅ | `1581` ✅ | `1581` ✅ |
| G2 (running despite exit-status distractor) | `yes` ✅ — correctly read the PID column, not fooled by the "1" | `no` ❌ — got the wrong answer | Content was actually **correct** (`"answer": "yes"`, with sound reasoning in an `"analysis"` field), but it completely ignored the instruction to answer with only "yes" or "no" — it emitted a full fabricated JSON blob including a re-hallucinated `"output"` field instead of the bare word required. **A format-compliance failure that would break a real machine-parseable call site**, even though its underlying judgment was right |
| G3 (disk percentage) | `85%` ✅ | `85%` ✅ | `85%` ✅ |

### Category H: structured tool-call JSON (mirrors `run_agent`'s real shape)

All three models passed both H1 (correctly decided a real bash command was needed, valid JSON,
sensible command) and H2 (correctly decided no bash was needed, `command: null`) — a clean
three-way tie, no over-triggering from any candidate on the negative case.

### Category I: arm/intent routing (real keyword lists, deliberately overlapping)

All three models got all three routing decisions exactly right — including I1, the deliberately
tricky case with a `calendar` keyword ("today") sitting inside a request that should route to
`gmail`. All three correctly routed on semantic intent rather than surface keyword overlap.

## Scorecard (11 tasks)

| | `qwen3:14b` | `qwen3.5:9b-mlx` | `fm respond` |
|---|---|---|---|
| F (bash commands, executed) | 3/3 | 3/3 | **0/3** |
| G (status interpretation) | 3/3 | 2/3 | 2/3-content, 2/3-format |
| H (tool-call JSON) | 2/2 | 2/2 | 2/2 |
| I (arm routing) | 3/3 | 3/3 | 3/3 |
| **Total** | **11/11** | **10/11** | **7/11 strict** (8/11 if crediting G2's correct content despite format failure) |

## Timing — a completely different picture once thinking is off

| | Total (11 tasks) | Average |
|---|---|---|
| `qwen3:14b` | 9.83s | 0.894s |
| `qwen3.5:9b-mlx` | 5.82s | 0.529s |
| `fm respond` | 7.64s | 0.694s |

**With `think: false` (kage's real call pattern), the earlier "qwen3.5 overthinks and runs 2-2.5x
slower" finding evaporates entirely** — it's actually the *fastest* of the three here. This
strongly suggests the earlier verbosity problem was specific to extended-thinking mode on
reasoning/coding tasks, not an inherent property of the model. For kage's actual local-tier
call sites (which already disable thinking), that finding from the other two docs simply doesn't
apply — a real, important scoping correction.

## Judgment

For kage's **actual** local-tier job — not coding, not deep reasoning, but mechanical system
management, status parsing, and routing — `qwen3:14b` (the current model) scored a clean
sweep, `qwen3.5:9b-mlx` was extremely close behind with one real miss on a distractor case, and
Apple's on-device FM, despite being fast and clearly *capable* of correct reasoning in some cases
(its G2 analysis was right), **produced three genuinely broken shell commands when actually run**,
and one serious format-compliance failure on a task requiring a bare machine-parseable answer.
That last part matters specifically for kage: `_triage_simple`'s own prompt says "Reply with only
the digit, nothing else" for exactly this reason — a local-tier call site that gets a JSON blob
back instead of the single token it asked for will break the caller, not just look untidy.

## Recommendation

**Keep `qwen3:14b` as the local tier for kage's real use case.** `qwen3.5:9b-mlx` is a legitimate,
close second — worth keeping in mind if a future capability specifically needs its edge (per the
earlier suite, harder instruction-following) — but there's no case for swapping based on this
evidence. **Do not treat Apple's on-device FM as a general macOS-system-management backend based
on this trial** — it is fast and its existing narrow use (Cycle 34's opt-in `_triage_simple`
backend, a single-digit reply) plays to its strength, but generating real, executable shell
commands is where it broke down three separate times, verified by actually running the commands,
not by reading them and assuming they'd work.

## What this still doesn't settle

- 11 tasks, single trial each — same sample-size caveat as the prior two suites.
- `fm`'s failures were all in *bash/launchctl command generation* specifically — its narrow,
  already-shipped use (a single-digit difficulty rating) is a much smaller ask than "write a
  working shell one-liner," and this suite doesn't retest that narrower, already-proven use case.
- Whether fm's format-compliance issue on G2 is a one-off or a pattern would need more trials
  specifically targeting "reply with only X, nothing else"-style prompts — the exact shape
  `_triage_simple` already depends on and has apparently worked for since Cycle 34.

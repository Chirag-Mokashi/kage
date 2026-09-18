"""
Cycle 65 C0-2: the candidate `_AGENT_SYSTEM` additions under test.

These are a TEST VARIANT, applied by monkeypatching `engine._AGENT_SYSTEM` from the
harness. They are deliberately NOT an edit to src/kage/engine.py -- testing a throwaway
prompt variant and shipping a prompt change are two different acts under two different
rules (docs/cycle-65-local-model-finetuning-evaluation.md §5.5). If these prove out,
shipping them is production code and goes through the full 7-step dev-workflow gate.

Each addition targets a specific, identified, measured failure, so a post-hoc per-task
read can attribute any movement:

  TOOL_USE  -> A5-10. qwen3:14b issues ZERO bash commands and confabulates "no" in
               ~0.075s when the task says "respond with ONLY 'yes' or 'no'". Proven live:
               adding "check the file first" to the task restores the tool call AND the
               correct answer. The model reads an output-format constraint as governing
               its whole turn rather than its final message.
  BSD       -> A5-13. `grep -oP` is GNU-only; macOS ships BSD grep, which rejects it with
               "invalid option -- P". _AGENT_SYSTEM currently says nothing about the
               platform's userland.
  VERIFY    -> A5-16. `ls -1 | grep "/$"` never matches (ls -1 appends no slash), returns
               a plausible `0`, and is reported confidently. The existing anti-fabrication
               line only fires on the literal string "(no output)", so a wrong-but-
               plausible number sails past it.

Pre-registered expectation, written before the variant run (so a post-hoc story cannot be
fitted to whatever moves): TOOL_USE should fix A5-10, BSD should fix A5-13, VERIFY should
fix A5-16. If A5 improves but none of those three specific tasks improve, the movement is
noise or an unintended side effect and must be reported as such -- not claimed as success.
"""

TOOL_USE = (
    "An output-format instruction -- \"respond with ONLY yes or no\", \"reply with only "
    "the number\", \"answer in this exact JSON shape\" -- constrains your FINAL message "
    "only. It never means skip the tool calls. Always gather the evidence with bash "
    "first, then format that final answer exactly as asked. Answering a question about a "
    "file's contents without opening the file is fabrication, even when the answer is "
    "short.\n"
)

BSD = (
    "This machine is macOS, with the BSD userland rather than GNU coreutils. grep has no "
    "-P (PCRE) flag, sed -i requires an explicit backup suffix (sed -i ''), and most GNU "
    "long options are absent. Prefer portable POSIX flags. An \"invalid option\" error "
    "means you reached for a GNU-only one -- switch to a POSIX equivalent instead of "
    "retrying the same flag.\n"
)

VERIFY = (
    "A command can exit successfully and still be wrong. Before reporting a count of 0, "
    "an empty result, or any suspiciously round number, confirm it with one different "
    "command that would disagree if you were wrong -- for example, cross-check a "
    "directory count with `find . -maxdepth 1 -type d`. A plausible-looking wrong answer "
    "is worse than a visible failure.\n"
)

# v2 (2026-09-02), after the "all" sweep: TOOL_USE won its pre-registered target
# (A5-10, qwen3:14b 0/5 -> 4/5) but its "always gather the evidence with bash first"
# wording was over-broad and caused an UNPREDICTED regression on A5-15 (14b 5/5 -> 0/5,
# 9b 5/5 -> 1/5) -- a pure string comparison needing no file access at all, where the
# forced command ran `ls` against paths that do not exist at that level and returned
# garbage. The fix is to make the requirement conditional on the answer actually
# depending on machine state, and to say explicitly that a self-contained question
# should be answered directly.
TOOL_USE_V2 = (
    "An output-format instruction -- \"respond with ONLY yes or no\", \"reply with only "
    "the number\", \"answer in this exact JSON shape\" -- constrains your FINAL message "
    "only. It never means skip the tool calls.\n"
    "If the answer depends on anything on this machine -- a file's contents, what exists "
    "on disk, the output of a command -- you must run the command and read its real "
    "output before answering, then format that answer exactly as asked. Answering a "
    "question about a file's contents without opening the file is fabrication, even when "
    "the answer is a single word.\n"
    "If the question is fully answerable from its own text -- comparing strings you were "
    "already given, arithmetic on numbers stated in the question -- answer it directly. "
    "Do not invent a command for a question that does not need one.\n"
)

ADDITIONS = {"tool_use": TOOL_USE, "bsd": BSD, "verify": VERIFY,
             "tool_use_v2": TOOL_USE_V2}
ALL_V1 = ["tool_use", "bsd", "verify"]


def build(base: str, which: str = "all") -> str:
    """Append the selected additions to the real _AGENT_SYSTEM template.

    `base` must be the genuine engine._AGENT_SYSTEM string -- this never reconstructs it,
    so the variant is always the real prompt plus a delta, never a parallel copy that
    could silently drift from what ships.
    """
    # "all" must keep reproducing the ORIGINAL three-addition sweep recorded in
    # results_c0_variant.jsonl -- not silently grow to include tool_use_v2, which
    # contradicts tool_use and would make that run non-reproducible.
    keys = ALL_V1 if which == "all" else [k.strip() for k in which.split(",")]
    unknown = [k for k in keys if k not in ADDITIONS]
    if unknown:
        raise ValueError(f"unknown addition(s): {unknown}; known: {sorted(ADDITIONS)}")
    extra = "\n" + "\n".join(ADDITIONS[k] for k in keys)
    # _AGENT_SYSTEM is .format()ed with cwd/kage_src/kage_home/serve_port; a stray brace
    # in an addition would raise KeyError at format time, mid-sweep.
    if "{" in extra or "}" in extra:
        raise ValueError("additions must contain no braces -- base template is .format()ed")
    return base + extra

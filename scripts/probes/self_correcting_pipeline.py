#!/usr/bin/env python3
"""Triage->generate->execute across every pending TEST_TARGETS.md item, with
mistake-driven prompt improvement -- on failure, the specific error is fed back
into a retry prompt (max 2 attempts/item, second attempt falls back to a
different provider if the first failed to even generate). Every failure is
logged to CLOUD_GENERATION_MISTAKES.md. Zero Claude tokens: generation goes to
non-Claude providers only (see PROVIDER_POOL below for the current live pool),
execution is plain subprocess -- no cockpit, no Agent mode, no LLM involved in
execution at all.

Marking a target complete requires BOTH exit_code == 0 AND no CLI usage-error
text in the output (catches the "exited 0 but the invocation itself was
wrong" class the first Antigravity batch run missed entirely).

Usage:
    uv run python scripts/probes/self_correcting_pipeline.py
    uv run python scripts/probes/self_correcting_pipeline.py --max-items 10
"""
import argparse
import ast
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

REPO = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO / "src"))
from kage import cloud as _cloud  # noqa: E402 -- needs REPO on sys.path first

# Incident: probe_target_53.py ran on 2026-08-18 (confirmed via its own file
# mtime) and called shutil.rmtree(os.path.expanduser("~/.kage")) directly --
# bypassing kage's own KAGE_HOME env var entirely -- deleting the REAL user's
# ~/.kage (all real memory notes, config, providers). Went undetected for 3
# days; discovered and fixed 2026-08-21. Recovered from a stale June 2026
# backup; real notes/config changes made between those dates are permanently
# lost. Every generated script now executes with HOME redirected to an
# isolated sandbox, so ANY `~` expansion (kage's own KAGE_HOME resolution, or
# a script's raw os.path.expanduser("~/.kage")) lands in the sandbox, never
# the real home.
SANDBOX_HOME = REPO / "scripts" / "probes" / "_sandbox_home"


def _ensure_sandbox_home() -> None:
    kage_dir = SANDBOX_HOME / ".kage"
    if kage_dir.exists():
        return
    kage_dir.mkdir(parents=True)
    real_config = pathlib.Path.home() / ".kage" / "config.json"
    if real_config.exists():
        shutil.copy(real_config, kage_dir / "config.json")
    env = dict(os.environ, HOME=str(SANDBOX_HOME))
    subprocess.run(["kage", "init"], input="y\n", capture_output=True, text=True, env=env, timeout=30)


def sandboxed_env() -> dict:
    _ensure_sandbox_home()
    return dict(os.environ, HOME=str(SANDBOX_HOME))

GEN_HELPER_PATH = REPO / "scripts" / "probes" / "_gen_helper.py"

_GEN_HELPER_SOURCE = '''#!/usr/bin/env python3
"""Isolated single-call cloud dispatch subprocess -- exists so
self_correcting_pipeline.py can enforce a HARD timeout via subprocess.run's
guaranteed SIGKILL, after an in-process call hung 58+ minutes past its stated
120s timeout with zero visible network connection (2026-08-15, consistent with
a DNS-layer hang that a socket-level timeout doesn't reliably bound)."""
import sys, json, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent.parent / "src"))
from kage import cli as _cli

req = json.loads(sys.stdin.read())
try:
    text = _cloud._call_cloud(
        req["provider"], req["system"], req["user_msg"], req["cfg"],
        response_format=req.get("response_format"),
    )
    print(json.dumps({"ok": True, "text": text}))
except Exception as e:
    print(json.dumps({"ok": False, "error": str(e)}))
'''

TARGETS_PATH = REPO / "scripts" / "probes" / "TEST_TARGETS.md"
MISTAKES_PATH = REPO / "scripts" / "probes" / "CLOUD_GENERATION_MISTAKES.md"
RESULTS_DIR = REPO / "scripts" / "probes" / "_results"

_GEN_SYSTEM = (
    "You are a precise Python test-script author. Output ONLY raw Python source code -- "
    "no markdown fences, no prose, no explanation before or after."
)

MAX_ATTEMPTS = 2
# 2026-08-15: expanded beyond openrouter-only after hitting its 50/day ACCOUNT-WIDE
# cap (shared across every openrouter-* model, confirmed via their own 429 body).
# Verified live, individually, via direct API calls (see docs/backlog.md):
# mistral/fireworks have their own separate quota pools entirely. gemini-3-5-flash's
# configured model string doesn't exist in the real catalog -- left out.
# STALE COMMENT WARNING (this paragraph described an earlier, larger pool):
# the pool has since been cut down twice (2026-08-22, 2026-08-23, see the two
# removal notes directly below) -- it is now 4 providers across 3 quota pools
# (openrouter-free/openrouter-reason share OpenRouter's account-wide 50/day cap;
# mistral and fireworks each have their own), not 8 across 5.
# ponytail: fireworks (deepseek-v4-pro) is a reasoning-style model that ignores
# the "output only code" instruction and burns its 1024-token cap on planning
# prose before ever writing code -- confirmed via direct repro 2026-08-15
# (0 code fences in a 4241-char response). Left in the pool for completeness
# but --providers should exclude it until cloud.py's max_tokens cap is
# configurable (see docs/backlog.md). Upgrade path: raise max_tokens, or send
# a reasoning-suppression param if fireworks' API exposes one.
# gemini-3-1-pro / gemini-2-5-pro removed 2026-08-22: those named provider
# configs were lost in the ~/.kage deletion incident (see D9 in
# docs/cycle-62-test-harness-integrity.md) and never restored -- selecting
# either raises CloudError("Unknown provider").
# openrouter-fast / gemini removed 2026-08-23: confirmed live 404 on every
# call during the D7/D8 re-verification run (see docs/backlog.md 2026-08-22/23).
# openrouter-fast's free-tier model appears discontinued; bare "gemini" falls
# back to cloud.py's own stale DEFAULT_PROVIDERS entry (gemini-2.0-flash),
# itself now 404 -- a real, separate, out-of-scope cloud.py bug.
PROVIDER_POOL = [
    "mistral", "openrouter-reason", "openrouter-free", "fireworks",
]
# Reordered 2026-08-24 after the 40-item D7/D8 follow-up run measured a real
# per-provider schema-failure rate ("did not honor the structured-output
# schema" -- generate() got a non-JSON reply): mistral 0/21 (0%),
# openrouter-reason 7/29 (24%), openrouter-free 12/21 (57%), fireworks 8/8
# (100%, consistent with the reasoning-prose ceiling noted above). Most
# reliable first so a 2-attempt budget is spent on real judgment, not burned
# retrying providers already known to fail structurally.
INTER_CALL_DELAY_S = 3


# every top-level subcommand -- previously only `ask --help` was captured, so
# the model guessed argument shapes for everything else (real bug: item #44
# generated `kage use personal kage` -- two positional args -- when the real
# signature is one slash-separated `[CONTEXT]` arg, confirmed via --help).
_TOP_LEVEL_COMMANDS = [
    "init", "use", "where", "remember", "import", "reindex", "list", "recall",
    "ask", "forget", "status", "doctor", "migrate", "chat", "code", "learn",
    "mcp", "arm", "scout", "librarian", "monitor", "sensitive", "calendar",
    "allow", "privacy", "identity", "websearch",
]


def _parse_subcommands(help_text: str) -> list[str]:
    # command-name lines have exactly one leading space before the name;
    # wrapped-description continuation lines have several -- distinguishes them
    m = re.search(r"Commands.*?\n(.*?)\n╰", help_text, re.S)
    if not m:
        return []
    return [mm.group(1) for line in m.group(1).splitlines() if (mm := re.match(r"│ (\S+)\s", line))]


def real_cli_help() -> str:
    top_help = subprocess.run(["kage", "--help"], capture_output=True, text=True, cwd=REPO).stdout
    parts = [f"=== kage --help (real subcommand list) ===\n{top_help}"]
    for cmd in _TOP_LEVEL_COMMANDS:
        out = subprocess.run(["kage", cmd, "--help"], capture_output=True, text=True, cwd=REPO, timeout=10).stdout
        parts.append(f"=== kage {cmd} --help ===\n{out}")
        for sub in _parse_subcommands(out):
            sub_out = subprocess.run(["kage", cmd, sub, "--help"], capture_output=True, text=True, cwd=REPO, timeout=10).stdout
            parts.append(f"=== kage {cmd} {sub} --help ===\n{sub_out}")
    return "\n".join(parts)


_CLI_HELP = real_cli_help()

_BASE_RULES = f"""Real, authoritative kage CLI reference -- use ONLY flags/commands that
literally appear here. Never invent a flag. Invoke the CLI as the literal `kage`
command on PATH (e.g. `["kage", "ask", ...]` in subprocess.run) -- never
`python -m kage` or any other indirection.

{_CLI_HELP}

Rules learned from real past mistakes generating kage test scripts (Cycle 62 D6:
consolidated from 12 rules added reactively one-at-a-time over the campaign into
one block, grouped by topic -- all of these are class 2 (CLI/API incorrectness);
class 1 (weak assertion) is now handled structurally by the response schema
above, not by a prompt rule, and class 3 (impossible target premise) belongs in
TEST_TARGETS.md, not here):

CONFIRMATION PROMPTS -- three distinct, non-overlapping call sites each prompt on
their own; there is no single shared confirmation step:
- `kage remember` (or anything else that might prompt) run as an inner
  subprocess needs `input="y\\n"` on that specific subprocess.run call.
- `kage ask --cloud` (and `--auto` when it routes to cloud) prompts itself --
  "Proceed with partial context? [Y/n]:" -- whenever any matched note is
  withheld from cloud context. This is the OUTER call. Pass `input="y\\n"` to
  every subprocess.run call that invokes `kage ask` with `--cloud`/`--auto`.
- `kage use <identity>/<project>` prompts -- "'<identity>' is not in the
  identity registry... Continue anyway? [y/N]:" -- whenever the identity isn't
  already registered (any made-up test identity name triggers this). Pass
  `input="y\\n"` to this call too.
- EVERY subprocess.run call to `kage` needs its OWN `input="y\\n"`. If you write
  a helper wrapper, default its `input` parameter to `"y\\n"`, not `None`.

SUBPROCESS SAFETY:
- Always pass an explicit `timeout=` to every subprocess.run call that invokes
  `kage` (60s is reasonable for a single LLM-backed call).
- Do NOT define your own wrapper function around subprocess.run (e.g. `def
  run(cmd): return subprocess.run(cmd, ...)`) unless it forwards **kwargs
  through to the real subprocess.run -- a fixed-signature wrapper breaks the
  moment a call site needs to pass `input=` or `timeout=`. Simplest: call
  subprocess.run directly every time, no wrapper at all.
- Whenever you pass `input="y\n"` (a str) to subprocess.run, you MUST also
  pass `text=True` (or `encoding=...`) on that same call. Without it,
  subprocess.run expects `input` as bytes and crashes with a TypeError deep
  inside `communicate()` the moment it tries to write your string -- this has
  happened 3 times across real generated scripts. If the same call also needs
  `capture_output=True`, both flags go on one subprocess.run call together.

VERDICT SEMANTICS:
- Report what you observe; do not assert a predicted correct/incorrect verdict
  for behavior that isn't independently documented elsewhere (e.g. don't assume
  a Sources block "should" appear without first confirming the query actually
  matches a real note in the user's memory).
- If the task is testing INVALID input / a boundary / an error case (e.g. an
  invalid enum value, a negative number where only non-negative is valid), a
  non-zero exit from kage with a clear rejection message is the CORRECT and
  EXPECTED outcome -- your script should verdict PASS (exit 0) when kage
  correctly rejects bad input, not FAIL. Only verdict FAIL when kage does
  something genuinely wrong (crashes, silently accepts invalid input, wrong
  error message). Read the task description carefully to tell which case
  you're in before writing the pass/fail logic.

SQLITE SCHEMA FACTS (only relevant if the task needs direct DB access):
- The real index path is `~/.kage/indexes/kage.db` (NOT `~/.kage/memory/kage.db`
  -- that directory holds the markdown source files, not the index). Real
  table names include `memories`, `memory_fts`, `chunks`, `memory_projects`,
  `memory_identities`, `sessions`, `session_turns`, `staging_queue`,
  `approval_queue`. The `memories` table has NO `content` column -- note text
  lives in markdown files on disk (`memories.content_path` points to the
  file); its real columns are: id, content_path, project, created_at,
  needs_embed, local_only, state, source, recalled_count, last_recalled,
  librarian_flag, superseded_by, tags. `content_path` is RELATIVE to
  `~/.kage/` (e.g. `memory/20260818T164632-7b0238.md`), NOT absolute and NOT
  `~`-prefixed -- `os.path.expanduser(content_path)` does nothing useful on
  it; join it with `os.path.expanduser("~/.kage")` instead.

DISPATCH/GATING FACTS:
- `--provider`, `--always-ask`, and `--no-sources` only take effect when `--cloud`
  is ALSO passed on the same call -- kage's cloud dispatch path only activates on
  the explicit `--cloud` flag. A call without --cloud always answers locally
  regardless of what else is passed.

SANDBOX SAFETY:
- Your script already runs with `~` redirected to an isolated sandbox home by
  the harness -- you do NOT need to create your own tempdir/isolation logic,
  and `~/.kage` inside your script is always safe to read, write, `kage init`
  fresh, or otherwise touch freely. NEVER call `shutil.rmtree` or delete
  anything outside a path you yourself created in this run.

OUTPUT SIZE:
- Your own response is capped at 1024 output tokens by the provider dispatch --
  keep the code SHORT: no docstrings, no comments, no blank-line padding, no
  more than one helper function. A verbose script gets cut off mid-generation
  (unterminated string / unmatched bracket) and fails immediately. Aim for well
  under 60 lines.
"""


def parse_targets() -> list[dict]:
    content = TARGETS_PATH.read_text()
    lines = content.splitlines()
    targets = []
    pattern = re.compile(r"^\s*-\s*\[\s*([xX]?)\s*\]\s*(\d+)\.\s*(.*)")
    for idx, line in enumerate(lines):
        m = pattern.match(line)
        if m:
            targets.append({
                "line_idx": idx,
                "completed": m.group(1).strip().lower() == "x",
                "number": int(m.group(2)),
                "description": m.group(3).strip(),
            })
    return targets


def mark_complete(line_idx: int) -> None:
    content = TARGETS_PATH.read_text()
    lines = content.splitlines()
    lines[line_idx] = re.sub(r"\[\s*\]", "[x]", lines[line_idx])
    TARGETS_PATH.write_text("\n".join(lines) + "\n")


def mark_incomplete(line_idx: int) -> None:
    # D7 (Cycle 62) regression rule: a re-run under the stricter criterion that
    # FAILS an item previously marked [x] must reopen it -- checkbox state
    # reflects the current criterion, not history. A stale pass is worse than
    # an honest reopen.
    content = TARGETS_PATH.read_text()
    lines = content.splitlines()
    lines[line_idx] = re.sub(r"\[[xX]\]", "[ ]", lines[line_idx])
    TARGETS_PATH.write_text("\n".join(lines) + "\n")


def log_mistake(number: int, desc: str, attempt: int, provider: str, reason: str) -> None:
    entry = f"\n- **#{number}** (attempt {attempt}, {provider}, {time.strftime('%Y-%m-%d %H:%M')}): {desc[:80]} -- {reason}\n"
    with MISTAKES_PATH.open("a") as f:
        f.write(entry)


def strip_fences(text: str) -> str:
    gen = text.strip()
    if gen.startswith("```"):
        gen = gen.split("\n", 1)[1] if "\n" in gen else gen
        if gen.rstrip().endswith("```"):
            gen = gen.rstrip()[:-3]
    return gen


def _ensure_gen_helper() -> None:
    if not GEN_HELPER_PATH.exists() or GEN_HELPER_PATH.read_text() != _GEN_HELPER_SOURCE:
        GEN_HELPER_PATH.write_text(_GEN_HELPER_SOURCE)


# D1/D2 (Cycle 62): structured-output generation contract. Two schema shapes --
# OpenAI-compatible providers (openrouter/mistral/fireworks) and Gemini use
# different wire shapes for constrained JSON output, verified live 2026-08-22
# (see docs/cycle-62-test-harness-integrity.md D1). behavior_asserted and
# failure_mode are the incentive fix: the model must state what it checks and
# what makes the script fail BEFORE writing code.
_OPENAI_COMPAT_RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "test_script",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "the complete, self-contained Python test script source"},
                "behavior_asserted": {"type": "string", "description": "the specific observable behavior this script checks, in plain English"},
                "failure_mode": {"type": "string", "description": "the specific condition that would make this script exit non-zero"},
            },
            "required": ["code", "behavior_asserted", "failure_mode"],
            "additionalProperties": False,
        },
    },
}

_GEMINI_RESPONSE_FORMAT = {
    "type": "OBJECT",
    "properties": {
        "code": {"type": "STRING", "description": "the complete, self-contained Python test script source"},
        "behavior_asserted": {"type": "STRING", "description": "the specific observable behavior this script checks, in plain English"},
        "failure_mode": {"type": "STRING", "description": "the specific condition that would make this script exit non-zero"},
    },
    "required": ["code", "behavior_asserted", "failure_mode"],
}


def _response_format_for(provider: str, cfg: dict) -> dict:
    """Which schema shape to send -- reuses cloud.py's own default/user-config merge
    (the same logic CloudClient.complete() applies) so this never drifts from the
    real provider-type resolution."""
    pcfg = {**_cloud.DEFAULT_PROVIDERS.get(provider, {}), **cfg.get("providers", {}).get(provider, {})}
    ptype = pcfg.get("type", "openai-compat")
    if ptype == "gemini":
        return _GEMINI_RESPONSE_FORMAT
    return _OPENAI_COMPAT_RESPONSE_FORMAT


def generate(task: str, provider: str, cfg: dict, feedback: str | None) -> dict | None:
    _ensure_gen_helper()
    fb = (
        f"\n\nA PREVIOUS ATTEMPT AT THIS EXACT TASK FAILED. Here is exactly what went "
        f"wrong -- fix this specific issue, do not repeat it:\n{feedback}\n" if feedback else ""
    )
    user_msg = (
        f"{_BASE_RULES}\n\nTask: {task}\n\nWrite a complete, self-contained Python script "
        f"implementing a test for this, using an appropriate test-design technique. The "
        f"script must print a structured JSON verdict at the end and exit with a non-zero "
        f"code if the verdict is a failure.{fb}"
    )
    req = json.dumps({
        "provider": provider, "system": _GEN_SYSTEM, "user_msg": user_msg, "cfg": cfg,
        "response_format": _response_format_for(provider, cfg),
    })
    try:
        proc = subprocess.run(
            [sys.executable, str(GEN_HELPER_PATH)],
            input=req, capture_output=True, text=True, timeout=90,
        )
    except subprocess.TimeoutExpired:
        print(f"  generation HARD TIMEOUT via {provider} (90s subprocess wrapper, hung call killed)")
        return None
    if not proc.stdout.strip():
        print(f"  generation subprocess produced no output via {provider}: {proc.stderr[:300]}")
        return None
    try:
        result = json.loads(proc.stdout.strip().splitlines()[-1])
    except json.JSONDecodeError:
        print(f"  generation subprocess produced unparseable output via {provider}")
        return None
    if not result.get("ok"):
        print(f"  generation error via {provider}: {result.get('error')}")
        return None
    # The model's own reply must itself be the schema-constrained JSON object.
    # Structured output guarantees SHAPE, not that the provider actually honored
    # it -- some backing models behind a router alias like openrouter/free
    # silently ignore response_format and reply in prose instead (confirmed
    # live 2026-08-22, see docs/backlog.md). Treat that like any other
    # unparseable generation, not a crash.
    try:
        parsed = json.loads(strip_fences(result["text"]))
    except json.JSONDecodeError:
        print(f"  generation via {provider} did not honor the structured-output schema (non-JSON reply)")
        return None
    missing = [k for k in ("code", "behavior_asserted", "failure_mode") if not parsed.get(k)]
    if missing:
        print(f"  generation via {provider} returned JSON missing required field(s): {missing}")
        return None
    return {
        "code": strip_fences(parsed["code"]),
        "behavior_asserted": parsed["behavior_asserted"],
        "failure_mode": parsed["failure_mode"],
    }


def syntax_check(code: str) -> str | None:
    try:
        compile(code, "<generated>", "exec")
        return None
    except SyntaxError as e:
        return f"SyntaxError: {e}"


# D3 (Cycle 62): programmatic junk-rejection -- D1/D2's schema guarantees the
# model STATES an assertion and a failure mode; it does not guarantee either is
# real (proven by openrouter/free echoing the code into the assertion field
# during pitch verification). Four cheap, mechanical heuristics -- not
# comprehension. See the "Ceiling" section of
# docs/cycle-62-test-harness-integrity.md for the false-positive/false-negative
# directions neither this nor any single heuristic closes.
_GENERIC_FAILURE_PHRASES = (
    "the command fails", "an error occurs", "it fails", "something goes wrong",
    "an exception occurs", "the operation fails", "the script fails",
)


_CONTENT_ATTRS = {"stdout", "stderr", "text", "output"}
_CONTENT_CALL_NAMES = {"exists", "isfile", "isdir", "open", "read", "readlines", "read_text"}


def _is_main_guard(test: ast.expr) -> bool:
    """True if this is `__name__ == "__main__"` (in either operand order) --
    universal Python boilerplate, never real pass/fail logic. Found live
    2026-08-23 (independent adversarial review): the naive "any string literal
    anywhere in a condition counts as content" rule is trivially defeated by
    this one guard, which appears in nearly every generated script -- it made
    _touches_content true regardless of whether the script's REAL exit logic
    ever inspected anything. Must be excluded before the string-literal check
    runs, not worked around after."""
    if not isinstance(test, ast.Compare) or len(test.ops) != 1 or not isinstance(test.ops[0], ast.Eq):
        return False
    left, right = test.left, test.comparators[0]
    names = {n for n in (left, right) if isinstance(n, ast.Name)}
    consts = {n.value for n in (left, right) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    return any(n.id == "__name__" for n in names) and "__main__" in consts


def _touches_content(node: ast.expr, scope: ast.AST | None = None) -> bool:
    """True if this condition expression checks stdout/stderr/a file/a literal
    string -- i.e. real content, not just a process's exit status. When
    `scope` is given (the enclosing function/module of `node`, from
    `_scope_of`), bare boolean-flag Names (and not/and/or chains of them, e.g.
    `safe = not leak`; `leak = "write" in out`; `verdict = "PASS" if safe else
    ...`) are followed back to their source assignment, however many hops
    away, so a precomputed flag doesn't hide the real check."""
    candidates = [node]
    if scope is not None:
        candidates.extend(_expand_boolean_names(node, scope, set()))
    for candidate in candidates:
        for n in ast.walk(candidate):
            if isinstance(n, ast.Attribute) and n.attr in _CONTENT_ATTRS:
                return True
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value:
                return True
            if isinstance(n, ast.Call):
                func = n.func
                fname = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
                if fname in _CONTENT_CALL_NAMES:
                    return True
    return False


def _scope_of(tree: ast.Module, target: ast.expr) -> ast.AST:
    """Nearest enclosing FunctionDef/AsyncFunctionDef of `target`, or `tree`
    itself if `target` sits at module level. `ast` gives no parent pointers,
    so this is a manual scope-tracking descent, not `ast.walk`.

    Needed by `_resolve_name`: found live 2026-08-24 (a 4th independent
    adversarial review, on top of 3 earlier rounds that already fixed 3 other
    defects in this same detector): `_resolve_name` matched a same-named
    assignment ANYWHERE in the whole module with no scope boundary at all, so
    an unrelated, even never-called, helper function reusing a flag name like
    `ok` could hijack resolution of the real check in a totally different
    function -- live-reproduced both directions (hides a real junk script as
    legitimate, and flags a real legitimate script as junk)."""
    result: ast.AST = tree

    def visit(node: ast.AST, current_scope: ast.AST) -> bool:
        nonlocal result
        if node is target:
            result = current_scope
            return True
        next_scope = node if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) else current_scope
        for child in ast.iter_child_nodes(node):
            if visit(child, next_scope):
                return True
        return False

    visit(tree, tree)
    return result


def _assignments_in_scope(scope: ast.AST) -> list[ast.Assign]:
    """Every `ast.Assign` textually within `scope`'s own body -- does NOT
    descend into a nested FunctionDef/AsyncFunctionDef/ClassDef, since those
    define their own separate scope and their local assignments are not
    visible to `scope`'s own names."""
    found: list[ast.Assign] = []

    def walk(node: ast.AST) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.Assign):
                found.append(child)
                continue
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and child is not scope:
                continue
            walk(child)

    walk(scope)
    return found


def _resolve_name(scope: ast.AST, name: str) -> ast.expr | None:
    """Find the LAST BY SOURCE POSITION assignment `name = <expr>` within
    `scope` (the enclosing function or module of the usage site -- see
    `_scope_of`) and return `<expr>` -- lets a precomputed boolean flag (`ok =
    r.stdout != ""`; ... `if not ok:`) be traced back to what it actually
    checks, instead of the bare Name in the `if` hiding the real logic from
    _touches_content entirely.

    Scoped to `scope` rather than the whole module (fixed 2026-08-24, see
    `_scope_of`'s docstring for the live repro) so a same-named variable in an
    unrelated function can't hijack resolution.

    Earlier bug, fixed the same day: `ast.walk` is BREADTH-FIRST, not source
    order -- it visits nodes level-by-level, so a textually-LATER but more
    deeply-nested assignment can be visited BEFORE a textually-EARLIER but
    shallower one. Picking "the last match `ast.walk` happens to visit" is
    therefore not the same as "the last assignment," and can silently pick an
    earlier, wrong value. Live-reproduced: `ok = False`; `if r.returncode==0:
    ok = True`; `ok = ok and os.path.exists(...)` (unconditional, textually
    last, the one that actually matters) resolved to the nested `ok = True`
    instead, hiding the real `os.path.exists` check. Fixed: collect every
    candidate assignment, sort by `(lineno, col_offset)`, and take the true
    textual last."""
    candidates = [
        node for node in _assignments_in_scope(scope)
        if len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name) and node.targets[0].id == name
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda n: (n.lineno, n.col_offset))
    return candidates[-1].value


def _expand_boolean_names(expr: ast.expr, scope: ast.AST, seen: set[str]) -> list[ast.expr]:
    """Follow a chain of precomputed boolean flags/negations/boolops back to
    the real expressions they were built from -- e.g. `safe` -> `not leak` ->
    `leak` -> `"write" in out or "write" in err` (found live 2026-08-23:
    `_resolve_name` alone only followed one hop, missing this exact 2-hop
    chain in a real generated script). Deliberately does NOT descend into
    attribute chains, subscripts, or comparisons -- only bare Names, `not`,
    and `and`/`or` boolean structure -- because resolving e.g. the `r` in
    `r.returncode` back to its own `subprocess.run(...)` assignment would make
    every script's command-line string arguments look like a content check
    that was never actually performed. `seen` guards against a reference
    cycle (a script assigning `x = x` or similar) looping forever."""
    if isinstance(expr, ast.Name):
        if expr.id in seen:
            return []
        src = _resolve_name(scope, expr.id)
        if src is None:
            return []
        return [src] + _expand_boolean_names(src, scope, seen | {expr.id})
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
        return _expand_boolean_names(expr.operand, scope, seen)
    if isinstance(expr, ast.BoolOp):
        out: list[ast.expr] = []
        for v in expr.values:
            out.extend(_expand_boolean_names(v, scope, seen))
        return out
    return []


def _returncode_only_assertion(code: str) -> bool:
    """True if the only failure-detecting logic in `code` checks a returncode/exit
    code, with no check on stdout/stderr content, a file, or any other real value
    -- the original 31%-weak-assertion detector, promoted into the retry loop.

    AST-based, not line-scoped (rewritten 2026-08-23): the common
        if result.returncode != 0:
            sys.exit(0)
    idiom splits the condition and the exit onto separate lines, which a
    per-line text scan for "does THIS line mention returncode" cannot see --
    found live when two generated scripts (`probe_target_30.py`,
    `probe_target_33.py`) asserting ONLY on returncode passed the old check
    and were auto-marked complete, exactly the 31% class this heuristic exists
    to catch.

    Revised again 2026-08-23 after an independent adversarial review found two
    real defects in the first AST rewrite: (1) it only walked `ast.If`/
    `ast.Assert`, missing the ternary idiom (`"PASS" if <content check> else
    "FAIL"`) that turned out to be this campaign's single most common verdict
    shape -- 22 of the 32 files the first rewrite flagged as junk were
    demonstrably false positives, real content checks expressed as an `IfExp`.
    (2) the "any string literal anywhere counts as content" rule was trivially
    defeated by the near-universal `if __name__ == "__main__":` guard, a false
    negative that let almost any file pass regardless of its real logic.
    Fixed here: `ast.IfExp` is now walked alongside `If`/`Assert`; the
    `__main__` guard is excluded before the content check runs; and a bare
    Name condition (`if not ok:`) is resolved back to its assignment
    (`ok = r.stdout != ""`), transitively through `not`/`and`/`or` chains of
    further Names (`_expand_boolean_names`), so a precomputed boolean flag
    several hops away doesn't hide the real check from the walker -- a
    single-hop-only version of this same fix (this paragraph's first
    revision) still missed a real 2-hop chain in a real generated script
    (`probe_target_39.py`: `safe = not leak`; `leak = "write" in out or
    "write" in err`), caught by re-running the same adversarial review a
    second time rather than trusting the first fix.

    Known remaining ceiling (not fixed here, named during the same review):
    a content check performed inside a helper function, a lambda, a `while`
    condition, or a list comprehension referenced by name is still invisible
    to this heuristic -- it would require call-graph / data-flow analysis this
    cheap AST walk deliberately doesn't attempt. Same class of ceiling as D3's
    other three heuristics: catches the common cases, not comprehension."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return True  # can't parse it -- fail closed, treat as junk

    raw_checks = [
        node.test for node in ast.walk(tree)
        if isinstance(node, (ast.If, ast.Assert, ast.IfExp))
    ]
    checks = [c for c in raw_checks if not _is_main_guard(c)]
    if not checks:
        return True  # no conditional/assertion logic at all (post-guard-filter)

    return not any(_touches_content(c, _scope_of(tree, c)) for c in checks)


_KEYWORD_STOPWORDS = {
    "this", "that", "with", "should", "would", "could", "will", "does",
    "shows", "when", "then", "have", "been", "from", "into", "code", "test",
    "script", "output", "correctly", "properly", "expected", "actual",
}


def _shares_no_keywords(behavior_asserted: str, failure_mode: str, code: str) -> bool:
    """True if neither behavior_asserted nor failure_mode shares a single
    non-trivial identifier (a flag, path, column name, subcommand) with the
    code's own literal strings/identifiers -- closes the false-negative where a
    specific-sounding but unrelated assertion would otherwise pass D2 alone."""
    code_tokens = {t.lower() for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]{3,}", code)}
    text_tokens = {
        t.lower() for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]{3,}", behavior_asserted + " " + failure_mode)
    } - _KEYWORD_STOPWORDS
    return len(code_tokens & text_tokens) == 0


def is_junk(code: str, behavior_asserted: str, failure_mode: str) -> str | None:
    """Returns a rejection reason if the generation is junk despite passing D1/D2's
    schema requirement, else None (not junk)."""
    if not behavior_asserted.strip() or not failure_mode.strip():
        return "behavior_asserted or failure_mode is empty"
    if behavior_asserted.strip() in code or code.strip() in behavior_asserted.strip():
        return "behavior_asserted echoes the code verbatim"
    fm_lower = failure_mode.lower().strip()
    if any(phrase in fm_lower for phrase in _GENERIC_FAILURE_PHRASES) or len(fm_lower) < 15:
        return "failure_mode is empty or too generic"
    if _returncode_only_assertion(code):
        return "code's only failure path is a returncode/exit-code check"
    if _shares_no_keywords(behavior_asserted, failure_mode, code):
        return "behavior_asserted/failure_mode share no keywords with the actual code"
    return None


def run_target(target: dict, cfg: dict) -> dict:
    num, desc = target["number"], target["description"]
    filename = f"scripts/probes/probe_target_{num}.py"
    target_path = REPO / filename
    # round-robin starting point per item, so load spreads across all 3 providers
    # rather than every item starting on the same one
    pool_idx = num % len(PROVIDER_POOL)
    provider = PROVIDER_POOL[pool_idx]
    feedback = None
    last_result = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"[{num}] attempt {attempt}/{MAX_ATTEMPTS} via {provider}: {desc[:60]}")
        time.sleep(INTER_CALL_DELAY_S)
        gen = generate(f"Target {num}: {desc}", provider, cfg, feedback)
        if gen is None:
            if attempt < MAX_ATTEMPTS:
                pool_idx = (pool_idx + 1) % len(PROVIDER_POOL)
                provider = PROVIDER_POOL[pool_idx]
                feedback = "the previous provider failed to respond at all; this is a retry with a different provider"
                continue
            log_mistake(num, desc, attempt, provider, "generation failed (no response from provider)")
            last_result = {"number": num, "description": desc, "status": "generation_failed"}
            continue

        code = gen["code"]
        behavior_asserted, failure_mode = gen["behavior_asserted"], gen["failure_mode"]

        # D3 (Cycle 62): junk-rejection -- the schema (D1/D2) guarantees the model
        # STATED an assertion; it does not guarantee the assertion is real. Reject
        # and retry, consuming this attempt's slot (no separate retry budget).
        junk_reason = is_junk(code, behavior_asserted, failure_mode)
        if junk_reason:
            log_mistake(num, desc, attempt, provider, f"junk-rejected: {junk_reason}")
            feedback = (
                f"Your previous attempt was rejected: {junk_reason}. behavior_asserted "
                f"and failure_mode must describe something the code ACTUALLY checks, not "
                f"just restate the code or make a generic claim."
            )
            # D7 (Cycle 62): distinct terminal state -- if this exhausts MAX_ATTEMPTS via
            # junk rejection alone (no real execution attempt ever ran), that is
            # "needs a human to redesign the target," not "not yet attempted."
            last_result = {"number": num, "description": desc, "status": "needs_human_redesign", "reason": junk_reason}
            continue

        err = syntax_check(code)
        if err:
            log_mistake(num, desc, attempt, provider, f"syntax error: {err}")
            feedback = f"Your generated code had a syntax error: {err}"
            last_result = {"number": num, "description": desc, "status": "syntax_error", "error": err}
            continue

        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_text(code)

        try:
            proc = subprocess.run(
                [sys.executable, str(target_path)], cwd=REPO,
                capture_output=True, text=True, timeout=90,
                env=sandboxed_env(),
            )
        except subprocess.TimeoutExpired:
            log_mistake(num, desc, attempt, provider, "execution timed out after 90s")
            feedback = "The previous script timed out -- likely an unbounded/hanging subprocess call. Add explicit timeout= to every subprocess.run call."
            last_result = {"number": num, "description": desc, "status": "timeout"}
            continue

        stdout, stderr = proc.stdout, proc.stderr
        combined = stdout + stderr
        looks_like_cli_usage_error = "Usage: kage" in combined or "No such option" in combined

        if proc.returncode == 0 and not stdout.strip():
            log_mistake(num, desc, attempt, provider, "exit 0 but produced no stdout at all -- untrustworthy, not counted as a pass")
            feedback = "Your previous script exited cleanly but printed NOTHING to stdout. Always print the structured JSON verdict, even on the success path."
            last_result = {"number": num, "description": desc, "status": "empty_output"}
            continue

        if proc.returncode == 0 and not looks_like_cli_usage_error:
            print(f"[{num}] PASS (attempt {attempt}, {provider})")
            return {
                "number": num, "description": desc, "status": "pass", "attempt": attempt,
                "provider": provider, "script": filename, "stdout": stdout[:2000],
            }

        reason = (
            "CLI usage error in output (hallucinated flag or wrong invocation)"
            if looks_like_cli_usage_error else f"non-zero exit ({proc.returncode})"
        )
        log_mistake(num, desc, attempt, provider, f"{reason}. stderr: {stderr[:300]}")
        feedback = f"The previous script failed: {reason}. Real stderr was: {stderr[:500]}"
        last_result = {
            "number": num, "description": desc, "status": "fail",
            "exit_code": proc.returncode, "stdout": stdout[:1000], "stderr": stderr[:1000],
        }

    return last_result or {"number": num, "description": desc, "status": "unknown"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--max-items", type=int, default=None, help="Cap how many pending items to process this run")
    parser.add_argument("--providers", type=str, default=None, help="Comma-separated provider pool override, e.g. mistral,fireworks")
    parser.add_argument(
        "--targets", type=str, default=None,
        help="Comma-separated item numbers to force-run regardless of checked state "
             "(Cycle 62 D7/D8: re-verifying already-[x] items under the new criterion "
             "needs this -- the default pending-only filter skips them).",
    )
    args = parser.parse_args()

    if args.providers:
        global PROVIDER_POOL
        PROVIDER_POOL = [p.strip() for p in args.providers.split(",") if p.strip()]
        print(f"Provider pool overridden: {PROVIDER_POOL}")

    cfg = json.loads((pathlib.Path.home() / ".kage" / "config.json").read_text())
    targets = parse_targets()
    if args.targets:
        wanted = {int(n.strip()) for n in args.targets.split(",") if n.strip()}
        pending = [t for t in targets if t["number"] in wanted]
        missing = wanted - {t["number"] for t in pending}
        if missing:
            print(f"WARNING: --targets numbers not found in TEST_TARGETS.md: {sorted(missing)}")
    else:
        pending = [t for t in targets if not t["completed"]]
    if args.max_items:
        pending = pending[: args.max_items]
    print(f"{len(targets)} total targets, {len(pending)} pending this run.")

    results = []
    for t in pending:
        r = run_target(t, cfg)
        results.append(r)
        if r.get("status") == "pass":
            mark_complete(t["line_idx"])
        elif t["completed"]:
            # D7 regression rule: this item was already [x] going into this run
            # (only reachable via --targets, since the default pending filter
            # excludes completed items) and the new stricter criterion just
            # failed it -- reopen it rather than leave a stale pass.
            mark_incomplete(t["line_idx"])
            print(f"[{t['number']}] REGRESSION -- was marked complete, failed under the new criterion, reopened")
        time.sleep(1)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RESULTS_DIR / f"self-correcting-{time.strftime('%Y%m%dT%H%M%S')}.json"
    out_path.write_text(json.dumps(results, indent=2))
    passed = sum(1 for r in results if r.get("status") == "pass")
    print(f"\nDone. {passed}/{len(pending)} passed this run. Results: {out_path}")


if __name__ == "__main__":
    main()

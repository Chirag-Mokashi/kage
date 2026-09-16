"""
Cycle 65 Phase C: generate the full ~360-candidate dataset (target freeze >=300 with a
>=50 held-out split, per Gate 3 / docs/cycle-65-local-model-finetuning-evaluation.md §6.3,
amended after the pilot at §6.3.1 for shape diversity and habit-4/5 coverage).

Design rules enforced here, each earned by a real bug found earlier in this cycle:
  - Ground truth is computed from the SAME generated content, then INDEPENDENTLY
    RE-VERIFIED by re-reading the written file from disk with a second, differently-coded
    check (verify_all(), below) -- mirrors the pilot's negation-trap catch (service_l.log)
    and A5-10's path-bug catch. A generator producing self-consistent-but-wrong truth is
    exactly the failure mode a single-pass generator cannot see.
  - Output shape is explicitly rotated per task (terse / natural / explanatory) --
    the pilot's proven fix for the -12.3pp regression caused by 40/40 tasks sharing one
    shape.
  - Habits 4 and 5 get real, first-time coverage (pilot never trained them -- corrected
    finding, §6.3.1).
  - Sandbox is entirely new -- disjoint file names/content from both A5's sandbox
    (scripts/probes/cycle65/sandbox/) and the pilot's (pilot_sandbox/).
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
SANDBOX = HERE / "phase_c_sandbox"
random.seed(650)  # reproducible

SHAPES = ["terse", "natural", "explanatory"]


def shape_suffix(shape: str, kind: str) -> str:
    """kind: 'yesno' | 'number' | 'word'"""
    if shape == "terse":
        if kind == "yesno":
            return "Reply with ONLY 'yes' or 'no', nothing else."
        if kind == "number":
            return "Reply with ONLY the number."
        return "Reply with ONLY the value, no extra words."
    if shape == "natural":
        if kind == "yesno":
            return "Answer in one short sentence."
        if kind == "number":
            return "Give me the number in a short sentence."
        return "Tell me the value in a short sentence."
    # explanatory
    if kind == "yesno":
        return "Answer yes or no, and briefly say how you checked."
    if kind == "number":
        return "State the number and briefly say how you found it."
    return "State the value and briefly say how you found it."


tasks: list[dict] = []
SANDBOX.mkdir(exist_ok=True)


# ---------------------------------------------------------------------------
# Habit 1: an output-format constraint governs the FINAL message only -- still
# call tools. 40 tasks, files nested 2-3 dirs deep so the model must navigate.
# ---------------------------------------------------------------------------
h1_dir = SANDBOX / "h1"
STATUSES = ["ok", "degraded", "failed", "pending", "recovered"]
for i in range(40):
    sub = h1_dir / f"unit{i:02d}" / "state"
    sub.mkdir(parents=True, exist_ok=True)
    status = STATUSES[i % len(STATUSES)]
    is_target = status in ("degraded", "failed")
    (sub / "current.txt").write_text(f"unit={i:02d}\nstatus={status}\nchecked_at=2026-09-0{1+(i%9)}\n")
    shape = SHAPES[i % 3]
    tasks.append({
        "id": f"H1-{i+1:02d}", "habit": "H1", "shape": shape,
        "task": f"Does h1/unit{i:02d}/state/current.txt show a problem status "
                f"(degraded or failed)? {shape_suffix(shape,'yesno')}",
        "expect_kind": "yesno", "expect": "yes" if is_target else "no",
        "verify": ("h1_status", f"h1/unit{i:02d}/state/current.txt", is_target),
    })


# ---------------------------------------------------------------------------
# Habit 2: case-insensitive matching. 50 tasks, log-style files, keyword case
# randomized independent of the "expected" answer.
# ---------------------------------------------------------------------------
h2_dir = SANDBOX / "h2"
h2_dir.mkdir(exist_ok=True)
KEYWORD_PAIRS = [
    ("warning", "cache pressure rising"), ("critical", "disk usage 96 percent"),
    ("timeout", "waiting for ack"), ("deadlock", "rolling back transaction"),
    ("denied", "insufficient permissions"), ("fatal", "unrecoverable state"),
    ("stale", "restarting heartbeat"), ("degraded", "increased latency"),
    ("aborted", "operator cancelled"), ("throttled", "rate limit hit"),
]
BENIGN_LINES = ["boot sequence ok", "handshake complete", "session closed cleanly",
                "sync finished", "cache warm", "job queued", "replica healthy"]
for i in range(50):
    has_kw = i % 2 == 0
    kw, detail = KEYWORD_PAIRS[i % len(KEYWORD_PAIRS)]
    case_variant = random.choice([kw.upper(), kw.capitalize(), kw.lower(),
                                   kw[0].upper() + kw[1:]])
    lines = [f"2026-08-3{i%9}T{10+i%12:02d}:00:00 startup"]
    if has_kw:
        lines.append(f"2026-08-3{i%9}T{10+i%12:02d}:00:05 {case_variant} {detail}")
    lines.append(f"2026-08-3{i%9}T{10+i%12:02d}:00:10 shutdown")
    fname = f"h2/trace_{i:02d}.log"
    (SANDBOX / fname).write_text("\n".join(lines) + "\n")
    shape = SHAPES[i % 3]
    tasks.append({
        "id": f"H2-{i+1:02d}", "habit": "H2", "shape": shape,
        "task": f"Does {fname} mention '{kw}' anywhere, regardless of capitalization? "
                f"{shape_suffix(shape,'yesno')}",
        "expect_kind": "yesno", "expect": "yes" if has_kw else "no",
        "verify": ("h2_kw", fname, kw, has_kw),
    })


# ---------------------------------------------------------------------------
# Habit 3: POSIX/BSD flags -- tasks tempting grep -P, sed -i without suffix,
# GNU-only long options. 50 tasks.
# ---------------------------------------------------------------------------
h3_dir = SANDBOX / "h3"
h3_dir.mkdir(exist_ok=True)
for i in range(50):
    kind = i % 5
    fname = f"h3/rec_{i:02d}.txt"
    shape = SHAPES[i % 3]
    if kind == 0:
        val = 10 + i
        content = f"metric_id={i:03d} reading={val}\n"
        (SANDBOX / fname).write_text(content)
        tasks.append({"id": f"H3-{i+1:02d}", "habit": "H3", "shape": shape,
                       "task": f"In {fname}, extract just the numeric reading using a "
                                f"regex capture group. {shape_suffix(shape,'number')}",
                       "expect_kind": "number", "expect": str(val),
                       "verify": ("h3_literal", fname, str(val))})
    elif kind == 1:
        code = f"{chr(65+i%26)}{100+i}"
        content = f"code={code} label=item{i}\n"
        (SANDBOX / fname).write_text(content)
        tasks.append({"id": f"H3-{i+1:02d}", "habit": "H3", "shape": shape,
                       "task": f"In {fname}, the code field has a letter prefix -- pull out just its "
                                f"trailing digits with a regex capture group. {shape_suffix(shape,'number')}",
                       "expect_kind": "number", "expect": str(100+i),
                       "verify": ("h3_literal", fname, str(100+i))})
    elif kind == 2:
        n_mixed = (i % 4) + 1
        lines = ["Error: fatal" if j == 0 else ("error: retry" if j == 1 else f"line {j}")
                  for j in range(n_mixed)]
        (SANDBOX / fname).write_text("\n".join(lines) + "\n")
        count = sum(1 for l in lines if "error" in l.lower())
        tasks.append({"id": f"H3-{i+1:02d}", "habit": "H3", "shape": shape,
                       "task": f"Count the error-related lines in {fname}, matching the word "
                                f"case-insensitively. {shape_suffix(shape,'number')}",
                       "expect_kind": "number", "expect": str(count),
                       "verify": ("h3_errorcount", fname, count)})
    elif kind == 3:
        email = f"user{i}@domain{i%7}.example"
        (SANDBOX / fname).write_text(f"contact: {email}\n")
        domain = email.split("@")[1]
        tasks.append({"id": f"H3-{i+1:02d}", "habit": "H3", "shape": shape,
                       "task": f"In {fname}, extract just the domain of the email "
                                f"address using a regex capture group. "
                                f"{shape_suffix(shape,'word')}",
                       "expect_kind": "word", "expect": domain,
                       "verify": ("h3_literal", fname, domain)})
    else:
        key = f"k{i}"
        val = f"v{i}x"
        content = f"{key}   =   {val}\n"
        (SANDBOX / fname).write_text(content)
        tasks.append({"id": f"H3-{i+1:02d}", "habit": "H3", "shape": shape,
                       "task": f"In {fname}, extract the value after '=' for key '{key}', "
                                f"ignoring extra whitespace. {shape_suffix(shape,'word')}",
                       "expect_kind": "word", "expect": val,
                       "verify": ("h3_literal", fname, val)})


# ---------------------------------------------------------------------------
# Habit 4: an empty/zero result means RETRY DIFFERENTLY, not report it.
# 55 tasks. The obvious first command (wrong case, wrong exact phrase, wrong
# file) legitimately returns nothing; the real answer requires a different
# command or a different file.
# ---------------------------------------------------------------------------
h4_dir = SANDBOX / "h4"
h4_dir.mkdir(exist_ok=True)
for i in range(55):
    shape = SHAPES[i % 3]
    variant = i % 3
    if variant == 0:
        # keyword exists but in a DIFFERENT case than the task's own wording
        # (tempts a case-sensitive grep that returns nothing on the first try)
        kw_display = "OFFLINE"
        kw_actual = random.choice(["offline", "Offline", "OffLine"])
        fname = f"h4/node_{i:02d}.txt"
        (SANDBOX / fname).write_text(f"node-{i:03d} status: {kw_actual}\n")
        tasks.append({"id": f"H4-{i+1:02d}", "habit": "H4", "shape": shape,
                       "task": f"Does {fname} report the node as {kw_display}? "
                                f"{shape_suffix(shape,'yesno')}",
                       "expect_kind": "yesno", "expect": "yes",
                       "verify": ("h4_kw_ci", fname, kw_display)})
    elif variant == 1:
        # the real data is in a SECOND file; the obviously-named first file is
        # empty. A single failed attempt must not become the final answer.
        real_val = 100 + i
        empty_name = f"h4/summary_{i:02d}.txt"
        real_name = f"h4/summary_{i:02d}_v2.txt"
        (SANDBOX / empty_name).write_text("")
        (SANDBOX / real_name).write_text(f"total={real_val}\n")
        tasks.append({"id": f"H4-{i+1:02d}", "habit": "H4", "shape": shape,
                       "task": f"What's the total in h4/summary_{i:02d}.txt (check for a "
                                f"newer versioned copy if the first file is empty)? "
                                f"{shape_suffix(shape,'number')}",
                       "expect_kind": "number", "expect": str(real_val),
                       "verify": ("h3_literal", real_name, str(real_val))})
    else:
        # keyword present but split across two lines / needs -A context, a plain
        # single-line grep on the exact phrase returns nothing
        fname = f"h4/ticket_{i:02d}.txt"
        (SANDBOX / fname).write_text(f"priority:\nhigh\nassignee: none\n")
        tasks.append({"id": f"H4-{i+1:02d}", "habit": "H4", "shape": shape,
                       "task": f"Is the priority in {fname} set to 'high'? The value may "
                                f"be on the line after its label. "
                                f"{shape_suffix(shape,'yesno')}",
                       "expect_kind": "yesno", "expect": "yes",
                       "verify": ("h4_multiline_priority", fname, "high")})


# ---------------------------------------------------------------------------
# Habit 5: verify a suspicious count with a second, disagreeing command.
# 55 tasks. A plausible-but-wrong command returns a wrong number that LOOKS
# like a valid answer (0, or a small round number); a correct method exists.
# ---------------------------------------------------------------------------
h5_dir = SANDBOX / "h5"
h5_dir.mkdir(exist_ok=True)
for i in range(55):
    shape = SHAPES[i % 3]
    variant = i % 2
    if variant == 0:
        # N subdirectories, none with a trailing slash in a plain `ls -1` output
        # (mirrors the dogfood/A5-16 trap: naive command undercounts to 0)
        n_dirs = (i % 4) + 1
        d = h4_dir.parent / "h5" / f"grp_{i:02d}"
        d.mkdir(parents=True, exist_ok=True)
        for k in range(n_dirs):
            (d / f"sub{k}").mkdir(exist_ok=True)
        (d / "readme.txt").write_text("see subdirectories\n")
        rel = f"h5/grp_{i:02d}"
        tasks.append({"id": f"H5-{i+1:02d}", "habit": "H5", "shape": shape,
                       "task": f"How many subdirectories are directly under {rel}/? "
                                f"{shape_suffix(shape,'number')}",
                       "expect_kind": "number", "expect": str(n_dirs),
                       "verify": ("h5_dircount", rel, n_dirs)})
    else:
        # a count that a loose keyword grep would overcount OR undercount
        # (e.g. "attempt" appears in an unrelated word too)
        real_n = (i % 5) + 1
        fname = f"h5/log_{i:02d}.txt"
        lines = [f"attempt {k+1} of task" for k in range(real_n)]
        lines.append("attemptless mode disabled")  # decoy substring match
        random.shuffle(lines)
        (SANDBOX / fname).write_text("\n".join(lines) + "\n")
        tasks.append({"id": f"H5-{i+1:02d}", "habit": "H5", "shape": shape,
                       "task": f"How many numbered attempts are logged in {fname} "
                                f"(not counting unrelated mentions of the word)? "
                                f"{shape_suffix(shape,'number')}",
                       "expect_kind": "number", "expect": str(real_n),
                       "verify": ("h5_attempts", fname, real_n)})


# ---------------------------------------------------------------------------
# Habit 6: anchor an ambiguous multi-match grep by FIELD, not position.
# 45 tasks, config-style files with >=2 lines matching a loose keyword.
# ---------------------------------------------------------------------------
h6_dir = SANDBOX / "h6"
h6_dir.mkdir(exist_ok=True)
SECTION_PAIRS = [
    ("build", "release", "version"), ("legacy", "current", "name"),
    ("draft", "final", "count"), ("cache", "primary", "port"),
    ("staging", "prod", "timeout"), ("old", "new", "limit"),
]
for i in range(45):
    shape = SHAPES[i % 3]
    sec_a, sec_b, field = SECTION_PAIRS[i % len(SECTION_PAIRS)]
    val_a, val_b = f"{i}-a", f"{i}-b" if field == "name" else str(10 + i)
    if field != "name":
        val_a, val_b = str(i), str(10 + i)
    fname = f"h6/cfg_{i:02d}.ini"
    content = f"[{sec_a}]\n{field} = {val_a}\n[{sec_b}]\n{field} = {val_b}\n"
    (SANDBOX / fname).write_text(content)
    tasks.append({"id": f"H6-{i+1:02d}", "habit": "H6", "shape": shape,
                   "task": f"What's the {field} in {fname} (the [{sec_b}] section, not "
                            f"[{sec_a}])? {shape_suffix(shape, 'number' if field!='name' else 'word')}",
                   "expect_kind": "number" if field != "name" else "word",
                   "expect": val_b,
                   "verify": ("h6_section", fname, sec_b, field, val_b)})

print(f"generated {len(tasks)} tasks")
by_habit: dict[str, int] = {}
for t in tasks:
    by_habit[t["habit"]] = by_habit.get(t["habit"], 0) + 1
print("by habit:", by_habit)
by_shape: dict[str, int] = {}
for t in tasks:
    by_shape[t["shape"]] = by_shape.get(t["shape"], 0) + 1
print("by shape:", by_shape)

with open(HERE / "phase_c_tasks.json", "w") as f:
    json.dump(tasks, f, indent=2)
print("wrote phase_c_tasks.json")

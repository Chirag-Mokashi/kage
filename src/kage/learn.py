from __future__ import annotations

import datetime
import fcntl
import json
import os
import sqlite3
from pathlib import Path

KAGE_HOME = Path(os.environ.get("KAGE_HOME") or Path.home() / ".kage")

_CLASS_HINTS: dict[str, list[str]] = {
    "code":        ["function", "class", "import", "test", "def", "sql", "insert"],
    "research":    ["search", "fetch", "scrape", "source", "url"],
    "reasoning":   ["analyze", "compare", "explain", "design"],
    "multimodal":  ["image", "screenshot", "vision"],
    # "chat" is the fallback — see run_learning_pass
}

ALL_CLASSES = ["code", "research", "multimodal", "reasoning", "chat"]


def load_learned_prompt(task_class: str, home: Path = KAGE_HOME) -> str:
    path = home / "learned_prompts.json"
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return ""
    entry = data.get(task_class)
    if not entry or "active" not in entry:
        return ""
    active_version = entry["active"]
    return entry["versions"].get(active_version, {}).get("prompt", "")


def _build_meta_prompt(corrections: list[str], task_class: str) -> str:
    return f"""Here are all corrections logged for {task_class} tasks in kage's dev workflow.
Each entry describes a mistake the local model (Qwen3 14B) made and the pattern
behind it. Read all entries carefully.

Write a concise set of rules (max 8 bullet points) that, if prepended to the
local model's system prompt, would prevent these mistakes from recurring.
Be specific — name the exact API, method, column, or pattern involved.
No vague advice. No general "be careful" rules.
Output ONLY the rules as a bulleted list. No preamble, no explanation.

--- CORRECTIONS ---
{chr(10).join(f"[{i+1}] {c}" for i, c in enumerate(corrections))}"""


def _count_total_corrections(home: Path = KAGE_HOME) -> int:
    db_path = home / "indexes" / "kage.db"
    conn = None
    try:
        conn = sqlite3.connect(str(db_path))
        return conn.execute(
            "SELECT COUNT(*) FROM memories WHERE project = ?",
            ("kage-corrections",),
        ).fetchone()[0]
    except Exception:
        return 0
    finally:
        if conn:
            conn.close()


def _count_corrections(project: str, home: Path = KAGE_HOME) -> int:
    db_path = home / "indexes" / "kage.db"
    conn = None
    try:
        conn = sqlite3.connect(str(db_path))
        return conn.execute(
            "SELECT COUNT(*) FROM memories WHERE project = ?",
            (project,),
        ).fetchone()[0]
    except Exception:
        return 0
    finally:
        if conn:
            conn.close()


def _build_librarian_meta_prompt(corrections: list[str]) -> str:
    return f"""Here are memory-curation decisions the Librarian agent made that the user rejected.
Each entry is a wrong PROMOTE/HOLD/DISCARD verdict or wrong dedup/quality judgment.
Write a concise set of rules (max 8 bullet points) that would stop these wrong verdicts.
Name the concrete signal — source type, staleness, redundancy. No vague advice.
Output ONLY the rules as a bulleted list. No preamble, no explanation.

--- CORRECTIONS ---
{chr(10).join(f"[{i+1}] {c}" for i, c in enumerate(corrections))}"""


def run_librarian_learning_pass(
    project: str,
    call_cloud_fn,
    cfg: dict,
    home: Path = KAGE_HOME,
) -> tuple[str, str, list[str]]:
    db_path = home / "indexes" / "kage.db"
    rows = []
    conn = None
    try:
        conn = sqlite3.connect(str(db_path))
        rows = conn.execute(
            "SELECT m.id, m.content_path "
            "FROM memory_fts "
            "JOIN memories m ON m.id = memory_fts.id "
            "WHERE memory_fts MATCH ? AND m.project = ? "
            "ORDER BY rank LIMIT ?",
            ('"correction" "log"', project, 200),
        ).fetchall()
    except Exception:
        pass
    finally:
        if conn:
            conn.close()

    if not rows:
        return ("", "", [])

    raw_corrections: list[tuple[str, str]] = []
    for note_id, rel_path in rows:
        try:
            text = (home / rel_path).read_text()
            raw_corrections.append((note_id, text))
        except OSError:
            continue

    if not raw_corrections:
        return ("", "", [])

    source_note_ids = [nid for nid, _ in raw_corrections]
    from kage import (
        gate,  # gate corrections before cloud (B4: kage-corrections is always-local)
    )
    correction_texts = [gate.two_pass_gate(txt, source="learn")[0] for _, txt in raw_corrections]
    provider_name = cfg.get("provider") or next(iter(cfg.get("providers", {"claude-sonnet": {}})))
    meta_prompt = _build_librarian_meta_prompt(correction_texts)
    full_trace = call_cloud_fn(provider_name, "", meta_prompt, cfg)

    lines = full_trace.splitlines()
    bullet_start = next((i for i, line in enumerate(lines) if line.strip().startswith("- ")), None)
    if bullet_start is None:
        prompt_rules = full_trace.strip()
    else:
        prompt_rules = "\n".join(lines[bullet_start:]).strip()

    return (prompt_rules, full_trace, source_note_ids)


def _read_learn_state(home: Path = KAGE_HOME) -> dict:
    path = home / "learn_state.json"
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def _write_learn_state(state: dict, home: Path = KAGE_HOME) -> None:
    path = home / "learn_state.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2) + "\n")
    os.replace(tmp, path)


def run_learning_pass(
    task_class: str,
    call_cloud_fn,
    cfg: dict,
    home: Path = KAGE_HOME,
) -> tuple[str, str, list[str]]:
    db_path = home / "indexes" / "kage.db"
    rows = []
    conn = None
    try:
        conn = sqlite3.connect(str(db_path))
        rows = conn.execute(
            "SELECT m.id, m.content_path "
            "FROM memory_fts "
            "JOIN memories m ON m.id = memory_fts.id "
            "WHERE memory_fts MATCH ? AND m.project = ? "
            "ORDER BY rank LIMIT ?",
            ('"correction" "log"', "kage-corrections", 200),
        ).fetchall()
    except Exception:
        pass
    finally:
        if conn:
            conn.close()

    if not rows:
        return ("", "", [])

    raw_corrections: list[tuple[str, str]] = []
    for note_id, rel_path in rows:
        try:
            text = (home / rel_path).read_text()
            raw_corrections.append((note_id, text))
        except OSError:
            continue

    if task_class == "chat":
        other_hints = {h for cls, hints in _CLASS_HINTS.items() for h in hints}
        matched = [(nid, txt) for nid, txt in raw_corrections
                   if not any(h in txt.lower() for h in other_hints)]
        if not matched:
            matched = raw_corrections
    else:
        hints = _CLASS_HINTS.get(task_class, [])
        matched = [(nid, txt) for nid, txt in raw_corrections
                   if any(h in txt.lower() for h in hints)]

    if not matched:
        return ("", "", [])

    source_note_ids = [nid for nid, _ in matched]
    from kage import (
        gate,  # gate corrections before cloud (B4: kage-corrections is always-local)
    )
    correction_texts = [gate.two_pass_gate(txt, source="learn")[0] for _, txt in matched]
    provider_name = cfg.get("provider") or next(iter(cfg.get("providers", {"claude-sonnet": {}})))
    meta_prompt = _build_meta_prompt(correction_texts, task_class)
    full_trace = call_cloud_fn(provider_name, "", meta_prompt, cfg)

    lines = full_trace.splitlines()
    bullet_start = next((i for i, line in enumerate(lines) if line.strip().startswith("- ")), None)
    if bullet_start is None:
        prompt_rules = full_trace.strip()
    else:
        prompt_rules = "\n".join(lines[bullet_start:]).strip()

    return (prompt_rules, full_trace, source_note_ids)


def save_learned_prompt(
    task_class: str,
    prompt: str,
    trace: str,
    source_note_ids: list[str],
    correction_count: int,
    home: Path = KAGE_HOME,
) -> None:
    path = home / "learned_prompts.json"
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        data = {}

    entry = data.get(task_class, {"active": None, "versions": {}})
    next_n = len(entry["versions"]) + 1
    version_key = f"v{next_n}"
    entry["versions"][version_key] = {
        "date": datetime.date.today().isoformat(),
        "correction_count": correction_count,
        "source_note_ids": source_note_ids,
        "prompt": prompt,
        "trace": trace,
    }
    entry["active"] = version_key
    data[task_class] = entry

    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    os.replace(tmp, path)


def _learn_lock(home: Path):
    """Exclusive inter-process lock for the learned-prompt read-modify-write, so two
    concurrent accept/rollback callers can't double-apply a version bump."""
    home.mkdir(parents=True, exist_ok=True)
    f = open(home / "learn.lock", "a+")
    fcntl.flock(f.fileno(), fcntl.LOCK_EX)
    return f


def accept_pending(task_class: str | None = None, home: Path = KAGE_HOME) -> dict:
    pending_path = home / "pending_learned.json"
    learned_path = home / "learned_prompts.json"
    if not pending_path.exists():
        return {"ok": False, "reason": "no_pending"}
    with _learn_lock(home):
        try:
            pending = json.loads(pending_path.read_text())
        except (OSError, ValueError):
            return {"ok": False, "reason": "corrupted"}
        targets = [task_class] if task_class else list(pending.keys())
        if task_class and task_class not in pending:
            return {"ok": False, "reason": "class_not_pending", "task_class": task_class}
        accepted = []
        try:
            for cls in targets:
                data = pending[cls]
                save_learned_prompt(
                    cls, data["prompt"], data["trace"],
                    data["source_note_ids"], data["correction_count"],
                    home=home,
                )
                pending.pop(cls, None)  # remove only after a successful save -- a mid-loop failure must not leave a saved class still pending (double-apply on retry)
                _lp = json.loads(learned_path.read_text())
                active_ver = _lp.get(cls, {}).get("active", "?")
                accepted.append({
                    "task_class": cls,
                    "version": active_ver,
                    "correction_count": data["correction_count"]
                })
        finally:
            # persist the remaining pending set even when an exception is propagating,
            # so already-saved classes are durably removed and never re-applied
            if pending:
                tmp = pending_path.with_suffix(".json.tmp")
                tmp.write_text(json.dumps(pending, indent=2) + "\n")
                os.replace(tmp, pending_path)
            else:
                pending_path.unlink(missing_ok=True)
        return {"ok": True, "accepted": accepted}


def rollback(task_class: str, home: Path = KAGE_HOME) -> dict:
    learned_path = home / "learned_prompts.json"
    if not learned_path.exists():
        return {"ok": False, "reason": "nothing"}
    with _learn_lock(home):
        try:
            data = json.loads(learned_path.read_text())
        except (OSError, ValueError):
            return {"ok": False, "reason": "corrupted"}
        if task_class not in data or len(data[task_class].get("versions", {})) < 2:
            return {"ok": False, "reason": "nothing"}
        versions = sorted(data[task_class]["versions"].keys(), key=lambda x: int(x[1:]))
        current = data[task_class]["active"]
        current_idx = versions.index(current)
        if current_idx == 0:
            return {"ok": False, "reason": "already_oldest", "task_class": task_class, "current": current}
        prev_version = versions[current_idx - 1]
        data[task_class]["active"] = prev_version
        tmp = learned_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2) + "\n")
        os.replace(tmp, learned_path)
        return {"ok": True, "task_class": task_class, "from": current, "to": prev_version}

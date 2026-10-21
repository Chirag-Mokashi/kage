"""
Store layer for the Cycle 27 two-pass privacy gate.

Handles allowlist and privacy queue operations, including loading, saving,
and managing entries. Uses lazy imports to avoid circular dependencies.
"""

from __future__ import annotations

import fcntl
import json
import os
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from kage.pii import _PII_PATTERNS
from kage.redact import substitute

# redact._label() outputs for high-value secrets that must NEVER be allowlisted
# (footgun guard). Enforced at `kage allow add`; the gate also uses it to never-queue these.
_UN_ALLOWLISTABLE = frozenset({
    "SSH_PRIVATE_KEY", "CREDIT_DEBIT_CARD", "AWS_ACCESS_KEY", "OPENAI_ANTHROPIC_KEY",
    "API_KEY_IN_CONTEXT", "SECRET_TOKEN_IN_CONTEXT", "GOOGLE_KEY", "GITHUB_PAT",
    "GITHUB_OAUTH", "BEARER_TOKEN", "JWT_TOKEN", "ENV_SECRET", "DB_CONNECTION_STRING",
    "PASSWORD_FIELD", "CVV",
})

# ponytail: a detected person name is never written to the privacy queue and never
# allowlistable -- the queue would become a timestamped cleartext register of everyone
# Chirag interacts with. Upgrade path: a salted hash, once anyone actually wants to
# allowlist a name.
_NEVER_QUEUED = frozenset({"PERSON"})

_STAGE_RANK = {"off": 0, "not-run": 1, "ok": 2}


def _stage_rank(status: str) -> int:
    return _STAGE_RANK.get(status, 3)

def _normalize(value: str) -> str:
    return value.strip().lower()

def _stores_dir() -> Path:
    from kage import runtime
    return Path(runtime.config.home)

def load_allowlist() -> dict:
    try:
        with open(_stores_dir() / "allowlist.json", "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError, OSError):
        return {"values": []}

def save_allowlist(data: dict) -> None:
    path = _stores_dir() / "allowlist.json"
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    from kage import runtime
    runtime._chmod600(path)

def add_allow(label: str, value: str) -> None:
    if label.upper() in _NEVER_QUEUED:
        raise ValueError(f"Cannot allowlist {label.upper()} values -- a detected person name is never allowlistable.")
    # guard: reject values whose detected PII type must never reach cloud
    _, _test_map = substitute(value, _PII_PATTERNS)
    for _ph in _test_map:
        _prefix = _ph[1:-1].rsplit("_", 1)[0]
        if _prefix in _UN_ALLOWLISTABLE:
            raise ValueError(f"Cannot allowlist {_prefix} values — these are never safe to send to cloud.")
    data = load_allowlist()
    entry = {
        "id": uuid4().hex[:8],
        "label": label,
        "value": value,
        "added_at": datetime.now().strftime("%Y-%m-%d")
    }
    data["values"].append(entry)
    save_allowlist(data)

def remove_allow(entry_id: str) -> bool:
    data = load_allowlist()
    original_length = len(data["values"])
    data["values"] = [entry for entry in data["values"] if entry["id"] != entry_id]
    if len(data["values"]) < original_length:
        save_allowlist(data)
        return True
    return False

def allowlist_values() -> set[str]:
    data = load_allowlist()
    return {_normalize(entry["value"]) for entry in data["values"]}

def _stable_queue_id(entry: dict) -> str:
    """Deterministic id for a legacy queue entry written before the 'id' field
    existed -- stable across loads so the get_queue -> vault/skip round-trip
    matches without needing to rewrite the file first."""
    import hashlib
    basis = json.dumps({k: entry[k] for k in sorted(entry) if k not in ("id", "status")}, sort_keys=True, default=str)
    return "bf-" + hashlib.sha1(basis.encode()).hexdigest()[:8]

def load_queue() -> list[dict]:
    """Read the privacy queue; skip malformed lines. Missing file -> []."""
    entries: list[dict] = []
    try:
        with open(_stores_dir() / "privacy_queue.jsonl", "r") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except (FileNotFoundError, OSError):
        return []
    for entry in entries:
        if not entry.get("id"):
            entry["id"] = _stable_queue_id(entry)
    return entries

def append_queue(entry: dict) -> None:
    path = _stores_dir() / "privacy_queue.jsonl"
    os.makedirs(path.parent, exist_ok=True)
    with _queue_lock():  # serialize with vault/skip's load->rewrite so a concurrent append isn't dropped
        existed = path.exists()
        with open(path, "a") as f:
            f.write(json.dumps(entry) + "\n")
        from kage import runtime
        if not existed:
            runtime._chmod600(path)

def save_queue(entries: list[dict]) -> None:
    """Rewrite the entire privacy queue (used after review to update statuses)."""
    path = _stores_dir() / "privacy_queue.jsonl"
    with open(path, "w") as f:
        f.writelines(json.dumps(entry) + "\n" for entry in entries)
    from kage import runtime
    runtime._chmod600(path)

# ponytail: O(n) queue scan per gate call; upgrade path: in-memory indexed set if queue grows past ~1000 entries
def queue_values() -> set[str]:
    queue = load_queue()
    return {_normalize(entry.get("value", "")) for entry in queue}

def _load_vault() -> dict:
    try:
        with open(_stores_dir() / "sensitive.json", "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError, OSError):
        return {"patterns": []}

def _person_patterns(text: str, mapping: dict[str, str], *, budget: int) -> tuple[list[dict], str]:
    import re

    from kage import fm
    carried = []
    for key, value in mapping.items():
        if key.startswith("[PERSON_"):
            carried.append(value)
    # carry-forward must survive a RAISE too, not only a returned error string -- a hard
    # failure here would otherwise un-mask a name that was masked on an earlier turn
    try:
        found, error = fm.fm_names(text, budget=budget)
    except Exception as exc:
        found, error = [], f"error-{type(exc).__name__}"
    status = "ok" if error is None else error
    # ponytail: carried names are re-validated for shape; the cap truncates to the longest 512
    # rather than rejecting the batch, because rejecting would silently unmask everyone
    candidates = fm._validate_names(carried, max_names=len(carried) + 1)[:512] + found
    filtered = []
    for candidate in candidates:
        if any(candidate in key for key in mapping):
            continue
        filtered.append(candidate)
    filtered = sorted(set(filtered), key=lambda x: (-len(x), x))
    # ponytail: \b only where both ends are alphanumeric. A trailing \b after "Jr." can never
    # match, which would make the LONGEST name unmatchable and let a shorter one partial-mask it.
    result = []
    for name in filtered:
        if name[0].isalnum() and name[-1].isalnum():
            result.append({"name": "PERSON", "pattern": r"\b" + re.escape(name) + r"\b"})
        else:
            result.append({"name": "PERSON", "pattern": re.escape(name)})
    return (result, status)


def two_pass_gate(text: str, *, source: str = "", existing_mapping: dict | None = None, stage_status: dict | None = None) -> tuple[str, dict]:
    """Two-pass Layer 3e gate (Cycle 27).

    Pass 1 (silent): vault values -> generic [REDACTED_N] placeholder (label never leaks).
    Pass 2: generic _PII_PATTERNS. New hits are fail-closed redacted + queued for review;
    allowlisted values are un-redacted (kept cleartext); high-value secrets are never queued.
    Returns (masked_text, mapping) so the caller can restore() the cloud response.
    """
    vault = _load_vault()
    allow = allowlist_values()
    queued = queue_values()

    vault_shim = [{"name": "REDACTED", "pattern": p["pattern"]} for p in vault.get("patterns", [])]
    text, mapping = substitute(text, vault_shim, existing_mapping=existing_mapping)

    pre_keys = set(mapping)
    text, mapping = substitute(text, _PII_PATTERNS, existing_mapping=mapping)

    from kage import runtime

    cfg = runtime.config.data
    if not isinstance(cfg, dict):
        cfg = {}
    status = "off"
    if cfg.get("gate_name_detection", False):
        # fail-open per D2: a broken name stage degrades to no names, never blocks a dispatch
        try:
            budget = cfg.get("gate_name_budget", 20000)
            person_patterns, status = _person_patterns(text, mapping, budget=budget)
            if person_patterns:
                text, mapping = substitute(text, person_patterns, existing_mapping=mapping)
        except Exception as exc:
            status = f"error-{type(exc).__name__}"
    degraded = status not in ("ok", "off", "not-run")
    if degraded:
        from kage.privacy import _write_audit
        _write_audit(
            {
                "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
                "type": "gate_name_stage_unavailable",
                "status": status,
                "source": source,
            }
        )
    if stage_status is not None:
        # a degradation is sticky: three calls share one dict and the last is `context`, empty on
        # most turns -- without the rank check a "not-run" would erase a real failure
        prior = stage_status.get("name_detection")
        if prior is None or _stage_rank(status) >= _stage_rank(prior):
            stage_status["name_detection"] = status

    for ph in list(mapping):
        if ph in pre_keys:
            continue
        value = mapping[ph]
        prefix = ph[1:-1].rsplit("_", 1)[0]
        norm = _normalize(value)
        if prefix in _UN_ALLOWLISTABLE or prefix in _NEVER_QUEUED:
            continue
        elif norm in allow:
            text = text.replace(ph, value)
            del mapping[ph]
        elif norm in queued:
            continue
        else:
            append_queue({
                "id": uuid4().hex[:8],
                "value": value,
                "type": prefix,
                "placeholder": ph,
                "source": source,
                "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
                "status": "pending",
            })
            queued.add(norm)

    return text, mapping


def _queue_lock():
    path = _stores_dir() / "privacy_queue.lock"
    f = open(path, "a+")
    fcntl.flock(f.fileno(), fcntl.LOCK_EX)
    return f


def vault_queue_entry(entry_id: str) -> dict:
    with _queue_lock():
        entries = load_queue()
        entry = next((e for e in entries if e.get("id") == entry_id and e.get("status") == "pending"), None)
        if not entry:
            return {"ok": False, "error": "no pending entry with that id"}
        import re

        from kage.sensitive import add_pattern
        label = f"review-{entry['type'].lower()}"
        add_pattern(label, re.escape(entry["value"]))
        entry["status"] = "vaulted"
        save_queue(entries)
    return {"ok": True, "id": entry_id, "label": label}


def skip_queue_entry(entry_id: str) -> dict:
    with _queue_lock():
        entries = load_queue()
        entry = next((e for e in entries if e.get("id") == entry_id and e.get("status") == "pending"), None)
        if not entry:
            return {"ok": False, "error": "no pending entry with that id"}
        entry["status"] = "skipped"
        save_queue(entries)
    return {"ok": True, "id": entry_id}

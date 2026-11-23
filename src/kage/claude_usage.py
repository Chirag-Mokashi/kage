from __future__ import annotations

import fcntl
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from kage import runtime
from kage.privacy import _write_audit
from kage.warm import atomic_write_json

_CURSOR_VERSION = 1
_SYNTHETIC = "<synthetic>"
_90D = 90 * 24 * 3600  # seconds; records older than this fold into pre_90d


def _claude_dir() -> Path:
    return Path.home() / ".claude" / "projects"


def _cursor_path() -> Path:
    return runtime.config.home / "state" / "claude_usage_cursor.json"


def _lock_path() -> Path:
    return _cursor_path().with_suffix(".json.lock")


def _family(model: str) -> str:
    """Derive family from model name. sonnet/opus/haiku by substring; else other."""
    m = model.lower()
    if "sonnet" in m:
        return "sonnet"
    if "opus" in m:
        return "opus"
    if "haiku" in m:
        return "haiku"
    return "other"


def _empty_win() -> dict:
    return {"input": 0, "output": 0, "cache_creation": 0, "cache_read": 0, "requests": 0}


def _load_cursor() -> dict:
    """Load cursor file. Returns blank cursor on any error or version mismatch."""
    try:
        raw = json.loads(_cursor_path().read_text())
        if raw.get("version") != _CURSOR_VERSION:
            return {"version": _CURSOR_VERSION, "files": {}}
        return raw
    except Exception:
        return {"version": _CURSOR_VERSION, "files": {}}


def _save_cursor(cursor: dict) -> None:
    """Write cursor atomically via warm.py's atomic_write_json under an exclusive flock."""
    _cursor_path().parent.mkdir(parents=True, exist_ok=True)
    lock_path = _lock_path()
    lock_file = open(lock_path, "a")
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX)
        atomic_write_json(_cursor_path(), cursor)
    finally:
        fcntl.flock(lock_file, fcntl.LOCK_UN)
        lock_file.close()


def _scan_file(path: Path, cached: dict | None, now_ts: float) -> dict | None:
    """Return an updated cache entry for one .jsonl file.

    cached is the existing cursor entry for this file, or None.
    Returns a dict with keys: mtime_ns, size, offset, pre_90d, records.
    Returns None if the file has vanished.
    """
    try:
        stat = path.stat()
    except OSError:
        return None  # file vanished; caller drops entry

    mtime_ns = stat.st_mtime_ns
    size = stat.st_size

    if cached and cached["mtime_ns"] == mtime_ns and cached["size"] == size:
        return cached  # ponytail: mtime_ns+size cache; same-size same-ns overwrite is a false hit; acceptable on APFS (1ns mtime res)

    # Detect shrink or rotation (file got smaller) — full re-scan
    if cached and size < cached["size"]:
        cached = None

    records = list(cached["records"]) if cached else []
    pre_90d = dict(cached.get("pre_90d", {})) if cached else {}
    start_offset = cached["offset"] if cached else 0

    parse_error_emitted = False

    with open(path, "rb") as fh:
        fh.seek(start_offset)
        raw = fh.read()

    if not raw:
        return {"mtime_ns": mtime_ns, "size": size, "offset": start_offset, "pre_90d": pre_90d, "records": records}

    # Split on newlines.
    # raw.split(b"\n") on a newline-terminated file always produces a trailing
    # empty element (b"") — strip it first so we don't add a spurious +1 to the
    # offset. Then drop the last element if the file ends mid-line (partial write).
    lines = raw.split(b"\n")
    if lines and not lines[-1]:
        lines = lines[:-1]
    if raw and not raw.endswith(b"\n"):
        lines = lines[:-1]

    new_offset = start_offset
    for raw_line in lines:
        line = raw_line.strip()
        line_len = len(raw_line) + 1  # +1 for the consumed \n separator
        if not line:
            new_offset += line_len
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            if not parse_error_emitted:
                _write_audit({
                    "event": "claude_usage_parse_error",
                    "file": str(path),
                    "offset": new_offset,
                })
                parse_error_emitted = True
            new_offset += line_len
            continue

        # Only process records that have message.usage (assistant turns)
        usage = (d.get("message") or {}).get("usage")
        if not usage:
            new_offset += line_len
            continue

        # Timestamp is at TOP LEVEL, not inside message — e.g. "2026-06-15T09:19:16.197Z"
        ts_str = d.get("timestamp", "")
        try:
            ts_dt = datetime.fromisoformat(ts_str)
            ts_epoch = ts_dt.timestamp()
        except Exception:
            new_offset += line_len
            continue

        model = (d.get("message") or {}).get("model") or "unknown"

        record = {
            "ts": ts_epoch,
            "model": model,
            "input": usage.get("input_tokens", 0),
            "output": usage.get("output_tokens", 0),
            "cache_creation": usage.get("cache_creation_input_tokens", 0),
            "cache_read": usage.get("cache_read_input_tokens", 0),
        }
        records.append(record)
        new_offset += line_len

    # 90-day rollover: fold old records into pre_90d, remove from records list
    cutoff = now_ts - _90D
    keep = []
    for rec in records:
        if rec["ts"] < cutoff:
            mdl = rec["model"]
            if mdl not in pre_90d:
                pre_90d[mdl] = {"input": 0, "output": 0, "cache_creation": 0, "cache_read": 0, "requests": 0}
            pre_90d[mdl]["input"] += rec["input"]
            pre_90d[mdl]["output"] += rec["output"]
            pre_90d[mdl]["cache_creation"] += rec["cache_creation"]
            pre_90d[mdl]["cache_read"] += rec["cache_read"]
            pre_90d[mdl]["requests"] += 1
        else:
            keep.append(rec)
    records = keep

    return {
        "mtime_ns": mtime_ns,
        "size": size,
        "offset": new_offset,
        "pre_90d": pre_90d,
        "records": records,
    }


def get_claude_usage(now: datetime | None = None) -> dict:
    """Sum message.usage across ~/.claude/projects/*/*.jsonl for four windows:
    five_hour (rolling), day, week, total. Returns a dict with available=False
    if no transcripts directory exists."""
    claude_dir = _claude_dir()
    if not claude_dir.exists():
        return {"available": False, "reason": "claude code not installed"}

    if now is None:
        now = datetime.now(UTC)
    now_ts = now.timestamp()

    five_hour_cutoff = now_ts - 5 * 3600
    day_cutoff = now_ts - 86400
    week_cutoff = now_ts - 7 * 86400

    cursor = _load_cursor()
    files_cache = cursor.get("files", {})

    jsonl_files = sorted(claude_dir.glob("**/*.jsonl"))
    if not jsonl_files:
        return {"available": False, "reason": "no transcript files found"}

    updated = False
    new_files_cache = {}

    windows = {
        "five_hour": _empty_win(),
        "day": _empty_win(),
        "week": _empty_win(),
        "total": _empty_win(),
    }
    by_model: dict[str, dict] = {}
    last_message_at: float | None = None

    for jpath in jsonl_files:
        path_key = str(jpath)
        cached = files_cache.get(path_key)
        entry = _scan_file(jpath, cached, now_ts)
        if entry is None:
            updated = True
            continue
        if entry is not cached:
            updated = True
        new_files_cache[path_key] = entry

        for mdl, agg in entry.get("pre_90d", {}).items():
            if mdl == _SYNTHETIC:
                continue
            fam = _family(mdl)
            if mdl not in by_model:
                by_model[mdl] = {**_empty_win(), "family": fam}
            by_model[mdl]["input"] += agg["input"]
            by_model[mdl]["output"] += agg["output"]
            by_model[mdl]["cache_creation"] += agg["cache_creation"]
            by_model[mdl]["cache_read"] += agg["cache_read"]
            by_model[mdl]["requests"] += agg["requests"]
            for k in ("input", "output", "cache_creation", "cache_read", "requests"):
                windows["total"][k] += agg[k]

        for rec in entry.get("records", []):
            ts = rec["ts"]
            mdl = rec["model"]
            if mdl == _SYNTHETIC:
                continue
            fam = _family(mdl)
            if mdl not in by_model:
                by_model[mdl] = {**_empty_win(), "family": fam}

            in_week = ts >= week_cutoff
            in_day = ts >= day_cutoff
            in_five_hour = ts >= five_hour_cutoff

            for win_name, in_win in (("total", True), ("week", in_week), ("day", in_day), ("five_hour", in_five_hour)):
                if not in_win:
                    continue
                windows[win_name]["input"] += rec["input"]
                windows[win_name]["output"] += rec["output"]
                windows[win_name]["cache_creation"] += rec["cache_creation"]
                windows[win_name]["cache_read"] += rec["cache_read"]
                windows[win_name]["requests"] += 1

            by_model[mdl]["input"] += rec["input"]
            by_model[mdl]["output"] += rec["output"]
            by_model[mdl]["cache_creation"] += rec["cache_creation"]
            by_model[mdl]["cache_read"] += rec["cache_read"]
            by_model[mdl]["requests"] += 1

            if last_message_at is None or ts > last_message_at:
                last_message_at = ts

    families: dict[str, dict] = {}
    for mdl, stats in by_model.items():
        fam = stats["family"]
        if fam not in families:
            families[fam] = _empty_win()
        for k in ("input", "output", "cache_creation", "cache_read", "requests"):
            families[fam][k] += stats[k]

    if updated:
        cursor["files"] = new_files_cache
        _save_cursor(cursor)

    cursor_bytes = 0
    try:
        cursor_bytes = _cursor_path().stat().st_size
    except OSError:
        pass

    last_at_str = None
    if last_message_at is not None:
        last_at_str = datetime.fromtimestamp(last_message_at, tz=UTC).astimezone().isoformat(timespec="seconds")

    return {
        "available": True,
        "windows": windows,
        "by_model": by_model,
        "families": families,
        "last_message_at": last_at_str,
        "transcript_count": len(jsonl_files),
        "cursor_bytes": cursor_bytes,
    }


def get_active_model() -> dict:
    """
    Reads ground truth from transcripts rather than trusting a model's self-report.
    """
    dir_path = _claude_dir()
    if not dir_path.exists():
        return {"model": "unknown", "family": "unknown", "ts": None, "age_seconds": None}

    session_id = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    latest_file = None
    try:
        if session_id:
            for sub_dir in dir_path.iterdir():
                if sub_dir.is_dir():
                    candidate = sub_dir / (session_id + ".jsonl")
                    if candidate.exists():
                        latest_file = candidate
                        break
        if not latest_file:
            latest_time = None
            for sub_dir in dir_path.iterdir():
                if sub_dir.is_dir():
                    for file in sub_dir.glob("*.jsonl"):
                        mtime = file.stat().st_mtime
                        if mtime > (latest_time or 0):
                            latest_time = mtime
                            latest_file = file
    except OSError:
        return {"model": "unknown", "family": "unknown", "ts": None, "age_seconds": None}

    if not latest_file:
        return {"model": "unknown", "family": "unknown", "ts": None, "age_seconds": None}

    # ponytail: 16 MB cap on the backward scan -- transcripts here reach 750 MB, so an unbounded read is not acceptable; each retry re-reads the smaller tail it already parsed. Upgrade path: scan backward in fixed-size chunks and stop at the first model line.
    for window in (262144, 1048576, 4194304, 16777216):
        try:
            with latest_file.open("rb") as f:
                f.seek(0, 2)
                file_size = f.tell()
                chunk_size = min(window, file_size)
                seek_was_nonzero = file_size > chunk_size
                f.seek(max(file_size - chunk_size, 0))
                chunk = f.read()
        except Exception:
            return {"model": "unknown", "family": "unknown", "ts": None, "age_seconds": None}

        try:
            chunk_text = chunk.decode("utf-8", errors="ignore")
        except Exception:
            return {"model": "unknown", "family": "unknown", "ts": None, "age_seconds": None}

        lines = chunk_text.splitlines()
        if seek_was_nonzero:
            if len(lines) > 1:
                lines = lines[1:]
            else:
                lines = []

        for line in reversed(lines):
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue

            message = data.get("message", {})
            model = (message.get("model", "") if isinstance(message, dict) else "").strip()
            if not model or model == _SYNTHETIC:
                continue

            timestamp = data.get("timestamp")
            try:
                ts = datetime.fromisoformat(timestamp) if timestamp else None
            except (ValueError, TypeError):
                ts = None

            if ts:
                now = datetime.now(UTC)
                epoch_now = now.timestamp()
                epoch_ts = ts.timestamp()
                age_seconds = max(0, round(epoch_now - epoch_ts, 1))
            else:
                epoch_ts = None
                age_seconds = None

            return {
                "model": model,
                "family": _family(model),
                "ts": epoch_ts,
                "age_seconds": age_seconds,
            }

        if not seek_was_nonzero:
            break

    return {"model": "unknown", "family": "unknown", "ts": None, "age_seconds": None}
def get_correction_rates(min_requests: int = 20) -> dict:
    """
    Compute correction rates for each cloud model.
    """
    usage = get_claude_usage()
    by_model = usage.get("by_model", {})
    request_counts = {
        model: data["requests"]
        for model, data in by_model.items()
        if model != _SYNTHETIC
    }
    correction_counts = {}

    conn = runtime.store.connect()
    try:
        rows = conn.execute("SELECT m.content_path FROM memories m JOIN memory_projects mp ON mp.mem_id = m.id WHERE mp.project = ?", ("kage-corrections",)).fetchall()
    finally:
        conn.close()

    for (content_path,) in rows:
        try:
            text = (runtime.config.home / content_path).read_text(encoding="utf-8")
        except Exception:
            continue

        cloud_model_line = next((line for line in text.splitlines() if line.startswith("cloud_model:")), None)
        if cloud_model_line is None:
            continue

        model_name = cloud_model_line.split("cloud_model:", 1)[1].strip()
        if "CLOUD:" not in text:
            continue

        if model_name not in correction_counts:
            correction_counts[model_name] = 0
        correction_counts[model_name] += 1

    result = {}
    for model in set(request_counts.keys()).union(set(correction_counts.keys())):
        corrections = correction_counts.get(model, 0)
        requests = request_counts.get(model, 0)
        family = by_model.get(model, {}).get("family", "unknown")

        if requests < min_requests or requests == 0:
            rate = "insufficient_data"
        else:
            rate = corrections / requests

        result[model] = {
            "requests": requests,
            "corrections": corrections,
            "family": family,
            "rate": rate,
        }

    return result

#!/usr/bin/env python3
"""Cycle 67 Slice C: backfill `cloud_model` frontmatter onto pre-existing
kage-corrections notes by nearest-in-time match against Claude Code transcripts.

Dry-run by default -- see main() at the bottom. Never re-stamps a note Slice B
already stamped live. Notes older than the earliest surviving transcript record
are reported as permanently unattributable, never guessed at.
"""
import argparse
import bisect
import json
from datetime import datetime
from pathlib import Path


def build_transcript_index() -> list[tuple[float, str]]:
    """Scan Claude Code transcripts and build a time-sorted index of (epoch_timestamp, model_name) pairs."""
    dir_path = Path.home() / ".claude" / "projects"
    if not dir_path.exists():
        return []
    result = []
    for sub_dir in dir_path.iterdir():
        if not sub_dir.is_dir():
            continue
        for file_path in sub_dir.glob("*.jsonl"):
            try:
                with file_path.open("r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        try:
                            data = json.loads(line)
                            timestamp_str = data.get("timestamp")
                            if not timestamp_str:
                                continue
                            message = data.get("message", {})
                            model = message.get("model", "") if isinstance(message, dict) else ""
                            if not model or model == "<synthetic>":
                                continue
                            if timestamp_str.endswith("Z"):
                                timestamp_str = timestamp_str[:-1] + "+00:00"
                            dt = datetime.fromisoformat(timestamp_str)
                            epoch = dt.timestamp()
                            result.append((epoch, model))
                        except Exception:
                            continue
            except Exception:
                continue
    result.sort()
    return result


def load_correction_notes() -> list[dict]:
    """Find correction-log notes and extract metadata to decide backfilling."""
    dir_path = Path.home() / ".kage" / "memory"
    if not dir_path.exists():
        return []
    result = []
    for file_path in dir_path.glob("*.md"):
        try:
            text = file_path.read_text()
            if "project: kage-corrections" not in text:
                continue
            created_at = ""
            has_cloud_model = False
            for line in text.splitlines():
                if line.startswith("created_at:"):
                    created_at = line[len("created_at:"):].lstrip()
                    break
            if not created_at:
                continue
            if "cloud_model:" in text:
                has_cloud_model = True
            result.append({
                "path": file_path,
                "id": file_path.stem,
                "created_at": created_at,
                "has_cloud_model": has_cloud_model
            })
        except Exception:
            continue
    return result


def attribute_notes(index: list[tuple[float, str]], notes: list[dict]) -> list[dict]:
    """
    Process each note to determine if it should be attributed to a model, skipped, or marked unattributable.
    """
    epochs = [entry[0] for entry in index]
    result = []
    for note in notes:
        if note["has_cloud_model"]:
            result.append({
                "id": note["id"],
                "path": note["path"],
                "action": "skip_already_stamped",
                "model": None,
                "distance_seconds": None
            })
            continue
        try:
            created_at = note["created_at"]
            if created_at.endswith("Z"):
                created_at = created_at[:-1] + "+00:00"
            note_epoch = datetime.fromisoformat(created_at).timestamp()
        except Exception:
            result.append({
                "id": note["id"],
                "path": note["path"],
                "action": "unattributable",
                "model": None,
                "distance_seconds": None
            })
            continue
        if not index or note_epoch < index[0][0]:
            result.append({
                "id": note["id"],
                "path": note["path"],
                "action": "unattributable",
                "model": None,
                "distance_seconds": None
            })
            continue
        pos = bisect.bisect_left(epochs, note_epoch)
        candidates = []
        if pos < len(epochs):
            candidates.append((epochs[pos], index[pos][1]))
        if pos > 0:
            candidates.append((epochs[pos - 1], index[pos - 1][1]))
        if not candidates:
            result.append({
                "id": note["id"],
                "path": note["path"],
                "action": "unattributable",
                "model": None,
                "distance_seconds": None
            })
            continue
        closest = min(candidates, key=lambda x: abs(x[0] - note_epoch))
        result.append({
            "id": note["id"],
            "path": note["path"],
            "action": "attribute",
            "model": closest[1],
            "distance_seconds": abs(closest[0] - note_epoch)
        })
    return result

def format_report(actions: list[dict]) -> str:
    """Format the report from the list of actions."""
    lines = []
    counts = {"attribute": 0, "unattributable": 0, "skip_already_stamped": 0}
    for action in actions:
        line = f"{action['id']} {action['action']}"
        if action["action"] == "attribute":
            line += f" {action['model']} {action['distance_seconds']:.1f}s"
        else:
            line += " -"
        lines.append(line)
        counts[action["action"]] += 1
    lines.append("")
    lines.append(f"attribute={counts['attribute']} unattributable={counts['unattributable']} skip_already_stamped={counts['skip_already_stamped']}")
    return "\n".join(lines)


def apply_backfill(actions: list[dict]) -> int:
    """Apply backfill to the files based on the actions list."""
    count = 0
    for action in actions:
        if action["action"] != "attribute":
            continue
        path = action["path"]
        try:
            with open(path, "r", encoding="utf-8") as file:
                text = file.read()
        except Exception:
            continue
        lines = text.splitlines(keepends=True)
        found = False
        for i, line in enumerate(lines):
            if line.strip() == "identities:":
                lines.insert(i, f"cloud_model: {action['model']}\n")
                found = True
                break
        if found:
            with open(path, "w", encoding="utf-8") as file:
                file.write("".join(lines))
            count += 1
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Backfills cloud_model onto historical kage-corrections notes.")
    parser.add_argument("--apply", action="store_true", help="Without this flag, the script only previews what it would do and changes nothing.")
    args = parser.parse_args()
    index = build_transcript_index()
    notes = load_correction_notes()
    actions = attribute_notes(index, notes)
    report = format_report(actions)
    print(report)
    if args.apply:
        patched = apply_backfill(actions)
        print(f"Patched {patched} note(s).")
    else:
        print("Dry run only -- pass --apply to write these changes.")

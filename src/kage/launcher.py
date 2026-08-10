from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
import time
from pathlib import Path

from kage import identity as _identity
from kage import runtime

ANTIGRAVITY_USER_DIR = Path.home() / "Library" / "Application Support" / "Antigravity IDE" / "User"
PROFILE_CREATE_TIMEOUT_S = 5.0
PROFILE_POLL_INTERVAL_S = 0.25

def _registry_path() -> Path:
    return runtime.config.home / "launcher.json"

def load_registry() -> dict:
    try:
        with open(_registry_path(), "r") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"workspaces": {}, "profiles": {}}
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Launcher registry is corrupt: {e}. File path: {_registry_path()}")

def save_registry(data: dict) -> None:
    p = _registry_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    os.replace(tmp, p)
    runtime._chmod600(p)

def _read_kage_marker(folder: Path) -> dict:
    marker_path = folder / ".kage"
    if not marker_path.exists():
        return {}
    result = {}
    with open(marker_path, "r") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith("identity="):
                result["identity"] = line[len("identity="):].strip()
            elif line.startswith("project="):
                result["project"] = line[len("project="):].strip()
    return result

def _default_prompt_identity_project() -> tuple[str, str]:
    identities = _identity.load_identities()["identities"]
    known_labels = [identity["label"] for identity in identities]
    print("No kage binding found for this folder.")
    if known_labels:
        print(f"Known identities: {', '.join(known_labels)}")
    else:
        print("(none registered)")
    while True:
        identity_input = input("Identity: ").strip()
        if known_labels and identity_input not in known_labels:
            print(f"Unknown identity '{identity_input}' -- known identities: {', '.join(known_labels)}. Create it first via `kage identity add`.")
            continue
        break
    project_input = input("Project: ").strip()
    return (identity_input, project_input)

def _default_confirm(message: str) -> bool:
    return input(f"{message} [y/N]: ").strip().lower() in ("y", "yes")

def resolve_workspace(folder: Path, arg_identity: str | None, arg_project: str | None, prompt_identity_project=_default_prompt_identity_project, confirm_rebind=_default_confirm) -> tuple[str, str]:
    key = str(folder.resolve())
    registry = load_registry()
    existing = registry["workspaces"].get(key)
    if (
        arg_identity is not None
        and existing is not None
        and (existing["identity"] != arg_identity or (arg_project is not None and existing.get("project") != arg_project))
        and not confirm_rebind(f"Folder {folder} is currently bound to {existing}. Re-bind to identity={arg_identity!r}, project={arg_project!r}?")
    ):
        raise RuntimeError(f"Rebind declined for folder {folder}.")
    identity = arg_identity if arg_identity is not None else (existing.get("identity") if existing else None)
    project = arg_project if arg_project is not None else (existing.get("project") if existing else None)
    # marker check applies per-axis, independent of which axis an explicit flag resolved --
    # e.g. --identity alone must still let project fall through to the .kage marker.
    if identity is None or project is None:
        marker = _read_kage_marker(folder)
        if identity is None:
            identity = marker.get("identity")
        if project is None:
            project = marker.get("project")
    if identity is None or project is None:
        resolved_identity, resolved_project = prompt_identity_project()
        identity = identity or resolved_identity
        project = project or resolved_project
    registry["workspaces"][key] = {"identity": identity, "project": project}
    save_registry(registry)
    return (identity, project)


def _read_storage_profiles() -> list[dict]:
    path = ANTIGRAVITY_USER_DIR / "globalStorage" / "storage.json"
    try:
        with open(path, "r") as f:
            data = json.load(f)
    except FileNotFoundError:
        return []
    return data.get("userDataProfiles", [])

def resolve_profile(identity: str, project: str) -> tuple[str, str, bool]:
    profile_name = f"kage.{identity}.{project}"
    registry = load_registry()
    entry = registry["profiles"].get(profile_name)
    if entry is not None:
        profile_dir = ANTIGRAVITY_USER_DIR / "profiles" / entry["antigravity_hash"]
        if profile_dir.is_dir():
            return (profile_name, entry["antigravity_hash"], False)
    # Creation logic
    subprocess.run(["antigravity-ide", "-n", "--profile", profile_name], check=True)
    start_time = time.time()
    while time.time() - start_time < PROFILE_CREATE_TIMEOUT_S:
        profiles = _read_storage_profiles()
        for p in profiles:
            if p["name"] == profile_name:
                antigravity_hash = p["location"]
                registry = load_registry()
                registry["profiles"][profile_name] = {
                    "antigravity_hash": antigravity_hash,
                    "created": dt.date.today().isoformat(),
                }
                save_registry(registry)
                return (profile_name, antigravity_hash, True)
        time.sleep(PROFILE_POLL_INTERVAL_S)
    raise RuntimeError(f"Antigravity did not create profile {profile_name} within {PROFILE_CREATE_TIMEOUT_S} seconds")

def kage_repo_dir() -> Path:
    return Path(__file__).resolve().parents[2]

def _mcp_server_args(identity: str, project: str) -> list[str]:
    return [
        "--directory",
        str(kage_repo_dir()),
        "run",
        "kage",
        "mcp",
        "serve",
        "--identity",
        identity,
        "--project",
        project,
    ]

def preseed_profile_settings(antigravity_hash: str, identity: str, project: str) -> None:
    settings_path = ANTIGRAVITY_USER_DIR / "profiles" / antigravity_hash / "settings.json"
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings = {
        "security.workspace.trust.enabled": False,
        "workbench.startupEditor": "none",
        "workbench.welcomePage.walkthroughs.openOnInstall": False,
        "mcp.servers": {
            "kage": {
                "type": "stdio",
                "command": "uv",
                "args": _mcp_server_args(identity, project),
            }
        },
    }
    settings_path.write_text(json.dumps(settings, indent=2))

def write_repo_mcp_json(folder: Path, identity: str, project: str, confirm_overwrite=_default_confirm) -> None:
    path = folder / ".mcp.json"
    desired_entry = {"type": "stdio", "command": "uv", "args": _mcp_server_args(identity, project)}
    if path.exists():
        try:
            with open(path, "r") as f:
                existing = json.load(f)
        except json.JSONDecodeError as e:
            raise RuntimeError(f"{path} exists but is not valid JSON: {e}") from e
        existing.setdefault("mcpServers", {})
        if (
            "kage" in existing["mcpServers"]
            and existing["mcpServers"]["kage"] != desired_entry
            and not confirm_overwrite(f"{path} already has a different 'kage' MCP entry. Overwrite it?")
        ):
            return
        existing["mcpServers"]["kage"] = desired_entry
        path.write_text(json.dumps(existing, indent=2))
    else:
        path.write_text(json.dumps({"mcpServers": {"kage": desired_entry}}, indent=2))

def launch_workspace(profile_name: str, folder: Path) -> None:
    subprocess.run(["antigravity-ide", "-n", "--profile", profile_name, str(folder)], check=True)

def run(folder: Path, arg_identity: str | None, arg_project: str | None) -> None:
    identity, project = resolve_workspace(folder, arg_identity, arg_project)
    profile_name, antigravity_hash, created_new = resolve_profile(identity, project)
    if created_new:
        preseed_profile_settings(antigravity_hash, identity, project)
    write_repo_mcp_json(folder, identity, project)
    launch_workspace(profile_name, folder)

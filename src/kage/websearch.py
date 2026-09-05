"""websearch arm support -- SearXNG settings + launchd lifecycle (Cycle 33).

Native, no Docker: SearXNG runs via the SimpleXNG package (`uv tool install
simplexng`), a single Python process; kage manages only its settings.yml
JSON-format patch and a launchd LaunchAgent, mirroring monitor.py's plist
pattern. kage does not import SearXNG/SimpleXNG (AGPL-3.0) -- reached only
over HTTP, same arm's-length boundary as Odysseus.
"""

from __future__ import annotations

import json
import re
import urllib.parse
from pathlib import Path

from kage import http as _http

DEFAULT_URL = "http://127.0.0.1:8888"
SETTINGS_PATH = Path.home() / ".config" / "simplexng" / "simplexng_settings.yml"


def ensure_json_format(settings_path: Path = SETTINGS_PATH) -> bool:
    """Patch SearXNG's settings.yml to allow JSON search output (SimpleXNG's
    default template only enables html). Plain string patch, not a YAML
    round-trip -- avoids a new PyYAML dependency for one line. Idempotent;
    returns True if a change was made, False if json was already present.
    Raises RuntimeError if the file doesn't have the expected shape rather
    than silently doing nothing."""
    text = settings_path.read_text()
    if re.search(r'^\s*-\s*json\s*$', text, re.MULTILINE):
        return False
    marker = 'formats:\n  - html\n'
    if marker not in text:
        raise RuntimeError(f'Unexpected settings.yml format at {settings_path} -- edit manually')
    settings_path.write_text(text.replace(marker, marker + '  - json\n', 1))
    return True


def ensure_localhost_bind(settings_path: Path = SETTINGS_PATH) -> None:
    """Refuse to install a persistent LaunchAgent for a SearXNG instance that
    isn't bound to 127.0.0.1. Cold review (Cycle 33): kage's install previously
    just assumed SimpleXNG's own default bind address rather than verifying it
    -- a bare assumption on an external, unpinned dependency's default for a
    real security property (no public network exposure). Raises RuntimeError
    rather than silently installing against an unexpected bind address."""
    text = settings_path.read_text()
    if not re.search(r'^\s*bind_address:\s*127\.0\.0\.1\s*$', text, re.MULTILINE):
        raise RuntimeError(
            f'{settings_path} is not bound to 127.0.0.1 -- refusing to install a '
            f'persistent LaunchAgent. Check server.bind_address in the settings file.'
        )


def generate_websearch_plist(simplexng_path: str, home: str) -> str:
    # ponytail: no --settings flag -- verified live (2026-07-12) that passing it
    # explicitly makes SimpleXNG re-validate against its own template defaults
    # (rejects the real secret_key as the placeholder "ultrasecretkey"); bare
    # invocation correctly resolves ~/.config/simplexng/simplexng_settings.yml
    # on its own, which is what we actually want.
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>dev.kage.websearch</string>
  <key>ProgramArguments</key>
  <array>
    <string>{simplexng_path}</string>
  </array>
  <key>KeepAlive</key><true/>
  <key>EnvironmentVariables</key>
  <dict>
    <key>HOME</key><string>{home}</string>
  </dict>
  <key>StandardOutPath</key><string>{home}/.kage/logs/websearch.log</string>
  <key>StandardErrorPath</key><string>{home}/.kage/logs/websearch.err</string>
</dict></plist>"""

def check_functional(base_url: str, timeout: float = 10.0) -> bool:
    url = f"{base_url}/search?q={urllib.parse.quote_plus('test')}&format=json"
    try:
        response = _http._get(url, timeout=int(timeout))
        data = json.loads(response)
        results = data.get('results') or []
        answers = data.get('answers') or []
        infoboxes = data.get('infoboxes') or []
        return bool(results or answers or infoboxes)
    except Exception:
        return False

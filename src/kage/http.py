"""Shared low-level HTTP helper (Cycle 12 Slice 1).

One urllib POST helper used by the cloud, embed, and Ollama paths. Kept as a
single function so the User-Agent fix lives in exactly one place (not duplicated
into each seam). cli.py's own internal callers and mcp_server.py call this
directly as `_http._post_json` (cli._post_json retired, Cycle 38 Phase 1 Step 4).
"""

from __future__ import annotations

import json
import urllib.request


def _post_json(url: str, payload: dict, headers: dict | None = None, timeout: int = 120) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "kage/0.42", **(headers or {})},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def _get(url: str, headers: dict | None = None, timeout: int = 30) -> str:
    """GET sibling of _post_json — returns decoded body text. Same UA-centralization rationale."""
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "kage/0.42", **(headers or {})},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode()

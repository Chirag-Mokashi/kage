"""Shared low-level HTTP helper (Cycle 12 Slice 1).

One urllib POST helper used by the cloud, embed, and Ollama paths. Kept as a
single function so the User-Agent fix lives in exactly one place (not duplicated
into each seam). cli.py's own internal callers and mcp_server.py call this
directly as `_http._post_json` (cli._post_json retired, Cycle 38 Phase 1 Step 4).
"""

from __future__ import annotations

import json
import urllib.request
from urllib.parse import urlparse


class _NoCredentialRedirect(urllib.request.HTTPRedirectHandler):
    """Redirect handler that drops credential headers when the origin changes."""
    # ponytail: this only protects callers that go through this module, and the standard library's own default would otherwise forward the credential to any host; any change of scheme, host or port drops the credential, including a change from the plain scheme to the secure one on the same host, which is deliberate rather than an oversight; verify with a local two-server redirect test, not reasoning about the library

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        result = None
        try:
            result = super().redirect_request(req, fp, code, msg, headers, newurl)
        except Exception:
            return None
        if result is None:
            return None

        original_url = req.get_full_url()
        new_url = newurl

        origin_unchanged = False
        try:
            original_parsed = urlparse(original_url)
            new_parsed = urlparse(new_url)
            original_host = original_parsed.hostname
            original_port = original_parsed.port
            original_scheme = original_parsed.scheme
            new_host = new_parsed.hostname
            new_port = new_parsed.port
            new_scheme = new_parsed.scheme

            if original_host is not None and new_host is not None:
                original_host = original_host.lower()
                new_host = new_host.lower()
                original_port = original_port or (80 if original_scheme == "http" else 443)
                new_port = new_port or (80 if new_scheme == "http" else 443)
                origin_unchanged = (original_host == new_host and original_port == new_port and original_scheme == new_scheme)
        except Exception:
            pass

        if not origin_unchanged:
            credential_headers = {"authorization", "proxy-authorization", "cookie"}
            for mapping in (result.headers, result.unredirected_hdrs):
                keys = list(mapping.keys())
                for key in keys:
                    lower_key = key.lower()
                    if lower_key in credential_headers:
                        del mapping[key]

        return result





_OPENER = urllib.request.build_opener(_NoCredentialRedirect())


def _usable_token(value: str | None) -> str | None:
    """Return a token only if it contains no control characters, else None."""
    # ponytail: http.client only rejects a newline that is not followed by a space or tab, so a folded newline and a null byte both pass its own check; this guard is deliberately stricter and rejects every control character, because a folded newline is a header-injection vector rather than merely a crash; it deliberately does NOT judge whether a value looks like a real credential, since a short key is safe to send and only unhelpful to redact, which is the other function problem; the ceiling is a sanity bound on a stored blob rather than a known format rule
    if not isinstance(value, str):
        return None
    if not value:
        return None
    if len(value) > 8192:
        return None
    if any(ord(c) < ord(" ") or ord(c) == 0x7f for c in value):
        return None
    return value


def _post_json(url: str, payload: dict, headers: dict | None = None, timeout: int = 120) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "kage/0.42", **(headers or {})},
        method="POST",
    )
    with _OPENER.open(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def _get(url: str, headers: dict | None = None, timeout: int = 30) -> str:
    """GET sibling of _post_json — returns decoded body text. Same UA-centralization rationale."""
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "kage/0.42", **(headers or {})},
        method="GET",
    )
    with _OPENER.open(req, timeout=timeout) as resp:
        return resp.read().decode()

from __future__ import annotations

from kage import runtime


def serve() -> None:
    """Start the local OpenAI-compatible chat endpoint (kage's face). Localhost-only, token-gated."""
    from kage import cli as _cli
    _cli._require_init()
    from kage import serve as _serve
    _serve.run(runtime.config.data)

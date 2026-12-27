"""Load kage's real modules against a throwaway KAGE_HOME, without the typer CLI.

kage.retrieval / kage.notes / kage.index reach back into kage.cli for three one-line
helpers (_embed, _get_chroma, _chunk_note). Importing the full CLI pulls in typer, mcp,
google-adk and macOS frameworks, so this registers a tiny stand-in module whose three
functions are copied verbatim from src/kage/cli/__init__.py (kage v0.76.0). Everything
else -- gate, regexes, substitution, chunking, FTS5 SQL, Chroma query, RRF fusion -- is
kage's own code, imported unchanged.

Usage: home = setup(kage_src, home_dir, config={...}); then import kage modules.
"""
from __future__ import annotations

import json
import os
import sys
import types
from pathlib import Path


def setup(kage_src: str | Path, home: str | Path, config: dict | None = None) -> Path:
    home = Path(home)
    os.environ["KAGE_HOME"] = str(home)
    for d in (home, home / "memory", home / "indexes", home / "chroma"):
        d.mkdir(parents=True, exist_ok=True)
    cfg = {"version": "0.1.0", "memory_dir": "memory", "db_path": "indexes/kage.db",
           "embeddings": True, "embed_model": "nomic-embed-text"}
    cfg.update(config or {})
    (home / "config.json").write_text(json.dumps(cfg, indent=2))
    sys.path.insert(0, str(kage_src))

    from kage import runtime
    runtime.reset()
    runtime.store.init_schema()

    from kage.chunk import _chunk_note
    stub = types.ModuleType("kage.cli")

    def _embed(text: str) -> list[float]:  # verbatim from kage/cli/__init__.py
        return runtime.embed.embed(text, runtime.config.data)

    def _get_chroma():  # verbatim from kage/cli/__init__.py
        cfg = runtime.config.data
        return runtime.vector.collection(runtime.config.chroma_dir, cfg.get("embed_model", "nomic-embed-text"))

    from kage.embed import OllamaUnavailable
    stub._embed = _embed
    stub._get_chroma = _get_chroma
    stub._chunk_note = _chunk_note
    stub.OllamaUnavailable = OllamaUnavailable
    sys.modules["kage.cli"] = stub
    import kage
    kage.cli = stub
    return home

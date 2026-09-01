from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path

import typer

from kage import runtime


def init() -> None:
    """Set up ~/.kage/ (config, memory store, index). Safe to re-run."""
    from kage import cli as _cli
    typer.echo("kage init — setting up your local context store\n")

    created: list[Path] = []
    existed: list[Path] = []

    for d in (runtime.config.home, runtime.config.memory_dir, runtime.config.index_dir, runtime.config.chroma_dir):
        if d.exists():
            existed.append(d)
        else:
            d.mkdir(parents=True, exist_ok=True)
            created.append(d)

    if runtime.config.config_path.exists():
        existed.append(runtime.config.config_path)
    else:
        runtime.config.config_path.write_text(
            json.dumps(
                {
                    "version": "0.1.0",
                    "created_at": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                    "memory_dir": "memory",
                    "db_path": "indexes/kage.db",
                    "embeddings": True,
                    "embed_model": "nomic-embed-text",
                },
                indent=2,
            )
            + "\n"
        )
        created.append(runtime.config.config_path)

    db_is_new = not runtime.config.db_path.exists()
    runtime.store.init_schema()
    (created if db_is_new else existed).append(runtime.config.db_path)

    for p in created:
        typer.echo(f"  ✓ created   {_cli._disp(p)}   (local)")
    for p in existed:
        typer.echo(f"  • exists    {_cli._disp(p)}")

    typer.echo(
        f"\n✓ kage is ready. Everything lives in {_cli._disp(runtime.config.home)} — "
        "100% on your Mac, nothing has left it."
    )
    typer.echo('  next:  kage remember "..."   ·   kage recall "..."   ·   kage status')

from __future__ import annotations

import json
import shutil

import typer

from kage import runtime
from kage.cloud import DEFAULT_PROVIDERS
from kage.context import _read_active, _resolve_cli_client, _resolve_context


def status(
    audit: bool = typer.Option(False, "--audit", help="Show last N dispatch records from the audit log."),
    audit_n: int = typer.Option(10, "--n", help="Number of audit records to show (with --audit)."),
) -> None:
    """Show what kage holds and where it lives."""
    from kage import cli as _cli
    _cli._require_init()

    _audit_path = runtime.config.home / "audit.jsonl"
    if audit:
        if not _audit_path.exists():
            typer.echo(f"  no audit log yet — {_cli._disp(_audit_path)}")
            return
        try:
            lines = _audit_path.read_text().strip().splitlines()
            records = [json.loads(line) for line in lines if line.strip()]
            last = records[-audit_n:]
            typer.echo(f"\n  Audit log ({len(last)} of {len(records)} record(s)):\n")
            for r in last:
                ts = r.get("ts", "")[:16].replace("T", " ")
                prov = r.get("provider", "?")
                retrieved = r.get("notes_retrieved", 0)
                wh = r.get("notes_withheld", 0)
                outcome = r.get("outcome", "?")
                typer.echo(
                    f"    {ts}  {prov:<12}  {retrieved} retrieved  {wh} withheld  [{outcome}]"
                )
            typer.echo("")
        except (OSError, ValueError):
            typer.echo("  ⚠ audit log unreadable")
        return

    conn = runtime.store.connect()
    try:
        total = conn.execute("SELECT count(*) FROM memories").fetchone()[0]
        local_only_total = conn.execute(
            "SELECT count(*) FROM memories WHERE local_only = 1"
        ).fetchone()[0]
        by_proj = conn.execute(
            "SELECT COALESCE(project, '(no project)') AS p, count(*) AS c "
            "FROM memories GROUP BY p ORDER BY c DESC, p"
        ).fetchall()
    finally:
        conn.close()

    try:
        version = json.loads(runtime.config.config_path.read_text()).get("version", "?")
    except (OSError, ValueError):
        version = "?"
    db_kb = runtime.config.db_path.stat().st_size / 1024 if runtime.config.db_path.exists() else 0.0
    lo_suffix = f"  ({local_only_total} local-only)" if local_only_total else ""

    _ac_identity, _ac_project, _ac_source = _resolve_context(None, None)
    _ac_display = f"{_ac_identity}" + (f"/{_ac_project}" if _ac_project else "")
    _client_label, _client_is_remote = _resolve_cli_client()

    typer.echo("\nkage status")
    typer.echo(f"  context  {_ac_display}  [{_ac_source}]")
    typer.echo(f"  client   {_client_label}")
    _active_raw = _read_active()
    _inf_total = _active_raw.get("_project_inference_total", 0)
    if _inf_total > 0:
        _inf_misses = _active_raw.get("_project_inference_misses", 0)
        _hit_rate = round(100 * (_inf_total - _inf_misses) / _inf_total)
        typer.echo(
            f"  3a       {_hit_rate}% project-inference hit-rate  "
            f"({_inf_total - _inf_misses}/{_inf_total} kept)"
        )
    typer.echo(f"  store    {_cli._disp(runtime.config.home)}   (config v{version})")
    typer.echo(f"  memory   {total} note(s) across {len(by_proj)} project(s){lo_suffix}")
    for p, c in by_proj:
        typer.echo(f"             {c:>4}  {p}")
    typer.echo(f"  index    {_cli._disp(runtime.config.db_path)}   ({db_kb:.0f} KB)")
    _cfg = runtime.config.data
    provider_name = _cfg.get("cloud_provider", "claude")
    _default_pcfg = DEFAULT_PROVIDERS.get(provider_name, {})
    _user_pcfg = _cfg.get("providers", {}).get(provider_name, {})
    _pcfg = {**_default_pcfg, **_user_pcfg}
    cloud_model = _pcfg.get("model", provider_name)
    typer.echo(f"  model    {_cfg.get('model', 'qwen3:14b')} local · {cloud_model} via {provider_name} (--cloud)")
    free_gb = shutil.disk_usage(runtime.config.home).free / 1e9
    typer.echo(f"  disk     {free_gb:.0f} GB free")
    arms_cfg = _cfg.get("arms", {})
    if arms_cfg:
        typer.echo("  arms")
        for arm_name, arm in arms_cfg.items():
            enabled = arm.get("enabled", False)
            transport = arm.get("transport", "stdio")
            permission = arm.get("permission", "read")
            mark = "✓" if enabled else "·"
            typer.echo(f"    {mark} {arm_name:<12}  {transport:<5}  {permission}")
    if _client_is_remote:
        typer.echo("  ✓ computation stayed local — you're viewing this over SSH, not sitting at this Mac")
    else:
        typer.echo("  ✓ everything local — nothing has left this Mac")
    # Active Monitor alerts (silent when none)
    try:
        _alert_conn = runtime.store.connect()
        _alerts = _alert_conn.execute(
            "SELECT level, msg, created_at FROM monitor_alerts WHERE resolved=0 ORDER BY created_at DESC LIMIT 5"
        ).fetchall()
        _alert_conn.close()
        if _alerts:
            typer.echo("\n  alerts")
            for _level, _msg, _at in _alerts:
                _at_short = _at[:16].replace("T", " ") if _at else ""
                typer.echo(f"    [{_level}]  {_at_short}  {_msg}")
    except Exception:
        pass
    typer.echo("")

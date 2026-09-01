from __future__ import annotations

import asyncio

import typer

from kage import answer as _answer_mod
from kage import notes as _notes
from kage import retrieval as _retrieval
from kage import runtime
from kage.cloud import DEFAULT_PROVIDERS, CloudError
from kage.embed import OllamaUnavailable


def chat(
    project: str = typer.Option(None, "--project", "-p", help="Pin context to a project."),
    identity: str = typer.Option("personal", "--identity", "-i", help="Identity scope (pinned for session lifetime)."),
    provider: str = typer.Option(None, "--provider", help="Starting destination: provider name or leave blank for ollama."),
    limit: int = typer.Option(5, "--limit", "-n", help="Notes per turn."),
) -> None:
    """Dev/debug cockpit: stateful conversation with kage. Identity and project are pinned; destination is switchable via /use."""
    from kage import cli as _cli
    _cli._require_init()
    cfg = runtime.config.data
    _warm_on = cfg.get("warm_context", False)
    _project_inferred = False
    if _warm_on:
        from kage.context import _mark_project_inferred, _resolve_context_rich
        _resolution = _resolve_context_rich(identity, project)
        project = _resolution.project.value
        _project_inferred = _resolution.project.confidence == "inferred"
        _mark_project_inferred(_project_inferred)
    destination = provider or "ollama"
    session_id = _cli._session_create(identity, project, destination)
    _last_sources: list = []
    typer.echo(f"kage chat  [{identity} · {project or 'all'} · {destination}]  /help for commands")
    typer.echo("-" * 60)
    while True:
        try:
            raw = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            typer.echo("\n[kage] bye.")
            break
        if not raw:
            continue
        if raw.startswith("/"):
            parts = raw.split(maxsplit=1)
            cmd = parts[0].lower()
            arg = parts[1] if len(parts) > 1 else ""
            if cmd == "/exit":
                typer.echo("[kage] bye.")
                break
            elif cmd == "/help":
                typer.echo("/help     show this")
                typer.echo("/exit     quit")
                typer.echo("/new      start a fresh session (identity+project stay pinned)")
                typer.echo("/use <p>  switch destination to provider p (or ollama)")
                typer.echo("/clear    clear screen")
                typer.echo("/scope    show current session scope")
                typer.echo("/sources  show sources from last turn")
                typer.echo("/history  show turn history")
            elif cmd == "/new":
                session_id = _cli._session_create(identity, project, destination)
                _last_sources = []
                typer.echo(f"[kage] New session: {session_id[:8]}")
            elif cmd == "/use":
                if not arg:
                    typer.echo("[kage] Usage: /use <provider>  (e.g. /use claude, /use ollama)")
                    continue
                try:
                    new_dest, safe_turns, withheld = _cli._session_switch(session_id, arg.strip(), cfg, identity, project)
                    destination = new_dest
                    typer.echo(f"[kage] Switched to {destination}.")
                    if withheld:
                        typer.echo(f"  · {len(withheld)} turn(s) withheld from new destination (privacy gate).")
                except ValueError as e:
                    typer.echo(f"[kage] Error: {e}")
            elif cmd == "/clear":
                typer.echo("\033[2J\033[H", nl=False)
            elif cmd == "/scope":
                session = _cli._session_load(session_id)
                if session:
                    typer.echo(f"  identity   {identity}")
                    typer.echo(f"  project    {project or '(all)'}")
                    typer.echo(f"  dest       {destination}")
                    typer.echo(f"  session    {session_id[:8]}…")
            elif cmd == "/sources":
                if not _last_sources:
                    typer.echo("[kage] No sources from last turn.")
                else:
                    typer.echo("Sources (last turn):")
                    for note_id, path, section_title in _last_sources:
                        label = f"§ {section_title}" if section_title else _cli._disp(runtime.config.home / path)
                        typer.echo(f"  • {note_id}  {label}")
            elif cmd == "/history":
                turns = _cli._session_turns(session_id, token_budget=10_000_000)
                if not turns:
                    typer.echo("[kage] No history yet.")
                for turn in turns:
                    content = turn["content"]
                    content_short = content[:60].replace(chr(10), " ")
                    typer.echo(f"  [{turn['idx']}] {turn['role']:9s} {content_short}{'…' if len(content) > 60 else ''}")
            else:
                typer.echo(f"[kage] Unknown command: {cmd}  (type /help)")
            continue
        history = _cli._session_turns(session_id)
        condensed = _cli._condense_query(history, raw)
        rows = _retrieval._search(condensed, project, limit, any_terms=True, identity=identity)
        if destination != "ollama":
            all_turns = _cli._session_turns(session_id, token_budget=10_000_000)
            safe_turns, withheld_turns = _cli._gate_conversation(all_turns, cfg, identity, project)
            if withheld_turns:
                typer.echo(f"[kage] {len(withheld_turns)} turn(s) withheld from {destination} (privacy gate).")
            rows, _, _repl_pii_map = _cli._disclosure_gate(rows, cfg, identity=identity, project=project)
            history_for_answer = safe_turns
        else:
            history_for_answer = history
        context_parts = []
        _last_sources = []
        note_ids_this_turn: list[str] = []
        for note_id, proj, created, path, snip, section_title, char_start, char_end in rows:
            if char_start is not None and char_end is not None:
                text = _notes._read_section(path, char_start, char_end)
            else:
                try:
                    text = _notes._read_body(path)
                except OSError:
                    text = ""
            if text:
                context_parts.append(f"[{note_id}] {text}")
                _last_sources.append((note_id, path, section_title))
                note_ids_this_turn.append(note_id)

        if destination == "ollama":
            from kage import budget
            _num_ctx = cfg.get("ollama_num_ctx", 16384)
            _reserved = cfg.get("reserved_output", budget.DEFAULT_RESERVED_OUTPUT)
            _fixed_estimate = budget.estimate_tokens(condensed) + 500
            _trimmed = budget.trim_notes_to_budget(context_parts, _fixed_estimate, _num_ctx, _reserved)
            _last_sources = _last_sources[:len(_trimmed)]
            note_ids_this_turn = note_ids_this_turn[:len(_trimmed)]
            context_parts = _trimmed

        context = "\n\n".join(context_parts)
        context_bar = ""
        if _warm_on:
            from kage import warm, warm_producers
            try:
                asyncio.run(warm_producers.refresh_kernel(
                    runtime.config.warm_path, identity, keys=warm_producers._BAR_KEYS,
                ))
            except Exception:
                pass
            _facts = {
                f.key: f.value for f in warm.active_facts(runtime.config.warm_path, identity)
                if f.value
            }
            context_bar = warm_producers.render_s(identity, project, _project_inferred, _facts)
            typer.echo(f"〔{context_bar}〕")
        condensed_for_answer = f"[{context_bar}]\n{condensed}" if context_bar else condensed
        _req_map: dict[str, str] = {}
        if destination != "ollama":
            from kage import gate
            # per-request mapping: one shared map so the same real value gets one placeholder;
            # discarded after restore (never accumulated across turns).
            condensed_for_answer, _req_map = gate.two_pass_gate(condensed_for_answer, source="chat", existing_mapping=_req_map)
            masked_history: list[dict] = []
            for _t in history_for_answer:
                _mc, _req_map = gate.two_pass_gate(_t["content"], source="chat", existing_mapping=_req_map)
                masked_history.append({**_t, "content": _mc})
            history_for_answer = masked_history
            context, _req_map = gate.two_pass_gate(context, source="chat", existing_mapping=_req_map)
        try:
            answer = next(iter(_answer_mod._answer(condensed_for_answer, history_for_answer, context, destination, cfg)))
        except OllamaUnavailable as e:
            typer.echo(f"[kage] Ollama unavailable: {e}", err=True)
            continue
        except CloudError as e:
            typer.echo(f"[kage] Cloud error: {e}", err=True)
            continue
        if destination != "ollama" and _req_map and answer:
            from kage.redact import restore as _rst
            answer = _rst(answer, _req_map)
        if destination == "ollama":
            model_name = cfg.get("ollama_model", "qwen3:14b")
        else:
            default_pcfg = DEFAULT_PROVIDERS.get(destination, {})
            user_pcfg = cfg.get("providers", {}).get(destination, {})
            pcfg = {**default_pcfg, **user_pcfg}
            model_name = pcfg.get("model", destination)
        est_tokens = len(answer) // 4
        _cli._session_append(session_id, "user", raw, note_ids_this_turn, destination, model_name, None, None)
        # ponytail: real answer stored (not placeholder form). Cloud echoes of a [LABEL_N]
        # placeholder appear verbatim to the user if the cloud doesn't reformat them (verbatim
        # echo only; non-verbatim reformatting is a known ceiling, not a full round-trip guarantee).
        _cli._session_append(session_id, "assistant", answer, [], destination, model_name, None, est_tokens)
        typer.echo(answer)
        typer.echo(f"\n[{model_name} · {destination} · ~{est_tokens}tok]")

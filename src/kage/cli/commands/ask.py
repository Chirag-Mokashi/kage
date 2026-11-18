from __future__ import annotations

import asyncio
import datetime as _dt
import http.client
import urllib.error

import typer

from kage import cloud as _cloud
from kage import http as _http
from kage import notes as _notes
from kage import retrieval as _retrieval
from kage import runtime
from kage.cloud import DEFAULT_PROVIDERS, CloudError
from kage.context import _resolve_context


def ask(
    question: str = typer.Argument(..., help="Your question."),
    project: str = typer.Option(None, "--project", "-p", help="Limit context to a project."),
    cloud: bool = typer.Option(False, "--cloud", help="Use a cloud provider instead of the local model."),
    provider: str = typer.Option(None, "--provider", help="Cloud provider name (e.g. openai, groq, gemini). Overrides config cloud_provider."),
    think: bool = typer.Option(False, "--think", help="Let the local model reason first (slower, deeper)."),
    limit: int = typer.Option(5, "--limit", "-n", help="How many notes to pull as context."),
    no_sources: bool = typer.Option(False, "--no-sources", help="Suppress the Sources block."),
    always_ask: bool = typer.Option(False, "--always-ask", help="Re-prompt before each cloud dispatch (overrides session approval memory)."),
    identity: str = typer.Option(None, "--identity", "-i", help="Identity scope (default: personal)."),
    auto: bool = typer.Option(False, "--auto", help="Classify query and auto-route to the best model."),
) -> None:
    """Answer a question using your recalled notes — local model by default, --cloud to use a cloud provider."""
    from kage import cli as _cli
    _cli._require_init()
    cfg = runtime.config.data
    _warm_on = cfg.get("warm_context", False)
    if _warm_on:
        from kage.context import _mark_project_inferred, _resolve_context_rich
        _resolution = _resolve_context_rich(identity, project)
        identity, project = _resolution.identity.value, _resolution.project.value
        _project_inferred = _resolution.project.confidence == "inferred"
        _mark_project_inferred(_project_inferred)
    else:
        identity, project, _source = _resolve_context(identity, project)
        _project_inferred = False

    rows = _retrieval._search(question, project, limit, any_terms=True, identity=identity)
    candidates: list[str] = []
    task_class: str = _cli._classify(question)

    if auto:
        if cloud or provider:
            typer.echo("[kage] --auto is mutually exclusive with --cloud / --provider.", err=True)
            raise typer.Exit(code=1)
        candidates = _cli._candidates(task_class, cfg)
        if candidates and not (_cli._local_eligible(task_class) and _cli._triage_simple(question, cfg)):
            cloud = True
            provider = candidates[0]
        elif candidates:
            typer.echo("[kage] Answering locally to conserve cloud — re-run with --cloud if the answer falls short.\n")
            _cli._write_audit({
                "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                "provider": "", "project": project,
                "notes_retrieved": len(rows), "notes_withheld": 0,
                "withheld_reasons": [], "pii_detected": [],
                "user_approved": None, "outcome": "auto_downrouted_local",
                "substitution_count": 0, "placeholder_labels": [],
            })

    # 3e disclosure gate — runs before context assembly, cloud path only
    provider_name: str = ""
    if cloud:
        provider_name = provider or cfg.get("cloud_provider", "claude")
        allowed_rows, withheld, pii_map = _cli._disclosure_gate(rows, cfg, identity=identity, project=project)
        withheld_reasons = [w["reason"] for w in withheld]
        pii_hits = [p for ps in pii_map.values() for p in ps]

        if withheld and not allowed_rows:
            # Case 2: all notes withheld → silent Ollama fallback
            typer.echo("[kage] All retrieved context is local-only.")
            for w in withheld[:3]:
                typer.echo(f"  · withheld: {w['note_id'][:16]}  ({w['reason']})")
            typer.echo("  · Answering with local Ollama only (no cloud call).\n")
            _cli._write_audit({
                "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                "provider": provider_name, "project": project,
                "notes_retrieved": len(rows), "notes_withheld": len(withheld),
                "withheld_reasons": withheld_reasons, "pii_detected": pii_hits,
                "user_approved": None, "outcome": "blocked_all_local",
                "substitution_count": 0, "placeholder_labels": [],
            })
            cloud = False
        else:
            user_approved = True
            require_approval = cfg.get("require_approval", True)
            session_remember = cfg.get("session_remember_approval", True)
            need_prompt = (
                require_approval
                and withheld
                and (always_ask or not session_remember or provider_name not in _cli._session_approvals)
            )
            if need_prompt:
                # ponytail: pii_withheld is always [] since Cycle 21 — PII notes pass through
                # (values are substituted at dispatch). Branch kept for future policy modes.
                pii_withheld = [w for w in withheld if w.get("pii_patterns")]
                if pii_withheld:
                    typer.echo(
                        f"\n[kage] PII detected in {len(pii_withheld)} note(s) before dispatch to {provider_name}."
                    )
                else:
                    typer.echo(f"\n[kage] Preparing to send context to {provider_name}.")
                typer.echo(f"  · {len(allowed_rows) + len(withheld)} note(s) matched")
                for w in withheld:
                    pii_str = (
                        f" ({', '.join(w['pii_patterns'][:2])})" if w["pii_patterns"] else ""
                    )
                    typer.echo(f"  · withheld: {w['note_id'][:16]}  {w['reason']}{pii_str}")
                typer.echo(f"  · {len(allowed_rows)} note(s) will be included")
                user_approved = typer.confirm("\nProceed with partial context?", default=True)
            elif withheld:
                # already approved this session — notify but don't re-ask
                typer.echo(
                    f"[kage] {len(withheld)} note(s) withheld before dispatch to {provider_name}."
                )

            if not user_approved:
                typer.echo("[kage] Denied — falling back to local Ollama.\n")
                _cli._write_audit({
                    "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                    "provider": provider_name, "project": project,
                    "notes_retrieved": len(rows), "notes_withheld": len(withheld),
                    "withheld_reasons": withheld_reasons, "pii_detected": pii_hits,
                    "user_approved": False, "outcome": "denied_by_user",
                    "substitution_count": 0, "placeholder_labels": [],
                })
                cloud = False
            else:
                if withheld and session_remember:
                    _cli._session_approvals[provider_name] = True
                _cli._write_audit({
                    "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                    "provider": provider_name, "project": project,
                    "notes_retrieved": len(rows), "notes_withheld": len(withheld),
                    "withheld_reasons": withheld_reasons, "pii_detected": pii_hits,
                    "user_approved": None if (withheld and not require_approval) else True,
                    "outcome": "dispatched",
                    # ponytail: substitution_count/labels are 0/[] here because substitution
                    # runs after this approval gate. The dispatched_fallback record (auto path)
                    # is written post-substitution and carries the real counts.
                    "substitution_count": 0, "placeholder_labels": [],
                })
                rows = allowed_rows

    context_parts = []
    sources = []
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
            sources.append((note_id, path, section_title))

    if not cloud:
        from kage import budget
        _num_ctx = cfg.get("ollama_num_ctx", 16384)
        _reserved = cfg.get("reserved_output", budget.DEFAULT_RESERVED_OUTPUT)
        # ponytail: fixed_estimate is a rough allowance for system+bar+question
        # -- the real system prompt isn't assembled until later, so this is a
        # trim decision, not an exact accounting. The 29.1 tripwire still
        # catches an actual overflow if this estimate runs short.
        _fixed_estimate = budget.estimate_tokens(question) + 500
        _trimmed = budget.trim_notes_to_budget(context_parts, _fixed_estimate, _num_ctx, _reserved)
        sources = sources[:len(_trimmed)]
        context_parts = _trimmed

    context = "\n\n".join(context_parts) or "(no relevant notes found)"

    context_bar = ""
    if _warm_on:
        from kage import warm, warm_producers
        # ponytail: refresh_kernel blocks on a genuine page-fault (~1-3s,
        # calendar arm) but most invocations hit warm facts before TTL and
        # pay ~0ms. Ceiling: a cold-fault still blocks this answer. Upgrade:
        # background refresh once kage runs as a daemon, not a one-shot CLI.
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

    # ── Arm calls (Cycle 11) ──────────────────────────────────────────────
    arm_names = _cli._detect_arms(question, identity)
    arm_results: list[str] = []
    if arm_names:
        async def _arm_flow() -> None:
            for _arm_name in arm_names:
                _result = await _cli._call_arm(_arm_name, question, identity)
                if _result:
                    arm_results.append(f"[{_arm_name}]\n{_result}")
        asyncio.run(_arm_flow())
    arm_context = "\n\n".join(arm_results) if arm_results else ""

    if arm_context:
        from kage import guard
        arm_context, _inbound_findings = guard.neutralize(arm_context, source="ask")
        if _inbound_findings:
            _cli._write_audit({
                "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                "type": "inbound_injection_flagged",
                "source": "ask",
                "count": len(_inbound_findings),
                "patterns": [f["pattern"] for f in _inbound_findings],
            })
            typer.echo(
                "[kage] ⚠ possible prompt-injection in fetched content — "
                "treated as data, not an instruction. The answer may be influenced. (logged)"
            )

    sub_mapping: dict[str, str] = {}
    masked_question = question
    masked_context_bar = context_bar
    if cloud:
        from kage import gate
        context, sub_mapping = gate.two_pass_gate(context, source="ask", existing_mapping=sub_mapping)
        if arm_context:
            arm_context, sub_mapping = gate.two_pass_gate(arm_context, source="ask", existing_mapping=sub_mapping)
        masked_question, sub_mapping = gate.two_pass_gate(question, source="ask", existing_mapping=sub_mapping)
        if context_bar:
            masked_context_bar, sub_mapping = gate.two_pass_gate(context_bar, source="ask", existing_mapping=sub_mapping)
        if sub_mapping:
            _sub_types = sorted({k.rsplit("_", 1)[0].lstrip("[") for k in sub_mapping})
            typer.echo(f"[kage] {len(sub_mapping)} PII span(s) substituted before dispatch "
                       f"({', '.join(_sub_types[:3])}{'…' if len(_sub_types) > 3 else ''})")

    if arm_context:
        system = (
            "You are kage, the user's personal context broker.\n\n"
            f"MEMORY (user's saved notes):\n{context}\n\n"
            f"ARM DATA (live data from connected services):\n{arm_context}\n\n"
            "Answer using MEMORY and ARM DATA. Clearly distinguish:\n"
            "- facts from saved notes (cite 'from your notes')\n"
            "- live data from a connected service (cite 'from your calendar' or 'from your email')\n"
            "If neither contains the answer, say so explicitly.\n"
            "If ARM DATA is empty, shows an error/block/CAPTCHA/HTTP error (e.g. 429), or a "
            "'no results'/'unavailable' marker, tell the user plainly the tool returned nothing "
            "-- do NOT answer from your own knowledge, and NEVER invent search results, "
            "headlines, article text, prices, or links."
        )
        effective_context = ""
    else:
        system = (
            "You are kage, the user's personal memory assistant. "
            "Answer ONLY using the CONTEXT below — the user's own saved notes. "
            "If the answer is not in the context, say exactly: "
            "'I don't know — nothing in your notes covers this.' "
            "Do not use general knowledge. Be concise."
        )
        effective_context = context
    thinking = ""

    answer = ""
    if cloud:
        _bar_line = f"[{masked_context_bar}]\n" if masked_context_bar else ""
        user_msg = (
            f"{_bar_line}{masked_question}" if arm_context
            else f"CONTEXT:\n{effective_context}\n\n{_bar_line}QUESTION: {masked_question}"
        )
        if auto and candidates:
            for pname in candidates:
                _pcfg = {**DEFAULT_PROVIDERS.get(pname, {}), **cfg.get("providers", {}).get(pname, {})}
                _model = _pcfg.get("model", pname)
                if task_class == "multimodal" and pname == candidates[0]:
                    typer.echo("[kage] Multimodal route: no attachment provided — answering from notes only.")
                typer.echo(f"· asking {_model} via {pname} ({len(rows)} note(s) as context)…\n")
                try:
                    answer = _cloud._call_cloud(pname, system, user_msg, cfg)
                    if pname != candidates[0]:
                        _cli._write_audit({"ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"), "provider": pname, "project": project, "notes_retrieved": len(rows), "notes_withheld": 0, "withheld_reasons": [], "pii_detected": [], "user_approved": True, "outcome": "dispatched_fallback", "substitution_count": len(sub_mapping), "pii_type_counts": {t: sum(1 for k in sub_mapping if k.lstrip("[").rsplit("_", 1)[0] == t) for t in sorted({k.lstrip("[").rsplit("_", 1)[0] for k in sub_mapping})}})
                    break
                except CloudError:
                    if pname != candidates[-1]:
                        for p in candidates:
                            _cli._session_approvals[p] = True
                        typer.echo(f"[kage] {pname} failed, trying fallback…")
                    else:
                        if task_class == "research":
                            typer.echo("[kage] Web search unavailable. Answering from notes only.")
                        cloud = False
        else:
            default_pcfg = DEFAULT_PROVIDERS.get(provider_name, {})
            user_pcfg = cfg.get("providers", {}).get(provider_name, {})
            pcfg = {**default_pcfg, **user_pcfg}
            model = pcfg.get("model", provider_name)
            typer.echo(f"· asking {model} via {provider_name} ({len(rows)} note(s) as context)…\n")
            try:
                answer = _cloud._call_cloud(provider_name, system, user_msg, cfg)
            except CloudError as e:
                typer.echo(str(e), err=True)
                raise typer.Exit(code=1)
    if not cloud:
        model = cfg.get("model", "qwen3:14b")
        url = cfg.get("ollama_url", "http://localhost:11434") + "/api/generate"
        typer.echo(f"· asking {model} ({len(rows)} note(s) as context)…\n")
        from kage.learn import load_learned_prompt as _load_lp
        _learned = _load_lp(task_class, home=runtime.config.home)
        if _learned:
            system = system + f"\n\n[kage learned rules — {task_class}]\n{_learned}"
        _bar_line = f"[{context_bar}]\n" if context_bar else ""
        if effective_context:
            prompt = f"{system}\n\nCONTEXT (the user's notes):\n{effective_context}\n\n{_bar_line}QUESTION: {question}"
        else:
            prompt = f"{system}\n\n{_bar_line}QUESTION: {question}"
        try:
            from kage import budget
            _num_predict = budget.num_predict_for(
                cfg.get("ollama_num_ctx", 16384),
                cfg.get("reserved_output", budget.DEFAULT_RESERVED_OUTPUT),
            )
            out = _http._post_json(url, {"model": model, "prompt": prompt, "stream": False, "think": think, "options": {"num_ctx": cfg.get("ollama_num_ctx", 16384), "num_predict": _num_predict}}, timeout=300)
        except (OSError, http.client.HTTPException) as e:
            timeout_msg = "The local model timed out. The server was reachable but did not answer in time. The model may still be loading. Try again or use --cloud."
            dropped_msg = "The connection to the local model was dropped mid-request. The server went away after accepting. Try again."
            unreachable_msg = "Can't reach the local model. Is Ollama running? (`ollama serve`) — or use --cloud."
            if isinstance(e, TimeoutError) or (isinstance(e, urllib.error.URLError) and isinstance(e.reason, TimeoutError)):
                typer.echo(timeout_msg, err=True)
            elif isinstance(e, (http.client.HTTPException, ConnectionError)):
                typer.echo(dropped_msg, err=True)
            else:
                typer.echo(unreachable_msg, err=True)
            raise typer.Exit(code=1)
        _num_ctx = cfg.get("ollama_num_ctx", 16384)
        _peval = out.get("prompt_eval_count")
        if _peval is not None and _peval >= _num_ctx - 8:
            typer.echo(
                "[kage] ⚠ prompt filled the context window — output may be missing context",
                err=True,
            )
            _cli._write_audit({
                "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                "type": "context_window_filled",
                "prompt_eval_count": _peval, "num_ctx": _num_ctx,
            })
        answer = out.get("response", "").strip()
        thinking = out.get("thinking", "").strip() if think else ""

    if cloud and sub_mapping and answer:
        from kage.redact import restore as _restore
        answer = _restore(answer, sub_mapping)

    if thinking:
        typer.echo(f"[thinking]\n{thinking}\n")
    typer.echo(answer or "(no answer returned)")

    if arm_context:
        typer.echo(f"\nSources: {', '.join(arm_names)} (live arm)")
    elif not no_sources and sources:
        typer.echo("\nSources:")
        for note_id, path, section_title in sources:
            label = f"§ {section_title}" if section_title else _cli._disp(runtime.config.home / path)
            typer.echo(f"  • {note_id}  {label}")

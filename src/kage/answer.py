"""Local-vs-cloud answer generation (Cycle 38 Phase 1 Step 7).

_ollama_chat_payload builds the shared /api/chat payload used by both _answer
(buffered) and engine._stream_local (streaming). _answer generates an answer
locally (Ollama) or via cloud.py's _call_cloud_chat, depending on destination.
"""

from __future__ import annotations

import datetime as _dt
import urllib.error
from collections.abc import Iterator

import typer

from kage import cloud as _cloud
from kage import http as _http
from kage.embed import OllamaUnavailable

_LOCAL_SYSTEM_PROMPT = (
    "You are kage, a local context broker. Answer the user question using the provided context. "
    "Be concise and accurate. If the context does not contain relevant information, say so."
)

_CHAT_SYSTEM_PROMPT = (
    "You are kage, the user's personal AI assistant. Answer helpfully and conversationally.\n"
    "For GENERAL or creative questions (facts, explanations, ideas, writing, code), answer directly "
    "from your own knowledge -- do not refuse just because your notes do not cover it.\n"
    "For questions about the USER'S OWN data -- their calendar, email, notes, schedule, contacts, "
    "files, or anything a connected tool would supply -- you may ONLY use the CONTEXT and live tool "
    "data provided below. If that data is empty, missing, or a tool failed, say so plainly (e.g. "
    "'your calendar shows no events today' or 'I couldn't reach your email'). NEVER invent, guess, or "
    "fabricate personal data such as calendar events, emails, names, or appointments -- a made-up "
    "answer about the user's life is worse than admitting you don't have it.\n"
    "When the user EXPLICITLY asks you to use a tool -- search or look something up on the web, browse "
    "a site, check email or calendar -- your answer MUST come from that tool's returned data in the "
    "ARM DATA section below. If ARM DATA shows an error, block, CAPTCHA, an HTTP error such as 429, or "
    "no results, tell the user plainly that the tool could not return results. Do NOT answer from your "
    "own knowledge instead, and NEVER present remembered or guessed facts as if the tool returned them "
    "-- for example, do not invent search results, news headlines, article text, prices, or links."
)


def _ollama_chat_payload(messages: list[dict], cfg: dict, stream: bool, system_prompt: str | None = None) -> dict:
    """Shared /api/chat payload for _answer (buffered) and engine._stream_local (streaming)
    -- one source of truth for model, system prompt, options budget, and the think flag."""
    from kage import budget
    system_prompt = system_prompt or _LOCAL_SYSTEM_PROMPT
    _num_ctx = cfg.get("ollama_num_ctx", 16384)
    _reserved = cfg.get("reserved_output", budget.DEFAULT_RESERVED_OUTPUT)
    payload: dict = {
        "model": cfg.get("ollama_model", "qwen3:14b"),
        "messages": [{"role": "system", "content": system_prompt}] + messages,
        "stream": stream,
        "options": {"num_ctx": _num_ctx, "num_predict": budget.num_predict_for(_num_ctx, _reserved)},
    }
    think = cfg.get("ollama_think", False)
    if think is not None:
        payload["think"] = think
    return payload


def _answer(
    question: str,
    history: list[dict],
    context: str,
    destination: str,
    cfg: dict,
    system_prompt: str | None = None,
) -> Iterator[str]:
    system_prompt = system_prompt or _LOCAL_SYSTEM_PROMPT
    user_content = f"Context:\n{context}\n\nQuestion: {question}" if context else question
    messages = [
        {"role": t["role"], "content": t["content"]} for t in history
    ] + [{"role": "user", "content": user_content}]

    if destination == "ollama":
        ollama_url = cfg.get("ollama_url", "http://localhost:11434") + "/api/chat"
        payload = _ollama_chat_payload(messages, cfg, False, system_prompt)
        try:
            out = _http._post_json(ollama_url, payload)
            _num_ctx = payload["options"]["num_ctx"]
            _peval = out.get("prompt_eval_count")
            if _peval is not None and _peval >= _num_ctx - 8:
                typer.echo(
                    "[kage] ⚠ prompt filled the context window — output may be missing context",
                    err=True,
                )
                # cli._write_audit stays in cli.py (11 other internal callers, its
                # own separate migration) -- lazy import for the same
                # circular-import reason as cli.py's own lazy call-backs into
                # retrieval.py (Steps 6d/6e): cli.py imports this module at its
                # module level.
                from kage import cli as _cli
                _cli._write_audit({
                    "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                    "type": "context_window_filled",
                    "prompt_eval_count": _peval, "num_ctx": _num_ctx,
                })
            yield out["message"]["content"].strip()
        except (urllib.error.URLError, KeyError, TimeoutError) as exc:
            raise OllamaUnavailable(str(exc)) from exc
    else:
        yield _cloud._call_cloud_chat(destination, system_prompt, messages, cfg)

"""kage engine — the gated answer helpers the chat endpoint (kage serve) calls.

answer_once: buffered (MCP + non-streaming endpoint). answer_stream: SSE streaming
(Slice 3). Both share _prepare (retrieve / cloud-only disclosure gate / context /
read-arms / warm bar) and, for the buffered paths, _finish_buffered (mask ->
_answer -> restore). The privacy gate runs ONLY when masked is True (destination
!= ollama); local output is never masked, which is why only the local path
streams token-live -- a masked placeholder can never be split across an SSE chunk
because masked output is never streamed live.
"""
from __future__ import annotations

import datetime as _dt

from kage import cli as _cli
from kage import runtime


async def _prepare(question: str, history: list[dict], identity: str, project: str | None, cfg: dict, destination: str) -> dict:
    masked = destination != "ollama"
    rows = _cli._search(question, project, 5, any_terms=True, identity=identity)
    withheld_count = 0
    if masked:
        rows, _withheld, _pii = _cli._disclosure_gate(rows, cfg, identity=identity, project=project)
        withheld_count = len(_withheld)

    context_parts = []
    sources = []
    for note_id, _proj, _created, path, _snip, section_title, char_start, char_end in rows:
        if char_start is not None and char_end is not None:
            text = _cli._read_section(path, char_start, char_end)
        else:
            try:
                text = _cli._read_body(path)
            except OSError:
                text = ""
        if text:
            context_parts.append(f"[{note_id}] {text}")
            sources.append(note_id)
    context = "\n\n".join(context_parts)

    arm_names = _cli._detect_arms(question, identity)
    arm_results = []
    for arm_name in arm_names:
        result = await _cli._call_arm(arm_name, question, identity)
        if result:
            arm_results.append(f"[{arm_name}]\n{result}")
    arm_context = "\n\n".join(arm_results)
    if arm_context:
        from kage import guard
        arm_context, _findings = guard.neutralize(arm_context, source="serve")
        if _findings:
            _cli._write_audit({"ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"), "type": "inbound_injection_flagged", "source": "serve", "count": len(_findings), "patterns": [f["pattern"] for f in _findings]})

    if arm_context:
        context = (context + "\n\nARM DATA:\n" + arm_context) if context else ("ARM DATA:\n" + arm_context)

    context_bar = ""
    warm_facts_count = 0
    if cfg.get("warm_context", False):
        from kage import warm, warm_producers
        try:
            await warm_producers.refresh_kernel(runtime.config.warm_path, identity, keys=warm_producers._BAR_KEYS)
        except Exception:
            pass
        _facts = {f.key: f.value for f in warm.active_facts(runtime.config.warm_path, identity) if f.value}
        warm_facts_count = len(_facts)
        context_bar = warm_producers.render_s(identity, project, False, _facts)

    q_for_answer = f"[{context_bar}]\n{question}" if context_bar else question
    return {"q_for_answer": q_for_answer, "context": context, "sources": sources, "withheld_count": withheld_count, "masked": masked, "arm_names": arm_names, "warm_facts_count": warm_facts_count}


def _finish_buffered(prep: dict, history: list[dict], destination: str, cfg: dict) -> dict:
    q_for_answer = prep["q_for_answer"]
    context = prep["context"]
    _req_map: dict[str, str] = {}
    hist = history
    if prep["masked"]:
        from kage import gate
        q_for_answer, _req_map = gate.two_pass_gate(q_for_answer, source="chat", existing_mapping=_req_map)
        _masked = []
        for _t in history:
            _mc, _req_map = gate.two_pass_gate(_t["content"], source="chat", existing_mapping=_req_map)
            _masked.append({**_t, "content": _mc})
        hist = _masked
        context, _req_map = gate.two_pass_gate(context, source="chat", existing_mapping=_req_map)

    answer = next(iter(_cli._answer(q_for_answer, hist, context, destination, cfg, _cli._CHAT_SYSTEM_PROMPT)))

    if prep["masked"] and _req_map and answer:
        from kage.redact import restore as _restore
        answer = _restore(answer, _req_map)
        pii_type_counts = {t: sum(1 for k in _req_map if k.lstrip("[").rsplit("_", 1)[0] == t) for t in sorted({k.lstrip("[").rsplit("_", 1)[0] for k in _req_map})}
        _cli._write_audit({"ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"), "type": "chat_dispatch", "destination": destination, "substitution_count": len(_req_map), "pii_type_counts": pii_type_counts})

    egress_diff = [{"placeholder": k, "value": v} for k, v in _req_map.items()] if prep["masked"] else []

    if destination == "ollama":
        used_provider = f"local:{cfg.get('ollama_model', 'qwen3:14b')}"
    else:
        used_provider = destination
    return {
        "answer": answer,
        "sources": prep["sources"],
        "provider": used_provider,
        "withheld_count": prep["withheld_count"],
        "destination": destination,
        "arm_names": prep["arm_names"],
        "warm_facts_count": prep["warm_facts_count"],
        "masked_count": len(_req_map),
        "egress_diff": egress_diff
    }


def _stream_local(prep: dict, history: list[dict], cfg: dict):
    import json
    import urllib.request

    context = prep["context"]
    question = prep["q_for_answer"]
    user_content = f"Context:\n{context}\n\nQuestion: {question}" if context else question
    messages = [{"role": t["role"], "content": t["content"]} for t in history] + [{"role": "user", "content": user_content}]
    payload = _cli._ollama_chat_payload(messages, cfg, True, _cli._CHAT_SYSTEM_PROMPT)
    url = cfg.get("ollama_url", "http://localhost:11434") + "/api/chat"
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", "User-Agent": "kage/0.42"})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            for line in resp:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except json.JSONDecodeError:
                    continue
                msg = o.get("message", {})
                th = msg.get("thinking")
                if th:
                    yield {"type": "reasoning", "delta": th}
                ct = msg.get("content")
                if ct:
                    yield {"type": "content", "delta": ct}
                if o.get("done"):
                    _num_ctx = payload["options"]["num_ctx"]
                    _peval = o.get("prompt_eval_count")
                    if _peval is not None and _peval >= _num_ctx - 8:
                        _cli._write_audit({"ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"), "type": "context_window_filled", "prompt_eval_count": _peval, "num_ctx": _num_ctx})
    except Exception as exc:
        yield {"type": "content", "delta": f"\n\n[kage: stream interrupted -- {exc}]"}


async def answer_once(question: str, history: list[dict], identity: str, project: str | None, cfg: dict, destination: str) -> dict:
    prep = await _prepare(question, history, identity, project, cfg, destination)
    return _finish_buffered(prep, history, destination, cfg)


async def answer_stream(question: str, history: list[dict], identity: str, project: str | None, cfg: dict, destination: str):
    prep = await _prepare(question, history, identity, project, cfg, destination)
    if not prep["masked"]:
        for delta in _stream_local(prep, history, cfg):
            yield delta
    else:
        result = _finish_buffered(prep, history, destination, cfg)
        yield {"type": "content", "delta": result["answer"]}

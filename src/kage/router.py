from kage import fm as _fm
from kage import http as _http

_CLASSIFY_RULES: list[tuple[str, list[str]]] = [
    ("code", [
        "compile", "debug", "refactor", "implement",
        "write a function", "write a script", "write a class",
        "fix the bug", "fix this error", "traceback", "syntax error",
        "unit test", "pytest", "def ", "class ",
    ]),
    ("research", [
        "search for", "look up", "latest news", "current news", "recent news",
        "find online", "up to date", "as of today", "breaking news",
    ]),
    ("multimodal", [
        "image", "photo", "picture", "video", "audio", "screenshot",
        "diagram", "chart", ".jpg", ".png", ".gif", ".mp4", ".pdf",
        "describe this", "what do you see",
    ]),
    ("reasoning", [
        "analyze", "compare", "explain why", "think through", "pros and cons",
        "trade-off", "should i", "what would happen if", "step by step",
        "design", "architect", "review", "evaluate", "is this correct",
    ]),
]

# ponytail: v1 hardcoded; Layer 6 makes this a learned lookup table
_ROUTING_TABLE: dict[str, list[str]] = {
    "code":       ["claude-opus", "gemini-3-1-pro", "gemini-3-5-flash"],
    "reasoning":  ["claude-opus", "gemini-3-1-pro", "openrouter-general"],
    "research":   ["gemini-research"],
    "multimodal": ["gemini-3-5-flash", "gemini"],
    "chat":       [],
}


def _classify(question: str) -> str:
    """Return the task class for question. Priority order: code > research > multimodal > reasoning > chat."""
    q = question.lower()
    for cls, keywords in _CLASSIFY_RULES:
        if any(kw in q for kw in keywords):
            return cls
    return "chat"


def _candidates(task_class: str, cfg: dict) -> list[str]:
    """Return ordered provider names for task_class. User cfg.routing_table rows replace defaults."""
    # ponytail: custom routing_table keys accepted silently; upgrade = validation + upgrade + warning
    user_table: dict[str, list[str]] = cfg.get("routing_table", {})
    table = {**_ROUTING_TABLE, **user_table}
    return list(table.get(task_class, []))


def _local_eligible(task_class: str) -> bool:
    """Whitelist of task classes local Qwen3 can serve under --auto down-routing
    (Cycle 30.1). 'research' needs live web access and 'multimodal' needs vision --
    local Qwen3 has neither capability, so they are never eligible for local
    down-routing regardless of how simple the query looks."""
    return task_class in ("code", "reasoning")


def _triage_simple(question: str, cfg: dict) -> bool:
    """Local model rates query difficulty 1-5; True = simple enough to answer locally
    instead of cloud (Cycle 30.1). Fail-closed: any error, timeout, or unparseable
    reply routes to cloud (today's behavior) rather than risk a bad local answer or
    a hang -- Ollama can hang past a configured timeout with no exception ever
    raised (see kage-corrections memory, 2026-07-07), so a short timeout here is a
    mitigation, not a guarantee; the except clause is the real safety net.
    Backend is config-selectable (Cycle 34): "qwen3" (default, unchanged) or
    "foundation_models" (opt-in, macOS 27+ only, see fm.py)."""
    max_simple = cfg.get("auto_triage_max_simple", 2)
    timeout = cfg.get("auto_triage_timeout", 15)
    prompt = (
        "Rate this question's difficulty from 1 to 5 "
        "(1=trivial/factual, 5=deep multi-step reasoning). "
        "Reply with only the digit, nothing else.\n\n"
        f"Q: {question}"
    )
    backend = cfg.get("auto_triage_backend", "qwen3")
    try:
        if backend == "foundation_models":
            response = _fm._call_fm(prompt, timeout)
        else:
            model = cfg.get("model", "qwen3:14b")
            url = cfg.get("ollama_url", "http://localhost:11434") + "/api/generate"
            out = _http._post_json(
                url,
                {"model": model, "prompt": prompt, "stream": False, "think": False},
                timeout=timeout,
            )
            response = out.get("response", "").strip()
        for ch in response:
            if ch.isdigit():
                return int(ch) <= max_simple
        return False
    except Exception:
        return False

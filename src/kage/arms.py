from __future__ import annotations

import asyncio
import datetime as _dt
import json
import re
import shlex
import subprocess
import urllib.parse
import urllib.request
from collections.abc import Callable
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.sse import sse_client
from mcp.client.stdio import stdio_client

from kage import http as _http
from kage import identity as _identity
from kage import privacy as _privacy
from kage import runtime

ARM_KEYWORDS: dict[str, list[str]] = {}

_SHELL_INTERPRETERS = frozenset({
    "bash", "sh", "zsh", "ksh", "fish",
    "python", "python3", "python2",
    "ruby", "perl", "node", "nodejs", "php", "lua",
    "pwsh", "powershell",
})
_arm_tool_cache: dict[str, list] = {}


# DORMANT (Cycle 11) — Google OAuth + remote SSE arm transport. Kept importable &
# test-covered; Workspace Developer Preview rejects Gmail-domain accounts so the SSE
# arms never complete a live call. Flips live when google_oauth.refresh_token exists.
async def _get_google_token() -> str:
    cfg = runtime.config.data
    oauth = cfg.get('google_oauth', {})
    client_id = oauth.get('client_id', '')
    client_secret = oauth.get('client_secret', '')
    refresh_token = oauth.get('refresh_token', '')
    if not (client_id and client_secret and refresh_token):
        raise RuntimeError('google_oauth credentials missing — run: kage arm auth')
    payload = {
        'client_id': client_id,
        'client_secret': client_secret,
        'refresh_token': refresh_token,
        'grant_type': 'refresh_token',
    }
    data = urllib.parse.urlencode(payload).encode()
    req = urllib.request.Request(
        'https://oauth2.googleapis.com/token',
        data=data,
        headers={'Content-Type': 'application/x-www-form-urlencoded'},
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: ASYNC210 -- dormant OAuth path, not live
        return json.loads(resp.read())['access_token']


@asynccontextmanager
async def _connect_arm(arm_name: str):
    arm = runtime.config.data.get('arms', {}).get(arm_name, {})
    transport = arm.get('transport', 'stdio')
    if transport == 'sse':
        # DORMANT — see _get_google_token banner. Inert until a refresh_token exists.
        token = await _get_google_token()
        async with sse_client(url=arm['mcp_url'], headers={'Authorization': f'Bearer {token}'}) as streams:
            yield streams
    else:
        # ponytail: 'browser' transport intentionally falls here — it is stdio on the wire.
        # The 'browser' key selects _call_arm_browser via _TRANSPORT_HANDLERS, not a new
        # wire protocol. Don't add elif transport == 'browser': — it would break this.
        server_params = StdioServerParameters(command=arm['mcp_command'], args=arm.get('mcp_args', []))
        async with stdio_client(server_params) as streams:
            yield streams


def _serialize_arm_result(result) -> str | None:
    if getattr(result, 'isError', False):
        return None
    texts = [block.text for block in result.content if hasattr(block, 'text')]
    return '\n'.join(texts) if texts else None


def _select_tool(arm_name: str, question: str, tools: list) -> tuple[str, dict]:
    preferred = {'calendar': 'list_events', 'gmail': 'search_threads'}
    pref = preferred.get(arm_name)
    for t in tools:
        if t.name == pref:
            return t.name, {'query': question}
    if tools:
        return tools[0].name, {'query': question}
    raise RuntimeError(f'Arm {arm_name!r} has no tools')


async def _call_arm_shell(
    arm_name: str, arm_cfg: dict, _question: str, identity: str, timeout: float,
) -> str | None:
    ts = _dt.datetime.now().astimezone().isoformat(timespec='seconds')
    cmd = arm_cfg.get('command', '')
    if not cmd:
        _privacy._write_audit({'type': 'arm_call', 'arm': arm_name, 'tool': 'shell', 'identity': identity, 'ts': ts, 'success': False})
        return None
    try:
        if shlex.split(cmd)[0].rsplit("/", 1)[-1] in _SHELL_INTERPRETERS:
            _privacy._write_audit({'type': 'arm_call', 'arm': arm_name, 'tool': 'shell', 'identity': identity, 'ts': ts, 'success': False, 'blocked': 'interpreter'})
            return None
        extra = [arm_cfg['account']] if arm_cfg.get('account') else []
        proc = await asyncio.create_subprocess_exec(
            *shlex.split(cmd), *extra,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        chunks: list[bytes] = []
        assert proc.stdout is not None
        timeout_occurred = False
        try:
            # ponytail: chunk-read so output already received survives a hang timeout.
            # Ceiling: output must be fully written before timeout fires.
            async with asyncio.timeout(timeout):
                while True:
                    chunk = await proc.stdout.read(4096)
                    if not chunk:
                        break
                    chunks.append(chunk)
            await proc.wait()
        except TimeoutError:
            proc.kill()
            await proc.wait()
            timeout_occurred = True
        stdout = b"".join(chunks)
        data = stdout.decode().strip() if stdout else None
        if timeout_occurred and data:
            data += "\n[TRUNCATED -- arm timed out]"
        _privacy._write_audit({'type': 'arm_call', 'arm': arm_name, 'tool': 'shell', 'identity': identity, 'ts': ts, 'success': bool(data), 'timeout': timeout_occurred})
        return data
    except Exception:
        _privacy._write_audit({'type': 'arm_call', 'arm': arm_name, 'tool': 'shell', 'identity': identity, 'ts': ts, 'success': False})
        return None


async def _call_arm_mcp(
    arm_name: str, _arm_cfg: dict, question: str, identity: str, timeout: float,
) -> str | None:
    ts = _dt.datetime.now().astimezone().isoformat(timespec='seconds')
    try:
        async with asyncio.timeout(timeout):
            async with _connect_arm(arm_name) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    if arm_name not in _arm_tool_cache:
                        tools_result = await session.list_tools()
                        _arm_tool_cache[arm_name] = tools_result.tools
                    tool_name, params = _select_tool(arm_name, question, _arm_tool_cache[arm_name])
                    result = await session.call_tool(tool_name, params)
                    data = _serialize_arm_result(result)
                    _privacy._write_audit({'type': 'arm_call', 'arm': arm_name, 'tool': tool_name, 'identity': identity, 'ts': ts, 'success': data is not None})
                    return data
    except Exception:
        _privacy._write_audit({'type': 'arm_call', 'arm': arm_name, 'tool': 'unknown', 'identity': identity, 'ts': ts, 'success': False})
        return None


def _is_blocked_page(snapshot: str | None) -> bool:
    """True if a browser snapshot looks like an anti-bot / error page (Brave 429,
    CAPTCHA, HTTP 4xx/5xx) rather than real results. Callers collapse these to a
    terse failure marker so the model reports the failure instead of fabricating
    'search results' from the block page's text (live-test 2026-07-11)."""
    if not snapshot:
        return False
    status_match = re.search(r'HTTP status:\s*(\d\d\d)', snapshot, re.IGNORECASE)
    if status_match:
        code = int(status_match.group(1))
        if 200 <= code < 300:
            # cold review (Cycle 33): an explicit success status is authoritative --
            # without this, a genuinely fetched 200 page whose real content merely
            # discusses "too many requests" or "captcha" (e.g. a news article about
            # rate limiting) was misclassified as blocked and its real text discarded.
            return False
        if 400 <= code < 600:
            return True
    return bool(re.search(r'too many requests|captcha|unusual traffic', snapshot, re.IGNORECASE))


async def _call_arm_browser(
    arm_name: str, _arm_cfg: dict, question: str, identity: str, timeout: float,
) -> str | None:
    ts = _dt.datetime.now().astimezone().isoformat(timespec='seconds')
    try:
        async with asyncio.timeout(timeout):
            async with _connect_arm(arm_name) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    m = re.search(r'https?://\S+', question)
                    url = m.group().rstrip('.,;:!?)\\]>') if m else (
                        'https://search.brave.com/search?q='
                        + urllib.parse.quote_plus(question[:300])
                    )
                    nav = await session.call_tool('browser_navigate', {'url': url})
                    if getattr(nav, 'isError', False):
                        _privacy._write_audit({'type': 'arm_call', 'arm': arm_name, 'tool': 'browser_navigate', 'identity': identity, 'ts': ts, 'success': False})
                        return None
                    result = await session.call_tool('browser_snapshot', {})
                    data = _serialize_arm_result(result)
                    blocked = _is_blocked_page(data)
                    if blocked:
                        data = f'WEB SEARCH FAILED -- the page returned an error or bot-check (no results). url: {url}'
                    _privacy._write_audit({'type': 'arm_call', 'arm': arm_name, 'tool': 'browser_navigate+snapshot', 'identity': identity, 'ts': ts, 'success': (not blocked) and data is not None})
                    return data
    except Exception:
        _privacy._write_audit({'type': 'arm_call', 'arm': arm_name, 'tool': 'browser', 'identity': identity, 'ts': ts, 'success': False})
        return None


_BROWSER_UA = (
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
    '(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36'
)


def _websearch_banner() -> str:
    return "[untrusted external content -- from a web search, not the user's own data]"


async def _call_arm_http(
    arm_name: str, arm_cfg: dict, question: str, identity: str, timeout: float,
) -> str | None:
    ts = _dt.datetime.now().astimezone().isoformat(timespec='seconds')
    base_url = arm_cfg.get('url', 'http://127.0.0.1:8888')
    n_results = arm_cfg.get('results', 5)
    try:
        # ponytail: run the blocking _http._get() in a thread so it doesn't stall the
        # event loop -- needed because the MCP server dispatches concurrent tool calls
        # via anyio.create_task_group() on ONE loop (cold review, Cycle 33); a bare
        # blocking urlopen call here would freeze sibling MCP requests for up to
        # `timeout`.
        body = await asyncio.to_thread(
            _http._get,
            f"{base_url}/search?q={urllib.parse.quote_plus(question)}&format=json",
            headers={'User-Agent': _BROWSER_UA},
            timeout=int(timeout),
        )
        data = json.loads(body)
        # cold review (Cycle 33): shape-access must stay INSIDE this try -- a
        # well-formed HTTP response with an unexpected JSON shape (null, a bare
        # list, a string) previously raised an uncaught AttributeError past
        # _call_arm (which has no try/except) up through cli.py/engine.py/
        # mcp_server.py, crashing the whole request instead of returning the
        # honest marker this handler exists to guarantee.
        results = data.get('results') or []
        answers = data.get('answers') or []
        infoboxes = data.get('infoboxes') or []
        if not (results or answers or infoboxes):
            _privacy._write_audit({'type': 'arm_call', 'arm': arm_name, 'tool': 'http', 'identity': identity, 'ts': ts, 'success': True, 'results': 0})
            return 'WEB SEARCH: no results found.'
        lines = [_websearch_banner()]
        for a in answers:
            lines.append(f"Answer: {a if isinstance(a, str) else a.get('answer', '')}")
        for i, r in enumerate(results[:n_results], 1):
            title = r.get('title', '')
            snippet = (r.get('content') or '')[:300]
            lines.append(f"{i}. {title}\n   {snippet}\n   {r.get('url', '')}")
        _privacy._write_audit({'type': 'arm_call', 'arm': arm_name, 'tool': 'http', 'identity': identity, 'ts': ts, 'success': True, 'results': len(results)})
        return '\n'.join(lines)
    except Exception:
        _privacy._write_audit({'type': 'arm_call', 'arm': arm_name, 'tool': 'http', 'identity': identity, 'ts': ts, 'success': False})
        return 'WEB SEARCH UNAVAILABLE -- could not reach the local search engine.'


_TRANSPORT_HANDLERS: dict[str, Callable] = {}


def register_arm(
    name: str,
    keywords: list[str],
    transport: str,
    handler: Callable,
) -> None:
    ARM_KEYWORDS[name] = keywords
    _TRANSPORT_HANDLERS[transport] = handler


register_arm('calendar', ['calendar', 'schedule', 'meeting', 'event', 'appointment', 'today', 'tomorrow', 'this week'], 'shell', _call_arm_shell)
register_arm('gmail', ['email', 'mail', 'inbox', 'thread', 'draft', 'unread', 'reply', 'newsletter', 'attachment'], 'shell', _call_arm_shell)
_TRANSPORT_HANDLERS.setdefault('stdio', _call_arm_mcp)
_TRANSPORT_HANDLERS.setdefault('sse', _call_arm_mcp)

register_arm(
    'browser',
    # ponytail: substring keyword match (ceiling: no intent understanding). Explicit
    # fetch-intent phrases only -- ambiguous *search* phrases moved to `websearch`
    # (Cycle 33) so they query SearXNG instead of scraping search.brave.com.
    ['browser', 'browse to'],
    'browser',
    _call_arm_browser,
)

register_arm(
    'websearch',
    # ponytail: substring keyword match (ceiling: no intent understanding, same as
    # browser above). These were `browser`'s ambiguous *search* phrases before Cycle 33
    # split them out -- kept identical wording so trigger behavior doesn't change from
    # the user's perspective, only which arm (and which fabrication defenses) answer it.
    # cold review (Cycle 33): dropped bare 'google ' -- it over-triggered on any mention
    # of a Google product ("google calendar password", "google drive sync"), not just
    # search requests; the remaining phrases already cover explicit search intent.
    ['search the web', 'search online', 'web search', 'on the web',
     'on the internet', 'look up online', 'browse the web',
     'the latest news', 'find online', 'read about'],
    'http',
    _call_arm_http,
)


_EGRESSING_TRANSPORTS = ('sse', 'browser', 'http')

def arm_reaches_network(arm_name: str, identity: str) -> bool:
    """True if this arm's transport leaves the machine. Deliberately ignores the
    `egresses_query` flag -- that is a masking-policy decision, not a network fact.
    ponytail: transport-based, so an arbitrary local `stdio` MCP server that makes its
    own network calls reads as local. Upgrade path: a per-arm `reaches_network` declaration.
    """
    arm = runtime.config.data.get('arms', {}).get(arm_name, {})
    merged = {**arm, **_identity.identity_arm_overrides(identity, arm_name)}
    return (arm.get('transport', 'stdio') in _EGRESSING_TRANSPORTS
            or merged.get('transport', 'stdio') in _EGRESSING_TRANSPORTS)

async def _call_arm(arm_name: str, question: str, identity: str, timeout: float = 30.0, *, mask_map: dict | None = None) -> str | None:
    arm = runtime.config.data.get('arms', {}).get(arm_name, {})
    # pre-merge: guard reads base arm config so arm_overrides cannot escalate permission
    if _identity.active_class(identity) == 'read-only' and arm.get('permission') != 'read':
        _privacy._write_audit({'type': 'arm_blocked', 'arm': arm_name,
                               'reason': 'read-only identity', 'identity': identity,
                               'ts': _dt.datetime.now().astimezone().isoformat(timespec='seconds')})
        return None
    overrides = _identity.identity_arm_overrides(identity, arm_name)
    # ponytail: merged['identity'] retains the base arm's label (e.g. 'personal'). Use the
    # `identity` param -- not merged['identity'] -- for any identity-sensitive logic in handlers.
    merged = {**arm, **overrides}
    transport = merged.get('transport', 'stdio')
    handler = _TRANSPORT_HANDLERS.get(transport)
    if handler is None:
        return None
    # 33.1: mask query before it egresses off-machine. Read the `egresses_query` FLAG
    # from base `arm`, not `merged` -- an identity override cannot silently disable
    # masking (mirrors the permission guard above). The egressing-DEFAULT is computed
    # from BOTH the base and the actually-dispatched (merged) transport (cold review,
    # Cycle 33): an override that changes `transport` itself -- not just
    # `egresses_query` -- must not escape the default-mask net just because the base
    # arm's own declared transport doesn't egress. (Cycle 49: this same both-transports
    # check now also backs `arm_reaches_network`, reused by the cockpit receipt.)
    egressing_default = arm_reaches_network(arm_name, identity)
    if arm.get('egresses_query', egressing_default):
        from kage import gate
        question, _mask_result = gate.two_pass_gate(question, source=f'{transport}-arm', existing_mapping=mask_map)
        if mask_map is not None:
            mask_map.update(_mask_result)
    effective_timeout = merged.get('timeout', timeout)
    return await handler(arm_name, merged, question, identity, effective_timeout)


# cold review (Cycle 33): lightweight, substring-based negation guard for the
# URL-forces-browser precedence below -- a URL alone is treated as fetch intent even
# when the question says not to visit it (e.g. "is https://x legit, don't visit it").
# Ceiling: this is NOT real intent understanding, just a nearby-negation-word check;
# a differently-worded negation can still slip through. Upgrade path: Layer-4 intent
# routing (same upgrade path already named for the plain keyword-match ceiling above).
_FETCH_NEGATION_RE = re.compile(
    r"\b(?:don'?t|do not|never|without)\b(?:\s+\w+){0,3}\s+(?:visit|fetch|open|browse|navigate|go\s+to)\b",
    re.IGNORECASE,
)


def _detect_arms(question: str, identity: str) -> list[str]:
    arms = runtime.config.data.get('arms', {})
    q = question.lower()
    has_url = bool(re.search(r'https?://', question))
    detected = []
    for name, arm in arms.items():
        if not arm.get('enabled'):
            continue
        if not isinstance(arm.get('identity'), str):
            continue
        if not (arm['identity'] == identity or _identity.identity_arm_overrides(identity, name) != {}):
            continue
        if _identity.active_class(identity) == 'read-only' and arm.get('permission') != 'read':
            continue
        # A3/precedence (Cycle 33): a URL in the query always selects `browser` (fetch),
        # never `websearch` -- avoids double egress (SearXNG *and* the fetched page) and
        # the combined ~110s latency. Other arms (calendar/gmail/...) are unaffected --
        # this precedence is browser-vs-websearch only.
        if name == 'websearch' and has_url:
            continue
        if name == 'browser' and has_url:
            if not _FETCH_NEGATION_RE.search(question):
                detected.append(name)
            continue
        if any(kw in q for kw in ARM_KEYWORDS.get(name, [])):
            detected.append(name)
    # cold review (Cycle 33): browser-vs-websearch mutual exclusivity must also hold
    # when BOTH fire via their own keywords with no URL present (e.g. "browse to the
    # news site and search the web for updates") -- not just the URL-forced case
    # above. Prefer browser (explicit fetch intent) to avoid the same combined-latency
    # problem the URL-precedence rule exists to prevent.
    if 'browser' in detected and 'websearch' in detected:
        detected = [n for n in detected if n != 'websearch']
    return detected


def _resolve_repo_root() -> str:
    # Walk up from arms.py: src/kage/arms.py → src/kage → src → repo root
    # config.home is ~/.kage — its parent is ~ (wrong). Use __file__ instead.
    from pathlib import Path
    return str(Path(__file__).resolve().parent.parent.parent)


_INTERNAL_ARMS: dict[str, dict] = {
    "kage-mcp": {
        "transport": "stdio",
        "command": ["uv", "run", "--project", _resolve_repo_root(), "kage", "mcp", "serve"],
        "tools": ["kage_recall", "kage_remember", "kage_ask", "kage_status"],
        "description": "kage's own MCP server — agent-to-agent bus",
    }
}


async def _call_internal_arm(
    arm_name: str, tool_name: str, input: str, timeout: float = 10.0,
) -> dict:
    """Call a tool on a hardcoded internal arm (not user-configured).
    Raises ValueError for unknown arm_name. Returns tool result as dict."""
    arm = _INTERNAL_ARMS.get(arm_name)
    if arm is None:
        raise ValueError(f"Unknown internal arm: {arm_name!r}")
    ts = _dt.datetime.now().astimezone().isoformat(timespec='seconds')
    try:
        async with asyncio.timeout(timeout):
            server_params = StdioServerParameters(
                command=arm["command"][0], args=arm["command"][1:]
            )
            async with stdio_client(server_params) as (read, write), ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, {"input": input})
                texts = [block.text for block in result.content if hasattr(block, "text")]
                data = "\n".join(texts) if texts else ""
                _privacy._write_audit({
                    "type": "internal_arm_call", "arm": arm_name,
                    "tool": tool_name, "ts": ts, "success": True,
                })
                return {"output": data, "arm": arm_name, "tool": tool_name}
    except Exception as e:
        _privacy._write_audit({
            "type": "internal_arm_call", "arm": arm_name,
            "tool": tool_name, "ts": ts, "success": False,
        })
        return {"output": "", "arm": arm_name, "tool": tool_name, "error": str(e)}


def _resolve_health_timeout(arm: dict, arm_name: str, default: float) -> float:
    raw = arm.get("timeout")
    if raw is None:
        return default
    try:
        value = float(raw)
    except (TypeError, ValueError):
        _privacy._write_audit({"type": "arm_health_bad_timeout", "arm": arm_name, "raw_value": raw, "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
        return default
    if value <= 0 or value > 120.0:
        _privacy._write_audit({"type": "arm_health_bad_timeout", "arm": arm_name, "raw_value": raw, "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
        return default
    return value


async def _check_arm_health(arm_name: str) -> bool:
    arm = runtime.config.data.get('arms', {}).get(arm_name, {})
    if arm.get('transport') == 'shell':
        cmd = arm.get('health_command') or arm.get('command', '')
        if not cmd:
            return False
        try:
            if shlex.split(cmd)[0].rsplit("/", 1)[-1] in _SHELL_INTERPRETERS:
                return False
            timeout = _resolve_health_timeout(arm, arm_name, 30.0)
            proc = subprocess.run(shlex.split(cmd), capture_output=True, text=True, timeout=timeout)  # noqa: ASYNC221 -- sole coroutine on a per-call asyncio.run() loop; nothing to block
            return proc.returncode == 0
        except Exception:
            return False
    if arm.get('transport') == 'http':
        base_url = arm.get('url', 'http://127.0.0.1:8888')
        try:
            timeout = _resolve_health_timeout(arm, arm_name, 30.0)
            _http._get(base_url, timeout=max(1, round(timeout)))
            return True
        except Exception:
            return False
    try:
        timeout = _resolve_health_timeout(arm, arm_name, 30.0)
        async with asyncio.timeout(timeout):
            async with _connect_arm(arm_name) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    await session.list_tools()
        return True
    except Exception:
        return False

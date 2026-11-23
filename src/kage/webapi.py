"""kage webapi -- read-only JSON assembly for the cockpit's /kage/* endpoints (Cycle 36 Slice 0)."""

from __future__ import annotations

import datetime as _dt
import hashlib
import itertools
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import time
import unicodedata
from collections.abc import Callable
from pathlib import Path
from urllib.error import HTTPError, URLError

from kage import arms as _arms
from kage import calendar_write as _calendar_write
from kage import context as _context
from kage import gate as _gate
from kage import http as _http
from kage import identity as _id
from kage import learn as _learn
from kage import librarian as _lib
from kage import monitor as _monitor
from kage import observe as _observe
from kage import runtime as _runtime
from kage import warm as _warm
from kage.http import _usable_token
from kage.index import _reindex_run
from kage.privacy import _write_audit

_FREE_TIER_REQ_CAP_PER_DAY = 50  # ponytail: OpenRouter free-tier req cap; not in API; upgrade: poll /api/v1/keys when exposed

_QUOTA_CACHE: dict[str, tuple[float, dict]] = {}   # ponytail: in-memory, lost on `kage serve` restart. Ceiling: no lock — ThreadingHTTPServer means two simultaneous polls can both miss and both fetch (last-write-wins, cost = one redundant fetch per TTL). Upgrade: per-key threading.Lock or functools.lru_cache single-flight.
_QUOTA_TTL_SEC_OK = 180        # safe polling window for success
_QUOTA_TTL_SEC_ERROR = 30      # fast error recovery; covers 429 backoff or wifi reconnect
# NOTE: must match _CARD_HEADER in scout.py exactly — see test_get_scout_digest_card_regex_matches_scout_module
_SCOUT_CARD_HEADER = re.compile(r"^### \[([^\]]+)\] (.+?)\s*$")
_SCOUT_TIER_RE = re.compile(r"^## Tier (\d+) — (.+?)\s*$")
_SCOUT_SOURCE_RE = re.compile(r"^\*\*Source:\*\* (https?://\S+)\s*$")
_SCOUT_CANDIDATE_X_RE = re.compile(r"^\*\*Cycle candidate:\*\* \[x\]")
_SCOUT_TECH_REL_RE = re.compile(r"^\*\*Tech relevance:\*\* (.+)")
_SCOUT_WHAT_HAPPENED_RE = re.compile(r"^\*\*What happened:\*\* (.+)")
_CLAUDE_UA = "claude-code/2.1.146"   # ponytail: pinned, probed 2026-07-23 via `claude --version`. UA enforcement relaxed (wrong UA returns 200 today); still sending correct UA for honest ID. Ceiling: CLI auto-updates + Anthropic re-enables enforcement. Upgrade: read ~/.claude/version at call time.


def _cached(key: str, compute):
    # ponytail: cache key is provider-only, not identity-scoped. Ceiling: after identity switch, cockpit shows previous identity's quota for up to TTL. Upgrade: include identity id in key or invalidate on switch.
    now = time.time()
    hit = _QUOTA_CACHE.get(key)
    if hit:
        ttl = _QUOTA_TTL_SEC_OK if hit[1].get("available") else _QUOTA_TTL_SEC_ERROR
        if now - hit[0] < ttl:
            return hit[1]
    value = compute()
    _QUOTA_CACHE[key] = (now, value)
    return value


def _redact(text: str, secret: str | None) -> str:
    """Removes a known secret from a message before it is audited or returned."""
    # ponytail: this is belt-and-braces only, and it is correct ONLY because every caller validates its credential through _usable_token first, so the value arriving here is single-line and control-character free; a caller that skips that check gets far weaker protection than this function appears to offer, because a re-encoded or escaped rendering is not matched; the floor of 8 stops a one or two character value from redacting ordinary words out of the message, at the cost that a credential shorter than that is never redacted
    if not isinstance(text, str):
        text = str(text)
    if not secret or not isinstance(secret, str):
        return text
    if len(secret) < 8:
        return text
    text = text.replace(secret, "<redacted>")
    return text


def _claude_slot(config_dir: str | None) -> str:
    """Return the keychain item name for a Claude configuration directory."""
    # ponytail: the derivation mirrors the vendor binary v2.1.280, which hashes the raw CLAUDE_CONFIG_DIR value NFC-normalised and nothing else; two spellings of one directory therefore give two different names, and a bad one fails closed as a false "not logged in" rather than reaching another account; two vendor inputs are not modelled, OAUTH_FILE_SUFFIX and CLAUDE_SECURESTORAGE_CONFIG_DIR, both inert while unset, and the upgrade path is to read them if either is ever set
    if config_dir is None or config_dir == "":
        return "Claude Code-credentials"
    if not isinstance(config_dir, str):
        return "Claude Code-credentials-invalid"
    if "~" in config_dir:
        return "Claude Code-credentials-invalid"
    normalized = unicodedata.normalize("NFC", config_dir)
    hash_obj = hashlib.sha256(normalized.encode("utf-8"))
    hash_hex = hash_obj.hexdigest()
    suffix = hash_hex[:8]
    return f"Claude Code-credentials-{suffix}"


def _claude_token_from_slot(slot: str) -> str | None:
    """Read and parse the Claude OAuth token stored under one keychain item. Never raises."""
    # ponytail: undocumented item name and payload shape; the fall-through chain exists because the nested claudeAiOauth form is what was actually observed and the two flat forms are guesses at what a future version might store; ceiling is that Anthropic renames the item or changes the shape, in which case every caller gets an honest seam rather than a wrong token
    try:
        raw = subprocess.check_output(
            ["security", "find-generic-password", "-s", slot, "-w"],
            stderr=subprocess.DEVNULL, timeout=3,
        ).decode().strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError):
        return None
    # Step 0 probe (2026-07-23): actual structure is
    # {"claudeAiOauth": {"accessToken": "sk-ant-oat01-..."}, "organizationUuid": ..., "mcpOAuth": ...}
    # Fall-through chain handles flat {"accessToken"} / {"access_token"} if structure changes
    try:
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            return None
        claude_oauth = parsed.get("claudeAiOauth")
        if isinstance(claude_oauth, dict):
            access_token = claude_oauth.get("accessToken")
            if access_token and isinstance(access_token, str):
                return _usable_token(access_token)
        access_token = parsed.get("accessToken")
        if access_token and isinstance(access_token, str):
            return _usable_token(access_token)
        access_token = parsed.get("access_token")
        if access_token and isinstance(access_token, str):
            return _usable_token(access_token)
        return None
    except (json.JSONDecodeError, TypeError):
        return _usable_token(raw)


def _claude_oauth_token() -> str | None:
    """Read the Claude Code OAuth token from macOS keychain. Never raises.

    ponytail: undocumented keychain item name and endpoint. Ceiling: Anthropic
    renames item or removes endpoint → all callers return honest-seam.
    Upgrade: watch for a public Anthropic quota API and swap the fetcher body.
    """
    return _claude_token_from_slot("Claude Code-credentials")


def _claude_oauth_token_for(config_dir: str | None) -> str | None:
    """Read the Claude OAuth token for one configuration directory. Never raises."""
    # ponytail: a separate function rather than a parameter on the one above, because seven tests replace that one with a zero-argument lambda and two of them are credential-redaction tests, so adding a parameter would break them where the real function never runs
    return _claude_token_from_slot(_claude_slot(config_dir))


def _is_safe_url(url: str) -> bool:
    # ponytail: only http(s) allowed; anything else (javascript:, data:, file:, ...)
    # is rejected. Scout only writes canonical http URLs from feeds, but the FE
    # renders these as <a href="..."> so a stray scheme is an XSS vector.
    # Upgrade: reuse urllib.parse.urlparse once we have >1 URL-validation site.
    return url.startswith(("http://", "https://")) and " " not in url


def _seat(raw: dict) -> str:
    """Which seat a usage response belongs to: "pro" when any limit is weekly_all, else "uni" when any is weekly_scoped, else "unknown". Order does not matter: the Pro seat also carries a weekly_scoped limit (a model-scoped allowance), so the first weekly kind seen is not the seat."""
    if not isinstance(raw, dict):
        return "unknown"
    limits = raw.get("limits")
    if not isinstance(limits, list):
        return "unknown"
    kinds = set()
    for entry in limits:
        if isinstance(entry, dict):
            kinds.add(entry.get("kind"))
    if "weekly_all" in kinds:
        return "pro"
    if "weekly_scoped" in kinds:
        return "uni"
    return "unknown"


def _labelled_limits(raw: dict) -> list:
    """Every usage limit, titled the way Claude Code's own /usage titles it ("Current session", "Current week (all models)", "Current week (<model>)"). Never raises."""
    if not isinstance(raw, dict):
        return []
    limits = raw.get("limits")
    if not isinstance(limits, list):
        return []
    out = []
    for entry in limits:
        if not isinstance(entry, dict):
            continue
        kind = entry.get("kind")
        if kind == "session":
            group = "session"
            label = None
            title = "Current session"
        elif kind == "weekly_all":
            group = "weekly"
            label = "all models"
            title = "Current week (all models)"
        elif kind == "weekly_scoped":
            group = "weekly"
            scope = entry.get("scope")
            model = scope.get("model") if isinstance(scope, dict) else None
            surface = scope.get("surface") if isinstance(scope, dict) else None
            name = model.get("display_name") if isinstance(model, dict) and isinstance(model.get("display_name"), str) and model.get("display_name").strip() else surface.get("display_name") if isinstance(surface, dict) and isinstance(surface.get("display_name"), str) and surface.get("display_name").strip() else None
            if isinstance(name, str):
                label = name.strip()[:40]
            else:
                label = "scoped"
            if not label:
                label = "scoped"
            title = f"Current week ({label})"
        else:
            continue
        try:
            percent = float(entry.get("percent"))
        except (ValueError, TypeError, OverflowError):
            continue
        if not math.isfinite(percent):
            continue
        resets_at = entry.get("resets_at") if isinstance(entry.get("resets_at"), str) else None
        severity = entry.get("severity")
        if severity not in ("normal", "warning", "critical"):
            severity = "normal"
        binding = entry.get("is_active") is True
        out.append({"title": title, "group": group, "label": label, "percent": percent, "resets_at": resets_at, "severity": severity, "binding": binding})
    return out


def _normalize_quota(raw: dict) -> dict:
    """Normalize the quota response into a standard structure."""
    if not isinstance(raw, dict):
        return {"seat": "unknown", "session": None, "weekly": None, "source": "none", "error": "response was not a mapping"}
    session = None
    weekly = None
    session_origin = None
    weekly_origin = None
    limits = raw.get("limits", [])
    if isinstance(limits, list):
        for entry in limits:
            if not isinstance(entry, dict):
                continue
            if entry.get("kind") == "session":
                percent = None
                if "percent" in entry:
                    try:
                        percent = float(entry["percent"])
                    except (ValueError, TypeError, OverflowError):
                        pass
                resets_at = entry.get("resets_at")
                if percent is not None and session is None:
                    session = {"percent": percent, "resets_at": resets_at, "kind": "session"}
                    session_origin = "limits"
            elif isinstance(entry.get("kind"), str) and (entry.get("kind") or "").startswith("weekly"):
                percent = None
                if "percent" in entry:
                    try:
                        percent = float(entry["percent"])
                    except (ValueError, TypeError, OverflowError):
                        pass
                resets_at = entry.get("resets_at")
                kind = entry.get("kind")
                if percent is not None and (weekly is None or (kind == "weekly_all" and weekly.get("kind") != "weekly_all")):
                    weekly = {"percent": percent, "resets_at": resets_at, "kind": kind}
                    weekly_origin = "limits"
    five_hour = raw.get("five_hour")
    seven_day = raw.get("seven_day")
    if isinstance(five_hour, dict) and session is None:
        percent = None
        if "utilization" in five_hour:
            try:
                percent = float(five_hour["utilization"])
            except (ValueError, TypeError, OverflowError):
                pass
        resets_at = five_hour.get("resets_at")
        if percent is not None:
            session = {"percent": percent, "resets_at": resets_at, "kind": None}
            session_origin = "flat"
    if isinstance(seven_day, dict) and weekly is None:
        percent = None
        if "utilization" in seven_day:
            try:
                percent = float(seven_day["utilization"])
            except (ValueError, TypeError, OverflowError):
                pass
        resets_at = seven_day.get("resets_at")
        if percent is not None:
            weekly = {"percent": percent, "resets_at": resets_at, "kind": None}
            weekly_origin = "flat"
    seat = _seat(raw)
    origins = []
    if session_origin is not None:
        origins.append(session_origin)
    if weekly_origin is not None:
        origins.append(weekly_origin)
    if not origins:
        source = "none"
    elif all(origin == "limits" for origin in origins):
        source = "limits"
    elif all(origin == "flat" for origin in origins):
        source = "flat"
    else:
        source = "mixed"
    if not weekly:
        return {"seat": seat, "session": session, "weekly": weekly, "source": source, "error": "no weekly limit in either shape"}
    return {"seat": seat, "session": session, "weekly": weekly, "source": source, "error": None}


def _same_seat(a: dict, b: dict) -> bool:
    """Check if two quota responses likely come from the same account."""
    # ponytail: two results which both fail to identify themselves can still only be told apart by their numbers; a pair where only one side identifies itself is now answered no, which shows a harmless duplicate row rather than hiding an account; the way to remove both limitations is to compare a stable account identifier taken from the stored credential instead of comparing numbers from the response.
    if not isinstance(a, dict) or not isinstance(b, dict):
        return False
    if not (a.get("session") and a.get("weekly") and b.get("session") and b.get("weekly")):
        return False
    if not (isinstance(a["session"], dict) and isinstance(a["weekly"], dict) and isinstance(b["session"], dict) and isinstance(b["weekly"], dict)):
        return False
    if a.get("seat") and b.get("seat"):
        if a["seat"] != b["seat"]:
            return False
    elif a.get("seat") or b.get("seat"):
        return False
    session_reset_times = [a["session"].get("resets_at"), a["weekly"].get("resets_at"), b["session"].get("resets_at"), b["weekly"].get("resets_at")]
    if not any(session_reset_times):
        return False
    return (a["session"].get("percent") == b["session"].get("percent") and
            a["session"].get("resets_at") == b["session"].get("resets_at") and
            a["weekly"].get("percent") == b["weekly"].get("percent") and
            a["weekly"].get("resets_at") == b["weekly"].get("resets_at"))


def get_claude_quota() -> dict:
    def _fetch():
        token = _claude_oauth_token()
        if not token:
            return {"available": False, "reason": "no Claude Code OAuth token (run: claude login)"}
        try:
            resp = _http._get(
                "https://api.anthropic.com/api/oauth/usage",
                headers={
                    "Authorization": f"Bearer {token}",
                    "anthropic-beta": "oauth-2025-04-20",
                    "User-Agent": _CLAUDE_UA,
                },
                timeout=10,
            )
            data = json.loads(resp)
            result = {
                "available": True,
                "five_hour": data.get("five_hour"),
                "seven_day": data.get("seven_day"),
                "seven_day_opus": data.get("seven_day_opus"),
                "seven_day_sonnet": data.get("seven_day_sonnet"),
                "fetched_at": time.time(),
            }
            _write_audit({"type": "quota_check", "provider": "claude", "outcome": "ok", "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return result
        except HTTPError as exc:
            _write_audit({"type": "quota_check", "provider": "claude", "outcome": "error", "reason": f"HTTP {exc.code}", "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return {"available": False, "reason": f"HTTP {exc.code}"}
        except URLError as exc:
            _write_audit({"type": "quota_check", "provider": "claude", "outcome": "error", "reason": f"network: {exc.reason!s}", "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return {"available": False, "reason": f"network: {exc.reason!s}"}
        except Exception as exc:
            _write_audit({"type": "quota_check", "provider": "claude", "outcome": "error", "reason": _redact(str(exc), token), "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return {"available": False, "reason": _redact(str(exc), token)}
    return _cached("claude", _fetch)


# ponytail: two known slots, the default one and ~/.claude-pro; ceiling is a third config dir, which is never read; upgrade path is to list the keychain items named "Claude Code-credentials*"
_CLAUDE_SLOT_DIRS = (None, str(Path.home() / ".claude-pro"))


def _claude_slot_quota(config_dir: str | None) -> dict:
    """What one keychain slot's login reports: which seat it is and its usage windows. Cached per slot, so both seats share one request. Never raises."""
    def _fetch() -> dict:
        out = {"available": False, "seat": None, "session": None, "weekly": None, "signed_out": False, "error": None, "limits": []}
        token = _claude_oauth_token_for(config_dir)
        if token is None:
            return out
        try:
            response = _http._get("https://api.anthropic.com/api/oauth/usage", headers={"Authorization": f"Bearer {token}", "anthropic-beta": "oauth-2025-04-20", "User-Agent": _CLAUDE_UA}, timeout=10)
            data = json.loads(response)
        except HTTPError as exc:
            if exc.code == 401:
                out["signed_out"] = True
            else:
                out["error"] = f"HTTP {exc.code}"
            return out
        except URLError as exc:
            out["error"] = f"network: {exc.reason!s}"
            return out
        except Exception as exc:
            out["error"] = _redact(str(exc), token)
            return out
        q = _normalize_quota(data)
        out["available"] = True
        out["seat"] = q["seat"]
        out["session"] = q["session"]
        out["weekly"] = q["weekly"]
        out["limits"] = _labelled_limits(data)
        return out
    return _cached(f"claude-slot-{_claude_slot(config_dir)}", _fetch)


def get_claude_seat_quota(seat: str) -> dict:
    """One Claude seat's session and weekly usage, or why it is not active. Never raises except on an unknown seat."""
    if seat not in ("uni", "pro"):
        raise ValueError(f"unknown seat: {seat!r}")
    def _fetch() -> dict:
        result = {"seat": seat, "available": False, "active": False, "session": None, "weekly": None, "reason": None, "error": None, "limits": []}
        def audit(outcome, reason=None):
            record = {"type": "quota_check", "provider": "claude", "seat": seat, "outcome": outcome, "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")}
            if reason is not None:
                record["reason"] = reason
            _write_audit(record)
        slots = [_claude_slot_quota(d) for d in _CLAUDE_SLOT_DIRS]
        for s in slots:
            if s["available"] and s["seat"] == seat:
                if s["session"] is None and s["weekly"] is None:
                    result["error"] = "no usage windows in the response"
                    audit("error", result["error"])
                    return result
                result["available"] = True
                result["active"] = True
                result["session"] = s["session"]
                result["weekly"] = s["weekly"]
                result["limits"] = s["limits"]
                audit("ok")
                return result
        errors = [s["error"] for s in slots if s["error"]]
        if errors:
            result["error"] = errors[0]
            audit("error", errors[0])
            return result
        answered = sorted({s["seat"] for s in slots if s["available"]})
        if answered:
            known = [a for a in answered if a != "unknown"]
            if known:
                result["reason"] = f"not in use here: this Mac is signed in as the {', '.join(known)} seat"
                audit("seat_mismatch")
                return result
            else:
                result["reason"] = "signed in here, but the usage response does not say which seat it is"
                audit("seat_unknown")
                return result
        if any(s["signed_out"] for s in slots):
            result["reason"] = "signed out here: active when this account is in use"
            audit("inactive")
            return result
        result["reason"] = "no token for this seat on this Mac"
        return result
    return _cached(f"claude-seat-{seat}", _fetch)


def _gemini_oauth_token() -> tuple[str | None, str | None]:
    """Return (token, reason). Exactly one is non-None. Never raises.

    ponytail: expiry_date unit assumed milliseconds since epoch — Step 0 probe
    confirmed gemini-cli not installed on this machine (no file to probe).
    Ceiling: unit mismatch silently misfires on token expiry check. Upgrade:
    probe unit on first read and hard-code; long-term key on observed type.
    ponytail: no refresh — expired token returns honest-seam, user re-auths
    via gemini-cli. Upgrade: refresh using client credentials from gemini-cli pkg.
    """
    path = Path.home() / ".gemini" / "oauth_creds.json"
    if not path.exists():
        return None, "no Gemini CLI OAuth token — install gemini-cli and run `gemini-cli auth login`"
    try:
        raw = path.read_text()
    except PermissionError:
        return None, "cannot read ~/.gemini/oauth_creds.json (permission denied)"
    except OSError as exc:
        return None, f"cannot read ~/.gemini/oauth_creds.json ({exc})"
    try:
        creds = json.loads(raw)
    except json.JSONDecodeError:
        return None, "~/.gemini/oauth_creds.json is not valid JSON (re-auth with gemini-cli)"
    if creds.get("expiry_date", 0) < int(time.time() * 1000):
        return None, "Gemini CLI OAuth token expired (re-auth: `gemini-cli auth login`)"
    token = creds.get("access_token")
    if not token:
        return None, "~/.gemini/oauth_creds.json missing access_token field (schema drift?)"
    if not _usable_token(token):
        return None, "~/.gemini/oauth_creds.json access_token is not a usable header value"
    return token, None


def get_gemini_quota() -> dict:
    def _fetch():
        token, reason = _gemini_oauth_token()
        if not token:
            _write_audit({"type": "quota_check", "provider": "gemini", "outcome": "error", "reason": reason, "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return {"available": False, "reason": reason}
        try:
            resp = _http._post_json(
                "https://cloudcode-pa.googleapis.com/v1internal:retrieveUserQuota",
                payload={},
                headers={"Authorization": f"Bearer {token}"},
                timeout=10,
            )
            result = {
                "available": True,
                "quotas": resp.get("quotas", []),
                "fetched_at": time.time(),
            }
            _write_audit({"type": "quota_check", "provider": "gemini", "outcome": "ok", "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return result
        except HTTPError as exc:
            _write_audit({"type": "quota_check", "provider": "gemini", "outcome": "error", "reason": f"HTTP {exc.code}", "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return {"available": False, "reason": f"HTTP {exc.code}"}
        except URLError as exc:
            _write_audit({"type": "quota_check", "provider": "gemini", "outcome": "error", "reason": f"network: {exc.reason!s}", "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return {"available": False, "reason": f"network: {exc.reason!s}"}
        except Exception as exc:
            _write_audit({"type": "quota_check", "provider": "gemini", "outcome": "error", "reason": _redact(str(exc), token), "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds")})
            return {"available": False, "reason": _redact(str(exc), token)}
    return _cached("gemini", _fetch)


def get_status(cfg: dict) -> dict:
    identity, project, source = _context._resolve_context(None, None)
    conn = None
    session_turns = 0
    try:
        conn = _runtime.store.connect()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM session_turns WHERE deleted=0")
        result = cursor.fetchone()
        if result:
            session_turns = result[0]
    except sqlite3.Error:
        session_turns = 0
    finally:
        if conn:
            conn.close()
    try:
        import psutil
        ram_percent = psutil.virtual_memory().percent
    except Exception:
        ram_percent = None
    try:
        monitor_running = _monitor.is_running(Path.home())
    except Exception:
        monitor_running = False
    mask_restored_count = 0
    for rec in _read_audit_lines():
        if rec.get("type") != "chat_dispatch":
            continue
        ts = rec.get("ts", "")
        if ts and ts >= _PROCESS_START_ISO:
            mask_restored_count += rec.get("substitution_count", 0)
    return {"identity": identity, "project": project, "project_source": source, "session_turns": session_turns, "ram_percent": ram_percent, "monitor_running": monitor_running, "mask_restored_count": mask_restored_count}


def get_providers(cfg: dict) -> list[str]:
    """All configured provider keys, sorted -- the cockpit's model-pin menu reads this
    directly so it can never list a name that doesn't match a real routable destination."""
    return sorted(cfg.get("providers", {}).keys())


def get_openrouter_usage(cfg: dict) -> dict:
    """Real remaining-credit readout for the OpenRouter account backing every openrouter-*
    provider (they share one account-level key/quota). The only configured provider family
    with a genuine API for this -- never fabricated, always returns available=False + a
    reason on any failure instead of guessing."""
    providers = cfg.get("providers", {})
    env_var = None
    for provider in providers.values():
        if "base_url" in provider and "openrouter" in provider["base_url"]:
            env_var = provider.get("api_key_env")
            break
    if not env_var:
        return {"available": False, "reason": "no openrouter provider configured"}
    api_key = os.environ.get(env_var)
    if not api_key:
        return {"available": False, "reason": f"{env_var} not set"}
    if not _usable_token(api_key):
        return {"available": False, "reason": f"{env_var} is not a usable header value"}
    try:
        resp = _http._get("https://openrouter.ai/api/v1/auth/key", headers={"Authorization": f"Bearer {api_key}"})
        data = json.loads(resp).get("data", {})
        is_free_tier = data.get("is_free_tier")

        # Count today's openrouter-* dispatches from audit.jsonl (covers kage ask + kage serve)
        today_str = _dt.datetime.now().astimezone().date().isoformat()
        req_today = sum(
            1 for dest, ts in _read_dispatch_turns()
            if dest and dest.startswith("openrouter-") and ts and ts[:10] == today_str
        )

        result = {
            "available": True,
            "is_free_tier": is_free_tier,
            "usage": data.get("usage"),
            "usage_daily": data.get("usage_daily"),
            "usage_weekly": data.get("usage_weekly"),
            "usage_monthly": data.get("usage_monthly"),
            "limit": data.get("limit"),
            "limit_remaining": data.get("limit_remaining"),
            "free_tier_req_used_today": req_today,
            "note": "per-model daily caps not exposed by OpenRouter API; counts from audit.jsonl (all surfaces)",
        }
        if is_free_tier and _FREE_TIER_REQ_CAP_PER_DAY:
            result["free_tier_req_cap_per_day"] = _FREE_TIER_REQ_CAP_PER_DAY
            result["pct_used_today"] = round(100 * req_today / _FREE_TIER_REQ_CAP_PER_DAY)
        elif result.get("limit") and result.get("limit_remaining") is not None:
            used = result["limit"] - result["limit_remaining"]
            result["pct_used"] = round(100 * used / result["limit"])
        return result
    except Exception as exc:
        return {"available": False, "reason": _redact(str(exc), api_key)}


def get_claude_usage_summary() -> dict:
    from kage import claude_usage
    return claude_usage.get_claude_usage()


def get_doctor() -> dict:
    checks = []
    # a. store layout
    store_layout_ok = _runtime.config.home.exists() and _runtime.config.memory_dir.exists() and _runtime.config.index_dir.exists()
    checks.append({"ok": store_layout_ok, "label": "store layout (~/.kage)", "detail": "run: kage init" if not store_layout_ok else ""})

    # b. config readable
    try:
        json.loads(_runtime.config.config_path.read_text())
        config_readable_ok = True
    except (OSError, ValueError):
        config_readable_ok = False
    checks.append({"ok": config_readable_ok, "label": "config.json readable", "detail": "run: kage init" if not config_readable_ok else ""})

    # c. database + schema
    db_ok = False
    idx_count = 0
    try:
        if _runtime.config.db_path.exists():
            conn = _runtime.store.connect()
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")
            tables = {row[0] for row in cursor.fetchall()}
            if {"memories", "memory_fts"}.issubset(tables):
                cursor.execute("SELECT count(*) FROM memories")
                idx_count = cursor.fetchone()[0]
                db_ok = True
            conn.close()
    except sqlite3.Error:
        db_ok = False
    checks.append({"ok": db_ok, "label": "database + schema", "detail": "run: kage init" if not db_ok else ""})

    # d. markdown<->index consistency
    if _runtime.config.memory_dir.exists():
        md_count = sum(1 for _ in _runtime.config.memory_dir.glob("*.md"))
    else:
        md_count = 0
    consistent = db_ok and md_count == idx_count
    checks.append({"ok": consistent, "label": f"markdown <-> index consistent ({md_count} files / {idx_count} rows)", "detail": "index drifted -- run: kage reindex" if not consistent else ""})

    # e. identity tags canonical
    if db_ok:
        orphans = []
        try:
            conn = _runtime.store.connect()
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT identity FROM memory_identities")
            tags = [row[0] for row in cursor.fetchall()]
            conn.close()
            for tag in tags:
                entry = _id.get_identity(tag)
                canonical = tag if entry is None else entry.get("group", tag)
                if tag != canonical:
                    orphans.append(tag)
            if orphans:
                checks.append({"ok": False, "label": "identity tags canonical", "detail": f"Found {len(orphans)} orphan tags: {', '.join(orphans)}. Run 'kage identity repair'."})
            else:
                checks.append({"ok": True, "label": "identity tags canonical", "detail": ""})
        except _id.RegistryCorruptError as e:
            checks.append({"ok": False, "label": "identity tags canonical", "detail": f"Registry is corrupt: {e}."})
        except sqlite3.Error:
            checks.append({"ok": True, "label": "identity tags canonical", "detail": ""})
    else:
        checks.append({"ok": True, "label": "identity tags canonical", "detail": ""})

    # f. disk space
    if _runtime.config.home.exists():
        free_gb = shutil.disk_usage(_runtime.config.home).free / 1e9
    else:
        free_gb = shutil.disk_usage(Path.home()).free / 1e9
    disk_space_ok = free_gb >= 1.0
    checks.append({"ok": disk_space_ok, "label": f"disk space ({free_gb:.1f} GB free)", "detail": "low disk -- free up space" if not disk_space_ok else ""})

    # g. screen recording permission (only checked if observe_vision_enabled is True)
    try:
        from kage import runtime as _webapi_rt
        if _webapi_rt.config.data.get("observe_vision_enabled", False):
            import os as _os
            import sys as _sys
            import tempfile as _tempfile
            _ntf = _tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            _tmp = _ntf.name
            _ntf.close()
            _sr = subprocess.run(
                ["screencapture", "-x", "-R", "0,0,1,1", _tmp],
                capture_output=True, timeout=5, check=False,
            )
            screen_ok = _sr.returncode == 0 and Path(_tmp).exists()
            try:
                _os.unlink(_tmp)
            except OSError:
                pass
            checks.append({
                "ok": screen_ok,
                "label": "screen recording permission",
                "detail": f"grant Screen Recording to '{_sys.executable}' via System Settings → Privacy → Screen & System Audio Recording" if not screen_ok else "",
            })
    except Exception:
        pass

    # h. JXA automation permission
    if shutil.which("osascript"):
        try:
            _jxa = subprocess.run(
                ["osascript", "-l", "JavaScript", "-e", "Application('System Events').name()"],
                capture_output=True, timeout=2, check=False,
            )
            jxa_ok = _jxa.returncode == 0
            checks.append({
                "ok": jxa_ok,
                "label": "JXA automation permission",
                "detail": "grant Automation permission via System Settings → Privacy → Automation" if not jxa_ok else "",
            })
        except Exception:
            checks.append({"ok": False, "label": "JXA automation permission", "detail": "osascript not found"})

    # alerts
    alerts = []
    try:
        conn = _runtime.store.connect()
        cursor = conn.cursor()
        cursor.execute("SELECT level, msg, created_at FROM monitor_alerts WHERE resolved=0 ORDER BY created_at DESC LIMIT 5")
        alerts = [{"level": row[0], "msg": row[1], "ts": row[2]} for row in cursor.fetchall()]
        conn.close()
    except sqlite3.Error:
        alerts = []

    return {"checks": checks, "alerts": alerts}


def get_audit(day: str | None = None, kind: str | None = None, fail_only: bool = False, limit: int = 200, identity: str | None = None) -> dict:
    path = _runtime.config.home / "audit.jsonl"
    if not path.exists():
        return {"rows": [], "total": 0}
    rows = []
    try:
        with open(path, "r") as f:
            for line in reversed(f.readlines()):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                ts = record.get("ts", "")
                if day is not None and not ts.startswith(day):
                    continue
                rec_type = record.get("type") or record.get("event") or ""
                if kind is not None and kind not in rec_type:
                    continue
                if fail_only:
                    is_failure = (record.get("ok") is False) or ("fail" in rec_type) or ("block" in rec_type) or ("dropped" in rec_type)
                    if not is_failure:
                        continue
                if identity is not None and record.get("identity") != identity:
                    continue
                rows.append(record)
                if len(rows) >= limit:
                    break
    except OSError:
        return {"rows": [], "total": 0}
    return {"rows": rows, "total": len(rows)}


def get_sessions(identity: str = "personal", limit: int = 50) -> dict:
    conn = None
    try:
        conn = _runtime.store.connect()
        conn.row_factory = sqlite3.Row
        cursor = conn.execute(
            "SELECT st.content, st.role, st.destination, st.model, st.ts, s.identity, s.project "
            "FROM session_turns st JOIN sessions s ON s.session_id = st.session_id "
            "WHERE s.identity = ? AND st.deleted = 0 AND s.deleted = 0 "
            "ORDER BY st.ts DESC LIMIT ?",
            (identity, limit),
        )
        turns = [dict(row) for row in cursor.fetchall()]
        return {"turns": turns}
    except sqlite3.Error:
        return {"turns": []}
    finally:
        if conn:
            conn.close()


def get_queue(identity: str | None = None) -> dict:
    try:
        librarian_items = _lib.list_pending_approvals()
    except Exception:
        librarian_items = []
    if identity is not None:
        librarian_items = [item for item in librarian_items if item.get("write_identity") == identity]
    try:
        privacy_items = [p for p in _gate.load_queue() if p.get("status") == "pending"]
    except Exception:
        privacy_items = []
    if identity is not None:
        # privacy queue entries carry no identity field today -- fail closed
        # (exclude) rather than guess which identity a masked value belongs to
        privacy_items = []
    learn_items = []
    pending_path = _runtime.config.home / "pending_learned.json"
    if pending_path.exists():
        try:
            pending = json.loads(pending_path.read_text())
            for task_class_key, prompt_data in pending.items():
                one_item = {"task_class": task_class_key}
                one_item.update(prompt_data)
                learn_items.append(one_item)
        except (OSError, ValueError):
            learn_items = []
    try:
        calendar_items = _calendar_write.get_queue()
    except Exception:
        calendar_items = []
    if identity is not None:
        # calendar proposals carry no identity field today (A7, deferred) --
        # fail closed (exclude) rather than guess or leak
        calendar_items = []
    return {
        "librarian": librarian_items,
        "calendar": calendar_items,
        "privacy": privacy_items,
        "learn": learn_items,
    }


def post_queue_approve(approval_id: str) -> dict:
    try:
        result = _lib.approve(approval_id)
        return {"ok": result}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def post_queue_reject(approval_id: str, reason: str = "") -> dict:
    try:
        result = _lib.reject_approval(approval_id, reason)
        return {"ok": result}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def post_calendar_approve(proposal_id: str) -> dict:
    if "/" in proposal_id or ".." in proposal_id:
        return {"ok": False, "error": "invalid proposal_id"}
    try:
        result = _calendar_write.approve(proposal_id)
        return {"ok": True, "proposal": result}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def post_calendar_reject(proposal_id: str) -> dict:
    if "/" in proposal_id or ".." in proposal_id:
        return {"ok": False, "error": "invalid proposal_id"}
    try:
        result = _calendar_write.reject(proposal_id)
        return {"ok": True, "proposal": result}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def post_monitor_pause() -> dict:
    try:
        result = _monitor.pause(Path.home())
        return {"ok": result}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def post_monitor_resume() -> dict:
    try:
        result = _monitor.resume(Path.home())
        return {"ok": result}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def get_monitor_digest(days_back: int = 0, identity: str = "personal") -> dict:
    monitor_dir = _runtime.config.home / "monitor"
    date_str = (_dt.date.today() - _dt.timedelta(days=days_back)).isoformat()
    path = monitor_dir / f"{date_str}.md"
    try:
        content = path.read_text()
    except OSError:
        content = ""
    return {"date": date_str, "markdown": content, "wc": len(content.split()), "identity": identity}


def get_scout_digest(days_back: int = 0) -> dict:
    """Read a Scout digest from disk and parse card headers.

    Returns:
        {
            "date": "2026-07-27",
            "mode": "today" | "past" | "bootstrap" | "empty",
            "path": "/Users/.../scout/2026-07-27.md" | "",
            "wc": 3421,
            "markdown": "# Scout Report — ...",
            "cards": [
                {
                    "tier": 1,
                    "source": "arxiv",
                    "title": "...",
                    "url": "https://...",       # "" if missing or fails _is_safe_url
                    "cycle_candidate": True,
                    "excerpt": "...",           # "" if field absent
                    "body": "...",              # raw card body text (for detail expander)
                },
            ],
            "tier_headings": {"1": "Tier 1 — Actionable", "2": "Tier 2 — Good to Know"},
            "counts": {"tier1": 12, "tier2": 11, "total": 23, "with_url": 21, "without_url": 2, "candidates": 8},
        }
    """
    # ponytail: no identity filter — Scout writes one file per day, project is stamped in
    # the report header. Upgrade: if a second identity ever runs its own Scout, tag the
    # path with identity in scout.py._write_report and thread it here.
    scout_dir = _runtime.config.home / "scout"
    target_date = _dt.date.today() - _dt.timedelta(days=days_back)
    date_str = target_date.isoformat()
    path = scout_dir / f"{date_str}.md"

    _empty_counts = {"tier1": 0, "tier2": 0, "total": 0, "with_url": 0, "without_url": 0, "candidates": 0}

    if path.exists():
        try:
            content = path.read_text()
        except OSError:
            content = ""
        mode = "today" if days_back == 0 else "past"
    elif days_back == 0:
        bootstrap_path = scout_dir / "bootstrap.md"
        if bootstrap_path.exists():
            try:
                content = bootstrap_path.read_text()
            except OSError:
                content = ""
            mode = "bootstrap"
            path = bootstrap_path
        else:
            content = ""
            mode = "empty"
    else:
        content = ""
        mode = "empty"

    if mode in ("bootstrap", "empty") or not content:
        return {
            "date": date_str,
            "mode": mode,
            "path": str(path) if mode != "empty" and path.exists() else "",
            "wc": len(content.split()) if content else 0,
            "markdown": content,
            "cards": [],
            "tier_headings": {},
            "counts": _empty_counts,
        }

    cards: list[dict] = []
    tier_headings: dict[str, str] = {}
    current_tier = 0
    current_card: dict | None = None
    current_body: list[str] = []

    def _finalize(card: dict, body: list[str]) -> None:
        url = ""
        for bl in body:
            m = _SCOUT_SOURCE_RE.match(bl)
            if m and _is_safe_url(m.group(1)):
                url = m.group(1)
                break
        cycle_candidate = any(_SCOUT_CANDIDATE_X_RE.match(bl) for bl in body)
        excerpt = ""
        if card["tier"] == 1:
            for bl in body:
                m = _SCOUT_TECH_REL_RE.match(bl)
                if m:
                    text = m.group(1).strip()
                    if len(text) > 200:
                        text = text[:200].rsplit(" ", 1)[0] + "…"
                    excerpt = text
                    break
        else:
            for bl in body:
                m = _SCOUT_WHAT_HAPPENED_RE.match(bl)
                if m:
                    text = m.group(1).strip()
                    if len(text) > 200:
                        text = text[:200].rsplit(" ", 1)[0] + "…"
                    excerpt = text
                    break
        card["url"] = url
        card["cycle_candidate"] = cycle_candidate
        card["excerpt"] = excerpt
        card["body"] = "\n".join(body)
        cards.append(card)

    for line in content.splitlines():
        tier_m = _SCOUT_TIER_RE.match(line)
        if tier_m:
            if current_card is not None:
                _finalize(current_card, current_body)
                current_card = None
                current_body = []
            current_tier = int(tier_m.group(1))
            tier_headings[str(current_tier)] = f"Tier {current_tier} — {tier_m.group(2).strip()}"
            continue
        card_m = _SCOUT_CARD_HEADER.match(line)
        if card_m:
            if current_card is not None:
                _finalize(current_card, current_body)
            current_card = {
                "tier": current_tier,
                "source": card_m.group(1),
                "title": card_m.group(2).strip(),
                "url": "",
                "cycle_candidate": False,
                "excerpt": "",
                "body": "",
            }
            current_body = []
            continue
        if current_card is not None:
            current_body.append(line)

    if current_card is not None:
        _finalize(current_card, current_body)

    counts = {
        "tier1": sum(1 for c in cards if c["tier"] == 1),
        "tier2": sum(1 for c in cards if c["tier"] == 2),
        "total": len(cards),
        "with_url": sum(1 for c in cards if c["url"]),
        "without_url": sum(1 for c in cards if not c["url"]),
        "candidates": sum(1 for c in cards if c["cycle_candidate"]),
    }
    return {
        "date": date_str,
        "mode": mode,
        "path": str(path),
        "wc": len(content.split()),
        "markdown": content,
        "cards": cards,
        "tier_headings": tier_headings,
        "counts": counts,
    }


def get_monitor_activity(hours: float = 24, identity: str = "personal") -> dict:
    events = _observe.read_observe_log(hours)
    events = [e for e in events if e.get("identity", "personal") == identity]
    apps: dict[str, dict] = {}
    for ev in sorted(events, key=lambda e: e.get("ts", 0)):
        key = ev.get("bundle") or ev.get("app") or "unknown"
        entry = apps.setdefault(key, {"name": ev.get("app") or key, "bundle": key, "seconds": 0.0, "last_seen": 0.0})
        entry["seconds"] += max(ev.get("duration", 0.0), 10.0)  # ponytail: floor at _POLL_INTERVAL for zero-duration events
        entry["last_seen"] = max(entry["last_seen"], ev.get("ts", 0.0))
    ts_sorted = sorted(ev.get("ts", 0) for ev in events)
    afk_gap_count = sum(1 for a, b in itertools.pairwise(ts_sorted) if b - a > 180)
    total_seconds = sum(e["seconds"] for e in apps.values())
    top = sorted(apps.values(), key=lambda e: e["seconds"], reverse=True)
    return {
        "apps": [{"name": e["name"], "bundle": e["bundle"], "minutes": round(e["seconds"] / 60, 1), "last_seen": e["last_seen"]} for e in top],
        "total_active_minutes": round(total_seconds / 60, 1),
        "afk_gap_count": afk_gap_count,
        "identity": identity,
    }


def get_monitor_observations(hours: float = 1, limit: int = 50, identity: str = "personal") -> dict:
    events = _observe.read_observe_log(hours)
    events = [e for e in events if e.get("identity", "personal") == identity]
    events.sort(key=lambda e: e.get("ts", 0), reverse=True)
    return {"events": events[:limit], "total": len(events), "identity": identity}


def get_learn() -> dict:
    learned_path = _runtime.config.home / "learned_prompts.json"
    state_path = _runtime.config.home / "learn_state.json"
    pending_path = _runtime.config.home / "pending_learned.json"

    learned = {}
    if learned_path.exists():
        try:
            learned = json.loads(learned_path.read_text())
        except (OSError, ValueError):
            learned = {}

    state = {}
    if state_path.exists():
        try:
            state = json.loads(state_path.read_text())
        except (OSError, ValueError):
            state = {}

    pending_count = 0
    if pending_path.exists():
        try:
            pending_count = len(json.loads(pending_path.read_text()))
        except (OSError, ValueError):
            pending_count = 0

    versions = {task_class: data.get("active") for task_class, data in learned.items()}
    return {
        "versions": versions,
        "last_learn_correction_count": state.get("last_learn_correction_count", 0),
        "pending_count": pending_count,
    }


def post_learn_accept(task_class: str | None = None) -> dict:
    try:
        result = _learn.accept_pending(task_class, home=_runtime.config.home)
        return result
    except Exception as e:
        return {"ok": False, "error": str(e)}


def post_learn_rollback(task_class: str) -> dict:
    try:
        result = _learn.rollback(task_class, home=_runtime.config.home)
        return result
    except Exception as e:
        return {"ok": False, "error": str(e)}


def post_reindex(force: bool = False) -> dict:
    try:
        result = _reindex_run(force=force)
        return result
    except Exception as e:
        return {"ok": False, "error": str(e)}


def post_privacy_vault(entry_id: str) -> dict:
    try:
        result = _gate.vault_queue_entry(entry_id)
        return result
    except Exception as e:
        return {"ok": False, "error": str(e)}


def post_privacy_skip(entry_id: str) -> dict:
    try:
        result = _gate.skip_queue_entry(entry_id)
        return result
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _parse_calendar_events(raw: str | None) -> list[dict]:
    """Parse calendar_arm.scpt's raw text output into structured {time, title, tag}
    entries, keeping only events whose start date is today (the script also
    returns tomorrow's events for the warm-tier producer's use)."""
    # ponytail: parses AppleScript's locale-formatted "date as string" output
    # (e.g. "Wednesday, July 15, 2026 at 2:00:00 PM"). Ceiling: only correct on
    # an en-US-formatted Mac; a parse failure silently drops the event (honest
    # empty, never fabricated) rather than raising. Upgrade: switch
    # calendar_arm.scpt to emit numeric/ISO fields instead of a display string.
    if not raw or raw.strip() == "No events today or tomorrow.":
        return []
    today = _dt.datetime.now().date()
    events = []
    blocks = raw.strip().split("\n\n")
    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        title = lines[0]
        start = None
        end = None
        for ln in lines[1:]:
            if ln.startswith("start:"):
                start = ln.split(":", 1)[1].strip()
            elif ln.startswith("end:"):
                end = ln.split(":", 1)[1].strip()
        if not start:
            continue
        try:
            start_dt = _dt.datetime.strptime(start, "%A, %B %d, %Y at %I:%M:%S %p")
        except ValueError:
            continue
        if start_dt.date() != today:
            continue
        tag = ""
        if end:
            try:
                end_dt = _dt.datetime.strptime(end, "%A, %B %d, %Y at %I:%M:%S %p")
                mins = int((end_dt - start_dt).total_seconds() // 60)
                if mins >= 60:
                    hours = mins // 60
                    rem = mins % 60
                    tag = f"{hours}h{rem}m" if rem else f"{hours}h"
                elif mins > 0:
                    tag = f"{mins}m"
            except ValueError:
                tag = ""
        events.append({"time": start_dt.strftime("%H:%M"), "title": title, "tag": tag})
    events.sort(key=lambda e: e["time"])
    return events


def get_warm(identity: str = "personal") -> dict:
    try:
        facts = _warm.active_facts(_runtime.config.warm_path, identity)
    except Exception:
        facts = []
    return {"facts": [f.to_dict() for f in facts]}


def _read_morning_brief(identity: str) -> dict | None:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", identity):
        return None
    brief_dir = _runtime.config.home / "state" / "morning"
    brief_path = brief_dir / f"{identity}.md"
    try:
        if brief_path.resolve().parent != brief_dir.resolve():
            return None
    except (OSError, RuntimeError):
        return None
    try:
        with brief_path.open("r", encoding="utf-8") as f:
            # ponytail: 256 KB cap -- a runaway brief file must not cost GBs; a truncated last line is acceptable. Upgrade path: stream-parse and stop at the cap on a line boundary.
            content = f.read(256000)
    except (OSError, UnicodeDecodeError):
        return None
    todos = []
    non_todos = []
    for line in content.splitlines():
        match = re.match(r"^\s*[-*] \[( |x|X)\] (?:(\d{4}-\d{2}-\d{2})\s+(?=\S))?(.+)$", line)
        if match:
            mark = match.group(1)
            date_str = match.group(2)
            text = match.group(3).strip()
            done = mark in ("x", "X")
            date = None
            if date_str:
                try:
                    _dt.date.fromisoformat(date_str)
                    date = date_str
                except ValueError:
                    text = f"{date_str} {text}".strip()
            todos.append({"text": text, "done": done, "date": date, "source": "brief"})
        else:
            non_todos.append(line)
    brief = "\n".join(non_todos).strip()
    return {"todos": todos, "brief": brief}


async def get_today(identity: str = "personal") -> dict:
    try:
        raw = await _arms._call_arm("calendar", "today's events", identity)
    except Exception:
        raw = None
    events = _parse_calendar_events(raw)
    brief = _read_morning_brief(identity)
    if brief is None:
        return {"events": events, "todos": [], "todos_synthetic": True, "brief": None}
    else:
        return {"events": events, "todos": brief["todos"], "todos_synthetic": False, "brief": brief["brief"]}


_PROCESS_START_ISO = _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def _read_audit_lines() -> list[dict]:
    path = _runtime.config.home / "audit.jsonl"
    if not path.exists():
        return []
    records = []
    try:
        with open(path, "r") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except OSError:
        return []
    return records


def _read_dispatch_turns() -> list[tuple[str, str]]:
    """(destination, ts) from all dispatch events in audit.jsonl.

    Three audit event shapes coexist:
      cli.py (kage ask / chat REPL): {"outcome": "dispatched"|"dispatched_fallback", "provider": ..., "ts": ...}
      engine.py (kage serve):        {"type": "chat_dispatch", "destination": ..., "ts": ...}
      MCP (kage_ask MCP server):     {"outcome": "dispatched_mcp"|"dispatched_mcp_session", "provider": ..., "ts": ...}
    ponytail: plain-local kage ask calls (Ollama, no cloud) write no success event;
    they remain uncounted here. Upgrade: add a success audit event to cli.py Ollama path.
    """
    pairs = []
    for rec in _read_audit_lines():
        ts = rec.get("ts")
        if not ts:
            continue
        if rec.get("type") == "chat_dispatch":
            dest = rec.get("destination")
        elif rec.get("outcome") in ("dispatched", "dispatched_fallback", "dispatched_mcp", "dispatched_mcp_session"):
            dest = rec.get("provider")
        else:
            continue
        if dest:
            pairs.append((dest, ts))
    return pairs


def get_limits() -> list[dict]:
    """Cloud provider call-counts (session/week/total) from audit.jsonl --
    covers kage ask, kage chat REPL, kage serve, and MCP kage_ask.
    Local (ollama) destinations are excluded -- this panel is cloud-only,
    a call-count readout, never a %-of-quota claim (kage keeps no quota ledger).
    """
    cfg_providers = {}
    try:
        cfg_providers = json.loads(_runtime.config.config_path.read_text()).get("providers", {})
    except (OSError, ValueError):
        cfg_providers = {}

    now = _dt.datetime.now().astimezone()
    week_cutoff = (now - _dt.timedelta(days=7)).isoformat(timespec="seconds")

    counts: dict[str, dict[str, int]] = {}
    for destination, ts in _read_dispatch_turns():
        if not destination or destination == "ollama":
            continue
        bucket = counts.setdefault(destination, {"session": 0, "week": 0, "total": 0})
        bucket["total"] += 1
        if ts and ts >= week_cutoff:
            bucket["week"] += 1
        if ts and ts >= _PROCESS_START_ISO:
            bucket["session"] += 1

    # ponytail: vendor family is derived from the config-key naming CONVENTION
    # (split on first "-", e.g. "openrouter-reason" -> family "openrouter"), not
    # from real vendor metadata -- kage has none. Ceiling: a provider key added
    # without a "-" separator groups as its own single-model family (matches
    # today's "mistral"/"fireworks" single-model providers). Upgrade: an explicit
    # "vendor" field per provider in config.json if this heuristic ever misgroups.
    families: dict[str, dict] = {}
    for provider_key, win_counts in counts.items():
        family = provider_key.split("-", 1)[0] if "-" in provider_key else provider_key
        model_label = provider_key.split("-", 1)[1] if "-" in provider_key else provider_key
        entry = families.setdefault(family, {"provider": family, "models": []})
        entry["models"].append({"m": model_label, "configured": provider_key in cfg_providers, **win_counts})

    # zero-fill configured but unused cloud providers so they always appear in the widget
    for provider_key in cfg_providers:
        if provider_key == "ollama":
            continue
        family = provider_key.split("-", 1)[0] if "-" in provider_key else provider_key
        model_label = provider_key.split("-", 1)[1] if "-" in provider_key else provider_key
        entry = families.setdefault(family, {"provider": family, "models": []})
        if not any(m["m"] == model_label for m in entry["models"]):
            entry["models"].append({"m": model_label, "configured": True, "session": 0, "week": 0, "total": 0})

    return [families[name] for name in sorted(families)]


def get_moving_line() -> list[dict]:
    """Weekly %-local buckets from audit.jsonl (kage ask + serve; plain-local kage ask calls uncounted)."""
    weekly: dict[str, dict[str, int]] = {}
    for destination, ts in _read_dispatch_turns():
        if not ts:
            continue
        try:
            dt = _dt.datetime.fromisoformat(ts)
        except ValueError:
            continue
        iso_year, iso_week, _ = dt.isocalendar()
        week_key = f"{iso_year}-W{iso_week:02d}"
        bucket = weekly.setdefault(week_key, {"local": 0, "total": 0})
        bucket["total"] += 1
        if destination == "ollama":
            bucket["local"] += 1

    return [
        {"week": week, "pct_local": round(counts["local"] / counts["total"] * 100)}
        for week, counts in sorted(weekly.items())
    ]


def get_cloud_sparkline(hours: int = 24, buckets: int = 8) -> list[int]:
    """Cloud-call counts bucketed evenly across the last `hours`, oldest->newest --
    from audit.jsonl via _read_dispatch_turns (kage ask + serve)."""
    now = _dt.datetime.now().astimezone()
    start = now - _dt.timedelta(hours=hours)
    bucket_seconds = (hours * 3600) / buckets
    counts = [0] * buckets
    for destination, ts in _read_dispatch_turns():
        if not destination or destination == "ollama" or not ts:
            continue
        try:
            dt = _dt.datetime.fromisoformat(ts)
        except ValueError:
            continue
        if dt < start or dt > now:
            continue
        elapsed = (dt - start).total_seconds()
        idx = min(buckets - 1, int(elapsed // bucket_seconds))
        counts[idx] += 1
    return counts


def get_wall_integrity(identity: str | None = None) -> list[dict]:
    """arm_blocked events per identity from audit.jsonl, zero-filled for every
    registered identity so a clean wall shows 0, not an absent row."""
    counts: dict[str, int] = {}
    for rec in _read_audit_lines():
        if rec.get("type") != "arm_blocked":
            continue
        rec_identity = rec.get("identity", "")
        if not rec_identity:
            continue
        counts[rec_identity] = counts.get(rec_identity, 0) + 1

    try:
        registry_identities = [e["label"] for e in _id.load_identities().get("identities", [])]
    except Exception:
        registry_identities = []
    for registry_identity in registry_identities:
        counts.setdefault(registry_identity, 0)

    rows = [{"identity": ident_label, "blocked_n": n} for ident_label, n in sorted(counts.items())]
    if identity is not None:
        rows = [row for row in rows if row["identity"] == identity]
    return rows


_VIEW_HANDLERS: dict[str, Callable[[str], object]] = {
    "limits": lambda identity: get_limits(),
    "queue": get_queue,
    "wall_integrity": get_wall_integrity,
}


def get_screen_view(view_id: str, identity: str) -> str:
    """Cockpit self-report leg (Cycle 61 S3.2) -- view_id is looked up in a CLOSED
    dict; an unknown id returns ''. No client-supplied data crosses this boundary,
    only an id naming which panel to re-derive server-side. identity scopes the
    handler's own data (Cycle 66 A6) so a self-report can never fold a different
    identity's queue/audit/wall-integrity rows into the active identity's context."""
    handler = _VIEW_HANDLERS.get(view_id)
    if handler is None:
        return ""
    try:
        return json.dumps(handler(identity), indent=2, default=str)
    except Exception:
        return ""


def get_franky(limit_jobs: int = 20, ledger_path=None) -> dict:
    """A read-only summary of Franky's job ledger for the cockpit."""
    from kage import franky as _franky
    records = _franky.Ledger(ledger_path).read()
    states = _franky.replay(_franky.Ledger(ledger_path))
    jobs_folder = _franky.franky_home() / "jobs"

    job_groups = {}
    for rec in records:
        job = rec.get("job")
        if not isinstance(job, str):
            continue
        if job not in job_groups:
            job_groups[job] = []
        job_groups[job].append(rec)

    job_order = []
    for job in job_groups:
        if job not in job_order:
            job_order.append(job)
    job_order = job_order[-limit_jobs:] if limit_jobs >= 1 else job_order[-1:]
    job_order.reverse()

    jobs = []
    for job in job_order:
        job_records = job_groups[job]
        job_dict = {"job": job}
        job_created = None
        for rec in job_records:
            kind = rec.get("kind")
            if kind == "job_created":
                job_created = rec
        if job_created:
            job_dict["title"] = job_created.get("title")
            job_dict["endpoint"] = job_created.get("endpoint")
        else:
            job_dict["title"] = None
            job_dict["endpoint"] = None
        job_dict["state"] = states.get(job, {}).get("state")
        max_round = None
        for rec in job_records:
            round_val = rec.get("round")
            if round_val is not None and (max_round is None or round_val > max_round):
                max_round = round_val
        job_dict["round"] = max_round
        job_dict["needs_you"] = False
        if job_dict["state"] in ("your go", "your pick", "blocked", "gave up"):
            job_dict["needs_you"] = True

        feasibility = None
        headroom = None
        for rec in reversed(job_records):
            kind = rec.get("kind")
            if kind == "feasibility":
                feasibility = {
                    "verdict": rec.get("verdict"),
                    "estimate_min": rec.get("estimate_min"),
                    "estimate_max": rec.get("estimate_max"),
                }
                break
        for rec in reversed(job_records):
            kind = rec.get("kind")
            if kind == "headroom":
                headroom = {
                    "free_ram_gib": rec.get("free_ram_gib"),
                    "models_loaded": rec.get("models_loaded"),
                    "waiting_on": rec.get("waiting_on"),
                }
                break
        job_dict["feasibility"] = feasibility
        job_dict["headroom"] = headroom

        gallery = None
        if job_dict["round"] is not None and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", job):
            gallery_path = jobs_folder / job / f"r{job_dict['round']}" / "gallery.html"
            if gallery_path.exists():
                gallery = str(gallery_path)
        job_dict["gallery"] = gallery

        variants = {}
        for rec in job_records:
            kind = rec.get("kind")
            round_val = rec.get("round")
            variant = rec.get("variant")
            try_val = rec.get("try")
            if variant is None or try_val is None:
                continue
            key = (round_val, variant)
            if key not in variants:
                variants[key] = {"round": round_val, "variant": variant, "brief": None, "kept": False, "tries": []}
            entry = variants[key]
            try_entry = next((t for t in entry["tries"] if t["try"] == try_val), None)
            if try_entry is None:
                try_entry = {"try": try_val, "outcome": None, "defect": None, "steps": []}
                entry["tries"].append(try_entry)
            if kind == "proc_end":
                try_entry["steps"].append({"proc": rec.get("proc"), "ok": rec.get("ok")})
            elif kind == "try_end":
                try_entry["outcome"] = rec.get("outcome")
                try_entry["defect"] = rec.get("defect")
        for rec in job_records:
            kind = rec.get("kind")
            round_val = rec.get("round")
            variant = rec.get("variant")
            if kind in ("variant_kept", "variant_failed") and variant is not None:
                key = (round_val, variant)
                if key not in variants:
                    variants[key] = {
                        "round": round_val,
                        "variant": variant,
                        "brief": None,
                        "kept": False,
                        "tries": [],
                    }
                entry = variants[key]
                entry["brief"] = rec.get("brief")
                if kind == "variant_kept":
                    entry["kept"] = True
        job_dict["variants"] = list(variants.values())

        jobs.append(job_dict)

    model_on = None
    open_procs = {}
    for rec in records:
        kind = rec.get("kind")
        if kind == "proc_start":
            proc = rec.get("proc")
            if proc == "model":
                job = rec.get("job")
                round_val = rec.get("round")
                variant = rec.get("variant")
                try_val = rec.get("try")
                key = (job, round_val, variant, try_val)
                open_procs[key] = True
        elif kind == "proc_end":
            proc = rec.get("proc")
            if proc == "model":
                job = rec.get("job")
                round_val = rec.get("round")
                variant = rec.get("variant")
                try_val = rec.get("try")
                key = (job, round_val, variant, try_val)
                open_procs.pop(key, None)
    if open_procs:
        last_key = None
        for key in open_procs:
            last_key = key
        if last_key:
            model_on = last_key[0]

    needs_you_count = sum(1 for job in jobs if job["needs_you"])
    return {"jobs": jobs, "needs_you": needs_you_count, "model_on": model_on}

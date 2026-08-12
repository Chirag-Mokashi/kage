#!/usr/bin/env python3
"""Deterministic claim verifier — rank-1/rank-2 evidence with no model in the loop.

Structured data (JSON APIs) is fetched and extracted by code, not inferred by an
LLM: same input always yields the same output, and a missing field says NONE FOUND
instead of guessing. Unstructured prose still goes to the local-model extraction
path in SKILL.md; this covers the structured half.

Usage:
    verify.py check <url>                            # precheck: reachable? which tier should handle it?
    verify.py github <owner/repo>
    verify.py fetch <url> <field> [<field> ...]      # dotted paths: license.spdx_id

Exit codes: 0 = every requested field resolved, 1 = a field was missing or the
fetch failed. Non-zero is meaningful — it means "do not cite this as evidence."
"""

import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

TIMEOUT = 20
# Default urllib UA gets 403'd by some hosts; identify ourselves.
UA = "kage-research-verification/1.0"

# What is worth knowing about any repo, in the order it matters for a claim.
# pushed_at is listed before updated_at deliberately: updated_at moves when
# anyone stars the repo, so it makes a dead project look alive. Real staleness
# lives in pushed_at.
GITHUB_FIELDS = [
    "full_name",
    "stargazers_count",
    "pushed_at",
    "updated_at",
    "created_at",
    "license.spdx_id",
    "archived",
    "fork",
    "open_issues_count",
]


def dig(obj, path):
    """Walk a dotted path through nested dicts/lists. Returns None if absent."""
    for part in path.split("."):
        if isinstance(obj, dict):
            obj = obj.get(part)
        elif isinstance(obj, list) and part.isdigit() and int(part) < len(obj):
            obj = obj[int(part)]
        else:
            return None
        if obj is None:
            return None
    return obj


def fetch_json(url):
    """Return parsed JSON, or exit with a message that names the actual failure."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        die(f"HTTP {e.code} from {url} -- treat as NONE FOUND, not as a reason to guess")
    except urllib.error.URLError as e:
        die(f"unreachable: {url} ({e.reason})")
    except OSError as e:
        die(f"fetch failed: {url} ({e})")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        die(f"not JSON: {url} -- use the local-model extraction path for prose pages")


def die(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def check(url):
    """Precheck a URL and recommend which executor tier should handle it.

    Exists to stop a doomed ~40s local-model call before it starts: a page that
    404s, or that ships almost no server-rendered text (client-rendered SPA),
    cannot answer a question no matter which model reads it. Cheap to ask, and
    it settles the SCRIPT-vs-LOCAL routing decision deterministically.
    """
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            status, ctype, final = r.status, r.headers.get("Content-Type", "unknown"), r.geturl()
            body = r.read(400_000)
    except urllib.error.HTTPError as e:
        print(f"STATUS = {e.code}\nROUTE  = SKIP -- unreachable, record as NONE FOUND")
        return 1
    except (urllib.error.URLError, OSError) as e:
        print(f"STATUS = unreachable ({getattr(e, 'reason', e)})\nROUTE  = SKIP")
        return 1

    text = body.decode("utf-8", "replace")
    if "json" in ctype.lower():
        route, why = "SCRIPT", "structured JSON -- use `verify.py fetch <url> <field>`"
    else:
        # Crude visible-text estimate: drop script/style blocks, then all tags.
        stripped = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", text)
        visible = len(re.sub(r"(?s)<[^>]+>", " ", stripped).split())
        if visible < 200:
            route, why = "SKIP", f"only ~{visible} words server-rendered -- client-rendered page, a model cannot read what was never sent"
        else:
            route, why = "LOCAL", f"~{visible} words of prose -- use the kage ask extraction template"

    print(f"STATUS  = {status}\nTYPE    = {ctype}\nBYTES   = {len(body)}\nFINAL   = {final}")
    print(f"ROUTE   = {route} -- {why}")
    return 0 if route != "SKIP" else 1


def report(url, data, fields, strict):
    """Print field=value lines plus provenance.

    strict=True (a targeted `fetch`): a missing field is a failed answer -- you
    asked for it by name and it is not there, so exit 1.
    strict=False (the `github` survey): optional fields are legitimately absent
    (plenty of real repos have no license), and failing the whole call would
    discard the fields that did resolve. Exit 0; NONE FOUND is visible in-line.
    """
    width = max(len(f) for f in fields)
    missing = False
    for f in fields:
        v = dig(data, f)
        if v is None:
            v, missing = "NONE FOUND", True
        print(f"{f:<{width}} = {v}")
    print(f"{'RETRIEVED':<{width}} = {datetime.now(timezone.utc).isoformat(timespec='seconds')}")
    print(f"{'SOURCE':<{width}} = {url}")
    return 1 if (missing and strict) else 0


def main(argv):
    if len(argv) < 3:
        print(__doc__.strip(), file=sys.stderr)
        return 2

    mode, target = argv[1], argv[2]

    if mode == "check":
        return check(target)

    if mode == "github":
        if target.startswith("http"):
            die("pass owner/repo, not a URL, e.g. pipecat-ai/smart-turn")
        if target.count("/") != 1 or not all(target.split("/")):
            die(f"expected owner/repo, got: {target}")
        url = f"https://api.github.com/repos/{target}"
        return report(url, fetch_json(url), GITHUB_FIELDS, strict=False)

    if mode == "fetch":
        fields = argv[3:]
        if not fields:
            die("name at least one field -- an unnamed 'find what's relevant' ask is "
                "what picks the wrong field (see SKILL.md rule 2)")
        return report(target, fetch_json(target), fields, strict=True)

    die(f"unknown mode: {mode} (expected 'check', 'github', or 'fetch')")


if __name__ == "__main__":
    sys.exit(main(sys.argv))

#!/usr/bin/env python3
"""Blast radius of moving `DB connection string` above `Email` in _PII_PATTERNS.

substitute() applies patterns in list order and the first match claims the span, so a
connection string with a HOSTNAME is labelled UPI_ID or EMAIL today -- both allowlistable
-- while only an IP/socket host reaches DB_CONNECTION_STRING. Moving the entry earlier
fixes that, but changes labelling for every input, so measure before trusting it.

Compares the CURRENT order against the REORDERED one over the real memory corpus plus a
fixture of shapes the move could plausibly disturb. Reports every document whose label
multiset changes. Reads only; mutates no source.
"""
import json
import pathlib
import sys

from kage.pii import _PII_PATTERNS
from kage.redact import substitute


def reordered(patterns):
    """Move the DB-connection-string entry to immediately before Email."""
    out = [p for p in patterns if p["name"] != "DB connection string"]
    db = [p for p in patterns if p["name"] == "DB connection string"]
    assert len(db) == 1, f"expected exactly one DB entry, found {len(db)}"
    i = next(k for k, p in enumerate(out) if p["name"] == "Email")
    return out[:i] + db + out[i:]


NEW = reordered(_PII_PATTERNS)

FIXTURE = {
    "db_hostname":      "postgres://user:pw@dbhost:5432/db",
    "db_fqdn":          "postgres://user:pw@db.example.com:5432/app",
    "db_ip":            "postgres://user:pw@192.168.1.10:5432/app",
    "db_socket":        "postgres://user:pw@/var/run/pg",
    "plain_email":      "octocat@github.test",
    "upi":              "chirag@okaxis",
    "url_no_userinfo":  "https://example.com/path?a=b",
    "url_port_only":    "https://example.com:8443/path",
    "mailto":           "mailto:someone@example.org",
    "email_in_text":    "write to a.b-c@sub.example.co.uk about it",
    "ssh_url":          "ssh://git@github.com/org/repo.git",
    "url_with_colon":   "https://example.com/mail?to=a:b@c.com",
    "two_emails":       "a@x.test and b@y.test",
}


def labels(text, patterns):
    _, m = substitute(text, patterns)
    return sorted(ph[1:-1].rsplit("_", 1)[0] for ph in m)


changed, checked = [], 0
for name, text in FIXTURE.items():
    old, new = labels(text, _PII_PATTERNS), labels(text, NEW)
    checked += 1
    if old != new:
        changed.append({"source": f"fixture:{name}", "text": text, "old": old, "new": new})

corpus = sorted(pathlib.Path.home().joinpath(".kage/memory").glob("*.md"))
for f in corpus:
    try:
        text = f.read_text(errors="replace")
    except OSError:
        continue
    checked += 1
    old, new = labels(text, _PII_PATTERNS), labels(text, NEW)
    if old != new:
        changed.append({"source": f.name, "old": old, "new": new})

print(json.dumps({
    "fixture_cases": len(FIXTURE),
    "corpus_documents": len(corpus),
    "total_checked": checked,
    "changed_count": len(changed),
    "changed": changed,
}, indent=1))
sys.exit(0)

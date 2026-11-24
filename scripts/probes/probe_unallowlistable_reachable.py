#!/usr/bin/env python3
"""Which _UN_ALLOWLISTABLE members can a real value actually be labelled as?

substitute() applies _PII_PATTERNS sequentially, so an earlier pattern can claim a
value before the one whose label we want. A member no sample can produce is
unreachable by construction -- it can never be enforced, and a parametrized test
asserting enforcement for it would be testing the wrong type while passing.

Output: JSON {label: {"sample": ..., "detected": [...], "ok": bool}}.
"""
import json
import sys

from kage.gate import _UN_ALLOWLISTABLE
from kage.pii import _PII_PATTERNS
from kage.redact import substitute

CANDIDATES = {
    "API_KEY_IN_CONTEXT":      "api_key=abcd1234efgh",
    "AWS_ACCESS_KEY":          "AKIAIOSFODNN7EXAMPLE",
    "BEARER_TOKEN":            "Bearer abc123XYZtoken",
    "CREDIT_DEBIT_CARD":       "4111111111111111",
    "CVV":                     "cvv: 123",
    "DB_CONNECTION_STRING":    "postgres://user:pw@dbhost:5432/db",
    "ENV_SECRET":              "KEY=abcdefgh12",
    "GITHUB_OAUTH":            "gho_" + "a" * 36,
    "GITHUB_PAT":              "ghp_" + "b" * 36,
    "GOOGLE_KEY":              "AIza" + "c" * 35,
    "JWT_TOKEN":               "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NSJ9.SflKxwRJSMeKKF2QT4",
    "OPENAI_ANTHROPIC_KEY":    "sk-" + "d" * 32,
    "PASSWORD_FIELD":          "password: hunter2abc",
    "SECRET_TOKEN_IN_CONTEXT": "access key: abcdefgh12",
    "SSH_PRIVATE_KEY":         "-----BEGIN RSA PRIVATE KEY-----",
}

missing = sorted(set(_UN_ALLOWLISTABLE) - set(CANDIDATES))
extra = sorted(set(CANDIDATES) - set(_UN_ALLOWLISTABLE))

out = {}
for label in sorted(_UN_ALLOWLISTABLE):
    sample = CANDIDATES.get(label)
    if sample is None:
        out[label] = {"sample": None, "detected": [], "ok": False, "note": "no candidate"}
        continue
    _, mapping = substitute(sample, _PII_PATTERNS)
    detected = sorted({ph[1:-1].rsplit("_", 1)[0] for ph in mapping})
    out[label] = {"sample": sample, "detected": detected, "ok": label in detected}

print(json.dumps({
    "set_size": len(_UN_ALLOWLISTABLE),
    "no_candidate": missing,
    "candidate_not_in_set": extra,
    "reachable": sorted(k for k, v in out.items() if v["ok"]),
    "UNREACHABLE": {k: v["detected"] for k, v in out.items() if not v["ok"]},
    "detail": out,
}, indent=1))
sys.exit(0)

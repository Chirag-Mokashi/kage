import re
from kage.pii import _PII_PATTERNS
from kage.redact import substitute, restore

EMAIL_PAT = next(p["pattern"] for p in _PII_PATTERNS if p["name"] == "Email")
PWD_PAT   = next(p["pattern"] for p in _PII_PATTERNS if p["name"] == "Password field")
DB_PAT    = next(p["pattern"] for p in _PII_PATTERNS if p["name"] == "DB connection string")


def test_email_detects_real():
    assert re.search(EMAIL_PAT, "contact user@example.com now")


def test_email_detects_unicode():
    assert re.search(EMAIL_PAT, "send to üser@example.com")


def test_email_ignores_placeholder():
    # [EMAIL_1]@x.com must not be matched — placeholder-safe guard
    assert not re.search(EMAIL_PAT, "[EMAIL_1]@example.com")


def test_password_detects_token():
    assert re.search(PWD_PAT, "token: hunter2", re.IGNORECASE)


def test_password_ignores_placeholder_value():
    # [^\s\[]+ stops at [ so password: [EMAIL_1] must not match
    assert not re.search(PWD_PAT, "password: [EMAIL_1]", re.IGNORECASE)


def test_db_matches_postgres():
    assert re.search(DB_PAT, "postgres://user:pass@localhost/mydb")


def test_db_ignores_plain_url():
    assert not re.search(DB_PAT, "https://example.com/x")


def test_roundtrip_placeholder_safe():
    # Corpus contains a pre-existing [AADHAAR_1] placeholder (label type not minted
    # by any match in this corpus, so no numbering collision) plus real PII.
    # restore(substitute(corpus)) must equal corpus exactly.
    corpus = "password: [AADHAAR_1]\ntoken: a@b.com and password: hunter2"
    result, mapping = substitute(corpus, _PII_PATTERNS)
    assert restore(result, mapping) == corpus


# --- US formats (added 2026-07-11: chat face egresses ad-hoc US PII) ---
PHONE_US_PAT = next(p["pattern"] for p in _PII_PATTERNS if p["name"] == "Phone (US)")
SSN_US_PAT   = next(p["pattern"] for p in _PII_PATTERNS if p["name"] == "SSN (US)")


def test_us_phone_detects_common_formats():
    for v in ["555-867-5309", "(555) 867-5309", "+1 555 867 5309", "5558675309", "555.867.5309"]:
        assert re.search(PHONE_US_PAT, f"call {v} now"), v


def test_us_phone_ignores_version_string():
    # IPv4 was deliberately removed (audit WI-3) to avoid FPs on 4-part version
    # strings; the US phone pattern must not reintroduce that false match.
    assert not re.search(PHONE_US_PAT, "kage 1.2.3.4 release")


def test_us_phone_not_matched_inside_16_digit_card():
    # (?<!\d)/(?!\d) guards must stop the greedy 10-digit match firing inside a card run.
    assert not re.search(PHONE_US_PAT, "4111111111111111")


def test_us_ssn_detects_hyphen_and_space_and_ignores_wrong_shape():
    assert re.search(SSN_US_PAT, "ssn 123-45-6789")
    assert re.search(SSN_US_PAT, "ssn 123 45 6789")   # space-separated is common (cold-review A1)
    assert not re.search(SSN_US_PAT, "id 4111-11-1111")  # 4-2-4 shape, not a SSN


def test_us_pii_roundtrip_safe():
    corpus = "phone 212-867-5309 ssn 123-45-6789 email a@b.com"
    result, mapping = substitute(corpus, _PII_PATTERNS)
    assert "212-867-5309" not in result and "123-45-6789" not in result
    assert restore(result, mapping) == corpus

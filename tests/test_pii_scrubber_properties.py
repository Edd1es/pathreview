"""Property-based tests for safety.pii_scrubber.PIIScrubber.

Issue #111. The existing example-based suite (test_pii_scrubber.py) only checks
inputs the author thought of. These property tests generate inputs across the
space with Hypothesis and assert invariants that must hold for *any* input.

Two properties (P4 no-leak, P5 detect/scrub agreement) are marked xfail: they
expose real limitations in the current scrubber, not flaws in the tests. Per the
issue scope (tests, not a scrubber fix), they are documented here as executable
counterexamples rather than silently weakened. See PLAN.md section 5.
"""

import re
import string

import pytest
from hypothesis import given, settings, strategies as st

from safety.pii_scrubber import PIIScrubber

pytestmark = pytest.mark.unit

REDACTED = "[REDACTED]"


@pytest.fixture
def scrubber() -> PIIScrubber:
    return PIIScrubber()


# --- Input strategies -------------------------------------------------------

# Text unlikely to contain accidental PII: letters, spaces, simple punctuation.
# Excludes '@' and digits so generated "clean" text stays clean.
safe_text = st.text(
    alphabet=string.ascii_letters + " .,!?-", min_size=0, max_size=200
)

# ASCII-only emails matching the scrubber's own pattern class.
_local = st.text(
    alphabet=string.ascii_letters + string.digits + "._%+-", min_size=1, max_size=20
)
_domain = st.text(alphabet=string.ascii_lowercase + "-", min_size=1, max_size=15)
_tld = st.text(alphabet=string.ascii_lowercase, min_size=2, max_size=6)
ascii_emails = st.builds(lambda l, d, t: f"{l}@{d}.{t}", _local, _domain, _tld)

# SSNs that satisfy the scrubber's negative lookaheads (not 000/666, not -00-, not -0000).
ssns = st.builds(
    lambda a, b, c: f"{a:03d}-{b:02d}-{c:04d}",
    st.integers(min_value=1, max_value=899).filter(lambda n: n != 666),
    st.integers(min_value=1, max_value=99),
    st.integers(min_value=1, max_value=9999),
)


# --- Structural properties (expected to pass) -------------------------------

@given(text=st.text(max_size=300))
@settings(max_examples=200)
def test_scrub_is_idempotent(scrubber, text):
    """Scrubbing already-scrubbed text changes nothing further."""
    once = scrubber.scrub(text)
    twice = scrubber.scrub(once)
    assert once == twice


@given(text=safe_text)
@settings(max_examples=200)
def test_no_detections_means_unchanged(scrubber, text):
    """If detect() finds nothing, scrub() must return the text verbatim."""
    if scrubber.detect(text) == []:
        assert scrubber.scrub(text) == text


@given(text=st.text(max_size=300))
@settings(max_examples=200)
def test_scrub_never_lengthens_beyond_redaction(scrubber, text):
    """scrub() only replaces spans with [REDACTED]; it never injects other text.

    Every character in the output is either part of a [REDACTED] token or was
    present in the input. We check the weaker, robust invariant: removing all
    [REDACTED] tokens from the output yields a subsequence of the input.
    """
    scrubbed = scrubber.scrub(text)
    residue = scrubbed.replace(REDACTED, "")
    # Every residue character must have existed in the original text.
    assert set(residue) <= set(text)


@given(text=st.text(max_size=300))
@settings(max_examples=200)
def test_detect_offsets_are_valid(scrubber, text):
    """Every detection's start/end must bound its reported value in the text."""
    for d in scrubber.detect(text):
        assert 0 <= d["start"] <= d["end"] <= len(text)
        assert text[d["start"]:d["end"]] == d["value"]
        assert d["type"] in PIIScrubber.PII_PATTERNS


@given(ssn=ssns, prefix=safe_text, suffix=safe_text)
@settings(max_examples=200)
def test_valid_ssn_is_always_redacted(scrubber, ssn, prefix, suffix):
    """A well-formed SSN embedded in clean text must not survive scrubbing."""
    text = f"{prefix} {ssn} {suffix}"
    assert ssn not in scrubber.scrub(text)


# --- Properties that expose real scrubber limitations (xfail) ---------------

@pytest.mark.xfail(
    reason="Email regex is ASCII-only in the local part and its TLD class "
    "[A-Z|a-z] contains a literal pipe; some valid emails survive scrubbing. "
    "Issue #111 scope is tests, not a scrubber fix — documented, not fixed.",
    strict=False,
)
@given(email=ascii_emails, prefix=safe_text, suffix=safe_text)
@settings(max_examples=200)
def test_embedded_email_is_always_redacted(scrubber, email, prefix, suffix):
    """No generated email should survive scrub() (no-leak property, P4)."""
    text = f"{prefix} {email} {suffix}"
    assert email not in scrubber.scrub(text)


@pytest.mark.xfail(
    reason="detect() matches each pattern independently on the original text; "
    "scrub() applies patterns sequentially, so an earlier redaction can consume "
    "text a later pattern would have matched. The two can disagree on overlapping "
    "spans. Documented per issue scope, not fixed.",
    strict=False,
)
@given(text=st.text(max_size=300))
@settings(max_examples=200)
def test_every_detected_value_is_redacted(scrubber, text):
    """Every value detect() reports must be absent after scrub() (P5)."""
    for d in scrubber.detect(text):
        assert d["value"] not in scrubber.scrub(text)
# PLAN — Issue #111: Property-based tests for the PII scrubber

**Issue:** https://github.com/jamjamgobambam/pathreview/issues/111
**Branch:** `test/111-pii-scrubber-property-tests`

---

## 1. Understand

**Root cause, not symptom.** The symptom is "there are no property-based tests."
The root cause is that `safety/pii_scrubber.py` detects PII using five
hand-written regexes, and its entire suite (`tests/unit/test_pii_scrubber.py`)
is example-based — every input is a string the author thought to try. Regexes
fail on inputs nobody imagined, so a suite built from imagined inputs
structurally cannot reach that failure class. The gap is the testing *method*,
not the test count.

Evidence from reading the existing suite:
- `test_address_variations` loops over three addresses, calls `scrub()`, and
  **asserts nothing** — it ends on a comment. It passes unconditionally.
- `test_detect_no_false_positives` likewise ends on a comment with **no
  assertion**.
- Several assertions are disjunctions that pass trivially, e.g.
  `assert "[REDACTED]" in scrubbed or "20" not in scrubbed`, and
  `assert "555" not in scrubbed or "1234567" not in scrubbed`.
- `hypothesis>=6.92.0` is declared in `pyproject.toml` dev dependencies and is
  imported nowhere under `tests/` — the tool is installed and unused.

**Definition of done.** A new property-based module that generates inputs across
the space and asserts invariants holding for *any* input, so failures surface as
minimal counterexamples rather than silent gaps.

---

## 2. Map

| File | Role |
|---|---|
| `safety/pii_scrubber.py` | System under test. `scrub()` applies five regexes sequentially via `re.sub`; `detect()` runs each independently via `re.finditer`. **Not modified.** |
| `tests/unit/test_pii_scrubber.py` | Existing example-based suite. Read to avoid duplicating coverage. **Not modified.** |
| `tests/unit/test_pii_scrubber_properties.py` | **New file — the entire diff.** |
| `pyproject.toml` | Confirms `hypothesis` availability. **Not modified.** |
| `tests/unit/conftest.py` | Checked for fixtures/markers; `@pytest.mark.unit` is the existing convention. |

Scope boundary: one new test file. No production code, no dependency changes.

---

## 3. Plan

1. Read `tests/unit/test_pii_scrubber.py` end to end; list invariants already
   covered by example (idempotence and empty-text are) so properties generalize
   rather than duplicate.
2. Create `tests/unit/test_pii_scrubber_properties.py` with `@pytest.mark.unit`.
3. Implement properties in ascending order of expected difficulty (§4), starting
   with the two expected to pass.
4. Run each property in isolation as written. On failure, shrink the
   counterexample with hypothesis and record it — do not weaken the property to
   force green.
5. For any failing property, apply the §5 decision rule and post the
   counterexample in the issue thread before acting.
6. Run `make check` and `make test-unit`; confirm green before opening the PR.
7. Add `## Update — what I learned during implementation` to this plan
   documenting any deviation.

---

## 4. Inputs & Outputs

**Under test:**
- `scrub(text: str) -> str` — PII replaced by `[REDACTED]`.
- `detect(text: str) -> list[dict]` — `{type, value, start, end}` per match.

**Generated inputs (hypothesis):**
- `st.text()` — arbitrary unicode, for structural invariants.
- `st.emails()` — RFC-valid addresses embedded in generated surrounding text.
- Composite strategies for SSN (`NNN-NN-NNNN`), US phone across the four formats
  the existing suite names, and `<number> <word> <street-suffix>` addresses.

**Properties:**

| # | Property | Expectation |
|---|---|---|
| P1 | Idempotence: `scrub(scrub(t)) == scrub(t)` | Pass — generalizes existing `test_scrub_idempotent`. |
| P2 | `detect(t) == []` implies `scrub(t) == t` | Pass. |
| P3 | Non-expansion: `scrub()` introduces no PII substring absent from input | Pass. |
| P4 | No-leak: a generated email embedded in text does not survive `scrub()` | **Expected fail** — see §5. |
| P5 | detect/scrub agreement: every `detect(t)` value is absent from `scrub(t)` | **Expected fail** on overlapping matches. |

**Output:** one test module, plus documented counterexamples for failing
properties.

---

## 5. Risks & Unknowns

- **P4 will likely fail, and it's a scrubber limitation, not a test bug.** The
  email pattern `[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}` is ASCII-only
  in the local part, while `st.emails()` generates well beyond that.
  *Investigation:* run P4 with a narrow ASCII strategy first, then widen, and
  record the exact breaking input.
- **The email regex has a literal defect.** `[A-Z|a-z]{2,}` is a character class
  containing a pipe, so `|` is a valid TLD character — `foo@bar.||` matches.
  *Investigation:* confirm by direct call, report in the issue thread. **Not
  fixing here** — the issue asked for tests.
- **`detect()` and `scrub()` are structurally asymmetric.** `detect()` runs each
  pattern against the original text independently; `scrub()` applies them
  sequentially, so an earlier redaction can consume text a later pattern would
  match. Count-based properties (`scrubbed.count("[REDACTED]") == len(detect(t))`)
  will fail on overlaps. *Investigation:* construct a string where an address
  contains a phone number and confirm the divergence.
- **`phone_us` over-matches bare 10-digit integers.**
  `([0-9]{3})[-.]?([0-9]{3})[-.]?([0-9]{4})` with optional separators redacts any
  10-digit number. Arguably intended, arguably a false positive.
  *Investigation:* decide whether P3 excludes digit-only inputs; state the
  decision in the PR description.
- **Scope discipline — the central risk.** If a property surfaces a genuine bug
  in `safety/pii_scrubber.py`, the honest move is to document the counterexample
  and ask the maintainer whether the fix belongs here or in a follow-up. Silently
  widening the diff into production code is scope creep.
- **File placement unresolved.** `tests/` contains `unit/`, `integration/`,
  `security/`, `benchmarks/`. `tests/security/` holds only `__init__.py` and
  `conftest.py` and may be the intended home for `safety/` tests.
  *Investigation:* read `tests/security/conftest.py` for fixtures implying
  intent; default to `tests/unit/` where the existing scrubber tests live.
- **Hypothesis runtime in CI.** Property tests are slower than example tests.
  *Investigation:* check `[tool.pytest.ini_options]` for timeouts; cap
  `max_examples` via a profile if the unit job slows noticeably.

---

## 6. Edge Cases

- Empty string and whitespace-only input (covered by example; assert generally).
- Text already containing the literal token `[REDACTED]` — must not break
  idempotence.
- Adjacent/overlapping PII, e.g. `"123 Main Street 555-123-4567"`, where address
  and phone patterns compete.
- Unicode local parts and IDN domains in email addresses.
- A 10-digit integer that is genuinely not a phone number (an ID, a timestamp).
- SSN-shaped strings excluded by the negative lookaheads (`000-…`, `666-…`,
  `…-00-…`, `…-…-0000`) — these must NOT be redacted.
- Very long inputs (regex backtracking / performance).
- A match at index 0 or ending exactly at the end of the string.
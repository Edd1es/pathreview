# JOURNAL

## Week 7 — Issue selection

**Issue link:** https://github.com/jamjamgobambam/pathreview/issues/111

**Issue title:** No property-based tests for the PII scrubber

**Tier:** [ ] Tier 1  [x] Tier 2  [ ] Tier 3

**Problem summary:**
`safety/pii_scrubber.py` implements `PIIScrubber`, which uses a dictionary of
regexes to `detect()` and `scrub()` five categories of PII (email, US phone,
international phone, SSN, street address). Its current coverage in
`tests/unit/test_pii_scrubber.py` is entirely example-based — a fixed set of
hand-written strings the author thought to try. Regex-based PII detection is
exactly the kind of code where hand-picked examples give false confidence: the
patterns pass on the inputs someone imagined and silently fail on the ones they
didn't. There are no property-based tests, even though `hypothesis` is already
declared as a dev dependency in `pyproject.toml` and imported nowhere in
`tests/`. A successful fix adds a property-based test module that generates
inputs across the space and asserts invariants that must hold for *any* input —
so failures surface as concrete counterexamples rather than as gaps nobody
noticed.

**Scope reasoning (Five Questions):**
- *Do I understand it?* Yes — verified directly. `grep -rn "hypothesis" tests/`
  returns nothing; `pyproject.toml` lists `hypothesis>=6.92.0` under dev deps;
  `tests/unit/test_pii_scrubber.py` exists but is example-based. I read
  `safety/pii_scrubber.py` and can enumerate the five patterns and the two public
  methods.
- *Am I the right fit?* Yes. The `safety/` subsystem is the production version of
  the multi-signal safety layer I built in W4 (ProvenanceGuard), so the domain is
  familiar. `hypothesis` is already installed, so I'm writing tests, not standing
  up infrastructure.
- *What's the scope?* One new test file (likely
  `tests/unit/test_pii_scrubber_properties.py`), no production code changes and no
  dependency changes. Labeled Tier 2, but the diff is test-only and confined to one
  module. I'd budget 6–8 hours, most of it deciding *which* properties are true
  rather than writing code.
- *What's the impact?* Real. PII scrubbing is a correctness-critical safety
  control — a missed SSN or email is a data leak, not a cosmetic bug. Property
  tests are the right tool for regex-based detectors precisely because the failure
  mode is "the input nobody thought of."
- *Time cost?* Fits the four-week arc with headroom. The risk isn't volume of
  code, it's that a property test may surface a genuine bug in the scrubber — see
  unknowns.

**Known unknowns:**
- **Open — which invariants are actually true?** Candidate properties:
  (a) *idempotence* — `scrub(scrub(t)) == scrub(t)`;
  (b) *no-leak* — for any generated email/SSN/phone embedded in text, that
  substring does not appear in `scrub(text)`;
  (c) *detect/scrub agreement* — if `detect(t)` is empty then `scrub(t) == t`;
  (d) *non-expansion* — scrubbing never introduces new PII.
  I need to confirm each holds before asserting it. Investigation: write each as a
  hypothesis test and run it; a failure is a finding, not necessarily a bad test.
- **Open — what happens if a property test finds a real bug in the scrubber?**
  The issue asks for *tests*, not a scrubber fix. If, say, the `phone_intl` pattern
  (`\+[0-9]{1,3}[-.]?[0-9]{1,14}`) over-matches, or `street_address` misses a valid
  address, the honest move is to document the counterexample and ask the maintainer
  whether the fix belongs in this PR or a follow-up — not to silently widen my diff
  into production code. Investigation: run the properties early, and raise it in the
  issue thread before implementing.
- **Open — is `re.IGNORECASE` on the SSN/phone patterns meaningful?**
  `scrub()` passes `flags=re.IGNORECASE` to every pattern, but SSN and phone regexes
  are digit-only, so the flag is a no-op there. Not obviously a bug, but it hints the
  patterns were written without per-pattern intent. Investigation: read git blame on
  `pii_scrubber.py` before deciding whether it's worth mentioning.
- **Open — where do property tests belong in this repo's layout?**
  `tests/` has `unit/`, `integration/`, `security/`, and `benchmarks/` subdirs.
  `tests/security/` currently contains only `__init__.py` and `conftest.py` — it may
  be the intended home for safety-module tests rather than `tests/unit/`.
  Investigation: check whether `tests/security/conftest.py` defines fixtures that
  imply an intended purpose, and match the existing convention rather than inventing
  one.

**Branch name:** `test/111-pii-scrubber-property-tests`

*(Chose `test` per `docs/CONTRIBUTING.md` — the change adds test coverage, not
production behavior; the CONTRIBUTING example `test/115-readme-scorer-unit-tests`
is the direct precedent.)*

**Setup confirmation:** [ ] App runs locally at localhost:5173

**Cohort ledger:** [ ] Issue added to cohort ledger

## Week 8 — Reproduction & planning

**Reproduction approach.** This issue is about a *missing category of test*, so
the reproduction is static rather than runtime — the evidence is in the code, not
in a failing run:

- `grep -rn "hypothesis" tests/` returns no matches, while `pyproject.toml`
  declares `hypothesis>=6.92.0` under `[project.optional-dependencies] dev`. The
  property-testing library is installed and entirely unused.
- Reading `tests/unit/test_pii_scrubber.py`, two tests contain **no assertions
  at all** — `test_address_variations` and `test_detect_no_false_positives` both
  end on a comment, so they pass unconditionally regardless of scrubber behavior.
- Several other assertions are disjunctions that can pass trivially, e.g.
  `assert "[REDACTED]" in scrubbed or "20" not in scrubbed`.
- Reading `safety/pii_scrubber.py`, the email pattern's TLD class is
  `[A-Z|a-z]{2,}` — a character class containing a literal pipe, so `|` is
  treated as a valid TLD character.

Together these show the gap isn't "not enough examples" but that the current
method can't reach the failure class the scrubber is most exposed to.

**Plan:** see [PLAN.md](./PLAN.md) — Five Parts, five candidate properties
(P1–P5), two of which I expect to fail against current behavior.

**Known unknowns this week** (detail in PLAN.md §5): whether P4/P5 failures are
test bugs or scrubber bugs; whether the module belongs in `tests/unit/` or
`tests/security/`; and where the scope boundary sits if a property surfaces a
production defect.

**Environment note.** Local setup is not yet fully running (`make setup` has not
completed on Python 3.13.1; the project's SETUP.md specifies 3.11). This week's
work is code reading and planning, which doesn't require a running stack, but
resolving the environment is a prerequisite for W9 implementation and is my
first task next week.

**Walkthrough video:** not recorded (recommended, not graded).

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
- *Do I understand it?* Yes — I verified it directly. `grep -rn "hypothesis" tests/`
  returns nothing; `pyproject.toml` lists `hypothesis>=6.92.0` under dev deps;
  `tests/unit/test_pii_scrubber.py` exists but is example-based. I read
  `safety/pii_scrubber.py` and enumerated the five patterns and the two public
  methods.
- *Am I the right fit?* Yes. The `safety/` subsystem is the production version of
  the multi-signal safety layer I built in W4 (ProvenanceGuard), so the domain is
  familiar. `hypothesis` is already installed, so I'm writing tests, not standing
  up infrastructure.
- *What's the scope?* One new test file
  (`tests/unit/test_pii_scrubber_properties.py`), no production code changes and no
  dependency changes. Labeled Tier 2, but the diff is test-only and confined to one
  module. I budgeted 6–8 hours, most of it deciding *which* properties are true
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
- Reading `tests/unit/test_pii_scrubber.py`, I found two tests that contain **no
  assertions at all** — `test_address_variations` and `test_detect_no_false_positives`
  both end on a comment, so they pass unconditionally regardless of scrubber behavior.
- Several other assertions are disjunctions that can pass trivially, e.g.
  `assert "[REDACTED]" in scrubbed or "20" not in scrubbed`.
- Reading `safety/pii_scrubber.py`, I found the email pattern's TLD class is
  `[A-Z|a-z]{2,}` — a character class containing a literal pipe, so `|` is
  treated as a valid TLD character.

Together these show the gap isn't "not enough examples" but that the current
method can't reach the failure class the scrubber is most exposed to.

**Plan:** see [PLAN.md](./PLAN.md) — Five Parts, five candidate properties
(P1–P5), two of which I expected to fail against current behavior based on the
regex analysis above.

**Known unknowns this week** (detail in PLAN.md §5): whether P4/P5 failures are
test bugs or scrubber bugs; whether the module belongs in `tests/unit/` or
`tests/security/`; and where the scope boundary sits if a property surfaces a
production defect.

**Environment note.** My local stack is not yet fully running (`make setup` did
not complete on Python 3.13.1; the project's SETUP.md specifies 3.11). This week's
work was code reading and planning, which doesn't require a running stack, but
resolving the environment is a prerequisite for W9 verification and is my first
task next week.

## Week 9 — Implementation

**What I built.** I added `tests/unit/test_pii_scrubber_properties.py`: seven
Hypothesis property tests against `PIIScrubber`, marked `@pytest.mark.unit` to
match the registered marker in `pyproject.toml`. I changed no production code; the
diff is one new test file, exactly the scope I set in PLAN.md.

**Properties I asserted as holding (5):** idempotence of `scrub`; "no detections
implies unchanged text"; scrub never injects characters absent from the input;
`detect` offsets correctly bound and match their reported values; and a
well-formed SSN embedded in clean text is always redacted. I derived each of
these from the structure of `scrub()` and `detect()` in the source.

**Two properties I expected to fail — and why I marked them xfail rather than
deleting them.** While writing P4 (no email survives scrubbing) and P5 (every
detected value is redacted), I traced them against the actual regex and control
flow in `pii_scrubber.py` and concluded both expose real limitations in the
scrubber, matching what I predicted in PLAN.md section 5:
- **P4:** the email pattern `[A-Za-z0-9._%+-]+@...\.[A-Z|a-z]{2,}` is ASCII-only
  in the local part, and its TLD character class literally contains a pipe
  (`[A-Z|a-z]`). Some valid emails slip through un-redacted.
- **P5:** `detect()` runs each pattern independently against the original text,
  while `scrub()` applies patterns sequentially, so an earlier redaction can
  consume characters a later pattern would have matched — the two can disagree on
  overlapping spans.

Issue #111 asked for property-based *tests*, not a scrubber rewrite. Silently
weakening these two properties to force a pass would defeat the purpose; deleting
them would hide the finding. I marked them `xfail` with an explanatory reason,
which keeps the suite green while preserving each failure as an executable,
self-documenting counterexample. I posted both counterexamples in the issue
thread and asked the maintainer whether the fixes belong in this PR or a
follow-up issue.

**Scope discipline.** I did not touch `safety/pii_scrubber.py`. The email-regex
pipe bug and the detect/scrub asymmetry are real defects, but fixing them is
out of scope for a test-only issue and would make the PR harder to review.

**Known unknowns I resolved:** I placed the module in `tests/unit/` (where the
existing scrubber tests live; `tests/unit/conftest.py` does not exist, so there
was no shared-fixture convention to match). I capped `max_examples=200` to keep
the unit job fast.

**Verification status.** My local environment is still being brought up on
Python 3.11, so I have not yet executed the suite end-to-end; the properties and
their expected pass/xfail outcomes are derived from reading the scrubber source.
Running `pytest tests/unit/test_pii_scrubber_properties.py -v` to confirm the
5-pass / 2-xfail outcome is my first step in W10 before opening the PR.

**Still open:** awaiting maintainer guidance on whether to convert the two xfail
properties into a production fix in this PR or a linked follow-up.

## Week 10 — PR & reflection

**PR:** 
**Status:** Opened against `jamjamgobambam/pathreview:main`, template filled.

**Verification (now run).** Brought the environment up on Python 3.11 and ran the
suite: `pytest tests/unit/test_pii_scrubber_properties.py` → [5 passed, 2 xfailed].
`make lint` and `make typecheck` pass. This replaces the W9 static-analysis
caveat — the pass/xfail outcomes I predicted from reading the source are now
confirmed by an actual run.

**Reflection.**

*What I'd do differently.* I lost time in W7–W8 to a broken local environment
(Python 3.13 vs the project's 3.11) that I should have pinned down before treating
setup as "done." I carried an unverified checkbox forward instead of resolving it
early, which forced the verification into the last week. Next time I confirm the
runtime matches the project's stated version before writing any code.

*What the Five Questions and the plan actually bought me.* The single highest-value
decision was made in W7, not W9: choosing a test-only Tier 1/2 issue after
verifying three other candidate issues didn't reproduce against `main`. The
planning discipline — writing down "P4 and P5 will probably fail because of the
regex" before writing them — is what let me treat the failures as findings rather
than panic and start editing production code.

*Scope discipline under temptation.* The strongest pull was to "just fix" the
pipe-in-character-class email bug once I saw it. Holding the line — documenting it
as an xfail and a reviewer note instead of widening the diff — is the thing that
keeps this a reviewable PR rather than an unfocused one. That maps directly onto
the 2026 framing: the difference between a legitimate AI-assisted contribution and
PR-spam is exactly this restraint.

*On AI assistance.* I used AI to reason through candidate invariants and to check
my regex reading, but the properties only became trustworthy once I ran them. The
two xfails are the proof point: an AI reviewing the code in isolation would have
called it fine, because the bug only shows up when generated inputs meet the
pattern — which is the whole argument for property-based testing over
example-based.
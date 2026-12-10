# DEC-0266 — ADR-0241 counted five default views where six are shipped

**Category:** DEFECT
**Raised in:** the pull request that records the owner's answers of 2026-12-10 on the web-app concept, from the web-app study of 2026-12-09 (DEC-0250)
**Issue:** none; a defect is corrected, not asked (ADR-0017 §2)

## 1. What this is about

ADR-0241 §2 said that the shipped default holds five example views. ADR-0299 §2 added a sixth,
`administration`, and the default the reporting component ships holds six.

## 2. Why you are being asked

You are not. The repository contradicted itself: entry M1.4.

## 3. What you must decide

Nothing.

## 4. What you need to know to decide

ADR-0241 §2 now names six views and where the sixth came from. UC-6.4 and UC-5.7 were checked
against it again: both still hold, and their digests of ADR-0241 are recorded anew.

## 5. Options

None for the owner.

## 6. What is blocked

Nothing.

## 7. How to answer

Nothing to answer. To object: "Reopen DEC-0266" in an issue.

## Outcome

**Corrected:** 2026-12-10
**What was wrong:** ADR-0241 §2 counted five default views.
**Why it was wrong:** ADR-0299 §2 added the sixth, `administration`, without amending ADR-0241.
**What it now says:** six example views — the day, the team, management, the executive, the investor, and since ADR-0299 §2 the administration.
**What changed in substance:** nothing in the software; the ADR now says what is shipped.
**Recorded in:** the pull request that records the owner's answers of 2026-12-10

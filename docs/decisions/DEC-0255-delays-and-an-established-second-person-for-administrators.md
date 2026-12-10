# DEC-0255 — Delays and an established second person for administrators

**Category:** NON-BLOCKING
**Mode entry:** M3.2 (accepting a feature); M3.15 (what UC-7.3 requires)
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D4b, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

The proposal: giving oneself, or someone one invited within seven days, a deciding role or administering access waits 24 hours, and the holders of that role and of the right to read alerts are told at once. A second person counts only after seven days. Withdrawing a role, changing an anchor's deciding role, and deactivating or resetting an administrator follow the same rule.

## 2. Why you are being asked

Accepting a feature is the owner's (M3.2); the rule adds a sentence to UC-7.3 (M3.15).

**Sources checked:** principle 10 of `docs/vision/principles.md` asks for guardrails across the autonomy range; ADR-0008 keeps an anchor's act with a person; the anchor pages make it the owner's (M3.2, M3.15); the register holds no earlier answer to it.

## 3. What you must decide

Whether these role changes wait 24 hours and need an established second person.

## 4. What you need to know to decide

It can be refused alone, apart from DEC-0254. In a tenant with one administrator there is no second person (NTC-0302). **If no:** role changes take effect at once, only the announcement stays, and the pending-change operations and their sweeper are not built, about two days less.

## 5. Options

### Option A — as proposed (recommended)

- **Meaning:** 24 hours' wait, an announcement, a second person of seven days.

### Option B — no delays

- **Meaning:** role changes take effect at once and are announced.

## 6. What is blocked

Stage 1a.

## 7. How to answer

In conversation, with the sentence the build plan offered: "DEC-0255: Option A."

## Outcome

**Decided:** 2026-12-10
**Answer:** Option A, in the owner's words: "D4b: A — As proposed."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** stage 1a builds the delay, the announcement and the second-person rule; UC-7.3 §2 gains its sentence in this pull request.
**Recorded in:** this pull request

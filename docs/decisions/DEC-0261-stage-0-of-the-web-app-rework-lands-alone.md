# DEC-0261 — Stage 0 of the web-app rework lands alone

**Category:** NON-BLOCKING
**Mode entry:** M3.6 (how work lands), an exception to DEC-0249
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D14, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

DEC-0249 says the rework lands as one pull request, after the owner saw it running. Stage 0 restores, under today's rights, what use cases already require; nothing in it needs another decision. It carries two things the owner should know: carrying out a data-protection request and commissioning a plan that carries an administrative act ask for the account key again, in a sheet bound to that one act and valid five minutes; and one migration cannot be undone — an erased data subject is kept only as a digest.

## 2. Why you are being asked

It is an exception to the owner's own rule, DEC-0249, on how work lands (M3.6).

**Sources checked:** CLAUDE.md §2 and `docs/vision/` make Taktus business-critical; ADR-0096 governs how a pull request is checked; the anchor pages make it the owner's (M3.6); the register holds no earlier answer to it; DEC-0249 is the rule this would set aside.

## 3. What you must decide

Whether stage 0 lands on `main` as its own pull request before the rest of the rework.

## 4. What you need to know to decide

What stage 0 changes in detail is stated in its own pull request. **If no:** stage 0 is the concept branch's first group of commits and reaches the instance with the rest.

## 5. Options

### Option A — yes, stage 0 lands alone (recommended)

- **Meaning:** its own pull request on `main`, before the rework.

### Option B — wait

- **Meaning:** stage 0 lands with the whole rework.

## 6. What is blocked

Stage 0.

## 7. How to answer

In conversation, with the sentence the build plan offered: "DEC-0261: Option A."

## Outcome

**Decided:** 2026-12-10
**Answer:** Option A, in the owner's words: "D14: A — Yes, stage 0 lands alone."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** stage 0 is built and lands as its own pull request on `main`; DEC-0249 holds for every other stage.
**Recorded in:** this pull request

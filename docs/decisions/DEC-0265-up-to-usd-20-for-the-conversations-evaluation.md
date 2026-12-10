# DEC-0265 — Up to USD 20 for the conversation's evaluation

**Category:** NON-BLOCKING
**Mode entry:** M3.10 (beyond the USD 1 per task of M2.8)
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision S1, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

The conversation of DEC-0252 is to be evaluated on a real model with 50 questions and 30 cases of a message that tries to turn it against its person. The cost is estimated at up to USD 20.

## 2. Why you are being asked

A spend beyond USD 1 per task is the owner's (M2.8, M3.10).

**Sources checked:** principle 8 of `docs/vision/principles.md` asks for cost control; ADR-0325 built the conversation without measured figures; the anchor pages make it the owner's (M3.10); the register holds no earlier answer to it; DEC-0049 set the cap of USD 1 per task.

## 3. What you must decide

Whether a session may spend up to USD 20 on the evaluation.

## 4. What you need to know to decide

The figures go into the ADR of stage 4. **If no:** that ADR is written without measured figures, and the conversation ships with phrase rules and reads only, free composition off.

## 5. Options

### Option A — yes, up to USD 20 (recommended)

- **Meaning:** one evaluation run within the cap.

### Option B — a lower cap

- **Meaning:** the evaluation shrinks to the cap named.

### Option C — no

- **Meaning:** no evaluation on a real model.

## 6. What is blocked

Stage 4.

## 7. How to answer

In conversation, with the sentence the build plan offered: "S1: yes."

## Outcome

**Decided:** 2026-12-10
**Answer:** Option A, in the owner's words: "S1: yes — up to USD 20."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** stage 4 may spend up to USD 20 on the evaluation, recorded as a `spend` notice with the amount spent.
**Recorded in:** this pull request

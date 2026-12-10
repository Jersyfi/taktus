# DEC-0264 — Who completes a failed step by hand

**Category:** NON-BLOCKING
**Mode entry:** M3.15 (what UC-4.5 requires)
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision W2, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

UC-4.5 §1 lets a person solve a failure entirely by hand. The proposal: the role the step's escalation or fallback names completes it. Where the step moves money, names an outward recipient or feeds a legal anchor, a second holder confirms; where the role has one holder, the second yes goes to a holder of administering access.

## 2. Why you are being asked

What UC-4.5 requires is the owner's (M3.15).

**Sources checked:** principle 6 of `docs/vision/principles.md` asks that a person can take over; ADR-0128 hands a step to a person; the anchor pages make it the owner's (M3.15); the register holds no earlier answer to it.

## 3. What you must decide

Whether the role the escalation names completes a failed step, with a second holder where the proposal says.

## 4. What you need to know to decide

**If no:** the role you name is written into the ADR of stage 3 and the registry.

## 5. Options

### Option A — confirm (recommended)

- **Meaning:** the escalation's role completes it; a second holder confirms where money, an outward recipient or a legal anchor is involved.

### Option B — another role you name

- **Meaning:** the role named completes it.

## 6. What is blocked

Stage 3.

## 7. How to answer

In conversation, with the sentence the build plan offered: "W2: confirm."

## Outcome

**Decided:** 2026-12-10
**Answer:** Option A, in the owner's words: "W2: confirm — as proposed."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** stage 3 builds the completion by hand; UC-4.5 §2 gains its sentence in this pull request and its state is `building`.
**Recorded in:** this pull request

# DEC-0254 — One authority per act, and 25 rights in one jump

**Category:** NON-BLOCKING
**Mode entry:** M3.15 (what UC-7.3, UC-1.11, UC-1.13 and UC-6.11 require)
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D4a, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

The proposal: every act names exactly one authority — one right, a record role, or "own or visible". 25 rights replace today's 14. They are applied to existing tenants in one jump. The rights to register a process go to the role `owner` and to holders of administering access.

## 2. Why you are being asked

What UC-7.3, UC-1.11, UC-1.13 and UC-6.11 require is the owner's (M3.15).

**Sources checked:** principle 14 of `docs/vision/principles.md` sets rights per role, never per person; ADR-0236 and ADR-0257 hold today's rights; the anchor pages make it the owner's (M3.15); the register holds no earlier answer to it.

## 3. What you must decide

Whether every act names one authority, under 25 rights applied in one jump.

## 4. What you need to know to decide

UC-7.3 §2 already requires a right for each act. The brief asks that no control be shown that cannot be used, which needs one authority per act. **If no:** what UC-7.3 §2 already requires of registering a process still comes in stage 1a; the registry keeps today's 14 rights; stage 1a shrinks by about six days.

## 5. Options

### Option A — as proposed (recommended)

- **Meaning:** one authority per act, 25 rights, one jump.

### Option B — keep 14 rights

- **Meaning:** today's rights and today's checks per route.

## 6. What is blocked

Stage 1a.

## 7. How to answer

In conversation, with the sentence the build plan offered: "DEC-0254: Option A."

## Outcome

**Decided:** 2026-12-10
**Answer:** Option A, in the owner's words: "D4a: A — As proposed."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** stage 1a builds the registry with 25 rights and one rights migration; UC-7.3 and UC-1.13 are changed in this pull request and their state is `building`.
**Recorded in:** this pull request

# DEC-0257 — Stops on every signed-in surface, by a right

**Category:** NON-BLOCKING
**Mode entry:** M3.15 (what UC-7.2, UC-1.14 and UC-1.11 require)
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D6, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

A process stop and a tenant stop, and every lift, are given on the command line. The proposal: stopping a process, a connection or the organisation needs a right and is offered in the web app, the conversation and the chat, fast and without a passkey. Lifting needs the passkey in the web app. No assistant stops or lifts. The command line keeps its stop and lift for the instance's operator.

## 2. Why you are being asked

What UC-7.2, UC-1.14 and UC-1.11 require is the owner's (M3.15).

**Sources checked:** principle 10 of `docs/vision/principles.md` keeps control at every level; ADR-0256 built the stops; the anchor pages make it the owner's (M3.15); the register holds no earlier answer to it.

## 3. What you must decide

Whether stops are offered on every signed-in surface to holders of a right.

## 4. What you need to know to decide

UC-7.2 asks that a stop be available at any time, and the brief asks for containment from the phone. **If no (C):** the stop pages of stage 2 and the stop proposals of stage 4 are dropped.

## 5. Options

### Option A — as proposed (recommended)

- **Meaning:** stops in the web app, the conversation and the chat, by a right; lifts with the passkey.

### Option B — web only

- **Meaning:** stops in the web app alone.

### Option C — keep today

- **Meaning:** stops stay as built.

## 6. What is blocked

Stages 2 and 4.

## 7. How to answer

In conversation, with the sentence the build plan offered: "DEC-0257: Option A."

## Outcome

**Decided:** 2026-12-10
**Answer:** Option A, in the owner's words: "D6: A — As proposed."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** stage 2 builds the stop pages and stage 4 the stop proposals; UC-7.2 is changed in this pull request and its state is `building`.
**Recorded in:** this pull request

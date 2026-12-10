# DEC-0252 — The conversation reads and acts with the person's rights

**Category:** NON-BLOCKING
**Mode entry:** M3.15 (what UC-1.14 requires)
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D2, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

The conversation answers from the person's message and a short list of building acts; it reads nothing a run produced. The proposal lets it read what the person may see, put every figure into an answer by a rule from a record it read, and propose any act the person may do, done only on their yes, as a turn of five steps with one method each.

## 2. Why you are being asked

What UC-1.14 requires is the owner's (M3.15).

**Sources checked:** principle 2 of `docs/vision/principles.md` puts AI at the core, and CLAUDE.md §4 forbids a figure a model produced; ADR-0325 and ADR-0326 built the conversation as it is; the anchor pages make it the owner's (M3.15); the register holds no earlier answer to it; DEC-0239 asked for a conversation, not for what it reads.

## 3. What you must decide

Whether the conversation reads and proposes with the person's rights.

## 4. What you need to know to decide

A figure in an answer is inserted by a rule from a record, never written by the model. **If no:** stage 4 shrinks to the panel and the phrase rules, about ten days less, and UC-1.14 stays as written.

## 5. Options

### Option A — as proposed (recommended)

- **Meaning:** reads what the person may see, proposes what they may do, acts only on their yes.

### Option B — reads only

- **Meaning:** reads, and proposes nothing beyond today's acts.

### Option C — keep today

- **Meaning:** the conversation stays as built.

## 6. What is blocked

Stage 4.

## 7. How to answer

In conversation, with the sentence the build plan offered: "DEC-0252: Option A."

## Outcome

**Decided:** 2026-12-10
**Answer:** Option A, in the owner's words: "D2: A — As proposed."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** stage 4 builds the turn of five steps; UC-1.14 §1 to §3 are changed in this pull request and its state is `building`.
**Recorded in:** this pull request

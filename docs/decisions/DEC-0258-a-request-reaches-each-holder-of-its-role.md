# DEC-0258 — A request reaches each holder of its role

**Category:** NON-BLOCKING
**Mode entry:** M3.15 (what UC-6.11 requires)
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D7, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

What Taktus needs from a person reaches one owner channel. The proposal: a request reaches every person who holds its deciding role and linked a channel, as one report with one delivery each; the first confirmed answer files it.

## 2. Why you are being asked

What UC-6.11 requires is the owner's (M3.15).

**Sources checked:** principle 4 of `docs/vision/principles.md` asks for every channel; ADR-0045 built one report in three renderings for one owner; the anchor pages make it the owner's (M3.15); the register holds no earlier answer to it; DEC-0218 made the web app list every open report.

## 3. What you must decide

Whether a request reaches each holder of its deciding role.

## 4. What you need to know to decide

Direct messages to each holder need scopes on the chat app (NEED-0044). **If no (A):** stage 7 shrinks to two days, and UC-6.11 stays as written.

## 5. Options

### Option A — the owner channel only

- **Meaning:** requests keep reaching one channel.

### Option B — each holder (recommended)

- **Meaning:** one delivery per holder who linked a channel; the first confirmed answer files it.

### Option C — a channel per role

- **Meaning:** one channel per role.

## 6. What is blocked

Stage 7.

## 7. How to answer

In conversation, with the sentence the build plan offered: "DEC-0258: Option B."

## Outcome

**Decided:** 2026-12-10
**Answer:** Option B, in the owner's words: "D7: B — Each holder."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** stage 7 builds one delivery per holder; UC-6.11 is changed in this pull request and its state is `building`.
**Recorded in:** this pull request

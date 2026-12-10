# DEC-0253 — Several assistants, each scoped, and OAuth for hosted ones

**Category:** NON-BLOCKING
**Mode entry:** M3.15 (what UC-1.11 and UC-1.5 require)
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D3, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

Each person has one agent key, which acts with the rights of the person's roles. The proposal lets a person connect several assistants, each with a scope below a ceiling the administrator sets per role, an expiry and an end, and lets a hosted assistant sign in by OAuth, with one authorization server per tenant.

## 2. Why you are being asked

What UC-1.11 and UC-1.5 require is the owner's (M3.15).

**Sources checked:** principle 13 of `docs/vision/principles.md` forbids lock-in to one provider; ADR-0131 built the one key; the anchor pages make it the owner's (M3.15); the register holds no earlier answer to it; DEC-0239 asked for an agent of any provider, not for how it connects.

## 3. What you must decide

Whether a person connects several scoped assistants, and whether hosted ones sign in by OAuth.

## 4. What you need to know to decide

A hosted assistant needs the instance reachable from the internet (NEED-0045). **If no (B):** stage 5 drops OAuth, about six days less, and hosted assistants cannot connect. **If no (C):** stage 5 shrinks to a revoke and an expiry on today's key.

## 5. Options

### Option A — keys and OAuth (recommended)

- **Meaning:** several scoped connections; OAuth for hosted assistants.

### Option B — several keys, no OAuth

- **Meaning:** several scoped keys; a hosted assistant cannot connect.

### Option C — keep one key

- **Meaning:** one key per person, with a revoke and an expiry.

## 6. What is blocked

Stage 5.

## 7. How to answer

In conversation, with the sentence the build plan offered: "DEC-0253: Option A."

## Outcome

**Decided:** 2026-12-10
**Answer:** Option A, in the owner's words: "D3: A — Keys and OAuth."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** stage 5 builds connections and OAuth per tenant; UC-1.11 and UC-1.5 are changed in this pull request and their state is `building`.
**Recorded in:** this pull request

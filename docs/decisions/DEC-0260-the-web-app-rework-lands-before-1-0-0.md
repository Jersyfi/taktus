# DEC-0260 — The web-app rework lands before 1.0.0

**Category:** NON-BLOCKING
**Mode entry:** M3.6 (preparing a release)
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D10, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

The rework renames routes, tools and rights. If it lands before `1.0.0`, no alias is owed for a whole major version. If it lands after, about forty aliases are kept until `2.0.0`.

## 2. Why you are being asked

Preparing a release is the owner's (M3.6).

**Sources checked:** `docs/vision/` does not order releases; ADR-0220 sets how long a deprecated name is served; the anchor pages make it the owner's (M3.6); the register holds no earlier answer to it; DEC-0044 and DEC-0231 already hold `1.0.0` back.

## 3. What you must decide

Whether `1.0.0` waits for the rework.

## 4. What you need to know to decide

`1.0.0` already waits for the licence (DEC-0044) and the contract freeze (DEC-0231). **If no:** every renamed route, tool and right keeps an alias until `2.0.0`.

## 5. Options

### Option A — before 1.0.0 (recommended)

- **Meaning:** `1.0.0` waits for the rework and carries no deprecation from it.

### Option B — after 1.0.0

- **Meaning:** about forty aliases until `2.0.0`.

## 6. What is blocked

The release `1.0.0`.

## 7. How to answer

In conversation, with the sentence the build plan offered: "DEC-0260: Option A."

## Outcome

**Decided:** 2026-12-10
**Answer:** Option A, in the owner's words: "D10: A — Before 1.0.0."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** `1.0.0` waits for the rework; the use cases this pull request changes are set to version `1.0.0`; `docs/status.md` says so.
**Recorded in:** this pull request

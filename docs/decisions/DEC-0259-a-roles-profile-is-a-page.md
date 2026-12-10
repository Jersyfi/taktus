# DEC-0259 — A role's profile is a page

**Category:** NON-BLOCKING
**Mode entry:** M3.15 (what UC-15.7 requires)
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D9, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

A role's profile is a download. The proposal shows it as a page in Reports. A role with one holder shows its profile and its figures to that holder only.

## 2. Why you are being asked

What UC-15.7 requires is the owner's (M3.15).

**Sources checked:** principle 14 of `docs/vision/principles.md` forbids assessing a named person; ADR-0015 aggregates by role; the anchor pages make it the owner's (M3.15); the register holds no earlier answer to it.

## 3. What you must decide

Whether a role's profile is a page of the web app.

## 4. What you need to know to decide

**If no:** the page of stage 6 is dropped, about two days.

## 5. Options

### Option A — a download only

- **Meaning:** the profile stays a download.

### Option B — a page (recommended)

- **Meaning:** a page in Reports; a role with one holder shows it to that holder only.

### Option C — a page for fewer readers

- **Meaning:** a page shown to fewer readers.

## 6. What is blocked

Stage 6.

## 7. How to answer

In conversation, with the sentence the build plan offered: "DEC-0259: Option B."

## Outcome

**Decided:** 2026-12-10
**Answer:** Option B, in the owner's words: "D9: B — A page."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** stage 6 builds the page; UC-15.7 §2 and §3 are changed in this pull request and its state is `building`.
**Recorded in:** this pull request

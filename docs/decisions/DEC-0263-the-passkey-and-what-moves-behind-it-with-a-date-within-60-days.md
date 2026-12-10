# DEC-0263 — The passkey, and what moves behind it, with a date within 60 days

**Category:** NON-BLOCKING
**Mode entry:** M3.2 (accepting a feature)
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D16, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

The proposal: every person enrols a passkey from a link. From a date the administrator sets, these acts need a passkey check in the web app: every act that changes who may do what or who hears of it (rights, roles, deciding roles, anchors, levels, routing, budgets and limits, keys, connections, linked chats, notification addresses, passkeys, residency, carried-out data-protection requests); every lift; a legal anchor's yes; commissioning, rolling back, a plan's commission and completing a step by hand. Confirming a step that is no anchor, run control and "Tell them" need no passkey. The date must be set within 60 days after stage 1b is installed; if none is set, day 61 becomes the date, and the instance's operator is told from day 45. Enrolling stays possible for everyone after the date. An enrolment link goes only to the person it is for, through a channel that person confirmed, or on paper from the instance's operator for the first administrator.

## 2. Why you are being asked

Accepting a feature is the owner's (M3.2).

**Sources checked:** principle 10 of `docs/vision/principles.md` asks for guardrails; ADR-0119 signs in with the account key, and ADR-0131 lets an assistant confirm; the anchor pages make it the owner's (M3.2); the register holds no earlier answer to it.

## 3. What you must decide

Whether these acts move behind a passkey bound to the act, from a date set within 60 days.

## 4. What you need to know to decide

Two consequences: a legal anchor is no longer answered in the chat, only in the web app; and an assistant confirms less than ADR-0131 gave it. A passkey bound to one act cannot be replayed for another. **If no (C):** stage 1b drops the passkey, about four days, and the listed acts keep re-entering the account key. **If no to the 60 days alone:** the date stays the administrator's with no deadline.

## 5. Options

### Option A — as proposed (recommended)

- **Meaning:** the passkey for the listed acts, from a date set within 60 days.

### Option B — passkey optional

- **Meaning:** a person may enrol one; no act requires it.

### Option C — keep the account key

- **Meaning:** the listed acts re-enter the account key.

## 6. What is blocked

Stage 1b and every later stage that moves an act behind the passkey.

## 7. How to answer

In conversation, with the sentence the build plan offered: "DEC-0263: Option A", and "yes" or "no" to the 60 days.

## Outcome

**Decided:** 2026-12-10
**Answer:** Option A, and yes to the 60 days, in the owner's words: "D16: A — As proposed; the 60-day deadline: yes — the date must be set within 60 days."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** stage 1b builds the passkey; UC-1.11 and UC-6.11 are changed in this pull request; ADR-0119 and ADR-0131 are amended by the ADRs of stages 1a and 1b.
**Recorded in:** this pull request

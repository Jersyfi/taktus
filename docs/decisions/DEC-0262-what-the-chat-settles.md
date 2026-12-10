# DEC-0262 — What the chat settles

**Category:** NON-BLOCKING
**Mode entry:** M3.2 (accepting a feature); M3.15 (what UC-4.15 and UC-1.14 require)
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D15, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

The chat acts for the owner channel's owner and the people the owner named, and has no stops. The proposal: (1) every linked person may, in the chat, answer a request addressed to their role that is no anchor, pause, cancel, resume and take over within their rights, and stop with the right (DEC-0257); (2) the owner channel's people keep what the chat does for them, except commissioning a version or a plan, rolling back and discarding, which move to the web app with the passkey; (3) every anchor's answer and every second yes are given in the web app with the passkey; (4) a linked chat account settles at most ten acts an hour, beyond that it is refused and its person told.

## 2. Why you are being asked

Accepting a feature is the owner's (M3.2), and it changes UC-4.15 and UC-1.14 (M3.15).

**Sources checked:** principle 4 of `docs/vision/principles.md` asks for every channel, and principle 10 for guardrails; ADR-0008 keeps an anchor's act with a person; the anchor pages make it the owner's (M3.2, M3.15); the register holds no earlier answer to it.

## 3. What you must decide

Whether the chat settles what the proposal lists, and nothing more.

## 4. What you need to know to decide

Changing what runs then always needs the passkey in the web app. **If no (A):** commissioning, rollback and discarding stay settleable in the chat by the owner channel's people; the new chat acts for every linked person are not built; UC-4.15 and UC-1.14 keep those sentences.

## 5. Options

### Option A — keep today

- **Meaning:** no move and no widening.

### Option B — as proposed (recommended)

- **Meaning:** the four rules above.

### Option C — as B, and the tenant stop leaves the chat

- **Meaning:** the four rules, and no tenant stop in the chat.

## 6. What is blocked

Stages 4 and 7.

## 7. How to answer

In conversation, with the sentence the build plan offered: "DEC-0262: Option B."

## Outcome

**Decided:** 2026-12-10
**Answer:** Option B, in the owner's words: "D15: B — As proposed."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** stages 4 and 7 build what the chat settles; UC-4.15 and UC-1.14 are changed in this pull request and their state is `building`.
**Recorded in:** this pull request

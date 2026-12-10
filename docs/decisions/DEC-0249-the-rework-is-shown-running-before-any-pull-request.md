# DEC-0249 — The rework is shown running before any pull request

**Category:** NON-BLOCKING
**Mode entry:** M3.6 (how work lands and is put into operation), DEC-0222 (concept mode)
**Raised in:** the session of 2026-12-06, by the owner's message in conversation
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-06
**Written after the answer:** the owner stated it in conversation on 2026-12-06; left out of the acceptance rate (DEC-0042).

## 1. What this is about

The web app was to be reworked. The work could reach `main` in pull requests as each part was
done, or be shown to the owner whole before any of it lands.

## 2. Why you are being asked

How work lands on `main` and is put into operation is the owner's (M3.6).

**Sources checked:** `docs/vision/` says nothing on how a rework lands; ADR-0096 governs how a
pull request is checked, not when it is opened; the anchor pages give the release to the owner
(M3.6); the register's DEC-0222 makes concept mode the owner's word, without saying when he sees
the result.

## 3. What you must decide

Whether the rework is shown to the owner running, as a whole, before any pull request.

## 4. What you need to know to decide

A running, prefilled local scenario lets the owner judge every change together. Pull requests per
part would put changes on `main` that he has not seen in use.

## 5. Options

### Option A — one concept branch, shown running, one pull request on approval (recommended)

### Option B — pull requests per part, as each is done

## 6. What is blocked

Nothing.

## 7. How to answer

In conversation.

## Outcome

**Decided:** 2026-12-06
**Answer:** Option A, in the owner's words: "I need a local presentation of all changes together
before I approve them that they are going to main. The local presentation should be a working
prefilled scenario that I can take a look at. I wanted them to be built in the concept mode in a
branch and only a final PR if I approve."
**Reasoning given:** he approves changes only after seeing them together.
**What it changes:** the web-app rework is built on one concept branch, shown in a prefilled local
demo, and lands in one pull request only on his approval. DEC-0261 makes stage 0 of the rework an
exception: it lands on its own.
**Recorded in:** this pull request

# DEC-0249 — The rework reaches `main` only as one pull request the owner approved after seeing it run

**Category:** NON-BLOCKING
**Mode entry:** M3.2 (the roadmap), DEC-0222 (concept mode), M1.22 (a session merges its own green pull request)
**Raised in:** the session of 2026-12-06, by the owner in conversation
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-06
**Written after the answer:** the owner stated it in conversation on 2026-12-06; left out of the acceptance rate (DEC-0042).

## 1. What this is about

DEC-0245 read the owner's "Yes, start" as approval of five small pull requests to `main`, each
one repair, before the stages. The session opened them (#705, #706, #707, #709, #710, and #704
for DEC-0245 itself), verified them and asked the owner to merge.

## 2. Why you are being asked

The owner was not asked. He corrected the reading.

**Sources checked:** DEC-0245, DEC-0222, `docs/decisions/anchors.taktus.md` M1.22.

## 3. What you must decide

Nothing further.

## 4. What you need to know to decide

Nothing further.

## 5. Options

### Option A — one branch, a presentation that runs, a pull request on approval (recommended)

### Option B — the five pull requests to `main` first, as DEC-0245 read it

## 6. What is blocked

Every merge of the rework onto `main`, until the owner approved it.

## 7. How to answer

In conversation.

## Outcome

**Decided:** 2026-12-06
**Answer:** Option A. The owner's words, their spelling corrected: "I need a local presentation of all
changes together before I approve them that they are going to main. The local presentation
should be a working prefilled scenario that I can take a look at. I wanted them to be built in
the concept mode in a branch and only a final PR if I approve."
**Reasoning given:** none.
**How the session reads it:** the rework is built in concept mode on one branch,
`concept/web-app-rework`. Before anything of it reaches `main`, the session shows the owner the
whole of what the branch holds on a local instance that runs, filled with a prepared scenario
and a written walk through it. The pull request to `main` is opened only on his approval of
what he saw. Whether later stages each get such a presentation and a pull request of their own,
or the whole concept lands as one, the owner did not say; the session presents each stage when
it is whole and opens no pull request before his word.

**What it changes:**

- DEC-0245 is superseded in one point: no pull request goes to `main` first. The five repairs
  and DEC-0245 are commits of `concept/web-app-rework`. The pull requests #704, #705, #706,
  #707, #709 and #710 are drafts and are closed, unmerged, when the branch's own pull request
  is opened.
- M1.22 does not apply to the rework: the session does not merge it. The owner approves, and
  says who merges.
- "Seen on a running instance" (DEC-0245) is also the owner's own look, not only the session's.

**Recorded in:** this pull request

# DEC-0245 — The web app is reworked as the concept of 2026-12-05 works it out

**Category:** NON-BLOCKING
**Mode entry:** M3 (what the product's interface shows; what a use case requires), M3.2 (the roadmap), DEC-0222 (concept mode)
**Raised in:** the session of 2026-12-05, by the owner's brief in conversation
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-05
**Written after the answer:** the owner stated it in conversation on 2026-12-05; left out of the acceptance rate (DEC-0042).

## 1. What this is about

The owner worked with the web app and could not find his way in it. His brief named what he met:
no orientation; several ways to one function; controls that do nothing; long pages; an agent key
that did nothing; a conversation that knows only the processes; a chat app shown as away; no
legend for a step's symbol; no template for a reporting tool; no documentation of the ways in
beside the web app. He asked for a fresh study from `main` and for a concept to approve before
anything is built.

The session studied `main` at `739ea0dc`, walked a fresh instance in a browser, and wrote the
concept. Four fresh reviews and a last check corrected it. The concept and its working papers
enter the repository under `docs/research/2026-12-05-web-app-concept/` in a pull request of
their own. That pull request follows the two repairs named in "What it changes", because the
concept describes two faults of `main` that are open until then.

## 2. Why you are being asked

The concept changes what the interface shows and what use cases require (M3), and it sets what
is built before the stabilisation phase of 1.0.0 (M3.2).

**Sources checked:** `docs/vision/`, both anchor pages, DEC-0185, DEC-0218, DEC-0222, DEC-0239,
DEC-0242, DEC-0243, ADR-0178, ADR-0321, ADR-0325, UC-13.7, UC-1.14, UC-1.11. None decides whether
the web app is reworked, and DEC-0242 decides one point the opposite way.

## 3. What you must decide

1. Whether the navigation has seven destinations and leaves out a destination a reader can never
   use. This reverses "show all menu items" (DEC-0242) in that one point and changes UC-13.7 §3.
2. Whether the concept is built, in concept mode, in its stages, beginning with five small pull
   requests that each mend one thing.
3. Whether the balance of decisions the sessions take alone still suits the owner. The register
   holds 52 `unlisted` notices; the concept's plan adds 14, and the rule asks at sixty.

## 4. What you need to know to decide

The concept, sections 1, 5, 10 and 12. Its likely size is about 190 agent-days, at most 288.
Each stage leaves a whole web app.

## 5. Options

### Option A — approve the concept and start (recommended)

### Option B — approve parts, or none

## 6. What is blocked

Nothing on `main`. The stages wait for the answer.

## 7. How to answer

In conversation.

## Outcome

**Decided:** 2026-12-05
**Answer:** Option A. The session asked: "Do you approve the concept, and shall I start with the
five small pull requests?" The owner's words: "Yes, start".
**Reasoning given:** none beyond the brief.
**How the session reads it:** the concept is approved as presented, with the answer the session
recommended to points 1 and 2. Point 3 asked for the owner's own judgement and got none. It
stays open, and it is raised as the request the rule requires when the sixtieth `unlisted`
notice is written. The owner may overrule any of the decisions the concept lists as taken by the
session, each by a decision that names it.

The brief also holds, in the owner's words, their spelling corrected: "I wanted Taktus here to be smarter", so "that I am able
to do everything Taktus can and I am supposed to with my permissions", by "chat with Taktus
directly or through Claude", "from the train with just my mobile phone"; "the MCP must work
with every Provider"; "a Dashboard where I can see that Taktus is alive, running, healthy";
"starting templates for like reporting dashboards with BI". Where a use case forbids one of
these today, bringing it up to these words is a `restoration` (DEC-0041), which he may veto
within seven days.

**What it changes:**

- Five pull requests go to `main` first, each one change, none needing a further decision: a
  step that waits for a person is confirmed over HTTP and in the web app; a conversation's runs
  are seen by their person alone; only an administrator carries out a data-protection request;
  a process whose demand is large starts from the conversation and from a person's own agent;
  `make start` gives the person who installs Taktus the roles of owner and administrator.
- The concept and its papers enter the repository after the second and third of those.
- DEC-0242 is superseded in one point: a destination a reader can never use is not listed.
  ADR-0178 and ADR-0321 are superseded by a new ADR when the navigation is built. Until then
  the navigation stands as DEC-0242 left it.
- Every existing use case the concept changes is changed in a pull request of its own, before
  the stage that implements it.
- The stages are built in concept mode (DEC-0222), each on a branch `concept/<name>`, each one
  pull request.
- Nothing counts as built until it was seen on a running instance, and what could not be run is
  named.

**Recorded in:** this pull request

# DEC-0256 — Dashboards from tiles, and a tool's figure only as a measured signal

**Category:** NON-BLOCKING
**Mode entry:** M3.2 (accepting a feature)
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D5, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

Two questions. (i) How a person makes a dashboard. (ii) Whether a figure of a connected tool may appear on one. The proposal: (i) a person chooses tiles over figures and signals Taktus owns, from five templates, with no formula and no query; (ii) a connected tool's figure reaches a dashboard only as a signal a process measures to steer.

## 2. Why you are being asked

Accepting a feature is the owner's (M3.2).

**Sources checked:** principle 1 of `docs/vision/principles.md` warns against a dashboard of Taktus's own that replaces the organisation's tools; ADR-0241 holds today's views; UC-6.2 §3 and UC-6.10 §3 exclude a designer and a business-intelligence tool; the anchor pages make it the owner's (M3.2); the register holds no earlier answer to it.

## 3. What you must decide

(i) which of the options below makes dashboards; (ii) which figures of a connected tool may appear.

## 4. What you need to know to decide

Tiles over owned figures stay inside UC-6.2 §3 and UC-6.10 §3. For (ii) the choices were: **a** only as a signal a process measures (recommended); **b** any figure of a tool; **c** none. **If no:** (i) A removes the editor and stage 6 shrinks by about three days; (ii) c drops the measuring process.

## 5. Options

### Option A — fixed templates

- **Meaning:** the five templates, nothing to arrange.

### Option B — tiles (recommended)

- **Meaning:** tiles over owned figures and signals, from five templates, no formula, no query.

### Option C — a free designer

- **Meaning:** a free layout over any figure.

## 6. What is blocked

Stage 6.

## 7. How to answer

In conversation, with the sentence the build plan offered: "DEC-0256: (i) B, (ii) a."

## Outcome

**Decided:** 2026-12-10
**Answer:** (i) Option B and (ii) a, in the owner's words: "D5 (i) how dashboards are made: B — Tiles. D5 (ii) figures of a connected tool: a — only as a signal a process measures."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** stage 6 builds the tile editor and the measuring process; ADR-0241 §2 is amended by the ADR of that stage. No use case changes.
**Recorded in:** this pull request

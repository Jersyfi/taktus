# NTC-0301 — Whoever an item waits for opens that run and its halted step

**Mode entry:** M2.6
**Kind:** unlisted
**Decided:** 2026-12-09
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D13; recorded in the pull request that records the owner's answers of 2026-12-10
**How it follows:** Principle 7 asks for transparency fitted to the role: a person who must answer needs what the answer depends on. Principle 14 forbids a view that reaches beyond what a role needs. The narrowest read that lets a person answer is the run and the step it halted at. So that read is given, and nothing more of the process.

## 1. What was decided

A person an item in Waiting is addressed to can open that run and its halted step, even where
they may not otherwise see the process. They see nothing more of the process. The owner of the
tenant sees no more of that run than that either.

## 2. The evidence

- `docs/vision/principles.md`, principles 7 and 14.
- The demo facts of the study: an item addressed to a role whose holders cannot see the process
  could not be answered.

## 3. What was considered

- **The whole process for the addressee.** Rejected: more than the answer needs (principle 14).
- **Nothing beyond the item's text.** Rejected: the person could not see what they decide on
  (principle 7).

## 4. Which entry permits it

M2.6, a situation that fits no entry: what an addressee may read of a process they cannot
otherwise see is said nowhere. The owner may overrule it in the pull request.

## 5. The entry it proposes

**M1.28** — *Whoever an item waits for reads that run and its halted step, nothing more.*

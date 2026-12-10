# NTC-0300 — Acts given to "a person" take the authority the registry carries

**Mode entry:** M2.6
**Kind:** unlisted
**Decided:** 2026-12-09
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D12; recorded in the pull request that records the owner's answers of 2026-12-10
**How it follows:** DEC-0254 decides that every act names exactly one authority. Several sources give an act to "a person" without naming which. ADR-0257 set the precedent of resolving such an act to the right of a role. UC-7.10 §1 keeps a rule retirable at any time. Giving each such act the one authority the registry already carries for its kind, and a separate act for the one case that would otherwise need two authorities, follows DEC-0254 without adding a right.

## 1. What was decided

Acts the sources give to "a person" take the authority the registry carries for them now:

- recording what a result should have been, and reporting a result wrong: *Steer processes by
  figures*;
- retiring a rule: the rule's deciding role;
- sharing an agent or a skill: the entry's owner;
- domains and working time: *Shape the structure*;
- residency, sources, trace retention, the watch, limits, message rules and stages:
  *Administer people and access*.

A rule whose deciding role nobody holds any more is retired through a separate act. Its one
authority is *Administer people and access*, and the holders of *Read alerts* are told. No act
then has two authorities.

## 2. The evidence

- DEC-0254: one authority per act.
- ADR-0257: creating, approving and setting the level of a process are rights of a role.
- UC-7.10 §1: "a rule can be retired at any time".

## 3. What was considered

- **A new right for each such act.** Rejected: it adds rights no source asks for, against the 25
  of DEC-0254.
- **Two authorities on retiring a rule.** Rejected: DEC-0254 allows exactly one per act.

## 4. Which entry permits it

M2.6, a situation that fits no entry: which authority an act given to "a person" takes is said
nowhere. The owner may overrule it in the pull request.

## 5. The entry it proposes

**M1.27** — *An act a source gives to "a person" takes the authority the registry carries for
its kind; where that would need two, a separate act carries the second.*

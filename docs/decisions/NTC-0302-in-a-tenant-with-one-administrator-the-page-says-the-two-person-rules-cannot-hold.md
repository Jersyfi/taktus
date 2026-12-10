# NTC-0302 — In a tenant with one administrator, the page says the two-person rules cannot hold

**Mode entry:** M2.6
**Kind:** unlisted
**Decided:** 2026-12-09
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D17; recorded in the pull request that records the owner's answers of 2026-12-10
**How it follows:** UC-7.1 §2 says that no level is reserved for a size or kind of organisation, and principle 10 keeps the whole autonomy range open with guardrails. A two-person rule (DEC-0255) cannot hold where only one person administers. Refusing such a tenant its acts would reserve control for larger organisations. So the rule is stated as a limit on the page, honestly, and the prepared way on the server is shown instead.

## 1. What was decided

In a tenant with one administrator, the two-person rules of DEC-0255 cannot hold: there is no
second person. The page where such an act is given says so, and shows the prepared way to do it
on the server.

## 2. The evidence

- UC-7.1 §2: "No level is reserved for a size or kind of organisation: a tenant of one person
  can set level 4."
- `docs/vision/principles.md`, principle 10.
- DEC-0255: a second person counts only after seven days.

## 3. What was considered

- **Refusing the act in such a tenant.** Rejected: control would be reserved by size, against
  UC-7.1 §2.
- **Saying nothing.** Rejected: a rule that cannot hold and is not said to fail misleads the
  reader.

## 4. Which entry permits it

M2.6, a situation that fits no entry: what a two-person rule does where there is one person is
said nowhere. The owner may overrule it in the pull request.

## 5. The entry it proposes

**M1.29** — *Where a rule cannot hold because of the organisation's size, the page says so and
shows the prepared way, and the act is not refused for the size.*

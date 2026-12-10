# NTC-0299 — *exact* is drawn as a boxed, printed label

**Mode entry:** M2.6
**Kind:** unlisted
**Decided:** 2026-12-09
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D11; recorded in the pull request that records the owner's answers of 2026-12-10
**How it follows:** UC-6.10 §2 requires that *exact* differs from every other exactness class by form and motion, never by colour alone. A printed word inside a box is a form: it is read without colour and without motion, and a screen reader speaks it. M1.20 leaves the look of a representation to the session within the distinctions UC-6.10 requires, so a boxed label keeps the distinction and the sentence of UC-6.10 §2 stays unchanged.

## 1. What was decided

In the reworked web app, a step whose exactness class is *exact* carries the word *exact*,
printed inside a box. No other class carries a box. UC-6.10 §2 is not changed for it.

## 2. The evidence

- UC-6.10 §2: "The difference is carried by form and motion, never by colour alone."
- `docs/decisions/anchors.taktus.md`, M1.20: the look of a representation is the session's,
  within the distinctions UC-6.10 requires.
- The test `test_exact_is_marked_and_no_other_class_carries_its_mark` names the mark, not its
  shape; it changes on the concept branch to look for the boxed label.

## 3. What was considered

- **A decision request.** Not needed: the distinction UC-6.10 requires stays; only its drawing
  changes.
- **Changing UC-6.10 §2 to name the label.** Rejected: the sentence already admits a form, and
  naming one drawing in a requirement would bind the look that M1.20 leaves open.

## 4. Which entry permits it

M2.6, a situation that fits no entry: whether a printed word counts as a form is said nowhere.
The owner may overrule it in the pull request.

## 5. The entry it proposes

None beyond M1.20: a printed, boxed word is a form in the sense of UC-6.10 §2, and the look of
it is the session's.

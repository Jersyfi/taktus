# DEC-0251 — Six destinations, and a heart that ticks for each check

**Category:** NON-BLOCKING
**Mode entry:** M3.2 (accepting a feature); M3.15 (what UC-6.10 requires)
**Raised in:** the web-app study of 2026-12-09 (DEC-0250), its build plan's decision D1, presented to the owner on 2026-12-10
**Issue:** none; the owner answered in conversation
**Needed by:** 2026-12-10
**Written after the answer:** the owner answered in conversation on 2026-12-10; left out of the acceptance rate (DEC-0042).

## 1. What this is about

The web app's navigation shows 25 entries, none folded away (DEC-0242). The concept proposes six destinations — Home, Waiting, Work, Reports, Health, Settings — and moves the other nineteen into tabs inside them; every tab stays visible. Part of the same decision is the home's heart: it ticks once for each check Taktus makes, also while nothing else runs. UC-6.10 §2 says that an idle system looks idle.

## 2. Why you are being asked

Accepting a feature is the owner's (M3.2), and the heart changes what UC-6.10 requires (M3.15). The proposal reverses DEC-0242, which he answered.

**Sources checked:** principle 7 of `docs/vision/principles.md` asks for transparency fitted to the role and does not fix a number of destinations; ADR-0178 and ADR-0321 describe the navigation as built; the anchor pages make it the owner's (M3.2, M3.15); the register holds no earlier answer to it; DEC-0242 decided that no entry is folded away, not how many destinations there are.

## 3. What you must decide

Whether the navigation shows six destinations, and whether the home's heart ticks for each check.

## 4. What you need to know to decide

The brief's first complaint was orientation. **If no:** the frame keeps 25 entries, the sitemap, the redirect table and every wireframe are redrawn, and stage 1b grows by about five days. **If no to the heart alone:** the heart is drawn still and shows the time of the last check as text, and UC-6.10 §2 stays.

## 5. Options

### Option A — six destinations, and the heart (recommended)

- **Meaning:** Home, Waiting, Work, Reports, Health, Settings; nineteen tabs inside them; the heart ticks for each check.

### Option B — keep 25 entries

- **Meaning:** the navigation stays as DEC-0242 left it.

### Option C — another grouping you name

- **Meaning:** the design is redrawn to the grouping named.

## 6. What is blocked

The frame of stage 1b and the home of stage 2.

## 7. How to answer

In conversation, with the sentence the build plan offered: "DEC-0251: Option A", and "yes" or "no" to the heart.

## Outcome

**Decided:** 2026-12-10
**Answer:** Option A, and yes to the heart, in the owner's words: "A — Six destinations." and "yes — the heart ticks once for each check Taktus makes, also while nothing else runs; the use-case sentence 'an idle system looks idle' changes."
**Reasoning given:** the owner: "Everything approved. Build it with the requirements that were set, present it at the end locally in a running demo and wait for my feedback."
**What it changes:** the frame is built with six destinations and every former entry as a visible tab (stage 1b); an ADR of that stage supersedes ADR-0178 §1 to §3 and ADR-0321's bands; DEC-0242 stands inside the destinations: no tab is folded away. UC-6.10 §2 is changed in this pull request and its state is `building`.
**Recorded in:** this pull request

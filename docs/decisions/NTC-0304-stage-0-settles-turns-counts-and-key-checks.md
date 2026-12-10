# NTC-0304 — Stage 0 settles turns, counts and key checks

**Mode entry:** M2.6
**Kind:** unlisted
**Decided:** 2026-12-10
**Raised in:** the stage-0 pull request of the web-app concept of 2026-12-09 (DEC-0261)
**How it follows:** each choice below follows one sentence the owner already accepted, and where two options were consistent with it the stricter one was taken: UC-1.14 §2, "Nobody reads another person's conversation", names no reader as an exception; UC-6.10 and ADR-0094 make a run a reader may not see "absent, not counted"; principle 14 and ADR-0015 forbid a figure about a named person; ADR-0093 §1 asks a release to narrow the schema once, in the migration that moves the oldest build; ADR-0263 offers a blueprint's new version and never applies it.

## 1. What was decided

Stage 0 restores what UC-1.14, UC-6.4, UC-6.10, UC-7.4 and UC-11.2 already require. Building it
needed eleven choices no anchor entry names. Each is listed with the source it follows.

1. **A count shared between readers counts no turn; a count of the reader's own list counts
   what that list shows them** (ADR-0339 §4). A count gathered per process version, and every
   figure summed from a process's runs — the overview's counts, a value stream's figures, the
   variants — is shown alike to everyone who sees the process, and counts no run that is
   someone's alone, the starter's own neither. A count that is the length of a list a person
   reads — Today's "waiting for you" and its failures of the last day — counts what that list
   shows them, their own failed turn among it, and no other reader's count includes it.
   *Follows:* UC-13.7 §2 (row 0.7 of the build plan) makes a count the length of the list it
   heads; UC-6.10 and ADR-0094 make a run a reader may not see absent and not counted. Counting
   a turn in a shared figure for its starter alone would make one figure differ between readers
   by exactly what `may_see` withholds.
2. **The visibility columns went into migration 0114**, beside the credential index, and not
   into a migration of their own. *Follows:* 0114 already moves the oldest build to itself
   (ADR-0093 §1); a second migration would narrow nothing more and add a step to the upgrade.
   Less ceremony, the same substance.
3. **The role `owner` gets no exception from a turn's privacy**, nor does an administrator.
   *Follows:* UC-1.14 §2 names no exception, and stage 0 introduces no right (DEC-0261).
4. **Turns are left out of the variants view** of a process (ADR-0147): its variants count no
   run that is someone's alone and name none as an example. *Follows:* the variants are counts
   of runs; UC-6.10 and ADR-0094 make such a run absent and not counted.
5. **A key check counts its wrong keys on its own pending act** (`PendingAct.attempts`) and
   closes at the third. *Follows:* ADR-0342 asks the check to close after three wrong keys; the
   count belongs to one act that waits for one person's confirmation, is never summed, compared
   or shown, and ends with the act. A count per person, or a table of failed attempts, would be
   a figure about a named person (principle 14, ADR-0015); the act's own field is not.
6. **The conversation process an operator names is its starter's, whatever its version**
   (ADR-0339 §6). *Follows:* an instance keeps S-09 version 1 until a person registers version
   2 (ADR-0263); without the rule, its new turns would be read by others, which UC-1.14 §2
   forbids. A rule of the composition holds it from the first start of the release.
7. **A model trial with a case of a process the reader may not see is left out whole**, and
   answered `404`, instead of being shown without that case. *Follows:* the report sums every
   case into each candidate's passed cases, money and tokens; a part of it would carry the
   hidden runs in its figures. UC-6.10: absent, not counted.
8. **A decision request the previous release left `answered` is opened again by migration
   0115**, its words kept as `last_answer`, instead of the web app offering an answer for the
   state `answered`. *Follows:* UC-7.4 asks that words no option can be read from take no
   effect and leave the request answerable; this release writes such a request as `open`
   (ADR-0008). One state for one situation keeps every list and count that reads `open` right,
   where a web change would fix one page.

9. **A plan naming a process the reader may not see opens as one naming an unused name, and
   its commissioning is refused as that process's proposals are.** `POST /plans` with
   `describes` answers alike for both; the expert mode sets no `describes` for any name;
   commissioning such a draft answers `404` with the words "no process" and its name, the answer the same person gets
   from the proposals of that process, and nothing is proposed, run or created for it.
   *Follows:* UC-6.4 §2 makes a process the reader may not see absent; ADR-0290 lets a draft
   name a process that does not exist yet. **The residual:** the commissioning tells the person
   that the name belongs to a process they may not see. They learn the same today by proposing
   a version of that name (`POST /processes/{name}/proposals`), and by registering a process of
   that name, which is refused as a name taken; nothing about the process itself is shown.
10. **`process.approve` is asked only once some role of the tenant holds a right of a
    process.** Starting a model trial, declining an offer, and confirming or rejecting an
    evaluation case need the right registering a version needs, asked as registration asks it
    (ADR-0257 §2). On a tenant whose roles hold no right of a process, these acts stay open to
    every person, as registering does, until the registry of rights of the next stage.
    *Follows:* UC-7.3 §2 asks no act to need a wider right than the act it prepares; ADR-0257 §2
    is how registration asks it today.
11. **An intake event whose sender cannot be placed is answered `404`, no longer `422`.** It is
    completed only by its sender; an event that is not the caller's, or whose sender no identity
    answers to, is absent to the caller. *Follows:* UC-6.4 §2: what a reader may not see is
    answered as what does not exist, and a different status would say that it exists.

## 2. The evidence

- UC-1.14 §2; ADR-0339 §3, §4 and §6; `reporting/domain/service/visibility.py`, `may_see` and
  `may_count`.
- `tests/composition/test_conversation.py::test_on_a_tenant_with_s09_version_1_only_a_new_turn_is_its_persons_alone`
  starts from a tenant with S-09 version 1 only.
- `tests/adapters/rest/test_process_guard.py::test_a_trial_of_a_hidden_process_is_left_out_and_absent`.
- `tests/adapters/persistence/test_migration_erased_subjects.py` runs migration 0115 as a login
  that is no superuser, with row-level security in force, over requests left `answered`.
- `tests/architecture/test_no_figure_names_a_person.py` lists `PendingAct` as a record of one
  act, and the run facts that carry `read_by` likewise; none is summed per person.

## 3. What was considered

- **A decision request for each.** Not needed: each follows a sentence already accepted, and
  none is strategic (CLAUDE.md §8).
- **Counting a person's turns for that person alone** (1). Rejected above.
- **A right for the owner to read every turn** (3). UC-1.14 §2 names none; it would be a new
  requirement, mode 3.
- **Registering S-09 version 2 on every tenant during the upgrade** (6). Rejected: a blueprint's
  later version is offered, never applied (ADR-0263); the rule needs no change of a tenant's
  processes.
- **Showing the part of a trial the reader may see** (7). Rejected above: its figures are sums.
- **Showing the answer control for `answered` in the web app** (8). Rejected above.
- **Refusing a plan naming a hidden process when it is opened** (9). Rejected: an unused name
  opens a draft, so the refusal would tell the reader at once that the name is taken.
- **Asking `process.approve` on every tenant** (10). Rejected: on a tenant whose roles hold no
  right of a process, nobody holds it, and every person would lose acts registration leaves
  open to them.

## 4. Which entry permits it

M2.6: "A situation that fits no entry of this page, decided according to the source the vision
and the existing anchors provide." None of the eight changes a use case's requirement, a
contract, a limit or a level; each settles how a requirement already accepted is met, which no
entry of modes 1, 3 or 4 names.

## 5. The entry it proposes

M1.27: **How a run a reader may not see is kept from a figure** — left out whole, counted for
nobody, never counted per person — follows UC-6.10 and ADR-0094 and is the session's, without a
notice, as long as no figure shows what `may_see` withholds.

# DEC-0248 — A colleague could read another person's conversation as runs

**Category:** DEFECT
**Raised in:** the review of the web app's concept (DEC-0245), finding F1 of its security review
**Issue:** #711, opened with the pull request that corrects it (#710); a defect is corrected,
not asked (ADR-0017 §2). The issue exists because the fault let people read what they must not;
it was opened only once its correction was proposed.

## 1. What this is about

ADR-0325 §1 says a conversation is one person's. UC-1.14 requires that nobody reads another
person's conversation. The code did not hold either. Every turn of "Ask Taktus" starts a run of
the conversation process with the person's message in the run's inputs
(`src/taktus/composition/conversation.py`). A run was visible to every reader of the tenant who
may see its process (`src/taktus/components/reporting/domain/service/visibility.py`). So a
colleague could list another person's turns as runs and read their messages, the steps'
results, the origins and the explanations. The colleague could follow new turns on the stream
of changes and count them on Today. A reader with the owner's role could read a trace inside
such a run, had one existed. The repository contradicted itself: the ADR and the use case
promised what the code did not do. It also broke principle 14, because who asked what, and
when, was readable by others. The tests of UC-1.14 proved that nobody settles another person's
act, and never tried to read another person's turn.

## 2. Why you are being asked

You are not. Code that contradicts its ADR is a documentation defect; the ADR wins, and the code
is corrected (CLAUDE.md §1, §8).

## 3. What you must decide

Nothing.

## 4. What you need to know to decide

- **The correction.** The conversation process is private (ADR-0325 §7). The one predicate that
  every reading path asks hides it from every reader: its runs, their content, their changes,
  every count of them and every trace inside them. The owner's role and a role holding
  `tenant.administer` get no exception. The person sees their turns in the conversation, and
  nowhere as runs. Starting a turn still works: it asks whether the structure lets the person
  see the process, and nothing else.
- **Why one rule closes every path.** Every path that shows a run, a count or a trace already
  asks `visibility` (ADR-0055 §5). The rule sits inside that predicate, not in the reader each
  path forms, so a reader formed without the structure's `unseen` set is under it too. The one
  path that listed processes without the predicate, the scheduled reports, leaves the private
  process out.
- **The tests.**
  `tests/adapters/rest/test_a_conversation_is_its_persons_alone.py`: a person has a turn; a
  colleague, a colleague with the owner's role and one holding `tenant.administer` each try
  twenty-one probes and find nothing; every probe but the two of the trace is first shown to
  find the turn while the rule is off; the person keeps the turn in their conversation; an ordinary process's run is seen as
  before. `tests/components/reporting/test_visibility.py` holds the predicate, the trace and its
  sharing included.
- **Who it affects.** Every instance that names a conversation process, from release 1.0's
  conversation (ADR-0325) until this correction. Runs already stored are hidden at once: the
  rule is applied when a run is read. What a colleague read before is not undone.
- **What it does not cover.** The ledger export, the database itself, and figures counted per
  adapter (ADR-0325, *Where this promise ends*).
- **The gate is stricter, not weaker.** No check was removed or loosened.

## 5. Options

None for the owner.

## 6. What is blocked

Nothing.

## 7. How to answer

Nothing to answer. To object: "Reopen DEC-0248" in an issue.

## Outcome

**Corrected:** 2026-12-05
**What was wrong:** a run of the conversation process, with the person's message, was visible
to every reader who may see the process, the owner's role included.
**Why it was wrong:** a turn was made a run, and a run's visibility was decided by its process
alone; nothing marked the conversation's runs as one person's.
**What it now says:** the conversation process is private; no reader sees its runs, their
content, their changes, their counts or their traces, on any path that asks the predicate.
**What changed in substance:** nothing that was required; the code now holds what ADR-0325 §1
and UC-1.14 already promised.
**Recorded in:** #710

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

- **The correction.** A turn's run is marked private when the conversation starts it, and the
  mark is stored with the run (migration `0114`). The one predicate that every reading path
  asks hides a marked run from every reader: the run, its content, its changes, every count of
  it and every trace inside it. The conversation process is private too. That hides the turns
  stored before the mark, and keeps the process from being started by hand (ADR-0325 §7). The
  owner's role and a role holding `tenant.administer` get no exception. The person sees their
  turns in the conversation, and nowhere as runs. Starting a turn still works: it asks whether
  the structure lets the person see the process, and nothing else.
- **No count and no case holds a turn.** Every reader that counts, sums, measures or learns
  from runs reads them through `public` (`run/domain/model/run.py`), which leaves a marked run
  out — a turn never becomes a measure, a training case or a recording. A process with a
  marked run has no figure, because the value ledger counts a process's runs by its entries.
  Today and the operation's pages read incidents through one filter.
- **No page, request or remedy leaks a turn.** A list of runs asks the store for unmarked runs,
  so no page and no cursor names a turn. A decision request a turn raises is addressed to its
  person alone and reaches no channel. A remediation of a turn is marked too. The wrong-result
  view of a turn is answered as none. The turns stored before the mark are marked when an
  instance of this release starts with the conversation process named.
- **Nobody is told of a turn.** An escalation of a turn is recorded as not sent, with the
  outcome `private`, and reaches neither the owner's channel nor `GET /owner/reports`. A run's
  answer in the channel its command came from is not said for a turn. An incident about a turn
  is not shown. A turn that cannot be answered is said as "no answer was formed" and cancelled
  as its person, so that it waits on nobody.
- **Why one rule closes every path.** Every path that shows a run, a count or a trace already
  asks `visibility` (ADR-0055 §5). The rule sits inside that predicate, not in the reader each
  path forms, so a reader formed without the structure's `unseen` set is under it too. Every
  path that holds a run passes its mark; the paths that read only the ledger look the run up.
  The scheduled reports, which listed processes without the predicate, leave the private
  process out.
- **The tests.**
  `tests/adapters/rest/test_a_conversation_is_its_persons_alone.py`: a person has a turn; a
  colleague, a colleague with the owner's role and one holding `tenant.administer` each probe
  every path a run, its content, a count or a message about it is shown on, and find nothing.
  For each of the three, each probe is first shown to find the turn with the rule off, or is
  listed as showing nothing either way. The mark alone hides a turn when the setting is
  removed. A turn that cannot be answered reaches nobody and waits on nobody. A private worker
  run's trace is read and shared by nobody. The person keeps the turn in their conversation; an
  ordinary process's run is seen as before. `tests/components/reporting/test_visibility.py`
  holds the predicate.
- **Who it affects.** Every instance that names a conversation process, from release 1.0's
  conversation (ADR-0325) until this correction. Runs already stored are hidden at once by their
  process, and marked at the first start of this release. What a colleague read before is not
  undone.
- **Found beside it, not fixed here.** A person's own data-protection request does not find
  their conversation: #712.
- **What it does not cover.** The ledger export, the command line, a data-protection search,
  telemetry, figures counted per adapter, and a platform alert that names a run by its
  identifier (ADR-0325, *Where this promise ends*).
- **Met on the way.** `GET /summary` failed for the owner where a figure carried no value: it
  read the value as a required key. It now reads it as optional.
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
**What it now says:** a turn's run is marked private, and the conversation process is private;
no reader sees such a run, its content, its changes, its counts or its traces, on any path that
asks the predicate, and nobody is told of it or asked to answer for it.
**What changed in substance:** nothing that was required; the code now holds what ADR-0325 §1
and UC-1.14 already promised.
**Recorded in:** #710

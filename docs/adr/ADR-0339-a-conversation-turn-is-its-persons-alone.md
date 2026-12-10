# ADR-0339 — A conversation turn is its person's alone

**Status:** accepted · amends ADR-0055 §5, ADR-0094 and ADR-0325 §1 · UC-1.14 §2, stage 0 of the web-app concept (row 0.2)

## Context

UC-1.14 §2 requires: "Nobody reads another person's conversation." ADR-0325 §1 keeps a
conversation as one person's record, and ADR-0325 §3 makes every turn a run of a process the
operator names, S-09 as shipped. The run of a turn holds the person's message as its input, the
turns before it, the names of what the person may see, and the model's answer. It is read with
the person's own rights.

The record of the conversation was the person's alone. The run of each turn was not. The one
visibility predicate (ADR-0055 §5) let every reader of the tenant who may see the process S-09
read each of its runs. On 2026-12-09 a reader without any role read another person's turn on
`GET /levels/runs/{run}`, `GET /runs/{run}/spend`, the origin of its result and the explanation
of its model step (security review R3, finding P10). A turn that failed was delivered to the
owner role as an escalation, with its situation (review R10, finding 7). The owner role could
then read a run that read records with another person's rights. The counts of the start page
and the overview counted the turns of every person (ADR-0094).

The fix has to hold on every path that reads a run, the stream of changes and every count. A
list of routes would miss the next route. So the rule goes into the predicate itself.

## Decision

### 1. A version declares who reads its runs

A process bundle may carry the field `visibility`. Its value `process`, the default, keeps every
version as it was: whoever may see the process reads its runs. Its value `starter` makes each run
the person's alone who started it. The field is additive: a bundle without it registers as
before, and a version written back as a bundle carries it (`bundle_of`). The shipped S-09 goes
to version 2, which declares `visibility: starter`.

### 2. A run copies it when it is created

The run engine reads the version's `visibility` when it creates a run and keeps it on the run
(`Run.visibility`, column `run.visibility`, migration 0114). A run therefore says itself whose
it is, whatever version is active later.

Runs stored before this decision are marked twice over. Migration 0114 marks every run a
person's conversation names as the run of one of its turns or as the run still thinking, and
every run of the conversation process the operator names, where its environment names one.
And every instance, when it starts and before it serves anything, marks every stored run of
the conversation process it names (`hold_conversations`, port `StarterMarks`). The second does
not depend on what the migration's environment held: a migration may run where only the
database's address is set, as a cluster's migration job does. The instance starts a turn only
of the process it names, so every turn taken before this decision is its person's alone as
well. Only the column `run.visibility` is written; a runner holding a run meanwhile loses
nothing. Every run records who started it (`run.identity` is never empty), so every run marked
has the one person who reads it.

### 3. The one predicate holds it

`RunRef`, the value every read hands to the predicate, carries `starter`: the person a run is
read by alone, or none. The field has no default, so that every place that names a run has to
say which. `visibility.may_see` lets a reader see such a run only when the reader is that
person. No role widens it: neither an administrator nor the holder of the role `owner` reads
another person's turn. Every read of a run answers such a run as absent, with the same `404` as
a run that does not exist, and the stream of changes leaves it out of its snapshot and its
changes (ADR-0055 §5).

A read that names runs without holding them — from the ledger, from provenance records, from a
projection — asks the run component which of them are someone's alone, counted where the runs
are stored (`run.application.query.starters`).

### 4. No count shared between readers shows them

Two kinds of count are told apart.

- **A count gathered per process version** (ADR-0094), and every figure summed from the runs of
  a process — the overview's counts, a value stream's figures, the variants of a process — is
  shown alike to everyone who may see the process. `CountedRuns`, the value such a count hands
  to `may_count`, carries `alone`. The runs that are each their starter's alone are counted
  apart, and `may_count` shows that count to nobody, the starter neither. Counted for the
  starter alone, it would make the same figure differ between readers by exactly the runs
  `may_see` withholds.
- **A count that is the length of a list a person reads** — Today's "waiting for you" and its
  failures of the last day — counts what that list shows that reader (UC-13.7 §2). The starter
  sees their own failed turn in it, so their count includes it. Nobody else's list shows it, so
  nobody else's count does.

### 5. A failed turn waits for its person only

The escalation watch records the escalation of a run that is its starter's alone as
`escalation.not_sent`, outcome `starter`, as it does a rehearsal's (ADR-0338). It raises no
report, sends no message to any role, and the escalation is never overdue. The person reads in
their own conversation that no answer was formed, as ADR-0325 already says. The start page lists
the failed turn to its person, and to nobody else.

### 6. The conversation process an operator names is its starter's, whatever its version

Nothing registers a shipped bundle's new version on an instance by itself: a later version of
a blueprint is offered, never applied (ADR-0263). An instance installed before this decision
registered S-09 version 1, which declares nothing, and would go on creating turns every reader
of the process reads. So the run engine is told, besides each version's declaration, which
processes are each run's starter's alone whatever their version says: the conversation process
the operator names in `TAKTUS_CONVERSATION_PROCESS` (`VersionVisibilities`, `alone`). It is a
rule of the composition, not a probabilistic method, and it needs no step of the operator. The
upgrade guide still asks the operator to register S-09 version 2, so that the bundle says
itself what the instance does.

## Alternatives

- **A list of the routes that read a turn.** Review R3 found four routes such a list missed.
  Every new route would have to be added by hand, and a missed one would show another person's
  conversation.
- **Hide the process S-09 from every reader but its operator.** The process would vanish from
  the overview, and still every run of it would be one person's to others with access to the
  process. The rule is about the person, not the process.
- **Give the owner role a right to read every turn.** UC-1.14 §2 names no such exception, and
  stage 0 introduces no right.
- **Read the version's visibility at every read.** Every read would have to load the version of
  each run, and a run would change who reads it when its version changed. A run copies it once.

## Consequences

- The process component gains `ProcessVersion.visibility` and the column
  `process_version.visibility`. The run component gains `Run.visibility`, the column
  `run.visibility`, the port `Visibilities`, which the composition answers from the versions,
  and the query `starters`.
- The reporting component's `RunRef` gains `starter` and `CountedRuns` gains `alone`. The facts
  of a run say `read_by`; no level draws it. The architecture test of principle 14 lists them as
  records of one act.
- About twenty places that name a run say whose it is. The wrong-result view of ADR-0147 leaves
  out a run that is another person's alone, and its variants of a process count no run that is
  someone's alone and name none as an example.
- S-09 is version 2. On an instance that registered version 1, every new turn is its person's
  alone from the first start of this release (§6); the turns it already took are marked by
  migration 0114. Registering version 2 is a step of the upgrade guide.

## Where this promise ends

The ledger and its export still show that a turn ran: the entries of a run carry its identifier,
its process version, its states and who acted, as every run's do (ADR-0006). Whoever reads the
ledger whole, or holds the database, sees that a person took a turn and when, and not what was
said; the conversation and the run's inputs stay out of the ledger. Only a version that declares
`visibility: starter`, and the conversation process the operator names, are held to this rule.
A run of another process that some person starts as a conversation of their own, without
either, is read as before; so is a turn started while no conversation process is named, which
the instance does not start. An instance marks the runs of the conversation process it names when it starts
(`TAKTUS_CONVERSATION_PROCESS`); the runs of a conversation process an operator named once and
no longer names are marked only where a conversation still names them. The paging cursor of a process level
names the last run of its page, which may be another person's turn, as an opaque mark.

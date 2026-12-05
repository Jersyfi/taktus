# ADR-0325 — Taktus converses over its model port: each turn a run, and every act waits for the person's yes

**Status:** accepted · extends ADR-0277, ADR-0304, ADR-0261, ADR-0008, ADR-0324 · UC-1.14, DEC-0239 · amended 2026-12-05 (DEC-0248): a turn's run is seen by no reader as a run (§7)

## Context

The owner could not find how to talk to Taktus. Five surfaces each read a little: the plan
dialogue's guided questions, the chat's phrasebook, a session in a project, the tools of a
person's own agent, and the command line. Only two processes read free language with a model:
a change in dialogue (S-07) and a process from a description (S-08). The session of ADR-0277
has a port for a counsel that thinks a question through, and nothing behind it.

DEC-0239 decided "both, Taktus leads". A person's own agent may build (ADR-0324), and Taktus gets
a conversation of its own, over its own model port, in the web app and the chat, as easy to
use as a chat assistant. A vendor's agent program never leads that conversation
(`docs/vision/non-goals.md`; UC-1.1); it may only serve as a worker inside a step.

Four things already hold and must keep holding. Every act on the control plane acts as one
identity. A language model never produces an `exact` value. A free-text answer is read back and
confirmed before it counts (ADR-0008). Every call of a model is budgeted and in the ledger,
because it is a step of a run (control-plane.md §1).

## Decision

### 1. A conversation is one person's, in a tenant, tied to no project

A **conversation** (`Conversation`, command component) is one person's running exchange with
Taktus in one tenant: their turns, Taktus's answers, and the acts Taktus proposed with their
state. It is one record whatever channel a turn came through, found by an identifier derived
from the tenant and the person. It keeps the last 200 turns. It is stored in the table
`conversation` (migration `0113`), under row-level security like every table.

It is not the session of ADR-0277. A session belongs to one project and names a source for every
statement. A conversation belongs to no project, and its answers are Taktus's own. The session
stays as it is; its counsel port stays unanswered (§6).

### 2. Taktus proposes acts only from the closed list

The acts Taktus may propose are the closed list of ADR-0324 §1, and only they. Reads are not
acts: what the person may see is given to the model with the turn (§3). An act proposed is
checked by rule — on the list, its arguments declared and of their kind, on a process the
person may see — and read back by rule (`composition/building.py`). An act that fails the check
is not kept, and the answer says so.

### 3. Every turn is a run of a process the operator names

A turn is kept, and a run of the conversation process starts as the person. The operator names
that process (`TAKTUS_CONVERSATION_PROCESS`); it is a tenant's bundle, never a default of the
product (ADR-0092). The repository ships S-09 (`blueprints/self-operation/`):

| Step | Method | Exactness | What it does |
|---|---|---|---|
| `context` | rule | sourced | reads the message, up to twelve turns before it, the closed list of acts, and the processes and open plan drafts the person may see, through the loopback connector |
| `think` | llm | free | answers in words, and names at most one act with its arguments, as one JSON object |
| `answer` | rule | exact | keeps the answer as Taktus's turn; checks the act and reads it back by rule; keeps it waiting |

Because the turn is a run, its model call is budgeted, its steps are in the ledger, and its
provenance is written, as for any run. This is the pattern of the rollout channel's assistant
(ADR-0261): a person's message is an input of a process, never a command.

The only value a model produces is `free`: an answer in words and a proposal. The `exact` value
of the run — whether the act is on the list and fits — is produced by a rule. An answer the rule
cannot read as the agreed form is kept as "no answer could be formed", and no act is kept.

### 4. Only the person's yes acts

An act waits in the conversation, `waiting`, until its person says yes or no. A yes does the
act through the services every surface uses, as the person; a no records that nothing was done.
What came of it — the draft opened, the run started, the refusal — is Taktus's next turn, with
links to what was created. Either is a ledger entry with the person as actor. Nobody else
settles a person's act.

### 5. The surfaces

- **The web app.** `GET /conversation`, `POST /conversation` (`202` with the run) and
  `POST /conversation/acts/{act}` with `yes`. The page "Ask Taktus" (`#/ask`) shows the turns,
  a card for each act with "Yes, do it" and "No", and the links of what was done. It asks for
  the conversation again while a run is forming the answer.
- **The chat.** ADR-0326.
- **A person's own agent** confirms acts with `confirm_act` (ADR-0324 §3); it has no turns.

### 6. The project session's counsel stays unanswered

ADR-0277's `Counsel` port is a synchronous call inside a request. A call of a model there would
be no run: no budget, no step in the ledger. It is therefore not answered by the model port.
A session in a project keeps answering with the passages of the project's knowledge, each naming
its source. A person who wants Taktus's own reasoning asks in the conversation.

### 7. A turn's run is seen by no reader (amended 2026-12-05, DEC-0248)

A turn's run carries the person's message in its inputs. Its steps carry what the person was
told. §1 makes the conversation one person's, so a turn's run is **private**.

**The mark.** The conversation marks the run private when it starts it (`Run.private`, stored
with the run, migration `0114`). The mark never changes. It holds whatever the conversation
process is called later, and whether or not the setting names one.

**The predicate.** The one predicate that every reading path asks
(`src/taktus/components/reporting/domain/service/visibility.py`, ADR-0055 §5) says no for a
marked run to every reader. No reader sees such a run. No reader reads its steps, origins,
explanations, queries, spend or ledger entries, or a trace inside it. No reader receives its
changes on the stream. No list, count, figure, report or vital sign counts it. The rule holds
for every role: the owner's role and a role holding `tenant.administer` get no exception.
Sharing a trace of such a run is refused, because the share asks the same predicate.

**The private process.** The composition also names the conversation process private, once,
when it wires the instance, from `TAKTUS_CONVERSATION_PROCESS`. That process is not offered to
anyone to start by hand, not drawn, and not counted. When an instance starts with the process
named, it marks every run of that process that carries no mark yet (`mark_earlier_turns`):
the turns stored before the mark existed, and any a replica of an earlier release started. The
migration cannot do it, because it does not know the name. The only composition that serves a
read is `taktusd`'s `wire`, which names the process and marks the earlier turns before it
serves; no other builds the HTTP surface.

**No page ends on a turn.** A list of runs read a page at a time asks the store for unmarked
runs only, so no page holds a turn and no cursor names one. The versions a list by process
reads are counted over unmarked runs. The process level's pages and the stream's snapshot ask
the same.

**A request a turn raises is its person's.** A decision request raised by a marked run is
addressed to the run's person alone (`private_to`, migration `0114`), whatever role decides it.
No holder of that role lists it, reads it or answers it, and it reaches no channel. A
remediation of a marked run is marked too, and so is a run derived from it. The view of what a
wrong result reached (`GET /dependencies/wrong-result/{run}/{step}`) answers a turn as one that
does not exist, to every reader, its person included: a turn is never shown as a run.

**No count and no case holds a turn.** The repository lists every run, because the engine, the
conversation, a data-protection search and the tenant's export must find them all. Whatever
counts, sums, measures or learns from runs reads them through `public`, which leaves a marked
run out: a measure of a step and the cases a method move trains on, the open blocks and the
waits per role, a value stream's runs, a process's use, its comparison runs, a shared skill's
use, a domain's figures, and a rehearsal's recordings. The value ledger and accounting fold a
process's runs from its ledger entries, per process and day, and cannot leave one run out; a
process with a marked run therefore has no figure at all.

**Nobody is told of a turn.** An escalation of a private run is recorded as
`escalation.not_sent` with the outcome `private`, as a rehearsal's is (ADR-0338), and reaches
nobody. A run's answer in the channel its command came from (ADR-0239) is not said for a
private run: the conversation says its own answer, in the place the person wrote, and nowhere
else.

**A turn waits on nobody.** A turn's steps fall back to a person in the bundle. For a private
run that fallback is never taken by anyone: a turn whose run escalated, halted or came to wait
for a person is said in the conversation as "no answer was formed". The conversation then
cancels the run as its person, so that it waits on nobody and nobody else is asked for it.

The person sees their turns in the conversation itself (`GET /conversation`), and nowhere as
runs. A turn is never drawn as a run, to anyone (DEC-0245). A run started by an act the person
confirmed is a run of another process, and is seen as any run is.

A turn is started under a predicate of its own, `may_converse`: the process is private, and the
organisation's structure lets the person see it. Only the conversation asks it.

## Alternatives

- **A vendor's agent program as the engine.** Rejected: `docs/vision/non-goals.md` keeps an
  agent runtime out of the core, and UC-1.1 keeps the conversation Taktus's. Such a program may
  serve as a worker inside a step.
- **The model port called inside the request.** Rejected: the call would be outside any run,
  so outside the budget and the ledger. A turn would also hold a request open for as long as
  the model takes.
- **The model calls tools in a loop.** Rejected: the model port is single-turn and offers no
  tools (`ports/model.py`). One proposal per turn, read back, keeps every act with the person.
- **The session of ADR-0277 without a project.** Rejected: a session's every statement names its
  source in the project's knowledge; a conversation without a project has none to name.

- **The private process alone, without a mark on the run.** Rejected for §7: every turn would
  depend on a setting staying as it is, and on module state the composition fills.
- **The conversation process added to every reader's `unseen` set by the directory.** Rejected
  for §7: a reader formed outside the directory — a report for a role, a view shared with a role,
  a step's queries — would still see the runs. Starting a turn asks whether the person may see
  the process, so the turn itself would be refused.
- **A check on each route that reads runs.** Rejected for §7: a route added later without the
  check would show the runs again. One predicate is asked by every path already.
- **The person sees their own turn's run.** Rejected for §7: a run does not carry whose it is
  to the predicate, and a turn is never drawn as a run (DEC-0245). The conversation shows the
  person everything a turn produced for them.

## Consequences

- New: the record `Conversation` and its table (migration `0113`), the setting
  `TAKTUS_CONVERSATION_PROCESS`, the capability `orchestrator.conversation` of the loopback
  connector with `context` and `answer`, and S-09.
- The ledger gains `conversation.said`, `conversation.answered`, `conversation.act_confirmed`
  and `conversation.act_declined`, each with the person as actor. No measure is computed from
  them per person (principle 14).
- An instance without the setting has no conversation; the page says so, and names the setting.
- The conversation process is private (§7). Its versions are registered and rolled back by
  bundle and command line; the web app and a person's own agent show no page of it.

## Where this promise ends

The conversation answers from what it is told: the message, twelve turns before it, the list of
acts and the names of what the person may see. It does not read a process's steps, a run's
results or the knowledge system; an answer about them is the model's, and may be wrong. The rule
checks that an act is on the list and fits; it does not check that the act is what the person
meant — the read-back and the person's yes do. One turn is answered at a time: a turn while a
run is still forming the last answer is refused, until that run ends. A run that waits on a
person — the model unreachable, its fallback the owner — ends the wait for the conversation only
in that it is said as "no answer was formed". The answer arrives when the run reaches its last
step; the web page asks for it again every few seconds and does not stream it. How short and how
good an answer is depends on the model the purpose `reasoning` resolves to.

What §7 hides is what the application shows through the predicate and the producers it names.
Some readers stay outside by design:

- **The ledger export** (`GET /ledger/export`, the owner's role only) carries every entry of the
  tenant, a turn's included. Its entries carry identifiers and digests, no text. It exists so
  that the chain can be verified outside Taktus (ADR-0253), which needs every entry.
- **The command line** (`taktusctl`) reads the database as the operator. Whoever operates the
  instance can read every table; the rule is the application's, not the database's.
- **A data-protection search** (ADR-0176) lists a turn whose provenance names the subject. The
  law requires that every holding about a person is found.
- **Telemetry spans** name a turn's run and its steps, without the message. They serve the
  operator, not a reader of the tenant.
- **The register of processing activities** lists the process, as data protection requires.
- **A figure computed per adapter** rather than per process — a model's use and cost, a shared
  adapter's use by unit — counts a turn's model call, without its content.
- **An alert of the platform** (ADR-0106) — a lost claim, a capacity crossing — may name a
  turn's run by its identifier, without its content, to the owner's role. An incident is shown
  only where its process and its run may be seen.

The promise holds from the moment every replica runs this release. While a replica of an
earlier release still serves, it has no predicate for the mark: it lists marked turns to its
readers, and its scheduler escalates them to the owner and answers them at the command's reply
address. A turn the conversation cancels because it waited is cancelled at its next step
boundary if it resumed between the conversation's read and the cancel, and an answer formed
meanwhile may follow "no answer was formed". A limit held per unit counts a turn's use, as it
must to hold; where a unit has one person, that count is a count about the person. A rehearsal
of the conversation process finds no recording of its reads in a marked turn and is not
rehearsed from one.

A turn stored before 2026-12-05 is marked at the first start of this release with the setting
`TAKTUS_CONVERSATION_PROCESS` naming its process. An instance started without the setting, or
with another name, marks none of them, and they stay unmarked until a start names it. While a
release before this one and this one run side by side, a turn the earlier release starts carries
no mark until the next start. A person's own data-protection request does not yet find their
conversation (#712). A reader who read a turn
before 2026-12-05 keeps what was read. A turn cancelled because it waited is cancelled only once
its person looks at the conversation again; until then it stays escalated or waiting, seen by
nobody and asked of nobody. Where no steering is wired, it is not cancelled at all. A process a
tenant builds to answer people privately is not private unless it is the one the operator
names.

# Blueprint `self-operation`

The processes Taktus runs for itself, on itself: the checks of its own claims, and its own
documentation beyond the repository. This is the first blueprint whose subject is Taktus, and its
first process is the check of the product's own central claim.

| Process | State | Bundle |
|---|---|---|
| **S-01 Removal test** — one integration is withheld, the processes that use it are exercised, the verdict is recorded | **runs** weekly | [`processes/S-01-removal-test.yaml`](processes/S-01-removal-test.yaml) |
| S-02 Takeover test — a person runs a process by hand from its instructions | **a person's act**, recorded with `taktusctl takeover trial`; every bundle carries its instructions, and the automated test of the path is `tests/composition/test_takeover_test.py` (ADR-0180) | — by design: a trial is what a person did |
| **S-03 Restore drill** — the newest backup restored without Taktus, into a server of its own, and every tenant's ledger chain verified against the heads taken before | **runs** weekly, from the chart (`backup.drill.enabled`) on a cluster and from the compose file's service `backup` on one machine, not from Taktus | — by design: see below |
| **S-04 Load measurement** — how many concurrent runs one instance carries, at which latency, on stated hardware | **runs** when a person measures, `taktusctl load measure`; the first measurement is `docs/runs/2026-11-07-the-load-one-machine-carries.md` | [`processes/S-04-load-probe.yaml`](processes/S-04-load-probe.yaml), the probe it runs many times at once |
| **S-05 Guides** — the administration guide and the guide for users, rendered from the repository and put into the knowledge system; a hand edit is kept and reported | **runs** daily | [`processes/S-05-guides.yaml`](processes/S-05-guides.yaml) |
| **S-06 Maturation** — every step measured, and a step on a language model proposed a trained model where the evidence holds; never applied | **runs** weekly | [`processes/S-06-maturation.yaml`](processes/S-06-maturation.yaml) |
| **S-07 Change in dialogue** — a request in a person's own words becomes a proposal for a changed process; nothing is registered | **runs** when a person asks, from the web app or the chat | [`processes/S-07-change-in-dialogue.yaml`](processes/S-07-change-in-dialogue.yaml) |
| **S-08 Process from a description** — a description in a person's own words becomes a proposal for a new process; nothing is registered | **runs** when a person describes a process the tenant does not have, from the web app or the chat | [`processes/S-08-process-from-a-description.yaml`](processes/S-08-process-from-a-description.yaml) |
| **S-09 Conversation turn** — a person's message is answered, and an act it proposes is read back and waits for their yes; nothing is done | **runs** when a person writes to Taktus, from the web app or the chat | [`processes/S-09-conversation-turn.yaml`](processes/S-09-conversation-turn.yaml) |

## S-01 Removal test

Principle 13 and ADR-0003 promise that every integration can be removed: removing it changes
quality or cost, but breaks no process. Until this process existed, that promise had been
tested by nobody — the conformance suites report the removal test as *pending* (W-12, C-10;
DEC-0005), because a suite that talks to one adapter cannot remove it from processes. Now there
are processes, and this is the test. A test that runs once in its life proves nothing; one that
runs weekly is evidence.

**What one run does**, for one integration named as its input (`worker.endpoint`, or
`worker.<name>` for one of several workers, `connector.<label>`, `model.endpoint`, or
`persistence.database`):

1. **describe** — reads from the instance what the integration serves, which other configured
   adapter serves the same, and which registered processes use it.
2. **admit** — checks that the integration is configured and of a known family (`exact`).
3. **exercise** — withholds the integration, rehearses every registered process that uses
   it, and restores it. An instance's configuration is its environment and does not change
   while it runs, so the three are one operation: the instance builds the same engine over the
   same stores with the integration left out of the adapter pools, runs the process through
   it, and the unchanged configuration is the restored state. A process is run twice, with and
   without, and both runs are **rehearsals** (ADR-0030): a connector operation declared
   `write` or `delivery` is never sent, and answers with the recorded response of its most
   recent real call through the same adapter; reads are real. The two runs are compared by
   where each came to. A process is not run, and its verdict rests on *resolution* alone —
   which adapter would serve each step without the integration, and what the step's declared
   fallback is — when an outward operation it would call has never been called for real on
   this instance, when a worker step may reach hosts, or when an input has no example. The
   finding says which. Every rehearsal run is in the ledger, and every one of its entries
   carries `rehearsal: true`; a rehearsed outward step finishes `rehearsed` and writes no
   egress entry. The run *with* the integration puts it first in its pool, so an adapter
   configured behind another that serves the same capabilities — the second of two coding
   workers — is exercised on every step it can serve, and the one in front of it is its
   alternative (ADR-0078).
4. **describe-after** and **verify-restored** — read the configuration again and check that the
   integration is there and serves what it served (`exact`).
5. **verdict** — checks that the result carries exactly one of four verdicts (`exact`).
6. **record** — writes the result to the adapter's maturity and to the ledger as
   `removal.tested`, in one transaction.
7. **report** — one line a person reads.

**The four verdicts.** *Broke*: a step loses its only adapter and nobody takes it over — no
alternative adapter, and no fallback to a person. *Changed*: every process still reaches its
point — another adapter served the step, or the step falls back to a person, who does it at a
person's cost; quality and cost changed, nothing broke. *Untested*: no registered process uses
the integration, so nothing was exercised and nothing learned; it does not count towards
*verified*, and the maturity record says so (issue #36). *Exception*: the integration cannot
be removed by design; the database is the one (ADR-0002), and its removal test is the restore
drill. The verdict is a rule over what was observed (`components/catalog`,
`domain/service/removal.py`), never a judgement, which is why the `verdict` step is `exact`.
Every `exact` step of S-01 and S-05 declares its check: a recomputation from the inputs its
provenance record names, a row of the catalogue since DEC-0173 (ADR-0082).

**What a verdict was taken under.** Every result carries `configuration`: the adapter that
served the identifier, the capabilities, purposes or operations it declared, and its version
where it declares one. The same identifier can name another adapter next week — a worker that
serves other capabilities gives another verdict — so the report prints it, and the digest in
`removal.tested` covers it.

**Where it reaches the instance.** Every step is a call of a capability — `orchestrator.
integrations`, `orchestrator.removal`, `orchestrator.maturity` — served by the *loopback
connector*, through which Taktus reaches itself (`src/taktus/adapters/driven/connectors/
loopback/`, `docs/architecture/contracts.md` §4). Its operations stay inside Taktus and write
no egress entry. The removal test never lists the loopback as an integration: Taktus is not an
integration of Taktus.

### Its autonomy, with the reason

Level 3: every step is a read of the instance's own state or a rule over what was read, nothing
leaves the system, and the verdict is reproducible from the ledger; a person watches the weekly
report and samples the rehearsals. Toward level 4: a month of weekly runs whose verdicts a
person checked against the rehearsal runs and found right, started by the scheduler from the
bundle's trigger; then Taktus proposes the raise with that evidence (M3.9).

### Running it

```bash
tools/removal_test.sh --with-example
```

runs S-01 once for every integration this instance is configured with, against the reference
worker with the shipped example registered, and prints every run with its ledger. It is what
the weekly job runs (`.github/workflows/removal-test.yml`). One integration by hand:

```bash
uv run taktusctl run --process blueprints/self-operation/processes/S-01-removal-test.yaml --input integration=worker.endpoint
```

**From its trigger.** The bundle's trigger says `weekly` — Mondays 00:00 UTC — with `each`
over `orchestrator.integrations.list`. On an instance that runs `taktusd` with the `scheduler`
role and has S-01 registered, the elected scheduler starts one run per integration the instance
lists, once per week, whichever scheduler leads (ADR-0035). The runs act for the identity
that registered the bundle — it must be one the tenant knows (ADR-0040) — and each carries
`run.triggered` in the ledger. A week missed while no scheduler ran is caught up once, not
once per week missed. `tests/integration/test_time_triggers.py` runs it that way on a clock the
test moves. Register the bundle once, through the daemon's database:

```bash
uv run taktusctl submit --process blueprints/self-operation/processes/S-01-removal-test.yaml \
    --input integration=persistence.database
```

registers it and runs it once for the database. Until an installed instance runs S-01 on its
own, the weekly job of the repository's CI stays the schedule of record (issue #69).

### By hand — the takeover test of this process

A person runs the same test without Taktus (ADR-0013 B). It needs the instance's configuration
(`.env` or the environment), `taktusctl`, and write access to nothing outside the instance.

1. **Describe.** Note which capabilities the integration serves — for a worker, the
   capabilities it declares (`GET <worker>/v1/capabilities`); for a connector, its declaration
   resource; for the model, `TAKTUS_MODEL_PURPOSES`. List the registered process bundles whose
   steps require one of them (`requires:` on worker steps, the `operation:` of connector steps,
   the `purpose:` of llm steps).
2. **Remove.** Take the integration out of the configuration: unset `TAKTUS_WORKER` (or point
   it nowhere), remove the entry from `TAKTUS_CONNECTORS`, unset `TAKTUS_MODEL_ENDPOINT`.
3. **Run.** For every process from step 1 whose steps would not leave the system, run it once
   with the original configuration and once with the reduced one (`uv run taktusctl run
   --process <bundle> --input <declared examples>`). Note for each run its final state, the
   step it ended at, and the consumption line. A process that writes outward is not run by
   hand: running it would write twice. Its verdict rests on step 4, as it does in Taktus when
   no recorded response exists.
4. **Measure.** For every step the integration served: does another configured adapter serve
   it? If not, does the step's `fallback:` name `human`? If neither, the process *broke*. If the
   reduced run reached the same point as the original, or stopped exactly at a step a person
   takes over, the process *changed*. The integration's verdict is *broke* if any process broke,
   and *untested* if step 1 found no process that uses it.
5. **Restore.** Put the configuration back and run step 1 again: the integration serves what
   it served.
6. **Record.** Write the verdict, the date, what the integration served and its version from
   step 1, the processes and the run identifiers into the register of adapter maturity —
   today the `adapter_maturity` table, or the notes of the operating documentation — and keep
   the two runs' output as the evidence.

### The first run

Run on 2026-09-21 on a development machine, in memory, against the reference worker with the
shipped example `six-times-seven` registered — the only worker, the only process. The result:

```
removal_test: worker.endpoint
run run_ee31538cab2bf62ed6d3  process s01-removal-test@1  state finished
   1 describe             rule       sourced   succeeded  quota 1.0 artifacts: result
   2 admit                rule       exact     succeeded  artifacts: result
   3 exercise             rule       sourced   succeeded  quota 1.0 artifacts: result
   4 describe-after       rule       sourced   succeeded  quota 1.0 artifacts: result
   5 verify-restored      rule       exact     succeeded  artifacts: result
   6 verdict              rule       exact     succeeded  artifacts: result
   7 record               rule       sourced   succeeded  quota 1.0 artifacts: result
   8 report               rule       sourced   succeeded  artifacts: result
ledger  28 entries of this run, chain of 57: verifies
    52 23:00:22 removal.tested                      changed                 288741afc49d
provenance  8 records of this run, one per completed step: chain verifies

removal_test: persistence.database
    98 23:00:13 removal.tested                      exception               75a9ccc8ef50
```

Entries 17 to 39 of the chain are the two rehearsals of `six-times-seven@1` inside the
`exercise` step: with the worker, the example halts at `overreach` by design; without it, the
example escalates at `compute`, where no other worker offers `shell.script` and the step falls
back to a person. Verdict *changed*: the process continues with a person at that step. The
maturity of `worker.endpoint` records the passed removal half and names what is still missing
for *verified* — the conformance suite has not been recorded as passed, because nothing records
it yet. `persistence.database` is recorded as the known exception, with its reason.

What this first run does not show, stated plainly: a *broke* verdict on a real process, because
no registered process of that run had a connector step; and a *changed* verdict through an
alternative adapter, because one worker was configured. Both are what weekly runs in an
installation with more than one adapter per capability will show, and the roadmap's 1.0.0
section asks for the test green for every adapter, not one.

`tests/integration/test_removal_test.py` runs the same, every time CI runs, and holds the
verdicts to the reasons above. `tests/integration/test_dev_orchestration.py` runs S-01 with
P-01 to P-03 registered, for the repository connector, the coding worker and the model they
use: each ends *changed*, every step through a person, because every step those integrations
serve names a person as its fallback (issue #90, `blueprints/dev-orchestration/README.md`).

## S-03 Restore drill

ADR-0013 C asks that Taktus can be repaired without Taktus, and that the way to do it is
exercised. The drill exercises it (ADR-0174 §3, UC-10.5). It is the one process of this blueprint
that **Taktus does not run**: a drill that needs Taktus to run would show nothing about repairing
Taktus without it. It has no bundle. The chart's scheduler starts it, from the backup image, which
holds no code of Taktus (`deploy/backup/`, `backup.py drill`). On one machine the compose file's
service `backup` starts it after the backup of every seventh day (`backup.py schedule`,
ADR-0222); a drill that fails there is recorded as a failed backup run at the step `drill`, and
the instance tells the owner of it.

**What one run does.** It restores the newest backup into a database server of its own pod — the
dump, or with point-in-time recovery the newest base backup and the archived log up to the latest
moment the archive reaches — with archiving off and no network address, and never connects to the
instance's database. It recomputes every tenant's ledger chain by the ledger's published rule and
checks that each head the backup's manifest names is in it with its hash. It measures the
machine's part of the restore against `backup.drill.restoreMinutes`. It writes its report to the
store, `drills/taktus-<time>.drill.json`, and its Job fails on any finding.

**By hand** — the takeover test of this process. A person restores a backup by the steps of
`deploy/k8s/README.md` §11, into a database of their own, and compares every tenant's heads with
the manifest's. Or runs the same drill with `docker run <backup image> drill`, off the instance,
with the private key from their own store where the backups are encrypted.

## S-04 Load measurement

The roadmap's condition *Measured load behaviour* asks for a number: how many concurrent runs one
instance carries at which latency, on stated hardware, so that someone can answer the question
instead of guessing (ADR-0223).

**What one measurement does.** `taktusctl load measure --process processes/S-04-load-probe.yaml
--levels 1,10,25,50` registers the probe,
`S-04-load-probe.yaml`, in the tenant it is given, and for each level submits that many runs of it
at once. It waits until every run has ended and reads from each run's own record when it was
created and when it ended. Per level it reports how many runs ended in each state, the median,
95th percentile and longest latency, and the runs ended per second. Beside the figures it states
the machine: its system, architecture, processors and memory. `--out` writes it as JSON.

**Why the probe is rules.** A worker, a connector or a model has a latency of its own, which its
own measures report (ADR-0084). The probe asks of the instance what every run asks: a plan, a
run, a job claimed, three boundaries with their checkpoints, ledger entries and provenance
records. Its result is what the instance carries, not what a business's processes take.

**Why Taktus does not schedule it.** A measurement loads the instance it measures; on a schedule,
it would slow the business's own runs at a time nobody chose. A person starts it, on the
instance's machine, in a tenant of its own: `docker compose exec taktus taktusctl load measure
--process /app/blueprints/self-operation/processes/S-04-load-probe.yaml --identity <identity>
--tenant <tenant>`; the image carries the probe there. Its runs are in that tenant's ledger.

**By hand.** Submit the probe with `taktusctl submit` as many times as the level asks, and read
each run's `created_at` and `updated_at` from `GET /runs/{id}`.

## S-05 Guides

UC-13.6 asks for two guides beyond the repository — one for the people who administer Taktus,
one for the people who use it — in the organisation's own knowledge system, current every day.
They are generated from the repository and never written: a page says what the repository says
at one commit, and names the files and the commit (ADR-0065). This process makes that daily
(ADR-0066).

**What one run does:**

1. **read-manifest** — reads `docs/guides/guides.yaml` at the configured ref through
   `repository.files.read`; the answer names the commit the ref resolved to.
2. **sources** — lists the files the manifest's pages take parts from (`exact`).
3. **read-sources** — reads every one of them at that commit, in one call of
   `repository.files.read_many`, so that the pages say what the repository said at one moment
   even when the branch moves while the run reads.
4. **render** — renders every page of both guides by rule (`exact`): the same commit always
   gives the same page.
5. **read-held** — reads once what the knowledge system holds at the guides' place, through
   `knowledge.pages.list`.
6. **measure** — measures every page against that reading by rule (`exact`): absent, current,
   changed, edited, out of date, foreign or retired (ADR-0065 §5).
7. **publish** — writes the pages measured absent or changed, against the same reading, each
   write naming the text it replaces. A page a person edited is kept, and so is a page a person
   edits while the run writes. Every page written is an egress record in the ledger.
8. **report-edits** — raises a report of every page kept because a person's text stands, with
   its difference from the repository, to the person responsible for the documentation: whoever
   the tenant's owner-facing channel reaches with the role `documentation` (ADR-0045). One edit
   is reported once, however many daily runs find it. A tenant whose channel carries no such
   role cannot be told: the step fails and names the role, and the page stays as the person
   left it.
9. **report** — one line: how many pages were created, updated, kept and withheld.

Steps 2, 4, 6, 7 and 8 are calls of `orchestrator.guides`, served by the loopback connector:
rendering, measuring and publishing are the knowledge component's, raising a report the
reporting component's (`composition/guides.py`). The knowledge system is a wiki's connector
(issue #197, NTC-0193) or, where the organisation keeps none, the directory the instance serves
when `TAKTUS_KNOWLEDGE_DIRECTORY` names one. Steps 5 and 7 name the credential
`KNOWLEDGE_TOKEN`, which a wiki's connector acts with and the directory ignores; version 2 of the
bundle added it (`CREDENTIALS.md`).

**From its trigger.** The bundle's trigger says `daily`: on an instance that runs `taktusd`
with the `scheduler` role and has S-05 registered, the elected scheduler starts one run every
day at 00:00 UTC, with the trigger's inputs (ADR-0035). The runs act for the identity that
registered the bundle. Register it once:

```bash
uv run taktusctl submit --process blueprints/self-operation/processes/S-05-guides.yaml \
    --input manifest_path=docs/guides/guides.yaml --input ref=main \
    --input responsible=documentation --input within_days=7
```

and let the owner-facing channel carry the role `documentation` (`taktusctl owner-channel set`,
with `documentation` among the `roles` of the file it reads). `tests/integration/test_time_triggers.py` runs it from
its trigger on a clock the test moves; `tests/adapters/connectors/test_guides_process.py` runs it
end to end against a fake repository service and a fake knowledge system.

**Switching it off** — `uv run taktusctl deactivate --process s05-guides` — stops the trigger.
Nothing in the repository changes: the process never writes there, and the repository's
documentation under `docs/` is complete without it. The guides stay as they were last
published, until a person removes them.

### Its autonomy, with the reason

Level 3: every value is the repository's text, rendered and measured by rule; the one outward
write replaces only a page that holds exactly what Taktus last wrote there; a person's edit is
kept and reported, never overwritten. Toward level 4: a month of daily runs whose pages a person
sampled against the repository and found to say what it says, and whose reported edits reached
the person responsible; then Taktus proposes the raise with that evidence (M3.9).

### By hand — the takeover test of this process

A person does the same without Taktus (ADR-0013 B). It needs a checkout of the repository and
`taktusctl`; for a wiki, write access to it.

1. **Update the checkout** to the commit the guides are to say: `git fetch` and
   `git switch --detach origin/main`.
2. **Check** that every page renders: `uv run taktusctl guides check`. A page whose file or
   section is gone, or that would carry an address or a key, is named with the reason; fix the
   repository first.
3. **Publish** into a directory: `uv run taktusctl guides publish --to <directory>`. It reads every
   file at that one commit through `git`, never from the working tree, and writes only a page
   that holds exactly what was written there last.
4. **Read what was kept.** Exit code `1` means a page was edited by hand and kept; its
   difference is printed. Send it to the person responsible for the documentation, who decides
   whether the edit becomes a change to the repository or the page goes back to the
   repository's text.
5. **For a wiki**, until its connector exists (issue #197): copy each page that the command
   printed as `created` or `updated` from the directory into the wiki, at the same place.

## S-06 Maturation

ADR-0004 says that Taktus measures every step and proposes a cheaper method where the evidence
allows. ADR-0084 built the rules: what a step's measures are, when a step is a candidate, how
the evidence is made and when a proposal is raised. This process runs them weekly on the
instance, so that no person has to start them (ADR-0086, issue #229).

**What one run does:**

1. **measure** — reads every step's measures from the instance's own records: cost per case at
   the instance's price table (`TAKTUS_PRICE_TABLE`), duration, how many cases a person
   corrected, how far the results spread. No measure names a person.
2. **propose** — for every step on a language model whose cases reach the floor, trains a
   classifier on the ML bench twice and tries it on cases held out, in two runs of their own
   under `method-maturation@1`, each held to the budget the trigger names. Where the evidence
   holds, it raises a proposal as a decision request to the role `owner`. Where it does not,
   the outcome says why. Without a price table, nothing is trained: no cost can be compared.
3. **nothing-applied** — checks by rule that no outcome was applied and that the count of
   proposals is a whole number (`exact`, its check a recomputation,
   DEC-0173, ADR-0082).
4. **report** — one line: how many steps were measured, how many could not be priced, how many
   were looked at and how many proposals were raised.

Steps 1 and 2 are calls of `orchestrator.maturation`, served by the loopback connector over
`composition/maturation.py`. The training and the trial act for the identity that registered
the bundle, and a step at level 3 runs only on a worker that is at least *verified*
(ADR-0039): the ML bench must have passed its conformance suite and the removal test on the
instance before a candidate can be trained.

**From its trigger.** The bundle's trigger says `weekly` — Mondays 00:00 UTC — with the budget
each training and each trial may use. On an instance that runs `taktusd` with the `scheduler`
role and has S-06 registered, the elected scheduler starts one run per week, whichever
scheduler leads (ADR-0035). A different schedule or budget is a version of the bundle with a
different trigger. Register it once:

```bash
uv run taktusctl submit --process blueprints/self-operation/processes/S-06-maturation.yaml \
    --input 'budget={"compute": {"seconds": 1800, "resource_class": "cpu.small"}}'
```

`tests/integration/test_time_triggers.py` runs it from its trigger with two schedulers on a
clock the test moves; `tests/composition/test_maturation_wiring.py` has it raise a proposal
through the loopback connector against a scripted bench.

**Switching it off** — `uv run taktusctl deactivate --process s06-maturation` — stops the
trigger. Proposals already raised stay open until a person answers them.

### Its autonomy, with the reason

Level 3: every step reads the instance's own records or applies the rules of ADR-0084; the
training and the trial act on nothing outside the bench; a proposal is a decision request, and
nothing is ever applied. Toward level 4: a quarter of weekly runs whose proposals a person
checked against the training and trial runs in the ledger and found sound; then Taktus
proposes the raise with that evidence (M3.9).

### By hand — the takeover test of this process

A person does the same without the schedule (ADR-0013 B). It needs the instance's
configuration and `taktusctl`.

1. **Measure**: `uv run taktusctl maturation measures`. Exit code `1` means a cost could not be
   priced; the line says why.
2. **Correct** a result found wrong, as yourself:
   `uv run taktusctl maturation correct <run> <step> --value <right result> --identity <you>`.
   The correction is the label a training learns from.
3. **Ask for proposals**, with a budget:
   `uv run taktusctl maturation propose --compute-seconds 1800 --identity <you>`. Every step
   looked at is printed, with the request raised or why none was.
4. **Without Taktus**, the rules are ADR-0084's and are written as numbers: at least 500
   labelled cases, at least 20 in every class, at most 50 classes; a fifth of every class held
   out; at least 95 % agreement on the held-out cases, a lower cost per case, and the same model
   from two trainings. A person can collect the step's cases from its runs, train a classifier
   on the bench by hand (`workers/mlbench/README.md`), and hold the result to those numbers.

## S-07 Change in dialogue

UC-4.15 asks that a person changes a process in their own words. ADR-0091 makes the proposing a
process of Taktus's own, so that the one variable step is visible and the rest are rules
(issue #295).

**What one run does:**

1. **read** — reads the process's active version as the bundle it registers as.
2. **propose** — a language model, for the purpose `reasoning`, is given that bundle and the
   person's request, and answers with the complete changed bundle as one JSON object. An answer
   that is no JSON object does not leave the step.
3. **keep** — the instance validates the proposed bundle as registration would, computes its
   difference against the active version field by field, and keeps the proposal. A bundle that
   would not register is kept nowhere: the step fails with every finding, and the run goes to a
   person (`exact`, its check a recomputation, DEC-0173, ADR-0082).

Steps 1 and 3 are calls of `orchestrator.changes`, served by the loopback connector over
`composition/proposals.py`. The run acts for the person who asked. Nothing is registered: the
person reads the proposal, has it rehearsed and commissions it, or discards it (ADR-0091 §3, §4).

**Started by a person.** It has no trigger. `POST /processes/{id}/proposals` with the request in
words starts one run, and the answer names it; the web app and the owner's chat ask the same way.
The instance starts it only where its operator names it: `TAKTUS_CHANGE_PROCESS=s07-change-in-dialogue`
(ADR-0092). Register it once:

```bash
uv run taktusctl submit --process blueprints/self-operation/processes/S-07-change-in-dialogue.yaml \
    --input process=<process> --input 'request=<what should change>'
```

`tests/composition/test_change_in_dialogue.py` runs it end to end with a scripted model.

### Its autonomy, with the reason

Level 3: the one value a language model produces is a proposed bundle, and it leaves its step
only through registration's validation; a proposal is a record a person reads; nothing is
registered, and commissioning is the person's act at every level. Toward level 4: a quarter of
proposals whose differences their requesters found to be what they asked for, without a
rewrite by hand; then Taktus proposes the raise with that evidence (M3.9).

### By hand — the takeover test of this process

A person does the same without the model (ADR-0013 B). Copy the process's bundle — the file
under `blueprints/` or `GET /levels/processes/{id}` — change it, give it a new version name and
hand it over: `POST /processes/{id}/proposals` with the changed bundle keeps the proposal with
its difference, as S-07 would, and registers nothing. Without Taktus, the bundle is a YAML file:
registering the changed file with `taktusctl submit` is the same change, made directly.

## S-08 Process from a description

UC-4.1 asks that a person describes in their own words what should happen, and Taktus builds the
process. ADR-0251 makes the building a process of Taktus's own, as S-07 is for a change: the one
variable step is visible, and the rest are rules.

**What one run does:**

1. **propose** — a language model, for the purpose `reasoning`, is given the identifier the new
   process is to have and the person's description, and answers with the complete bundle as one
   JSON object. Every step carries its method, the reason, the methods rejected, a fallback and an
   exactness class; a step no admissible method fits is a person's.
2. **keep** — the instance validates the bundle as registration would and keeps the proposal,
   made against no version. A bundle that would not register — a method guessed against its
   exactness class among them — is kept nowhere: the step fails with every finding, and the run
   goes to a person.

**Started by a person.** It has no trigger. `POST /processes/{id}/proposals` with the words, for
an identifier the tenant has no process under, starts one run; so does `change process <id>:
<words>` in the owner's chat. The instance starts it only where its operator names it:
`TAKTUS_DESCRIBE_PROCESS=s08-process-from-a-description` (ADR-0092). The proposal is then
rehearsed — nothing leaves, and each outward step's result says under `would_send` what a real
run would have sent — and commissioned by the person, as any proposal (ADR-0091 §3, §4).

`tests/composition/test_process_from_a_description.py` runs it end to end with a scripted model.

### Its autonomy, with the reason

Level 3: the one value a language model produces is a proposed bundle, and it leaves its step
only through registration's validation; nothing is registered, and commissioning is the person's
act at every level. Toward level 4: a quarter of proposals commissioned without a rewrite by
hand; then Taktus proposes the raise with that evidence (M3.9).

### By hand — the takeover test of this process

A person does the same without the model (ADR-0013 B). Copy a bundle of `examples/`, write the
new process into it, and hand it over: `POST /processes/{id}/proposals` with the bundle keeps
the proposal, as S-08 would, and registers nothing. Without Taktus, the bundle is a YAML file:
`taktusctl submit` registers it directly.

## S-09 Conversation turn

UC-1.14 asks that a person builds in Taktus by talking to it, in the web app and the chat.
ADR-0325 makes every turn a run of a process of Taktus's own: the one variable step is visible,
and the rest are rules.

**What one run does:**

1. **context** — the instance reads the person's last message, up to twelve turns before it, the
   closed list of acts (`ACTS`, the same as the tools of a person's own agent) and what the person
   may see: the processes and their open plan drafts.
2. **think** — a language model, for the purpose `reasoning`, answers in words and names at most
   one act of the list with its arguments, as one JSON object.
3. **answer** — the instance keeps the answer as Taktus's turn. The act is checked against the
   list by rule and read back by rule; an act off the list, or on a process the person may not
   see, is not kept, and the answer says so. A text not in the agreed form is kept as "no
   answer could be formed". Nothing is done: the act waits for the person's yes.

**Started by a person.** It has no trigger. `POST /conversation` with the words starts one run,
and so does a message in a chat that no rule of the owner's conversation reads and no process
starts on. The instance starts it only where its operator names it:
`TAKTUS_CONVERSATION_PROCESS=s09-conversation-turn` (ADR-0092).

**Each turn is its person's alone** (`visibility: starter`, ADR-0339). The run, its steps, its
trace, its spend and its changes in the stream are read by the person who took the turn and by
nobody else, whatever role a reader holds; no count shows the turns. A turn that fails is not
delivered to any role as an escalation: the person reads in their conversation that no answer
was formed. The ledger, and its export, still show that a turn ran.

An instance that registered version 1 before holds every new turn its person's alone all the
same: the conversation process the operator names is its starter's, whatever its version
declares (ADR-0339 §6). Register version 2 as a step of the upgrade
(`docs/guides/administration/upgrading.md`, section 4), so that the bundle says what the
instance does.

`tests/composition/test_conversation.py` runs it end to end with a scripted model.

### Its autonomy, with the reason

Level 3: the values a language model produces are an answer in words and a proposed act, and
the act leaves its step only through the rule that checks it; nothing is done before the
person's yes, at every level. No raise is planned: the person's yes stays the act.

### By hand — the takeover test of this process

A person does the same without the model (ADR-0013 B). Read the person's message and the turns
before it on the page "Ask Taktus", answer it, and where one act of `docs/guides/use/talking.md`
serves it, say what it would do and ask for their yes; on the yes, do it in the web app.

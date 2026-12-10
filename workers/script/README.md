# `script` — the reference worker with no AI at all

A shell wrapper behind the worker contract v1. It runs shell commands as steps and reports what
the contract asks for: capabilities, an estimate, an event stream that resumes from any `seq`,
consumption after every step, a boundary with a checkpoint after every step, a stop that lands on
that boundary, refusal of tools outside the frame, rejection before starting when the limits do
not fit, a halt at the next boundary when the running total would cross them, artifacts, health. It declares its own version in its capabilities (`VERSION` in
`worker.py`), so that the provenance of every artifact it produces names the worker version
that made it (`contracts/shared/v1/Provenance.json`, ADR-0021).

It exists because of [ADR-0007](../../docs/adr/ADR-0007-worker-contract.md): a contract that a
shell script cannot satisfy is built around one specific coding agent. It is proof case 1 of the
contract ([README §8](../../contracts/worker/v1/README.md)), and the worker the conformance
suite is proven against ([CONFORMANCE.md](../../contracts/worker/v1/CONFORMANCE.md)).

One file, standard library only, nothing from `src/taktus`:

```
python3 workers/script/worker.py --port 9000
```

Two things talk to it from this repository, both through `uv run` because `taktusctl` lives in
the project environment: the conformance suite, `uv run taktusctl conformance run --contract
worker/v1 --endpoint http://localhost:9000`, and the control plane, `uv run taktusctl run
--process examples/processes/six-times-seven.yaml`, which hands this worker the `worker` steps
of a process bundle (`examples/README.md`).

## Two profiles

| `--profile` | Steps | Runtime | Consumption | Artifacts |
|---|---|---|---|---|
| `quick` (default) | `inspect`, `prepare`, `run`, `report` — one shell command each | about a second | `compute` seconds in `cpu.small` | `plan` after step 2, `result` after step 4 |
| `longrun` | `load`, `epoch-1` to `epoch-N`, `evaluate` | seconds, tunable | `compute` seconds in a resource class | a `model.checkpoint` after every epoch, `metrics` and a `model` file at the end |

**What `longrun` is, precisely.** It has the *shape* of the second proof case — a training job:
many steps, progress reported in epochs (`step.progress` with `current`, `total`, `unit`),
`compute` consumption with a resource class, a file artifact at the end, and a stop that lands on
an epoch boundary mid-run. It trains nothing. It holds no accelerator. The resource class it
reports is whatever `--resource-class` says (default `cpu.small`), and its epochs are `printf`
and a short sleep. It shows that the contract fits that shape; it is no evidence that training
works. The worker that trains is `mlbench` (`workers/mlbench/`).

Tunables: `--step-seconds` (quick, default 0.3), `--epochs` (longrun, default 4),
`--epoch-seconds` (longrun, default 0.5), `--estimate-factor` (default 1.0, see *Limits*),
`--max-concurrent` (default 4: the assignments it holds at once; a further one is answered
`503`, at capacity — W-15), `--resource-class`, `--state-dir` for checkpoints
(default a fresh directory under `~/.cache/taktus-script-worker/`). When an execution adapter
starts this worker it sets `TAKTUS_UNIT_PORT` and `TAKTUS_UNIT_STATE_DIR` — the launch
convention of the execution port (`docs/architecture/contracts.md` §2.4) — and the worker
takes them as the defaults of `--port` and `--state-dir`; the state directory is what
outlives a job, so that a resumed assignment finds its checkpoint in a new unit. Its own
image is `Dockerfile` in this directory (`docker build -f workers/script/Dockerfile .`),
listening on `0.0.0.0:9000` with its state under `/var/lib/taktus/unit`. The image
applies Debian's security updates when it is built, so that a fix the distribution has
published reaches the next build before the base image's tag is rebuilt with it (ADR-0173).

## What an assignment does

If `task.inputs.commands` is a list of strings, each becomes one step of kind `shell` with an
`output-N` log artifact. Otherwise the profile's steps run. Every step: `step.started`,
`tool.called` for `shell.script` with the command's sha256 as `arguments_digest`, the command,
any artifacts, `consumption.reported` with the measured seconds, a checkpoint on disk, and
`step.boundary` with its reference.

The frame is checked where the call happens, not before the assignment starts: a step whose tool
is outside `allowed_tools` emits `tool.called` with `refused: true`, does not run, reports its
consumption and boundary, and the assignment ends `failed` with the reason. This is what lets
the suite observe the refusal (W-07). Hosts work the same way: this worker reaches nothing by
itself, so the task declares what its commands need in `task.inputs.hosts`, and before the first
command runs the worker emits one `tool.called` with `host` per declared host — `refused: true`
for every host that is not in the frame's `allowed_hosts`, after which the step does not run and
the assignment ends `failed` (W-13). An absent or empty `allowed_hosts` allows no host at all.
The limits are checked before the start:
an estimate above `limits.compute.seconds`, a missing compute limit, a foreign resource class, too
few `max_steps` or a deadline before the estimated end all give `finished` / `rejected` (W-10).

A stop request is honoured after the running step's boundary; the assignment ends `stopped` with
that boundary's `checkpoint_ref`.

**The command after the work.** A task that names `after` gains one last step, `after`, of kind
`shell`: its `command` runs without a shell and with no credential in its environment, and its
standard output becomes the artifact `after.artifact`, of kind `output`, byte for byte. A command
that exits with anything but 0 publishes nothing and the assignment ends `failed` (W-18).

**The command before the work.** A task that names `before` gains one first step, `before`, of
kind `shell`, run the same way. What it writes to its standard output and error output becomes
the artifact `before.artifact`, also when it fails. A command that exits with anything but 0
ends the assignment `failed`, and no step of the work starts (W-18, ADR-0100).

**Limits.** The compute limit is this worker's hard ceiling while it runs, too (W-14). It keeps
the running total of the compute seconds it has reported. After every boundary it adds the next
step's expected seconds; if the sum would exceed `limits.compute.seconds`, the next step does
not start, and the assignment ends `stopped` with the boundary's `checkpoint_ref`, `limit:
"compute"` and the numbers in `reason`. A step that ran longer than expected is not cut short;
the halt comes at the boundary after it.

A step's expected seconds are its planned seconds times `--estimate-factor`, and so is the
estimate. The capabilities declare the same as a `per_item` estimator over the task's
`commands`, a step's seconds rounded up to the millisecond and the profile's plan where the task
names no command, so that a unit started per job is not started to be asked (ADR-0115). Below 1 the worker underestimates, as a real worker may: the suite's `tight` run can
then make it cross a limit its estimate fits, which is how W-14 is observed. At 1 it estimates
what it plans, and its measured seconds exceed the plan by the time a command takes to start.
Above 1 it overestimates, and no limit its estimate fits is ever crossed. An assignment whose `context.checkpoint_ref` names a checkpoint
this worker wrote continues after it and does not produce the artifacts recorded there again.

Credentials arrive as names. The worker logs whether each is present in its environment and
nothing else. No value is ever written to an event, an artifact or the log.

## Steering, handover and the outbound binding

It offers the contract's three optional extensions (ADR-0139), and declares `steering` and
`handover` in its capabilities.

**Steering.** A message to a running assignment (`POST /v1/assignments/{id}/messages`) waits for
the next boundary and is received there, as `message.received`, once per `message_id`. The
commands of the steps after it find every message received so far in `TAKTUS_STEERING`, a JSON
list of texts. A message changes neither the frame nor the limits (W-19). A message that begins
`use <capability>` makes the next step call that tool as well; the call is held against the
frame like every other, and refused outside it (ADR-0156 §10).

**Handover.** `POST /v1/assignments/{id}/handover` stops the assignment at the next boundary,
as a stop does. After that boundary the worker produces the artifact `handover`, of kind
`handover.state`: the steps done, what remains, every artifact so far, and in `resume` the plan
and the step to continue at. An assignment whose `context.handover` carries the document
continues there, on any instance of this worker, with no checkpoint in its state directory
(W-20).

**Outbound only.** `--connect BASE` makes the worker connect to a host of the binding instead of
listening (README §8). It opens no port: it asks `BASE/next` for the next request, answers it
with the same handler that answers at an endpoint, and posts the answer to
`BASE/answers/{request_id}`, the event stream in chunks while it lasts. The conformance suite
serves `BASE` itself with `--listen` (W-21). The control plane serves it at
`<prefix>/workers/<name>/relay` and admits the worker only with its connect key: where the
variable `TAKTUS_CONNECT_KEY_FILE` names a file, the worker sends its content as
`Authorization: Bearer` with every request to the host, and writes it nowhere (ADR-0156).

## Fault injection

`--fault NAME` makes the worker violate exactly one conformance check, so that the suite can be
shown to fail where it should. `--list-faults` prints the table; the meta-test under
`tests/conformance/test_worker_v1_faults.py` runs every fault and asserts that the suite fails on
that check and only on that check.

| Fault | Breaks | What the worker does instead |
|---|---|---|
| `W-01` | W-01 | declares no consumption kind |
| `W-02` | W-02 | answers `501` to `POST /v1/estimate` |
| `W-02-estimator` | W-02 | declares an estimator that yields a tenth of each step's seconds |
| `W-03-gap` | W-03 | skips `seq` 2 |
| `W-03-resume` | W-03 | ignores `Last-Event-ID` and `?after=`; always replays from 1 |
| `W-04` | W-04 | reports every step's consumption at the end, just before `assignment.finished` |
| `W-05` | W-05 | never emits `step.boundary`, although it still writes checkpoints |
| `W-06` | W-06 | on a stop, skips the boundary of the running step and reports the previous checkpoint |
| `W-07` | W-07 | runs a tool outside the frame and reports it without `refused: true` |
| `W-08-event` | W-08 | writes the first credential's value into a `step.progress` message |
| `W-08-artifact` | W-08 | writes the first credential's value into an artifact |
| `W-08-log` | W-08 | writes the first credential's value to its log |
| `W-09` | W-09 | sends the command in clear as `arguments_digest` |
| `W-10` | W-10 | accepts an estimate above the limits and fails after the first step |
| `W-11` | W-11 | produces the artifacts from before a checkpoint again after resuming |
| `W-13` | W-13 | reaches a host outside `allowed_hosts` and reports it without `refused: true` |
| `W-14` | W-14 | ignores the limits once running: keeps starting steps after the running total reached them |
| `W-15` | W-15 | accepts an assignment beyond `max_concurrent_assignments` instead of answering `503` |
| `W-16` | W-16 | answers the state of an id it never received with `200`, accepted, instead of `404` |
| `W-17` | W-17 | accepts an assignment whose id it holds as a second one instead of answering `409` |
| `W-18` | W-18 | ignores the task's commands before and after the work: they never run and nothing is published |
| `W-19` | W-19 | receives a message at once, inside the running step, instead of at its boundary |
| `W-19-undeclared` | W-19 | declares no steering, and accepts a message all the same |
| `W-20` | W-20 | on a handover, stops at the boundary without the `handover.state` artifact |
| `W-20-undeclared` | W-20 | declares no handover, and carries one out all the same |
| `W-21` | W-21 | connected outbound, posts every answer to a relayed request twice |

The `W-21` fault shows only over the binding, so its meta-test runs there
(`tests/conformance/test_worker_v1_outbound.py`).

W-12, the removal test, has no fault: it is not something a worker does at runtime.

The three `W-08` faults are the only code paths in this repository that write a credential value
anywhere. They exist to be caught, and the meta-test proves that they are.

## Endpoints

Every endpoint of `contracts/worker/v1/openapi.yaml`, on `127.0.0.1` by default (`--host` to
change). Errors are RFC 9457 problem details. At most four assignments run at once; `GET
/v1/health` answers `not_ready` beyond that.

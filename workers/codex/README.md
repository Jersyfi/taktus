# `codex` — the second coding worker

A second vendor's coding agent behind the worker contract v1. This directory is the only place
in the repository that names the agent. Everywhere else it is a worker that offers the
capabilities `code.read`, `code.edit`, `code.test` and `shell.sandboxed`, and a process names
those, never the product (ADR-0003).

It exists so that a coding step has an alternative adapter (#154). The first coding worker,
[`claudecode/`](../claudecode/README.md), offers the same four capabilities, and a step that
requires them is served by either. With both in one worker pool, the removal test withholds
either one and the verdict is *changed*: the other serves the step
(`tests/integration/test_two_coding_workers.py`). It passes the same conformance suite as the
first, in both authentication modes, faults included
(`tests/conformance/test_worker_v1_second_coding.py`).

```
python3 workers/codex/worker.py --port 9011 --auth api-key
```

`--auth` is required: `api-key` or `session`. Neither is assumed. The worker imports nothing
from `src/taktus` and nothing from the first coding worker: removing one must not touch the
other.

## How it drives the agent

The agent runs in its documented non-interactive mode, `exec --json`, one process per
assignment, in the workspace. A resumed assignment runs `exec … resume <thread>` with the thread
its checkpoint names. The agent's stream is JSON lines: `thread.started` names the thread,
`item.started` and `item.completed` carry what the agent does, and `turn.completed` carries the
turn's usage.

### Boundaries

**Every item that acts is one step**: a command the agent runs (`command_execution`), a change
it makes to files (`file_change`), and a call of any other tool. When the item completes, the
worker commits the workspace, writes a checkpoint — the agent's thread, the commit, the step
count and the artifacts so far — and emits `step.boundary`. A stop lands there: the worker ends
the agent, and the assignment finishes `stopped` with that checkpoint (W-06). An agent that exits on its own just as it is ended is not a fault: a group already gone, or one whose leader has exited and is not yet reaped — which macOS answers with EPERM — is nothing to signal, and the assignment still finishes `stopped` (#640). Items that do not
act — the agent's reasoning, its plan, its messages — are no steps.

Before the agent starts, the hosts the task says it needs (`task.inputs.hosts`) are held against
the frame as a step of their own (W-13). The agent reaches a host from a command it runs, so
the step's tool is `shell.sandboxed`. At the end, the agent's last message is the `report`
step, whose artifacts are the `summary` and the `changeset`, as the first coding worker's are —
the changeset naming as its `source` the commit the workspace was cloned from (#496).

### Consumption

**Tokens come per step, from the agent's session file.** The agent's stream carries tokens only
for the whole turn. Its session file, under `CODEX_HOME/sessions/`, carries the running total
after every model response, written before the agent acts on that response. When a step starts,
the worker reads that total and reports the difference to the total it read before: the tokens
of the response that started the step. The closing message's tokens go to the `report` step,
and so does anything the session file did not show: the `report` step settles the difference
to the agent's own total for the turn. The sum over the steps is therefore never less than what
the agent says it used. The split between steps rests on timing: the worker reads the total when
an item appears, and the agent's next response takes a model's round trip. A response written
before the worker read the item would be counted with that item's step, and the total would
still be right.

Every report carries `tokens_in` and `tokens_out`, and `tokens_by_model` by price kind —
uncached input, cache read, cache write, output — for the model the session file names (or
`--model`). **The agent reports no money.** In `api-key` mode the worker declares consumption in
currency and estimates it (`--estimate-currency`), and the money follows from the tokens and a
price table (`docs/architecture/accounting.md` §5a). A currency limit is held against the
estimate before the start; a budget that must hold while the agent runs is given in tokens.

**The limits are the ceiling while the agent runs.** At every boundary the running total is
held against `limits.tokens` and, in `session` mode, `limits.quota` in steps. Once one is
reached, the agent is ended there, and the assignment ends `stopped` with the checkpoint and
`limit` naming the kind (W-14).

**Subscription quota is a proxy.** In `session` mode the worker declares consumption kind
`quota` with a five-hour window and the unit `steps`, and reports one unit per step. When the
agent reports its usage limit as reached, the assignment ends `stopped` at the last boundary:
an exhausted window blocks, it does not cost more.

The session file is not a documented interface. If a version of the agent stops writing the
running total there, every step reports zero and the `report` step settles the whole turn: the
total stays right, and a token limit can then no longer halt the agent while it runs. Only a
run against the real agent can show that the tokens per step add up to its own total; this
project runs none (*Not yet*).

### Authentication

| `--auth` | The credential the assignment references | What the agent receives it as |
|---|---|---|
| `api-key` | `CODING_AGENT_API_KEY` (or `--credential NAME`) | its API key variable, `CODEX_API_KEY` |
| `session` | `CODING_AGENT_SESSION` (or `--credential NAME`) | its login file, `auth.json` in its home, the one its `login` command writes |

The names are the first coding worker's, so that a process runs unchanged on either; each
worker receives the value for its own agent. The value reaches the worker's environment under
that name and reaches the agent as the table says, and nothing else of the worker's environment
does. The worker never logs a value (W-08). In `session` mode the login file is written into the
agent's home, readable by the worker's user alone, while an assignment runs, and removed when the
last one ends. The agent may renew the tokens in that file while it runs; the worker does not
keep the renewed file. When the login no longer works — the agent answers with an authentication
error — the assignment halts at the last boundary with the cause, and resumes from that
checkpoint once a working login is supplied.

The agent's home is under the worker's state (`<state>/agent`, `CODEX_HOME`), so that its threads
outlive a job and nothing of the machine's own login is used.

The agent calls its provider's API to work at all, and that host is in no step's frame. On an
execution kind that enforces a unit's reach (`container`, `cluster`), the operator names it for
this worker: `TAKTUS_EXECUTION_SERVICE_HOSTS`, or `TAKTUS_WORKER_<NAME>_EXECUTION_SERVICE_HOSTS`
for a named worker, `serviceHosts` in the chart. The unit reaches it for an assignment and for
the conformance suite, never for the probe that answers the capabilities; the frame the worker holds tool calls against stays the
step's (ADR-0089).

Launched, the worker reads its authentication mode from `CODING_AGENT_AUTH`, since an execution
adapter starts the image's own command and passes no `--auth`. The operator names it in the
unit's environment: `TAKTUS_WORKER_<NAME>_EXECUTION_UNIT_ENV=CODING_AGENT_AUTH=api-key`, in the
chart `unitEnv: {CODING_AGENT_AUTH: api-key}` on the worker's entry. It is visible configuration
and never a secret (ADR-0090).

### The repository's rules

The agent reads the repository's `AGENTS.md` by itself. The worker turns that reading off
(`--config project_doc_max_bytes=0`) and reads the file itself, at the root of the workspace.
It puts it into the agent's prompt, after its own lines and before the task, between two lines
that name the file, as the first coding worker does (ADR-0113 §3). The rules so arrive once, in
the same place for either coding worker, and a test can show that they do. The prompt says that
the worker's lines win where the two conflict.

- A resumed assignment's prompt carries no rules: its thread holds them from the first.
- At most 32,000 characters of the file are carried; a longer one is cut with a line that says
  the rest is in the file.
- A link that leads out of the workspace is not followed, so that no file of the worker — a
  credential's — reaches the agent.
- Without the file, or with an empty one, the prompt is what it was before.

### The frame

**The agent asks no permission per call** in its non-interactive mode. The worker holds the frame
in two ways:

1. **The sandbox.** The frame chooses the agent's sandbox: `workspace-write` when it allows
   anything that changes the workspace (`code.edit`, `code.test`, `shell.sandboxed`),
   `read-only` otherwise. Network access is granted only when the frame allows a host; the unit's
   egress allowlist is the wall around which hosts. `--sandbox none` runs the agent without a
   sandbox of its own, for a unit where that sandbox cannot work; the unit is then the only
   isolation.
2. **The record.** Every item is held against the frame when it appears. An item outside it is
   emitted as `tool.called` with `refused: true`, the agent is ended, the workspace is reset to
   the last boundary, and the assignment fails (W-07). A command may already have begun when the
   worker sees it; the reset is what keeps anything it did from surviving.

| Capability | The agent's items |
|---|---|
| `code.read` | a command that only reads: `cat`, `head`, `tail`, `ls`, `rg`, `grep`, `wc`, `nl`, `pwd`, `stat`, `tree`, `sed -n`, without redirection into a file |
| `code.edit` | a change to files (`file_change`) |
| `code.test` | a command that runs tests (`pytest`, `npm test`, `make test`, …), when the frame allows `code.test` |
| `shell.sandboxed` | any other command |

A call of another tool — a tool server's, a web search — is outside every frame this worker
can be given, and is refused.

## What an assignment does

As the first coding worker's: the workspace is cloned (through the unit's proxy, #306) or started empty under
`<state>/workspaces/<id>`, a clean one unless the assignment resumes from a checkpoint (#280);
a baseline is committed and tagged, the repository's `AGENTS.md` and the task become the agent's
prompt (*The repository's rules*), every completed item
that changed the workspace is committed and announced as an artifact `change-N` of kind
`patch`, and at the end the `summary` and the `changeset` are
published. A task that names `after` gains one last step: the worker — not the agent — runs its
command in the workspace without a shell and without a credential, and publishes its standard
output as the artifact the task names (W-18). A task that names `before` gains one first step:
the worker runs that command in the prepared workspace before the agent starts, the same way,
and publishes what it wrote to both outputs as the artifact the task names, also when it
fails. A command that fails ends the assignment before the agent starts; what it left in the
workspace is committed into the baseline and is not part of the change. It and the agent find
their caches under `<state>/cache` (`XDG_CACHE_HOME`, ADR-0100).

**Before its unit's wall clock it stops on its own.** Where the execution adapter names the
unit's wall clock in `TAKTUS_UNIT_WALL_SECONDS`, the worker checks it at each boundary, where it
checks its limits. Within the clock's last tenth — at least two minutes, at most half of it — it
starts nothing more and ends `stopped` with the checkpoint and no `limit`. The run continues the
step from there in a new unit, so the work is not lost when the unit is killed (ADR-0102, #493).

## What it cannot do

- **Stop inside an item.** A boundary lies after an item completes.
- **Refuse a command before it starts.** See *The frame*: it is refused when it appears, and its
  effect is reset.
- **Report money.** See *Consumption*.
- **Fetch from the web as a tool of its own.** It does not offer `web.fetch`.

## Fault injection

`--fault NAME` makes the worker violate exactly one conformance check; `--list-faults` prints
the table (the same checks as the first coding worker's, W-12 excepted). The meta-test in
`tests/conformance/test_worker_v1_second_coding.py` runs every fault and asserts that the suite
fails on that check and only on that check.

## The fake agent

Its final summary is written in the shape this repository asks of a pull request description, as
P-03 asks its agent for it (#471). The gate runs this worker against `fake_agent.py`: a stand-in that takes the same options, reads
the same authentication, writes the same stream and the same session file, and really performs
its fixed plan of items in the workspace. It proves the worker's mechanics without an account
and deterministically; it does not think. `FAKE_AGENT_EXPIRE_AFTER=N` fails the turn with an
authentication error after N items, `FAKE_AGENT_WINDOW_AFTER=N` reports the usage limit as
reached; `--agent-env` passes those through. Its usage overruns the worker's default estimate,
so that the suite's `tight` run can show the halt at a limit; `FAKE_AGENT_USAGE_FACTOR` scales
every count; `FAKE_AGENT_BRIEF_PATH` names a file it writes its prompt and its arguments to, so
that a test reads the brief the worker sent (`tests/conformance/test_coding_workers_brief.py`).
Its final message proposes the type of a pull request's title,
`<!-- commit-type: feat -->` on its first line, as P-03 asks (ADR-0101). The real agent is run with `--agent codex` (the default), and a live run needs a
credential the operator supplies.

## The image

`Dockerfile` in this directory builds the worker's own image, `taktus-worker-codex`: Python for
the worker, git, `make`, `uv`, and the agent. A release pushes it with every other image
(`.github/workflows/images.yml`). The image
applies Debian's security updates when it is built, so that a fix the distribution has
published reaches the next build before the base image's tag is rebuilt with it (ADR-0173).

    docker build -f workers/codex/Dockerfile -t taktus-worker-codex .

## The agent's version

The agent is pinned to one exact version, written in one file: `agent-version` in this
directory. Today it is 0.163.0. The image installs that version from the package registry and
no other; a build whose file names `latest`, a tag or a range fails. A release therefore
carries the version the file names at the release's tag, and two builds of one tag carry the
same agent. The package's command is a launcher that starts the native binary of its platform,
and runs on the registry image's runtime, copied into the image as its one binary; the build
runs `codex --version` once, so that an image whose agent does not start is never tagged.
`tests/governance/test_image_workflow.py` holds the image and the release workflow to the file,
and fails on anything but one exact version or on anything of the first coding worker in it.

A new version is taken deliberately, never by a build: a pull request changes `agent-version`
and nothing else of the agent, and names the old and the new version.

## Not yet

The live test against the real agent is not this project's: the project uses no account at
the agent's vendor (DEC-0225). The stream's mechanics are proven against the stand-in only. A
tenant that runs this worker runs the image against its own account first, with the cap it
chooses, and the shape of the stream the real agent writes at the pinned version is checked
there. An instance configures both coding workers in `TAKTUS_WORKERS`, each with its own
credential (#209, ADR-0078).

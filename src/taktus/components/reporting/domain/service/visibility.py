"""Whether a reader may see a run: one predicate, for the stream and every representation.

Who may see what is the reporting component's (ADR-0029, UC-6.4). Every read of a
representation and the stream of changes ask this function, so that no path is wider than
another (ADR-0055 §5). The stream asks it for each change when the change is sent, with the
reader's roles as they are then. The read API asks it for every run it would show (#186).
Every caller calls it as `visibility.may_see`, through this module, and never imports the
function by name: a path that held its own reference would no longer be the one predicate, and
`tests/adapters/rest/test_reads.py` replaces it here to show that every path follows.

The predicate holds the tenant's boundary, and inside it the organisation's structure: a
reader does not see a process, nor its runs, that the structure places where the reader's
context does not see (ADR-0275 §4). The structure is read once, where the reader is formed,
into `Reader.unseen`; the predicate stays a pure comparison. Roles are received so that the
views of UC-6.4 can narrow it without a second path.

A conversation is one person's (ADR-0325 §7, UC-1.14). Every turn is a run that carries the
person's message, and no reader sees it, its content, a count of it or a trace inside it —
whatever the reader's roles, the owner's and an administrator's included. The person reads their
own turns in the conversation itself, never as runs. Two rules hold it, both here, in the
predicate every path asks, and not in each reader, so that a reader formed anywhere is under
them:

- **The run's own mark.** The conversation marks the run private when it starts it
  (`RunRef.private`). The mark is stored with the run and holds whatever the conversation
  process is called later.
- **The private process.** The composition names the conversation process once, when it wires
  the instance (`keep_private`). That process is not offered, not counted and not drawn, and
  its runs stored before the mark existed are hidden by it.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable

from taktus.components.reporting.domain.model.live import CountedRuns, ProcessRef, Reader, RunRef
from taktus.components.reporting.domain.model.trace import OWNER

_PRIVATE: set[str] = set()
"""The private processes of this instance: those whose runs are their person's alone. Changed
only through `keep_private`."""


def keep_private(processes: Iterable[str]) -> None:
    """Name the private processes of this instance, replacing those named before. The
    composition calls it once, with the conversation process where the operator names one
    (ADR-0325 §7); a test calls it to set the rule up and to clear it."""
    _PRIVATE.clear()
    _PRIVATE.update(p for p in processes if p)


def private(process: str) -> bool:
    """Whether a process is private: its runs are seen by no reader as runs (ADR-0325 §7)."""
    return process in _PRIVATE


def _hidden(reader: Reader, process: str) -> bool:
    return process in _PRIVATE or process in reader.unseen


def may_see(reader: Reader, run: RunRef) -> bool:
    return run.tenant == reader.tenant and not run.private and not _hidden(reader, run.process)


def may_count(reader: Reader, runs: CountedRuns) -> bool:
    """Whether a reader may see the runs of one process version counted together, without each
    run being read (ADR-0094). It never says yes where `may_see` would say no for a run among
    them: until UC-6.4 both hold the tenant boundary. A view of UC-6.4 that tells the runs of one
    version apart changes this predicate with it, or a count would show what `may_see` hides."""
    return runs.tenant == reader.tenant and not _hidden(
        reader, runs.process_version.rsplit("@", 1)[0]
    )


def may_see_process(reader: Reader, process: ProcessRef) -> bool:
    """Whether a reader may see a process: its graph, its autonomy statement, its versions.
    The runs of a process are asked of `may_see` one by one; a process a reader may see can
    still have runs the reader may not. A private process is seen by nobody: neither offered to
    start by hand nor counted in any figure."""
    return process.tenant == reader.tenant and not _hidden(reader, process.id)


def may_converse(reader: Reader, process: ProcessRef) -> bool:
    """Whether a person may have a turn of a private process started as themselves: the process
    is private, and the organisation's structure does not keep it from the person's sight. Only
    the conversation asks it, for the run of a turn it starts itself (ADR-0325 §7); every read
    of that run still asks `may_see`, which says no."""
    return (
        process.tenant == reader.tenant
        and process.id in _PRIVATE
        and process.id not in reader.unseen
    )


def may_see_trace(reader: Reader, run: RunRef, shared_with: Collection[str]) -> bool:
    """Whether a reader may see the trace inside a step of a run (ADR-0135 §4). Only where
    `may_see` lets them see the run: a share never widens what a role sees of runs. Then the
    reader holds the owner's role, or a role the trace is shared with. A trace is shared with a
    role and never with a person, so no identity opens it by its name. The trace of a private
    process's run is read by nobody, so sharing it is refused too (ADR-0325 §7)."""
    if not may_see(reader, run):
        return False
    return OWNER in reader.roles or any(role in shared_with for role in reader.roles)

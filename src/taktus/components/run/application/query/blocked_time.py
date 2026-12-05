"""Blocked-time accounts, read (ADR-0015, ADR-0043): every block that ended, its sums, and a
person's own waits.

Everything here is read from the tenant's ledger and the records its `step.waited` entries name
by digest, and from nothing else. Each read costs what it returns (ADR-0105): it reads the
entries of the kinds it needs, and the activity of runs is a projection of the ledger. A
rehearsal's blocks are left out: a rehearsal acts on nothing outside, and its waits are not the
work's (ADR-0030).

Three reads of what ended, and one of what has not:

- `blocks` — every block, with its account, its cause, the run, the step and the process
  version it held up, and how long it lasted. A block on a person names no one;
- `sums` — blocked time per account, per process and per period, with the share of the work it
  held up. No person is a key, and the order is by key, never by a figure. A sum of waits on a
  person that fewer than two persons answered is withheld: it would be one person's number;
- `own` — the waits on a person that `reader` ended by answering. The reader is the identity
  the caller authenticated; a figure of waiting on a person is joined to a name only for the
  person it names (ADR-0015, protective rule; principle 14);
- `grouped` — the waits on a person per role or per department, and per period: the
  department is the answerer's, from the port `Departments`. A group that fewer than two
  persons answered is withheld, as a sum is (ADR-0283 §4);
- `waiting` — every block that has not ended yet, from the step runs that carry it: what a
  reader needs who must know of a block before it ends, such as the product finding
  (ADR-0046). It is in no sum.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence

from taktus.components.run.domain.model.run import Run, public
from taktus.components.run.domain.service.blocked import (
    PERSON_ACCOUNT,
    RECORD_KIND,
    Block,
    BlockedSum,
    GroupedWait,
    Grouping,
    Period,
    Waiting,
    grouped,
    parse,
    sums,
    waiting,
)
from taktus.components.run.domain.service.projections import ACTIVITY
from taktus.components.run.ports.departments import Departments
from taktus.ports.ledger import Ledger
from taktus.ports.objectstore import ObjectStore
from taktus.ports.persistence import Repository, Tenant, UnitOfWork
from taktus.shared.v1 import LedgerEntry

FETCHED_AT_ONCE = 32
"""How many records' contents are fetched from the object store together."""
KEPT_BLOCKS = 50_000
"""How many blocks read are kept before they are all forgotten and read again."""
ANSWERS = frozenset({"step.confirmed", "step.performed", "step.declined", "step.decided"})
"""The entries that end a wait on a person, each naming who answered as its actor."""


class BlockedTime:
    def __init__(
        self,
        ledger: Ledger,
        objects: ObjectStore,
        work: UnitOfWork,
        runs: Repository[Run] | None = None,
        departments: Departments | None = None,
    ) -> None:
        self._ledger = ledger
        self._objects = objects
        self._work = work
        self._runs = runs
        self._departments = departments
        self._read: dict[str, Block] = {}
        """The blocks read, by the digest of their record's content."""

    async def waiting(self, tenant: Tenant) -> tuple[Waiting, ...]:
        """Every block that has not ended, in the order of the runs and their steps. A
        rehearsal's blocks are left out, as they are from the records."""
        if self._runs is None:
            raise RuntimeError("the open blocks are read from the runs; none were wired")
        async with self._work.transaction(tenant):
            runs = public(await self._runs.list(tenant))  # no turn counts (ADR-0325 §7)
        return tuple(
            waiting(
                step_run.block,
                run_id=run.id,
                step_id=step_run.step_id,
                process_version=run.process_version,
            )
            for run in sorted(runs, key=lambda r: r.id)
            if not run.rehearsal
            for step_run in run.step_runs
            if step_run.block is not None
        )

    async def blocks(self, tenant: Tenant) -> tuple[Block, ...]:
        """Every block that ended in the tenant, oldest first."""
        records = await self._entries(tenant, {RECORD_KIND})
        return tuple(block for _, block in await self._recorded(records))

    async def sums(self, tenant: Tenant, period: Period = "day") -> tuple[BlockedSum, ...]:
        """Blocked time per account, per process and per period."""
        async with self._work.transaction(tenant):
            entries = await self._ledger.of_kinds(tenant, {RECORD_KIND, *ANSWERS})
            activity = await self._ledger.project(tenant, ACTIVITY)
        answered = _answerers(entries)
        recorded = [(block, answered.get(e.seq)) for e, block in await self._recorded(entries)]
        return sums(recorded, activity.active(period), period)

    async def grouped(
        self, tenant: Tenant, grouping: Grouping, period: Period = "month"
    ) -> tuple[GroupedWait, ...]:
        """The waits on a person per role or per department, and per period. Who answered is
        counted and placed in a department here, and kept nowhere."""
        if grouping == "department" and self._departments is None:
            raise RuntimeError("the departments are read from the identities; none were wired")
        entries = await self._entries(tenant, {RECORD_KIND, *ANSWERS})
        answered_by = _answerers(entries)
        placed: dict[str, str | None] = {}
        found: list[tuple[Block, str | None, str | None]] = []
        for entry, block in await self._recorded(entries):
            if block.account != PERSON_ACCOUNT:
                continue
            person = answered_by.get(entry.seq)
            department = None
            if grouping == "department" and person is not None and self._departments is not None:
                if person not in placed:
                    placed[person] = await self._departments.department(tenant, person)
                department = placed[person]
            found.append((block, person, department))
        return grouped(found, grouping, period)

    async def own(self, tenant: Tenant, reader: str) -> tuple[Block, ...]:
        """The waits on a person that `reader` ended: each block of `wait.human` whose step the
        reader answered, in the entry right after the block's record."""
        entries = await self._entries(tenant, {RECORD_KIND, *ANSWERS})
        answered_by = _answerers(entries)
        return tuple(
            block
            for entry, block in await self._recorded(entries)
            if block.account == "wait.human" and answered_by.get(entry.seq) == reader
        )

    async def _entries(self, tenant: Tenant, kinds: set[str]) -> Sequence[LedgerEntry]:
        async with self._work.transaction(tenant):
            return await self._ledger.of_kinds(tenant, kinds)

    async def _recorded(self, entries: Sequence[LedgerEntry]) -> list[tuple[LedgerEntry, Block]]:
        """The blocks the entries name, each with its entry. A record whose content is gone
        cannot be read; it is left out, and the ledger still shows the entry. The contents are
        fetched together, `FETCHED_AT_ONCE` at a time, and a block once read is kept: a digest
        names one content forever (ADR-0320)."""
        named = [
            entry
            for entry in entries
            if entry.kind == RECORD_KIND and not entry.rehearsal and entry.content_digest
        ]
        wanted = list(
            dict.fromkeys(
                e.content_digest
                for e in named
                if e.content_digest is not None and e.content_digest not in self._read
            )
        )
        for start in range(0, len(wanted), FETCHED_AT_ONCE):
            batch = wanted[start : start + FETCHED_AT_ONCE]
            for digest, content in zip(
                batch, await asyncio.gather(*(self._objects.get(d) for d in batch)), strict=True
            ):
                if content is not None:
                    self._keep(digest, parse(json.loads(content)))
        return [
            (entry, self._read[entry.content_digest])
            for entry in named
            if entry.content_digest is not None and entry.content_digest in self._read
        ]

    def _keep(self, digest: str, block: Block) -> None:
        if len(self._read) >= KEPT_BLOCKS:
            self._read.clear()
        self._read[digest] = block


def _answerers(entries: Sequence[LedgerEntry]) -> dict[int, str | None]:
    """Who ended each wait on a person, by the sequence number of the block's record: the actor
    of the answer right after it. A record no answer follows is not in the result."""
    answered_by: dict[int, str | None] = {}
    pending: dict[tuple[str, str], int] = {}
    for entry in entries:
        run_id, step_id = entry.refs.run_id, entry.refs.step_id
        if run_id is None or step_id is None:
            continue
        if entry.kind == RECORD_KIND:
            pending[(run_id, step_id)] = entry.seq
        elif entry.kind in ANSWERS and (run_id, step_id) in pending:
            answered_by[pending.pop((run_id, step_id))] = entry.refs.actor
    return answered_by

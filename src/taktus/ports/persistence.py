"""Persistence: repositories per component, the append-only stores of the ledger and of
provenance, and the unit of work that makes their writes one transaction.

A repository holds one kind of aggregate and knows nothing of what it means. Each component
names its own repositories by binding the type parameter (`Repository[ProcessVersion]`); the
adapter implements the protocol once per aggregate. A write through a repository is the only
write there is — no component writes into another's repository (ADR-0016).

**Every call names its tenant** (ADR-0020). The tenant is an explicit parameter, never a default
and never read from a context variable by business code: a repository cannot be called without
one, and the adapter refuses a tenant other than the one the open transaction was opened for.
An aggregate that carries its tenant as a field (a run does) carries the one it is stored
under; storing it under another is refused the same way.

**Every call happens inside a unit of work.** The application layer opens one with
`transaction(tenant)`; everything the repositories and the ledger store do inside the block is
one transaction, committed at the end of the block and rolled back on an exception. A store
that raises inside the block spoils the transaction: nothing of it is committed even if the
error is caught, and the block's end raises `SpoiltTransaction`. A repository used outside a
block raises `NoTransaction`, and blocks do not nest: one use case, one transaction. Neither
an adapter nor the domain opens one.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Any, Protocol, Self

from pydantic import Field

from taktus.shared.v1 import LedgerEntry, Provenance, Value

type Tenant = str
"""The identifier of a tenant. Migration 0001 creates `default`; every other tenant is created
through the identity component's registry, which generates its identifier (ADR-0104)."""


class PersistenceError(Exception):
    pass


class NoTransaction(PersistenceError):
    """A repository or the ledger store was used outside a unit of work."""


class WrongTenant(PersistenceError):
    """A call named a tenant other than the one the open transaction was opened for."""

    def __init__(self, asked: Tenant, open_for: Tenant) -> None:
        super().__init__(f"the transaction is open for tenant {open_for!r}, not {asked!r}")


class NestedTransaction(PersistenceError):
    """A unit of work was opened inside another one."""


class SpoiltTransaction(PersistenceError):
    """A store raised inside the unit of work and the error was caught there. Nothing of the
    block is committed — a database aborts the transaction at the first failed statement —
    and the block's end says so rather than returning as if it had committed."""

    def __init__(self) -> None:
        super().__init__(
            "a store raised inside this unit of work; the transaction was rolled back and "
            "nothing of it was committed"
        )


class UnreadableState(PersistenceError):
    """A file of stored state does not read as this version's documents: it is in an earlier
    format, or no longer what was written. The stores do not migrate it."""

    def __init__(self, path: str, reason: str) -> None:
        super().__init__(f"{path} cannot be read: {reason}")
        self.path = path
        self.reason = reason


class DuplicateSequence(PersistenceError):
    """An entry was appended under a sequence number the tenant already has."""

    def __init__(self, tenant: Tenant, seq: int) -> None:
        super().__init__(f"the chain of tenant {tenant!r} already has an entry with seq {seq}")


class DuplicateProvenance(PersistenceError):
    """A step run's provenance was recorded a second time. A completed step has exactly one
    record; a second one would let a result defect rewrite its own history (ADR-0021)."""

    def __init__(self, tenant: Tenant, run_id: str, step_id: str) -> None:
        super().__init__(
            f"tenant {tenant!r} already holds the provenance of step {step_id!r} of run {run_id!r}"
        )


class Identified(Protocol):
    """What a repository needs from an aggregate: its identifier."""

    @property
    def id(self) -> str: ...


class Stored(Identified, Protocol):
    """What an adapter needs from an aggregate on top of its identifier: the way to and from
    its JSON document. An adapter never imports a component's class (ADR-0003); the
    composition root binds the class, the adapter stores the document."""

    def document(self) -> dict[str, Any]: ...

    @classmethod
    def model_validate(cls, obj: Any) -> Self: ...


class Repository[T: Identified](Protocol):
    async def get(self, tenant: Tenant, id: str) -> T | None: ...

    async def put(self, tenant: Tenant, item: T) -> None:
        """Store the item under its id, replacing what was there."""
        ...

    async def list(self, tenant: Tenant) -> Sequence[T]: ...


class Removable[T: Identified](Repository[T], Protocol):
    """A repository whose items may be removed: a credential that ended is not kept (ADR-0340).
    Every other aggregate's history is kept, and its repository removes nothing."""

    async def remove(self, tenant: Tenant, id: str) -> None:
        """Remove the item of that id; nothing where there is none."""
        ...


class Mark(Value):
    """A place in the newest-first order of a repository: the creation time and the id of the
    last aggregate a reader received. The next page starts after it (ADR-0094)."""

    created_at: datetime
    id: str = Field(min_length=1)


type Where = Mapping[str, Collection[Any]]
"""A filter of `Queried`: per field of one value, the values it may hold. An aggregate is
admitted where every named field holds one of its values; an empty collection admits none
(ADR-0319)."""


class Queried[T: Identified](Repository[T], Protocol):
    """A repository that answers a reader in time proportional to what it returns, not to how
    much it holds (ADR-0094). Its aggregates carry `created_at`. A field is named by its key in
    the aggregate's document; `a.b` names the field `b` of every element of the list `a`. An
    implementation answers for the fields its aggregate's storage can query and raises
    `NotQueryable` for any other."""

    async def newest(
        self,
        tenant: Tenant,
        *,
        limit: int,
        after: Mark | None = None,
        where: Where | None = None,
    ) -> Sequence[T]:
        """At most `limit` aggregates, newest first by `created_at`, ties in ascending `id`;
        only those after `after` in that order when it is given, and only those `where`
        admits when it is given (ADR-0319)."""
        ...

    async def count(
        self, tenant: Tenant, by: Sequence[str], *, where: Where | None = None
    ) -> Mapping[tuple[Any, ...], int]:
        """How many aggregates hold each combination of values of the fields `by` names, in
        that order, among those `where` admits. Counted where they are stored: no aggregate is
        read."""
        ...

    async def having(self, tenant: Tenant, field: str, value: Any) -> Sequence[T]:
        """The aggregates whose field holds `value`: a field equal to it, or a list with an
        element whose field equals it."""
        ...


class NotRemovable(PersistenceError):
    """A removal of an aggregate whose storage keeps every item."""

    def __init__(self, kind: str) -> None:
        super().__init__(f"{kind}: an item is kept, never removed")


class NotQueryable(PersistenceError):
    """A query names a field the aggregate's storage cannot query."""

    def __init__(self, kind: str, field: str) -> None:
        super().__init__(f"{kind}: {field!r} cannot be queried")


class LedgerStore(Protocol):
    """Where a tenant's entries live: a chain per run and the tenant's own (ADR-0164).
    Append-only: an entry, once stored, is never changed or removed. The chains' rules —
    places, links, hashes — belong to the ledger component; the store hands out the reading
    positions, keeps two writers of one chain apart, and tells a reader how far every entry is
    final.

    A **reading position** is an entry's `seq`: unique in the tenant, rising in the order the
    positions were handed out, with gaps where a transaction rolled back. Two transactions that
    write different chains do not wait for each other, so a position may commit after a
    higher one. The **stable head** is the position up to which that can no longer happen:
    every entry at or below it that will ever be committed is committed."""

    async def append(self, tenant: Tenant, entry: LedgerEntry) -> None:
        """Raises `DuplicateSequence` when the tenant already has the entry's seq."""
        ...

    async def last(self, tenant: Tenant, chain: str = "") -> LedgerEntry | None:
        """The newest entry of a chain: a run's, named by its identifier, or the tenant's,
        named "". Inside a transaction that then appends to the chain, the store makes sure no
        other transaction appends to it in between."""
        ...

    async def allocate(self, tenant: Tenant) -> int:
        """The next reading position, handed out without waiting for any other writer. The
        transaction that takes it holds the stable head below it until it ends."""
        ...

    async def in_chain(self, tenant: Tenant, chain: str, place: int) -> LedgerEntry | None:
        """The entry at a place of a chain, or None: what a verification starting in the
        middle links the first entry of a chain to."""
        ...

    async def heads(self, tenant: Tenant, after: int, through: int) -> Sequence[LedgerEntry]:
        """For every run chain with an entry whose seq lies above `after` and at or below
        `through`, the newest such entry: the heads an anchor covers (ADR-0164)."""
        ...

    async def entries(self, tenant: Tenant) -> Sequence[LedgerEntry]:
        """Every entry of the tenant, in sequence order."""
        ...

    async def of_run(self, tenant: Tenant, run_id: str) -> Sequence[LedgerEntry]:
        """The entries that reference one run, in sequence order, without reading another
        run's: the database reads them through the index `ledger_entry_run` (ADR-0105)."""
        ...

    async def of_runs(
        self, tenant: Tenant, run_ids: Collection[str], kinds: Collection[str]
    ) -> Sequence[LedgerEntry]:
        """The entries of the given kinds that reference any of these runs, in sequence order,
        in one read through the index `ledger_entry_run` (ADR-0105 §9)."""
        ...

    async def of_kinds_since(
        self,
        tenant: Tenant,
        kinds: Collection[str],
        *,
        since: datetime | None = None,
        until: datetime | None = None,
        newest: int | None = None,
    ) -> Sequence[LedgerEntry]:
        """The entries of the given kinds recorded at or after `since` and at or before
        `until` (either may be absent), in sequence order,
        without reading the rest: the database reads them through the index
        `ledger_entry_kind_ts` (ADR-0105 §9). With `newest`, only the newest that many of
        them, still in sequence order (ADR-0317 §4)."""
        ...

    async def summary(self, tenant: Tenant, kind: str, *, since: datetime) -> KindSummary:
        """How many entries of one kind the tenant's chain holds, how many of them were
        recorded at or after `since`, when the first was recorded, and the newest of them —
        without reading the chain: what a report over a growing ledger may ask every hour."""
        ...

    async def of_process(
        self, tenant: Tenant, process_id: str, kinds: Collection[str], *, since: datetime
    ) -> Sequence[LedgerEntry]:
        """The entries of the given kinds about any version of one process, recorded at or
        after `since`, in sequence order, without reading the chain. A rehearsal's entries are
        left out: they are no evidence that anything ran (ADR-0030, ADR-0107)."""
        ...

    async def latest_of_process(
        self, tenant: Tenant, process_id: str, kinds: Collection[str], *, at_or_before: datetime
    ) -> LedgerEntry | None:
        """The newest entry of the given kinds about any version of one process, recorded at
        or before the moment; None when there is none. A rehearsal's entries are left out."""
        ...

    async def head(self, tenant: Tenant) -> int:
        """The stable head: the seq of the newest entry at or below which every entry is
        final, 0 when there is none. It claims nothing and waits for nobody. A transaction that
        reads one snapshot throughout cannot ask it: what committed after its snapshot is
        invisible to it, and the database adapter refuses (ADR-0164)."""
        ...

    async def after(
        self,
        tenant: Tenant,
        seq: int,
        *,
        limit: int,
        kinds: Collection[str] | None = None,
        through: int | None = None,
    ) -> Sequence[LedgerEntry]:
        """At most `limit` committed entries of the tenant whose sequence number is above
        `seq`, and at or below `through` when it is given, in sequence order: what a reader
        resumes from (ADR-0055). A reader that keeps its place passes the stable head as
        `through`; above it, an entry may still appear below one it read (ADR-0164). With
        `kinds`, only entries of those kinds, read without reading the others: the database
        reads them through the index `ledger_entry_kind` (ADR-0105)."""
        ...

    async def position(self, tenant: Tenant, hash: str) -> int | None:
        """The sequence number of the tenant's entry with this hash, or None when the chain
        holds none: how a reader's position, a hash, is found again (ADR-0055 §4)."""
        ...


class KindSummary(Value):
    """The entries of one kind in one chain, counted (`LedgerStore.summary`)."""

    total: int = Field(ge=0)
    since: int = Field(ge=0)
    """Of them, recorded at or after the moment asked about."""
    first: datetime | None = None
    """When the earliest of them was recorded; None when there is none."""
    latest: LedgerEntry | None = None
    """The newest of them; None when there is none."""


class Projected(Value):
    """A projection as it was stored (`ProjectionStore.read`, ADR-0105)."""

    seq: int = Field(ge=0)
    """The sequence number of the last ledger entry the projection read; 0 for none."""
    state: dict[str, Any]
    """The projection's value as a JSON document; only its definition reads it."""


class ProjectionStore(Protocol):
    """Where the values derived from a tenant's ledger are kept, one per name: the projections
    and the checkpoint of the chain's verification (ADR-0105). Every value can be rebuilt from
    the ledger, so it is derived, not a second source: nothing here is ever written from
    anything but ledger entries. Reads and writes happen inside the caller's unit of work."""

    async def read(self, tenant: Tenant, name: str) -> Projected | None:
        """The stored value of the projection `name`, or None when none is stored yet."""
        ...

    async def write(
        self, tenant: Tenant, name: str, value: Projected, *, replace: bool = False
    ) -> bool:
        """Store `value`, and say whether it was stored. Without `replace`, it is stored only
        when it read further into the ledger than the stored one, and only when no other
        transaction is storing the same projection: the write never waits. With `replace`,
        it is stored whatever was stored before, waiting for such a transaction if need be:
        what a rebuild and a full verification do."""
        ...


class StateSize(Protocol):
    """How much room the persisted state takes, where the implementation keeps it: the
    database's size on disk, or the snapshot files of the development store. Instance-wide —
    it names no tenant and needs no unit of work, because it reads no tenant's data."""

    async def state_bytes(self) -> int | None:
        """Bytes, or None when the implementation keeps nothing on disk."""
        ...


class ProvenanceStore(Protocol):
    """Where provenance records live (ADR-0021). Append-only, as the ledger store is: a record,
    once stored, is never changed or removed, and a step run is recorded once. Reading walks
    the chain: from the record that produced an artifact back through the records its inputs
    name, in one query of the store."""

    async def append(self, tenant: Tenant, record: Provenance) -> None:
        """Raises `DuplicateProvenance` when the step run is already recorded."""
        ...

    async def of_run(self, tenant: Tenant, run_id: str) -> Sequence[Provenance]:
        """Every record of one run, in the order of the ledger entries they belong to."""
        ...

    async def of_runs(self, tenant: Tenant, run_ids: Collection[str]) -> Sequence[Provenance]:
        """Every record of any of these runs, in the order of the ledger entries they belong
        to: one read for many runs (ADR-0320)."""
        ...

    async def of_subject(self, tenant: Tenant, subject: str) -> Sequence[Provenance]:
        """Every record whose case scope names the subject, in the order of the ledger entries
        they belong to: the steps that served the subject's cases (ADR-0130 §7, ADR-0176 §2).
        One query, through an index."""
        ...

    async def chain(self, tenant: Tenant, run_id: str, artifact_id: str) -> Sequence[Provenance]:
        """The record that produced the artifact in that run, followed by every record its
        inputs lead to, transitively, across runs of the tenant. Empty when no record of the
        run lists the artifact. One query."""
        ...

    async def derived(self, tenant: Tenant, run_id: str, step_id: str) -> Sequence[Provenance]:
        """Forward from one step run: every record whose inputs name it, then every record
        whose inputs name one of those, transitively, across runs of the tenant; each once,
        oldest ledger entry first. The step run's own record is not among them. One query
        (ADR-0147 §3)."""
        ...


class TenantEntry(Value):
    """One tenant of the instance's registry: its identifier, which Taktus generated, its
    display name, which may change, and when it was created (ADR-0104)."""

    id: str = Field(min_length=1)
    name: str
    """What a person reads. The registry checks a new name; a row written by other means is
    read as it is."""
    created_at: datetime


class TenantExists(PersistenceError):
    """A tenant was added under an identifier the registry already holds."""

    def __init__(self, tenant: Tenant) -> None:
        super().__init__(f"the registry already holds a tenant {tenant!r}")


class TenantStore(Protocol):
    """The instance's registry of tenants (ADR-0104). A write names its tenant and happens in
    a unit of work opened for that tenant, like every other write. `every` is the one read
    that sees more than one tenant's row; it opens a transaction of its own and reads only the
    registry."""

    async def add(self, entry: TenantEntry) -> None:
        """Inside a unit of work opened for `entry.id`. Raises `TenantExists` when the registry
        holds the identifier already."""
        ...

    async def get(self, tenant: Tenant) -> TenantEntry | None:
        """Inside a unit of work opened for `tenant`: its entry, or None."""
        ...

    async def rename(self, tenant: Tenant, name: str) -> None:
        """Inside a unit of work opened for `tenant`: its display name from now on."""
        ...

    async def every(self) -> Sequence[TenantEntry]:
        """Every tenant of the registry, oldest first, ties by identifier. Outside any unit of
        work: what has been committed."""
        ...


class ArchivedRows(Value):
    """The rows of one store that hold a tenant's state, each without its tenant, its values
    as JSON: what a tenant export carries per store (ADR-0221)."""

    store: str = Field(min_length=1)
    rows: tuple[dict[str, Any], ...] = ()


class TenantNotEmpty(PersistenceError):
    """A tenant is restored only where it holds nothing yet."""

    def __init__(self, tenant: Tenant, held: int) -> None:
        super().__init__(
            f"tenant {tenant!r} already holds {held} row(s) here; an export is imported only "
            "into a tenant that holds nothing"
        )
        self.tenant = tenant
        self.held = held


class TenantImported(Value):
    """What an import wrote, and what the check of the chains found where it now lives."""

    tenant: str
    rows: int = Field(ge=0)
    objects: int = Field(ge=0)
    entries: int = Field(ge=0)
    ledger_intact: bool
    heads_match: bool
    provenance_intact: bool
    findings: tuple[str, ...] = ()

    @property
    def verified(self) -> bool:
        return self.ledger_intact and self.heads_match and self.provenance_intact


class TenantArchive(Protocol):
    """A tenant's whole state, every store of it, read out and written back as rows
    (ADR-0221). What is derived from other rows — the ledger's projections — and what belongs
    to one instance's sessions is left out; the adapter names what."""

    async def export(self, tenant: Tenant) -> Sequence[ArchivedRows]:
        """Every store's rows of the tenant, in an order a restore can write them in. In one
        consistent read, outside any open unit of work."""
        ...

    async def restore(self, entry: TenantEntry, archived: Sequence[ArchivedRows]) -> int:
        """Write a tenant's rows back, in one transaction, and say how many. The tenant is
        added to the registry where it is not there. Refused with `TenantNotEmpty`, writing
        nothing, where the tenant holds a row already; refused for a store this schema does
        not have."""
        ...

    async def held(self, tenant: Tenant) -> int:
        """How many rows of the archived stores the tenant holds."""
        ...


class UnitOfWork(Protocol):
    def transaction(
        self, tenant: Tenant, *, consistent: bool = False
    ) -> AbstractAsyncContextManager[None]:
        """One transaction for one tenant across every repository, the ledger store and the
        provenance store of the same persistence. Committed when the block ends, rolled back
        when it raises. `consistent`: every read inside the block sees the same committed
        state, the one of its first read — what a snapshot read together with its position
        needs (ADR-0055 §4)."""
        ...


class Claims(Protocol):
    """A named claim of a tenant, held inside the open unit of work until it ends (ADR-0298).

    Two transactions that claim the same name run one after the other: the second waits until
    the first has committed or rolled back, and its reads after the claim see what the first
    committed. A claim excludes nothing but another claim of the same name. Claim several names
    in one fixed order, so that two transactions never wait for each other."""

    async def hold(self, tenant: Tenant, name: str) -> None:
        """Hold the claim `name` of `tenant` until the open transaction ends, waiting while
        another transaction holds it. Raises `NoTransaction` outside a unit of work."""
        ...

"""The credential index in memory, for development and tests (ADR-0340).

A row is an item of the persistence's tables, written through the open transaction's journal
like every repository's, so that it commits or fails with the change of the credential. A lookup
reads the committed rows of every tenant by the digest, and nothing else.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from taktus.adapters.driven.memory.persistence import MemoryPersistence
from taktus.ports.credentials import CredentialKind, IndexedCredential
from taktus.ports.persistence import Tenant

INDEX = "credential_index"


class MemoryCredentialIndex:
    def __init__(self, persistence: MemoryPersistence) -> None:
        self._persistence = persistence
        persistence.load(INDEX, IndexedCredential)

    async def find(self, digest: str, kind: CredentialKind) -> Sequence[IndexedCredential]:
        found: list[IndexedCredential] = []
        for tenant in self._persistence.tenants_of(INDEX):
            row = self._persistence.table(INDEX, tenant).get(digest)
            if isinstance(row, IndexedCredential) and row.kind == kind and row.ended_at is None:
                found.append(row)
        return found

    async def put(self, tenant: Tenant, credential: IndexedCredential) -> None:
        transaction = self._persistence.current(tenant)
        transaction.removed.discard((INDEX, credential.id))
        transaction.puts[(INDEX, credential.id)] = credential

    async def end(
        self, tenant: Tenant, identity: str, kind: CredentialKind, at: datetime, *, keep: str
    ) -> None:
        transaction = self._persistence.current(tenant)
        rows = dict(self._persistence.table(INDEX, tenant))
        rows.update({id: item for (k, id), item in transaction.puts.items() if k == INDEX})
        for digest, row in rows.items():
            if (
                isinstance(row, IndexedCredential)
                and row.identity == identity
                and row.kind == kind
                and digest != keep
                and row.ended_at is None
            ):
                transaction.puts[(INDEX, digest)] = row.model_copy(update={"ended_at": at})

    async def remove(self, tenant: Tenant, digest: str) -> None:
        transaction = self._persistence.current(tenant)
        transaction.puts.pop((INDEX, digest), None)
        transaction.removed.add((INDEX, digest))

    async def sweep(self, now: datetime) -> int:
        swept = 0
        for tenant in self._persistence.tenants_of(INDEX):
            over = [
                digest
                for digest, row in self._persistence.table(INDEX, tenant).items()
                if isinstance(row, IndexedCredential)
                and (
                    (row.ended_at is not None and row.ended_at <= now)
                    or (row.expires_at is not None and row.expires_at <= now)
                )
            ]
            if not over:
                continue
            async with self._persistence.transaction(tenant):
                for digest in over:
                    await self.remove(tenant, digest)
            swept += len(over)
        return swept

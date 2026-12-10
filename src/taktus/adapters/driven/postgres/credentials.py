"""The credential index over PostgreSQL: the table `credential_index` of migration 0114
(ADR-0340).

A row is written, ended and removed on the connection of the tenant's open transaction, so that
it commits with the change of the credential; the table's `tenant_isolation` policy admits the
tenant's own rows there, as on every tenant's table. A lookup and the sweep are transactions of
their own on the instance's engine: they assume the application role and set
`taktus.credentials` to `on`, which the table's policies `credential_lookup` and
`credential_sweep` admit. No tenant's transaction sets it.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

from sqlalchemy import Row, delete, or_, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncConnection

from taktus.adapters.driven.postgres import _schema as s
from taktus.adapters.driven.postgres.persistence import PostgresPersistence
from taktus.ports.credentials import CredentialKind, IndexedCredential
from taktus.ports.persistence import Tenant

KEYS_OF_IDENTITIES = text(
    "INSERT INTO credential_index (tenant, digest, kind, identity) "
    "SELECT tenant, key_digest, 'key', id FROM identity "
    "WHERE tenant = :tenant AND key_digest IS NOT NULL "
    "UNION ALL "
    "SELECT tenant, agent_key_digest, 'agent_key', id FROM identity "
    "WHERE tenant = :tenant AND agent_key_digest IS NOT NULL "
    "ON CONFLICT DO NOTHING"
)
"""The keys of a tenant's identities, indexed from the identities themselves: what a restore of
the tenant writes after its rows (`archive.py`), as migration 0114 did once for every tenant."""


class PostgresCredentialIndex:
    def __init__(self, persistence: PostgresPersistence) -> None:
        self._persistence = persistence

    @asynccontextmanager
    async def _instance(self) -> AsyncIterator[AsyncConnection]:
        async with self._persistence.engine.begin() as connection:
            await connection.execute(text(f"SET LOCAL ROLE {s.APPLICATION_ROLE}"))
            await connection.execute(
                text("SELECT set_config(:setting, 'on', true)"),
                {"setting": s.CREDENTIALS_SETTING},
            )
            yield connection

    async def find(self, digest: str, kind: CredentialKind) -> Sequence[IndexedCredential]:
        table = s.credential_index
        async with self._instance() as connection:
            rows = await connection.execute(
                select(table).where(
                    table.c.digest == digest, table.c.kind == kind, table.c.ended_at.is_(None)
                )
            )
            return [_of(row) for row in rows]

    async def put(self, tenant: Tenant, credential: IndexedCredential) -> None:
        connection = self._persistence.connection(tenant)
        values = {
            "tenant": tenant,
            "digest": credential.id,
            "kind": credential.kind,
            "identity": credential.identity,
            "expires_at": credential.expires_at,
            "ended_at": credential.ended_at,
        }
        statement = insert(s.credential_index).values(**values)
        await connection.execute(
            statement.on_conflict_do_update(
                index_elements=["tenant", "digest"],
                set_={k: statement.excluded[k] for k in values if k not in ("tenant", "digest")},
            )
        )

    async def end(
        self, tenant: Tenant, identity: str, kind: CredentialKind, at: datetime, *, keep: str
    ) -> None:
        table = s.credential_index
        connection = self._persistence.connection(tenant)
        await connection.execute(
            update(table)
            .where(
                table.c.tenant == tenant,
                table.c.identity == identity,
                table.c.kind == kind,
                table.c.digest != keep,
                table.c.ended_at.is_(None),
            )
            .values(ended_at=at)
        )

    async def remove(self, tenant: Tenant, digest: str) -> None:
        table = s.credential_index
        connection = self._persistence.connection(tenant)
        await connection.execute(
            delete(table).where(table.c.tenant == tenant, table.c.digest == digest)
        )

    async def sweep(self, now: datetime) -> int:
        table = s.credential_index
        async with self._instance() as connection:
            swept = await connection.execute(
                delete(table).where(or_(table.c.ended_at <= now, table.c.expires_at <= now))
            )
            return int(swept.rowcount or 0)


async def index_keys_of(connection: AsyncConnection, tenant: Tenant) -> None:
    """Index the keys of the tenant's identities, on the connection of its open transaction."""
    await connection.execute(KEYS_OF_IDENTITIES, {"tenant": tenant})


def _of(row: Row[Any]) -> IndexedCredential:
    return IndexedCredential(
        id=row.digest,
        kind=row.kind,
        tenant=row.tenant,
        identity=row.identity,
        expires_at=row.expires_at,
        ended_at=row.ended_at,
    )

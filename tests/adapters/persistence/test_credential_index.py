"""The credential index, in memory and in PostgreSQL alike (ADR-0340).

A row is written in its tenant's unit of work and fails with it; a lookup finds a digest in
every tenant, of its kind, and never a row that was ended; a tenant's own transaction sees its
own rows only; the sweep removes what expired or was ended. A session removed at sign-out is
gone from its repository.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from taktus.adapters.driven.postgres import PostgresPersistence
from taktus.components.identity.domain.model import BrowserSession
from taktus.ports.credentials import CredentialIndex, IndexedCredential

from .conftest import Backend

AT = datetime(2026, 12, 10, 9, tzinfo=UTC)


def index_of(backend: Backend) -> CredentialIndex:
    assert backend.credentials is not None
    return backend.credentials


def row(tenant: str, digest: str, **given: object) -> IndexedCredential:
    fields: dict[str, object] = {"kind": "key", "identity": "idn_ada", **given}
    return IndexedCredential(id=digest, tenant=tenant, **fields)  # type: ignore[arg-type]


def unique(name: str) -> str:
    """A digest no other test of the shared database writes."""
    return f"{name}-{datetime.now(UTC).timestamp()}-{id(object())}"


async def test_a_digest_names_its_tenant_and_identity_of_its_kind_alone(backend: Backend) -> None:
    index = index_of(backend)
    first, second = await backend.tenant(), await backend.tenant()
    key, agent = unique("key"), unique("agent")
    async with backend.work.transaction(first):
        await index.put(first, row(first, key))
    async with backend.work.transaction(second):
        await index.put(second, row(second, agent, kind="agent_key", identity="idn_bob"))
    (found,) = await index.find(key, "key")
    assert (found.tenant, found.identity, found.kind) == (first, "idn_ada", "key")
    assert await index.find(key, "agent_key") == []
    (found,) = await index.find(agent, "agent_key")
    assert (found.tenant, found.identity) == (second, "idn_bob")
    assert await index.find(unique("nothing"), "key") == []


async def test_a_row_fails_with_the_transaction_that_wrote_it(backend: Backend) -> None:
    index = index_of(backend)
    tenant = await backend.tenant()
    key = unique("key")
    with pytest.raises(RuntimeError):
        async with backend.work.transaction(tenant):
            await index.put(tenant, row(tenant, key))
            raise RuntimeError("the key was never handed out")
    assert await index.find(key, "key") == []


async def test_an_ended_row_is_never_found_and_the_sweep_removes_ended_and_expired(
    backend: Backend,
) -> None:
    index = index_of(backend)
    tenant = await backend.tenant()
    old, new, session = unique("old"), unique("new"), unique("session")
    async with backend.work.transaction(tenant):
        await index.put(tenant, row(tenant, old))
        await index.put(tenant, row(tenant, new))
        await index.put(
            tenant, row(tenant, session, kind="session", expires_at=AT + timedelta(hours=12))
        )
    async with backend.work.transaction(tenant):
        await index.end(tenant, "idn_ada", "key", AT, keep=new)
    assert await index.find(old, "key") == []
    assert [r.id for r in await index.find(new, "key")] == [new]
    assert [r.id for r in await index.find(session, "session")] == [session]
    assert await index.sweep(AT + timedelta(hours=1)) >= 1, "the ended key"
    assert [r.id for r in await index.find(session, "session")] == [session], "not yet expired"
    assert await index.sweep(AT + timedelta(hours=13)) >= 1, "the expired session"
    assert await index.find(session, "session") == []
    assert [r.id for r in await index.find(new, "key")] == [new], "a key holding is kept"


async def test_a_removed_session_and_its_row_are_gone(backend: Backend) -> None:
    index = index_of(backend)
    tenant = await backend.tenant()
    sessions = backend.repository(BrowserSession)
    token = unique("session")
    session = BrowserSession(
        id=token,
        tenant=tenant,
        identity="idn_ada",
        key_digest="k",
        created_at=AT,
        expires_at=AT + timedelta(hours=12),
    )
    async with backend.work.transaction(tenant):
        await sessions.put(tenant, session)
        await index.put(tenant, row(tenant, token, kind="session", expires_at=session.expires_at))
    async with backend.work.transaction(tenant):
        await sessions.remove(tenant, token)  # type: ignore[attr-defined]
        await index.remove(tenant, token)
    async with backend.work.transaction(tenant):
        assert await sessions.get(tenant, token) is None
        assert await sessions.list(tenant) == []
    assert await index.find(token, "session") == []


async def test_a_tenants_transaction_sees_its_own_rows_of_the_index_alone(
    postgres_backend: Backend,
) -> None:
    """The index belongs to the instance, and a tenant's unit of work still reads only its own
    rows: the lookup's setting is set by the lookup alone (ADR-0340)."""
    backend = postgres_backend
    index = index_of(backend)
    first, second = await backend.tenant(), await backend.tenant()
    mine, theirs = unique("mine"), unique("theirs")
    async with backend.work.transaction(first):
        await index.put(first, row(first, mine))
    async with backend.work.transaction(second):
        await index.put(second, row(second, theirs))
    persistence = backend.work
    assert isinstance(persistence, PostgresPersistence)
    async with persistence.transaction(first):
        seen = await persistence.connection(first).execute(
            text("SELECT digest FROM credential_index")
        )
        assert [r[0] for r in seen] == [mine]

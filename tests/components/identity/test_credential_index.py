"""A key, an agent key or a session is found by one indexed read, and a wrong one reads no tenant
(ADR-0340, ADR-0119 §5 of ADR-0020's isolation).

Before the index, every key presented to the instance — right or wrong — read every identity of
every tenant it serves (R3 P8). Now the digest names its tenant and identity in the credential
index; only that identity's record is read, and it alone decides. A sign-out removes the session
and its row of the index; a replaced key's row is ended at once; the sweep removes what expired
or ended.
"""

from __future__ import annotations

import secrets
from datetime import timedelta
from typing import Any

from fakes.clock import FakeClock
from fakes.identity import FakeRandomness, directory, registry

from taktus.adapters.driven.memory import (
    MemoryCredentialIndex,
    MemoryLedgerStore,
    MemoryPersistence,
    MemoryRepository,
)
from taktus.components.identity.application.service import IdentityDirectory
from taktus.components.identity.domain.model import (
    AGENT_KEY_PREFIX,
    KEY_PREFIX,
    SESSION_PREFIX,
    BrowserSession,
    ChannelLink,
    Identity,
    LinkCode,
    RoleRights,
    digest,
    session_id,
)
from taktus.components.ledger.application.service import ChainedLedger
from taktus.ports.persistence import Tenant

TENANTS = ("default", "acme", "beta")


class Counted(MemoryRepository[Identity]):
    """The identities, counting every read of one and every read of all."""

    reads = 0

    async def get(self, tenant: Tenant, id: str) -> Identity | None:
        Counted.reads += 1
        return await super().get(tenant, id)

    async def list(self, tenant: Tenant) -> Any:
        Counted.reads += 1
        return await super().list(tenant)


def counted() -> tuple[IdentityDirectory, MemoryCredentialIndex, MemoryPersistence, FakeClock]:
    persistence = MemoryPersistence()
    clock = FakeClock()
    ledger = ChainedLedger(MemoryLedgerStore(persistence), clock)
    index = MemoryCredentialIndex(persistence)
    found = IdentityDirectory(
        tenants=registry(persistence, TENANTS, clock=clock, ledger=ledger),
        identities=Counted(persistence, Identity),
        links=MemoryRepository(persistence, ChannelLink),
        codes=MemoryRepository(persistence, LinkCode),
        sessions=MemoryRepository(persistence, BrowserSession),
        rights=MemoryRepository(persistence, RoleRights),
        credentials=index,
        work=persistence,
        ledger=ledger,
        clock=clock,
        randomness=FakeRandomness(),
    )
    return found, index, persistence, clock


async def test_ten_thousand_wrong_keys_read_no_identity() -> None:
    found, _, _, _ = counted()
    for tenant in TENANTS:
        for n in range(3):
            await found.add(tenant, f"idn_{n}", (tenant,))
            await found.issue_agent_key(tenant, f"idn_{n}")
    Counted.reads = 0
    for _ in range(10_000):
        guess = secrets.token_hex(32)
        assert await found.authenticate(KEY_PREFIX + guess) is None
        assert await found.authenticate_agent(AGENT_KEY_PREFIX + guess) is None
        assert await found.session(SESSION_PREFIX + guess) is None
    assert Counted.reads == 0, "a wrong credential read an identity"


async def test_a_right_key_reads_its_own_identity_once_in_its_own_tenant() -> None:
    found, index, _, _ = counted()
    for tenant in TENANTS:
        await found.add(tenant, "idn_ada", (tenant,))
    _, key = await found.add("beta", "idn_bob", ("beta",))
    Counted.reads = 0
    who = await found.authenticate(key)
    assert who is not None and (who.tenant, who.identity) == ("beta", "idn_bob")
    assert Counted.reads == 1, "one identity read, not every tenant's"
    (row,) = await index.find(digest(key), "key")
    assert (row.tenant, row.identity, row.kind) == ("beta", "idn_bob", "key")


async def test_a_replaced_key_ends_its_row_and_the_sweep_removes_what_ended_or_expired() -> None:
    found, index, _, clock = counted()
    _, first = await found.add("acme", "idn_ada", ("acme",))
    agent = await found.issue_agent_key("acme", "idn_ada")
    second = await found.issue_key("acme", "idn_ada")
    newer_agent = await found.issue_agent_key("acme", "idn_ada")
    assert await index.find(digest(first), "key") == []
    assert await index.find(digest(agent), "agent_key") == []
    assert await found.authenticate(first) is None
    assert await found.authenticate_agent(agent) is None
    assert await found.authenticate(second) is not None
    assert await found.authenticate_agent(newer_agent) is not None
    signed = await found.sign_in(second)
    assert signed is not None
    token, session = signed
    assert await found.session(token) is not None
    clock.current += found.session_lifetime + timedelta(seconds=1)
    assert await found.sweep_credentials() == 3, "two replaced keys and one expired session"
    assert await index.find(session.id, "session") == []
    assert await found.session(token) is None
    assert await found.authenticate(second) is not None, "a key holding still holds"
    assert await found.sweep_credentials() == 0


async def test_signing_out_removes_the_session_and_its_row_of_the_index() -> None:
    given = directory()
    _, key = await given.person("default", "idn_ada")
    signed = await given.directory.sign_in(key)
    assert signed is not None
    token, session = signed
    assert session.id == session_id(token)
    assert await given.directory.sign_out(token) is True
    sessions = MemoryRepository(given.persistence, BrowserSession)
    async with given.persistence.transaction("default"):
        assert await sessions.get("default", session.id) is None, "the session is not kept"
    assert await given.directory.session(token) is None
    assert await given.directory.sign_out(token) is False, "nothing is left to sign out"
    index = MemoryCredentialIndex(given.persistence)
    assert await index.find(session.id, "session") == []

"""A key check settles its act once, and a download is fetched once, however many requests
arrive at the same moment (ADR-0342 §2).

Each test sends its requests truly in parallel: against PostgreSQL over a pool of their own
connections, in memory as concurrent tasks. Twenty right keys for one check settle it once, with
one `confirmed` entry in the ledger; twenty wrong keys count to three, close it, and write no
more than three entries; twenty fetches of one download hand it out once.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import pytest
from fakes import FakeClock, FakeIdentifiers
from sqlalchemy import text

from taktus.adapters.driven.memory import (
    MemoryClaims,
    MemoryLedgerStore,
    MemoryPersistence,
    MemoryRepository,
)
from taktus.adapters.driven.postgres import (
    PostgresClaims,
    PostgresLedgerStore,
    PostgresPersistence,
    PostgresRepository,
)
from taktus.adapters.driving.rest.checks import CheckRefused
from taktus.components.ledger.application.service.chained_ledger import ChainedLedger
from taktus.components.reporting.domain.model import PendingAct
from taktus.composition.key_checks import RECHECKED, PendingKeyChecks
from taktus.ports.identity import Resolution

PARALLEL = 20
OPERATION = "subject.carry-out"
ARGUMENTS = {"request": "dsr_1"}
WHO = "idn_admin"


class Keys:
    """The identity component's compare, as a sign-in makes it: `right` proves the person."""

    def __init__(self, tenant: str) -> None:
        self._tenant = tenant

    async def authenticate(self, key: str) -> Resolution | None:
        await asyncio.sleep(0)  # let the parallel requests interleave here
        if key != "right":
            return None
        return Resolution(tenant=self._tenant, identity=WHO, org_path=(self._tenant,))


class Slow:
    """The store of pending acts, each read taking a moment, as a busy database does: the window
    in which two requests that read the same row before either wrote it would both act."""

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    async def get(self, tenant: str, id: str) -> PendingAct | None:
        found: PendingAct | None = await self._inner.get(tenant, id)
        await asyncio.sleep(0.01)
        return found

    async def put(self, tenant: str, item: PendingAct) -> None:
        await self._inner.put(tenant, item)

    async def list(self, tenant: str) -> Any:
        return await self._inner.list(tenant)


@dataclass
class World:
    checks: PendingKeyChecks
    ledger: ChainedLedger
    work: Any
    who: Resolution


@pytest.fixture(params=["memory", "postgres"])
async def world(request: pytest.FixtureRequest) -> AsyncIterator[World]:
    tenant = "t_once"
    clock = FakeClock(datetime(2026, 12, 10, 12, tzinfo=UTC))
    if request.param == "memory":
        memory = MemoryPersistence()
        ledger = ChainedLedger(MemoryLedgerStore(memory), clock)
        yield World(
            PendingKeyChecks(
                Slow(MemoryRepository(memory, PendingAct)),
                Keys(tenant),
                ledger,
                memory,
                clock,
                FakeIdentifiers(),
                MemoryClaims(memory),
            ),
            ledger,
            memory,
            Resolution(tenant=tenant, identity=WHO, org_path=(tenant,)),
        )
        return
    url: str = request.getfixturevalue("postgres_url")
    postgres = PostgresPersistence(url, pool_size=PARALLEL + 2)
    tenant = f"t_once_{id(postgres):x}"
    async with postgres.engine.begin() as connection:
        await connection.execute(
            text("SELECT set_config('taktus.tenant', :t, true)"), {"t": tenant}
        )
        await connection.execute(
            text("INSERT INTO tenant (id, name, created_at) VALUES (:t, :t, now())"), {"t": tenant}
        )
    ledger = ChainedLedger(PostgresLedgerStore(postgres), clock)
    try:
        yield World(
            PendingKeyChecks(
                Slow(PostgresRepository(postgres, PendingAct)),
                Keys(tenant),
                ledger,
                postgres,
                clock,
                FakeIdentifiers(),
                PostgresClaims(postgres),
            ),
            ledger,
            postgres,
            Resolution(tenant=tenant, identity=WHO, org_path=(tenant,)),
        )
    finally:
        await postgres.close()


async def _outcomes(world: World) -> list[str]:
    async with world.work.transaction(world.who.tenant):
        entries = await world.ledger.entries(world.who.tenant)
    return [str(e.outcome) for e in entries if e.kind == RECHECKED]


async def _settle(world: World, check: str, key: str) -> str:
    try:
        await world.checks.settle(world.who, check, key, OPERATION, ARGUMENTS)
    except CheckRefused as refused:
        return refused.reason
    return "settled"


async def test_twenty_right_keys_at_once_settle_the_act_once(world: World) -> None:
    asked = await world.checks.ask(world.who, OPERATION, ARGUMENTS, "Carry out dsr_1")
    answers = await asyncio.gather(*(_settle(world, asked.id, "right") for _ in range(PARALLEL)))
    assert answers.count("settled") == 1, answers
    assert set(answers) == {"settled", "ended"}
    assert (await _outcomes(world)).count("confirmed") == 1


async def test_twenty_wrong_keys_at_once_close_the_check_at_the_third(world: World) -> None:
    asked = await world.checks.ask(world.who, OPERATION, ARGUMENTS, "Carry out dsr_1")
    answers = await asyncio.gather(*(_settle(world, asked.id, "wrong") for _ in range(PARALLEL)))
    assert answers.count("wrong_key") == 2 and answers.count("closed") == 1, answers
    assert answers.count("ended") == PARALLEL - 3
    assert sorted(await _outcomes(world)) == ["closed", "wrong_key", "wrong_key"]
    assert await _settle(world, asked.id, "right") == "ended", "a closed check settles nothing"


async def test_twenty_fetches_at_once_hand_the_download_out_once(world: World) -> None:
    offered = await world.checks.offer(
        world.who, "subject.export", "dsr_1", "sha256:abc", datetime(2026, 12, 10, 12, tzinfo=UTC)
    )

    async def fetch() -> str:
        try:
            await world.checks.take(world.who, offered.id, "subject.export", "dsr_1")
        except CheckRefused as refused:
            return refused.reason
        return "fetched"

    answers = await asyncio.gather(*(fetch() for _ in range(PARALLEL)))
    assert answers.count("fetched") == 1, answers
    assert answers.count("ended") == PARALLEL - 1

"""Two decisions on one waiting run at once, against PostgreSQL with its claims (ADR-0039 as
amended).

Two instances share one database, each with its own connection pool and engine, as two api
processes would. Every read of a run is slowed, so that both decisions read the run waiting
before either writes. The answer's first write and a halt at the boundary take the claim
`run.answer:<run>` and read the run again under it; the one that comes second finds the run
changed and writes nothing over it. Without the claim both checks would pass and the last write
of the run document would win.

The same cases over the memory adapters are in `tests/governance/test_answering.py`.
"""

from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import pytest
from fakes import FakeWorker
from fakes.maturity import VERIFIED
from sqlalchemy import text

from taktus.adapters.driven.clock import SystemClock, SystemIdentifiers
from taktus.adapters.driven.memory import MemoryObjectStore
from taktus.adapters.driven.postgres import (
    PostgresClaims,
    PostgresLedgerStore,
    PostgresPersistence,
    PostgresProvenanceStore,
    PostgresQueue,
    PostgresRepository,
)
from taktus.adapters.driven.telemetry import NoTelemetry
from taktus.adapters.driven.workers.pool import StaticWorkerPool
from taktus.components.ledger.application.service import ChainedLedger
from taktus.components.run.application.service import (
    Answered,
    AnswerStep,
    AskSteering,
    RunEngine,
    StartRun,
)
from taktus.components.run.domain.model import (
    Cause,
    NotAwaiting,
    Run,
    RunState,
    RunSteering,
    SteeringKind,
    StepState,
)
from taktus.ports.persistence import Tenant
from taktus.ports.worker import ComputeLimit, Limits
from taktus.shared.v1 import (
    Commissioned,
    ExactnessClass,
    Method,
    Plan,
    PlanResult,
    PlanStatus,
    Step,
)

PERSON = "idn_person"
SLOW_READ_SECONDS = 0.1


class SlowReads(PostgresRepository[Run]):
    """Every read of a run waits a moment after it was read, inside its transaction."""

    async def get(self, tenant: Tenant, id: str) -> Run | None:
        found = await super().get(tenant, id)
        await asyncio.sleep(SLOW_READ_SECONDS)
        return found


@dataclass
class Instance:
    persistence: PostgresPersistence
    engine: RunEngine
    ledger: ChainedLedger
    runs: PostgresRepository[Run]

    @classmethod
    def open(cls, url: str) -> Instance:
        persistence = PostgresPersistence(url, pool_size=3)
        clock = SystemClock()
        ledger = ChainedLedger(PostgresLedgerStore(persistence), clock)
        runs = SlowReads(persistence, Run)
        engine = RunEngine(
            maturities=VERIFIED,
            runs=runs,
            work=persistence,
            objects=MemoryObjectStore(),
            ledger=ledger,
            provenance=PostgresProvenanceStore(persistence),
            workers=StaticWorkerPool([("worker.fake", FakeWorker())]),
            clock=clock,
            ids=SystemIdentifiers(),
            telemetry=NoTelemetry(),
            queue=PostgresQueue(persistence),
            steering=PostgresRepository(persistence, RunSteering),
            claims=PostgresClaims(persistence),
        )
        return cls(persistence=persistence, engine=engine, ledger=ledger, runs=runs)

    async def run(self, tenant: str, run_id: str) -> Run:
        async with self.persistence.transaction(tenant):
            run = await self.runs.get(tenant, run_id)
        assert run is not None
        return run

    async def kinds(self, tenant: str, run_id: str) -> list[str]:
        async with self.persistence.transaction(tenant):
            return [e.kind for e in await self.ledger.entries(tenant, run_id)]


@pytest.fixture
async def world(postgres_url: str) -> AsyncIterator[tuple[str, Instance, Instance]]:
    tenant = f"answer_{os.urandom(4).hex()}"
    a, b = Instance.open(postgres_url), Instance.open(postgres_url)
    async with a.persistence.engine.begin() as connection:
        await connection.execute(
            text("SELECT set_config('taktus.tenant', :t, true)"), {"t": tenant}
        )
        await connection.execute(
            text("INSERT INTO tenant (id, name, created_at) VALUES (:t, :t, now())"), {"t": tenant}
        )
    try:
        yield tenant, a, b
    finally:
        await a.persistence.close()
        await b.persistence.close()


async def waiting(instance: Instance, tenant: str) -> Run:
    """A run of one rule step at level 2, on PERSON's behalf, waiting for its confirmation."""
    step = Step(
        id="check", method=Method.RULE, reason="r", rejected=(), exactness=ExactnessClass.EXACT
    )
    work: dict[str, Any] = {"check": {"rule": "constant", "value": 1}}
    plan = Plan(
        id=f"pln_{os.urandom(4).hex()}",
        command_id="cmd_1",
        goal="g",
        autonomy_level=2,
        steps=(step,),
        results_in=PlanResult.RUN,
        status=PlanStatus.COMMISSIONED,
        commissioned=Commissioned(by=PERSON, at=SystemClock().now()),
    )
    run = await instance.engine.start(
        StartRun(
            plan=plan,
            work=work,
            budget=Limits(compute=ComputeLimit(seconds=10, resource_class="cpu.small")),
            process_version="p@1",
            actor=PERSON,
            tenant=tenant,
        )
    )
    assert run.state is RunState.WAITING_HUMAN
    return run


def answer(instance: Instance, tenant: str, run: Run, what: str) -> Any:
    return instance.engine.answer(
        AnswerStep(
            run_id=run.id,
            step_id="check",
            answer=what,  # type: ignore[arg-type]
            actor=PERSON,
            roles=frozenset(),
            tenant=tenant,
        )
    )


async def test_two_answers_at_once_on_two_instances_land_one(
    world: tuple[str, Instance, Instance],
) -> None:
    tenant, a, b = world
    run = await waiting(a, tenant)
    confirmed, rejected = await asyncio.gather(
        answer(a, tenant, run, "confirm"), answer(b, tenant, run, "reject"), return_exceptions=True
    )
    landed = [r for r in (confirmed, rejected) if isinstance(r, Answered)]
    refused = [r for r in (confirmed, rejected) if isinstance(r, NotAwaiting)]
    assert len(landed) == 1 and len(refused) == 1, (confirmed, rejected)
    kinds = await a.kinds(tenant, run.id)
    answers = [k for k in kinds if k in ("step.confirmed", "step.declined")]
    assert len(answers) == 1, kinds
    assert kinds.count("proposal.decided") == 1
    stored = await a.run(tenant, run.id)
    if answers == ["step.declined"]:
        assert stored.state is RunState.HALTED and stored.cause is Cause.DECLINED
    else:
        assert stored.step_run("check").state is StepState.PLANNED


async def test_two_confirmations_at_once_record_one(
    world: tuple[str, Instance, Instance],
) -> None:
    tenant, a, b = world
    run = await waiting(a, tenant)
    first, second = await asyncio.gather(
        answer(a, tenant, run, "confirm"), answer(b, tenant, run, "confirm")
    )
    assert sorted([first.already, second.already]) == [False, True]
    kinds = await a.kinds(tenant, run.id)
    assert kinds.count("step.confirmed") == 1 and kinds.count("proposal.decided") == 1


async def test_an_answer_and_a_cancellation_at_once_keep_the_cancellation(
    world: tuple[str, Instance, Instance],
) -> None:
    tenant, a, b = world
    run = await waiting(a, tenant)
    answered, cancelled = await asyncio.gather(
        answer(a, tenant, run, "confirm"),
        b.engine.ask_steering(
            AskSteering(run_id=run.id, tenant=tenant, kind=SteeringKind.CANCEL, actor=PERSON)
        ),
        return_exceptions=True,
    )
    assert not isinstance(cancelled, BaseException), cancelled
    assert isinstance(answered, Answered | NotAwaiting), answered
    stored = await a.run(tenant, run.id)
    assert stored.state is RunState.HALTED and stored.cause is Cause.CANCELLED
    kinds = await a.kinds(tenant, run.id)
    assert kinds.count("run.halted") == 1
    if "step.confirmed" in kinds:
        assert stored.step_run("check").state is StepState.PLANNED, "the answer was not undone"
    else:
        assert isinstance(answered, NotAwaiting)

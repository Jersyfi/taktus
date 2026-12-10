"""What acts for a tenant, what depends on it, and how a process really runs, gathered from the
records that exist (ADR-0147, UC-7.8, UC-6.16, UC-9.7).

Two processes over two connectors and three models, configured as the pools resolve them now:
`billing` reads through `connector.fake` alone and drafts with `model.third`, falling back to a
person of the role `support-lead`; `support` asks the purpose `reasoning`, which `model.first`
serves and `model.second` could. The views read the versions, the pools, the residency rule,
the ledger and the provenance store, and store nothing."""

from __future__ import annotations

import copy
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

from fakes import FakeClock, FakeConnector, FakeWorker
from fakes.identity import directory
from fakes.model import FakeModel
from fakes.takeover import instructed

from taktus.adapters.driven.connectors.pool import StaticConnectorPool
from taktus.adapters.driven.memory import (
    MemoryLedgerStore,
    MemoryPersistence,
    MemoryProvenanceStore,
    MemoryRepository,
)
from taktus.adapters.driven.models import StaticModelPool
from taktus.adapters.driven.models.pool import Declared
from taktus.adapters.driven.workers.pool import StaticWorkerPool
from taktus.components.catalog.domain.model import AdapterMaturity
from taktus.components.governance.application.service import TenantResidency
from taktus.components.governance.domain.model import ResidencyRule
from taktus.components.ledger.application.service import ChainedLedger
from taktus.components.process.application.service.register_version import (
    RegisterProcessVersion,
    RegisterProcessVersionHandler,
)
from taktus.components.process.domain.model import Process, ProcessVersion, TakeoverTrial
from taktus.composition.acting import ActingReads
from taktus.composition.maturity import CatalogMaturities, InstanceCatalogue
from taktus.composition.pools import Pools
from taktus.ports.ledger import Fact
from taktus.shared.v1 import LedgerRefs, Provenance

AT = datetime(2026, 10, 28, 9, 0, tzinfo=UTC)
TENANT = "default"
READ = "fake.records.read"


def bundle(id: str, *steps: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": id,
        "version": "1",
        "name": id,
        "autonomy": {"level": 2, "reason": "a person confirms", "toward_next": "twenty runs"},
        "steps": list(steps),
    }


BILLING = bundle(
    "billing",
    {
        "id": "fetch",
        "method": "rule",
        "reason": "r",
        "rejected": [],
        "exactness": "sourced",
        "checks": [{"kind": "bounds", "pattern": "^\\{"}],
        "work": {"rule": "connector", "operation": READ, "input": {"id": "x"}},
    },
    {
        "id": "draft",
        "method": "llm",
        "reason": "r",
        "rejected": [],
        "exactness": "free",
        "fallback": {"when": "unsure", "to": "human", "role": "support-lead"},
        "work": {"purpose": "summary", "prompt": "Summarise."},
        "depends_on": ["fetch"],
    },
)
SUPPORT = bundle(
    "support",
    {
        "id": "answer",
        "method": "llm",
        "reason": "r",
        "rejected": [],
        "exactness": "tolerant",
        "fallback": {"when": "unsure", "to": "llm"},
        "work": {"purpose": "reasoning", "prompt": "Answer."},
    },
)


class Held:
    def __init__(self) -> None:
        self.requested: list[tuple[str, str]] = []

    async def held(self, tenant: str) -> frozenset[str]:
        return frozenset(a for a, _ in self.requested)

    async def request(self, tenant: str, adapter: str, actor: str) -> Any:
        self.requested.append((adapter, actor))
        return SimpleNamespace(adapter=adapter)


class NoBlocks:
    def __init__(self, *blocks: Any) -> None:
        self._blocks = blocks

    async def blocks(self, tenant: str) -> tuple[Any, ...]:
        return self._blocks


class Runs:
    """The runs the reads look up: their process version, and the person each is read by alone
    where it is one person's alone (ADR-0339), counted as the stores count them."""

    def __init__(self, **versions: str) -> None:
        self._versions = versions
        self.alone: dict[str, str] = {}

    async def count(self, tenant: str, by: Any, *, where: Any = None) -> dict[Any, int]:
        assert tuple(by) == ("id", "identity") and tuple(where["visibility"]) == ("starter",)
        return {(r, who): 1 for r, who in self.alone.items() if r in where["id"]}

    async def get(self, tenant: str, run_id: str) -> Any:
        version = self._versions.get(run_id)
        return (
            None
            if version is None
            else SimpleNamespace(process_version=version, private_to=self.alone.get(run_id))
        )


class World:
    def __init__(self, worker: FakeWorker | None = None) -> None:
        self.clock = FakeClock(AT)
        self.persistence = MemoryPersistence()
        self.ledger = ChainedLedger(MemoryLedgerStore(self.persistence), self.clock)
        self.provenance = MemoryProvenanceStore(self.persistence)
        self.pools = Pools(
            StaticWorkerPool([("worker.fake", worker or FakeWorker())]),
            StaticConnectorPool([("connector.fake", FakeConnector())]),
            StaticModelPool(
                [
                    ("model.first", ["reasoning"], FakeModel(answer="a"), "first@1"),
                    ("model.second", ["reasoning"], FakeModel(answer="b"), "second@1"),
                    ("model.third", ["summary"], FakeModel(answer="c"), "third@1"),
                ],
                {"model.first": Declared(location="eu"), "model.third": Declared()},
            ),
        )
        maturities = MemoryRepository(self.persistence, AdapterMaturity)
        self.versions = MemoryRepository(self.persistence, ProcessVersion)
        self.processes = MemoryRepository(self.persistence, Process)
        self.trials = MemoryRepository(self.persistence, TakeoverTrial)
        self.stops = Held()
        self.identity = directory((TENANT,), persistence=self.persistence, clock=self.clock)
        self.residency = TenantResidency(
            MemoryRepository(self.persistence, ResidencyRule),
            self.ledger,
            self.persistence,
            self.clock,
        )
        self.runs = Runs(**{"bill-1": "billing@1", "remind-1": "support@1"})
        self.reads = ActingReads(
            processes=self.processes,
            versions=self.versions,
            maturities=maturities,
            runs=self.runs,  # type: ignore[arg-type]
            catalogue=InstanceCatalogue(
                self.pools, CatalogMaturities(maturities, self.persistence, self.pools)
            ),
            pools=self.pools,
            residency=self.residency,
            stops=self.stops,  # type: ignore[arg-type]
            blocked=NoBlocks(),  # type: ignore[arg-type]
            identities=self.identity.directory,
            provenance=self.provenance,
            ledger=self.ledger,
            work=self.persistence,
            clock=self.clock,
            trials=self.trials,
        )

    async def registered(self, *more: dict[str, Any], support_level: int = 2) -> World:
        register = RegisterProcessVersionHandler(
            self.versions, self.persistence, self.processes, ledger=self.ledger, clock=self.clock
        )
        support = copy.deepcopy(SUPPORT)
        support["autonomy"]["level"] = support_level
        for given in (BILLING, support, *more):
            await register.execute(
                RegisterProcessVersion(bundle=instructed(given), tenant=TENANT, by="idn_a")
            )
        return self


EVERYTHING = frozenset({"billing", "support"})


async def test_the_register_lists_every_adapter_with_the_steps_it_acts_in() -> None:
    world = await World().registered()
    register = await world.reads.register(TENANT, EVERYTHING)
    by = {r.adapter: r for r in register.rows}
    assert set(by) == {
        "worker.fake",
        "connector.fake",
        "model.first",
        "model.second",
        "model.third",
    }
    fetch = by["connector.fake"]
    assert [(u.process_id, u.step_id, u.without) for u in fetch.uses] == [
        ("billing", "fetch", "breaks")
    ]
    assert "without it 1 process would break: billing" in fetch.attention
    third = by["model.third"]
    (draft,) = third.uses
    assert draft.without == "degrades" and draft.role == "support-lead"
    assert by["model.first"].uses[0].instead == "model.second"
    assert by["model.second"].uses == (), "it serves nothing while model.first is first"
    assert by["model.first"].location == "eu" and by["model.third"].location == "elsewhere"
    assert register.rows[-1].attention == (), "what needs no attention comes last"


SCRIPT = bundle(
    "script",
    {
        "id": "compute",
        "method": "worker",
        "reason": "a command needs a shell",
        "rejected": [{"method": "rule", "why": "the core runs no shell"}],
        "exactness": "tolerant",
        "fallback": {"when": "it fails", "to": "human", "role": "owner"},
        "requires": ["shell.script"],
        "work": {"task": {"goal": "run expr 6 '*' 7", "acceptance": ["it ran"]}},
    },
)


async def test_a_worker_that_cannot_be_asked_leaves_its_step_out_and_the_register_answers() -> None:
    """The api role has no cluster: the unit that would say what a launched worker offers does
    not start there, and the register still answers (#674)."""
    world = await World(worker=FakeWorker(creating_for=1_000)).registered(SCRIPT)
    register = await world.reads.register(TENANT, EVERYTHING | {"script"})
    by = {r.adapter: r for r in register.rows}
    assert by["worker.fake"].uses == ()
    assert [u.step_id for u in by["connector.fake"].uses] == ["fetch"]


async def test_the_register_says_a_process_at_level_three_is_untried_until_a_trial_passed() -> None:
    """ADR-0180 §3, UC-6.3 §2: where the register shows the level a process acts at, it says
    that no person has yet run that version by hand from its instructions."""
    world = await World().registered(support_level=3)
    first = {r.adapter: r for r in (await world.reads.register(TENANT, EVERYTHING)).rows}
    (answer,) = first["model.first"].uses
    assert answer.untried
    assert any("untried by hand: support" in a for a in first["model.first"].attention)
    assert "untried by hand: support" in first["model.first"].text
    assert not any(u.untried for u in first["connector.fake"].uses), "billing runs at level 2"
    async with world.persistence.transaction(TENANT):
        await world.trials.put(
            TENANT,
            TakeoverTrial(
                id="trl_1",
                process_id="support",
                process_version="support@1",
                role="support-lead",
                passed=True,
                at=AT,
            ),
        )
    again = {r.adapter: r for r in (await world.reads.register(TENANT, EVERYTHING)).rows}
    assert not again["model.first"].uses[0].untried
    assert not any("untried" in a for a in again["model.first"].attention)


async def test_a_process_the_reader_may_not_see_is_left_out_of_every_row() -> None:
    world = await World().registered()
    register = await world.reads.register(TENANT, frozenset({"support"}))
    assert all("billing" not in r.processes for r in register.rows)


async def test_the_stop_is_requested_by_the_person_through_the_adapter_stop() -> None:
    world = await World().registered()
    await world.reads.stop(TENANT, "connector.fake", "idn_a")
    assert world.stops.requested == [("connector.fake", "idn_a")]
    by = {r.adapter: r for r in (await world.reads.register(TENANT, EVERYTHING)).rows}
    assert by["connector.fake"].stopped


async def test_removing_an_adapter_reads_the_configuration_as_it_is_now() -> None:
    world = await World().registered()
    view = await world.reads.remove(TENANT, "connector.fake", EVERYTHING)
    assert [u.step_id for u in view.breaks] == ["fetch"]
    first = await world.reads.remove(TENANT, "model.first", EVERYTHING)
    assert [u.instead for u in first.degrades] == ["model.second"]


async def test_residency_is_held_against_the_tenant_s_rule() -> None:
    world = await World().registered()
    view = await world.reads.residency(TENANT, EVERYTHING)
    assert view.permitted == "anywhere"
    assert {r.adapter: r.residency for r in view.rows}["model.first"] == "inside"


def record(id: str, run: str, step: str, seq: int, pv: str, *reads: tuple[str, str]) -> Provenance:
    return Provenance.model_validate(
        {
            "id": id,
            "run_id": run,
            "step_id": step,
            "process_version": pv,
            "method": "rule",
            "exactness": "sourced",
            "inputs": [
                {
                    "kind": "result",
                    "run_id": r,
                    "step_id": s,
                    "digest": "sha256:" + "a" * 64,
                    "observed_at": AT,
                }
                for r, s in reads
            ],
            "outputs": [],
            "result_digest": "sha256:" + "b" * 64,
            "ledger_seq": seq,
            "recorded_at": AT,
        }
    )


async def test_a_wrong_result_is_followed_forward_across_processes_to_what_left() -> None:
    world = await World().registered()
    async with world.persistence.transaction(TENANT):
        await world.provenance.append(TENANT, record("p0", "bill-1", "fetch", 1, "billing@1"))
        await world.provenance.append(
            TENANT, record("p1", "remind-1", "answer", 2, "support@1", ("bill-1", "fetch"))
        )
    async with world.persistence.transaction(TENANT):
        await world.ledger.record(
            TENANT,
            Fact(
                kind="egress.write",
                refs=LedgerRefs(tenant=TENANT, run_id="remind-1", step_id="answer"),
            ),
        )
    view = await world.reads.wrong_result(
        TENANT, "bill-1", "fetch", EVERYTHING, reader="idn_reader"
    )
    assert view is not None
    assert [(r.run_id, r.left) for r in view.reached] == [("remind-1", ("egress.write",))]
    assert view.left == 1 and view.built_on == {"support@1": 1}
    hidden = await world.reads.wrong_result(
        TENANT, "bill-1", "fetch", frozenset({"support"}), reader="idn_reader"
    )
    assert hidden is None, "a run the reader may not see is answered as none"


async def test_the_views_act_on_nothing() -> None:
    world = await World().registered()
    async with world.persistence.transaction(TENANT):
        await world.provenance.append(TENANT, record("p0", "bill-1", "fetch", 1, "billing@1"))

    def held() -> Any:
        store = world.persistence

        def kept(by_tenant: dict[str, Any]) -> dict[str, Any]:
            return {tenant: rows for tenant, rows in by_tenant.items() if rows}

        # A read opens a tenant's empty entry; only what an entry holds counts.
        tables = {name: kept(rows) for name, rows in store._tables.items() if kept(rows)}
        return copy.deepcopy((tables, kept(store._ledger), kept(store._provenance)))

    before = held()
    await world.reads.remove(TENANT, "connector.fake", EVERYTHING)
    await world.reads.remove(TENANT, "model.first", EVERYTHING)
    await world.reads.wrong_result(TENANT, "bill-1", "fetch", EVERYTHING, reader="idn_reader")
    await world.reads.residency(TENANT, EVERYTHING)
    assert held() == before, "no view writes a record, a version, a ledger entry or provenance"
    assert world.stops.requested == [], "no view stops an adapter"


async def test_variants_read_the_projection_and_the_active_version() -> None:
    world = await World().registered()
    for kind, outcome in (("step.awaiting", "fell_back"), ("run.finished", None)):
        async with world.persistence.transaction(TENANT):
            await world.ledger.record(
                TENANT,
                Fact(
                    kind=kind,
                    refs=LedgerRefs(
                        tenant=TENANT,
                        run_id="bill-1",
                        step_id="draft" if kind == "step.awaiting" else None,
                        process_version="billing@1",
                    ),
                    outcome=outcome,
                ),
            )
    view = await world.reads.variants(TENANT, "billing")
    assert view is not None
    assert view.designed == ("fetch", "draft") and view.runs == 1
    assert view.variants[0].path == ("fell_back@draft",)
    assert await world.reads.variants(TENANT, "nothing") is None


async def test_a_run_that_is_one_persons_alone_is_no_variant_and_no_wrong_result() -> None:
    """A run of a version whose runs are each their starter's alone is counted for nobody and
    named as nobody's example; its wrong result is read by its starter alone (ADR-0339)."""
    world = await World().registered()
    for run_id in ("bill-1", "bill-2"):
        async with world.persistence.transaction(TENANT):
            await world.ledger.record(
                TENANT,
                Fact(
                    kind="run.finished",
                    refs=LedgerRefs(tenant=TENANT, run_id=run_id, process_version="billing@1"),
                ),
            )
    world.runs.alone["bill-2"] = "idn_ada"
    view = await world.reads.variants(TENANT, "billing")
    assert view is not None and view.runs == 1
    assert "bill-2" not in view.model_dump_json()
    world.runs.alone["bill-1"] = "idn_ada"
    async with world.persistence.transaction(TENANT):
        await world.provenance.append(TENANT, record("p0", "bill-1", "fetch", 1, "billing@1"))
    mine = await world.reads.wrong_result(TENANT, "bill-1", "fetch", EVERYTHING, reader="idn_ada")
    assert mine is not None
    theirs = await world.reads.wrong_result(
        TENANT, "bill-1", "fetch", EVERYTHING, reader="idn_admin"
    )
    assert theirs is None, "another person's run, answered as one that does not exist"

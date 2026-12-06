"""The HTTP surface over memory adapters and a scripted connector, driven in-process."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest
from fakes import FakeClock, FakeIdentifiers, FakeWorker
from fakes.identity import Directory, FakeReplies, directory
from fakes.maturity import VERIFIED
from fakes.owner_channel import RecordingDeliveries

from taktus.adapters.driven.connectors.pool import StaticConnectorPool
from taktus.adapters.driven.memory import (
    MemoryLedgerStore,
    MemoryObjectStore,
    MemoryPersistence,
    MemoryProvenanceStore,
    MemoryRepository,
    MemoryTraceStore,
)
from taktus.adapters.driven.memory.queue import MemoryQueue
from taktus.adapters.driven.telemetry import NoTelemetry
from taktus.adapters.driven.workers.pool import StaticWorkerPool
from taktus.adapters.driving.rest import build_app
from taktus.adapters.driving.rest.wiring import ProposalActs
from taktus.components.accounting.application.service import SpendHandler
from taktus.components.catalog.application.service import AgentCatalog
from taktus.components.catalog.domain.model import AgentCore, RoleProfile
from taktus.components.command.application.service import (
    CommissionPlanHandler,
    CompleteIntakeHandler,
    ReceiveIntakeHandler,
)
from taktus.components.command.application.service.coach import Coach
from taktus.components.command.application.service.conversations import Conversations
from taktus.components.command.application.service.sessions import Sessions
from taktus.components.command.domain.model import IntakeEvent
from taktus.components.command.domain.model.conversation import Conversation
from taktus.components.decision.application.query import DecisionQueries
from taktus.components.decision.application.service import (
    AnswerRequestHandler,
    ConfirmRequestHandler,
)
from taktus.components.decision.domain.model import Request
from taktus.components.governance.application.service import Corrections, TenantOrgUnits
from taktus.components.governance.domain.model import Incident
from taktus.components.identity.application.service import IdentityDirectory, TenantRegistry
from taktus.components.identity.application.service.structure import OrganisationStructure
from taktus.components.ledger.application.service import ChainedLedger
from taktus.components.process.application.service.proposals import Proposals
from taktus.components.process.application.service.streams import ValueStreams
from taktus.components.process.application.service.takeover import TakeoverTrials
from taktus.components.process.domain.model import (
    Process,
    ProcessVersion,
    Proposal,
    TakeoverTrial,
    ValueStream,
)
from taktus.components.process.domain.model.chain import ChainRun, DeclaredChain
from taktus.components.reporting.application.query import LevelQueries, ReportQueries
from taktus.components.reporting.application.service import (
    Alerted,
    AnswerInChannelHandler,
    BackupWatched,
    FindingsIntake,
    LiveChanges,
    ProductFindings,
    StepQueries,
    StepTraces,
)
from taktus.components.reporting.domain.model import BackupState, Corridor, Judged
from taktus.components.run.application.query.blocked_time import BlockedTime
from taktus.components.run.application.service import HandBack, RunEngine, SteerStep, TakeOver
from taktus.components.run.domain.model import Run, RunError, UnknownTakeover
from taktus.composition.agent_surface import AgentSurface
from taktus.composition.building import BuildActs
from taktus.composition.chains import ChainRuns
from taktus.composition.conversation import ConversationActs
from taktus.composition.decisions import DecisionWiring, decision_wiring
from taktus.composition.levels import RepositoryLevelRecords
from taktus.composition.live import LiveHub, LiveOptions, Records, state_of
from taktus.composition.owner_channel import KnownSecrets, OwnerChannelWiring, owner_channel_wiring
from taktus.composition.planning import PlanActs
from taktus.composition.process_proposals import ProcessProposals
from taktus.composition.profiles import RoleProfiles
from taktus.composition.reports import ReadingWiring, reading_wiring
from taktus.composition.streams import StreamReads
from taktus.composition.workspace import Workspace, workspace_of
from taktus.ports.configuration import Secret
from taktus.ports.connector import (
    ConnectorError,
    Delivery,
    Intake,
    IntakeConnector,
    IntakeResult,
    Refusal,
)
from taktus.ports.ledger import Fact
from taktus.ports.persistence import Queried, Repository, Stored, UnitOfWork
from taktus.ports.worker import ComputeLimit, Limits
from taktus.shared.v1 import Command, ExactnessClass, LedgerRefs, Method, Plan, Step

TENANT = "default"
OTHER = "other"
"""A second tenant the instance serves: what a reader of `TENANT` must never see."""


@dataclass
class ScriptedConnector(IntakeConnector):
    """Answers what it is told to; records what it was handed."""

    answer: IntakeResult | Exception
    deliveries: list[Delivery] = field(default_factory=list)

    async def intake(self, delivery: Delivery) -> IntakeResult:
        self.deliveries.append(delivery)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


ACCEPTED = IntakeResult(
    accepted=Intake.model_validate(
        {
            "event_id": "dlv_1",
            "event": "issue_comment.created",
            "channel": "channel.repo",
            "sender": {"account": "100200", "kind": "person"},
            "intent": {"raw": "@taktus turn this into a pull request"},
            "context": {"repository": "acme/taktus", "issue": "412"},
            "reply_to": {"channel": "channel.repo", "address": "acme/taktus#412", "thread": "9"},
            "occurred_at": "2026-09-16T08:15:00Z",
        }
    )
)


def refused(reason: str, detail: str = "as scripted") -> IntakeResult:
    return IntakeResult(refused=Refusal.model_validate({"reason": reason, "detail": detail}))


@dataclass
class FakeOperation:
    """What keeps the operation running, as each component would hand it over; a test sets the
    records it reads, per tenant. What the components compute is held by their own tests."""

    incidents_of: dict[str, list[Incident]] = field(default_factory=dict)
    alerts_of: dict[str, list[Alerted]] = field(default_factory=dict)
    backup_of: dict[str, BackupWatched] = field(default_factory=dict)
    signals_of: dict[str, list[tuple[Corridor, Judged]]] = field(default_factory=dict)

    async def incidents(self, tenant: str) -> Sequence[Incident]:
        return self.incidents_of.get(tenant, [])

    async def alerts(self, tenant: str) -> Sequence[Alerted]:
        return self.alerts_of.get(tenant, [])

    async def backup(self, tenant: str) -> BackupWatched:
        return self.backup_of.get(
            tenant,
            BackupWatched(state=BackupState(watched_since=None), next_due=None, alert=None),
        )

    async def signals(self, tenant: str) -> Sequence[tuple[Corridor, Judged]]:
        return self.signals_of.get(tenant, [])


@dataclass
class FakeTakeovers:
    """The engine's take-over as the HTTP surface sees it: what it was asked, and what it
    answers. What the engine does is held by `tests/components/run/test_takeover.py`."""

    asked: list[TakeOver] = field(default_factory=list)
    handed: list[HandBack] = field(default_factory=list)
    steered: list[SteerStep] = field(default_factory=list)
    refusal: RunError | None = None
    states: dict[str, Any] = field(default_factory=dict)
    runs: Repository[Run] | None = None
    work: UnitOfWork | None = None

    async def take_over(self, command: TakeOver) -> str:
        if self.refusal is not None:
            raise self.refusal
        self.asked.append(command)
        return f"tko_{len(self.asked)}"

    async def takeover_state(self, tenant: str, run_id: str, takeover: str) -> Any:
        if takeover not in self.states:
            raise UnknownTakeover(f"no step of run {run_id!r} is held under {takeover!r}")
        return self.states[takeover]

    async def hand_back(self, command: HandBack) -> Run:
        if self.refusal is not None:
            raise self.refusal
        self.handed.append(command)
        assert self.runs is not None and self.work is not None
        async with self.work.transaction(command.tenant):
            run = await self.runs.get(command.tenant, command.run_id)
        assert run is not None
        return run

    async def steer(self, command: SteerStep) -> str:
        if self.refusal is not None:
            raise self.refusal
        self.steered.append(command)
        return f"msg_{len(self.steered):04d}"


@dataclass
class Services:
    persistence: MemoryPersistence
    runs: Queried[Run]
    ledger: ChainedLedger
    events: Repository[IntakeEvent]
    intake: ReceiveIntakeHandler
    connector: ScriptedConnector
    clock: FakeClock
    complete_intake: CompleteIntakeHandler
    identity: Directory
    replies: FakeReplies
    decisions: DecisionWiring
    owner: OwnerChannelWiring
    """The owner-facing channel, delivering into `deliveries` (ADR-0045)."""
    deliveries: RecordingDeliveries
    changes: LiveHub
    """The streams of changes, fed from the memory ledger at short intervals (ADR-0055)."""
    continued: list[tuple[str, str, str]] = field(default_factory=list)
    """The runs handed on after a decision took effect: tenant, run, actor."""
    roles: Sequence[str] = ("api", "runner")
    leading: bool = False
    not_ready_reason: str | None = None
    ids: FakeIdentifiers = field(default_factory=FakeIdentifiers)
    administration_key: Secret | None = None
    """The instance's administration key; None: the administration of tenants is off."""
    acts: ProposalActs | None = None
    chosen: Any = None
    """The gallery (ADR-0136); a test that reaches it sets it. What it does is held by
    `tests/composition/test_gallery.py`."""
    views: Any = None
    """The register, the dependencies and the variants (ADR-0147); a test that reaches them
    sets them. What they gather is held by `tests/composition/test_acting.py`."""
    evaluated: Any = None
    stages: Any = None
    """A tenant's introduction in stages (ADR-0191); a test that reaches it sets it. What it
    computes is held by `tests/governance/test_stages.py`."""
    """A process's evaluations and its proposed cases (ADR-0134); a test that reaches them sets
    them. What they do is held by `tests/composition/test_evaluations.py`."""
    """The acts on a proposal; a test that reaches them sets them. What they do is held by
    `tests/composition/test_proposals.py`."""
    findings_intake: FindingsIntake | None = None
    """The intake of other instances' findings; None: not open (ADR-0118)."""
    findings: ProductFindings | None = None
    """The instance's own product findings; None: the wiring records none (ADR-0122)."""
    operation: FakeOperation = field(default_factory=FakeOperation)
    """Incidents, alerts, the backup and the signals (ADR-0121)."""
    takeovers: FakeTakeovers = field(default_factory=FakeTakeovers)
    """A running step taken over and handed back (ADR-0128)."""
    queue: MemoryQueue | None = None
    """The queue a process started from the MCP surface is submitted to (ADR-0131)."""
    objects: MemoryObjectStore = field(default_factory=MemoryObjectStore)
    """The object store the spend reads budget statements from (ADR-0148)."""
    tried: Any = None
    """The model trials (ADR-0149); a test that reaches them sets them. What they do is held by
    `tests/composition/test_trials.py`."""
    asking: Any = None
    """The request path an accepted process proposal is handed to (ADR-0251 §1); None: this
    instance has none, and accepting is refused."""
    built_agent: AgentSurface | None = None
    built_engine: RunEngine | None = None
    """The run engine a person's answer to a waiting step goes through (ADR-0039 as amended)."""
    built_talking: ConversationActs | None = None
    """Taktus's own conversation with a process named; None: the one `talking` builds, which
    names none."""
    built_chains: ChainRuns | None = None
    """The chains across domains over this world's stores and a real run engine (ADR-0301)."""
    built_workspace: Workspace | None = None
    built_agents: AgentCatalog | None = None
    """The catalogue an agent drafted in the plan dialogue is registered in (ADR-0292)."""
    requested: Any = None
    """The data-protection requests (ADR-0176); a test that reaches them sets them. What they
    find and erase is held by `tests/composition/test_subjects.py`."""
    evidenced: Any = None
    exported: Any = None
    """A tenant's export and import (ADR-0221); None, as where the state is files. What they
    write and check is held by `tests/integration/test_tenant_export.py`."""
    """The processing evidence (ADR-0176 §8); a test that reaches it sets it."""

    @property
    def agent(self) -> AgentSurface:
        """The MCP surface's acts, over this world's stores and a real run engine (ADR-0131)."""
        if self.built_agent is None:
            self.queue = MemoryQueue(self.persistence, self.clock, lease_seconds=60)
            engine = RunEngine(
                maturities=VERIFIED,
                runs=self.runs,
                work=self.persistence,
                objects=MemoryObjectStore(),
                ledger=self.ledger,
                provenance=MemoryProvenanceStore(self.persistence),
                workers=StaticWorkerPool([("worker.fake", FakeWorker())]),
                clock=self.clock,
                ids=self.ids,
                telemetry=NoTelemetry(),
                queue=self.queue,
                connectors=StaticConnectorPool([]),
            )
            self.built_agent = AgentSurface(
                processes=MemoryRepository(self.persistence, Process),
                versions=MemoryRepository(self.persistence, ProcessVersion),
                commission=CommissionPlanHandler(
                    MemoryRepository(self.persistence, Command),
                    MemoryRepository(self.persistence, Plan),
                    self.persistence,
                    self.clock,
                    self.ids,
                ),
                engine=engine,
                ledger=self.ledger,
                work=self.persistence,
                clock=self.clock,
                ids=self.ids,
            )
        return self.built_agent

    @property
    def step_answers(self) -> RunEngine:
        """A person's answer to a waiting step, through a real run engine over this world's
        stores, handing the run to a runner through `queue` (ADR-0039 as amended)."""
        if self.built_engine is None:
            if self.queue is None:
                self.queue = MemoryQueue(self.persistence, self.clock, lease_seconds=60)
            self.built_engine = RunEngine(
                maturities=VERIFIED,
                runs=self.runs,
                work=self.persistence,
                objects=self.objects,
                ledger=self.ledger,
                provenance=MemoryProvenanceStore(self.persistence),
                workers=StaticWorkerPool([("worker.fake", FakeWorker())]),
                clock=self.clock,
                ids=self.ids,
                telemetry=NoTelemetry(),
                queue=self.queue,
                connectors=StaticConnectorPool([]),
            )
        return self.built_engine

    @property
    def chains(self) -> ChainRuns:
        """End-to-end chains over this world's stores and a real run engine (ADR-0301)."""
        if self.built_chains is None:
            engine = RunEngine(
                maturities=VERIFIED,
                runs=self.runs,
                work=self.persistence,
                objects=self.objects,
                ledger=self.ledger,
                provenance=MemoryProvenanceStore(self.persistence),
                workers=StaticWorkerPool([]),
                clock=self.clock,
                ids=self.ids,
                telemetry=NoTelemetry(),
                connectors=StaticConnectorPool([]),
            )
            self.built_chains = ChainRuns(
                engine=engine,
                versions=MemoryRepository(self.persistence, ProcessVersion),
                objects=self.objects,
                ledger=self.ledger,
                work=self.persistence,
                clock=self.clock,
                runs=self.runs,
                declared=MemoryRepository(self.persistence, DeclaredChain),
                chain_runs=MemoryRepository(self.persistence, ChainRun),
            )
        return self.built_chains

    @property
    def conversations(self) -> Conversations:
        """A person's conversation and the acts read back in it, over this world's stores."""
        return Conversations(
            MemoryRepository(self.persistence, Conversation),
            self.ledger,
            self.persistence,
            self.clock,
            self.ids,
        )

    @property
    def building(self) -> BuildActs:
        """The acts of building, over this world's stores (ADR-0324). The acts on a proposal
        are the ones the test sets, or none."""
        return BuildActs(
            planning=self.planning,
            proposals=self.proposals,
            acts=self.acts,
            agent=self.agent,
            conversations=self.conversations,
        )

    @property
    def talking(self) -> ConversationActs:
        """Taktus's own conversation, over this world's stores; no conversation process is
        named, so a turn is refused (ADR-0325). `tests/composition/test_conversation.py` runs
        one end to end. A test that names a process sets `built_talking`."""
        if self.built_talking is not None:
            return self.built_talking
        return ConversationActs(
            conversations=self.conversations,
            building=self.building,
            agent=self.agent,
            identities=self.identities,
            runs=self.runs,
            work=self.persistence,
            process=None,
        )

    @property
    def streams(self) -> StreamReads:
        """The organisation as value streams, over this world's stores (ADR-0159)."""
        return StreamReads(
            streams=ValueStreams(
                MemoryRepository(self.persistence, ValueStream),
                MemoryRepository(self.persistence, Process),
                self.persistence,
                self.ledger,
                self.clock,
            ),
            processes=MemoryRepository(self.persistence, Process),
            versions=MemoryRepository(self.persistence, ProcessVersion),
            runs=self.runs,
            blocked=BlockedTime(self.ledger, self.objects, self.persistence, self.runs),
            identities=self.identities,
            work=self.persistence,
            clock=self.clock,
        )

    @property
    def profiles(self) -> RoleProfiles:
        """A role's profile, over this world's stores (ADR-0167)."""
        return RoleProfiles(
            processes=MemoryRepository(self.persistence, Process),
            versions=MemoryRepository(self.persistence, ProcessVersion),
            streams=ValueStreams(
                MemoryRepository(self.persistence, ValueStream),
                MemoryRepository(self.persistence, Process),
                self.persistence,
                self.ledger,
                self.clock,
            ),
            anchors=self.decisions.anchors,
            requests=MemoryRepository(self.persistence, Request),
            runs=self.runs,
            blocked=BlockedTime(self.ledger, self.objects, self.persistence, self.runs),
            identities=self.identities,
            work=self.persistence,
            clock=self.clock,
        )

    @property
    def work(self) -> UnitOfWork:
        return self.persistence

    @property
    def corrections(self) -> Corrections:
        return self.decisions.corrections

    @property
    def identities(self) -> IdentityDirectory:
        return self.identity.directory

    @property
    def workspace(self) -> Workspace:
        """The plan dialogue, the coach, the structure and its sessions, over this world's
        stores (ADR-0279)."""
        if self.built_workspace is None:
            assert self.identity.structure is not None

            def of[T: Stored](kind: type[T]) -> Repository[T]:
                return MemoryRepository(self.persistence, kind)

            self.built_agents = AgentCatalog(
                of(AgentCore), of(RoleProfile), self.persistence, self.ledger, self.clock
            )
            self.built_workspace = workspace_of(
                of,
                self.persistence,
                self.ledger,
                self.clock,
                self.ids,
                self.identity.structure,
                agents=self.built_agents,
                identities=self.identity.directory,
            )
        return self.built_workspace

    @property
    def planning(self) -> PlanActs:
        return self.workspace.planning

    @property
    def coach(self) -> Coach:
        return self.workspace.coach

    @property
    def structure(self) -> OrganisationStructure:
        return self.workspace.structure

    @property
    def sessions(self) -> Sessions:
        return self.workspace.sessions

    @property
    def org_units(self) -> TenantOrgUnits:
        return self.decisions.org_units

    @property
    def tenants(self) -> TenantRegistry:
        """The instance's registry: `TENANT` and `OTHER`, the same the directory serves."""
        return self.identity.tenants

    async def linked(self, name: str = "idn_ada", account: str = "100200") -> str:
        """The person links the account with a code from their Taktus account; their key."""
        who, key = await self.identity.person(TENANT, name)
        code = await self.identity.code(who)
        assert (await self.identities.unknown_sender("channel.repo", account, code)).linked
        return key

    @property
    def decision_queries(self) -> DecisionQueries:
        return self.decisions.queries

    @property
    def owner_reports(self) -> ReportQueries:
        return self.owner.queries

    @property
    def answer_report(self) -> AnswerInChannelHandler:
        return self.owner.answering

    @property
    def levels(self) -> LevelQueries:
        return LevelQueries(
            RepositoryLevelRecords(
                self.persistence,
                self.runs,
                MemoryRepository(self.persistence, Process),
                MemoryRepository(self.persistence, ProcessVersion),
                MemoryProvenanceStore(self.persistence),
                MemoryRepository(self.persistence, Request),
                MemoryRepository(self.persistence, TakeoverTrial),
            )
        )

    @property
    def reading(self) -> ReadingWiring:
        """Views, the export, reports, explanations, value and the own view (ADR-0241..0245),
        over this world's stores; a report is said into `deliveries`."""
        return reading_wiring(
            lambda kind: MemoryRepository(self.persistence, kind),
            ledger=self.ledger,
            provenance=MemoryProvenanceStore(self.persistence),
            spend=self.spend,
            blocked=BlockedTime(self.ledger, self.objects, self.persistence, self.runs),
            identities=self.identities,
            levels=self.levels,
            deliveries=self.deliveries,
            work=self.persistence,
            clock=self.clock,
            identifiers=self.ids,
        )

    @property
    def takeover_instructions(self) -> TakeoverTrials:
        """The takeover instructions and their trials, over this world's stores (ADR-0180)."""
        return TakeoverTrials(
            MemoryRepository(self.persistence, Process),
            MemoryRepository(self.persistence, ProcessVersion),
            MemoryRepository(self.persistence, TakeoverTrial),
            ledger=self.ledger,
            work=self.persistence,
            clock=self.clock,
            identifiers=self.ids,
        )

    @property
    def traces(self) -> StepTraces:
        """The trace inside a step, over this world's stores (ADR-0135)."""
        return StepTraces(
            records=self.levels.records,
            traces=MemoryTraceStore(self.persistence),
            work=self.persistence,
            ledger=self.ledger,
            clock=self.clock,
        )

    @property
    def queries(self) -> StepQueries:
        """The queries a step sent, over this world's stores (ADR-0262 §3)."""
        return StepQueries(
            records=self.levels.records,
            ledger=self.ledger,
            objects=self.objects,
            work=self.persistence,
        )

    @property
    def connection_grants(self) -> Any:
        """Writing on a connection, granted by a person (ADR-0262 §2)."""
        return self.decisions.connections

    @property
    def answer_decision(self) -> AnswerRequestHandler:
        return self.decisions.answer

    @property
    def confirm_decision(self) -> ConfirmRequestHandler:
        return self.decisions.confirm

    @property
    def proposal_acts(self) -> ProposalActs:
        assert self.acts is not None, "this test sets the acts it reaches"
        return self.acts

    @property
    def evaluations(self) -> Any:
        assert self.evaluated is not None, "this test sets the evaluations it reaches"
        return self.evaluated

    @property
    def acting(self) -> Any:
        assert self.views is not None, "this test sets the views it reaches"
        return self.views

    @property
    def spend(self) -> SpendHandler:
        """Where a run and a process spend, over this world's ledger (ADR-0148)."""
        return SpendHandler(self.ledger, self.objects, self.persistence)

    @property
    def trials(self) -> Any:
        assert self.tried is not None, "this test sets the trials it reaches"
        return self.tried

    @property
    def subject_requests(self) -> Any:
        assert self.requested is not None, "this test sets the requests it reaches"
        return self.requested

    @property
    def tenant_exports(self) -> Any:
        return self.exported

    @property
    def processing_evidence(self) -> Any:
        assert self.evidenced is not None, "this test sets the evidence it reaches"
        return self.evidenced

    @property
    def gallery(self) -> Any:
        assert self.chosen is not None, "this test sets the gallery it reaches"
        return self.chosen

    @property
    def process_proposals(self) -> ProcessProposals:
        """The processes Taktus proposes, over this world's ledger and runs (ADR-0270)."""
        return ProcessProposals(
            ledger=self.ledger,
            runs=self.runs,
            versions=MemoryRepository(self.persistence, ProcessVersion),
            objects=self.objects,
            work=self.persistence,
            clock=self.clock,
            asking=self.asking,
        )

    @property
    def proposals(self) -> Proposals:
        # One store per test world: the persistence keeps the proposals across calls.
        return Proposals(
            MemoryRepository(self.persistence, ProcessVersion),
            MemoryRepository(self.persistence, Process),
            MemoryRepository(self.persistence, Proposal),
            self.persistence,
            self.clock,
            self.ids,
        )

    async def decided(
        self, tenant: str, run_id: str, actor: str, request_id: str | None = None
    ) -> None:
        self.continued.append((tenant, run_id, actor))

    async def ready(self) -> str | None:
        return self.not_ready_reason


def services(connector: ScriptedConnector | None = None) -> Services:
    persistence = MemoryPersistence()
    clock = FakeClock()
    scripted = connector or ScriptedConnector(ACCEPTED)
    events: Repository[IntakeEvent] = MemoryRepository(persistence, IntakeEvent)
    identity = directory((TENANT, OTHER), persistence=persistence, clock=clock, structured=True)
    replies = FakeReplies()

    def of(kind: Any) -> Any:
        return MemoryRepository(persistence, kind)

    decisions = decision_wiring(of, persistence, identity.ledger, clock, identity.directory)
    deliveries = RecordingDeliveries()
    runs: Queried[Run] = MemoryRepository(persistence, Run)
    owner = owner_channel_wiring(
        of,
        persistence,
        identity.ledger,
        clock,
        _NoConnectors(),
        decisions.answer,
        decisions.confirm,
        KnownSecrets(()),
        deliveries=deliveries,
        levels=LevelQueries(
            RepositoryLevelRecords(
                persistence,
                runs,
                of(Process),
                of(ProcessVersion),
                MemoryProvenanceStore(persistence),
                of(Request),
            )
        ),
    )
    decisions.requests.report_to(owner.decision_raised)
    return Services(
        takeovers=FakeTakeovers(runs=runs, work=persistence),
        persistence=persistence,
        runs=runs,
        ledger=identity.ledger,
        events=events,
        intake=ReceiveIntakeHandler(
            {"channel.repo": scripted},
            events,
            persistence,
            identity.directory,
            replies=replies,
            answers=owner.answers,
        ),
        connector=scripted,
        clock=clock,
        complete_intake=CompleteIntakeHandler(
            events,
            MemoryRepository(persistence, Command),
            identity.directory,
            persistence,
            clock,
            FakeIdentifiers(),
        ),
        identity=identity,
        replies=replies,
        decisions=decisions,
        owner=owner,
        deliveries=deliveries,
        changes=LiveHub(
            LiveChanges(Records(persistence, MemoryLedgerStore(persistence), runs), state_of),
            None,
            NoTelemetry(),
            clock,
            LIVE,
        ),
    )


LIVE = LiveOptions(max_streams=2, poll_seconds=0.05, batch_seconds=0.01, heartbeat_seconds=0.05)


class _NoConnectors:
    async def resolve(self, capability: str) -> None:
        return None


async def a_run(given: Services, run_id: str = "run_1", tenant: str = TENANT) -> Run:
    """One run stored with one ledger entry about it, as the engine would leave them."""
    clock = given.clock
    run = Run(
        id=run_id,
        plan_id="pln_1",
        process_version="p@1",
        tenant=tenant,
        identity="idn_t",
        autonomy_level=2,
        budget=Limits(compute=ComputeLimit(seconds=10, resource_class="cpu.small")),
        steps=(
            Step(
                id="a",
                method=Method.RULE,
                reason="r",
                rejected=(),
                exactness=ExactnessClass.EXACT,
            ),
        ),
        work={"a": {"rule": "constant", "value": 1}},
        created_at=clock.now(),
        updated_at=clock.now(),
    )
    async with given.persistence.transaction(tenant):
        await given.runs.put(tenant, run)
        await given.ledger.record(
            tenant,
            Fact(
                kind="run.created",
                refs=LedgerRefs(
                    tenant=tenant, plan_id="pln_1", process_version="p@1", run_id=run_id
                ),
            ),
        )
    return run


@pytest.fixture(params=["/", "/taktus/instance-a"], ids=["root", "prefixed"])
def prefix(request: pytest.FixtureRequest) -> str:
    """Every test runs under the root and under a two-segment prefix."""
    chosen: str = request.param
    return chosen


@pytest.fixture
async def client(prefix: str) -> AsyncIterator[tuple[httpx.AsyncClient, Services, str]]:
    given = services()
    app = build_app(given, prefix=prefix)
    base = "" if prefix == "/" else prefix
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://taktus.test"
    ) as http:
        yield http, given, base


type Json = dict[str, Any]
__all__ = ["ConnectorError"]

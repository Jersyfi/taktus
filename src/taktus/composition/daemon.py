"""`taktusd`: Taktus as a service. One image, the roles `TAKTUS_ROLES` names, one process.

Startup, in order: read and validate the settings (a wrong one is one sentence on stderr and
exit code 2); log the effective configuration with every secret masked; connect to the
database and — with `TAKTUS_MIGRATE_ON_START` — bring it to the current schema; refuse to serve
against a schema outside the range this build runs against (ADR-0093 §2; exit code 3: silent
drift is worse than a refusal); wire the adapters to the ports, once, here; start the roles.

Shutdown, on SIGTERM or SIGINT: stop accepting work; let every running step reach its boundary
— up to the hard ceiling `TAKTUS_SHUTDOWN_CEILING_SECONDS`, after which the process exits and
the run is recovered by the next runner from its last persisted boundary; release the claims;
exit 0. That is ADR-0013 A and ADR-0005 in operation, and `tests/integration/test_daemon_*`
proves it with a real signal.
"""

from __future__ import annotations

import asyncio
import gc
import os
import signal
import socket
import sys
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

import structlog
import uvicorn
from sqlalchemy.exc import DBAPIError

from taktus.adapters.driven.clock import SystemClock, SystemIdentifiers, SystemRandomness
from taktus.adapters.driven.configuration import EnvironmentConfiguration
from taktus.adapters.driven.connectors.loopback import ADAPTER as LOOPBACK
from taktus.adapters.driven.connectors.loopback import LoopbackConnector
from taktus.adapters.driven.connectors.mcp import McpIntakeConnector
from taktus.adapters.driven.connectors.pool import StaticConnectorPool
from taktus.adapters.driven.models.pool import StaticModelPool
from taktus.adapters.driven.platform import HostPlatform
from taktus.adapters.driven.postgres import (
    PostgresBackupLog,
    PostgresClaims,
    PostgresCredentialIndex,
    PostgresLeadership,
    PostgresLedgerSignal,
    PostgresLedgerStore,
    PostgresOrgUnitSpends,
    PostgresOutbox,
    PostgresPersistence,
    PostgresProjectionStore,
    PostgresProvenanceStore,
    PostgresQueue,
    PostgresRelay,
    PostgresRepository,
    PostgresStarterMarks,
    PostgresTenantArchive,
    PostgresTenantStore,
    PostgresTraceStore,
    SchemaOutOfDate,
    check_schema,
    upgrade,
)
from taktus.adapters.driven.postgres.url import described
from taktus.adapters.driven.telemetry.masking import MaskingPolicy
from taktus.adapters.driven.workers.pool import StaticWorkerPool
from taktus.adapters.driving.rest import build_app
from taktus.adapters.driving.rest.relay import ConnectedHost
from taktus.components.accounting.application.service import (
    CostOfRunHandler,
    SpendHandler,
    TrialReports,
)
from taktus.components.catalog.application.service import (
    AgentCatalog,
    RecordRemovalResultHandler,
    RunConformanceHandler,
    SkillCatalog,
)
from taktus.components.catalog.domain.model import (
    AdapterMaturity,
    AgentCore,
    CatalogueInstallation,
    RoleProfile,
    SkillOwnership,
    SkillPolicy,
    SkillVersion,
)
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
from taktus.components.governance.application.service import (
    ConnectionGrants,
    Corrections,
    Drifts,
    ExpectedRuns,
    ReportCapacity,
    ReportCapacityHandler,
    ResultDefects,
    Stages,
    SubjectRequests,
    TenantOrgUnits,
)
from taktus.components.governance.application.service.removal_broke import RemovalBroke
from taktus.components.governance.application.service.stop_incidents import StopIncidents
from taktus.components.governance.domain.model import (
    AnchorConfiguration,
    Incident,
    SubjectRequest,
    WatchConfiguration,
)
from taktus.components.governance.domain.model.domains import Domain
from taktus.components.identity.application.service import IdentityDirectory, TenantRegistry
from taktus.components.identity.application.service.structure import OrganisationStructure
from taktus.components.identity.domain.model import (
    BrowserSession,
    ChannelLink,
    Identity,
    LinkCode,
    RoleRights,
)
from taktus.components.knowledge.domain.model import KnowledgeEntry
from taktus.components.ledger.application.service import ChainedLedger
from taktus.components.process.application.service.expectations import ExpectationsHandler
from taktus.components.process.application.service.proposals import Proposals
from taktus.components.process.application.service.reactions import ReactionsHandler
from taktus.components.process.application.service.register_version import (
    RegisterProcessVersionHandler,
)
from taktus.components.process.application.service.streams import ValueStreams
from taktus.components.process.application.service.takeover import TakeoverTrials
from taktus.components.process.application.service.triggers import TriggersHandler
from taktus.components.process.domain.model import (
    CorrectedCase,
    Evaluation,
    Process,
    ProcessVersion,
    Proposal,
    TakeoverTrial,
    TriggerState,
    ValueStream,
)
from taktus.components.process.domain.model.chain import ChainRun, DeclaredChain
from taktus.components.reporting.application.query import LevelQueries, ReportQueries
from taktus.components.reporting.application.service import (
    Alerts,
    AnswerInChannelHandler,
    BrokenInterfaces,
    FindingsIntake,
    Kept,
    LiveChanges,
    ProductFindings,
    SignalWatch,
    StepQueries,
    StepTraces,
)
from taktus.components.reporting.domain.model import OwnerChannel, PendingAct
from taktus.components.run.application.query import (
    BlockedTime,
    ProvenanceQuery,
    RecordedResponses,
)
from taktus.components.run.application.service import (
    DecideSteps,
    EngineOptions,
    MoveError,
    RunEngine,
    Runner,
    RunnerOptions,
)
from taktus.components.run.application.service.stops import Stops
from taktus.components.run.domain.model import AdapterStop, Run, RunSteering
from taktus.components.value.application.query import CorrectionRates
from taktus.composition import roles
from taktus.composition.acting import ActingReads
from taktus.composition.agent_surface import AgentSurface
from taktus.composition.agents import SharedAgents
from taktus.composition.alerts import alerts, alerts_tick, say_who_hears
from taktus.composition.anchors import anchors_tick
from taktus.composition.assistants import Assistants
from taktus.composition.building import BuildActs
from taktus.composition.capacity import capacity_report, capacity_tick, rules_of
from taktus.composition.case_spend import InstanceSpend
from taktus.composition.catalogue_in_channel import CatalogueInChannel
from taktus.composition.chains import ChainRuns, chains_tick
from taktus.composition.change_in_channel import ChangeInChannel
from taktus.composition.conformance import InstanceSuites, worker_suites
from taktus.composition.contents import StepContents
from taktus.composition.control import TaskControl
from taktus.composition.conversation import ConversationActs, ConversationInChat
from taktus.composition.deadlines import Deadlines
from taktus.composition.decisions import DecisionWiring, decision_wiring
from taktus.composition.defects import (
    DefectWatch,
    IncidentDelivery,
    IncidentReports,
    RecheckWatch,
    Remedies,
    defects_tick,
)
from taktus.composition.escalations import EscalationWatch, escalations_tick
from taktus.composition.evaluation_platform import EvaluationPlatform, platform_tick
from taktus.composition.evaluations import Evaluations, evaluations_tick, outward_by
from taktus.composition.execution import (
    connector_pool,
    memory_demand,
    model_pool,
    open_workers,
    service_hosts,
    telemetry_of,
    unit_environments,
)
from taktus.composition.expected_runs import ExpectedRunsWatch, expected_runs_tick
from taktus.composition.findings import (
    RunBlocks,
    RunContent,
    findings_tick,
    intake_of,
    sending_of,
)
from taktus.composition.gallery import Gallery
from taktus.composition.guides import InstanceGuides, served_directory
from taktus.composition.interfaces import broken_interfaces, interfaces_tick
from taktus.composition.key_checks import PendingKeyChecks, sweep_tick
from taktus.composition.knowledge import IndexedCitations
from taktus.composition.ledger_signal import LedgerSignal, ledger_signal_tick
from taktus.composition.levels import (
    RepositoryLevelRecords,
    VersionStatements,
    VersionVisibilities,
    conversation_processes,
    hold_conversations,
)
from taktus.composition.live import LiveHub, LiveOptions, Records, run_listener, state_of
from taktus.composition.logging import configure, log_effective_configuration
from taktus.composition.loopback import Loopback, Pools
from taktus.composition.maturation import InstanceMaturation, RepositoryScores, maturation_wiring
from taktus.composition.maturity import CatalogMaturities, InstanceCatalogue
from taktus.composition.moves import MethodMoves
from taktus.composition.objectives import ObjectivesWatch, objectives_tick
from taktus.composition.objects import object_store_of
from taktus.composition.operation import OperationRecords
from taktus.composition.org_units import OrgUnitsOfTheRun
from taktus.composition.owner_channel import (
    OwnerChannelWiring,
    known_secrets,
    owner_channel_wiring,
)
from taktus.composition.participants import ParticipantAnswers
from taktus.composition.partner_exchange import (
    ContractControl,
    ContractWatch,
    contracts_tick,
)
from taktus.composition.personal import ConfiguredPersonalCredentials
from taktus.composition.planning import PlanActs
from taktus.composition.process_proposals import ProcessProposals
from taktus.composition.profiles import RoleProfiles
from taktus.composition.proposals import InstanceChanges, ProposalActs
from taktus.composition.reactions import Reactions, capacity_condition
from taktus.composition.replies import ConnectorReplies
from taktus.composition.reports import ReadingWiring, reading_tick, reading_wiring
from taktus.composition.residency import PoolBindings
from taktus.composition.run_answers import RunAnswers
from taktus.composition.scaffolds import InstanceScaffolds, LoopbackScaffolds
from taktus.composition.sessions import SessionsInChat, SourceKnowledge, SourceSystem
from taktus.composition.settings import (
    CONNECT_KEY,
    ExecutionKind,
    Role,
    Settings,
    WorkerSettings,
    load,
)
from taktus.composition.shares import shares_of
from taktus.composition.shipped import load as load_shipped
from taktus.composition.shipped import product_names
from taktus.composition.signals import CommandInterventions, signal_wiring, signals_tick
from taktus.composition.skills import CatalogGuidance, SkillLifecycle, skills_tick
from taktus.composition.spend_in_channel import SpendInChannel
from taktus.composition.stages import stage_wiring, stages_tick
from taktus.composition.steering import Steering, SteeringConfirmed, SteeringInChannel
from taktus.composition.stops import RuleStops, StopIncidentsOfGovernance, StopsConfirmed
from taktus.composition.streams import StreamReads
from taktus.composition.subjects import ProcessingEvidence, RunHoldings
from taktus.composition.takeover_in_channel import TakeoverInChannel
from taktus.composition.tenancy import this_round
from taktus.composition.tenant_export import TenantExports
from taktus.composition.traces import traces_tick
from taktus.composition.trials import Trials, trials_tick
from taktus.composition.triggers import Triggers
from taktus.composition.validation import Validations
from taktus.composition.workspace import Workspace, structure_of, workspace_of
from taktus.ports.clock import Clock
from taktus.ports.configuration import Configuration, ConfigurationError, Secret
from taktus.ports.leadership import Leadership
from taktus.ports.ledger import Ledger
from taktus.ports.persistence import Queried, Repository, Stored, UnitOfWork
from taktus.ports.relay import Relay
from taktus.shared.v1 import Command, Plan

EXIT_CONFIGURATION = 2
EXIT_NOT_OPERABLE = 3

log = structlog.get_logger("taktusd")

WEB_BUILD = Path(__file__).resolve().parents[3] / "web" / "build"
"""The web app's static build, beside `src/` in a checkout and in the image (ADR-0063); the
`api` role serves it where it exists."""


@dataclass
class Wired:
    """Every port with its adapter, built once by `wire()`. What the roles and the HTTP
    surface are handed."""

    settings: Settings
    persistence: PostgresPersistence
    work: UnitOfWork
    runs: Queried[Run]
    ledger: Ledger
    ledger_store: PostgresLedgerStore
    provenance: ProvenanceQuery
    engine: RunEngine
    register_version: RegisterProcessVersionHandler
    commission: CommissionPlanHandler
    intake: ReceiveIntakeHandler
    complete_intake: CompleteIntakeHandler
    identities: IdentityDirectory
    """The identity component: who a sender is, the link codes a person makes, the links an
    administrator sees and revokes (ADR-0040)."""
    tenants: TenantRegistry
    """The instance's registry of tenants: every role asks it which tenants it serves on every
    round, and an administrator creates and renames tenants through it (ADR-0104)."""
    decisions: DecisionWiring
    """Anchors and decision requests: what the engine asks at the step boundary, and what the
    decider answers on the HTTP surface (ADR-0042)."""
    leadership: Leadership
    clock: Clock
    ids: SystemIdentifiers
    capacity: ReportCapacityHandler
    """The capacity report the scheduler runs every `TAKTUS_CAPACITY_INTERVAL_SECONDS`."""
    triggers: Triggers
    """The time triggers the scheduler fires on every tick while it leads (ADR-0035)."""
    deadlines: Deadlines
    """The deadlines whose actions the scheduler takes on every tick while it leads
    (ADR-0133)."""
    stops: StopsConfirmed
    """The stops of adapters the scheduler confirms on every tick while it leads, once each
    holds (ADR-0138)."""
    steering: SteeringConfirmed
    answers: RunAnswers
    """Every run of a channel's command that ended or waits, answered in that channel's thread
    once (ADR-0239)."""
    """The pauses and cancellations of runs said, in the channel they were asked in, once each
    took effect (ADR-0236)."""
    defects: DefectWatch
    """Every result found wrong nobody assessed, raised as a result defect and its plan started
    by the scheduler (ADR-0184, ADR-0179)."""
    delivery: IncidentDelivery
    """Every result defect delivered into the tracking system, where a connector serves it
    (ADR-0179 §4)."""
    rechecks: RecheckWatch
    """The checks that read a source, applied again once a day (ADR-0179 §1)."""
    stages: Stages
    """A tenant's introduction in stages, looked at by the scheduler once an hour while it
    leads (ADR-0137)."""
    escalations: EscalationWatch
    contracts: ContractWatch
    """A partner's message that arrived more often than its data contract allows, delivered
    to a person once (ADR-0315)."""
    """Every failure's escalation delivered with its situation package, and watched against
    its process's time to react, by the scheduler once a minute while it leads (ADR-0252)."""
    objectives: ObjectivesWatch
    """Every ended run measured against its process's objectives, and a failure healed again
    and again said, by the scheduler once a minute while it leads (ADR-0254)."""
    ledger_signal: LedgerSignal
    """The ledger exported as a telemetry signal entry by entry, by the scheduler's leader
    every few seconds (ADR-0253 §3)."""
    expected: ExpectedRunsWatch
    """The watch over expected runs the scheduler makes once a minute while it leads: a run
    that did not happen raises an incident (ADR-0107)."""
    reactions: Reactions
    """The event reactions the automation role makes on every pass while it leads (ADR-0048)."""
    findings: ProductFindings
    """The product findings (UC-6.12, ADR-0046, ADR-0118): the candidates sent by the scheduler
    at the level `automatic`, the local lacks said to the owner, and only recorded otherwise."""
    findings_intake: FindingsIntake | None
    """The intake of other instances' findings, where the operator opened it (ADR-0118)."""
    owner: OwnerChannelWiring
    """The owner-facing channel: reports to the owner, their renderings and the answers
    given in the channel (ADR-0045)."""
    interfaces: BrokenInterfaces
    """The broken interfaces noticed from the run's failed calls, reported to the owner by the
    scheduler (ADR-0047)."""
    alerts: Alerts
    """What needs a person's action — a capacity crossing, a lost claim, a failed or missing
    backup — reported to the owner by the scheduler (ADR-0106)."""
    signals: SignalWatch
    """The signals the scheduler judges against their corridors once a minute while it leads,
    and the daily report it raises from them (ADR-0109)."""
    changes: LiveHub
    """The streams of changes this process holds for its readers, fed from the ledger
    (ADR-0055). Only the `api` role opens any."""
    levels: LevelQueries
    """The levels of the live representation, drawn from the run's records (ADR-0063)."""
    proposals: Proposals
    """A person's proposals for a changed process, never versions (ADR-0091)."""
    proposal_acts: ProposalActs
    """A proposal rehearsed and commissioned, and a process rolled back (ADR-0091 §3 to §5)."""
    process_proposals: ProcessProposals
    """The processes Taktus proposes to a person from recurring work (ADR-0270)."""
    evaluations: Evaluations
    """A change held to the process's evaluation cases, and drift measured on them, which the
    scheduler advances (ADR-0134)."""
    spend: SpendHandler
    """Where a run and a process spend, per step, and two runs side by side (ADR-0148)."""
    trials: Trials
    """A model tried on fixed cases, and the trials offered (ADR-0149)."""
    gallery: Gallery
    """The gallery a person chooses a first process from, read from its directory on every
    request (UC-10.4, ADR-0136)."""
    acting: ActingReads
    """The register, the dependencies and the variants of a process (ADR-0147)."""
    agent: AgentSurface
    building: BuildActs
    """The acts of building for a person's own agent and the conversation (ADR-0324)."""
    talking: ConversationActs
    """Taktus's own conversation (ADR-0325)."""
    streams: StreamReads
    """The organisation as value streams, and their declaration (ADR-0159)."""
    chains: ChainRuns
    """End-to-end chains across domains: stored, started, decided, and gone on with by the
    scheduler (ADR-0301, ADR-0302)."""
    profiles: RoleProfiles
    """A role's profile, derived from the processes (ADR-0167)."""
    reading: ReadingWiring
    """Views, the export, reports, explanations, the value ledger and a person's own view
    (ADR-0241 to ADR-0245)."""
    traces: StepTraces
    """The trace inside a worker's step, read and shared by role, and erased by the scheduler
    when its retention ends (ADR-0135)."""
    queries: StepQueries
    """The queries a step sent, read by a person entitled to the step (ADR-0262 §3)."""
    """What the MCP surface needs beyond the HTTP surface's services (ADR-0131)."""
    workspace: Workspace
    """The plan dialogue, the coach, the structure with its projects, and the sessions in them
    (ADR-0279)."""
    moves: MethodMoves | None = None
    """An accepted proposal to move a step applied, and a move rolled back (ADR-0114)."""
    runner: Runner | None = None
    skills: SkillLifecycle | None = None
    """The skill lifecycle the scheduler looks at once a minute (ADR-0162)."""
    instructions: TakeoverTrials | None = None
    """A process's takeover instructions and the trials of them (ADR-0180)."""
    subjects: SubjectRequests | None = None
    """Data-protection requests, prepared and carried out by a person (ADR-0176)."""
    evidence: ProcessingEvidence | None = None
    """What is processed for a tenant, generated (ADR-0176 §8)."""
    exports: TenantExports | None = None
    """A tenant exported, and an export imported and checked (ADR-0221)."""
    agents: SharedAgents | None = None
    """Shared agents with role profiles (ADR-0163)."""
    connected: ConnectedHost | None = None
    """The host of the outbound binding for the workers configured as connected, which the
    `api` role serves; None when no worker connects (ADR-0156)."""
    platform: EvaluationPlatform | None = None
    """A connected evaluation platform, looked at by the scheduler (ADR-0305)."""
    leading: bool = field(default=False, init=False)
    """Whether this process holds the scheduler's lead right now."""

    @property
    def roles(self) -> list[str]:
        return sorted(r.value for r in self.settings.roles)

    @property
    def administration_key(self) -> Secret | None:
        return self.settings.administration_key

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
    def corrections(self) -> Corrections:
        return self.decisions.corrections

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
    def takeovers(self) -> RunEngine:
        """A running step taken over and handed back, through the engine (ADR-0128)."""
        return self.engine

    @property
    def takeover_instructions(self) -> TakeoverTrials:
        """A process's takeover instructions and the trials of them (ADR-0180)."""
        if self.instructions is None:
            raise RuntimeError("the daemon wires the takeover instructions")
        return self.instructions

    @property
    def tenant_exports(self) -> TenantExports | None:
        """A tenant's export and import on the HTTP surface (ADR-0221)."""
        return self.exports

    @property
    def key_checks(self) -> PendingKeyChecks:
        """The account key asked for again before one act, and a document fetched once
        (ADR-0342 §2)."""
        return PendingKeyChecks(
            PostgresRepository(self.persistence, PendingAct),
            self.identities,
            self.ledger,
            self.work,
            self.clock,
            self.ids,
            PostgresClaims(self.persistence),
        )

    @property
    def subject_requests(self) -> SubjectRequests:
        """Data-protection requests on the HTTP surface (ADR-0176)."""
        if self.subjects is None:
            raise RuntimeError("the daemon wires the data-protection requests")
        return self.subjects

    @property
    def connection_grants(self) -> ConnectionGrants:
        """Writing on a connection, granted and withdrawn by a person (ADR-0262 §2)."""
        return self.decisions.connections

    @property
    def processing_evidence(self) -> ProcessingEvidence:
        """The processing evidence on the HTTP surface (ADR-0176 §8)."""
        if self.evidence is None:
            raise RuntimeError("the daemon wires the processing evidence")
        return self.evidence

    @property
    def operation(self) -> OperationRecords:
        """Incidents, alerts, the backup and the signals, read for the HTTP surface (ADR-0121)."""
        return OperationRecords(self.expected.incidents, self.alerts, self.signals)

    @property
    def answer_decision(self) -> AnswerRequestHandler:
        return self.decisions.answer

    @property
    def confirm_decision(self) -> ConfirmRequestHandler:
        return self.decisions.confirm

    async def decided(
        self, tenant: str, run_id: str, actor: str, request_id: str | None = None
    ) -> None:
        # The run is handed to a runner through the queue; this process may serve only `api`.
        await self.engine.decide(
            DecideSteps(run_id=run_id, actor=actor, tenant=tenant, enqueue=True)
        )
        if request_id is not None:
            await applied_move(self.moves, tenant, request_id)

    async def ready(self) -> str | None:
        """None when the database answers and its schema lies in the range this build runs
        against (ADR-0093 §2); otherwise the reason, in one sentence. Readiness is a question,
        not a memory."""
        try:
            await check_schema(self.persistence.engine)
        except SchemaOutOfDate as error:
            return str(error)
        except Exception as error:  # the database did not answer; the reason is the message
            where = described(self.settings.database.reveal())
            return f"the database at {where} did not answer: {type(error).__name__}"
        return None


class NotOperable(Exception):
    """The daemon cannot serve as configured; the message says why and what to do."""


async def applied_move(moves: MethodMoves | None, tenant: str, request_id: str) -> None:
    """A decision that took effect, handed to the moves: one that accepted a proposal to move a
    step, or to roll a move back, is applied (ADR-0114). A move that cannot be applied is
    logged with why; the decision stays in effect, and `taktusctl maturation apply` applies it
    once the cause is gone."""
    if moves is None:
        return
    try:
        await moves.decided(tenant, request_id)
    except MoveError as error:
        log.warning("move not applied", request=request_id, kind=error.kind, reason=str(error))


@asynccontextmanager
async def wire(
    settings: Settings, configuration: Configuration, *, clock: Clock | None = None
) -> AsyncIterator[Wired]:
    """`configuration` is read again at runtime for what is not a setting: the credential
    values a launched execution unit is given, at the moment a job starts. `clock` replaces the
    system clock for a test that moves time itself."""
    url = settings.database.reveal()
    if settings.migrate_on_start:
        log.info("migrating", database=described(url))
        try:
            migrated = await upgrade(url)
        except Exception as error:
            raise NotOperable(f"the migrations failed against {described(url)}: {error}") from error
        if not migrated:
            # A newer build migrated it; whether this one may serve it is the range's question.
            log.info("not migrating: the schema is newer than this build", database=described(url))
    persistence = PostgresPersistence(
        url,
        pool_size=settings.runner_concurrency + 4,
        lock_timeout_seconds=settings.database_timeouts.lock_seconds,
        idle_in_transaction_seconds=settings.database_timeouts.idle_in_transaction_seconds,
    )
    try:
        try:
            await check_schema(persistence.engine)
        except SchemaOutOfDate as error:
            raise NotOperable(str(error)) from error
        except (OSError, DBAPIError) as error:
            raise NotOperable(f"cannot reach the database at {described(url)}: {error}") from error
        clock = clock or SystemClock()
        ids = SystemIdentifiers()
        telemetry = telemetry_of(settings.telemetry)
        runs = PostgresRepository(persistence, Run)
        ledger_store = PostgresLedgerStore(persistence)
        ledger = ChainedLedger(ledger_store, clock, PostgresProjectionStore(persistence))
        # Which tenants the instance serves: its registry, read on every round (ADR-0104).
        tenants = TenantRegistry(
            store=PostgresTenantStore(persistence),
            work=persistence,
            ledger=ledger,
            clock=clock,
            ids=ids,
        )

        def stored_here[T: Stored](kind: type[T]) -> Repository[T]:
            return PostgresRepository(persistence, kind)

        # The organisation's structure, which the identity component reads what a person does
        # not see from (ADR-0275).
        structure = structure_of(stored_here, persistence, ledger, clock)
        # Who a sender is, and who acts: the identity component, and nothing else (ADR-0040).
        identities = IdentityDirectory(
            tenants=tenants,
            identities=PostgresRepository(persistence, Identity),
            links=PostgresRepository(persistence, ChannelLink),
            codes=PostgresRepository(persistence, LinkCode),
            sessions=PostgresRepository(persistence, BrowserSession),
            rights=PostgresRepository(persistence, RoleRights),
            credentials=PostgresCredentialIndex(persistence),
            work=persistence,
            ledger=ledger,
            clock=clock,
            randomness=SystemRandomness(),
            session_lifetime=timedelta(hours=settings.session_hours),
            structure=structure,
        )
        provenance_store = PostgresProvenanceStore(persistence)
        trace_store = PostgresTraceStore(persistence)
        # Every secret value the instance holds: masked in a step's trace, and never sent in a
        # message (ADR-0135 §2).
        secrets = known_secrets(os.environ, also=[settings.database.reveal()])
        queue = PostgresQueue(persistence, lease_seconds=settings.lease_seconds)
        # The outbound binding's requests in flight, shared by every instance (ADR-0156).
        relay = PostgresRelay(persistence)

        def stored[T: Stored](kind: type[T]) -> Repository[T]:
            return PostgresRepository(persistence, kind)

        table = settings.budget.table()
        decisions = decision_wiring(
            stored,
            persistence,
            ledger,
            clock,
            identities,
            None if table is None else (table.currency, table.version),
        )
        org_units = OrgUnitsOfTheRun(
            decisions.org_units, PostgresOrgUnitSpends(persistence), structure
        )
        async with open_workers(
            settings.workers, configuration, state_dir=settings.state_dir, relay=relay
        ) as opened:
            # The loopback connector is in the pool the engine resolves from and needs the
            # engine; it is created first and bound last (composition/loopback.py).
            loopback = LoopbackConnector()
            objects = object_store_of(
                settings.object_store,
                state_dir=settings.state_dir,
                cache_bytes=settings.object_cache_mb * 1024 * 1024,
            )
            if settings.object_store.kind != "s3":
                # The directory exists from the start, empty, so that a backup of a fresh
                # instance finds the store it archives (ADR-0222).
                (settings.state_dir / "objects").mkdir(parents=True, exist_ok=True)
            recordings = RecordedResponses(runs, persistence, objects)
            pools = Pools(
                StaticWorkerPool(
                    opened,
                    hosts=service_hosts(settings.workers),
                    environment=unit_environments(settings.workers),
                    connected=frozenset(
                        w.identifier
                        for w in settings.workers
                        if w.execution.kind is ExecutionKind.CONNECTED
                    ),
                ),
                connector_pool(
                    settings.connectors,
                    also=[(LOOPBACK, loopback), *served_directory(settings.knowledge_directory)],
                    locations=settings.connector_locations,
                ),
                model_pool(settings.models),
            )
            prices = settings.budget.table()
            rates = settings.budget.rates()
            weights = settings.budget.weights()
            seeds = settings.budget.seeds()
            shape = settings.findings.form()
            # A person's pause or cancellation of a run, read at its boundary (ADR-0236).
            steering_store = PostgresRepository(persistence, RunSteering)
            stops = Stops(
                PostgresRepository(persistence, AdapterStop),
                runs,
                ledger,
                objects,
                persistence,
                clock,
                ids,
                stoppable=pools.identifiers(),
                followed=StopIncidentsOfGovernance(
                    StopIncidents(
                        PostgresRepository(persistence, Incident),
                        PostgresRepository(persistence, WatchConfiguration),
                        PostgresRepository(persistence, Domain),
                        ledger,
                        objects,
                        persistence,
                        clock,
                    )
                ),
            )

            # Who may use a shared model or connector, with whose credential, by the share and
            # the structure's placement (ADR-0246, ADR-0247, ADR-0294).
            shares = shares_of(
                lambda kind: PostgresRepository(persistence, kind),
                persistence,
                ledger,
                clock,
                identities,
                structure,
            )
            # Skills and shared agents in the catalogue, handed to a run's steps (ADR-0162,
            # ADR-0163).
            skill_catalog = SkillCatalog(
                PostgresRepository(persistence, SkillVersion),
                PostgresRepository(persistence, SkillPolicy),
                PostgresRepository(persistence, SkillOwnership),
                persistence,
                ledger,
                clock,
            )
            agent_catalog = AgentCatalog(
                PostgresRepository(persistence, AgentCore),
                PostgresRepository(persistence, RoleProfile),
                persistence,
                ledger,
                clock,
                products=product_names(load_shipped()),
            )

            # A real run reaches a model only after a trial found the quality held with it on
            # the cases of the step's process (ADR-0249).
            validations = Validations(
                versions=PostgresRepository(persistence, ProcessVersion),
                runs=runs,
                ledger=ledger,
                objects=objects,
                work=persistence,
            )

            def engine_for(
                workers: StaticWorkerPool, connectors: StaticConnectorPool, models: StaticModelPool
            ) -> RunEngine:
                return RunEngine(
                    runs=runs,
                    work=persistence,
                    objects=objects,
                    ledger=ledger,
                    provenance=provenance_store,
                    workers=workers,
                    clock=clock,
                    ids=ids,
                    telemetry=telemetry,
                    queue=queue,
                    options=EngineOptions(
                        step_ceiling_seconds=settings.shutdown_ceiling_seconds,
                        prices=prices,
                        exchange_rates=rates,
                        weights=weights,
                        model_classes=settings.budget.model_classes,
                        margin=settings.budget.margin,
                        uncalibrated_margin=settings.budget.uncalibrated_margin,
                        seeds=seeds,
                        capacity=rules_of(settings.capacity),
                        unit_memory_bytes=memory_demand(settings.workers),
                        park_waits_after_seconds=settings.poll_seconds,
                        model_cool_down_seconds=settings.model.cool_down_seconds,
                        host_locations=settings.host_locations,
                    ),
                    platform=HostPlatform(clock, state_dir=settings.state_dir),
                    connectors=connectors,
                    models=models,
                    recordings=recordings,
                    maturities=CatalogMaturities(
                        PostgresRepository(persistence, AdapterMaturity),
                        persistence,
                        Pools(workers, connectors, models),
                        PostgresRepository(persistence, CatalogueInstallation),
                    ),
                    anchors=decisions.anchors,
                    administration=settings.administration,
                    decisions=decisions.requests,
                    levels=decisions.levels,
                    residency=decisions.residency,
                    terms=decisions.residency,
                    sources=decisions.sources,
                    open_work=decisions.open_work,
                    repetition=decisions.repetition,
                    deadlines=decisions.deadlines,
                    traces=trace_store,
                    masking=secrets,
                    stops=stops,
                    tenant_budget=decisions.budget_of_the_run,
                    unit_limits=decisions.unit_limits,
                    claims=PostgresClaims(persistence),
                    messages=decisions.messages,
                    statements=VersionStatements(
                        persistence,
                        PostgresRepository(persistence, ProcessVersion),
                        CorrectionRates(ledger, persistence),
                    ),
                    visibilities=VersionVisibilities(
                        persistence,
                        PostgresRepository(persistence, ProcessVersion),
                        alone=conversation_processes(settings.conversation_process),
                    ),
                    guidance=CatalogGuidance(
                        skill_catalog, agent_catalog, shares=shares.shares, identities=identities
                    ),
                    org_units=org_units,
                    steering=steering_store,
                    shares=shares,
                    evaluated=validations,
                    control=ContractControl(
                        versions=PostgresRepository(persistence, ProcessVersion),
                        ledger=ledger,
                        work=persistence,
                        clock=clock,
                        inner=TaskControl(
                            versions=PostgresRepository(persistence, ProcessVersion),
                            connectors=connectors,
                            work=persistence,
                        ),
                    ),
                    personal=ConfiguredPersonalCredentials(settings.personal_credentials),
                    citations=IndexedCitations(
                        PostgresRepository(persistence, KnowledgeEntry), persistence
                    ),
                    grants=decisions.connections,
                )

            engine = engine_for(pools.workers, pools.connectors, pools.models)

            async def decided(tenant: str, run_id: str, actor: str, request_id: str) -> None:
                # A decision confirmed in the owner's channel hands the run to a runner,
                # as one confirmed on the HTTP surface does, and applies a proposal to move a
                # step that it answers (ADR-0114).
                await engine.decide(
                    DecideSteps(run_id=run_id, actor=actor, tenant=tenant, enqueue=True)
                )
                await applied_move(moves, tenant, request_id)

            levels = LevelQueries(
                RepositoryLevelRecords(
                    persistence,
                    runs,
                    PostgresRepository(persistence, Process),
                    PostgresRepository(persistence, ProcessVersion),
                    provenance_store,
                    PostgresRepository(persistence, Request),
                    PostgresRepository(persistence, TakeoverTrial),
                    tenants=PostgresTenantStore(persistence),
                    rates=CorrectionRates(ledger, persistence),
                    ledger=ledger,
                    objects=objects,
                )
            )
            owner = owner_channel_wiring(
                stored,
                persistence,
                ledger,
                clock,
                pools.connectors,
                decisions.answer,
                decisions.confirm,
                secrets,
                decided=decided,
                # The owner's conversation answers a request for a representation with its
                # text equivalent and a link, read as the web app reads it (ADR-0069).
                levels=levels,
                sight=identities,
            )
            decisions.requests.report_to(owner.decision_raised)
            # A tenant's introduction in stages: the ceiling registration asks, the look the
            # scheduler makes, and the reports to its responsible role (ADR-0137).
            staged = stage_wiring(
                stored,
                persistence,
                ledger,
                clock,
                identities=identities,
                corrections=decisions.corrections,
                channel=owner.channel,
                raising=owner.raising,
            )
            commission = CommissionPlanHandler(
                PostgresRepository(persistence, Command),
                PostgresRepository(persistence, Plan),
                persistence,
                clock,
                ids,
            )
            # A red signal and the daily report reach the owner's channel, and a confirmed
            # intervention from it starts its process as a command (ADR-0109).
            signals = signal_wiring(
                stored,
                ledger_store=ledger_store,
                ledger=ledger,
                objects=objects,
                provenance=provenance_store,
                work=persistence,
                clock=clock,
                identities=identities,
                owner=owner,
            )
            owner.answering.intervene_with(
                CommandInterventions(
                    processes=PostgresRepository(persistence, Process),
                    versions=PostgresRepository(persistence, ProcessVersion),
                    commission=commission,
                    engine=engine,
                    identities=identities,
                    work=persistence,
                    clock=clock,
                    ids=ids,
                )
            )
            conformance = RunConformanceHandler(
                InstanceSuites(
                    pools=pools,
                    settings=configuration,
                    workers=worker_suites(
                        settings.workers,
                        configuration,
                        state_dir=settings.state_dir,
                        relay=relay,
                    ),
                    connectors=settings.connectors,
                    model_endpoint=settings.model.endpoint,
                    models=settings.models,
                ),
                PostgresRepository(persistence, AdapterMaturity),
                persistence,
                ledger,
                objects,
                clock,
            )
            proposals = Proposals(
                PostgresRepository(persistence, ProcessVersion),
                PostgresRepository(persistence, Process),
                PostgresRepository(persistence, Proposal),
                persistence,
                clock,
                ids,
                settings.administration,
            )
            loopback.bind(
                Loopback(
                    conformance=conformance,
                    pools=pools,
                    versions=PostgresRepository(persistence, ProcessVersion),
                    work=persistence,
                    commission=commission,
                    engine_for=engine_for,
                    record=RecordRemovalResultHandler(
                        PostgresRepository(persistence, AdapterMaturity), persistence, ledger, clock
                    ),
                    recordings=recordings,
                    clock=clock,
                    ids=ids,
                    broke=RemovalBroke(
                        PostgresRepository(persistence, Incident), ledger, persistence, clock
                    ),
                ),
                guides=InstanceGuides(pools.connectors, owner.channel, owner.raising, clock),
                # Method maturation, which S-06 runs on its schedule (ADR-0086).
                maturation=InstanceMaturation(
                    maturation_wiring(
                        engine=engine,
                        runs=runs,
                        ledger=ledger,
                        objects=objects,
                        work=persistence,
                        clock=clock,
                        decisions=decisions.requests,
                        prices=prices,
                        # A step's score on its process's cases, as evidence (ADR-0141).
                        scores=RepositoryScores(
                            PostgresRepository(persistence, ProcessVersion),
                            PostgresRepository(persistence, Evaluation),
                            PostgresRepository(persistence, WatchConfiguration),
                            persistence,
                        ),
                    )
                ),
                # A change in dialogue, which S-07 runs (ADR-0091 §2).
                changes=InstanceChanges(
                    proposals,
                    PostgresRepository(persistence, Process),
                    PostgresRepository(persistence, ProcessVersion),
                    persistence,
                ),
                # What a process spends per case, which B-2.02 reads (ADR-0216).
                spend=InstanceSpend(
                    SpendHandler(ledger, objects, persistence),
                    PostgresRepository(persistence, ProcessVersion),
                    runs,
                    persistence,
                    clock,
                ),
                # A project checked and furnished against its method scaffold (ADR-0308).
                scaffolds=LoopbackScaffolds(InstanceScaffolds(skill_catalog, pools.connectors)),
            )
            outbox = PostgresOutbox(persistence)
            complete_intake = CompleteIntakeHandler(
                PostgresRepository(persistence, IntakeEvent),
                PostgresRepository(persistence, Command),
                identities,
                persistence,
                clock,
                ids,
            )
            register_version = RegisterProcessVersionHandler(
                PostgresRepository(persistence, ProcessVersion),
                persistence,
                PostgresRepository(persistence, Process),
                ledger=ledger,
                administration=settings.administration,
                clock=clock,
                lowered=decisions.lowered,
                sources=decisions.sources,
                stages=staged.ceilings,
                structure=identities,
                rights=identities,
                domains=decisions.domains,
                residency=PoolBindings(
                    pools, decisions.residency, settings.host_locations, decisions.residency
                ),
            )
            moves = MethodMoves(
                versions=PostgresRepository(persistence, ProcessVersion),
                processes=PostgresRepository(persistence, Process),
                register=register_version,
                decisions=decisions.requests,
                ledger=ledger,
                objects=objects,
                work=persistence,
            )
            # A change held to its evaluation cases, and drift measured on them (ADR-0134).
            # A connected evaluation platform, each capability on where it is configured: a
            # copy of every scored evaluation, prompts mirrored, costs reconciled (ADR-0305).
            platform = EvaluationPlatform(
                pools.connectors,
                ledger,
                persistence,
                processes=PostgresRepository(persistence, Process),
                versions=PostgresRepository(persistence, ProcessVersion),
                runs=runs,
                masking=MaskingPolicy(
                    settings.telemetry.masked_attributes, settings.telemetry.masked_kinds
                ),
            )
            evaluations = Evaluations(
                processes=PostgresRepository(persistence, Process),
                versions=PostgresRepository(persistence, ProcessVersion),
                evaluations=PostgresRepository(persistence, Evaluation),
                cases=PostgresRepository(persistence, CorrectedCase),
                runs=runs,
                commission=commission,
                engine=engine,
                identities=identities,
                drifts=Drifts(
                    PostgresRepository(persistence, Incident),
                    PostgresRepository(persistence, WatchConfiguration),
                    ledger,
                    persistence,
                    clock,
                ),
                ledger=ledger,
                objects=objects,
                work=persistence,
                clock=clock,
                ids=ids,
                outward=outward_by(pools),
                # A scored evaluation is copied to a connected evaluation platform, where
                # `evaluations.records` is configured (UC-5.8, ADR-0305).
                platform=platform.scored,
            )
            validations.attach(evaluations)
            skill_lifecycle = SkillLifecycle(
                catalog=skill_catalog,
                processes=PostgresRepository(persistence, Process),
                versions=PostgresRepository(persistence, ProcessVersion),
                evaluations=evaluations,
                evaluation_records=PostgresRepository(persistence, Evaluation),
                runs=runs,
                drifts=Drifts(
                    PostgresRepository(persistence, Incident),
                    PostgresRepository(persistence, WatchConfiguration),
                    ledger,
                    persistence,
                    clock,
                ),
                ledger=ledger,
                work=persistence,
                clock=clock,
            )
            shared_agents = SharedAgents(
                catalog=agent_catalog,
                processes=PostgresRepository(persistence, Process),
                versions=PostgresRepository(persistence, ProcessVersion),
                evaluations=evaluations,
                commission=commission,
                engine=engine,
                identities=identities,
                ledger=ledger,
                work=persistence,
                clock=clock,
                ids=ids,
                costs=CostOfRunHandler(ledger, objects, persistence),
                shares=shares.shares,
            )
            # Where a process spends, and a model tried on fixed cases (ADR-0148, ADR-0149).
            spend = SpendHandler(ledger, objects, persistence)
            trials = Trials(
                processes=PostgresRepository(persistence, Process),
                versions=PostgresRepository(persistence, ProcessVersion),
                runs=runs,
                evaluations=evaluations,
                commission=commission,
                engine=engine,
                identities=identities,
                models=pools.models,
                reports=TrialReports(ledger, spend, persistence),
                ledger=ledger,
                objects=objects,
                work=persistence,
                clock=clock,
                ids=ids,
                validations=validations,
            )
            proposal_acts = ProposalActs(
                proposals=proposals,
                processes=PostgresRepository(persistence, Process),
                versions=PostgresRepository(persistence, ProcessVersion),
                runs=runs,
                register=register_version,
                commission=commission,
                engine=engine,
                identities=identities,
                ledger=ledger,
                work=persistence,
                clock=clock,
                ids=ids,
                change_process=settings.change_process,
                describe_process=settings.describe_process,
                evaluations=evaluations,
            )
            # The processes Taktus proposes from recurring work; accepting one asks the request
            # path above (ADR-0270).
            process_proposals = ProcessProposals(
                ledger=ledger,
                runs=runs,
                versions=PostgresRepository(persistence, ProcessVersion),
                objects=objects,
                work=persistence,
                clock=clock,
                asking=proposal_acts,
            )
            # A change in dialogue read in the owner's conversation too (ADR-0091 §6).
            owner.answers.change_with(
                ChangeInChannel(
                    channels=PostgresRepository(persistence, OwnerChannel),
                    pending=PostgresRepository(persistence, PendingAct),
                    work=persistence,
                    acts=proposal_acts,
                    proposals=proposals,
                    deliveries=owner.deliveries,
                    secrets=owner.secrets,
                    clock=clock,
                    evaluations=evaluations,
                )
            )
            # Where a run or a process spends, asked there too (ADR-0148).
            owner.answers.spend_with(
                SpendInChannel(
                    channels=PostgresRepository(persistence, OwnerChannel),
                    runs=runs,
                    work=persistence,
                    spend=spend,
                    deliveries=owner.deliveries,
                    secrets=owner.secrets,
                    clock=clock,
                    sight=identities,
                )
            )
            # The processes a person may start, and a start as the person, from any channel
            # (ADR-0131, ADR-0159).
            agent = AgentSurface(
                processes=PostgresRepository(persistence, Process),
                versions=PostgresRepository(persistence, ProcessVersion),
                commission=commission,
                engine=engine,
                ledger=ledger,
                work=persistence,
                clock=clock,
                ids=ids,
                channels=PostgresRepository(persistence, OwnerChannel),
            )
            # What a person may ask for, and a start of it, there too (ADR-0159 §3).
            owner.answers.catalogue_with(
                CatalogueInChannel(
                    channels=PostgresRepository(persistence, OwnerChannel),
                    pending=PostgresRepository(persistence, PendingAct),
                    work=persistence,
                    surface=agent,
                    identities=identities,
                    deliveries=owner.deliveries,
                    secrets=owner.secrets,
                    clock=clock,
                )
            )
            # A running step taken over and handed back there too (ADR-0128 §7).
            owner.answers.take_over_with(
                TakeoverInChannel(
                    channels=PostgresRepository(persistence, OwnerChannel),
                    pending=PostgresRepository(persistence, PendingAct),
                    runs=runs,
                    work=persistence,
                    takeovers=engine,
                    deliveries=owner.deliveries,
                    secrets=owner.secrets,
                    clock=clock,
                    sight=identities,
                )
            )
            findings = ProductFindings(
                RunBlocks(BlockedTime(ledger, objects, persistence, runs)),
                Kept(
                    ledger,
                    objects,
                    persistence,
                    SystemRandomness(),
                    RunContent(runs, persistence, PostgresRepository(persistence, Command)),
                    known_secrets(os.environ, also=[settings.database.reveal()]),
                ),
                sending_of(settings.findings, settings.findings_connector),
                shape=shape,
                shipped=load_shipped(),
            )
            result_defects = ResultDefects(
                provenance_store,
                ledger,
                PostgresRepository(persistence, Incident),
                PostgresRepository(persistence, WatchConfiguration),
                PostgresRepository(persistence, AnchorConfiguration),
                persistence,
                clock,
                stops=RuleStops(stops),
                contents=StepContents(
                    objects=objects,
                    runs=runs,
                    provenance=provenance_store,
                    ledger=ledger,
                    work=persistence,
                ),
            )
            # A session reads the project's source systems with the participant's own
            # credential, and is continued from any chat (ADR-0304).
            sources = tuple(
                SourceSystem(k, o, c, read=r, ref=b) for k, o, c, r, b in settings.session_sources
            )
            personal = ConfiguredPersonalCredentials(settings.personal_credentials)
            workspace = workspace_of(
                stored,
                persistence,
                ledger,
                clock,
                ids,
                structure,
                agents=agent_catalog,
                describe=None if settings.describe_process is None else proposal_acts,
                knowledge=lambda held: SourceKnowledge(held, sources, pools.connectors, personal),
                identities=identities,
            )
            owner.answers.sessions_with(
                SessionsInChat(workspace.sessions, owner.deliveries, owner.secrets)
            )
            # The acts of building for a person's own agent, and Taktus's own conversation,
            # whose every turn is a run of the process the operator names (ADR-0324, ADR-0325).
            conversations = Conversations(
                PostgresRepository(persistence, Conversation), ledger, persistence, clock, ids
            )
            building = BuildActs(
                planning=workspace.planning,
                proposals=proposals,
                acts=proposal_acts,
                agent=agent,
                conversations=conversations,
            )
            talking = ConversationActs(
                conversations=conversations,
                building=building,
                agent=agent,
                identities=identities,
                runs=runs,
                work=persistence,
                process=settings.conversation_process,
                deliveries=owner.deliveries,
                secrets=owner.secrets,
            )
            loopback.bind(conversing=talking)
            owner.answers.converse_with(
                ConversationInChat(
                    conversation=talking,
                    conversations=conversations,
                    building=building,
                    identities=identities,
                    channels=PostgresRepository(persistence, OwnerChannel),
                    processes=PostgresRepository(persistence, Process),
                    versions=PostgresRepository(persistence, ProcessVersion),
                    work=persistence,
                    deliveries=owner.deliveries,
                    secrets=owner.secrets,
                )
            )
            wired = Wired(
                connected=connected_host(settings.workers, configuration, relay),
                platform=platform,
                settings=settings,
                persistence=persistence,
                work=persistence,
                runs=runs,
                ledger=ledger,
                ledger_store=ledger_store,
                provenance=ProvenanceQuery(provenance_store, runs, ledger, persistence),
                engine=engine,
                register_version=register_version,
                commission=commission,
                intake=ReceiveIntakeHandler(
                    # Capability → connector is configuration (ADR-0003): TAKTUS_CONNECTORS.
                    {
                        channel: McpIntakeConnector(endpoint)
                        for channel, endpoint in settings.connectors.items()
                    },
                    PostgresRepository(persistence, IntakeEvent),
                    persistence,
                    identities,
                    telemetry,
                    ConnectorReplies(pools.connectors),
                    # An outside participant's answer in its thread, before the owner-facing
                    # channel reads the message (ADR-0155).
                    ParticipantAnswers(
                        runs,
                        persistence,
                        engine,
                        ConnectorReplies(pools.connectors),
                        # Status, pause and cancellation, on every channel (ADR-0236).
                        SteeringInChannel(
                            Steering(
                                engine=engine,
                                runs=runs,
                                rights=PostgresRepository(persistence, RoleRights),
                                ledger=ledger,
                                work=persistence,
                                ceiling_seconds=settings.shutdown_ceiling_seconds,
                                sight=identities,
                            ),
                            ConnectorReplies(pools.connectors),
                            owner.answers,
                        ),
                    ),
                    outbox,
                    clock=clock,
                    offer_window=timedelta(seconds=settings.offer_window_seconds),
                    # A public channel's triage of contributions (ADR-0088): TAKTUS_TRIAGE.
                    triage=settings.triage,
                    # The rollout channels and the agents they serve (ADR-0261): TAKTUS_ROLLOUT.
                    rollout=settings.rollout,
                ),
                identities=identities,
                tenants=tenants,
                decisions=decisions,
                owner=owner,
                interfaces=broken_interfaces(ledger, persistence, owner, clock),
                alerts=alerts(
                    ledger,
                    persistence,
                    PostgresBackupLog(persistence),
                    PostgresTenantStore(persistence),
                    owner,
                    clock,
                    backup_expected_hours=settings.backup_expected_hours,
                    corrections=decisions.corrections,
                    findings=findings,
                ),
                signals=signals.watch,
                changes=LiveHub(
                    LiveChanges(Records(persistence, ledger_store, runs), state_of),
                    PostgresLedgerSignal(url),
                    telemetry,
                    clock,
                    LiveOptions(max_streams=settings.live_streams),
                ),
                levels=levels,
                traces=StepTraces(
                    records=levels.records,
                    traces=trace_store,
                    work=persistence,
                    ledger=ledger,
                    clock=clock,
                ),
                queries=StepQueries(
                    records=levels.records, ledger=ledger, objects=objects, work=persistence
                ),
                proposals=proposals,
                proposal_acts=proposal_acts,
                process_proposals=process_proposals,
                evaluations=evaluations,
                spend=spend,
                trials=trials,
                workspace=workspace,
                gallery=Gallery(
                    settings.gallery_directory,
                    proposals,
                    PostgresRepository(persistence, ProcessVersion),
                    persistence,
                ),
                acting=ActingReads(
                    processes=PostgresRepository(persistence, Process),
                    versions=PostgresRepository(persistence, ProcessVersion),
                    maturities=PostgresRepository(persistence, AdapterMaturity),
                    runs=runs,
                    catalogue=InstanceCatalogue(
                        pools,
                        CatalogMaturities(
                            PostgresRepository(persistence, AdapterMaturity),
                            persistence,
                            pools,
                            PostgresRepository(persistence, CatalogueInstallation),
                        ),
                    ),
                    pools=pools,
                    residency=decisions.residency,
                    stops=stops,
                    blocked=BlockedTime(ledger, objects, persistence, runs),
                    identities=identities,
                    provenance=provenance_store,
                    ledger=ledger,
                    work=persistence,
                    clock=clock,
                    trials=PostgresRepository(persistence, TakeoverTrial),
                ),
                agent=agent,
                building=building,
                talking=talking,
                chains=ChainRuns(
                    engine=engine,
                    versions=PostgresRepository(persistence, ProcessVersion),
                    objects=objects,
                    ledger=ledger,
                    work=persistence,
                    clock=clock,
                    runs=runs,
                    declared=PostgresRepository(persistence, DeclaredChain),
                    chain_runs=PostgresRepository(persistence, ChainRun),
                    channels=owner.channel,
                    raising=owner.raising,
                ),
                streams=StreamReads(
                    streams=ValueStreams(
                        PostgresRepository(persistence, ValueStream),
                        PostgresRepository(persistence, Process),
                        persistence,
                        ledger,
                        clock,
                    ),
                    processes=PostgresRepository(persistence, Process),
                    versions=PostgresRepository(persistence, ProcessVersion),
                    runs=runs,
                    blocked=BlockedTime(ledger, objects, persistence, runs),
                    identities=identities,
                    work=persistence,
                    clock=clock,
                ),
                reading=reading_wiring(
                    stored,
                    ledger=ledger,
                    provenance=provenance_store,
                    spend=spend,
                    blocked=BlockedTime(ledger, objects, persistence, runs),
                    identities=identities,
                    levels=levels,
                    deliveries=owner.deliveries,
                    work=persistence,
                    clock=clock,
                    identifiers=ids,
                    channels=owner.channel,
                ),
                profiles=RoleProfiles(
                    processes=PostgresRepository(persistence, Process),
                    versions=PostgresRepository(persistence, ProcessVersion),
                    streams=ValueStreams(
                        PostgresRepository(persistence, ValueStream),
                        PostgresRepository(persistence, Process),
                        persistence,
                        ledger,
                        clock,
                    ),
                    anchors=decisions.anchors,
                    requests=PostgresRepository(persistence, Request),
                    runs=runs,
                    blocked=BlockedTime(ledger, objects, persistence, runs),
                    identities=identities,
                    work=persistence,
                    clock=clock,
                ),
                moves=moves,
                complete_intake=complete_intake,
                reactions=Reactions(
                    tenants=tenants,
                    outbox=outbox,
                    intake=complete_intake,
                    reactions=ReactionsHandler(
                        PostgresRepository(persistence, Process),
                        PostgresRepository(persistence, ProcessVersion),
                        persistence,
                    ),
                    commission=commission,
                    engine=engine,
                    runs=runs,
                    ledger=ledger,
                    work=persistence,
                    clock=clock,
                    capacity=capacity_condition(
                        HostPlatform(clock, state_dir=settings.state_dir),
                        rules_of(settings.capacity),
                        memory_demand(settings.workers),
                    ),
                    identities=identities,
                    ids=ids,
                    # A message in a rollout channel runs its assistant's process (ADR-0261).
                    assistants=Assistants(
                        agents=shared_agents,
                        identities=identities,
                        runs=runs,
                        ledger=ledger,
                        work=persistence,
                        replies=ConnectorReplies(pools.connectors),
                    ),
                ),
                leadership=PostgresLeadership(persistence.engine),
                clock=clock,
                ids=ids,
                capacity=capacity_report(
                    settings.capacity,
                    clock=clock,
                    state_dir=settings.state_dir,
                    ledger_store=ledger_store,
                    ledger=ledger,
                    work=persistence,
                    database=persistence,
                ),
                findings=findings,
                findings_intake=intake_of(
                    settings.findings,
                    settings.findings_connector,
                    ledger=ledger,
                    objects=objects,
                    work=persistence,
                    reports=owner.queries,
                    raising=owner.raising,
                    clock=clock,
                    form=shape,
                ),
                objectives=ObjectivesWatch(
                    ledger=ledger,
                    versions=PostgresRepository(persistence, ProcessVersion),
                    objects=objects,
                    work=persistence,
                    clock=clock,
                    channels=owner.channel,
                    raising=owner.raising,
                ),
                ledger_signal=LedgerSignal(ledger_store, persistence, telemetry),
                contracts=ContractWatch(
                    ledger=ledger,
                    runs=runs,
                    versions=PostgresRepository(persistence, ProcessVersion),
                    work=persistence,
                    clock=clock,
                    channels=owner.channel,
                    raising=owner.raising,
                ),
                escalations=EscalationWatch(
                    ledger=ledger,
                    runs=runs,
                    versions=PostgresRepository(persistence, ProcessVersion),
                    work=persistence,
                    clock=clock,
                    channels=owner.channel,
                    raising=owner.raising,
                    reports=owner.queries,
                ),
                expected=ExpectedRunsWatch(
                    ExpectationsHandler(
                        PostgresRepository(persistence, Process),
                        PostgresRepository(persistence, ProcessVersion),
                        persistence,
                    ),
                    ExpectedRuns(
                        PostgresRepository(persistence, Incident),
                        PostgresRepository(persistence, WatchConfiguration),
                        ledger_store,
                        ledger,
                        persistence,
                        clock,
                    ),
                    clock,
                ),
                stops=StopsConfirmed(tenants, stops),
                steering=SteeringConfirmed(
                    tenants, steering_store, persistence, ConnectorReplies(pools.connectors)
                ),
                answers=RunAnswers(
                    tenants,
                    ledger,
                    runs,
                    PostgresRepository(persistence, Plan),
                    PostgresRepository(persistence, Command),
                    persistence,
                    ConnectorReplies(pools.connectors),
                    clock,
                ),
                defects=DefectWatch(
                    ledger,
                    result_defects,
                    persistence,
                    verdicts=decisions.requests,
                    remedies=Remedies(
                        engine,
                        runs,
                        PostgresRepository(persistence, Incident),
                        commission,
                        ledger,
                        persistence,
                        clock,
                        ids,
                        defects=result_defects,
                    ),
                ),
                delivery=IncidentDelivery(
                    pools.connectors,
                    PostgresRepository(persistence, Incident),
                    result_defects,
                    ledger,
                    objects,
                    persistence,
                    reports=IncidentReports(
                        pools.models,
                        PostgresRepository(persistence, Incident),
                        result_defects,
                        ledger,
                        objects,
                        persistence,
                    ),
                ),
                rechecks=RecheckWatch(engine, ledger, persistence, clock),
                stages=staged.stages,
                skills=skill_lifecycle,
                instructions=TakeoverTrials(
                    PostgresRepository(persistence, Process),
                    PostgresRepository(persistence, ProcessVersion),
                    PostgresRepository(persistence, TakeoverTrial),
                    ledger=ledger,
                    work=persistence,
                    clock=clock,
                    identifiers=ids,
                    skills=skill_lifecycle.of_version,
                ),
                agents=shared_agents,
                deadlines=Deadlines(
                    tenants=tenants,
                    keeper=decisions.deadlines,
                    processes=PostgresRepository(persistence, Process),
                    versions=PostgresRepository(persistence, ProcessVersion),
                    commission=commission,
                    engine=engine,
                    identities=identities,
                    work=persistence,
                    clock=clock,
                    ids=ids,
                ),
                triggers=Triggers(
                    tenants=tenants,
                    triggers=TriggersHandler(
                        PostgresRepository(persistence, Process),
                        PostgresRepository(persistence, ProcessVersion),
                        PostgresRepository(persistence, TriggerState),
                        persistence,
                    ),
                    commission=commission,
                    engine=engine,
                    connectors=pools.connectors,
                    identities=identities,
                    ledger=ledger,
                    work=persistence,
                    clock=clock,
                    ids=ids,
                ),
            )
            # Data-protection requests reach the store the artifacts live in (ADR-0165,
            # ADR-0176), uncached: an erased object must not linger in a cache.
            wired.evidence = ProcessingEvidence(
                register=wired.acting.register,
                processes=PostgresRepository(persistence, Process),
                versions=PostgresRepository(persistence, ProcessVersion),
                sources=decisions.sources,
                residency=decisions.residency,
                ledger=ledger,
                work=persistence,
                clock=clock,
                traces=trace_store,
            )
            wired.exports = TenantExports(
                archive=PostgresTenantArchive(persistence),
                tenants=PostgresTenantStore(persistence),
                objects=object_store_of(
                    settings.object_store, state_dir=settings.state_dir, cache_bytes=0
                ),
                ledger=ledger,
                provenance=provenance_store,
                runs=runs,
                work=persistence,
                clock=clock,
            )
            wired.subjects = SubjectRequests(
                PostgresRepository(persistence, SubjectRequest),
                RunHoldings(
                    runs=runs,
                    provenance=provenance_store,
                    ledger=ledger,
                    objects=object_store_of(
                        settings.object_store, state_dir=settings.state_dir, cache_bytes=0
                    ),
                    work=persistence,
                    tenants=PostgresTenantStore(persistence),
                    traces=trace_store,
                    locations=wired.evidence.locations,
                ),
                ledger,
                persistence,
                clock,
                ids,
            )
            if Role.RUNNER in settings.roles:
                wired.runner = Runner(
                    engine=engine,
                    queue=queue,
                    work=persistence,
                    clock=clock,
                    options=RunnerOptions(
                        tenants=tenants,
                        claimant=settings.instance,
                        concurrency=settings.runner_concurrency,
                        max_attempts=queue.max_attempts,
                        poll_seconds=settings.poll_seconds,
                        heartbeat_seconds=max(settings.lease_seconds / 3, 1.0),
                        # A waiting run is not tried again sooner than one poll (ADR-0037).
                        wait_first_seconds=settings.poll_seconds,
                        on_outcome=roles.said,
                        org_units=org_units,
                    ),
                )
            # Before this instance serves anything: every stored run of the conversation process
            # it names is its starter's alone, whatever a migration knew (ADR-0339 §6).
            await hold_conversations(
                PostgresStarterMarks(persistence),
                persistence,
                await tenants.served(),
                conversation_processes(settings.conversation_process),
            )
            try:
                yield wired
            finally:
                telemetry.shutdown()
    finally:
        await persistence.close()


async def serve(
    settings: Settings,
    *,
    configuration: Configuration | None = None,
    stop: asyncio.Event | None = None,
    on_wired: Callable[[Wired], None] | None = None,
    on_serving: Callable[[], None] | None = None,
    clock: Clock | None = None,
) -> int:
    """Run the roles until `stop` — set by SIGTERM or SIGINT, or by the caller — and wind
    down. The exit code of the process. `on_wired` hands the wired services to a test that
    runs the daemon in-process, and `on_serving` tells it that the HTTP server listens;
    `clock` lets such a test move time itself."""
    stop = stop or asyncio.Event()
    _install_signal_handlers(stop)
    try:
        async with wire(
            settings, configuration or EnvironmentConfiguration(), clock=clock
        ) as wired:
            if on_wired is not None:
                on_wired(wired)
            log.info(
                "taktusd serving",
                roles=sorted(r.value for r in settings.roles),
                instance=settings.instance,
                database=described(settings.database.reveal()),
            )
            # Who hears of what needs a person's action, and what stays in the log (ADR-0106).
            await say_who_hears(
                wired.owner,
                wired.tenants,
                backup_expected_hours=settings.backup_expected_hours,
            )
            # What the start left alive — the modules, the wiring — lives as long as the
            # process. Frozen, the collector no longer scans it on every full collection, which
            # stops every thread of the process: 2 000 runs read at once paused the event loop
            # 0.12 s locally and 0.6 to 0.7 s on a CI runner, half of it for these (#360).
            gc.collect()
            gc.freeze()
            tasks = _start_roles(wired, stop)
            try:
                server = await _start_http(wired, stop)
            except NotOperable:
                # The roles started already: they wind down before the wiring closes under
                # them, as at a stop.
                stop.set()
                await _wind_down(tasks, settings.shutdown_ceiling_seconds)
                raise
            if on_serving is not None:
                on_serving()
            await stop.wait()
            log.info("taktusd stopping", ceiling_seconds=settings.shutdown_ceiling_seconds)
            # New work is refused first — the surface goes, the runner claims nothing more —
            # then every running step reaches its boundary.
            server.should_exit = True
            await _wind_down(tasks, settings.shutdown_ceiling_seconds)
            log.info("taktusd stopped")
    except NotOperable as error:
        log.error("taktusd cannot serve", reason=str(error))
        return EXIT_NOT_OPERABLE
    return 0


def _on_signal(signum: int, stop: asyncio.Event) -> None:
    log.info("signal received", signal=signal.Signals(signum).name)
    stop.set()


def _install_signal_handlers(stop: asyncio.Event) -> None:
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(signum, _on_signal, signum, stop)
        except (NotImplementedError, RuntimeError):  # not the main thread, or no loop support
            pass


def connected_host(
    workers: Sequence[WorkerSettings], configuration: Configuration, relay: Relay
) -> ConnectedHost | None:
    """The host of the outbound binding for every worker configured as connected, with each
    one's connect key by its name (ADR-0156 §3); None when no worker connects. A worker's key
    is its own: `connect.key` has no fallback to the instance's (`WorkerConfiguration`)."""
    keys = {}
    for worker in workers:
        if worker.execution.kind is not ExecutionKind.CONNECTED:
            continue
        key = worker.configuration(configuration).secret(CONNECT_KEY)
        if key is not None:
            keys[worker.identifier.removeprefix("worker.")] = key
    return ConnectedHost(relay=relay, keys=keys) if keys else None


async def _start_http(wired: Wired, stop: asyncio.Event) -> uvicorn.Server:
    """Every process serves health and readiness under the prefix; the `api` role adds the
    rest (commit by commit: intake and the read API). The server takes no signal of its own:
    the daemon's handlers are installed again once it has started, because the server
    installs its own on startup and would otherwise take the daemon's away."""
    settings = wired.settings
    app = build_app(
        wired,
        prefix=settings.path_prefix,
        full=Role.API in settings.roles,
        web=WEB_BUILD,
        connected=wired.connected,
    )
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host=settings.http_host,
            port=settings.http_port,
            log_config=None,
            access_log=False,
            lifespan="off",
        )
    )

    async def serving() -> None:
        # The server exits the process when it cannot bind its port. Caught here, the daemon
        # winds its roles down and says why, and a test that serves it in-process survives it.
        try:
            await server.serve()
        except SystemExit as exit:
            raise OSError(f"the server exited with {exit.code}") from None

    task = asyncio.create_task(serving(), name="http")
    while not server.started:
        if task.done():
            error = task.exception()
            raise NotOperable(
                f"the HTTP server did not start on {settings.http_host}:{settings.http_port}"
                + (f": {error}" if error else "; the port is in use, most likely")
            )
        await asyncio.sleep(0.01)
    _install_signal_handlers(stop)
    log.info(
        "http serving",
        host=settings.http_host,
        port=settings.http_port,
        prefix=settings.path_prefix,
    )
    return server


def _start_roles(wired: Wired, stop: asyncio.Event) -> list[asyncio.Task[None]]:
    settings = wired.settings
    tasks: list[asyncio.Task[None]] = []
    if wired.runner is not None:
        tasks.append(asyncio.create_task(roles.run_runner(wired.runner, stop), name="runner"))
    if Role.SCHEDULER in settings.roles:

        def on_lead(leading: bool) -> None:
            wired.leading = leading

        # While it leads, the scheduler looks at the platform every interval: one report for
        # the instance, however many schedulers stand by (docs/architecture/platform.md).
        tick = capacity_tick(
            wired.capacity,
            ReportCapacity(tenants=(), job_memory_bytes=memory_demand(settings.workers)),
            wired.clock,
            interval_seconds=settings.capacity.interval_seconds,
            tenants=wired.tenants,
        )

        # And it fires the schedule triggers that are due: once per slot, however many
        # schedulers stand by (ADR-0035).
        # And, where the operator enabled it, it sends the product findings (UC-6.12).
        send_findings = findings_tick(wired.findings, wired.tenants, wired.clock)
        # And it reports to the owner every interface that stopped behaving as its adapter
        # expects, noticed from the run's own calls (ADR-0047).
        report_interfaces = interfaces_tick(wired.interfaces, wired.tenants, wired.clock)
        # And what needs a person's action: a capacity crossing, a lost claim, a failed or
        # missing backup (ADR-0106).
        report_alerts = alerts_tick(wired.alerts, wired.tenants, wired.clock)
        # And it watches that every expected run happened, by rule (ADR-0107).
        watch_expected = expected_runs_tick(wired.expected, wired.tenants, wired.clock)
        # And it delivers every failure's escalation with its situation package, and records
        # one that passed its time to react (ADR-0252).
        watch_escalations = escalations_tick(wired.escalations, wired.tenants, wired.clock)
        # And it exports every new ledger entry as a telemetry signal (ADR-0253 §3).
        # And it measures every ended run against its process's objectives, and says a
        # failure healed again and again (ADR-0254).
        measure_objectives = objectives_tick(wired.objectives, wired.tenants, wired.clock)
        # And it goes on with every chain whose link finished since it waited (ADR-0301 §3).
        advance_chains = chains_tick(wired.chains, wired.tenants, wired.clock)
        # And it says every partner's message that came more often than its contract allows
        # (ADR-0315).
        deliver_deviations = contracts_tick(wired.contracts, wired.tenants, wired.clock)
        signal_ledger = ledger_signal_tick(wired.ledger_signal, wired.tenants, wired.clock)
        # And it judges every signal against its corridor, and raises the daily report
        # (ADR-0109).
        judge_signals = signals_tick(wired.signals, wired.tenants, wired.clock)
        # And it says every report and every person's line that is due (ADR-0242, ADR-0245).
        say_reports = reading_tick(wired.reading, lambda: this_round(wired.tenants, "scheduler"))
        # And it measures drift on every process's evaluation cases, moves every evaluation on,
        # and proposes a case for every corrected draft (ADR-0134).
        evaluate = evaluations_tick(wired.evaluations, wired.tenants, wired.clock)
        # And it mirrors prompts to a connected evaluation platform and reconciles its costs,
        # where each is configured (ADR-0305).
        on_platform = (
            None
            if wired.platform is None
            else platform_tick(
                wired.platform, lambda: this_round(wired.tenants, "scheduler"), wired.clock
            )
        )
        # And it erases every line of a trace whose tenant's retention ended (ADR-0135).
        erase_traces = traces_tick(wired.traces, wired.tenants, wired.clock)
        sweep_checks = sweep_tick(wired.key_checks, wired.tenants, wired.clock)
        # And it anchors every tenant's run chains in the tenant's chain, and makes the
        # ledger's months ahead (ADR-0164).
        anchor_chains = anchors_tick(
            wired.ledger,
            wired.work,
            wired.tenants,
            wired.clock,
            partitions=wired.ledger_store.partitions,
        )
        # And it looks at every tenant's stages: one that holds or stopped holding, and the
        # next one proposed for a person to open (ADR-0137).
        look_at_stages = stages_tick(wired.stages, wired.tenants, wired.clock)
        # And it assesses every correction nobody assessed, as a result defect (ADR-0184).
        # And it applies the checks that read a source again once a day, starts each plan, and
        # delivers each incident into the tracking system (ADR-0179).
        assess_corrections = defects_tick(
            wired.defects,
            wired.tenants,
            wired.clock,
            delivery=wired.delivery,
            rechecks=wired.rechecks,
        )
        # And it proposes a trial for every model routing switched to that was never tried
        # (ADR-0200).
        propose_trials = trials_tick(wired.trials, wired.tenants, wired.clock)
        # And it moves every tenant's skills through their lifecycle: drafts from recurring
        # corrections, rounds scored, approval by rule at level 4, fallback by rule (ADR-0162).
        look_at_skills = (
            None if wired.skills is None else skills_tick(wired.skills, wired.tenants, wired.clock)
        )

        async def scheduled() -> None:
            await wired.triggers.tick()
            # And it takes every action due on a deadline, once (ADR-0133).
            await wired.deadlines.tick()
            # And it confirms every stop of an adapter that holds now (ADR-0138).
            await wired.stops.tick()
            # And it says every pause or cancellation of a run that took effect (ADR-0236).
            await wired.steering.tick()
            # And every run of a channel's command answers there once it ends or waits (ADR-0239).
            await wired.answers.tick()
            await watch_expected()
            await watch_escalations()
            await measure_objectives()
            await advance_chains()
            await deliver_deviations()
            await signal_ledger()
            await tick()
            await send_findings()
            await report_interfaces()
            await report_alerts()
            await judge_signals()
            await say_reports()
            await evaluate()
            if on_platform is not None:
                await on_platform()
            await erase_traces()
            # And it removes every indexed credential that expired or was replaced (ADR-0340).
            await wired.identities.sweep_credentials()
            # And every key check and download that ended (ADR-0342 §2).
            await sweep_checks()
            await anchor_chains()
            await look_at_stages()
            await assess_corrections()
            await propose_trials()
            if look_at_skills is not None:
                await look_at_skills()

        tasks.append(
            asyncio.create_task(
                roles.run_scheduler(
                    wired.leadership,
                    wired.clock,
                    stop,
                    poll_seconds=settings.poll_seconds,
                    tick=scheduled,
                    on_lead=on_lead,
                ),
                name="scheduler",
            )
        )
    if Role.API in settings.roles:
        # The streams of changes: the ledger signal wakes them, and they end with the process.
        tasks.append(asyncio.create_task(run_listener(wired.changes, stop), name="live"))
    if Role.AUTOMATION in settings.roles:
        # The elected automation role reacts to the events the intake kept: one delivery
        # starts each process its triggers name once (ADR-0048).
        async def react() -> None:
            await wired.reactions.tick()

        tasks.append(
            asyncio.create_task(
                roles.run_automation(
                    wired.leadership,
                    wired.clock,
                    stop,
                    poll_seconds=settings.poll_seconds,
                    tick=react,
                ),
                name="automation",
            )
        )
    return tasks


async def _wind_down(tasks: list[asyncio.Task[None]], ceiling_seconds: int) -> None:
    """Every role gets until the ceiling to land; a role still running after it is cancelled
    and the process leaves — the run it held is recovered by the next runner."""
    if not tasks:
        return
    done, pending = await asyncio.wait(tasks, timeout=ceiling_seconds)
    for task in pending:
        log.warning("role did not stop within the ceiling; leaving", role=task.get_name())
        task.cancel()
    for task in done:
        if (error := task.exception()) is not None:
            log.error("role failed", role=task.get_name(), error=repr(error))


def main() -> None:
    configuration = EnvironmentConfiguration()
    try:
        settings = load(configuration, default_instance=f"{socket.gethostname()}-{os.getpid()}")
    except ConfigurationError as error:
        sys.stderr.write(f"taktusd: {error}\n")
        sys.exit(EXIT_CONFIGURATION)
    configure(settings.log_level)
    log_effective_configuration(settings)
    if not settings.administration.checked:
        # ADR-0052: without the platform named, ADR-0025's rule is the operator's alone.
        log.warning(
            "TAKTUS_PLATFORM is not set: no process is checked for a credential that "
            "administers the platform this instance runs on (ADR-0025, ADR-0052)"
        )
    sys.exit(asyncio.run(serve(settings, configuration=configuration)))


if __name__ == "__main__":
    main()

"""What a repository does, the same for every implementation of the port."""

from __future__ import annotations

from typing import Any

import pytest

from adapters.persistence import samples
from adapters.persistence.conftest import Backend
from taktus.components.catalog.domain.model import (
    AdapterMaturity,
    AgentCore,
    CallerCredential,
    CatalogueInstallation,
    CatalogueShare,
    RoleProfile,
    SkillOwnership,
    SkillPolicy,
    SkillVersion,
)
from taktus.components.command.domain.model import IntakeEvent, PlanDraft
from taktus.components.command.domain.model.coach import CoachHint, CoachPolicy, CoachSettings
from taktus.components.command.domain.model.configuration import ConfigurationChange
from taktus.components.command.domain.model.conversation import Conversation
from taktus.components.command.domain.model.session import ProjectSession
from taktus.components.decision.domain.model import DecisionRule, RegisterEntry, Request
from taktus.components.governance.domain.model import (
    AnchorConfiguration,
    CaseAnswer,
    ConnectionGrant,
    CorrectionLimits,
    Incident,
    MessageRules,
    OrgUnitQuota,
    ResidencyRule,
    SourceDeclaration,
    StagePlan,
    WatchConfiguration,
)
from taktus.components.identity.domain.model import (
    BrowserSession,
    ChannelLink,
    Identity,
    LinkCode,
    RoleRights,
)
from taktus.components.identity.domain.model.structure import (
    Filing,
    KnowledgeHome,
    OrgStructure,
    Placement,
    StructureUnit,
)
from taktus.components.knowledge.domain.model import KnowledgeEntry
from taktus.components.process.domain.model import (
    CorrectedCase,
    Evaluation,
    Process,
    ProcessVersion,
    TakeoverTrial,
    TriggerState,
    ValueStream,
)
from taktus.components.process.domain.model.chain import ChainRun, DeclaredChain
from taktus.components.reporting.domain.model import Corridor, OwnerChannel, Report
from taktus.components.reporting.domain.model.views import (
    OwnView,
    ReportDefinition,
    ViewConfiguration,
)
from taktus.components.run.domain.model import (
    AdapterStop,
    Deadline,
    Run,
    RunState,
    RunSteering,
    StepState,
    WorkingTime,
)
from taktus.components.value.domain.model import DiscoveredProcess, ValueBasis
from taktus.ports.persistence import WrongTenant
from taktus.shared.v1 import Command, Plan

AGGREGATES: list[tuple[type[Any], Any]] = [
    (Process, samples.process),
    (ProcessVersion, samples.process_version),
    (Command, samples.command),
    (IntakeEvent, samples.intake_event),
    (Plan, samples.plan),
    (Run, samples.run),
    (Run, samples.rehearsal_run),
    (Run, samples.private_run),
    (AdapterMaturity, samples.adapter_maturity),
    (TriggerState, samples.trigger_state),
    (Identity, samples.identity),
    (ChannelLink, samples.channel_link),
    (LinkCode, samples.link_code),
    (BrowserSession, samples.browser_session),
    (RoleRights, samples.role_rights),
    (AnchorConfiguration, samples.anchor_configuration),
    (Request, samples.decision_request),
    (RegisterEntry, samples.register_entry),
    (DecisionRule, samples.decision_rule),
    (OwnerChannel, samples.owner_channel),
    (Report, samples.report),
    (Incident, samples.incident),
    (WatchConfiguration, samples.watch_configuration),
    (Corridor, samples.corridor),
    (Incident, samples.lowering_incident),
    (CorrectionLimits, samples.correction_limits),
    (ResidencyRule, samples.residency_rule),
    (SourceDeclaration, samples.source_declaration),
    (ConnectionGrant, samples.connection_grant),
    (MessageRules, samples.message_rules),
    (OrgUnitQuota, samples.org_unit_quota),
    (CatalogueInstallation, samples.catalogue_installation),
    (CaseAnswer, samples.case_answer),
    (Deadline, samples.deadline),
    (StagePlan, samples.stage_plan),
    (TakeoverTrial, samples.takeover_trial),
    (KnowledgeEntry, samples.knowledge_entry),
    (ValueStream, samples.value_stream),
    (WorkingTime, samples.working_time),
    (AdapterStop, samples.adapter_stop),
    (Evaluation, samples.evaluation),
    (CorrectedCase, samples.corrected_case),
    (SkillVersion, samples.skill_version),
    (SkillOwnership, samples.skill_ownership),
    (SkillPolicy, samples.skill_policy),
    (AgentCore, samples.agent_core),
    (RoleProfile, samples.role_profile),
    (RunSteering, samples.run_steering),
    (PlanDraft, samples.plan_draft),
    (CoachSettings, samples.coach_settings),
    (CoachHint, samples.coach_hint),
    (CoachPolicy, samples.coach_policy),
    (CatalogueShare, samples.catalogue_share),
    (CallerCredential, samples.caller_credential),
    (ViewConfiguration, samples.view_configuration),
    (ReportDefinition, samples.report_definition),
    (OwnView, samples.own_view),
    (ValueBasis, samples.value_basis),
    (DiscoveredProcess, samples.discovered_process),
    (DeclaredChain, samples.declared_chain),
    (ChainRun, samples.chain_run),
    (Conversation, samples.conversation),
    (OrgStructure, samples.org_structure),
    (StructureUnit, samples.structure_unit),
    (Placement, samples.placement),
    (Filing, samples.filing),
    (KnowledgeHome, samples.knowledge_home),
    (ProjectSession, samples.project_session),
    (ConfigurationChange, samples.configuration_change),
]


@pytest.mark.parametrize(("kind", "make"), AGGREGATES, ids=lambda x: getattr(x, "__name__", ""))
async def test_an_aggregate_round_trips_unchanged(
    backend: Backend, kind: type[Any], make: Any
) -> None:
    tenant = await backend.tenant()
    repository = backend.repository(kind)
    item = make(tenant=tenant)
    async with backend.work.transaction(tenant):
        await repository.put(tenant, item)
    async with backend.work.transaction(tenant):
        stored = await repository.get(tenant, item.id)
        assert stored == item, "every field, including the nested ones, comes back as it went"
        assert stored is not None and stored.document() == item.document()
        assert await repository.list(tenant) == [item]


async def test_a_run_comes_back_with_its_step_runs_checkpoints_and_artifacts(
    backend: Backend,
) -> None:
    tenant = await backend.tenant()
    runs = backend.repository(Run)
    run = samples.run(tenant=tenant)
    async with backend.work.transaction(tenant):
        await runs.put(tenant, run)
    async with backend.work.transaction(tenant):
        stored = await runs.get(tenant, run.id)
    assert stored is not None
    assert [s.state for s in stored.step_runs] == [
        StepState.SUCCEEDED,
        StepState.RUNNING,
        StepState.PLANNED,
        StepState.PLANNED,
        StepState.PLANNED,
    ]
    compute = stored.step_run("compute")
    assert compute.checkpoint == run.step_run("compute").checkpoint
    assert compute.artifacts == run.step_run("compute").artifacts
    assert compute.consumption == run.step_run("compute").consumption
    assert compute.estimate == run.step_run("compute").estimate
    assert stored.step_run("prepare-commands").checkpoint is not None
    assert stored.step_run("prepare-commands").checkpoint.result_digest == samples.DIGEST
    assert stored.next_step_run() is not None and stored.next_step_run().step_id == "compute"


def test_the_sample_version_leaves_no_field_at_its_default() -> None:
    """The guard on the round trip above: a field added to the version and not declared by the
    sample would come back at its default from a mapper that does not store it, and pass
    (DEC-0233). Declare it in `samples.process_version`, and store it in the mapper."""
    version = samples.process_version()
    defaulted = [
        name
        for name, field in ProcessVersion.model_fields.items()
        if getattr(version, name) == field.get_default(call_default_factory=True)
    ]
    assert defaulted == UNDECLARED, f"declare {defaulted} in samples.process_version"


UNDECLARED: list[str] = []
"""The fields the sample leaves at their default: none."""


async def test_put_replaces_what_was_there(backend: Backend) -> None:
    tenant = await backend.tenant()
    runs = backend.repository(Run)
    run = samples.run(tenant=tenant)
    async with backend.work.transaction(tenant):
        await runs.put(tenant, run)
    # The running step finishes and the run halts: fewer artifacts on one step, a new state.
    compute = run.step_run("compute").to(StepState.STOPPED, artifacts=(), checkpoint=None)
    later = run.with_step_run(compute).to(RunState.HALTED)
    async with backend.work.transaction(tenant):
        await runs.put(tenant, later)
    async with backend.work.transaction(tenant):
        stored = await runs.get(tenant, run.id)
        assert stored == later
        assert stored is not None and stored.step_run("compute").artifacts == ()
        assert len(await runs.list(tenant)) == 1


async def test_a_missing_id_is_none(backend: Backend) -> None:
    tenant = await backend.tenant()
    async with backend.work.transaction(tenant):
        assert await backend.repository(Run).get(tenant, "run_nope") is None
        assert await backend.repository(ProcessVersion).get(tenant, "nope@1") is None
        assert await backend.repository(Plan).list(tenant) == []


async def test_a_process_version_keeps_its_step_order(backend: Backend) -> None:
    tenant = await backend.tenant()
    versions = backend.repository(ProcessVersion)
    version = samples.process_version()
    async with backend.work.transaction(tenant):
        await versions.put(tenant, version)
    async with backend.work.transaction(tenant):
        stored = await versions.get(tenant, version.id)
    assert stored is not None
    assert [s.id for s in stored.steps] == [s.id for s in version.steps]
    assert stored.ordered() == version.ordered()
    assert stored.work == version.work and stored.limits == version.limits


async def test_an_aggregate_carrying_another_tenant_is_refused(backend: Backend) -> None:
    tenant = await backend.tenant()
    runs = backend.repository(Run)
    async with backend.work.transaction(tenant):
        with pytest.raises(WrongTenant):
            await runs.put(tenant, samples.run(tenant="somebody-else"))
        assert await runs.list(tenant) == []


async def test_tenants_see_only_their_own(backend: Backend) -> None:
    a, b = await backend.tenant(), await backend.tenant()
    runs = backend.repository(Run)
    async with backend.work.transaction(a):
        await runs.put(a, samples.run("run_a", tenant=a))
    async with backend.work.transaction(b):
        await runs.put(b, samples.run("run_b", tenant=b))
        await runs.put(b, samples.run("run_shared_id", tenant=b))
    async with backend.work.transaction(a):
        await runs.put(a, samples.run("run_shared_id", tenant=a))
    async with backend.work.transaction(a):
        assert {r.id for r in await runs.list(a)} == {"run_a", "run_shared_id"}
        assert await runs.get(a, "run_b") is None
        shared = await runs.get(a, "run_shared_id")
        assert shared is not None and shared.tenant == a
    async with backend.work.transaction(b):
        assert {r.id for r in await runs.list(b)} == {"run_b", "run_shared_id"}
        assert await runs.get(b, "run_a") is None

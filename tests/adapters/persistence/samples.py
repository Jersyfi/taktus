"""Aggregates with every field filled, for round trips. Built from the shipped example where
one exists, so that the shape the tests store is the shape the product stores."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml

from taktus.components.catalog.domain.model import (
    AdapterMaturity,
    AgentCore,
    CallerCredential,
    CatalogueInstallation,
    CatalogueShare,
    Configuration,
    ConformanceResult,
    CoreState,
    Grants,
    Measurement,
    Origin,
    OriginKind,
    ProcessFinding,
    RemovalResult,
    RoleProfile,
    Round,
    RoundState,
    RunSummary,
    ShareKind,
    SkillFile,
    SkillOrigin,
    SkillOwnership,
    SkillPolicy,
    SkillStage,
    SkillVersion,
    StageChange,
    StepFinding,
    Verdict,
)
from taktus.components.command.domain.model import Estimate, IntakeEvent, PlanDraft
from taktus.components.command.domain.model.coach import CoachHint, CoachPolicy, CoachSettings
from taktus.components.command.domain.model.configuration import (
    Action,
    ConfigurationChange,
    Undo,
)
from taktus.components.command.domain.model.session import (
    Outcome,
    OutcomeKind,
    ProjectSession,
    Source,
    Statement,
    Turn,
)
from taktus.components.decision.domain.model import DecisionRule, RegisterEntry, Request
from taktus.components.governance.domain.model import (
    AnchorConfiguration,
    CaseAnswer,
    ConnectionGrant,
    CorrectionLimits,
    Happening,
    Incident,
    IncidentKind,
    MessageRules,
    OrgUnitQuota,
    ResidencyRule,
    RunSeen,
    SourceDeclaration,
    Stage,
    StagePlan,
    WatchConfiguration,
    case_key,
)
from taktus.components.identity.domain.model import (
    BrowserSession,
    ChannelLink,
    Identity,
    LinkCode,
    LinkOrigin,
    Right,
    RoleRights,
    code_id,
    digest,
    link_id,
    session_id,
)
from taktus.components.identity.domain.model.structure import (
    Circle,
    Filing,
    KnowledgeHome,
    OrgStructure,
    Place,
    PlacedKind,
    PlaceKind,
    Placement,
    Reference,
    StructureUnit,
)
from taktus.components.knowledge.domain.model import KnowledgeEntry, Observed, entry_id
from taktus.components.process.application.service.register_version import parse_bundle
from taktus.components.process.domain.model import (
    CorrectedCase,
    Evaluation,
    EvaluationCase,
    Expect,
    Process,
    ProcessVersion,
    Slo,
    StreamKind,
    TakeoverTrial,
    Trigger,
    TriggerState,
    ValueStream,
)
from taktus.components.reporting.domain.model import Corridor, OwnerChannel, Report, Subject
from taktus.components.run.domain.model import (
    ActionKind,
    AdapterStop,
    Anchoring,
    Checkpoint,
    Deadline,
    DeadlineAction,
    DeadlineRule,
    OpenBlock,
    ReceivedMessage,
    Run,
    RunState,
    RunSteering,
    Start,
    SteeringKind,
    SteeringReply,
    StepState,
    StopState,
    WorkingTime,
    deadline_id,
)
from taktus.ports.worker import ComputeLimit, Limits
from taktus.shared.v1 import (
    Artifact,
    Command,
    Commissioned,
    Consumption,
    ConsumptionQuantities,
    ExactnessClass,
    Intent,
    Method,
    Plan,
    PlanResult,
    PlanStatus,
    ReplyTo,
    Step,
)

ROOT = Path(__file__).resolve().parents[3]
EXAMPLE = ROOT / "examples" / "processes" / "six-times-seven.yaml"
AT = datetime(2026, 9, 16, 12, 0, 0, 123456, tzinfo=UTC)
DIGEST = "sha256:" + "ab" * 32


def bundle() -> dict[str, Any]:
    with EXAMPLE.open(encoding="utf-8") as handle:
        document: dict[str, Any] = yaml.safe_load(handle)
    return document


def process_version(version: str = "1", tenant: str = "t") -> ProcessVersion:
    document = bundle()
    document["version"] = version
    document["triggers"] = [
        {"schedule": "0 6 * * 1-5"},
        {"event": "issue.labelled", "filter": {"label": ["ready", "now"]}},
    ]
    document["slo"] = {"freshness": "24h", "latency": "90s"}
    document["expect"] = {"schedule": "0 7 * * 1-5", "bound": "2h"}
    document["escalation"] = {"role": "support", "react_within": "30m", "path": "ledger"}
    document["heal_limit"] = 5
    document["tolerances"] = {"overreach": 0.1}
    document["inputs"] = {
        "due": {"description": "when the answer is due", "example": "2026-11-02", "required": False}
    }
    document["case"] = "due"
    document["frame"] = {"changes": ["work", "takeover"]}
    for step in document["steps"]:
        if step["id"] == "verify-answer":
            step["checks"] = [*step["checks"], {"kind": "source_shape", "columns": ["answer"]}]
    document["contracts"] = {
        "answers": {
            "partner": "a partner that receives the answer",
            "direction": "import",
            "proprietary": "the partner offers no open format for it",
            "fields": [{"name": "answer", "required": True}],
            "frequency": "1d",
            "responsible": {"ours": "operations", "theirs": "the partner's office"},
            "steps": ["verify-answer"],
        }
    }
    document["control"] = {
        "mode": "decoupled",
        "task": {
            "operation": "tasks.items.get",
            "input": {"id": {"$input": "due"}},
            "select": "state",
            "withdrawn": ["withdrawn", "cancelled"],
        },
    }
    document["change"] = {
        "observed": "interface",
        "on": "repository.issues.list",
        "said": "the operation answers `items` where it answered `issues`",
        "predecessor": "six-times-seven@0",
        "changes": ["step compute: its work changed"],
    }
    document["open_work"] = {
        "pull_requests": {
            "cap": 2,
            "reading": {"operation": "repository.pullrequests.list", "select": "pull_requests"},
            "check_every": "30m",
        }
    }
    document["deadlines"] = {
        "answer": {
            "from": "run",
            "limit": "1d",
            "lead": "4h",
            "counts": "working",
            "until": {"step": "settle"},
            "at_lead": {"remind": "operations"},
            "at_limit": {"escalate": "operations-lead"},
        },
        "follow_up": {
            "from": {"after": "compute"},
            "limit": "2h",
            "until": {"step": "verify-answer"},
            "at_limit": {"start": {"process": "six-times-seven", "inputs": {"a": 1}}},
        },
    }
    document["evaluation"] = {
        "cases": [
            {
                "id": "forty-two",
                "targets": {"prepare-commands": {"commands": ["expr 6 '*' 7"]}, "compute": "42"},
            }
        ],
        "scorers": [
            {
                "step": "prepare-commands",
                "method": "rule",
                "reason": "the commands are fixed",
                "exactness": "exact",
                "rule": {"kind": "equals"},
            },
            {
                "step": "compute",
                "method": "llm",
                "reason": "the worker's answer may be phrased in many ways",
                "rejected": [{"method": "rule", "why": "a number may be written in words"}],
                "exactness": "tolerant",
                "fallback": {"when": "the judge gives no score", "to": "rule"},
                "rule": {"kind": "contains"},
                "purpose": "judging",
                "criterion": "Does the answer give the same number?",
            },
        ],
        "tolerances": {"compute": 0.1},
        "schedule": "weekly",
    }
    parsed = parse_bundle(document)
    assert parsed.evaluation is not None and len(parsed.evaluation.scorers) == 2
    assert parsed.open_work["pull_requests"].check_every == timedelta(minutes=30)
    assert parsed.deadlines["answer"].working and parsed.deadlines["answer"].lead == timedelta(
        hours=4
    )
    assert parsed.triggers == (
        Trigger(schedule="0 6 * * 1-5"),
        Trigger(event="issue.labelled", filter={"label": ("ready", "now")}),
    )
    assert parsed.slo == Slo(freshness=timedelta(hours=24), latency=timedelta(seconds=90))
    assert parsed.expect == Expect(schedule="0 7 * * 1-5", bound=timedelta(hours=2))
    return parsed


def process(tenant: str = "t") -> Process:
    return Process(
        id="six-times-seven",
        name="Six times seven",
        active_version="1",
        activated_by="idn_ada",
        activated_at=datetime(2026, 10, 10, 9, 0, tzinfo=UTC),
    )


def command(id: str = "cmd_1", tenant: str = "t") -> Command:
    return Command(
        id=id,
        channel="channel.cli",
        identity="idn_1",
        org_path=(tenant, "dev"),
        intent=Intent(raw="run it", recognised="process.run"),
        context={"issue": 7, "thread": "abc"},
        reply_to=ReplyTo(channel="channel.cli", address="stdout", thread="abc"),
        received_at=AT,
    )


def adapter_maturity(id: str = "worker.endpoint", tenant: str = "t") -> AdapterMaturity:
    return AdapterMaturity(
        id=id,
        tenant=tenant,
        family="worker",
        conformance=ConformanceResult(
            integration=id,
            family="worker",
            contract="worker/v1",
            taktus_version="0.0.0",
            configuration=Configuration(adapter=id, serves=("shell.script",), version="0.1.0"),
            outcome="failed",
            failed=("W-05",),
            inconclusive=("W-14",),
            digest="sha256:" + "1" * 64,
            tested_at=AT,
            actor="idn_ada",
            run_id="run_s01",
        ),
        removal=RemovalResult(
            integration=id,
            family="worker",
            verdict=Verdict.CHANGED,
            tested_at=AT,
            run_id="run_removal_1",
            processes=(
                ProcessFinding(
                    process="six-times-seven@1",
                    exercised="run",
                    verdict=Verdict.CHANGED,
                    steps=(
                        StepFinding(
                            step="compute",
                            served="shell.script",
                            alternative=None,
                            fallback=Method.HUMAN,
                            verdict=Verdict.CHANGED,
                            reason="no other adapter serves shell.script; a person takes over",
                        ),
                    ),
                    baseline=RunSummary(
                        run_id="run_a", state="halted", cause="limit", at_step="overreach"
                    ),
                    withheld=RunSummary(
                        run_id="run_b", state="escalated", cause="failure", at_step="compute"
                    ),
                    note="stops at compute, where a person takes over",
                ),
            ),
        ),
        updated_at=AT + timedelta(seconds=5),
    )


def intake_event(id: str = "placeholder-delivery-1", tenant: str = "t") -> IntakeEvent:
    return IntakeEvent(
        id=id,
        tenant=tenant,
        channel="channel.repo",
        event="issue_comment.created",
        sender_account="100000001",
        sender_kind="person",
        intent="@taktus turn this into a pull request",
        context={"repository": "placeholder-owner/placeholder-repo", "issue": "412"},
        reply_channel="channel.repo",
        reply_address="placeholder-owner/placeholder-repo#412",
        reply_thread="3000000001",
        occurred_at=AT,
        received_at=AT + timedelta(seconds=2),
    )


def plan(id: str = "pln_1", tenant: str = "t") -> Plan:
    return Plan(
        id=id,
        command_id="cmd_1",
        goal="run process six-times-seven",
        autonomy_level=2,
        due=AT + timedelta(days=1),
        steps=process_version().ordered(),
        results_in=PlanResult.RUN,
        status=PlanStatus.COMMISSIONED,
        commissioned=Commissioned(by="idn_1", at=AT),
    )


def run(id: str = "run_1", tenant: str = "t") -> Run:
    """A run two steps in: the first succeeded with a result, the second is running with the
    worker's first boundary persisted, the rest are planned."""
    version = process_version()
    fresh = Run(
        id=id,
        plan_id="pln_1",
        process_version=version.ref,
        tenant=tenant,
        identity="idn_t",
        autonomy_level=2,
        budget=Limits(compute=ComputeLimit(seconds=2, resource_class="cpu.small")),
        steps=version.ordered(),
        work=version.work,
        deadlines=(deadline_rule(),),
        bindings={"drafting": "model.candidate"},
        skills={"triage-an-issue": "2"},
        profile="inbox:sales@1",
        org_unit="sales",
        org_unit_month="2026-10",
        state=RunState.RUNNING,
        created_at=AT,
        updated_at=AT + timedelta(seconds=5),
    )
    first = (
        fresh.step_run("prepare-commands")
        .to(StepState.ADMITTED)
        .to(StepState.RUNNING, started_at=AT + timedelta(seconds=1))
    )
    first = first.to(
        StepState.SUCCEEDED,
        artifacts=(
            Artifact(
                id="result",
                kind="result",
                digest=DIGEST,
                media_type="application/json",
                size_bytes=12,
                created_at=AT + timedelta(seconds=2),
            ),
        ),
        checkpoint=Checkpoint(
            ref=f"ckpt/{id}/prepare-commands",
            step_id="prepare-commands",
            taken_at=AT + timedelta(seconds=2),
            artifact_ids=("result",),
            result_digest=DIGEST,
        ),
        finished_at=AT + timedelta(seconds=2),
    )
    second = fresh.step_run("compute").to(
        StepState.ADMITTED,
        adapter="worker.http",
        estimate=ConsumptionQuantities(compute_seconds=1.0, resource_class="cpu.small"),
    )
    second = second.to(
        StepState.RUNNING, assignment_id="asg_0001", started_at=AT + timedelta(seconds=3)
    )
    second = second.model_copy(
        update={
            "artifacts": (
                Artifact(
                    id="output-1",
                    kind="log",
                    digest=DIGEST,
                    media_type="text/plain",
                    size_bytes=3,
                    uri="worker://asg_0001/output-1",
                    title="expr 6 '*' 7",
                    created_at=AT + timedelta(seconds=4),
                ),
            ),
            "consumption": Consumption(compute_seconds=0.5, resource_class="cpu.small"),
            "confirmed_by": "idn_ada",
            "anchoring": Anchoring(
                requests=("dr_0123456789abcdef01234567",),
                round=1,
                verdict="proceed",
                decided_by="idn_ada",
            ),
            "messages": (
                ReceivedMessage(
                    message_id="msg_0001", digest=DIGEST, received_at=AT + timedelta(seconds=4)
                ),
            ),
            "checkpoint": Checkpoint(
                ref="ckpt/asg_0001/0",
                step_id="compute",
                taken_at=AT + timedelta(seconds=4),
                artifact_ids=("output-1",),
            ),
        }
    )
    # The third step is held back behind the second, in a block that has not ended (ADR-0043).
    third = fresh.step_runs[2].model_copy(
        update={
            "block": OpenBlock(
                account="wait.dependency",
                cause="held_back",
                since=AT + timedelta(seconds=3),
                on="compute",
            )
        }
    )
    return fresh.with_step_run(first).with_step_run(second).with_step_run(third)


def rehearsal_run(id: str = "run_2", tenant: str = "t") -> Run:
    """The same run as a rehearsal (ADR-0030): the flag survives the round trip."""
    return run(id, tenant).model_copy(update={"rehearsal": True})


def private_run(id: str = "run_3", tenant: str = "t") -> Run:
    """The same run as a turn of a conversation (ADR-0325 §7): the mark survives the round
    trip."""
    return run(id, tenant).model_copy(update={"private": True})


def trigger_state(tenant: str = "t") -> TriggerState:
    return TriggerState(
        id="six-times-seven:trg_0123456789abcdef0123",
        process_id="six-times-seven",
        schedule="0 6 * * 1-5",
        armed_at=AT,
        fired_slot=datetime(2026, 9, 17, 6, 0, tzinfo=UTC),
        fired_at=AT + timedelta(days=1),
        runs=("run_a", "run_b"),
    )


def identity(tenant: str = "t") -> Identity:
    return Identity(
        id="idn_ada",
        tenant=tenant,
        org_path=(tenant, "finance", "payables"),
        roles=("finance.lead", "owner"),
        key_digest="ab" * 32,
        agent_key_digest="cd" * 32,
        created_at=AT,
    )


def anchor_configuration(tenant: str = "t") -> AnchorConfiguration:
    examples = ROOT / "contracts/shared/v1/examples/anchor/valid"
    anchors = []
    for name in ("payment-release", "correction-after-delivery", "release"):
        anchor = json.loads((examples / f"{name}.json").read_text())
        anchor.pop("scope", None)
        anchors.append(anchor)
    return AnchorConfiguration.model_validate(
        {
            "id": tenant,
            "tenant": tenant,
            "anchors": anchors,
            "risk_classes": {
                "financial.high": ["payment.release:large"],
                "egress.any": ["correction.execute:*"],
            },
            "levels": {"financial.high": 2},
            "configured_at": AT,
            "configured_by": "idn_admin",
        }
    )


def decision_request(tenant: str = "t") -> Request:
    shaped = json.loads(
        (ROOT / "contracts/shared/v1/examples/decision-request/valid/applied.json").read_text()
    )
    return Request.model_validate(
        {
            "id": shaped["id"],
            "tenant": tenant,
            "decider": "product.owner",
            "anchor": "anc-release",
            "raised_at": AT,
            "request": shaped,
            "answered_by": "idn_ada",
            "answered_at": AT + timedelta(hours=2),
            "reflection": "I read your answer as option A. Confirm to apply this.",
            "decided_by": "idn_ada",
            "decided_at": AT + timedelta(hours=2, minutes=1),
        }
    )


def register_entry(tenant: str = "t") -> RegisterEntry:
    return RegisterEntry.model_validate(
        {
            "id": "dce_2026-014",
            "tenant": tenant,
            "request_id": "DR-2026-014",
            "run_id": "run_17342",
            "step_id": "roadmap-consistency",
            "class": "strategic",
            "anchor": "anc-release",
            "decider": "product.owner",
            "option": "A",
            "proposal": "Ship 0.2.0 without the chat connector.",
            "modifications": "release notes name the missing connector",
            "answer_raw": "yes, ship it, but mention the gap in the release notes",
            "decided_by": "idn_ada",
            "raised_at": AT,
            "answered_at": AT + timedelta(hours=2),
            "decided_at": AT + timedelta(hours=2, minutes=1),
        }
    )


def decision_rule(tenant: str = "t") -> DecisionRule:
    return DecisionRule.model_validate(
        {
            "id": "dru_1",
            "tenant": tenant,
            "kind": {"process": "release", "step_id": "roadmap-consistency", "anchor": "anc-x"},
            "option": "A",
            "proposal": "Ship as planned.",
            "decider": "product.owner",
            "precedents": ["dce_1", "dce_2", "dce_3", "dce_4", "dce_5"],
            "request_id": "dr_rule_1",
            "status": "adopted",
            "created_at": AT,
            "decided_by": "idn_ada",
            "decided_at": AT + timedelta(hours=1),
        }
    )


def channel_link(tenant: str = "t") -> ChannelLink:
    return ChannelLink(
        id=link_id("channel.repo", "100200"),
        tenant=tenant,
        channel="channel.repo",
        account="100200",
        identity="idn_ada",
        origin=LinkOrigin.CONFIRMED,
        linked_at=AT,
        revoked_at=AT + timedelta(days=1),
        revoked_by="idn_admin",
    )


def link_code(tenant: str = "t") -> LinkCode:
    return LinkCode(
        id=code_id("tkl-" + "0" * 24),
        tenant=tenant,
        identity="idn_ada",
        channel="channel.repo",
        created_at=AT,
        expires_at=AT + timedelta(minutes=30),
        used_at=AT + timedelta(minutes=1),
    )


def browser_session(tenant: str = "t") -> BrowserSession:
    return BrowserSession(
        id=session_id("tks_" + "0" * 64),
        tenant=tenant,
        identity="idn_ada",
        key_digest=digest("tka_" + "0" * 64),
        created_at=AT,
        expires_at=AT + timedelta(hours=12),
        ended_at=AT + timedelta(hours=1),
    )


def role_rights(tenant: str = "t") -> RoleRights:
    return RoleRights(id="finance.lead", tenant=tenant, rights=(Right.ANSWER, Right.START))


PHRASEBOOK = json.loads(
    (ROOT / "src/taktus/composition/phrasebooks/de.json").read_text(encoding="utf-8")
)


def owner_channel(tenant: str = "t") -> OwnerChannel:
    return OwnerChannel.model_validate(
        {
            "id": tenant,
            "tenant": tenant,
            "owner": "idn_owner",
            "named": ["idn_deputy"],
            "roles": ["owner", "product.owner"],
            "channel": "channel.chat",
            "address": "D0000000001",
            "phrasebook": PHRASEBOOK,
            "task": {"capability": "repository.issues", "operation": "repository.issues.create"},
            "view_base": "https://taktus.example/instance",
            "configured_at": AT,
            "configured_by": "operator",
        }
    )


def report(tenant: str = "t") -> Report:
    return Report.model_validate(
        {
            "id": "dr_run17342_release_1",
            "tenant": tenant,
            "kind": "decision",
            "title": "Run run_17342 has reached step release, whose act is anchored.",
            "needed": ["Does Taktus release the payment?"],
            "steps": ["A: Release it. (Proposed here.)", "B: Do not release it."],
            "standing_still": ["run_17342", "run_17342/release"],
            "due": (AT + timedelta(days=3)).date().isoformat(),
            "offered": [
                {"id": "A", "label": "Release it.", "recommended": True},
                {"id": "B", "label": "Do not release it."},
            ],
            "links": [{"label": "Run", "url": "https://taktus.example/runs/run_17342"}],
            "raised_at": AT,
            "state": "filed",
            "filed": {
                "answer": "A",
                "by": "idn_owner",
                "at": AT + timedelta(hours=2),
                "record": "dce_run17342_release_1",
                "where": "channel.chat D0000000001 1700000000.000100",
            },
            "deliveries": [
                {
                    "channel": "task",
                    "state": "delivered",
                    "at": AT,
                    "record": "issue:412",
                    "url": "https://repository.example/issues/412",
                },
                {
                    "channel": "message",
                    "state": "failed",
                    "at": AT,
                    "reason": "unreachable",
                    "address": "D0000000001",
                },
                {
                    "channel": "message",
                    "state": "delivered",
                    "at": AT + timedelta(minutes=5),
                    "address": "D0000000001",
                    "thread": "1700000000.000100",
                    "record": "chat.message:D0000000001/1700000000.000100",
                },
            ],
            "history": [
                {"at": AT, "event": "raised"},
                {"at": AT + timedelta(hours=1), "event": "reflected", "by": "idn_owner"},
                {"at": AT + timedelta(hours=2), "event": "filed", "by": "idn_owner"},
            ],
        }
    )


def incident(tenant: str = "t") -> Incident:
    last = RunSeen(at=AT - timedelta(days=1), run_id="run_0", kind="run.started")
    return Incident(
        id="inc_0123456789abcdef0123",
        tenant=tenant,
        kind=IncidentKind.MISSING,
        process_id="six-times-seven",
        process_version="six-times-seven@1",
        expected_at=AT,
        last_run=last,
        rule="expected.slot",
        facts={"schedule": "0 7 * * 1-5", "grace_seconds": 900.0},
        raised_at=AT + timedelta(minutes=15),
        timeline=(
            Happening(
                at=AT + timedelta(minutes=15),
                what="missed",
                expected_at=AT,
                deadline=AT + timedelta(minutes=15),
            ),
            Happening(
                at=AT + timedelta(hours=1),
                what="happened",
                run=RunSeen(at=AT + timedelta(minutes=50), run_id="run_1", kind="run.started"),
            ),
        ),
    )


def watch_configuration(tenant: str = "t") -> WatchConfiguration:
    return WatchConfiguration(
        id=tenant,
        tenant=tenant,
        grace=timedelta(minutes=5),
        empty_share=0.75,
        empty_window=timedelta(days=7),
        empty_minimum=4,
        configured_at=AT,
    )


def corridor(tenant: str = "t") -> Corridor:
    return Corridor(
        id="cost.cloud_daily@2",
        tenant=tenant,
        signal="cost.cloud_daily",
        version=2,
        process="read-cloud-cost",
        step="read-cost",
        select="totals.eur",
        about=Subject(kind="department", name="engineering"),
        bounds="median",
        yellow=1.5,
        red=2.0,
        window=timedelta(days=7),
        minimum=5,
        fresh=timedelta(hours=26),
        role="owner",
        case="https://tickets.example/board/cost",
        interventions=("throttle-cloud",),
        changed_at=AT,
    )


def lowering_incident(tenant: str = "t") -> Incident:
    """An incident about a level that fell by rule: no expected time (ADR-0110)."""
    return Incident(
        id="inc_level",
        tenant=tenant,
        kind=IncidentKind.BREACH,
        process_id="p",
        process_version="p@1",
        run_id="run_1",
        rule="anchor.breach",
        facts={"anchors": "anc-write", "level_before": "3", "level_after": "2"},
        raised_at=AT,
    )


def residency_rule(tenant: str = "t") -> ResidencyRule:
    return ResidencyRule(
        id=tenant, tenant=tenant, location="eu", classes={"personal": "own"}, configured_at=AT
    )


def source_declaration(tenant: str = "t") -> SourceDeclaration:
    return SourceDeclaration(
        id=tenant,
        tenant=tenant,
        free=("analytics.cohorts",),
        personal=("customers.accounts",),
        configured_at=AT,
    )


def connection_grant(tenant: str = "t") -> ConnectionGrant:
    return ConnectionGrant(
        id="warehouse.queries",
        tenant=tenant,
        capability="warehouse.queries",
        created_at=AT,
        withdrawn=True,
    )


def message_rules(tenant: str = "t") -> MessageRules:
    return MessageRules(
        id=tenant,
        tenant=tenant,
        label="Written by an AI system; a person reads every answer.",
        delay_seconds=900,
        quiet_begins=time(22, 0),
        quiet_ends=time(7, 0),
        zone="Europe/Berlin",
        recipient_limit=5,
        configured_at=AT,
    )


def org_unit_quota(tenant: str = "t") -> OrgUnitQuota:
    return OrgUnitQuota(
        id="sales",
        tenant=tenant,
        org_unit="sales",
        concurrent_runs=2,
        budget={"eur": 250.0},
        check_every_seconds=600,
        configured_at=AT,
    )


def catalogue_installation(tenant: str = "t") -> CatalogueInstallation:
    return CatalogueInstallation.model_validate(
        {
            "id": "connector.mail",
            "tenant": tenant,
            "catalogue": "example",
            "entry": json.loads(
                (
                    Path(__file__).resolve().parents[3]
                    / "contracts/catalogue/v1/examples/entry/valid/a-reference-connector-image.json"
                ).read_text(encoding="utf-8")
            ),
            "author": "the project",
            "installed_at": AT,
            "actor": "idn_ada",
            "evidence": "sha256:" + "c" * 64,
            "adapter": "connector.mail",
        }
    )


def case_answer(tenant: str = "t") -> CaseAnswer:
    return CaseAnswer(
        id=case_key("support-reply", "ticket-17"),
        tenant=tenant,
        process="support-reply",
        case="ticket-17",
        answered_at=AT,
    )


def correction_limits(tenant: str = "t") -> CorrectionLimits:
    return CorrectionLimits(
        id=tenant,
        tenant=tenant,
        raise_decisions=10,
        raise_weeks=2,
        raise_rate=0.1,
        lower_rate=0.3,
        lower_window=timedelta(days=14),
        lower_minimum=3,
        configured_at=AT,
    )


def value_stream(tenant: str = "t") -> ValueStream:
    return ValueStream(
        id="order-to-cash@2",
        tenant=tenant,
        stream="order-to-cash",
        revision=2,
        name="Order to cash",
        kind=StreamKind.CORE,
        trigger="A customer wants to buy",
        outcome="the customer has what they paid for",
        role="sales",
        processes=("order", "invoice"),
        declared_at=AT,
    )


def deadline_rule() -> DeadlineRule:
    return DeadlineRule(
        name="answer",
        start=Start.RUN,
        limit=timedelta(days=1),
        lead=timedelta(hours=4),
        working=True,
        until="settle",
        at_lead=DeadlineAction(kind=ActionKind.REMIND, role="operations"),
        at_limit=DeadlineAction(kind=ActionKind.ESCALATE, role="operations-lead"),
    )


def deadline(tenant: str = "t") -> Deadline:
    """A deadline whose lead action was taken and whose limit has not come (ADR-0133)."""
    return Deadline(
        id=deadline_id("run_1", "answer"),
        tenant=tenant,
        run_id="run_1",
        process_version="six-times-seven@1",
        rule=deadline_rule(),
        started_at=AT,
        due_at=AT + timedelta(days=1),
        lead_at=AT + timedelta(hours=20),
        created_at=AT,
        lead_taken_at=AT + timedelta(hours=20, seconds=3),
    )


def knowledge_entry(tenant: str = "t") -> KnowledgeEntry:
    """A document of a knowledge source read twice, its first version in the history and the
    source no longer showing it at the last reading (ADR-0265 §4)."""
    return KnowledgeEntry(
        id=entry_id("knowledge.documents", "12"),
        tenant=tenant,
        created_at=AT,
        capability="knowledge.documents",
        identifier="12",
        title="Holidays",
        url="https://wiki.example/books/people/page/holidays",
        version="2",
        digest="sha256:" + "b" * 64,
        observed_at=AT + timedelta(days=2),
        held=False,
        earlier=(Observed(version="1", digest="sha256:" + "a" * 64, at=AT),),
    )


def takeover_trial(tenant: str = "t") -> TakeoverTrial:
    """A failed trial of a version's takeover instructions, with what was missing (ADR-0180)."""
    return TakeoverTrial(
        id="tkt_1",
        process_id="six-times-seven",
        process_version="six-times-seven@3",
        role="owner",
        passed=False,
        missing=("where the output is kept",),
        at=AT,
    )


def stage_plan(tenant: str = "t") -> StagePlan:
    """Two stages, the second bounded on every figure (ADR-0137)."""
    return StagePlan.model_validate(
        {
            "id": tenant,
            "tenant": tenant,
            "responsible": "operations",
            "blueprint": "software-operations",
            "stages": [
                Stage.model_validate(
                    {"id": "control-loop", "name": "The control loop", "processes": {"b-9-01": 2}}
                ),
                Stage.model_validate(
                    {
                        "id": "operation-without-handwork",
                        "name": "Operation without handwork",
                        "processes": {"b-1-01": 3, "b-2-01": 2},
                        "condition": {
                            "weeks": 4,
                            "runs": 20,
                            "missed": 0,
                            "incidents": 1,
                            "correction_rate": 0.1,
                            "undecided": 0,
                        },
                    }
                ),
            ],
            "configured_at": AT,
        }
    )


def working_time(tenant: str = "t") -> WorkingTime:
    return WorkingTime(
        id=tenant,
        tenant=tenant,
        zone="Europe/Berlin",
        days=(0, 1, 2, 3),
        begins=time(8, 30),
        ends=time(16, 0),
        holidays=(date(2026, 12, 25),),
        configured_at=AT,
    )


def evaluation(tenant: str = "t") -> Evaluation:
    """An evaluation of a proposal beside the active version, scored and overridden (ADR-0134)."""
    version = process_version(tenant=tenant)
    assert version.evaluation is not None
    return Evaluation.model_validate(
        {
            "id": "evl_1",
            "tenant": tenant,
            "process_id": version.process_id,
            "purpose": "change",
            "version": version.ref,
            "proposal": "prp_1",
            "candidate": f"{version.process_id}@proposal-prp_1",
            "acting_for": "idn_ada",
            "cases": [c.document() for c in version.evaluation.cases],
            "scorers": [s.document() for s in version.evaluation.scorers],
            "runs": [
                {"case": "forty-two", "side": "active", "run_id": "run_a"},
                {
                    "case": "forty-two",
                    "side": "proposed",
                    "run_id": "run_b",
                    "judges": {"compute.1": "run_c"},
                },
                {"case": "personal", "side": "active", "left_out": "it keeps a subject"},
            ],
            "state": "scored",
            "results": [
                {
                    "case": "forty-two",
                    "side": "proposed",
                    "run_id": "run_b",
                    "run_state": "finished",
                    "score": 0.5,
                    "scores": [
                        {
                            "scorer": "prepare-commands.0",
                            "step": "prepare-commands",
                            "method": "rule",
                            "exactness": "exact",
                            "score": 1.0,
                            "how": "rule",
                        },
                        {
                            "scorer": "compute.1",
                            "step": "compute",
                            "method": "llm",
                            "exactness": "tolerant",
                            "score": 0.0,
                            "how": "judge",
                        },
                    ],
                    "models": {"compute": "a-model-20261001"},
                    "seconds": 3.5,
                    "tokens_in": 120,
                    "tokens_out": 8,
                },
                {"case": "personal", "side": "active", "left_out": "it keeps a subject"},
            ],
            "sides": [
                {"side": "active", "version": version.ref, "score": 1.0, "cases": 1, "unscored": 0},
                {
                    "side": "proposed",
                    "version": f"{version.process_id}@proposal-prp_1",
                    "score": 0.5,
                    "cases": 1,
                    "unscored": 0,
                },
            ],
            "verdict": "regressed",
            "tolerance": 0.05,
            "started_at": AT.isoformat(),
            "scored_at": (AT + timedelta(minutes=3)).isoformat(),
            "override": {
                "reason": "the old answer was wrong",
                "at": AT.isoformat(),
            },
        }
    )


def corrected_case(tenant: str = "t") -> CorrectedCase:
    return CorrectedCase(
        id="cor-1",
        tenant=tenant,
        process_id="six-times-seven",
        case=EvaluationCase(id="cor-1", inputs={"message": "late"}, targets={"compute": "42"}),
        state="confirmed",  # type: ignore[arg-type]
        source_run="run_1",
        source_step="compute",
        left_out=("mailbox",),
        proposed_at=AT,
        decided_at=AT + timedelta(hours=1),
    )


def adapter_stop(tenant: str = "t") -> AdapterStop:
    """A stop of an adapter that held and was confirmed, naming the run it halted (ADR-0138)."""
    return AdapterStop(
        id="stp_1",
        tenant=tenant,
        adapter="worker.coding",
        requested_by="idn_operator",
        requested_at=AT,
        created_at=AT,
        state=StopState.CONFIRMED,
        confirmed_at=AT + timedelta(seconds=40),
        stopped=("run_1",),
    )


def skill_version(tenant: str = "t") -> SkillVersion:
    """A version two rounds in, the first passed with its dry run, in production."""
    file = SkillFile(
        name="triage-an-issue",
        description="How to triage an issue of the tracker.",
        instructions="Read the issue, then label it.",
        fields={"license": "MIT"},
        files=("references/labels.md",),
        digest=DIGEST,
    )
    return SkillVersion(
        id="triage-an-issue@2",
        tenant=tenant,
        name="triage-an-issue",
        version="2",
        file=file,
        origin=SkillOrigin(
            kind=OriginKind.RECURRING,
            processes=("triage",),
            steps=("triage/label",),
            runs=("run_1", "run_2", "run_3"),
            corrections=3,
        ),
        stage=SkillStage.PRODUCTION,
        history=(
            StageChange(stage=SkillStage.DRAFT, at=AT, reason="recurring"),
            StageChange(stage=SkillStage.EVALUATED, at=AT + timedelta(days=1), reason="round"),
        ),
        rounds=(
            Round(
                id="rnd_1",
                evaluations=("evl_1",),
                state=RoundState.PASSED,
                score=0.9,
                dry_run=True,
                started_at=AT,
                scored_at=AT + timedelta(hours=1),
            ),
            Round(id="rnd_2", evaluations=("evl_2",), started_at=AT + timedelta(days=1)),
        ),
        measurements=(
            Measurement(source="round", evaluation="rnd_1", score=0.9, at=AT + timedelta(hours=1)),
        ),
        predecessor="triage-an-issue@1",
        registered_at=AT,
    )


def skill_policy(tenant: str = "t") -> SkillPolicy:
    return SkillPolicy(tenant=tenant, floor=12, exact_factor=3, n=15)


def agent_core(tenant: str = "t") -> AgentCore:
    return AgentCore(
        id="inbox@2",
        tenant=tenant,
        agent="inbox",
        version="2",
        purpose="Order the inbox by what needs an answer first.",
        instructions="Read each message and say how soon it needs an answer.",
        flow="inbox-order",
        model="drafting",
        autonomy_level=2,
        grants=Grants(
            sources=("handbook",),
            connectors=("mail",),
            tools=("mail.read", "mail.label"),
            formats=("list",),
            approval_limit=Decimal("500"),
        ),
        state=CoreState.ACTIVE,
        verdicts={"inbox:sales@1": "passed"},
        proposed_at=AT,
    )


def role_profile(tenant: str = "t") -> RoleProfile:
    return RoleProfile(
        id="inbox:sales@1",
        tenant=tenant,
        agent="inbox",
        role="sales",
        version="1",
        grants=Grants(tools=("mail.read",), approval_limit=Decimal("100")),
        vocabulary=("lead", "quote"),
        tone="brief",
        set_at=AT,
    )


def catalogue_share(tenant: str = "t") -> CatalogueShare:
    return CatalogueShare(
        id="model:model.local",
        tenant=tenant,
        kind=ShareKind.MODEL,
        subject="model.local",
        owner="idn_owner",
        purpose="Drafts replies for the support team",
        circles=(f"{tenant}/support", "identity:idn_owner"),
        location="own",
        cost_model="per_hardware_time",
        origin=Origin.TRAINED,
        version="sha256:" + "a" * 64,
        evaluations=("evl_first",),
        shared_at=AT,
        shared_by="idn_owner",
    )


def caller_credential(tenant: str = "t") -> CallerCredential:
    return CallerCredential(
        id="idn_a:TICKETS_TOKEN",
        tenant=tenant,
        identity="idn_a",
        name="TICKETS_TOKEN",
        suffix="IDN_A",
        bound_at=AT,
    )


def skill_ownership(tenant: str = "t") -> SkillOwnership:
    return SkillOwnership(id="mine@1", tenant=tenant, owner="idn_t")


def run_steering(tenant: str = "t") -> RunSteering:
    """A pause asked of a run, with the thread its confirmation is said in (ADR-0236)."""
    return RunSteering(
        id="run_1",
        tenant=tenant,
        kind=SteeringKind.PAUSE,
        requested_by="idn_p",
        requested_at=AT,
        reply=SteeringReply(channel="channel.chat", address="C1", thread="1.1"),
    )


def plan_draft(tenant: str = "t") -> PlanDraft:
    """A plan draft at its second version, with an estimate and its basis (ADR-0237)."""
    return PlanDraft(
        id="pld_1",
        tenant=tenant,
        command_id="cmd_1",
        version=2,
        goal="answer supplier invoices",
        steps=(
            Step(
                id="a", method=Method.RULE, reason="r", rejected=(), exactness=ExactnessClass.EXACT
            ),
        ),
        due=AT,
        autonomy_level=2,
        autonomy_reason="a person confirms every reply",
        estimates=(Estimate(step_id="a", figure=0.5, basis="the last 30 runs"),),
        changed_by="idn_p",
        changed_at=AT,
    )


def coach_settings(tenant: str = "t") -> CoachSettings:
    return CoachSettings(id="idn_p", tenant=tenant, hints_per_week=3, observed_since=AT)


def coach_hint(tenant: str = "t") -> CoachHint:
    return CoachHint(
        id="idn_p:abc",
        tenant=tenant,
        identity="idn_p",
        pattern="abc",
        says="You ask this every Monday.",
        procedure='every Monday: "summarise"',
        offered_at=AT,
    )


def coach_policy(tenant: str = "t") -> CoachPolicy:
    return CoachPolicy(id=tenant, lasting_days=14)


def view_configuration(tenant: str = "t") -> Any:
    """Two views, one given to a person beyond their roles (ADR-0241)."""
    from taktus.components.reporting.domain.model.views import ViewConfiguration

    return ViewConfiguration.model_validate(
        {
            "id": tenant,
            "tenant": tenant,
            "configured_at": AT.isoformat(),
            "views": [
                {
                    "id": "team",
                    "title": "Team",
                    "figures": ["value.runs_ended"],
                    "roles": ["lead"],
                    "persons": ["idn_ada"],
                    "group_by": "process",
                },
            ],
            "entitlements": {"value.runs_ended": ["lead", "owner"]},
            "depth": {"lead": "short"},
            "language": {"lead": "de"},
        }
    )


def report_definition(tenant: str = "t") -> Any:
    from taktus.components.reporting.domain.model.views import ReportDefinition

    return ReportDefinition(
        id="weekly-lead",
        tenant=tenant,
        reader_role="lead",
        trigger="schedule",
        every="week",
        hour=7,
        weekday=0,
        channel="channel.chat",
        address="C1",
        set_at=AT,
        last_slot="2026-W40",
    )


def own_view(tenant: str = "t") -> Any:
    from taktus.components.reporting.domain.model.views import Goal, OwnView

    return OwnView(
        id="idn_ada",
        tenant=tenant,
        reader="idn_ada",
        shared_with=("lead",),
        goals=(Goal(title="Fridays free", hours_per_week=4),),
        line="week",
        channel="channel.chat",
        address="D1",
        set_at=AT,
        last_slot="2026-W40",
    )


def value_basis(tenant: str = "t") -> Any:
    from taktus.components.value.domain.model import ValueBasis

    return ValueBasis.model_validate(
        {
            "id": "v000001",
            "tenant": tenant,
            "version": 1,
            "set_at": AT.isoformat(),
            "currency": "EUR",
            "pay": [{"role": "accounting", "per_hour": 55.5}],
            "processes": [
                {
                    "process": "invoice",
                    "minutes_by_hand": 12,
                    "roles_by_hand": ["accounting"],
                    "learn_hours": 3,
                    "response_minutes_by_hand": 600,
                    "relevance": "critical",
                    "licence_per_month": 20,
                    "investment": 900,
                }
            ],
            "targets": [{"process": "invoice", "figure": "value.quality", "low": 0.95}],
            "plan": [{"unit": "t/finance", "maturity": 0.6, "due": "2027-06-30"}],
            "backlog": [
                {
                    "id": "dunning",
                    "unit": "t/finance",
                    "title": "Dunning",
                    "hours_per_month": 8,
                    "basis": "two reminders a day by hand",
                }
            ],
        }
    )


def discovered_process(tenant: str = "t") -> Any:
    from taktus.components.value.domain.model import DiscoveredProcess

    return DiscoveredProcess(
        id="dsc_1",
        tenant=tenant,
        title="Friday bank check",
        origin="interview",
        found="the open invoices are checked against the bank every Friday",
        stage="valued",
        description="What: the check",
        owner_role="accounting",
        minutes_by_hand=45,
        at=AT,
    )


def _chain() -> Any:
    from taktus.components.process.domain.model.chain import Chain

    return Chain.model_validate(
        {
            "id": "procure-to-pay",
            "name": "Procure to pay",
            "links": [
                {"process_version": "purchase-order@1"},
                {
                    "process_version": "book-invoice@1",
                    "handover": [
                        {
                            "input": "order",
                            "step": "order",
                            "select": "number",
                            "clause": "the invoice is booked against its order",
                        }
                    ],
                },
            ],
            "slo": {"latency": "PT2H", "completion": 0.9},
            "escalation": {"role": "accounting", "react_within": "PT4H", "path": "channel"},
        }
    )


def declared_chain(tenant: str = "t") -> Any:
    from taktus.components.process.domain.model.chain import DeclaredChain

    return DeclaredChain(id="procure-to-pay", chain=_chain(), declared_at=AT)


def chain_run(tenant: str = "t") -> Any:
    from taktus.components.process.domain.model.chain import ChainRun, ChainState

    return ChainRun(
        id="chr_procure-to-pay_1",
        chain=_chain(),
        state=ChainState.FINISHED,
        started_at=AT,
        updated_at=AT,
        link=1,
        runs=("run_1", "run_2"),
        handovers=("sha256:" + "a" * 64,),
        reason="stopped by a person",
        missing=("amount",),
        ended_at=AT,
        measured="met",
    )


def conversation(tenant: str = "t") -> Any:
    from taktus.components.command.domain.model.conversation import (
        Conversation,
        Exchange,
        ProposedAct,
    )

    return Conversation(
        id="cnv_1",
        tenant=tenant,
        participant="idn_ada",
        opened_at=AT,
        turns=(
            Exchange(at=AT, channel="channel.web", speaker="person", text="plan the invoices"),
            Exchange(
                at=AT, channel="channel.web", speaker="taktus", text="Open a plan?", act="act_1"
            ),
        ),
        acts=(
            ProposedAct(
                id="act_1",
                act="open_plan",
                arguments={"said": "plan the invoices"},
                read_back="Open a plan draft for: plan the invoices.",
                channel="channel.web",
                asked_at=AT,
            ),
        ),
        reply={"channel": "channel.chat", "address": "C1"},
    )


def org_structure(tenant: str = "t") -> OrgStructure:
    return OrgStructure(id=tenant, tenant=tenant, levels=("company", "area", "team", "project"))


def structure_unit(tenant: str = "t") -> StructureUnit:
    """A private project with a reference (ADR-0276)."""
    return StructureUnit(
        id="notes",
        tenant=tenant,
        name="My notes",
        level=3,
        parent=tenant,
        members=("idn_p",),
        private=True,
        owner="idn_p",
        circle=Circle.ALONE,
        references=(Reference(kind="ticket", link="https://tickets.example.org/1"),),
        created_by="idn_p",
        created_at=AT,
    )


def placement(tenant: str = "t") -> Placement:
    return Placement(
        id="process:invoices",
        tenant=tenant,
        kind=PlacedKind.PROCESS,
        object="invoices",
        unit="notes",
        placed_by="idn_p",
        placed_at=AT,
    )


def filing(tenant: str = "t") -> Filing:
    return Filing(
        id="process:invoices",
        tenant=tenant,
        kind=PlacedKind.PROCESS,
        object="invoices",
        unit="notes",
        places=(Place(kind=PlaceKind.KNOWLEDGE, link="https://wiki.example.org/x"),),
        set_up_by="idn_p",
        filed_at=AT,
    )


def knowledge_home(tenant: str = "t") -> KnowledgeHome:
    return KnowledgeHome(id=tenant, tenant=tenant, base="https://wiki.example.org")


def project_session(tenant: str = "t") -> ProjectSession:
    source = Source(title="Handbook", link="https://wiki.example.org/handbook")
    return ProjectSession(
        id="ses_1",
        tenant=tenant,
        project="notes",
        participant="idn_p",
        opened_at=AT,
        turns=(
            Turn(at=AT, channel="channel.web", speaker="participant", text="When?"),
            Turn(
                at=AT,
                channel="channel.web",
                speaker="taktus",
                statements=(Statement(text="Thursdays.", source=source),),
            ),
        ),
        outcomes=(Outcome(kind=OutcomeKind.PLAN, ref="pld_1", summary="release", at=AT),),
    )


def configuration_change(tenant: str = "t") -> ConfigurationChange:
    return ConfigurationChange(
        id="pld_1@v1#1",
        tenant=tenant,
        plan_id="pld_1@v1",
        position=1,
        identity="idn_p",
        capability="tickets.projects",
        action=Action(operation="tickets.projects.create", input={"key": "WEB"}),
        reverse=Action(operation="tickets.projects.delete", input={"key": "WEB"}),
        instruction="Create the project WEB.",
        undo=Undo(before={"exists": False}),
        changed_at=AT,
    )

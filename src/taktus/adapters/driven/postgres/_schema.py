"""The tables, as SQLAlchemy Core metadata: what the adapter's statements are written against.

The migrations under `migrations/` create the same tables with explicit DDL; this module is the
current shape, the migrations are the history. `tests/adapters/persistence` compares the two and
fails on any drift. Everything the database enforces beyond columns — row-level security, the
append-only ledger, the immutable provenance, the claiming functions, the application role —
lives in the migrations alone, because it is not part of a statement's shape.

Rules the layout follows:

- every table carries `tenant` (ADR-0020), and every primary key starts with it;
- a foreign key never crosses a component boundary (ADR-0016): `run` names its plan by id,
  `plan` its command, `process_version` its process — but nothing in the database ties them,
  so that a component's data can move to a store of its own without a migration elsewhere;
- inside an aggregate, children hang off their parent with `ON DELETE CASCADE` and are replaced
  with it;
- what is a *copy* is stored as a document: the steps of a plan and of a run are copies of the
  process version's steps, kept so that the run can be replayed from its own record, and are
  JSON columns; the process version's own steps are rows, because they are the source.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    Numeric,
    PrimaryKeyConstraint,
    Table,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB

metadata = MetaData()


def _tenant() -> Column[str]:
    return Column("tenant", Text, ForeignKey("tenant.id"), nullable=False)


def _at(name: str, *, nullable: bool = False) -> Column[datetime]:
    return Column(name, DateTime(timezone=True), nullable=nullable)


tenant = Table(
    "tenant",
    metadata,
    Column("id", Text, primary_key=True),
    Column("name", Text, nullable=False),
    _at("created_at"),
    Column("lock_key", Integer, Identity(always=True), unique=True),
)

# --- process ------------------------------------------------------------------------------------

process = Table(
    "process",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("description", Text),
    Column("active_version", Text),
    Column("activated_by", Text),
    _at("activated_at", nullable=True),  # ADR-0048 §6
    PrimaryKeyConstraint("tenant", "id"),
)

process_version = Table(
    "process_version",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # process_id@version, how the ledger names it
    Column("process_id", Text, nullable=False),
    Column("version", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("autonomy_level", Integer, nullable=False),  # the level alone, for a query
    Column("autonomy", JSONB, nullable=False),  # level, reason, toward_next (ADR-0026)
    Column("triggers", JSONB, nullable=False),
    Column("slo", JSONB),
    Column("expect", JSONB),  # when a run is expected (ADR-0107)
    Column("work", JSONB, nullable=False),
    Column("limits", JSONB),
    Column("open_work", JSONB),  # the caps on open work, by kind (ADR-0132)
    Column("deadlines", JSONB),  # the deadlines of each run, by name (ADR-0133)
    Column("evaluation", JSONB),  # the cases, the scorers and their schedule (ADR-0134)
    Column("takeover", JSONB),  # how a person runs it without Taktus (ADR-0180)
    Column("case_input", Text),  # the input that names a run's case (ADR-0216)
    Column("escalation", JSONB),  # whom a failure's escalation reaches, and how soon (ADR-0252)
    Column("heal_limit", Integer),  # the heals before a failure is said; null is three (ADR-0254)
    Column("frame", JSONB),  # what Taktus may change on its own (ADR-0255)
    Column("change_record", JSONB),  # what led Taktus to a version within the frame (ADR-0255)
    Column("control", JSONB),  # where the control sits; null is Taktus's (ADR-0272)
    Column("contracts", JSONB),  # the data contract of every partner exchange (ADR-0273)
    Column("tolerances", JSONB),  # the tolerance of a variable step before cases (ADR-0300)
    Column("visibility", Text),  # who reads its runs; null is `process` (ADR-0339)
    Column("inputs", JSONB, nullable=False),
    Column("author", Text),
    Column("reason", Text),
    PrimaryKeyConstraint("tenant", "id"),
    UniqueConstraint("tenant", "process_id", "version", name="process_version_unique"),
)

# --- identity -----------------------------------------------------------------------------------

identity_table = Table(
    "identity",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("org_path", JSONB, nullable=False),
    Column("roles", JSONB, nullable=False, server_default=text("'[]'::jsonb")),
    Column("key_digest", Text),
    Column("agent_key_digest", Text),  # the agent key of ADR-0131; the key is kept nowhere
    _at("created_at"),
    PrimaryKeyConstraint("tenant", "id"),
)

channel_link = Table(
    "channel_link",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # derived from channel and account: one per account
    Column("channel", Text, nullable=False),
    Column("account", Text, nullable=False),
    Column("identity", Text, nullable=False),
    Column("origin", Text, nullable=False),
    _at("linked_at"),
    _at("revoked_at", nullable=True),
    Column("revoked_by", Text),
    PrimaryKeyConstraint("tenant", "id"),
)

link_code = Table(
    "link_code",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # the digest of the code; the code is kept nowhere
    Column("identity", Text, nullable=False),
    Column("channel", Text, nullable=False),
    _at("created_at"),
    _at("expires_at"),
    _at("used_at", nullable=True),
    PrimaryKeyConstraint("tenant", "id"),
)

browser_session = Table(
    "browser_session",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # the digest of the token; the token is kept nowhere
    Column("identity", Text, nullable=False),
    Column("key_digest", Text, nullable=False),
    _at("created_at"),
    _at("expires_at"),
    _at("ended_at", nullable=True),
    PrimaryKeyConstraint("tenant", "id"),
)
"""A sign-in of the web app (ADR-0119)."""

role_rights = Table(
    "role_rights",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # the role
    Column("rights", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""The rights each role of a tenant holds on the MCP surface (ADR-0131 §3)."""

# --- anchors and decisions (ADR-0042) -------------------------------------------------------------

anchor_configuration = Table(
    "anchor_configuration",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # the tenant: one configuration each
    Column("anchors", JSONB, nullable=False),
    Column("risk_classes", JSONB, nullable=False),
    Column("levels", JSONB),  # the ceiling of each risk class (ADR-0170); NULL: none
    _at("configured_at", nullable=True),
    Column("configured_by", Text),
    PrimaryKeyConstraint("tenant", "id"),
)

decision_request = Table(
    "decision_request",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("decider", Text, nullable=False),  # a role, never a person
    Column("anchor", Text),
    Column("status", Text, nullable=False),
    Column("run_id", Text, nullable=False),
    _at("raised_at"),
    Column("request", JSONB, nullable=False),  # DecisionRequest.json
    Column("answered_by", Text),
    _at("answered_at", nullable=True),
    Column("reflection", Text),
    Column("decided_by", Text),
    _at("decided_at", nullable=True),
    PrimaryKeyConstraint("tenant", "id"),
    Index("decision_request_status", "tenant", "status"),
)

register_entry = Table(
    "register_entry",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("request_id", Text, nullable=False),
    Column("run_id", Text, nullable=False),
    Column("step_id", Text, nullable=False),
    Column("entry", JSONB, nullable=False),
    _at("decided_at"),
    PrimaryKeyConstraint("tenant", "id"),
)

decision_rule = Table(
    "decision_rule",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("status", Text, nullable=False),
    _at("created_at"),
    Column("rule", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per rule from precedent a tenant was proposed (ADR-0161)."""

owner_channel = Table(
    "owner_channel",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # the tenant: one channel each
    Column("channel", JSONB, nullable=False),
    _at("configured_at"),
    PrimaryKeyConstraint("tenant", "id"),
)

report = Table(
    "report",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("kind", Text, nullable=False),
    Column("state", Text, nullable=False),
    Column("due", Date, nullable=False),
    _at("raised_at"),
    Column("report", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
    Index("report_state", "tenant", "state"),
)

proposal = Table(
    "proposal",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("process_id", Text, nullable=False),
    Column("state", Text, nullable=False),
    _at("created_at"),
    Column("proposal", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
    Index("proposal_process", "tenant", "process_id"),
)

evaluation = Table(
    "evaluation",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("process_id", Text, nullable=False),
    Column("state", Text, nullable=False),
    _at("started_at"),
    Column("evaluation", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
    Index("evaluation_process", "tenant", "process_id"),
)

# --- skills and shared agents (ADR-0162, ADR-0163) ----------------------------------------------

skill_version = Table(
    "skill_version",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("stage", Text, nullable=False),
    _at("registered_at"),
    Column("skill", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
    Index("skill_version_name", "tenant", "name"),
)

skill_ownership = Table(
    "skill_ownership",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("owner", Text, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""Whose own use a skill version was drawn from, apart from its scores (ADR-0162 §1)."""

skill_policy = Table(
    "skill_policy",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("policy", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)

agent_core = Table(
    "agent_core",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("agent", Text, nullable=False),
    Column("state", Text, nullable=False),
    _at("proposed_at"),
    Column("core", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)

role_profile = Table(
    "role_profile",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("agent", Text, nullable=False),
    Column("role", Text, nullable=False),
    _at("set_at"),
    Column("profile", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)

catalogue_share = Table(
    "catalogue_share",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("kind", Text, nullable=False),
    Column("subject", Text, nullable=False),
    Column("state", Text, nullable=False),
    _at("shared_at"),
    Column("share", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)

caller_credential = Table(
    "caller_credential",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("identity", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("suffix", Text, nullable=False),
    _at("bound_at"),
    PrimaryKeyConstraint("tenant", "id"),
)

corrected_case = Table(
    "corrected_case",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("process_id", Text, nullable=False),
    Column("state", Text, nullable=False),
    _at("proposed_at"),
    Column("corrected_case", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
    Index("corrected_case_process", "tenant", "process_id"),
)

pending_act = Table(
    "pending_act",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("state", Text, nullable=False),
    _at("asked_at"),
    Column("act", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)

backup_outcome = Table(
    "backup_outcome",
    metadata,
    _tenant(),
    Column("name", Text, nullable=False),
    _at("at"),
    Column("outcome", Text, nullable=False),
    Column("reason", Text),
    PrimaryKeyConstraint("tenant", "name"),
    Index("backup_outcome_newest", "tenant", "at"),
)
"""Written by the backup program, read by the instance (ADR-0106)."""

incident = Table(
    "incident",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    # run.missing, run.overdue (ADR-0107); anchor.breach, corrections.rate (ADR-0110)
    Column("kind", Text, nullable=False),
    Column("process_id", Text, nullable=False),
    Column("state", Text, nullable=False),
    _at("raised_at"),
    Column("incident", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
    Index("incident_state", "tenant", "state"),
)

watch_configuration = Table(
    "watch_configuration",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    _at("configured_at"),
    Column("configuration", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)

stage_plan = Table(
    "stage_plan",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    _at("configured_at"),
    Column("plan", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per tenant that declared its stages (ADR-0137). A stage's state is the ledger's."""

value_stream = Table(
    "value_stream",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # <stream>@<revision>
    Column("stream", Text, nullable=False),
    Column("revision", Integer, nullable=False),
    _at("declared_at"),
    Column("definition", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per revision of a value stream (ADR-0159 §4); a revision is never overwritten."""

deadline = Table(
    "deadline",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("run_id", Text, nullable=False),
    Column("state", Text, nullable=False),  # open, met (ADR-0133)
    _at("due_at"),
    Column("deadline", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
    Index("deadline_state_due", "tenant", "state", "due_at"),
)
"""One row per deadline started for a run (ADR-0133). A row is never deleted: its state moves
on."""

adapter_stop = Table(
    "adapter_stop",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("adapter", Text, nullable=False),
    Column("state", Text, nullable=False),  # holding, confirmed, lifted (ADR-0138)
    _at("requested_at"),
    Column("stop", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
    Index("adapter_stop_state", "tenant", "state"),
)
"""One row per stop of an adapter a person requested (ADR-0138). A row is never deleted: its
state moves on."""

scoped_stop = Table(
    "scoped_stop",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("scope", Text, nullable=False),  # process, tenant (ADR-0256)
    Column("process", Text, nullable=True),
    Column("state", Text, nullable=False),  # holding, confirmed, lifted
    _at("requested_at"),
    Column("stop", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
    Index("scoped_stop_state", "tenant", "state"),
)
"""One row per stop of a process or of a tenant, by a person or a rule (ADR-0256). A row is
never deleted: its state moves on. Kept apart from `adapter_stop`, which the previous release
reads (ADR-0093)."""

domain = Table(
    "domain",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("owner", Text, nullable=True),  # None while the domain has no owner (ADR-0259)
    Column("domain", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per domain a tenant instantiated, with its owner (ADR-0259). A row is never
deleted: its owner moves on."""

tenant_month_budget = Table(
    "tenant_month_budget",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("budget", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per tenant that set a monthly budget across all its runs (ADR-0260)."""

unit_limit = Table(
    "unit_limit",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("unit_limit", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per limit of a unit of the structure, under its name; never deleted (ADR-0282)."""

limit_watch = Table(
    "limit_watch",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("watch", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per tenant that set its watch over limits that do harm (ADR-0282 §4)."""

working_time = Table(
    "working_time",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    _at("configured_at"),
    Column("working_time", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per tenant that set its working time (ADR-0133 §4)."""

corridor = Table(
    "corridor",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # <signal>@<version> (ADR-0109)
    Column("signal", Text, nullable=False),
    Column("version", Integer, nullable=False),
    _at("changed_at"),
    Column("corridor", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per version of a corridor, written once and never changed (ADR-0109 §3)."""

correction_limits = Table(
    "correction_limits",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    _at("configured_at"),
    Column("limits", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per tenant that set its correction limits (ADR-0110)."""

residency_rule = Table(
    "residency_rule",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    _at("configured_at"),
    Column("rule", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per tenant that set its residency rule (ADR-0116)."""

source_declaration = Table(
    "source_declaration",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    _at("configured_at"),
    Column("declaration", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per tenant that declared its sources (ADR-0130)."""

takeover_trial = Table(
    "takeover_trial",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("process_id", Text, nullable=False),
    Column("process_version", Text, nullable=False),
    _at("at"),
    Column("trial", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per trial of a version's takeover instructions (ADR-0180 §3); a role, never a
person; never changed."""

run_steering = Table(
    "run_steering",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # the run's identifier
    Column("kind", Text, nullable=False),  # pause, cancel
    Column("state", Text, nullable=False),  # asked, took_effect, confirmed
    _at("requested_at"),
    Column("steering", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per run a person asked to pause or cancel: the request asked last (ADR-0236)."""

plan_draft = Table(
    "plan_draft",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("version", Integer, nullable=False),
    _at("changed_at"),
    Column("draft", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per plan worked out in dialogue, at its current version (ADR-0237); the versions
before it are named by the ledger's `plan.revised` and, once commissioned, kept as plans."""

coach_settings = Table(
    "coach_settings",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # the identity the settings belong to
    Column("settings", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per person who has a coach (ADR-0240); read and changed only by that person."""

coach_hint = Table(
    "coach_hint",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("identity", Text, nullable=False),
    Column("state", Text, nullable=False),  # offered, dismissed, accepted
    _at("offered_at"),
    Column("hint", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per hint offered to a person (ADR-0240); never deleted, its state moves on."""

coach_policy = Table(
    "coach_policy",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("policy", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per tenant that configured the coach's period (ADR-0240)."""

org_structure = Table(
    "org_structure",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("structure", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""A tenant's named levels (ADR-0275)."""

structure_unit = Table(
    "structure_unit",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("unit", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One unit of a tenant's structure, a project among them (ADR-0275, ADR-0276)."""

placement = Table(
    "placement",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("placement", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One object in one unit (ADR-0275)."""

filing = Table(
    "filing",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("filing", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""Where something Taktus set up is documented (ADR-0275 §7)."""

knowledge_home = Table(
    "knowledge_home",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("home", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""A unit's knowledge system, the record of its documentation (ADR-0275 §7)."""

project_session = Table(
    "project_session",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("session", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One participant's session in one project (ADR-0277)."""

configuration_change = Table(
    "configuration_change",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("change", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One change a commissioned plan makes in a target system (ADR-0278)."""


def _created_document_table(name: str) -> Table:
    return Table(
        name,
        metadata,
        _tenant(),
        Column("id", Text, nullable=False),
        _at("created_at"),
        Column("document", JSONB, nullable=False),
        PrimaryKeyConstraint("tenant", "id"),
    )


connection_grant = _created_document_table("connection_grant")
"""One row per grant made on a connection (UC-5.6); withdrawn by a later row, never deleted."""

knowledge_entry = _created_document_table("knowledge_entry")
"""One row per place of a connected source that was read (UC-5.5): its reference, link and
digest, never its content."""

domain_instance = _created_document_table("domain_instance")
"""One row per domain instantiated from a blueprint (UC-15.1)."""

subject_request = Table(
    "subject_request",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("kind", Text, nullable=False),  # access, rectification, erasure, portability
    Column("state", Text, nullable=False),  # prepared, carried_out, withdrawn
    _at("created_at"),
    Column("request", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per data-protection request (ADR-0176); never deleted, its state moves on."""

message_rules = Table(
    "message_rules",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    _at("configured_at"),
    Column("rules", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per tenant that configured its rules for outward messages (ADR-0142)."""

catalogue_installation = Table(
    "catalogue_installation",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # the adapter identifier, or process.<id> for a bundle
    _at("installed_at"),
    Column("installation", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per entry a tenant installed from a catalogue, with its origin (ADR-0175)."""

org_unit_quota = Table(
    "org_unit_quota",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # the unit
    _at("configured_at"),
    Column("quota", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per unit a tenant set a quota for (ADR-0166)."""

org_unit_spend = Table(
    "org_unit_spend",
    metadata,
    _tenant(),
    Column("org_unit", Text, nullable=False),
    Column("month", Text, nullable=False),
    Column("currency", Text, nullable=False),
    Column("committed", Numeric, nullable=False),
    PrimaryKeyConstraint("tenant", "org_unit", "month", "currency"),
)
"""What a unit's runs committed in a month, per currency (ADR-0166)."""

case_answer = Table(
    "case_answer",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("process", Text, nullable=False),
    _at("answered_at"),
    Column("answer", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)
"""One row per case of a process a person answered in (ADR-0142 §9)."""

# --- the trace inside a step (ADR-0135) -----------------------------------------------------

step_trace = Table(
    "step_trace",
    metadata,
    _tenant(),
    Column("run_id", Text, nullable=False),
    Column("step_id", Text, nullable=False),
    Column("assignment_id", Text, nullable=False),
    Column("seq", Integer, nullable=False),
    Column("position", Integer, nullable=False),
    _at("ts"),
    Column("type", Text, nullable=False),
    Column("detail", JSONB, nullable=False),
    _at("recorded_at"),
    PrimaryKeyConstraint("tenant", "run_id", "step_id", "assignment_id", "seq"),
    Index("step_trace_position", "tenant", "run_id", "step_id", "position"),
    Index("step_trace_recorded", "tenant", "recorded_at"),
)
"""One row per event a worker reported in a step, masked; deleted when its retention ends."""

step_trace_share = Table(
    "step_trace_share",
    metadata,
    _tenant(),
    Column("run_id", Text, nullable=False),
    Column("step_id", Text, nullable=False),
    Column("role", Text, nullable=False),
    PrimaryKeyConstraint("tenant", "run_id", "step_id", "role"),
)
"""One row per role a step's trace is shared with; never a person."""

trace_retention = Table(
    "trace_retention",
    metadata,
    _tenant(),
    Column("days", Integer, nullable=False),
    _at("configured_at"),
    PrimaryKeyConstraint("tenant"),
)
"""One row per tenant that set how long its traces are kept."""

trigger_state = Table(
    "trigger_state",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # <process>:<trigger key>
    Column("process_id", Text, nullable=False),
    Column("schedule", Text, nullable=False),
    _at("armed_at"),
    _at("fired_slot", nullable=True),
    _at("fired_at", nullable=True),
    Column("runs", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "id"),
)

step = Table(
    "step",
    metadata,
    _tenant(),
    Column("version_id", Text, nullable=False),
    Column("id", Text, nullable=False),
    Column("position", Integer, nullable=False),
    Column("method", Text, nullable=False),
    Column("reason", Text, nullable=False),
    Column("rejected", JSONB, nullable=False),
    Column("exactness", Text),
    Column("checks", JSONB),
    Column("fallback", JSONB),
    Column("model", Text),
    Column("requires", JSONB),
    Column("depends_on", JSONB),
    PrimaryKeyConstraint("tenant", "version_id", "id"),
    ForeignKeyConstraint(
        ["tenant", "version_id"],
        ["process_version.tenant", "process_version.id"],
        ondelete="CASCADE",
        name="step_version",
    ),
)

# --- command --------------------------------------------------------------------------------------

command = Table(
    "command",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("channel", Text, nullable=False),
    Column("identity", Text, nullable=False),
    Column("org_path", JSONB, nullable=False),
    Column("intent", JSONB, nullable=False),
    Column("context", JSONB),
    Column("reply_to", JSONB, nullable=False),
    _at("received_at"),
    PrimaryKeyConstraint("tenant", "id"),
)

intake_event = Table(
    "intake_event",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # the source system's delivery identifier
    Column("channel", Text, nullable=False),
    Column("event", Text, nullable=False),
    Column("sender_account", Text, nullable=False),
    Column("sender_kind", Text, nullable=False),
    Column("intent", Text, nullable=False),
    Column("context", JSONB, nullable=False),
    Column("reply_channel", Text, nullable=False),
    Column("reply_address", Text, nullable=False),
    Column("reply_thread", Text),
    _at("occurred_at"),
    _at("received_at"),
    Column("status", Text, nullable=False),
    Column("command_id", Text),  # set when completed: the command this event became
    _at("completed_at", nullable=True),
    PrimaryKeyConstraint("tenant", "id"),
    Index("intake_event_received", "tenant", "received_at"),
)

plan = Table(
    "plan",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("command_id", Text, nullable=False),
    Column("goal", Text, nullable=False),
    Column("autonomy_level", Integer, nullable=False),
    _at("due", nullable=True),
    Column("steps", JSONB, nullable=False),
    Column("results_in", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("commissioned_by", Text),
    _at("commissioned_at", nullable=True),
    PrimaryKeyConstraint("tenant", "id"),
)

# --- catalog --------------------------------------------------------------------------------------

adapter_maturity = Table(
    "adapter_maturity",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),  # the adapter identifier, never a product name
    Column("family", Text, nullable=False),
    _at("conformance_passed_at", nullable=True),  # when the last conformance run passed
    Column("conformance", JSONB),  # the last conformance run, as its document (ADR-0044)
    Column("removal", JSONB),  # the last removal result, as its document
    _at("updated_at"),
    PrimaryKeyConstraint("tenant", "id"),
)

# --- run ------------------------------------------------------------------------------------------

run = Table(
    "run",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("plan_id", Text, nullable=False),
    Column("process_version", Text, nullable=False),
    Column("identity", Text, nullable=False),
    Column("autonomy_level", Integer, nullable=False),
    Column("budget", JSONB, nullable=False),
    Column("margin", Float, nullable=False, server_default="0"),
    Column("steps", JSONB, nullable=False),
    Column("work", JSONB, nullable=False),
    Column("inputs", JSONB, nullable=False),
    Column("rehearsal", Boolean, nullable=False),  # ADR-0030
    Column("actions", JSONB, nullable=False, server_default=text("'{}'::jsonb")),  # ADR-0039
    Column("deadlines", JSONB),  # the copy of its version's deadlines (ADR-0133)
    Column("bindings", JSONB),  # purposes bound to one model for this run alone (ADR-0149)
    Column("skills", JSONB),  # the skill versions the run pinned (ADR-0162)
    Column("profile", Text),  # the role profile of a shared agent it serves (ADR-0163)
    Column("org_unit", Text),  # the unit it runs for (ADR-0166)
    Column("org_path", JSONB),  # where it is attributed in the structure (ADR-0282)
    Column("org_unit_month", Text),  # the month it committed its budget to its unit's quota
    Column("classes", JSONB),  # the levels per class of request it took on (ADR-0215)
    Column("case_class", Text),  # the class its class step named (ADR-0215)
    Column("visibility", Text),  # who reads it; null is `process` (ADR-0339)
    Column("state", Text, nullable=False),
    Column("cause", Text),
    Column("reason", Text),
    _at("created_at"),
    _at("updated_at"),
    PrimaryKeyConstraint("tenant", "id"),
    Index("run_state", "tenant", "state"),
    Index("run_created", "tenant", "created_at", "id"),  # ADR-0094
    Index("run_version_created", "tenant", "process_version", "created_at", "id"),  # ADR-0319
)

step_run = Table(
    "step_run",
    metadata,
    _tenant(),
    Column("run_id", Text, nullable=False),
    Column("step_id", Text, nullable=False),
    Column("position", Integer, nullable=False),
    Column("method", Text, nullable=False),
    Column("state", Text, nullable=False),
    Column("attempt", Integer, nullable=False),
    Column("retryable", Boolean),
    Column("adapter", Text),
    Column("assignment_id", Text),
    Column("assignment_open", Boolean, nullable=False, server_default=text("false")),  # ADR-0038
    Column("assignment_seq", Integer, nullable=False, server_default=text("0")),
    Column("estimate", JSONB),
    Column("reservation", JSONB),
    Column("consumption", JSONB),
    Column("reason", Text),
    _at("started_at", nullable=True),
    _at("finished_at", nullable=True),
    _at("waiting_since", nullable=True),  # ADR-0037
    Column("waits", Integer, nullable=False, server_default=text("0")),
    Column("confirmed_by", Text),  # ADR-0039
    Column("block", JSONB),  # ADR-0043
    Column("anchoring", JSONB),  # ADR-0042
    Column("messages", JSONB),  # ADR-0156
    PrimaryKeyConstraint("tenant", "run_id", "step_id"),
    ForeignKeyConstraint(
        ["tenant", "run_id"], ["run.tenant", "run.id"], ondelete="CASCADE", name="step_run_run"
    ),
    Index("step_run_state", "tenant", "state"),  # ADR-0094
)

checkpoint = Table(
    "checkpoint",
    metadata,
    _tenant(),
    Column("run_id", Text, nullable=False),
    Column("step_id", Text, nullable=False),
    Column("ref", Text, nullable=False),
    _at("taken_at"),
    Column("artifact_ids", JSONB, nullable=False),
    Column("result_digest", Text),
    PrimaryKeyConstraint("tenant", "run_id", "step_id"),
    ForeignKeyConstraint(
        ["tenant", "run_id", "step_id"],
        ["step_run.tenant", "step_run.run_id", "step_run.step_id"],
        ondelete="CASCADE",
        name="checkpoint_step_run",
    ),
)

artifact = Table(
    "artifact",
    metadata,
    _tenant(),
    Column("run_id", Text, nullable=False),
    Column("step_id", Text, nullable=False),
    Column("id", Text, nullable=False),
    Column("position", Integer, nullable=False),
    Column("kind", Text, nullable=False),
    Column("digest", Text, nullable=False),
    Column("media_type", Text),
    Column("size_bytes", BigInteger),
    Column("uri", Text),
    Column("title", Text),
    _at("created_at", nullable=True),
    PrimaryKeyConstraint("tenant", "run_id", "step_id", "id"),
    ForeignKeyConstraint(
        ["tenant", "run_id", "step_id"],
        ["step_run.tenant", "step_run.run_id", "step_run.step_id"],
        ondelete="CASCADE",
        name="artifact_step_run",
    ),
)

# --- ledger ---------------------------------------------------------------------------------------

ledger_entry = Table(
    "ledger_entry",
    metadata,
    _tenant(),
    Column("seq", BigInteger, nullable=False),
    _at("ts"),
    Column("kind", Text, nullable=False),
    Column("prev_hash", Text),
    Column("hash", Text, nullable=False),
    Column("refs", JSONB, nullable=False),
    Column("method", Text),
    Column("model", Text),
    Column("adapter", Text),
    Column("consumption", JSONB),
    Column("outcome", Text),
    Column("duration_seconds", Float),  # how long a run took, on run.ended (ADR-0107)
    Column("content_digest", Text),
    Column("rehearsal", Boolean),  # true on every entry of a rehearsal run (ADR-0030)
    # The entry's place in its chain, `tenant` on a run's entry on the tenant's chain, an
    # anchor's bound, and the chain's name: the run, or "" for the tenant's (ADR-0164).
    Column("chain_seq", BigInteger),
    Column("chain", Text),
    Column("through", BigInteger),
    Column("on_chain", Text, nullable=False, server_default=text("''")),
    # Partitioned by month of `ts` (migration 0091), so the key carries it.
    PrimaryKeyConstraint("tenant", "seq", "ts"),
    Index("ledger_entry_run", "tenant", text("(refs ->> 'run_id')")),
    # A process's entries of a kind, by time: what the watcher of expected runs reads
    # (ADR-0107).
    Index(
        "ledger_entry_process",
        "tenant",
        text("(split_part(refs ->> 'process_version', '@', 1))"),
        "kind",
        "ts",
    ),
    # A reader's position is an entry's hash; this finds its sequence number (ADR-0055 §4).
    Index("ledger_entry_hash", "tenant", "hash"),
    # The entries of some kinds, in sequence order, without the others (ADR-0105).
    Index("ledger_entry_kind", "tenant", "kind", "seq"),
    Index("ledger_entry_kind_ts", "tenant", "kind", "ts"),
    # The newest entry of a chain (ADR-0164).
    Index("ledger_entry_chain", "tenant", "on_chain", "seq"),
)

ledger_projection = Table(
    "ledger_projection",
    metadata,
    _tenant(),
    Column("name", Text, nullable=False),
    Column("seq", BigInteger, nullable=False),  # the last ledger entry it read
    Column("state", JSONB, nullable=False),
    PrimaryKeyConstraint("tenant", "name"),
)

LEDGER_CHANNEL = "taktus_ledger"
"""The notification channel every insert into `ledger_entry` notifies, with the tenant as its
payload, from a statement-level trigger (migration 0027, ADR-0055 §2)."""

# --- provenance (ADR-0021) ------------------------------------------------------------------------

provenance = Table(
    "provenance",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("run_id", Text, nullable=False),
    Column("step_id", Text, nullable=False),
    Column("process_version", Text, nullable=False),
    Column("method", Text, nullable=False),
    Column("exactness", Text),
    Column("model", Text),
    Column("prompt", Text),
    Column("adapter", Text),
    Column("adapter_version", Text),
    Column("route", JSONB),
    Column("scope", JSONB),
    Column("inputs", JSONB, nullable=False),
    Column("outputs", JSONB, nullable=False),
    Column("result_digest", Text),
    Column("ledger_seq", BigInteger, nullable=False),
    _at("recorded_at"),
    PrimaryKeyConstraint("tenant", "id"),
    UniqueConstraint("tenant", "run_id", "step_id", name="provenance_once_per_step_run"),
    Index("provenance_run", "tenant", "run_id"),
    # The steps that served a subject's cases, found without reading the rest (ADR-0176 §2).
    Index("provenance_scope_subject", "tenant", text("(scope ->> 'subject')")),
)

# --- queue and outbox (ADR-0002) — created now, used from the daemon on --------------------

job = Table(
    "job",
    metadata,
    _tenant(),
    Column("id", Text, nullable=False),
    Column("kind", Text, nullable=False),
    Column("payload", JSONB, nullable=False),
    _at("available_at"),
    _at("claimed_at", nullable=True),
    Column("claimed_by", Text),
    Column("attempts", Integer, nullable=False, server_default=text("0")),
    Column("deferrals", Integer, nullable=False, server_default=text("0")),  # ADR-0037
    _at("created_at"),
    Column("takeover_by", Text),  # ADR-0128
    Column("takeover_step", Text),
    _at("held_until", nullable=True),
    Column("messages", JSONB),  # ADR-0156
    Column("org_unit", Text),  # the unit the run runs for (ADR-0166)
    _at("quota_held_since", nullable=True),  # first skipped for its unit's quota
    PrimaryKeyConstraint("tenant", "id"),
    Index(
        "job_available",
        "tenant",
        "available_at",
        postgresql_where=text("claimed_at IS NULL"),
    ),
)

outbox = Table(
    "outbox",
    metadata,
    _tenant(),
    Column("id", BigInteger, Identity(always=True), nullable=False),
    Column("topic", Text, nullable=False),
    Column("payload", JSONB, nullable=False),
    _at("created_at"),
    _at("published_at", nullable=True),
    PrimaryKeyConstraint("tenant", "id"),
    Index("outbox_unpublished", "tenant", "id", postgresql_where=text("published_at IS NULL")),
)

# The instance's own, not a tenant's (ADR-0156 §1): the outbound binding's requests in flight.
# Row security admits only a transaction that sets `RELAY_SETTING`.
worker_relay = Table(
    "worker_relay",
    metadata,
    Column("request_id", Text, primary_key=True),
    Column("worker", Text, nullable=False),
    Column("envelope", JSONB, nullable=False),
    _at("created_at"),
    _at("taken_at", nullable=True),
    Column("status", Integer),
    Column("content_type", Text),
    Column("ended", Boolean, nullable=False, server_default=text("false")),
    Column("answers", Integer, nullable=False, server_default=text("0")),
    Index(
        "worker_relay_waiting", "worker", "created_at", postgresql_where=text("taken_at IS NULL")
    ),
)

worker_relay_chunk = Table(
    "worker_relay_chunk",
    metadata,
    Column(
        "request_id",
        Text,
        ForeignKey("worker_relay.request_id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("seq", Integer, nullable=False),
    Column("body", LargeBinary, nullable=False),
    PrimaryKeyConstraint("request_id", "seq"),
)

# A credential looked up before its tenant is known (ADR-0340): the digest of an account key, an
# agent key or a browser session's token, and where it belongs. A tenant's transaction writes
# its own rows; a lookup and the sweep read every tenant's in a transaction that sets
# `CREDENTIALS_SETTING`, as the relay's does `RELAY_SETTING`.
credential_index = Table(
    "credential_index",
    metadata,
    _tenant(),
    Column("digest", Text, nullable=False),
    Column("kind", Text, nullable=False),  # key, agent_key or session
    Column("identity", Text, nullable=False),
    _at("expires_at", nullable=True),
    _at("ended_at", nullable=True),
    PrimaryKeyConstraint("tenant", "digest"),
    Index("credential_index_digest", "digest"),
)

# Every table the application touches, for the grants and the row-level security policies.
TENANT_SCOPED: tuple[Table, ...] = (
    process,
    process_version,
    step,
    command,
    intake_event,
    plan,
    run,
    step_run,
    checkpoint,
    artifact,
    ledger_entry,
    provenance,
    job,
    outbox,
)

APPLICATION_ROLE = "taktus_app"
"""The role the adapter assumes inside every transaction (`SET LOCAL ROLE`). It owns nothing,
cannot log in, sees only the tenant the transaction names, and may not update or delete a
ledger entry or a provenance record. The migrations create it and grant it to the user running
them."""

TENANT_SETTING = "taktus.tenant"
"""The session setting the row-level security policies read: `current_setting('taktus.tenant')`.
Unset, no row is visible."""

REGISTRY_SETTING = "taktus.registry"
"""The session setting the registry's own policy reads (migration 0053, ADR-0104): `on`, and
every row of `tenant` is visible for reading. Only the tenant store's `every` sets it, in a
transaction of its own."""

RELAY_SETTING = "taktus.relay"
"""The session setting the relay's own policy reads (migration 0087, ADR-0156): `on`, and the
outbound binding's tables are visible. Only the relay store sets it, in transactions of its own."""

CREDENTIALS_SETTING = "taktus.credentials"
"""The session setting the credential index's own policies read (migration 0114, ADR-0340):
`on`, and every tenant's rows of `credential_index` may be read and swept. Only the index's
lookup and sweep set it, in transactions of their own."""


def _document_table(name: str) -> Table:
    return Table(
        name,
        metadata,
        _tenant(),
        Column("id", Text, nullable=False),
        _at("at"),
        Column("document", JSONB, nullable=False),
        PrimaryKeyConstraint("tenant", "id"),
    )


view_configuration = _document_table("view_configuration")
"""One row per tenant that configured its views and entitlements (ADR-0241 §2)."""
report_definition = _document_table("report_definition")
"""One row per report definition: reader role, trigger, channel (ADR-0242 §1)."""
own_view = _document_table("own_view")
"""One row per person who set their own view; read for that person alone (ADR-0245 §1)."""
value_basis = _document_table("value_basis")
"""One row per version of a tenant's value basis, written once (ADR-0244 §2)."""
discovered_process = _document_table("discovered_process")
"""One row per discovered process, at its stage (ADR-0245 §2)."""
declared_chain = _document_table("declared_chain")
"""One row per chain a tenant declared, under the chain's identifier (ADR-0301 §1)."""
chain_run = _document_table("chain_run")
"""One row per run of a chain, its state moving on (ADR-0301 §2)."""
conversation = _document_table("conversation")
"""One row per person's conversation with Taktus, its turns and its acts moving on (ADR-0325)."""

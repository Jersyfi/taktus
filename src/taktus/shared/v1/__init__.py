"""Binding of contracts/shared/v1. One module per schema, named after the schema file."""

from taktus.shared.v1.anchor import Anchor, AnchorClass, AnchorScope, AppliesTo, Decider
from taktus.shared.v1.artifact import Artifact, Digest
from taktus.shared.v1.autonomy import ActionAutonomy, Autonomy, ClassAutonomy, ClassLimits
from taktus.shared.v1.autonomy_level import AutonomyLevel
from taktus.shared.v1.capability import Capability, CapabilityPattern
from taktus.shared.v1.check import PARAMETERS, Check, CheckKind, CheckMethod, Reference
from taktus.shared.v1.command import Command, Intent, ReplyTo
from taktus.shared.v1.consumption import (
    PRICE_KINDS,
    QUANTITIES,
    Compression,
    Consumption,
    ConsumptionQuantities,
    CurrencyAmounts,
    ModelName,
    PriceKinds,
    ResourceClass,
    TokensByModel,
    add_tokens_by_model,
)
from taktus.shared.v1.decision_request import (
    AnswerInterpreted,
    DecisionChannel,
    DecisionClass,
    DecisionOption,
    DecisionRequest,
    DecisionStatus,
    LastAnswer,
    RaisedBy,
)
from taktus.shared.v1.exactness_class import ExactnessClass
from taktus.shared.v1.ledger_entry import EGRESS_KINDS, LedgerEntry, LedgerRefs
from taktus.shared.v1.method import (
    EXACT_ADMISSIBLE,
    NON_PRODUCING,
    PINNED,
    PRODUCING,
    VARIABLE,
    Method,
)
from taktus.shared.v1.plan import Commissioned, Plan, PlanResult, PlanStatus
from taktus.shared.v1.provenance import (
    InputKind,
    Provenance,
    ProvenanceInput,
    ProvenanceRoute,
    ProvenanceScope,
    RouteSkip,
)
from taktus.shared.v1.step import Fallback, Rejected, Step, StepId
from taktus.shared.v1.value import Value

__all__ = [
    "EGRESS_KINDS",
    "EXACT_ADMISSIBLE",
    "NON_PRODUCING",
    "PARAMETERS",
    "PINNED",
    "PRICE_KINDS",
    "PRODUCING",
    "QUANTITIES",
    "VARIABLE",
    "ActionAutonomy",
    "Anchor",
    "AnchorClass",
    "AnchorScope",
    "AnswerInterpreted",
    "AppliesTo",
    "Artifact",
    "Autonomy",
    "AutonomyLevel",
    "Capability",
    "CapabilityPattern",
    "Check",
    "CheckKind",
    "CheckMethod",
    "ClassAutonomy",
    "ClassLimits",
    "Command",
    "Commissioned",
    "Compression",
    "Consumption",
    "ConsumptionQuantities",
    "CurrencyAmounts",
    "Decider",
    "DecisionChannel",
    "DecisionClass",
    "DecisionOption",
    "DecisionRequest",
    "DecisionStatus",
    "Digest",
    "ExactnessClass",
    "Fallback",
    "InputKind",
    "Intent",
    "LastAnswer",
    "LedgerEntry",
    "LedgerRefs",
    "Method",
    "ModelName",
    "Plan",
    "PlanResult",
    "PlanStatus",
    "PriceKinds",
    "Provenance",
    "ProvenanceInput",
    "ProvenanceRoute",
    "ProvenanceScope",
    "RaisedBy",
    "Reference",
    "Rejected",
    "ReplyTo",
    "ResourceClass",
    "RouteSkip",
    "Step",
    "StepId",
    "TokensByModel",
    "Value",
    "add_tokens_by_model",
]

"""Who answers a step its run waits for, and with which answers (ADR-0039 as amended, DEC-0245).

A step waits for a person's answer in four ways. At level 2 it waits for a confirmation; at
level 1 for the person to perform its act and report it performed (ADR-0039). A `human` step
waits for a person of its role to perform it, and a step whose model was unsure waits for its
fallback, a person (ADR-0167 §1, ADR-0076). Each takes its own answers.

**Whom a wait is addressed to** is one rule, used by the list of what waits for a reader and by
the gate on the answer alike:

- where the wait names a role, a person who holds that role;
- where it names none, the person on whose behalf the run acts.

Holding a right such as `run.steer` adds nobody: steering a run is not deciding its steps.

A wait that is not a person's to answer here — an anchored act, decided by its decision request
(ADR-0042), or a participant's, answered in their own channel (ADR-0155) — takes no answer.

Pure: the run and the reader in, the answers out.
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Literal

from taktus.components.run.domain.model import block
from taktus.components.run.domain.model.run import Run, RunState, StepRun, StepState
from taktus.shared.v1 import Method

type Answer = Literal["confirm", "performed", "reject"]

ANSWERS: tuple[Answer, ...] = ("confirm", "performed", "reject")

ANSWERED_AS: dict[Answer, str] = {
    "confirm": "step.confirmed",
    "performed": "step.performed",
    "reject": "step.declined",
}
"""The ledger kind each answer is recorded under, with the person as actor."""

_TAKES: dict[str, tuple[Answer, ...]] = {
    block.AWAITING_CONFIRMATION: ("confirm", "reject"),
    block.AWAITING_PERFORMANCE: ("performed", "reject"),
    block.AWAITING_ROLE: ("performed", "reject"),
    block.FELL_BACK: ("performed",),
}
"""The answers each wait on a person takes, by the engine's cause token. A step that fell back
to a person proposes nothing, so nothing of it is rejected (ADR-0076)."""


def answers(step_run: StepRun) -> tuple[Answer, ...]:
    """The answers the step takes now; none where it does not wait for a person's answer here."""
    held = step_run.block
    if step_run.state is not StepState.WAITING_HUMAN or held is None:
        return ()
    if held.awaited is not None:
        return ()  # a participant answers in their own channel (ADR-0155)
    if step_run.anchoring is not None and not step_run.anchoring.proceeds:
        return ()  # decided by its decision request (ADR-0042)
    return _TAKES.get(held.cause, ())


def addressed_role(step_run: StepRun) -> str | None:
    """The role the wait names; None where it names none."""
    return step_run.block.role if step_run.block is not None else None


def role_of(run: Run, step_id: str) -> str | None:
    """The role a step names for the person who performs it, read from the step itself: what
    a person's own step was addressed to once its wait has ended (ADR-0167 §1). None for every
    other step: its wait was the run's own person's."""
    step = run.step(step_id)
    return step.role if step.method is Method.HUMAN else None


def may_answer(run: Run, step_run: StepRun, identity: str, roles: Collection[str]) -> bool:
    """Whether the person may answer the step: they hold the role its wait names, or, where it
    names none, the run acts on their behalf."""
    role = addressed_role(step_run)
    if role is not None:
        return role in roles
    return identity == run.identity


def waiting_for(run: Run, identity: str, roles: Collection[str]) -> tuple[StepRun, ...]:
    """The steps of a run that wait for this person's answer, in the run's order."""
    if run.state is not RunState.WAITING_HUMAN:
        return ()
    return tuple(s for s in run.step_runs if answers(s) and may_answer(run, s, identity, roles))

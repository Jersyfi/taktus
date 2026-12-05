"""A step a run waits for is answered only by the person its wait is addressed to (ADR-0039 as
amended, DEC-0245).

The HTTP surface and the web app answer through `RunEngine.answer`. A wait that names a role is
answered by a holder of that role; a wait that names none by the person on whose behalf the run
acts. The answer is recorded with the person as actor and the run is handed to a runner. The
same answer repeated changes nothing and says so. What `ConfirmSteps` itself does is held by
`test_autonomy.py`; the routes by `tests/adapters/rest/test_answering.py`.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from taktus.components.run.application.service import Answered, AnswerStep
from taktus.components.run.domain.model import (
    Cause,
    NotAwaiting,
    NotYoursToAnswer,
    Run,
    RunState,
    StepState,
    UnknownRun,
)
from taktus.components.run.domain.service import answering
from taktus.shared.v1 import Method, Step

from .test_autonomy import PERSON, TENANT, World, rule

OTHER_PERSON = "idn_other"


def prep() -> tuple[Step, dict[str, Any]]:
    return rule("prep")


def human() -> tuple[Step, dict[str, Any]]:
    """A person's own step, addressed to the role `finance-lead` (ADR-0167 §1)."""
    step = Step(
        id="approve",
        method=Method.HUMAN,
        reason="a person approves what leaves the house",
        rejected=(),
        role="finance-lead",
        depends_on=("prep",),
    )
    return step, {"task": "approve the payment run"}


async def answer(
    w: World,
    run: Run,
    step: str,
    what: answering.Answer = "confirm",
    *,
    actor: str = PERSON,
    roles: frozenset[str] = frozenset(),
) -> Answered:
    return await w.engine.answer(
        AnswerStep(
            run_id=run.id, step_id=step, answer=what, actor=actor, roles=roles, tenant=TENANT
        )
    )


async def jobs(w: World) -> list[str]:
    async with w.persistence.transaction(TENANT):
        return [j.payload["run_id"] for j in await w.queue.claim(TENANT, "runner", 5)]


async def test_a_wait_naming_no_role_is_answered_by_the_runs_person_and_handed_to_a_runner() -> (
    None
):
    w = World(rule("prep"), rule("next", after=("prep",)), level=2)
    run = await w.start()
    assert answering.waiting_for(run, PERSON, ()) == (run.step_run("prep"),)
    assert answering.waiting_for(run, OTHER_PERSON, ("owner",)) == ()

    answered = await answer(w, run, "prep")
    assert not answered.already
    assert answered.step.state is StepState.PLANNED and answered.step.confirmed_by == PERSON
    assert await jobs(w) == [run.id], "the surface executes nothing; a runner does"
    confirmed = [e for e in await w.entries(run) if e.kind == "step.confirmed"]
    assert [(e.refs.step_id, e.refs.actor) for e in confirmed] == [("prep", PERSON)]


async def test_a_wait_naming_no_role_is_not_answered_by_anyone_else_whatever_role_they_hold() -> (
    None
):
    w = World(rule("prep"), level=2)
    run = await w.start()
    before = await w.kinds(run)
    with pytest.raises(NotYoursToAnswer, match="on whose behalf"):
        await answer(w, run, "prep", actor=OTHER_PERSON, roles=frozenset({"owner", "admin"}))
    assert await w.kinds(run) == before, "nothing was written"
    assert await jobs(w) == []


async def test_a_wait_naming_a_role_is_answered_by_a_holder_of_that_role_alone() -> None:
    w = World(prep(), human(), level=3)
    run = await w.start()
    assert run.step_run("approve").block is not None
    with pytest.raises(NotYoursToAnswer, match="finance-lead"):
        await answer(w, run, "approve", "performed", roles=frozenset({"owner"}))
    with pytest.raises(NotYoursToAnswer):
        # The run acts on PERSON's behalf; that does not answer a wait addressed to a role.
        await answer(w, run, "approve", "performed", actor=PERSON)
    assert answering.waiting_for(run, OTHER_PERSON, ("finance-lead",)) == (run.step_run("approve"),)
    done = await answer(
        w, run, "approve", "performed", actor=OTHER_PERSON, roles=frozenset({"finance-lead"})
    )
    assert done.step.state is StepState.SUCCEEDED and done.step.confirmed_by == OTHER_PERSON
    (performed,) = [e for e in await w.entries(run) if e.kind == "step.performed"]
    assert performed.refs.actor == OTHER_PERSON


async def test_the_same_answer_repeated_is_what_happened_and_writes_nothing() -> None:
    w = World(rule("prep"), level=2)
    run = await w.start()
    await answer(w, run, "prep")
    written = await w.kinds(run)
    again = await answer(w, run, "prep")
    assert again.already and again.step.confirmed_by == PERSON
    assert await w.kinds(run) == written
    with pytest.raises(NotAwaiting, match=r"last answer was step\.confirmed"):
        await answer(w, run, "prep", "reject")


async def test_a_rejection_halts_the_run_and_a_repeat_says_so() -> None:
    w = World(rule("prep"), level=2)
    run = await w.start()
    rejected = await answer(w, run, "prep", "reject")
    assert rejected.run.state is RunState.HALTED and rejected.run.cause is Cause.DECLINED
    assert (await answer(w, run, "prep", "reject")).already
    declined = [e for e in await w.entries(run) if e.kind == "step.declined"]
    assert [e.refs.actor for e in declined] == [PERSON]


async def test_an_answer_the_wait_does_not_take_is_refused() -> None:
    w = World(rule("prep"), rule("next", after=("prep",)), level=2)
    run = await w.start()
    with pytest.raises(NotAwaiting, match="takes the answers confirm, reject"):
        await answer(w, run, "prep", "performed")
    with pytest.raises(NotAwaiting, match="does not wait"):
        await answer(w, run, "next")
    with pytest.raises(UnknownRun, match="has no step"):
        await answer(w, run, "nope")


async def test_a_rehearsal_asks_nobody_so_nothing_of_it_is_answered() -> None:
    w = World(rule("prep"), level=2)
    run = await w.start(rehearsal=True)
    assert run.state is RunState.FINISHED
    assert answering.waiting_for(run, PERSON, ()) == ()
    with pytest.raises(NotAwaiting):
        await answer(w, run, "prep")


# --- two answers at once (ADR-0039 as amended) ---------------------------------------------------


def interleaved(w: World) -> None:
    """Every write of an object yields to the other task: both answers read the run waiting
    before either writes, as two requests on two api instances would."""
    put = w.objects.put

    async def yielding(data: bytes) -> str:
        await asyncio.sleep(0)
        return await put(data)

    w.objects.put = yielding  # type: ignore[method-assign]


async def test_a_confirmation_and_a_rejection_at_once_land_one_and_refuse_the_other() -> None:
    w = World(rule("prep"), level=2)
    run = await w.start()
    interleaved(w)
    confirmed, rejected = await asyncio.gather(
        answer(w, run, "prep", "confirm"),
        answer(w, run, "prep", "reject"),
        return_exceptions=True,
    )
    assert isinstance(confirmed, Answered) and not confirmed.already
    assert isinstance(rejected, NotAwaiting), rejected
    kinds = await w.kinds(run)
    assert [k for k in kinds if k.startswith(("step.confirmed", "step.declined"))] == [
        "step.confirmed:prep"
    ]
    assert len([k for k in kinds if k.startswith("proposal.decided")]) == 1
    stored = await w.engine.answer(
        AnswerStep(
            run_id=run.id,
            step_id="prep",
            answer="confirm",
            actor=PERSON,
            roles=frozenset(),
            tenant=TENANT,
        )
    )
    assert stored.already and stored.run.state is not RunState.HALTED
    assert await jobs(w) == [run.id], "one job, for the one answer that landed"


async def test_two_confirmations_at_once_record_one_and_say_so_to_the_other() -> None:
    w = World(rule("prep"), level=2)
    run = await w.start()
    interleaved(w)
    first, second = await asyncio.gather(
        answer(w, run, "prep", "confirm"), answer(w, run, "prep", "confirm")
    )
    assert sorted([first.already, second.already]) == [False, True]
    kinds = await w.kinds(run)
    assert len([k for k in kinds if k.startswith("step.confirmed")]) == 1
    assert len([k for k in kinds if k.startswith("proposal.decided")]) == 1
    assert await jobs(w) == [run.id]

"""A person answers a step a run waits for, on the HTTP surface (ADR-0039 as amended, DEC-0245).

- `GET /runs/{run_id}/waits` — the steps of the run that wait for the reader's answer, each with
  the answers it takes. The web app shows a control only for what this read names.
- `POST /runs/{run_id}/steps/{step_id}/confirm` — confirms a step at level 2: it starts.
- `POST /runs/{run_id}/steps/{step_id}/performed` — reports the step performed by hand: at
  level 1, a person's own step, or a step that fell back to a person.
- `POST /runs/{run_id}/steps/{step_id}/reject` — rejects what the step proposes: nothing of it
  runs, and the run halts until a person resumes it.

Each needs an account key in `Authorization: Bearer`, or the web app's session. A run of another
tenant, one the reader may not see, or one that does not exist, is answered `404` alike. A wait
is answered only by the person it is addressed to: a holder of the role it names, or, where it
names none, the person on whose behalf the run acts. Holding `run.steer` adds nobody. Any other
reader is answered `403`. The answer is recorded with the person as its actor and the run is
handed to a runner, so the request returns at once. The same answer repeated answers `200` with
`already: true` and writes nothing. The command line answers as before (`taktusctl submit
--resume RUN --approve STEP`). No MCP tool answers a step: the answer stays off a person's own AI
client (DEC-0245).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Header
from fastapi.responses import JSONResponse

from taktus.adapters.driving.rest.problems import MEDIA_TYPE, problem
from taktus.adapters.driving.rest.takeover import NEEDS_KEY, Authenticated, visible_to
from taktus.adapters.driving.rest.wiring import RestServices
from taktus.components.run.application.service import Answered, AnswerStep
from taktus.components.run.domain.model import (
    NotAwaiting,
    NotYoursToAnswer,
    Run,
    RunError,
    StepRun,
    UnknownRun,
)
from taktus.components.run.domain.service import answering
from taktus.ports.persistence import ClaimTimedOut

PROBLEM: dict[str, Any] = {"content": {MEDIA_TYPE: {}}}

SAID: dict[answering.Answer, str] = {
    "confirm": "Confirmed. A runner starts the step.",
    "performed": "Reported performed. The run goes on without Taktus executing the step.",
    "reject": "Rejected. Nothing of the step runs, and the run halts until a person resumes it.",
}
ALREADY: dict[answering.Answer, str] = {
    "confirm": "The step was confirmed already; nothing more was recorded.",
    "performed": "The step was reported performed already; nothing more was recorded.",
    "reject": "The step was rejected already; nothing more was recorded.",
}


def _waiting(run: Run, step_run: StepRun) -> dict[str, Any]:
    held = step_run.block
    return {
        "step_id": step_run.step_id,
        "method": str(run.step(step_run.step_id).method),
        "cause": None if held is None else held.cause,
        "role": answering.addressed_role(step_run),
        "since": None if held is None else held.since.isoformat(),
        "answers": list(answering.answers(step_run)),
        "reason": step_run.reason,
    }


def _answered(answered: Answered, answer: answering.Answer) -> dict[str, Any]:
    return {
        "run_id": answered.run.id,
        "step_id": answered.step.step_id,
        "answer": answer,
        "already": answered.already,
        "run_state": str(answered.run.state),
        "step_state": str(answered.step.state),
        "text": (ALREADY if answered.already else SAID)[answer],
    }


def router(services: RestServices, authenticated: Authenticated) -> APIRouter:
    routes = APIRouter(tags=["answering"])
    common: dict[int | str, dict[str, Any]] = {
        401: {"description": "No account key, or one that proves no identity.", **PROBLEM},
        404: {"description": "No such run or step that you may see.", **PROBLEM},
        422: {"description": "A parameter does not validate.", **PROBLEM},
    }

    @routes.get(
        "/runs/{run_id}/waits",
        summary="The steps of a run that wait for your answer",
        description="Each step of the run that waits for your answer now: its method, the "
        "engine's cause token, the role its wait names (null: the person on whose behalf the "
        "run acts), since when, the answers it takes, and the engine's words for what it "
        "waits for. A step addressed to another person or another role is not listed "
        "(ADR-0039 as amended).",
        responses={200: {"description": "The steps that wait for you."}, **common},
    )
    async def waits(run_id: str, authorization: str | None = Header(default=None)) -> JSONResponse:
        who = await authenticated(services, authorization)
        if who is None:
            return problem(401, NEEDS_KEY)
        if not await visible_to(services, who, run_id):
            return problem(404, f"no run {run_id!r} that you may see")
        async with services.work.transaction(who.tenant):
            run = await services.runs.get(who.tenant, run_id)
        if run is None:
            return problem(404, f"no run {run_id!r} that you may see")
        steps = answering.waiting_for(run, who.identity, who.roles)
        return JSONResponse(
            {"run_id": run.id, "steps": [_waiting(run, s) for s in steps]},
            headers={"Cache-Control": "private, no-cache"},
        )

    def act(answer: answering.Answer, summary: str, description: str) -> None:
        @routes.post(
            f"/runs/{{run_id}}/steps/{{step_id}}/{answer}",
            summary=summary,
            description=description
            + " Only the person the wait is addressed to may answer: a holder of the role it "
            "names, or, where it names none, the person on whose behalf the run acts; "
            "`run.steer` adds nobody. The answer is recorded with you as its actor and the run "
            "is handed to a runner. The same answer repeated answers `200` with `already: true` "
            "and records nothing.",
            responses={
                202: {"description": "Answered: the run's state and the step's."},
                200: {"description": "Answered so already: nothing was recorded."},
                403: {"description": "The wait is addressed to another person.", **PROBLEM},
                409: {
                    "description": "The step does not wait for this answer: it waits for "
                    "nothing, was answered otherwise, or takes another answer; or another "
                    "decision on the run held it too long (title `Try again`): nothing was "
                    "written.",
                    **PROBLEM,
                },
                **common,
            },
            name=f"answer_{answer}",
        )
        async def answered(
            run_id: str, step_id: str, authorization: str | None = Header(default=None)
        ) -> JSONResponse:
            who = await authenticated(services, authorization)
            if who is None:
                return problem(401, NEEDS_KEY)
            if not await visible_to(services, who, run_id):
                return problem(404, f"no run {run_id!r} that you may see")
            try:
                result = await services.step_answers.answer(
                    AnswerStep(
                        run_id=run_id,
                        step_id=step_id,
                        answer=answer,
                        actor=who.identity,
                        roles=frozenset(who.roles),
                        tenant=who.tenant,
                    )
                )
            except UnknownRun as error:
                return problem(404, str(error))
            except NotYoursToAnswer as error:
                return problem(403, str(error))
            except (NotAwaiting, RunError) as error:
                return problem(409, str(error))
            except ClaimTimedOut as error:
                # Another decision on the run held it past the store's bound: nothing was
                # written, and the person may try again.
                return problem(409, str(error), title="Try again")
            return JSONResponse(
                _answered(result, answer), status_code=200 if result.already else 202
            )

    act(
        "confirm",
        "Confirm a step that waits for you",
        "Confirms a step its run holds at level 2: the step starts once a runner claims the run.",
    )
    act(
        "performed",
        "Report a step performed",
        "Reports that you performed the step by hand: an act Taktus proposed at level 1, a "
        "person's own step, or a step whose model was unsure and fell back to a person. The "
        "step ends without Taktus executing it.",
    )
    act(
        "reject",
        "Reject what a step proposes",
        "Rejects what the step proposes: nothing of it runs, and the run halts with cause "
        "`declined`. Resuming the run proposes the step again.",
    )
    return routes

"""The FastAPI application: every route under the configured prefix.

Health and readiness are two different questions. `/health` says the process is alive — it
answers, therefore it is — and a platform restarts a process that stops answering it.
`/ready` says the process may receive traffic: the database answers and its schema is the one
this build needs. A role that has lost its database is not ready and must not receive traffic;
it is not therefore unhealthy, and restarting it in a loop would only make the outage louder.

The `api` role adds the rest: webhook intake for the channel a connector serves, the completion
of an intake event into a command by the identity the identity component places, the link code
a person creates in their Taktus account to link a channel account (ADR-0040), the decision
requests addressed to a decider — listed, answered, the reading confirmed — and the decider's
own response times (ADR-0042), the reports to the owner as their view and their repository
text, and the answer to one given on its page in the web app (ADR-0045, ADR-0120), a read API
for the runs and ledger entries the reader may see, and the live stream of changes of state as
Server-Sent Events (ADR-0055), and the administration of the instance's tenants for the holder
of its administration key (ADR-0104), and the intake of other instances' signed findings where
the operator opened it (ADR-0118), and each process's level with its correction rates and this
instance's own findings with their review (ADR-0122), the reads of what keeps the operation
running — incidents, alerts, the backup, signals (ADR-0121), and the web app's sign-in, which
exchanges an account key once for a session cookie accepted wherever the key is (ADR-0119), and
a running step taken over by a person and its result handed back (ADR-0128), a waiting step
answered by the person its wait is addressed to (ADR-0039 as amended), and the agent key a
person creates for their own agent, and the gallery a person chooses a first process from
(ADR-0136), and the register of what acts for a tenant with its stop, what depends on an
adapter or a result, and how a process really runs (ADR-0147). The same role serves MCP at
`/mcp` for that agent, which reads and acts as the person within the rights of their roles
(ADR-0131). It hosts the outbound binding a worker in a network without inbound connections
fetches its requests from (ADR-0156). No other write, no UI. An answer the owner writes in the
thread of a report arrives through the webhook intake. A browser that opens an old link to a
report without a key is sent to the report's page in the web app (ADR-0120).

The prefix is applied to every route literally, so that an instance placed under a sub-path by
the platform works whether or not the platform strips the prefix before forwarding, and every
link it produces is right. The OpenAPI document (`api/openapi.yaml`, `make generate`) is
generated at the root and names the prefix as a server variable.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import quote

from fastapi import APIRouter, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse, Response, StreamingResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException
from starlette.middleware.gzip import GZipMiddleware
from starlette.routing import Route

from taktus.adapters.driving.rest import (
    acting,
    administration,
    agent_surface,
    answering,
    autonomy,
    catalogue,
    chains,
    connections,
    conversation,
    deprecation,
    evaluations,
    figures,
    findings,
    gallery,
    levels,
    operation,
    partners,
    planning,
    process_proposals,
    profiles,
    proposals,
    relay,
    review,
    session,
    spend,
    stages,
    steering,
    streams,
    structure,
    subjects,
    takeover,
    takeover_instructions,
    tenants,
    today,
    trials,
)
from taktus.adapters.driving.rest.cursors import marked, unmarked
from taktus.adapters.driving.rest.problems import on_http_exception, on_validation_error, problem
from taktus.adapters.driving.rest.views import decision_view
from taktus.adapters.driving.rest.wiring import RestServices, StreamsFull
from taktus.components.command.application.service import (
    AlreadyCompleted,
    CompleteIntake,
    NotACommand,
    ReceiveIntake,
    UnknownChannel,
    UnknownIntakeEvent,
    UnknownSender,
)
from taktus.components.decision.application.query import Addressed
from taktus.components.decision.application.service import (
    AnswerRequest,
    ConfirmRequest,
    DecisionError,
    NotAnswerable,
    NotTheDecider,
    UnknownRequest,
)
from taktus.components.identity.application.service import UnknownIdentity
from taktus.components.ledger.domain.model import exported
from taktus.components.reporting.application.query import view as report_view
from taktus.components.reporting.application.service import AnswerOnPage
from taktus.components.reporting.application.service.live import RECENT_MINUTES
from taktus.components.reporting.domain.model import (
    Change,
    Reader,
    RunRef,
    Scope,
    ScopeKind,
    Snapshot,
)
from taktus.components.reporting.domain.service import visibility
from taktus.components.reporting.domain.service.rendering import repository_text
from taktus.components.run.domain.model import Run, RunState
from taktus.ports.connector import ConnectorError, Delivery, RefusalReason
from taktus.ports.identity import Resolution
from taktus.ports.persistence import Mark
from taktus.shared.v1.capability import CAPABILITY_PATTERN

VERSION = "0.1.0"
PROBLEM: dict[str, Any] = {"content": {"application/problem+json": {}}}
INVALID: dict[int | str, dict[str, Any]] = {
    422: {"description": "A parameter does not validate.", **PROBLEM}
}

# A refusal the sender should correct — no signature, a wrong one, a body that cannot be
# read — is answered with the status that says so; the rest are the sender's business
# fulfilled: the delivery was received and decided upon.
REFUSAL_STATUS = {
    RefusalReason.UNSIGNED: 401,
    RefusalReason.BAD_SIGNATURE: 401,
    RefusalReason.MALFORMED: 400,
    RefusalReason.UNSUPPORTED_EVENT: 202,
    RefusalReason.OWN_ACTION: 202,
}


def build_app(
    services: RestServices,
    *,
    prefix: str = "/",
    full: bool = True,
    web: Path | None = None,
    connected: relay.ConnectedHost | None = None,
) -> FastAPI:
    """`full` is the `api` role: without it a process serves health and readiness only. `web`
    is the web app's static build, served by the `api` role where it exists (ADR-0063).
    `connected` is the host of the outbound binding for the workers that connect to it; without
    it no worker connects here (ADR-0156)."""
    base = "" if prefix == "/" else prefix.rstrip("/")
    app = FastAPI(
        title="Taktus",
        version=VERSION,
        description="An operating layer for a business — the control plane's own interface.",
        openapi_url=f"{base}/openapi.json",
        docs_url=None,
        redoc_url=None,
        servers=[
            {
                "url": "{prefix}",
                "description": "The path prefix the instance is served under (TAKTUS_PATH_PREFIX).",
                "variables": {"prefix": {"default": "/"}},
            }
        ],
    )
    app.add_exception_handler(HTTPException, on_http_exception)
    app.add_exception_handler(RequestValidationError, on_validation_error)
    # A deprecated operation says so in every answer (ADR-0220 §4.1).
    app.add_middleware(deprecation.Deprecations)
    app.include_router(_operations(services), prefix=base)
    if full:
        app.include_router(_intake(services), prefix=base)
        app.include_router(_identity(services), prefix=base)
        app.include_router(session.router(services, base), prefix=base)
        app.include_router(_decisions(services), prefix=base)
        app.include_router(_owner(services), prefix=base)
        app.include_router(_reads(services), prefix=base)
        app.include_router(_changes(services), prefix=base)
        app.include_router(today.router(services, _authenticated), prefix=base)
        app.include_router(levels.router(services, _authenticated), prefix=base)
        app.include_router(operation.router(services, _authenticated), prefix=base)
        app.include_router(proposals.router(services, _authenticated), prefix=base)
        app.include_router(proposals.acts_router(services, _authenticated), prefix=base)
        app.include_router(process_proposals.router(services, _authenticated), prefix=base)
        app.include_router(gallery.router(services, _authenticated), prefix=base)
        app.include_router(planning.router(services, _authenticated), prefix=base)
        app.include_router(conversation.router(services, _authenticated), prefix=base)
        app.include_router(structure.router(services, _authenticated), prefix=base)
        app.include_router(administration.router(services, _authenticated), prefix=base)
        app.include_router(evaluations.router(services, _authenticated), prefix=base)
        app.include_router(tenants.router(services), prefix=base)
        app.include_router(findings.router(services), prefix=base)
        app.include_router(review.router(services, _authenticated), prefix=base)
        app.include_router(autonomy.router(services, _authenticated), prefix=base)
        app.include_router(takeover.router(services, _authenticated), prefix=base)
        app.include_router(answering.router(services, _authenticated), prefix=base)
        app.include_router(takeover_instructions.router(services, _authenticated), prefix=base)
        app.include_router(stages.router(services, _authenticated), prefix=base)
        app.include_router(steering.router(services, _authenticated), prefix=base)
        app.include_router(relay.router(connected), prefix=base)
        app.include_router(acting.router(services, _authenticated), prefix=base)
        app.include_router(catalogue.router(services, _authenticated), prefix=base)
        app.include_router(streams.router(services, _authenticated), prefix=base)
        app.include_router(chains.router(services, _authenticated), prefix=base)
        app.include_router(partners.router(services, _authenticated), prefix=base)
        app.include_router(profiles.router(services, _authenticated), prefix=base)
        app.include_router(figures.router(services, _authenticated), prefix=base)
        app.include_router(spend.router(services, _authenticated), prefix=base)
        app.include_router(trials.router(services, _authenticated), prefix=base)
        app.include_router(subjects.router(services, _authenticated), prefix=base)
        app.include_router(connections.router(services, _authenticated), prefix=base)
        # A person's own agent, over MCP, with a key of its own (ADR-0131).
        app.router.routes.append(
            Route(
                f"{base}/mcp",
                agent_surface.AgentEndpoint(services),
                methods=["GET", "POST", "DELETE"],
                include_in_schema=False,
            )
        )
        if web is not None and (web / "index.html").is_file():
            levels.mount_web(app, base, web)
        # The web app's session cookie is accepted wherever the account key is (ADR-0119).
        app.add_middleware(session.SessionCookies)
    # A JSON answer above 1 KiB travels compressed where the reader accepts it; the stream of
    # changes never does, nor a file that is compressed already (ADR-0318 §4).
    app.add_middleware(GZipMiddleware, minimum_size=1024, exclude_content_types=UNZIPPED)
    return app


UNZIPPED = (
    "text/event-stream",
    "font/woff2",
    "image/png",
    "image/jpeg",
    "image/webp",
    "image/gif",
    "application/zip",
    "application/gzip",
)
"""What is never compressed again: the stream, whose events must leave as they happen, and what
is compressed already."""


def _operations(services: RestServices) -> APIRouter:
    router = APIRouter(tags=["operations"])

    @router.get(
        "/health",
        summary="Liveness: the process is alive",
        responses={200: {"description": "The process answers."}},
    )
    async def health() -> dict[str, Any]:
        return {"status": "alive"}

    @router.get(
        "/ready",
        summary="Readiness: the process may receive traffic",
        responses={
            200: {"description": "The database answers and is at the schema this build needs."},
            503: {"description": "Not ready; the problem's detail says why.", **PROBLEM},
        },
    )
    async def ready() -> JSONResponse:
        reason = await services.ready()
        if reason is not None:
            return problem(503, reason, title="Not ready")
        return JSONResponse(
            {"status": "ready", "roles": list(services.roles), "leading": services.leading}
        )

    return router


def _intake(services: RestServices) -> APIRouter:
    router = APIRouter(tags=["intake"])

    @router.post(
        "/intake/{channel}",
        summary="Webhook intake for a channel",
        description="The delivery as the source system sent it — every header, the raw body — "
        "is handed to the connector that serves the channel. The connector verifies the "
        "signature before it reads the body, then normalises the event into the channel's "
        "half of a command. The identity component places the sender — the account must be "
        "linked to an identity — and the event is kept in that identity's tenant until it is "
        "completed into a command. A sender it cannot place is answered `unknown_sender` and "
        "nothing is kept; the sender is told in the channel how to link the account, or that "
        "a link code they wrote linked it. A verified delivery that is a handshake, not an "
        "event — a sender checking the address before it sends events — is refused with the "
        "answer the connector gives, and that answer is returned as it is, status 200; "
        "nothing is kept. Nothing is executed from here.",
        status_code=202,
        responses={
            200: {
                "description": "A handshake: the body and media type the connector answered "
                "for its sender, returned as they are.",
                "content": {"text/plain": {}, "application/json": {}},
            },
            202: {
                "description": "Decided: `accepted` with the intake event, `refused`, "
                "`unknown_sender` with whether the sender was answered in the channel and "
                "whether the message linked their account, `answer` for a message in the "
                "thread of a report to the owner, with what became of it, `assistant` with the "
                "intake event kept for the assistant of a rollout channel, or `passed` with why "
                "a message in a rollout channel was passed over."
            },
            400: {"description": "The body cannot be read.", **PROBLEM},
            401: {"description": "Unsigned, or the signature does not verify.", **PROBLEM},
            404: {"description": "No connector serves the channel.", **PROBLEM},
            503: {
                "description": "The connector did not answer, or the instance serves no tenant.",
                **PROBLEM,
            },
            **INVALID,
        },
    )
    async def intake(channel: str, request: Request) -> Response:
        body = (await request.body()).decode("utf-8", errors="replace")
        delivery = Delivery(
            headers={k: v for k, v in request.headers.items()},
            body=body,
            received_at=datetime.now(UTC),
        )
        served = await services.tenants.served()
        if not served:
            return problem(503, "this instance serves no tenant")
        try:
            outcome = await services.intake.execute(
                # Where an event is kept is the identity component's to decide; the oldest
                # tenant is only where a sender nobody could place is answered from.
                ReceiveIntake(channel=channel, delivery=delivery, tenant=served[0])
            )
        except UnknownChannel as error:
            return problem(404, str(error))
        except ConnectorError as error:
            return problem(503, str(error))
        if outcome.refused is not None and outcome.refused.answer is not None:
            # A verified handshake: the connector knows what its sender expects back; the
            # surface copies it and knows no sender (ADR-0024, amendment of 2026-10-09).
            answer = outcome.refused.answer
            return Response(answer.body, status_code=200, media_type=answer.media_type)
        if outcome.refused is not None:
            status = REFUSAL_STATUS[outcome.refused.reason]
            if status == 202:
                return JSONResponse({"refused": outcome.refused.document()}, status_code=202)
            return problem(
                status,
                outcome.refused.detail,
                title="Refused",
                reason=outcome.refused.reason,
            )
        if outcome.answer is not None:
            # An answer to a report: taken by the owner-facing channel, kept as no event.
            return JSONResponse(
                {"answer": outcome.answer, "replied": outcome.replied}, status_code=202
            )
        if outcome.assistant is not None:
            # Kept for the rollout channel's assistant: never a command (ADR-0261).
            return JSONResponse({"assistant": outcome.assistant.document()}, status_code=202)
        if outcome.passed is not None:
            return JSONResponse({"passed": outcome.passed}, status_code=202)
        if outcome.unknown_sender is not None:
            return JSONResponse(
                {
                    "unknown_sender": outcome.unknown_sender.document(),
                    "replied": outcome.replied,
                    "linked": outcome.linked is not None,
                },
                status_code=202,
            )
        if outcome.accepted is None:  # unreachable: an outcome is one of the three
            return problem(503, "the intake decided nothing")
        return JSONResponse({"accepted": outcome.accepted.document()}, status_code=202)

    @router.post(
        "/intake-events/{event_id}/complete",
        summary="Complete an intake event into a command",
        description="The account key in `Authorization: Bearer` proves the caller's identity, "
        "and only there: a key in the URL is not read. Only an event of that identity's tenant "
        "is completed; one of another tenant is answered as one that does not exist. The event "
        "the connector accepted becomes a command: the identity component supplies who acts and "
        "the organisational path, from the link of the sender's account, and the event is "
        "marked completed. Nothing is executed; the command is returned for whoever "
        "commissions a plan from it.",
        status_code=200,
        responses={
            200: {"description": "The command the event became."},
            401: {"description": "No account key, or one that proves no identity.", **PROBLEM},
            404: {"description": "No such intake event in your tenant.", **PROBLEM},
            409: {"description": "The event was completed before.", **PROBLEM},
            422: {
                "description": "The sender cannot be placed, or the event was written in a "
                "rollout channel and is no command.",
                **PROBLEM,
            },
        },
    )
    async def complete(
        event_id: str, authorization: str | None = Header(default=None)
    ) -> JSONResponse:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, "an account key is needed: Authorization: Bearer <key>")
        handler = services.complete_intake
        try:
            command = await handler.execute(CompleteIntake(tenant=who.tenant, event_id=event_id))
        except UnknownIntakeEvent as error:
            return problem(404, str(error))
        except AlreadyCompleted as error:
            return problem(409, str(error))
        except (UnknownSender, NotACommand) as error:
            return problem(422, str(error))
        return JSONResponse(command.document(), status_code=200)

    return router


class LinkCodeRequest(BaseModel):
    channel: str = Field(
        pattern=CAPABILITY_PATTERN,
        description="The channel whose account is to be linked, as a capability (`channel.repo`).",
    )


def _identity(services: RestServices) -> APIRouter:
    router = APIRouter(tags=["identity"])

    @router.post(
        "/identity/link-codes",
        summary="Create a link code in your Taktus account",
        description="The account key in `Authorization: Bearer` proves the identity. The answer "
        "is a single-use code, valid for 30 minutes and shown once: written in the named "
        "channel from the account to be linked, it links that account to this identity. "
        "Nothing else links an account; a matching name or address never does (ADR-0040).",
        status_code=201,
        responses={
            201: {"description": "The code, the channel and when the code expires."},
            401: {"description": "No account key, or one that proves no identity.", **PROBLEM},
            **INVALID,
        },
    )
    async def create_link_code(
        request: LinkCodeRequest,
        authorization: str | None = Header(default=None),
    ) -> JSONResponse:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, "an account key is needed: Authorization: Bearer <key>")
        try:
            code, record = await services.identities.create_link_code(who, request.channel)
        except UnknownIdentity as error:
            return problem(401, str(error))
        return JSONResponse(
            {
                "code": code,
                "channel": record.channel,
                "identity": record.identity,
                "expires_at": record.expires_at.isoformat(),
            },
            status_code=201,
        )

    @router.post(
        "/identity/agent-key",
        summary="Create an agent key for your own agent",
        description="The account key in `Authorization: Bearer`, or the web app's session, "
        "proves the identity. The answer is a new agent key, shown once: your own agent proves "
        "you with it on the MCP surface at `mcp`, and nowhere else. The key before it stops "
        "working. Your agent may read there; it may act only where a role you hold was granted "
        "the right, and `rights` names the rights your roles hold now (ADR-0131).",
        status_code=201,
        responses={
            201: {"description": "The agent key, and the rights your roles hold."},
            401: {"description": "No account key, or one that proves no identity.", **PROBLEM},
            **INVALID,
        },
    )
    async def create_agent_key(authorization: str | None = Header(default=None)) -> JSONResponse:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, "an account key is needed: Authorization: Bearer <key>")
        try:
            key = await services.identities.issue_agent_key(who.tenant, who.identity)
        except UnknownIdentity as error:
            return problem(401, str(error))
        rights = await services.identities.rights(who)
        return JSONResponse(
            {
                "agent_key": key,
                "identity": who.identity,
                "rights": sorted(r.value for r in rights),
            },
            status_code=201,
        )

    return router


def _from_the_cookie(authorization: str) -> bool:
    """Whether the credential is the web app's session cookie, handed over by the middleware."""
    return authorization.partition(" ")[0].strip().lower() == session.SCHEME


async def _authenticated(services: RestServices, authorization: str | None) -> Resolution | None:
    """The identity the account key in `Authorization: Bearer` proves, or the web app's
    session cookie, which `session.SessionCookies` hands over as the scheme `Session`
    (ADR-0119); None otherwise."""
    scheme, _, credential = (authorization or "").partition(" ")
    if scheme.lower() == "bearer":
        return await services.identities.authenticate(credential.strip())
    if scheme.lower() == session.SCHEME:
        return await services.identities.session(credential.strip())
    return None


class AnswerBody(BaseModel):
    option: str | None = Field(
        default=None, pattern=r"^[A-Z]$", description="The identifier of one option."
    )
    text: str | None = Field(
        default=None, min_length=1, description="Free text, as you would write it."
    )


class ConfirmBody(BaseModel):
    confirmed: bool = Field(
        description="True: the reading sent back is right, and it takes effect. False: it is "
        "not; nothing takes effect and the request is open again."
    )


def _decisions(services: RestServices) -> APIRouter:
    router = APIRouter(tags=["decisions"])
    unauthenticated: dict[int | str, dict[str, Any]] = {
        401: {"description": "No account key, or one that proves no identity.", **PROBLEM}
    }
    needs_key = "an account key is needed: Authorization: Bearer <key>"

    @router.get(
        "/decisions",
        summary="The decision requests addressed to you",
        description="Every request not yet applied whose deciding role your identity holds, "
        "the oldest due first; `overdue` marks one past its due date. Nothing waits silently "
        "(ADR-0042).",
        responses={200: {"description": "The requests."}, **unauthenticated, **INVALID},
    )
    async def addressed(authorization: str | None = Header(default=None)) -> JSONResponse:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, needs_key)
        waiting = await services.decision_queries.addressed_to(who.tenant, who.identity)
        return JSONResponse(
            {
                "identity": who.identity,
                "requests": [decision_view(a, who.identity) for a in waiting],
                "overdue": sum(1 for a in waiting if a.overdue),
            }
        )

    @router.get(
        "/decisions/response-times",
        summary="How long decisions took: yours, and the rest only aggregated",
        description="Your own response times, each decision with its time; everyone else's only "
        "aggregated by role and by department, never by person, and withheld where a group has "
        "fewer than two deciders (ADR-0015).",
        responses={
            200: {"description": "The response times you may read."},
            **unauthenticated,
            **INVALID,
        },
    )
    async def response_times(authorization: str | None = Header(default=None)) -> JSONResponse:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, needs_key)
        read = await services.decision_queries.response_times(who.tenant, who.identity)
        return JSONResponse(read.document())

    @router.get(
        "/decisions/{request_id}",
        summary="One decision request addressed to you",
        responses={
            200: {"description": "The request."},
            403: {"description": "The request is not addressed to you.", **PROBLEM},
            404: {"description": "No such request.", **PROBLEM},
            **unauthenticated,
            **INVALID,
        },
    )
    async def one(request_id: str, authorization: str | None = Header(default=None)) -> Any:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, needs_key)
        found = await services.decision_queries.one(who.tenant, request_id)
        if found is None:
            return problem(404, f"no decision request {request_id!r}")
        if not found.request.is_for(who.identity, who.roles):
            return problem(403, f"{request_id} is addressed to the role {found.request.decider}")
        return JSONResponse(decision_view(found, who.identity))

    @router.post(
        "/decisions/{request_id}/answer",
        summary="Answer a decision request",
        description="With `option`, one option by its identifier; with `text`, free text. "
        "Neither takes effect: the answer is read, the reading comes back in one message, and "
        "only once you confirm it does it take effect (ADR-0008). Free text from which no "
        "single option can be read changes nothing, and the message says so.",
        responses={
            200: {"description": "The message sent back, and the request."},
            403: {"description": "You do not hold the role that decides it.", **PROBLEM},
            404: {"description": "No such request.", **PROBLEM},
            409: {"description": "The request's answer already took effect.", **PROBLEM},
            **unauthenticated,
            **INVALID,
        },
    )
    async def answer(
        request_id: str, body: AnswerBody, authorization: str | None = Header(default=None)
    ) -> JSONResponse:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, needs_key)
        try:
            answered = await services.answer_decision.execute(
                AnswerRequest(
                    tenant=who.tenant,
                    request_id=request_id,
                    identity=who.identity,
                    text=body.text,
                    option=body.option,
                )
            )
        except DecisionError as error:
            return _refused(error)
        found = Addressed(answered.request, overdue=False)
        return JSONResponse(
            {"message": answered.message, "request": decision_view(found, who.identity)}
        )

    @router.post(
        "/decisions/{request_id}/confirm",
        summary="Confirm, or reject, how your answer was read",
        description="Confirmed, the reading takes effect: the request is applied, the decision "
        "register gains its entry, and the run continues — or halts at its boundary, if the "
        "act was declined. Rejected, nothing takes effect and the request is open again.",
        responses={
            200: {"description": "Whether it was applied, and the register entry."},
            403: {"description": "You did not give the answer that was read.", **PROBLEM},
            404: {"description": "No such request.", **PROBLEM},
            409: {"description": "There is no reading to confirm.", **PROBLEM},
            **unauthenticated,
            **INVALID,
        },
    )
    async def confirm(
        request_id: str, body: ConfirmBody, authorization: str | None = Header(default=None)
    ) -> JSONResponse:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, needs_key)
        try:
            confirmed = await services.confirm_decision.execute(
                ConfirmRequest(
                    tenant=who.tenant,
                    request_id=request_id,
                    identity=who.identity,
                    confirmed=body.confirmed,
                )
            )
        except DecisionError as error:
            return _refused(error)
        if confirmed.entry is not None:
            await services.decided(
                who.tenant, confirmed.entry.run_id, who.identity, confirmed.entry.request_id
            )
        return JSONResponse(
            {
                "applied": confirmed.entry is not None,
                "entry": None if confirmed.entry is None else confirmed.entry.id,
                "request": decision_view(Addressed(confirmed.request, overdue=False), who.identity),
            }
        )

    return router


def _owner(services: RestServices) -> APIRouter:
    router = APIRouter(tags=["owner"])
    unauthenticated: dict[int | str, dict[str, Any]] = {
        401: {"description": "No account key, or one that proves no identity.", **PROBLEM},
        403: {
            "description": "You are not the owner, nor someone the owner named.",
            **PROBLEM,
        },
    }
    needs_key = "an account key is needed: Authorization: Bearer <key>"
    not_a_reader = "only the owner, and the people the owner named, read the reports"

    @router.get(
        "/owner/reports",
        summary="What is needed from the owner",
        description="Every report to the owner — a decision request addressed to them, a need, "
        "a date, a failure Taktus noticed about itself — the open ones first, the earliest due "
        "first, each as its view: what is needed, the steps, what stands still, the date, every "
        "delivery with its outcome, and its history (ADR-0045). The history says whether you "
        "acted, never who did.",
        responses={200: {"description": "The reports."}, **unauthenticated, **INVALID},
    )
    async def reports(authorization: str | None = Header(default=None)) -> JSONResponse:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, needs_key)
        if not await services.owner_reports.may_read(who.tenant, who.identity):
            return problem(403, not_a_reader)
        found = await services.owner_reports.reports(who.tenant)
        return JSONResponse({"reports": [report_view(r, who.identity) for r in found]})

    @router.get(
        "/owner/reports/{report_id}",
        summary="One report to the owner, with its history",
        description="A browser that asks for a page and sends no account key is sent to the "
        "report's page in the web app, where the reader signs in (ADR-0120). A client that "
        "asks for JSON is answered with the view, or with a problem.",
        responses={
            200: {"description": "The report's view."},
            303: {"description": "A browser without a key: the report's page in the web app."},
            404: {"description": "No such report.", **PROBLEM},
            **unauthenticated,
            **INVALID,
        },
    )
    async def one(
        report_id: str,
        authorization: str | None = Header(default=None),
        accept: str | None = Header(default=None),
    ) -> Any:
        # A browser is sent to the page whether or not it holds the session cookie (ADR-0119).
        if _wants_a_page(accept) and (authorization is None or _from_the_cookie(authorization)):
            return RedirectResponse(url=_report_page(report_id), status_code=303)
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, needs_key)
        if not await services.owner_reports.may_read(who.tenant, who.identity):
            return problem(403, not_a_reader)
        found = await services.owner_reports.one(who.tenant, report_id)
        if found is None:
            return problem(404, f"no report {report_id!r}")
        return JSONResponse(report_view(found, who.identity))

    @router.get(
        "/owner/reports/{report_id}/text",
        summary="One report as a repository text",
        description="The report as a record in a repository: English, minimal — what future "
        "work needs, and where an answer was given, never what was said there.",
        responses={
            200: {"description": "The text.", "content": {"text/markdown": {}}},
            404: {"description": "No such report.", **PROBLEM},
            **unauthenticated,
            **INVALID,
        },
    )
    async def text(report_id: str, authorization: str | None = Header(default=None)) -> Any:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, needs_key)
        if not await services.owner_reports.may_read(who.tenant, who.identity):
            return problem(403, not_a_reader)
        found = await services.owner_reports.one(who.tenant, report_id)
        if found is None:
            return problem(404, f"no report {report_id!r}")
        return Response(repository_text(found), media_type="text/markdown")

    async def _answered(who: Resolution, report_id: str, command: AnswerOnPage) -> Any:
        if not await services.owner_reports.may_read(who.tenant, who.identity):
            return problem(403, not_a_reader)
        answered = await services.answer_report.on_page(command)
        if answered is None:
            return problem(404, f"no report {report_id!r}")
        if answered.outcome == "nothing_to_confirm":
            return problem(409, f"no reading of your answer to {report_id} waits to be confirmed")
        return JSONResponse(
            {
                "outcome": answered.outcome,
                "message": answered.said,
                "report": report_view(answered.report, who.identity),
            }
        )

    @router.post(
        "/owner/reports/{report_id}/answer",
        summary="Answer a report on its page",
        description="With `option`, one offered answer by its identifier; with `text`, the "
        "answer in your words, read by the same rule as in the channel. Neither takes effect: "
        "the reading comes back as the channel would say it, and only once you confirm it is "
        "the answer filed (ADR-0008, ADR-0120). Nothing is said in the channel.",
        responses={
            200: {"description": "What became of the answer, the sentence said back, the view."},
            404: {"description": "No such report.", **PROBLEM},
            **unauthenticated,
            **INVALID,
        },
    )
    async def answer(
        report_id: str, body: ReportAnswerBody, authorization: str | None = Header(default=None)
    ) -> Any:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, needs_key)
        if (body.option is None) == (body.text is None):
            return problem(422, "give either `option` or `text`")
        command = AnswerOnPage(
            tenant=who.tenant,
            report_id=report_id,
            identity=who.identity,
            option=body.option,
            text=body.text,
        )
        return await _answered(who, report_id, command)

    @router.post(
        "/owner/reports/{report_id}/confirm",
        summary="Confirm, or reject, how your answer to a report was read",
        description="Confirmed, the answer is filed where it belongs — a decision in the "
        "register, any other answer on the report. Rejected, nothing is filed and the report "
        "is open again. Only the person whose answer was read confirms it.",
        responses={
            200: {"description": "What became of the reading, the sentence said back, the view."},
            404: {"description": "No such report.", **PROBLEM},
            409: {"description": "No reading of your answer waits.", **PROBLEM},
            **unauthenticated,
            **INVALID,
        },
    )
    async def confirm(
        report_id: str, body: ConfirmBody, authorization: str | None = Header(default=None)
    ) -> Any:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, needs_key)
        command = AnswerOnPage(
            tenant=who.tenant,
            report_id=report_id,
            identity=who.identity,
            confirmed=body.confirmed,
        )
        return await _answered(who, report_id, command)

    return router


class ReportAnswerBody(BaseModel):
    option: str | None = Field(
        default=None, min_length=1, description="The identifier of one offered answer."
    )
    text: str | None = Field(
        default=None, min_length=1, description="The answer in your words, as in the channel."
    )


def _wants_a_page(accept: str | None) -> bool:
    """Whether the request comes from a browser opening a link: it accepts HTML. A client that
    asks for JSON, or names no type, is answered as before."""
    return accept is not None and "text/html" in accept.lower()


def _report_page(report_id: str) -> str:
    """The report's page in the web app, relative to `{prefix}/owner/reports/{id}`, so that it
    is right under whatever prefix the instance is served (ADR-0063 §1)."""
    return f"../../app/#/reports/{quote(report_id, safe='')}"


def _refused(error: DecisionError) -> JSONResponse:
    if isinstance(error, UnknownRequest):
        return problem(404, str(error))
    if isinstance(error, NotTheDecider):
        return problem(403, str(error))
    if isinstance(error, NotAnswerable):
        return problem(409, str(error))
    return problem(422, str(error))


def _shown(reader: Reader, run: Run) -> bool:
    """Whether the reader may see the run: the one predicate the stream of changes asks too
    (ADR-0055 §5). Called through its module, so that no path holds a copy of it."""
    ref = RunRef(
        id=run.id, tenant=run.tenant, process_version=run.process_version, private=run.private
    )
    return visibility.may_see(reader, ref)


def _reads(services: RestServices) -> APIRouter:
    router = APIRouter(tags=["runs"])
    needs_key = "an account key is needed: Authorization: Bearer <key>"
    unauthenticated: dict[int | str, dict[str, Any]] = {
        401: {"description": "No account key, or one that proves no identity.", **PROBLEM}
    }

    @router.get(
        "/runs",
        summary="The runs you may see, newest first, a page at a time",
        description="The account key in `Authorization: Bearer` proves the identity, and only "
        "there: a key in the URL is not read. The answer holds the runs of your identity's "
        "tenant that the visibility predicate lets you see — the same predicate as the stream "
        "of changes (ADR-0055 §5) — newest first, runs created at the same moment in "
        "ascending id. A page reads at most `limit` runs; `next` is present when more follow, "
        "and is passed back as `after` (or `cursor`, the same) for the next page. A page may "
        "hold fewer runs than `limit` where the predicate withholds some, and `next` still "
        "leads on (ADR-0094). `state` (repeatable) keeps the runs in one of the states named, "
        "`process` the runs of one process, any version; both are applied where the runs are "
        "stored, and a cursor keeps its place within them (ADR-0319).",
        responses={
            200: {"description": "A page of runs as the run component records them."},
            **unauthenticated,
            **INVALID,
        },
    )
    async def list_runs(
        authorization: str | None = Header(default=None),
        limit: int = Query(
            default=PAGE_DEFAULT,
            ge=1,
            le=PAGE_MAXIMUM,
            description=f"How many runs a page reads at most; {PAGE_DEFAULT} unless given.",
        ),
        after: str | None = Query(
            default=None,
            min_length=1,
            description="The `next` of the page before; the first page without it.",
        ),
        cursor: str | None = Query(
            default=None, min_length=1, description="The same as `after`; give one of the two."
        ),
        state: Annotated[
            list[RunState] | None,
            Query(description="Only the runs in one of these states; repeatable."),
        ] = None,
        process: str | None = Query(
            default=None, min_length=1, description="Only the runs of this process."
        ),
    ) -> JSONResponse:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, needs_key)
        if after is not None and cursor is not None:
            return problem(422, "give `after` or `cursor`, not both")
        after = after or cursor
        mark = None if after is None else _mark(after)
        if after is not None and mark is None:
            return problem(422, "`after` is not the `next` of a page")
        reader = _reader(who)
        # A turn of a person's conversation never reaches a page, nor its cursor (ADR-0325 §7).
        where: dict[str, list[Any]] = {"private": [False]}
        if state:
            where["state"] = [str(s) for s in state]
        async with services.work.transaction(reader.tenant):
            if process is not None:
                where["process_version"] = await versions_run(services, reader.tenant, process)
            read = await services.runs.newest(
                reader.tenant, limit=limit + 1, after=mark, where=where
            )
        page = read[:limit]
        answer: dict[str, Any] = {
            "tenant": reader.tenant,
            "runs": [r.document() for r in page if _shown(reader, r)],
        }
        if len(read) > limit:
            answer["next"] = _cursor(page[-1])
        return JSONResponse(answer)

    @router.get(
        "/runs/{run_id}",
        summary="One run you may see",
        description="The account key in `Authorization: Bearer` proves the identity. A run you "
        "may not see is answered as one that does not exist.",
        responses={
            200: {"description": "The run."},
            **unauthenticated,
            404: {"description": "No such run that you may see.", **PROBLEM},
            **INVALID,
        },
    )
    async def get_run(run_id: str, authorization: str | None = Header(default=None)) -> Any:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, needs_key)
        reader = _reader(who)
        async with services.work.transaction(reader.tenant):
            run = await services.runs.get(reader.tenant, run_id)
        if run is None or not _shown(reader, run):
            return problem(404, f"no run {run_id!r} that you may see")
        return JSONResponse(run.document())

    @router.get(
        "/ledger/export",
        summary="The tenant's whole ledger, one entry per line, for verification outside Taktus",
        description="Every entry of your tenant's ledger in sequence order, each as the JSON "
        "document its hash covers, one per line (`application/x-ndjson`). Anyone with the file "
        "and the ledger's published hash rule recomputes every chain without Taktus: "
        "`deploy/backup/backup.py verify-export <file>` does (UC-6.1, ADR-0253). The entries "
        "carry identifiers, tokens and digests, no text. Only the role `owner` may export: the "
        "ledger holds every run of the tenant, also those a reader may not see.",
        responses={
            200: {"description": "The entries, one JSON document per line."},
            **unauthenticated,
            403: {"description": "Your roles do not include `owner`.", **PROBLEM},
            **INVALID,
        },
    )
    async def ledger_export(authorization: str | None = Header(default=None)) -> Any:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, needs_key)
        if EXPORTER not in who.roles:
            return problem(403, f"only the role {EXPORTER!r} exports the tenant's ledger")
        async with services.work.transaction(who.tenant):
            entries = await services.ledger.entries(who.tenant)
        return Response(content=exported(entries), media_type="application/x-ndjson")

    @router.get(
        "/runs/{run_id}/ledger",
        summary="The ledger entries of one run you may see, in sequence",
        description="The account key in `Authorization: Bearer` proves the identity. A run you "
        "may not see is answered as one that does not exist.",
        responses={
            200: {
                "description": "The entries, and whether the tenant's chain verifies from its "
                "last verified checkpoint, which `chain.checkpoint` names (ADR-0105)."
            },
            **unauthenticated,
            404: {"description": "No such run that you may see.", **PROBLEM},
            **INVALID,
        },
    )
    async def run_ledger(run_id: str, authorization: str | None = Header(default=None)) -> Any:
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, needs_key)
        reader = _reader(who)
        async with services.work.transaction(reader.tenant):
            run = await services.runs.get(reader.tenant, run_id)
            if run is None or not _shown(reader, run):
                return problem(404, f"no run {run_id!r} that you may see")
            entries = await services.ledger.entries(reader.tenant, run_id)
            verification = await services.ledger.verify(reader.tenant)
        return JSONResponse(
            {
                "run_id": run_id,
                "entries": [e.document() for e in entries],
                "chain": {
                    "intact": verification.intact,
                    "entries": verification.entries,
                    "checkpoint": verification.checkpoint,
                },
            }
        )

    return router


EXPORTER = "owner"
"""The role that exports a tenant's whole ledger (ADR-0253 §1)."""

RECONNECT_MILLIS = 1000
"""How long a reader waits before it reconnects, as the stream tells it (ADR-0055 §6)."""


PAGE_DEFAULT = 100
"""How many runs a page of `GET /runs` reads when the request does not say (ADR-0094)."""
PAGE_MAXIMUM = 500
"""The most runs one page of `GET /runs` reads: what it answers within its bound (ADR-0094)."""


async def versions_run(services: RestServices, tenant: str, process: str) -> list[str]:
    """The versions of a process that runs were created for, counted where the runs are stored:
    what a filter by process names (ADR-0319)."""
    counted = await services.runs.count(tenant, ("process_version",), where={"private": [False]})
    return sorted(
        str(version) for (version,) in counted if str(version).rpartition("@")[0] == process
    )


def _cursor(run: Run) -> str:
    """Where the next page starts, as the reader passes it back: opaque to them."""
    return marked(run.created_at, run.id)


def _mark(cursor: str) -> Mark | None:
    """The place a cursor names; None for one this surface did not hand out."""
    return unmarked(cursor)


def _reader(who: Resolution) -> Reader:
    return Reader(tenant=who.tenant, identity=who.identity, roles=who.roles, unseen=who.unseen)


def _sse(event: Snapshot | Change | None) -> str:
    """One event in the Server-Sent Events format: its type, its position as the `id`, its
    document as `data`. A heartbeat is a comment line."""
    if event is None:
        return ": heartbeat\n\n"
    name = "snapshot" if isinstance(event, Snapshot) else "change"
    data = json.dumps(event.document(), ensure_ascii=False, separators=(",", ":"))
    position = "" if event.position is None else f"id: {event.position}\n"
    return f"event: {name}\n{position}data: {data}\n\n"


def _changes(services: RestServices) -> APIRouter:
    router = APIRouter(tags=["changes"])

    @router.get(
        "/changes",
        summary="The changes of state, as they happen (Server-Sent Events)",
        description="One long-lived response, `text/event-stream`. The scope is the tenant of "
        "your identity, one process (`process`) or one run (`run`). The first event is a "
        "`snapshot` of the scope — the runs you may see in it, in the tenant scope those not "
        "yet ended, at most 1,000, the newest, with `truncated` where more were left; each "
        "with its state and the state of each step. With `snapshot=position` it carries the "
        "position alone, `listed: false` and no run, and nothing is read but the position "
        "(ADR-0317). Then one `change` for every ledger entry that records a change of "
        "state of a run, a step or a decision request in the scope, as it is recorded, with "
        "the process and version of its run. Each "
        "event's `id` is its position: the hash of a ledger entry. Reconnect with the last one "
        "you received as `Last-Event-ID`, to any replica: you receive every change after it, "
        "or a fresh `snapshot` when the position is unknown or more than 1,000 entries behind. "
        "A comment line every 15 seconds keeps the connection open. Nothing carries content, a "
        "figure or a person. The account key is read from `Authorization: Bearer` and nowhere "
        "else; a stream whose key no longer proves an identity ends (ADR-0055). The contract "
        "is `contracts/changes/v1`.",
        responses={
            200: {
                "description": "The stream of `snapshot` and `change` events.",
                "content": {"text/event-stream": {}},
            },
            401: {"description": "No account key, or one that proves no identity.", **PROBLEM},
            503: {
                "description": "This replica holds its maximum of open streams; try again "
                "after `Retry-After` seconds, possibly on another replica.",
                **PROBLEM,
            },
            **INVALID,
        },
    )
    async def changes(
        process: str | None = Query(
            default=None, min_length=1, description="Only the runs of this process."
        ),
        run: str | None = Query(default=None, min_length=1, description="Only this run."),
        snapshot: Literal["runs", "position"] = Query(
            default="runs",
            description="`position`: the opening snapshot carries the position alone and no "
            "run (ADR-0317 §2); `runs`, the default, lists the runs.",
        ),
        authorization: str | None = Header(default=None),
        last_event_id: str | None = Header(
            default=None,
            description="The position of the last event received: the stream resumes after it.",
        ),
    ) -> Response:
        if process is not None and run is not None:
            return problem(422, "name a process or a run, not both")
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, "an account key is needed: Authorization: Bearer <key>")
        scope = _scope(process, run)

        async def again() -> Reader | None:
            # Asked before every batch and heartbeat: the roles as they are then (ADR-0055 §5).
            current = await _authenticated(services, authorization)
            return None if current is None else _reader(current)

        try:
            events = await services.changes.open(
                _reader(who),
                scope,
                (last_event_id or "").strip() or None,
                again,
                listed=snapshot == "runs",
            )
        except StreamsFull as error:
            response = problem(503, str(error))
            response.headers["Retry-After"] = "1"
            return response

        async def body() -> AsyncIterator[str]:
            yield f"retry: {RECONNECT_MILLIS}\n\n"
            async for event in events:
                yield _sse(event)

        return StreamingResponse(
            body(),
            media_type="text/event-stream",
            # A proxy that buffers delays every change until its buffer fills (ADR-0055).
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @router.get(
        "/changes/recent",
        summary="The changes of the last minutes, for a strip of what just happened",
        description="The changes of state recorded in the last `minutes` (at most 60) in the "
        "scope — your tenant, one process (`process`) or one run (`run`) — that you may see, "
        "oldest first: each exactly as the stream `GET /changes` sends it, with the same "
        "projection, predicate and visibility. At most the newest 500 entries that change a "
        "state are read; `complete` is false where that bound cut older ones off (ADR-0317 §4). "
        "Nothing carries content, a figure or a person.",
        responses={
            200: {"description": "The changes, oldest first."},
            401: {"description": "No account key, or one that proves no identity.", **PROBLEM},
            **INVALID,
        },
    )
    async def recent(
        minutes: int = Query(
            default=RECENT_MINUTES,
            ge=1,
            le=RECENT_MINUTES,
            description=f"How many minutes back; {RECENT_MINUTES} unless given.",
        ),
        process: str | None = Query(
            default=None, min_length=1, description="Only the runs of this process."
        ),
        run: str | None = Query(default=None, min_length=1, description="Only this run."),
        authorization: str | None = Header(default=None),
    ) -> Response:
        if process is not None and run is not None:
            return problem(422, "name a process or a run, not both")
        who = await _authenticated(services, authorization)
        if who is None:
            return problem(401, "an account key is needed: Authorization: Bearer <key>")
        found = await services.changes.recent(_reader(who), _scope(process, run), minutes)
        return JSONResponse(
            {
                "minutes": minutes,
                "changes": [c.document() for c in found.changes],
                "complete": found.complete,
            }
        )

    return router


def _scope(process: str | None, run: str | None) -> Scope:
    if run is not None:
        return Scope(kind=ScopeKind.RUN, id=run)
    if process is not None:
        return Scope(kind=ScopeKind.PROCESS, id=process)
    return Scope(kind=ScopeKind.TENANT)

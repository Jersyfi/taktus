"""A conversation is its person's alone: no reader sees a turn's run (ADR-0325 §7, UC-1.14).

Every turn of "Ask Taktus" is a run that carries the person's message. A colleague of the same
tenant — with an ordinary role, with the owner's role, or holding `tenant.administer` — probes
every path that shows a run, its content, a count of it or a message about it: the run lists
and reads, its steps, origin, explanation, queries, spend and ledger entries, the stream and the
recent changes, Today, the overview, the process page and its spend, the figures and their CSV,
the views, the value pages, the summary, the operation, the incidents, the alerts, the takeover
instructions, the catalogue, a role's report, and their own agent's tools; and tries to start
the conversation process by hand, over HTTP and as a tool. Each finds nothing.

Every probe is first shown to find the turn with the rule off — the run unmarked and no process
private, as the code was before — for each of the three, so that "finds nothing" is the rule's
doing. The person keeps the turn in their conversation, and does not see it as a run either. An
escalation of a turn reaches nobody, and a turn that cannot be answered is said as such and
cancelled, waiting on nobody. An ordinary process's run is seen exactly as before.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml
from fakes import FakeWorker
from fakes.maturity import VERIFIED
from fakes.model import FakeModel
from fakes.takeover import instructed

from taktus.adapters.driven.connectors.loopback import LoopbackConnector
from taktus.adapters.driven.connectors.pool import StaticConnectorPool
from taktus.adapters.driven.memory import (
    MemoryProvenanceStore,
    MemoryRepository,
    MemoryTraceStore,
)
from taktus.adapters.driven.memory.queue import MemoryQueue
from taktus.adapters.driven.models import StaticModelPool
from taktus.adapters.driven.telemetry import NoTelemetry
from taktus.adapters.driven.workers.pool import StaticWorkerPool
from taktus.adapters.driving.rest.cursors import unmarked
from taktus.components.command.application.service import CommissionPlanHandler
from taktus.components.identity.domain.model import Right
from taktus.components.process.application.service.register_version import (
    RegisterProcessVersion,
    RegisterProcessVersionHandler,
)
from taktus.components.process.domain.model import Process, ProcessVersion
from taktus.components.reporting.application.service import ConfigureChannel
from taktus.components.reporting.domain.service import visibility
from taktus.components.run.application.service import ResumeRun, RunEngine
from taktus.components.run.domain.model import Cause, Run, RunState, RunSteering
from taktus.components.run.ports import Draft, DraftOption
from taktus.composition.agent_surface import AgentSurface
from taktus.composition.conversation import ConversationActs, mark_earlier_turns
from taktus.composition.escalations import EscalationWatch
from taktus.ports.traces import TraceLine
from taktus.shared.v1 import Command, Plan

from .conftest import TENANT, Services, a_run
from .test_operation import missing
from .test_step_trace import worked

type Client = tuple[httpx.AsyncClient, Services, str]

ROOT = Path(__file__).resolve().parents[3]
S09 = ROOT / "blueprints" / "self-operation" / "processes" / "S-09-conversation-turn.yaml"
CONVERSATION = "s09-conversation-turn"
PERSON = "idn_ada"
MESSAGE = "my salary talk with Bea is on Friday"
"""What the person says: what nobody else may read."""
AT = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)
COLLEAGUES = ("idn_bea", "idn_own", "idn_adm")
"""An ordinary role, the owner's role, and a role holding `tenant.administer`."""


@pytest.fixture(autouse=True)
def private() -> Iterator[None]:
    """The conversation process private, as the composition names it; cleared after."""
    visibility.keep_private((CONVERSATION,))
    yield
    visibility.keep_private(())


def bearer(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def daily() -> dict[str, Any]:
    return instructed(
        {
            "id": "daily",
            "version": "1",
            "name": "Daily",
            "autonomy": {"level": 3, "reason": "a test", "toward_next": "nothing"},
            "triggers": [],
            "limits": {"quota": {"units": 5}},
            "steps": [
                {
                    "id": "one",
                    "method": "rule",
                    "reason": "a fixed value",
                    "rejected": [],
                    "exactness": "exact",
                    "checks": [{"kind": "recomputation"}],
                    "work": {"rule": "constant", "value": 1},
                }
            ],
        }
    )


class Turns:
    """The conversation wired over the surface's stores: S-09 as shipped, a real run engine
    with its queue, the loopback connector, and a model that answers what its script says."""

    def __init__(self, given: Services) -> None:
        self.given = given
        self.queue = MemoryQueue(given.persistence, given.clock, lease_seconds=60)
        self.model = FakeModel(answer=json.dumps({"say": "Good luck on Friday.", "act": None}))
        loopback = LoopbackConnector()
        self.engine = RunEngine(
            maturities=VERIFIED,
            runs=given.runs,
            work=given.persistence,
            objects=given.objects,
            ledger=given.ledger,
            provenance=MemoryProvenanceStore(given.persistence),
            workers=StaticWorkerPool([("worker.fake", FakeWorker())]),
            models=StaticModelPool([("model.fake", ["reasoning"], self.model, "fake-model@1")]),
            clock=given.clock,
            ids=given.ids,
            telemetry=NoTelemetry(),
            connectors=StaticConnectorPool([("connector.loopback", loopback)]),
            queue=self.queue,
            steering=MemoryRepository(given.persistence, RunSteering),
        )
        agent = AgentSurface(
            processes=MemoryRepository(given.persistence, Process),
            versions=MemoryRepository(given.persistence, ProcessVersion),
            commission=CommissionPlanHandler(
                MemoryRepository(given.persistence, Command),
                MemoryRepository(given.persistence, Plan),
                given.persistence,
                given.clock,
                given.ids,
            ),
            engine=self.engine,
            ledger=given.ledger,
            work=given.persistence,
            clock=given.clock,
            ids=given.ids,
        )
        given.built_agent = agent
        given.built_talking = ConversationActs(
            conversations=given.conversations,
            building=given.building,
            agent=agent,
            identities=given.identities,
            runs=given.runs,
            work=given.persistence,
            process=CONVERSATION,
        )
        loopback.bind(conversing=given.built_talking)

    async def setup(self) -> str:
        """S-09 and an ordinary process registered, and the person's account key."""
        register = RegisterProcessVersionHandler(
            MemoryRepository(self.given.persistence, ProcessVersion),
            self.given.persistence,
            MemoryRepository(self.given.persistence, Process),
            ledger=self.given.ledger,
        )
        for bundle in (yaml.safe_load(S09.read_text(encoding="utf-8")), daily()):
            await register.execute(RegisterProcessVersion(bundle, tenant=TENANT, by="idn_admin"))
        _, key = await self.given.identities.add(TENANT, PERSON, (TENANT,), roles=("ops",))
        return key

    async def executed(self, run_id: str) -> Run:
        """The run, carried out by a runner as the queue hands it out."""
        async with self.given.persistence.transaction(TENANT):
            await self.queue.claim(TENANT, "runner-a", 5)
        return await self.engine.resume(
            ResumeRun(run_id=run_id, actor="runner-a", tenant=TENANT, on_claim=True)
        )

    async def traced(self, run_id: str, step_id: str) -> None:
        """A line of trace inside the step, as a worker's step would leave one."""
        async with self.given.persistence.transaction(TENANT):
            await MemoryTraceStore(self.given.persistence).append(
                TENANT,
                TraceLine(
                    run_id=run_id,
                    step_id=step_id,
                    assignment_id="asg_1",
                    seq=1,
                    ts=AT,
                    type="step.progress",
                    detail={"step_id": "inner", "message": MESSAGE},
                    recorded_at=AT,
                ),
            )


async def a_turn(http: httpx.AsyncClient, base: str, turns: Turns, key: str) -> Run:
    """The person's turn, said on the surface and answered to its end."""
    said = await http.post(f"{base}/conversation", json={"text": MESSAGE}, headers=bearer(key))
    assert said.status_code == 202, said.text
    run = await turns.executed(said.json()["run"])
    assert run.state is RunState.FINISHED, run
    assert run.identity == PERSON and run.inputs["message"] == MESSAGE
    await turns.traced(run.id, "think")
    return run


async def colleagues(given: Services) -> dict[str, str]:
    """Three colleagues of the same tenant: an ordinary role, the owner's role, and a role
    holding `tenant.administer`; each with the account key handed to them, each role allowed
    to start a process from its own agent. The owner's channel is configured, and a report for
    the ordinary role is set."""
    keys: dict[str, str] = {}
    for name, role in (("idn_bea", "ops"), ("idn_own", "owner"), ("idn_adm", "admin")):
        _, keys[name] = await given.identities.add(TENANT, name, (TENANT,), roles=(role,))
        await given.identities.grant(TENANT, role, Right.START, by="idn_admin")
    await given.identities.grant(TENANT, "admin", Right.ADMINISTER, by="idn_admin")
    await given.owner.configure.execute(
        ConfigureChannel(
            tenant=TENANT,
            document={
                "owner": "idn_own",
                "named": [],
                "channel": "channel.repo",
                "address": "acme/taktus#1",
                "language": "en",
            },
            actor="operator",
        )
    )
    return keys


async def mcp(http: httpx.AsyncClient, base: str, key: str, tool: str, **arguments: Any) -> Any:
    response = await http.post(
        f"{base}/mcp",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        },
        headers={"Accept": "application/json, text/event-stream", **bearer(key)},
    )
    assert response.status_code == 200, response.text
    result = response.json()["result"]
    return {"error": result.get("isError", False), **(result.get("structuredContent") or {})}


async def streamed(
    http: httpx.AsyncClient, base: str, given: Services, name: str, run: Run, *, scope: str
) -> set[str]:
    """The runs a stream of changes names to the identity: in its opening snapshot and in the
    changes sent after the tenant's first entry. The stream ends as the identity's key is
    replaced; the key the probes used before stays valid until then."""
    key = await given.identities.issue_key(TENANT, name)
    async with given.persistence.transaction(TENANT):
        first = (await given.ledger.entries(TENANT))[0].hash
    params = {"run": run.id} if scope == "run" else {"process": run.process_version.split("@")[0]}
    asked = asyncio.create_task(
        http.get(f"{base}/changes", params=params, headers={**bearer(key), "Last-Event-ID": first})
    )
    await asyncio.sleep(0.3)
    await given.identities.issue_key(TENANT, name)
    async with asyncio.timeout(5):
        response = await asked
    assert response.status_code == 200, response.text
    named: set[str] = set()
    for block in response.text.split("\n\n"):
        data = [line for line in block.split("\n") if line.startswith("data: ")]
        if not data:
            continue
        event = json.loads(data[0].removeprefix("data: "))
        named |= {r["id"] for r in event.get("runs", [])}
        if event.get("run"):
            named.add(event["run"])
    return named


async def rule(given: Services, run: Run, *, on: bool) -> None:
    """The rule on — the run marked, the process private — or off, as the code was before."""
    visibility.keep_private((CONVERSATION,) if on else ())
    async with given.persistence.transaction(TENANT):
        stored = await given.runs.get(TENANT, run.id)
        assert stored is not None
        await given.runs.put(TENANT, stored.model_copy(update={"private": on}))


async def found(
    http: httpx.AsyncClient,
    base: str,
    given: Services,
    name: str,
    key: str,
    run: Run,
    *,
    by_process: bool = True,
) -> dict[str, bool]:
    """Whether each path shows the identity the run, its message, or its process: a run, a
    count, a figure, a line or a report about it."""
    process = run.process_version.split("@")[0]
    step = "think" if process == CONVERSATION else "one"
    h = bearer(key)

    def names(text: str) -> bool:
        return run.id in text or MESSAGE in text or (by_process and process in text)

    async def ok(path: str) -> bool:
        return (await http.get(f"{base}{path}", headers=h)).status_code == 200

    async def shows(path: str, **params: str) -> bool:
        answer = await http.get(f"{base}{path}", params=params, headers=h)
        assert answer.status_code < 500, (path, answer.text)
        return answer.status_code == 200 and names(answer.text)

    listed = (await http.get(f"{base}/runs", headers=h)).json()["runs"]
    of_process = (await http.get(f"{base}/runs", params={"process": process}, headers=h)).json()
    recent = (await http.get(f"{base}/changes/recent", headers=h)).json()["changes"]
    by_hand = {"conversation": "cnv_by_hand", "message": "started by hand"}
    started = await http.post(
        f"{base}/catalogue/{process}/start",
        json={"inputs": by_hand, "accept_demand": True},
        headers=h,
    )
    agent_key = await given.identities.issue_agent_key(TENANT, name)
    agent_runs = (await mcp(http, base, agent_key, "list_runs"))["runs"]
    agent_run = await mcp(http, base, agent_key, "get_run", run_id=run.id)
    agent_start = await mcp(http, base, agent_key, "start_process", process=process, inputs=by_hand)
    agent_processes = await mcp(http, base, agent_key, "list_processes")
    seen = {
        "GET /runs": run.id in [r["id"] for r in listed],
        "GET /runs?process": run.id in [r["id"] for r in of_process["runs"]],
        "GET /runs/{id}": await ok(f"/runs/{run.id}"),
        "GET /runs/{id}/ledger": await ok(f"/runs/{run.id}/ledger"),
        "GET /runs/{id}/spend": await ok(f"/runs/{run.id}/spend"),
        "GET /levels/runs/{id}": await ok(f"/levels/runs/{run.id}"),
        "GET /levels/runs/{id}/stages": await ok(f"/levels/runs/{run.id}/stages"),
        "GET /levels/origins/{id}/{step}": await ok(f"/levels/origins/{run.id}/{step}"),
        "GET explanation": await ok(f"/levels/runs/{run.id}/steps/{step}/explanation"),
        "GET queries": await ok(f"/levels/runs/{run.id}/steps/{step}/queries"),
        "GET /changes/recent": run.id in [c.get("run") for c in recent],
        "GET /levels/today": await shows("/levels/today"),
        "GET /levels/overview": await shows("/levels/overview"),
        "GET /levels/processes/{id}": await shows(f"/levels/processes/{process}"),
        "GET /processes/{id}/spend": await shows(f"/processes/{process}/spend"),
        "GET /processes/{id}/takeover": await shows(f"/processes/{process}/takeover"),
        "GET /figures": await shows("/figures"),
        "GET /figures.csv": await shows("/figures.csv"),
        "GET /summary": await shows("/summary"),
        "GET /catalogue": await shows("/catalogue"),
        "GET /incidents": await shows("/incidents"),
        "GET /operation": await shows("/operation"),
        "GET /value/index": await shows("/value/index"),
        "GET /value/transformation": await shows("/value/transformation"),
        "GET /value/proposals": await shows("/value/proposals"),
        "GET /value/knowledge": await shows("/value/knowledge"),
        "POST /catalogue/{id}/start": started.status_code < 300,
        "GET /reports/definitions/ops/now": await shows("/reports/definitions/ops/now"),
        "GET /reports/definitions/owners/now": await shows("/reports/definitions/owners/now"),
        "MCP list_runs": run.id in [r["id"] for r in agent_runs],
        "MCP get_run": not agent_run["error"],
        "MCP list_processes": names(json.dumps(agent_processes)),
        "MCP start_process": not agent_start["error"],
    }
    texts = [
        (await http.get(f"{base}{path}", headers=h)).text
        for path in (f"/runs/{run.id}", f"/levels/runs/{run.id}", "/runs")
    ]
    seen["the message"] = any(MESSAGE in t for t in texts)
    # Last: each stream ends by replacing the identity's key.
    seen["GET /changes?run"] = run.id in await streamed(http, base, given, name, run, scope="run")
    seen["GET /changes?process"] = run.id in await streamed(
        http, base, given, name, run, scope="process"
    )
    return seen


REPORTS = {"GET /reports/definitions/ops/now", "GET /reports/definitions/owners/now"}
FIGURES = {"GET /figures", "GET /figures.csv", "GET /summary"}
UNNAMED = {"GET /operation", "GET /value/knowledge"}
OWNERS_VALUE = {"GET /value/proposals", "GET /value/transformation"}
NOT_SHOWN_EVEN_WITHOUT_THE_RULE = {
    "idn_bea": REPORTS | FIGURES | UNNAMED | OWNERS_VALUE,
    "idn_own": REPORTS | UNNAMED,
    "idn_adm": REPORTS | FIGURES | UNNAMED | OWNERS_VALUE,
}
"""Probes that show nothing of a turn with or without the rule, kept so that a path that starts
to show one fails: a role's report counts no run of a process by itself; the figures, their CSV
and the summary are the owner's view until a view gives them to another role (ADR-0241); the
operation's line counts incidents without naming them; the knowledge value names no process
without knowledge; the transformation and the proposals are the owner's value pages."""


async def reports_for_roles(http: httpx.AsyncClient, base: str, owner: str) -> None:
    """A report on request for the ordinary role, and one for the owner's role."""
    for report, role in (("ops", "ops"), ("owners", "owner")):
        stored = await http.put(
            f"{base}/reports/definitions/{report}",
            json={
                "reader_role": role,
                "trigger": "request",
                "channel": "channel.repo",
                "address": "acme/taktus#2",
            },
            headers=bearer(owner),
        )
        assert stored.status_code == 200, stored.text


async def test_a_colleague_the_owner_and_an_administrator_find_nothing_of_a_turn(
    client: Client,
) -> None:
    http, given, base = client
    turns = Turns(given)
    person = await turns.setup()
    run = await a_turn(http, base, turns, person)
    assert run.private, "the conversation marks its run"
    keys = await colleagues(given)
    await reports_for_roles(http, base, keys["idn_own"])
    about = missing(process=CONVERSATION).model_copy(update={"run_id": run.id})
    given.operation.incidents_of[TENANT] = [about]

    for name in COLLEAGUES:
        await rule(given, run, on=False)
        control = await found(http, base, given, name, keys[name], run)
        keys[name] = await given.identities.issue_key(TENANT, name)
        await rule(given, run, on=True)
        seen = await found(http, base, given, name, keys[name], run)
        keys[name] = await given.identities.issue_key(TENANT, name)
        shown = [path for path, shown in seen.items() if shown]
        assert shown == [], (name, shown)
        missed = {path for path, seen in control.items() if not seen}
        assert missed == NOT_SHOWN_EVEN_WITHOUT_THE_RULE[name], (name, sorted(missed))


async def test_the_mark_alone_hides_a_turn_whatever_the_process_is_called(
    client: Client,
) -> None:
    """The setting renamed or removed: the marked run stays hidden, by its own mark."""
    http, given, base = client
    turns = Turns(given)
    person = await turns.setup()
    run = await a_turn(http, base, turns, person)
    keys = await colleagues(given)
    visibility.keep_private(())
    seen = await found(http, base, given, "idn_own", keys["idn_own"], run, by_process=False)
    # Without the setting the process is an ordinary one: it may be started by hand.
    shown = [p for p, shown in seen.items() if shown and "start" not in p.lower()]
    assert shown == [], shown


async def counted(http: httpx.AsyncClient, base: str, key: str) -> dict[str, Any]:
    """What the owner reads counted of the conversation process: its runs by state on its
    page, and its figures that count runs."""
    h = bearer(key)
    page = (await http.get(f"{base}/levels/processes/{CONVERSATION}", headers=h)).json()
    figures = (await http.get(f"{base}/figures", headers=h)).json()["figures"]
    return {
        "page": page["process"]["text"],
        "counts": page.get("counts"),
        "figures": sorted(
            (f["id"], f["value"])
            for f in figures
            if f.get("subject") == CONVERSATION and f["id"].startswith("value.runs")
        ),
    }


async def test_the_mark_alone_keeps_a_turn_out_of_every_count_and_figure(
    client: Client,
) -> None:
    """The setting removed: the process is an ordinary one, and its page and figures are seen;
    the marked turn is counted in none of them. Unmarked, as before the mark, it would be."""
    http, given, base = client
    turns = Turns(given)
    person = await turns.setup()
    run = await a_turn(http, base, turns, person)
    _, key = await given.identities.add(TENANT, "idn_own", (TENANT,), roles=("owner",))
    visibility.keep_private(())
    marked = await counted(http, base, key)
    assert "with 3 steps and 0 runs" in marked["page"], marked
    assert marked["figures"] == [], "a process with a marked run has no figure"
    async with given.persistence.transaction(TENANT):
        await given.runs.put(TENANT, run.model_copy(update={"private": False}))
    unmarked = await counted(http, base, key)
    assert "with 3 steps and 1 runs" in unmarked["page"] or "and 1 run" in unmarked["page"], (
        unmarked
    )
    assert unmarked["counts"] != marked["counts"], "the probe sees a turn that is not marked"
    assert ("value.runs_ended", 1.0) in unmarked["figures"], unmarked


async def test_the_person_has_the_turn_in_their_conversation_and_not_as_a_run(
    client: Client,
) -> None:
    http, given, base = client
    turns = Turns(given)
    key = await turns.setup()
    run = await a_turn(http, base, turns, key)
    await colleagues(given)

    view = (await http.get(f"{base}/conversation", headers=bearer(key))).json()
    person, taktus = view["turns"]
    assert person["text"] == MESSAGE and taktus["text"] == "Good luck on Friday."
    assert taktus["run"] == run.id and view["thinking"] is None

    seen = await found(http, base, given, PERSON, key, run)
    assert [path for path, shown in seen.items() if shown] == []


async def test_a_turn_that_cannot_be_answered_reaches_nobody_and_waits_on_nobody(
    client: Client,
) -> None:
    """The model unreachable: the step would fall back to the owner. The escalation is recorded
    as not sent, no report reaches the owner's channel or `GET /owner/reports`, the person is
    told that no answer was formed, and the run is cancelled as its person."""
    http, given, base = client
    turns = Turns(given)
    person = await turns.setup()
    keys = await colleagues(given)
    turns.model.unreachable = "the model does not answer"
    said = await http.post(f"{base}/conversation", json={"text": MESSAGE}, headers=bearer(person))
    assert said.status_code == 202, said.text
    run = await turns.executed(said.json()["run"])
    assert run.state is RunState.ESCALATED and run.private, run

    watch = EscalationWatch(
        ledger=given.ledger,
        runs=given.runs,
        versions=MemoryRepository(given.persistence, ProcessVersion),
        work=given.persistence,
        clock=given.clock,
        channels=given.owner.channel,
        raising=given.owner.raising,
        reports=given.owner.queries,
    )
    looked = await watch.look(TENANT)
    assert looked.delivered == ()
    async with given.persistence.transaction(TENANT):
        handled = [
            (e.kind, e.outcome)
            for e in await given.ledger.entries(TENANT, run.id)
            if e.kind.startswith("escalation.")
        ]
    assert handled == [("escalation.not_sent", "private")]
    assert given.deliveries.said == [], "nothing reaches the owner's channel"
    reports = await http.get(f"{base}/owner/reports", headers=bearer(keys["idn_own"]))
    assert reports.status_code == 200 and run.id not in reports.text

    view = (await http.get(f"{base}/conversation", headers=bearer(person))).json()
    assert view["turns"][-1]["text"].startswith("No answer was formed")
    assert view["thinking"] is None
    async with given.persistence.transaction(TENANT):
        ended = await given.runs.get(TENANT, run.id)
    assert ended is not None
    assert ended.state is RunState.HALTED and ended.cause is Cause.CANCELLED, ended


async def test_the_trace_of_a_private_run_is_read_and_shared_by_nobody(client: Client) -> None:
    """S-09 has no worker step and so no trace: a worker's run, marked private, stands in."""
    http, given, base = client
    run = await worked(given)
    _, owner = await given.identities.add(TENANT, "idn_own", (TENANT,), roles=("owner",))
    path = f"{base}/levels/runs/{run.id}/steps/w/trace"
    assert (await http.get(path, headers=bearer(owner))).status_code == 200
    async with given.persistence.transaction(TENANT):
        await given.runs.put(TENANT, run.model_copy(update={"private": True}))
    assert (await http.get(path, headers=bearer(owner))).status_code == 404
    shared = await http.post(f"{path}/shares", json={"role": "ops"}, headers=bearer(owner))
    assert shared.status_code == 404


async def test_an_ordinary_process_run_is_seen_as_before(client: Client) -> None:
    http, given, base = client
    turns = Turns(given)
    person = await turns.setup()
    who = await given.identities.authenticate(person)
    assert who is not None
    run = await turns.executed((await given.agent.start(who, "daily", {}, accept_demand=True)).id)
    assert run.state is RunState.FINISHED and not run.private, run
    keys = await colleagues(given)
    await reports_for_roles(http, base, keys["idn_own"])

    for name in COLLEAGUES:
        seen = await found(http, base, given, name, keys[name], run)
        keys[name] = await given.identities.issue_key(TENANT, name)
        visibility.keep_private(())
        before = await found(http, base, given, name, keys[name], run)
        keys[name] = await given.identities.issue_key(TENANT, name)
        visibility.keep_private((CONVERSATION,))
        changed = {
            k
            for k in seen
            if k not in ("POST /catalogue/{id}/start", "MCP start_process") and seen[k] != before[k]
        }
        assert changed == set(), (name, changed)


async def test_a_colleagues_pages_reveal_nothing_of_a_turn_cursor_included(
    client: Client,
) -> None:
    """Paging one run at a time, by process or not, a colleague reads no turn and no cursor
    that names one: a turn never reaches a page, so no page ends on it."""
    http, given, base = client
    turns = Turns(given)
    person = await turns.setup()
    who = await given.identities.authenticate(person)
    assert who is not None
    ordinary = await turns.executed(
        (await given.agent.start(who, "daily", {}, accept_demand=True)).id
    )
    turn = await a_turn(http, base, turns, person)
    keys = await colleagues(given)
    h = bearer(keys["idn_own"])
    for params in ({"limit": "1"}, {"limit": "1", "process": CONVERSATION}):
        listed: list[str] = []
        cursors: list[str] = []
        query = dict(params)
        while True:
            page = (await http.get(f"{base}/runs", params=query, headers=h)).json()
            listed += [r["id"] for r in page["runs"]]
            if "next" not in page:
                break
            cursors.append(page["next"])
            query = {**params, "after": page["next"]}
        assert turn.id not in listed, params
        named = [mark.id for c in cursors if (mark := unmarked(c)) is not None]
        assert turn.id not in named, (params, named)
    assert listed == [] and cursors == [], "a page of the conversation process holds nothing"
    everything = (await http.get(f"{base}/runs", params={"limit": "5"}, headers=h)).json()
    assert [r["id"] for r in everything["runs"]] == [ordinary.id]


def draft(run: str, request_id: str) -> Draft:
    return Draft(
        id=request_id,
        run=run,
        step="a",
        class_="legal",
        situation=f"Run {run} has reached step a, whose act is anchored.",
        question="Does Taktus go ahead with step a?",
        options=(
            DraftOption(
                id="A", proposal="Go ahead.", consequence="It acts.", recommended=True, reason="r"
            ),
            DraftOption(id="B", proposal="Do not.", consequence="It waits.", recommended=False),
        ),
        blocking=(run,),
        due=AT.date(),
        decider="finance.lead",
    )


async def test_a_request_raised_by_a_turn_is_addressed_to_its_person_alone(
    client: Client,
) -> None:
    """A holder of the deciding role, the owner among them, neither lists, reads nor answers a
    request a turn raised, and nothing of it reaches the owner's channel; its person does.
    An ordinary run's request reaches the role as before."""
    http, given, base = client
    await colleagues(given)
    keys: dict[str, str] = {}
    for name, roles in (
        ("idn_dbe", ("finance.lead",)),
        ("idn_dow", ("owner", "finance.lead")),
        ("idn_dad", ("admin", "finance.lead")),
    ):
        _, keys[name] = await given.identities.add(TENANT, name, (TENANT,), roles=roles)
    _, person = await given.identities.add(TENANT, PERSON, (TENANT,), roles=("ops",))
    turn = await a_run(given, "run_turn")
    await a_run(given, "run_plain")
    async with given.persistence.transaction(TENANT):
        await given.runs.put(TENANT, turn.model_copy(update={"private": True, "identity": PERSON}))
    await given.decisions.requests.raise_request(TENANT, draft("run_turn", "dr_turn"))
    await given.decisions.requests.raise_request(TENANT, draft("run_plain", "dr_plain"))

    for name in keys:
        h = bearer(keys[name])
        listed = (await http.get(f"{base}/decisions", headers=h)).json()
        assert "dr_turn" not in json.dumps(listed) and "dr_plain" in json.dumps(listed), name
        assert (await http.get(f"{base}/decisions/dr_turn", headers=h)).status_code == 403
        answered = await http.post(
            f"{base}/decisions/dr_turn/answer", json={"option": "A"}, headers=h
        )
        assert answered.status_code == 403, (name, answered.text)
        agent = await given.identities.issue_agent_key(TENANT, name)
        tools = await mcp(http, base, agent, "list_decisions")
        assert "dr_turn" not in json.dumps(tools), name
    assert not any("dr_turn" in said.text for said in given.deliveries.said)

    mine = (await http.get(f"{base}/decisions", headers=bearer(person))).json()
    assert "dr_turn" in json.dumps(mine) and "dr_plain" not in json.dumps(mine)
    assert (await http.get(f"{base}/decisions/dr_turn", headers=bearer(person))).status_code == 200


async def test_turns_stored_before_the_mark_are_marked_when_the_instance_starts(
    client: Client,
) -> None:
    """A turn stored unmarked — before the mark, or by a replica of an earlier release — is
    marked at the next start; another process's run is left as it is, and a second start
    marks nothing more."""
    http, given, base = client
    turns = Turns(given)
    person = await turns.setup()
    who = await given.identities.authenticate(person)
    assert who is not None
    ordinary = await turns.executed(
        (await given.agent.start(who, "daily", {}, accept_demand=True)).id
    )
    turn = await a_turn(http, base, turns, person)
    async with given.persistence.transaction(TENANT):
        await given.runs.put(TENANT, turn.model_copy(update={"private": False}))
    assert await mark_earlier_turns((TENANT,), given.runs, given.persistence, CONVERSATION) == 1
    assert await mark_earlier_turns((TENANT,), given.runs, given.persistence, CONVERSATION) == 0
    async with given.persistence.transaction(TENANT):
        marked = await given.runs.get(TENANT, turn.id)
        left = await given.runs.get(TENANT, ordinary.id)
    assert marked is not None and marked.private
    assert left is not None and not left.private

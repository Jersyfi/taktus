"""A conversation is its person's alone: no reader sees a turn's run (ADR-0325 §7, UC-1.14).

Every turn of "Ask Taktus" is a run of the conversation process, and the run carries the
person's message. A colleague of the same tenant — with an ordinary role, with the owner's role,
or holding `tenant.administer` — lists runs, reads the turn's run by its id, its steps, the
origin, explanation and queries of a step, its trace, its spend and its ledger entries; tries to
share its trace; opens the stream of changes and reads the recent ones; reads the counts of
Today, the overview and the process; and asks the tools `list_runs` and `get_run` of their own
agent. Each finds nothing. The person themselves does not see the turn as a run either: they
see it in their conversation, and the turn still completes.

Every probe is first shown to find the turn while the rule is off, so that "finds nothing" is
the rule's doing and not a probe that could find nothing at all. An ordinary process's run stays
seen as before.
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
from taktus.components.command.application.service import CommissionPlanHandler
from taktus.components.identity.domain.model import Right
from taktus.components.process.application.service.register_version import (
    RegisterProcessVersion,
    RegisterProcessVersionHandler,
)
from taktus.components.process.domain.model import Process, ProcessVersion
from taktus.components.reporting.domain.service import visibility
from taktus.components.run.application.service import ResumeRun, RunEngine
from taktus.components.run.domain.model import Run, RunState
from taktus.composition.agent_surface import AgentSurface
from taktus.composition.conversation import ConversationActs
from taktus.ports.traces import TraceLine
from taktus.shared.v1 import Command, Plan

from .conftest import TENANT, Services

type Client = tuple[httpx.AsyncClient, Services, str]

ROOT = Path(__file__).resolve().parents[3]
S09 = ROOT / "blueprints" / "self-operation" / "processes" / "S-09-conversation-turn.yaml"
CONVERSATION = "s09-conversation-turn"
PERSON = "idn_ada"
MESSAGE = "my salary talk with Bea is on Friday"
"""What the person says: what nobody else may read."""
AT = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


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
    holding `tenant.administer`; each with the account key handed to them."""
    keys: dict[str, str] = {}
    for name, role in (("idn_bea", "ops"), ("idn_own", "owner"), ("idn_adm", "admin")):
        _, keys[name] = await given.identities.add(TENANT, name, (TENANT,), roles=(role,))
    await given.identities.grant(TENANT, "admin", Right.ADMINISTER, by="idn_admin")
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


async def found(
    http: httpx.AsyncClient, base: str, given: Services, name: str, key: str, run: Run
) -> dict[str, bool]:
    """Whether each reading path shows the identity the run, its content or a count of it."""
    process = run.process_version.split("@")[0]
    step = "think" if process == CONVERSATION else "one"
    h = bearer(key)

    async def ok(path: str) -> bool:
        return (await http.get(f"{base}{path}", headers=h)).status_code == 200

    async def names(path: str, **params: str) -> bool:
        answer = await http.get(f"{base}{path}", params=params, headers=h)
        assert answer.status_code in (200, 404), answer.text
        return answer.status_code == 200 and (run.id in answer.text or process in answer.text)

    listed = (await http.get(f"{base}/runs", headers=h)).json()["runs"]
    by_process = (await http.get(f"{base}/runs", params={"process": process}, headers=h)).json()
    shared = await http.post(
        f"{base}/levels/runs/{run.id}/steps/{step}/trace/shares", json={"role": "ops"}, headers=h
    )
    recent = (await http.get(f"{base}/changes/recent", headers=h)).json()["changes"]
    agent_key = await given.identities.issue_agent_key(TENANT, name)
    agent_runs = (await mcp(http, base, agent_key, "list_runs"))["runs"]
    agent_run = await mcp(http, base, agent_key, "get_run", run_id=run.id)
    seen = {
        "GET /runs": run.id in [r["id"] for r in listed],
        "GET /runs?process": run.id in [r["id"] for r in by_process["runs"]],
        "GET /runs/{id}": await ok(f"/runs/{run.id}"),
        "GET /runs/{id}/ledger": await ok(f"/runs/{run.id}/ledger"),
        "GET /runs/{id}/spend": await ok(f"/runs/{run.id}/spend"),
        "GET /levels/runs/{id}": await ok(f"/levels/runs/{run.id}"),
        "GET /levels/runs/{id}/stages": await ok(f"/levels/runs/{run.id}/stages"),
        "GET /levels/origins/{id}/{step}": await ok(f"/levels/origins/{run.id}/{step}"),
        "GET explanation": await ok(f"/levels/runs/{run.id}/steps/{step}/explanation"),
        "GET queries": await ok(f"/levels/runs/{run.id}/steps/{step}/queries"),
        "GET trace": await ok(f"/levels/runs/{run.id}/steps/{step}/trace"),
        "POST trace share": shared.status_code == 200,
        "GET /changes/recent": run.id in [c.get("run") for c in recent],
        "GET /levels/today": await names("/levels/today"),
        "GET /levels/overview": await names("/levels/overview"),
        "GET /levels/processes/{id}": await names(f"/levels/processes/{process}"),
        "MCP list_runs": run.id in [r["id"] for r in agent_runs],
        "MCP get_run": not agent_run["error"],
    }
    if process == CONVERSATION:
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


TRACE = {"GET trace", "POST trace share"}
"""Only a worker's step has a trace (ADR-0135), and neither process here has one: these two
probes find nothing with or without the rule. That the rule closes the trace and its sharing
to every role, the owner's included, is `tests/components/reporting/test_visibility.py`."""


async def test_a_colleague_the_owner_and_an_administrator_find_nothing_of_a_turn(
    client: Client,
) -> None:
    http, given, base = client
    turns = Turns(given)
    person = await turns.setup()
    run = await a_turn(http, base, turns, person)
    keys = await colleagues(given)

    visibility.keep_private(())
    control = await found(http, base, given, "idn_own", keys["idn_own"], run)
    missed = [path for path, seen in control.items() if not seen]
    assert missed == sorted(TRACE), f"without the rule the owner finds the turn: {missed}"
    keys["idn_own"] = await given.identities.issue_key(TENANT, "idn_own")

    visibility.keep_private((CONVERSATION,))
    for name, key in keys.items():
        seen = await found(http, base, given, name, key, run)
        shown = [path for path, shown in seen.items() if shown]
        assert shown == [], (name, shown)


async def test_the_person_has_the_turn_in_their_conversation_and_not_as_a_run(
    client: Client,
) -> None:
    http, given, base = client
    turns = Turns(given)
    key = await turns.setup()
    run = await a_turn(http, base, turns, key)

    view = (await http.get(f"{base}/conversation", headers=bearer(key))).json()
    person, taktus = view["turns"]
    assert person["text"] == MESSAGE and taktus["text"] == "Good luck on Friday."
    assert taktus["run"] == run.id and view["thinking"] is None

    seen = await found(http, base, given, PERSON, key, run)
    assert [path for path, shown in seen.items() if shown] == []


async def test_an_ordinary_process_run_is_seen_as_before(client: Client) -> None:
    http, given, base = client
    turns = Turns(given)
    person = await turns.setup()
    who = await given.identities.authenticate(person)
    assert who is not None
    run = await turns.executed((await given.agent.start(who, "daily", {}, accept_demand=True)).id)
    assert run.state is RunState.FINISHED, run
    keys = await colleagues(given)

    for name in ("idn_own", "idn_bea"):
        seen = await found(http, base, given, name, keys[name], run)
        keys[name] = await given.identities.issue_key(TENANT, name)
        visibility.keep_private(())
        before = await found(http, base, given, name, keys[name], run)
        visibility.keep_private((CONVERSATION,))
        assert seen == before, name
        missed = [path for path, shown in seen.items() if not shown]
        assert missed == sorted(TRACE), (name, missed)

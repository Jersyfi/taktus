"""A conversation turn is its person's alone, on every read, in the stream and in every count
(ADR-0339, UC-1.14 §2 "Nobody reads another person's conversation").

A run of a version whose runs are each their starter's alone — a turn of S-09 — is read by the
person who took it. Another person of the same tenant, an administrator who holds the tenant's
owner role and every right among them, reads it nowhere: each read answers 404 as for a run that
does not exist, the stream's snapshot leaves it out, and no count shows it. The starter reads
every one of the same paths.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx

from taktus.components.identity.domain.model import Right
from taktus.components.run.domain.model import Run, RunState
from taktus.ports.ledger import Fact
from taktus.shared.v1 import LedgerRefs

from .conftest import TENANT, Services, a_run

type Client = tuple[httpx.AsyncClient, Services, str]

TURN = "run_turn"
STARTER = "idn_ada"
ADMINISTRATOR = "idn_eve"
READS = (
    f"/runs/{TURN}",
    f"/runs/{TURN}/ledger",
    f"/runs/{TURN}/spend",
    f"/levels/runs/{TURN}",
    f"/levels/runs/{TURN}/stages",
    f"/levels/runs/{TURN}/steps/a/queries",
)
"""Every read of one run by its identifier that answers the run's starter."""


def bearer(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


async def a_turn(given: Services) -> Run:
    """A turn of the starter's conversation that failed: escalated, and waiting for them."""
    run = (await a_run(given, TURN)).model_copy(
        update={"identity": STARTER, "visibility": "starter", "state": RunState.ESCALATED}
    )
    async with given.persistence.transaction(TENANT):
        await given.runs.put(TENANT, run)
        await given.ledger.record(
            TENANT,
            Fact(
                kind="run.escalated",
                refs=LedgerRefs(tenant=TENANT, process_version="p@1", run_id=TURN),
                outcome="failure",
            ),
        )
    return run


async def people(given: Services) -> tuple[str, str]:
    """The starter's key, and the key of an administrator who holds the owner role and every
    right a role can hold."""
    _, starter = await given.identity.person(TENANT, STARTER)
    _, administrator = await given.identity.directory.add(
        TENANT, ADMINISTRATOR, (TENANT,), roles=("owner",)
    )
    for right in Right:
        await given.identity.directory.grant(TENANT, "owner", right, by=ADMINISTRATOR)
    return starter, administrator


async def snapshot(http: httpx.AsyncClient, given: Services, base: str, key: str, name: str) -> Any:
    """The stream's snapshot for the reader; the stream ends when the reader's key is retired."""
    asked = asyncio.create_task(http.get(f"{base}/changes", headers=bearer(key)))
    await asyncio.sleep(0.2)
    await given.identities.issue_key(TENANT, name)
    async with asyncio.timeout(5):
        response = await asked
    assert response.status_code == 200, response.text
    data = response.text.split("\n\n")[1].split("\n")[-1]
    return json.loads(data.removeprefix("data: "))


async def test_every_read_of_a_turn_answers_its_starter_and_404_to_an_administrator(
    client: Client,
) -> None:
    http, given, base = client
    await a_turn(given)
    starter, administrator = await people(given)
    for path in READS:
        mine = await http.get(f"{base}{path}", headers=bearer(starter))
        assert mine.status_code == 200, f"{path}: {mine.text}"
        theirs = await http.get(f"{base}{path}", headers=bearer(administrator))
        assert theirs.status_code == 404, f"{path}: another person's turn, {theirs.text}"
        nothing = await http.get(
            f"{base}{path.replace(TURN, 'run_nothing')}", headers=bearer(administrator)
        )
        assert theirs.text.replace(TURN, "?") == nothing.text.replace("run_nothing", "?"), (
            f"{path}: answered as for a run that does not exist"
        )


async def test_the_list_and_the_wrong_result_leave_out_another_persons_turn(
    client: Client,
) -> None:
    http, given, base = client
    await a_turn(given)
    await a_run(given, "run_1")
    starter, administrator = await people(given)
    listed = (await http.get(f"{base}/runs", headers=bearer(administrator))).json()
    assert [r["id"] for r in listed["runs"]] == ["run_1"]
    listed = (await http.get(f"{base}/runs", headers=bearer(starter))).json()
    assert sorted(r["id"] for r in listed["runs"]) == ["run_1", TURN]


async def test_the_streams_snapshot_shows_a_turn_to_its_starter_alone(client: Client) -> None:
    http, given, base = client
    await a_turn(given)
    starter, administrator = await people(given)
    theirs = await snapshot(http, given, base, administrator, ADMINISTRATOR)
    assert TURN not in {r["id"] for r in theirs["runs"]}
    mine = await snapshot(http, given, base, starter, STARTER)
    assert TURN in {r["id"] for r in mine["runs"]}


async def test_no_count_shows_a_turn_and_a_failed_turn_waits_for_its_starter_only(
    client: Client,
) -> None:
    http, given, base = client
    await a_turn(given)
    starter, administrator = await people(given)
    theirs = (await http.get(f"{base}/levels/today", headers=bearer(administrator))).json()
    assert theirs["counts"]["failed_last_24h"] == 0
    assert theirs["counts"]["waiting_on_a_person"] == 0
    assert TURN not in json.dumps(theirs["waits"])
    mine = (await http.get(f"{base}/levels/today", headers=bearer(starter))).json()
    assert [w["link"] for w in mine["waits"]] == [f"#/runs/{TURN}"], "it waits for its person"
    for key in (administrator, starter):
        overview = (await http.get(f"{base}/levels/overview", headers=bearer(key))).json()
        counted = [
            (p["id"], p.get("working"), p.get("waiting"))
            for area in overview["areas"]
            for p in area["processes"]
        ]
        assert all(not working and not waiting for _, working, waiting in counted), counted

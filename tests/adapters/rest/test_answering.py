"""A waiting step answered on the HTTP surface (ADR-0039 as amended, DEC-0245).

The routes go through a real run engine over the world's stores. A wait that names no role is
answered by the person on whose behalf the run acts; one that names a role by a holder of it;
holding `run.steer` adds nobody. A run of another tenant is answered as none. The same answer
repeated says so and records nothing. Today lists the step for the person it waits for, and for
nobody else. The engine's own rule is held by `tests/governance/test_answering.py`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
import pytest
import typer
import yaml

from taktus.adapters.driving.cli.main import app
from taktus.components.identity.domain.model import Right
from taktus.components.run.application.service import StartRun
from taktus.components.run.domain.model import Run
from taktus.ports.persistence import ClaimTimedOut
from taktus.ports.worker import ComputeLimit, Limits
from taktus.shared.v1 import (
    Commissioned,
    ExactnessClass,
    Method,
    Plan,
    PlanResult,
    PlanStatus,
    Step,
)

from .conftest import OTHER, TENANT, Services

type Client = tuple[httpx.AsyncClient, Services, str]

ADA = "idn_ada"
"""On whose behalf the runs act."""
BOB = "idn_bob"


def bearer(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def confirmed_by_hand() -> tuple[Step, dict[str, Any]]:
    return (
        Step(
            id="check",
            method=Method.RULE,
            reason="r",
            rejected=(),
            exactness=ExactnessClass.EXACT,
        ),
        {"rule": "constant", "value": 1},
    )


def for_the_role() -> tuple[Step, dict[str, Any]]:
    return (
        Step(
            id="approve",
            method=Method.HUMAN,
            reason="a person approves what leaves the house",
            rejected=(),
            role="finance-lead",
        ),
        {"task": "approve the payment run"},
    )


async def waiting(
    given: Services,
    *definition: tuple[Step, dict[str, Any]],
    level: int = 2,
    tenant: str = TENANT,
    rehearsal: bool = False,
) -> Run:
    """A run started on Ada's behalf, as the engine leaves it at its first wait."""
    at = given.clock.now()
    plan = Plan(
        id="pln_1",
        command_id="cmd_1",
        goal="g",
        autonomy_level=level,  # type: ignore[arg-type]
        steps=tuple(s for s, _ in definition),
        results_in=PlanResult.RUN,
        status=PlanStatus.COMMISSIONED,
        commissioned=Commissioned(by=ADA, at=at),
    )
    return await given.step_answers.start(
        StartRun(
            plan=plan,
            work={s.id: w for s, w in definition},
            budget=Limits(compute=ComputeLimit(seconds=10, resource_class="cpu.small")),
            process_version="p@1",
            actor=ADA,
            tenant=tenant,
            rehearsal=rehearsal,
        )
    )


async def people(given: Services) -> tuple[str, str]:
    """Ada, on whose behalf the runs act, and Bob, of the role `steering`, which holds
    `run.steer`: the right to pause and cancel any run, and nothing more here."""
    _, ada = await given.identity.person(TENANT, ADA)
    _, bob = await given.identity.person(TENANT, BOB)
    await given.identity.directory.set_roles(TENANT, BOB, ["steering"])
    await given.identity.directory.grant(TENANT, "steering", Right.STEER_RUN)
    return ada, bob


async def entries(given: Services, run: Run, kind: str) -> list[str | None]:
    async with given.persistence.transaction(run.tenant):
        found = await given.ledger.entries(run.tenant, run.id)
    return [e.refs.actor for e in found if e.kind == kind]


async def test_a_step_is_confirmed_by_the_runs_person_and_run_steer_alone_confirms_nothing(
    client: Client,
) -> None:
    http, given, base = client
    ada, bob = await people(given)
    run = await waiting(given, confirmed_by_hand())
    path = f"{base}/runs/{run.id}/steps/check"

    listed = await http.get(f"{base}/runs/{run.id}/waits", headers=bearer(ada))
    assert listed.status_code == 200, listed.text
    (step,) = listed.json()["steps"]
    assert step["step_id"] == "check" and step["answers"] == ["confirm", "reject"]
    assert step["role"] is None and step["cause"] == "awaiting_confirmation"
    assert (await http.get(f"{base}/runs/{run.id}/waits", headers=bearer(bob))).json()[
        "steps"
    ] == []

    refused = await http.post(f"{path}/confirm", headers=bearer(bob))
    assert refused.status_code == 403, refused.text
    assert "on whose behalf" in refused.json()["detail"]
    assert await entries(given, run, "step.confirmed") == []

    done = await http.post(f"{path}/confirm", headers=bearer(ada))
    assert done.status_code == 202, done.text
    assert done.json() | {"text": ""} == {
        "run_id": run.id,
        "step_id": "check",
        "answer": "confirm",
        "already": False,
        "run_state": "waiting_human",
        "step_state": "planned",
        "text": "",
    }
    assert await entries(given, run, "step.confirmed") == [ADA]
    assert given.queue is not None
    async with given.persistence.transaction(TENANT):
        jobs = await given.queue.claim(TENANT, "runner", 5)
    assert [j.payload["run_id"] for j in jobs] == [run.id], "a runner executes it, not the api"

    again = await http.post(f"{path}/confirm", headers=bearer(ada))
    assert again.status_code == 200 and again.json()["already"] is True
    assert await entries(given, run, "step.confirmed") == [ADA], "the repeat recorded nothing"
    assert (await http.post(f"{path}/reject", headers=bearer(ada))).status_code == 409


async def test_a_step_for_a_role_is_answered_by_its_holder_and_not_by_the_runs_person(
    client: Client,
) -> None:
    http, given, base = client
    ada, bob = await people(given)
    run = await waiting(given, for_the_role(), level=3)
    path = f"{base}/runs/{run.id}/steps/approve"

    assert (await http.post(f"{path}/performed", headers=bearer(ada))).status_code == 403
    assert (await http.post(f"{path}/performed", headers=bearer(bob))).status_code == 403
    await given.identity.directory.set_roles(TENANT, BOB, ["steering", "finance-lead"])
    (step,) = (await http.get(f"{base}/runs/{run.id}/waits", headers=bearer(bob))).json()["steps"]
    assert step["role"] == "finance-lead" and step["answers"] == ["performed", "reject"]
    assert (await http.post(f"{path}/confirm", headers=bearer(bob))).status_code == 409

    done = await http.post(f"{path}/performed", headers=bearer(bob))
    assert done.status_code == 202, done.text
    assert done.json()["step_state"] == "succeeded"
    assert await entries(given, run, "step.performed") == [BOB]


async def test_a_rejection_halts_the_run(client: Client) -> None:
    http, given, base = client
    ada, _ = await people(given)
    run = await waiting(given, confirmed_by_hand())
    rejected = await http.post(f"{base}/runs/{run.id}/steps/check/reject", headers=bearer(ada))
    assert rejected.status_code == 202, rejected.text
    assert rejected.json()["run_state"] == "halted"
    assert await entries(given, run, "step.declined") == [ADA]


async def test_a_run_of_another_tenant_is_answered_as_none_and_nothing_is_recorded(
    client: Client,
) -> None:
    http, given, base = client
    ada, _ = await people(given)
    run = await waiting(given, confirmed_by_hand(), tenant=OTHER)
    for path in (f"runs/{run.id}/waits", f"runs/{run.id}/steps/check/confirm"):
        method = "GET" if path.endswith("waits") else "POST"
        answer = await http.request(method, f"{base}/{path}", headers=bearer(ada))
        assert answer.status_code == 404 and OTHER not in answer.text
        assert (await http.request(method, f"{base}/{path}")).status_code == 401
    assert await entries(given, run, "step.confirmed") == []


async def test_a_rehearsal_asks_nobody_and_nothing_of_it_is_answered(client: Client) -> None:
    http, given, base = client
    ada, _ = await people(given)
    run = await waiting(given, confirmed_by_hand(), rehearsal=True)
    assert run.state == "finished"
    listed = await http.get(f"{base}/runs/{run.id}/waits", headers=bearer(ada))
    assert listed.json()["steps"] == []
    answer = await http.post(f"{base}/runs/{run.id}/steps/check/confirm", headers=bearer(ada))
    assert answer.status_code == 409


async def test_today_lists_the_step_for_the_person_it_waits_for_and_for_nobody_else(
    client: Client,
) -> None:
    http, given, base = client
    ada, bob = await people(given)
    run = await waiting(given, confirmed_by_hand())

    mine = (await http.get(f"{base}/levels/today", headers=bearer(ada))).json()
    assert mine["counts"]["waiting_for_you"] == 1
    (item,) = mine["waits"]
    assert item["kind"] == "step"
    assert item["link"] == f"#/runs/{run.id}/steps/check"
    assert item["title"] == f"Confirm step check of run {run.id} (p@1)"

    theirs = (await http.get(f"{base}/levels/today", headers=bearer(bob))).json()
    assert theirs["counts"]["waiting_for_you"] == 0 and theirs["waits"] == []
    assert theirs["counts"]["waiting_on_a_person"] == 1, "the run still counts as waiting"

    await http.post(f"{base}/runs/{run.id}/steps/check/confirm", headers=bearer(ada))
    after = (await http.get(f"{base}/levels/today", headers=bearer(ada))).json()
    assert after["counts"]["waiting_for_you"] == 0


# --- both ways in: the command line and the web app ---------------------------------------------

ROOT = Path(__file__).resolve().parents[3]
OPENAPI = yaml.safe_load((ROOT / "api" / "openapi.yaml").read_text(encoding="utf-8"))
WEB = ROOT / "web" / "src" / "lib"
CLI: Any = typer.main.get_command(app)

BOTH_WAYS = (
    ("confirm", "submit", "--approve", "step.confirm"),
    ("performed", "submit", "--performed", "step.performed"),
    ("reject", "run", "--reject", "step.reject"),
)
"""Each answer: the operation's last segment, the command and its flag, the web app's mark."""


@pytest.mark.parametrize(("answer", "command", "flag", "act"), BOTH_WAYS)
def test_each_answer_is_on_the_command_line_on_the_surface_and_on_the_run_page(
    answer: str, command: str, flag: str, act: str
) -> None:
    """A person answers a waiting step on the command line or in the web app, the same answer
    either way (ADR-0039 as amended). These are a person's own answers, not administrative acts
    (ADR-0279), so they are held here and not in the inventory of acts."""
    flags = {o for p in CLI.commands[command].params for o in getattr(p, "opts", ())}
    assert {flag, "--resume"} <= flags, f"taktusctl {command} {flag}"
    assert "post" in OPENAPI["paths"][f"/runs/{{run_id}}/steps/{{step_id}}/{answer}"]
    assert f'data-act="{act}"' in (WEB / "AnswerPanel.svelte").read_text(encoding="utf-8")
    assert "<AnswerPanel" in (WEB / "RunPage.svelte").read_text(encoding="utf-8")


async def test_who_may_is_checked_before_anything_is_said_of_an_answered_step(
    client: Client,
) -> None:
    """A reader the wait was not addressed to learns nothing of the answer, not even that it
    was given: `403`, as while the step waited."""
    http, given, base = client
    ada, bob = await people(given)
    run = await waiting(given, confirmed_by_hand())
    path = f"{base}/runs/{run.id}/steps/check"
    assert (await http.post(f"{path}/confirm", headers=bearer(ada))).status_code == 202
    for what in ("confirm", "reject"):
        late = await http.post(f"{path}/{what}", headers=bearer(bob))
        assert late.status_code == 403, late.text


async def test_a_claim_held_too_long_is_a_conflict_to_try_again(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    http, given, base = client
    ada, _ = await people(given)
    run = await waiting(given, confirmed_by_hand())

    async def busy(command: Any) -> Any:
        raise ClaimTimedOut("the claim 'run.answer:run_1' was held past the bound")

    monkeypatch.setattr(given.step_answers, "answer", busy)
    answer = await http.post(f"{base}/runs/{run.id}/steps/check/confirm", headers=bearer(ada))
    assert answer.status_code == 409 and answer.json()["title"] == "Try again"

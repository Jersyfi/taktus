"""One guard for every route that takes a process identifier, and the right of a process on the
acts that prepare or try a change of one (stage 0, rows 0.3 and 0.5; UC-6.4 §2, UC-7.3 §2).

A process the organisation's structure keeps from a reader's sight is answered as one that does
not exist: `404` in the same words for an item or an act, an empty list for a list. A model
trial, an offer declined and an evaluation case confirmed or rejected need `process.approve`
once a role of the tenant holds a right of a process, as registering a version does. Each
test shows both sides: the person who may succeeds, the other is refused, and nothing changed.
"""

from __future__ import annotations

import httpx

from taktus.components.identity.domain.model import Right
from taktus.components.identity.domain.model.structure import PlacedKind

from .conftest import TENANT, Services
from .test_evaluations import Evaluations
from .test_process_level import bundle, register
from .test_proposals import Acts
from .test_spend_and_trials import Trials

type Client = tuple[httpx.AsyncClient, Services, str]


def bearer(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


async def two_teams(given: Services) -> tuple[str, str]:
    """`invoices` placed in `support`; a person in `support` who sees it, one in `sales` who
    does not. Their keys."""
    structure = given.identity.structure
    assert structure is not None
    await structure.add_unit(TENANT, "support", "Support", TENANT, by="idn_admin")
    await structure.add_unit(TENANT, "sales", "Sales", TENANT, by="idn_admin")
    await structure.place(TENANT, PlacedKind.PROCESS, "invoices", "support", by="idn_admin")
    _, seeing = await given.identity.person(TENANT, "idn_ann", (TENANT, "support"))
    _, blind = await given.identity.person(TENANT, "idn_bob", (TENANT, "sales"))
    return seeing, blind


async def test_a_hidden_process_s_proposals_are_answered_as_a_process_nobody_has(
    client: Client,
) -> None:
    http, given, base = client
    await register(given, bundle("1"))
    seeing, blind = await two_teams(given)
    made = await http.post(
        f"{base}/processes/invoices/proposals",
        json={"bundle": bundle("2", review=True)},
        headers=bearer(seeing),
    )
    assert made.status_code == 201, made.text
    proposal = made.json()["id"]
    one = f"{base}/processes/invoices/proposals/{proposal}"
    assert (await http.get(one, headers=bearer(seeing))).status_code == 200

    listed = await http.get(f"{base}/processes/invoices/proposals", headers=bearer(blind))
    nobody = await http.get(f"{base}/processes/nothing/proposals", headers=bearer(blind))
    assert listed.status_code == nobody.status_code == 200
    assert listed.json() == nobody.json() == {"proposals": []}

    hidden = await http.get(one, headers=bearer(blind))
    absent = await http.get(f"{base}/processes/nothing/proposals/{proposal}", headers=bearer(blind))
    assert hidden.status_code == absent.status_code == 404
    assert "review" not in hidden.text and "invoices@" not in hidden.text

    given.acts = acts = Acts()
    for path, body in (
        (f"{base}/processes/invoices/proposals", {"bundle": bundle("3")}),
        (f"{one}/discard", None),
        (f"{one}/rehearse", {}),
        (f"{one}/commission", {}),
        (f"{base}/processes/invoices/rollback", {"version": "1"}),
    ):
        refused = await http.post(path, json=body, headers=bearer(blind))
        assert refused.status_code == 404, (path, refused.text)
        assert refused.json()["detail"] == "no process 'invoices'"
    assert acts.calls == [], "no act reached the service"
    still = (await http.get(one, headers=bearer(seeing))).json()
    assert still["state"] == "proposed", "the proposal was neither discarded nor commissioned"
    assert [
        p["id"]
        for p in (
            await http.get(f"{base}/processes/invoices/proposals", headers=bearer(seeing))
        ).json()["proposals"]
    ] == [proposal], "nothing was proposed by the person who cannot see it"

    done = await http.post(f"{one}/commission", json={}, headers=bearer(seeing))
    assert done.status_code == 200 and [c[0] for c in acts.calls] == ["commission"]


async def test_a_hidden_process_s_evaluations_are_answered_as_absent(client: Client) -> None:
    http, given, base = client
    given.evaluated = evaluations = Evaluations()
    seeing, blind = await two_teams(given)
    path = f"{base}/processes/invoices"
    assert (await http.get(f"{path}/evaluations", headers=bearer(seeing))).json()["evaluations"]
    assert (await http.get(f"{path}/evaluations", headers=bearer(blind))).json() == {
        "evaluations": []
    }
    assert (await http.get(f"{path}/evaluation-cases", headers=bearer(blind))).json() == {
        "cases": []
    }
    hidden = await http.get(f"{path}/evaluations/evl_1", headers=bearer(blind))
    assert hidden.status_code == 404
    for act in ("confirm", "reject"):
        refused = await http.post(
            f"{path}/evaluation-cases/cor-1/{act}", json={}, headers=bearer(blind)
        )
        assert refused.status_code == 404, refused.text
    assert evaluations.calls == []


async def test_the_templates_list_only_versions_of_processes_the_reader_sees(
    client: Client,
) -> None:
    http, given, base = client
    await register(given, bundle("1"))
    seeing, blind = await two_teams(given)
    shown = (await http.get(f"{base}/plans/templates", headers=bearer(seeing))).json()
    assert [t["ref"] for t in shown["templates"]] == ["invoices@1"]
    hidden = (await http.get(f"{base}/plans/templates", headers=bearer(blind))).json()
    assert hidden == {"templates": []}


async def test_a_trial_naming_a_hidden_process_is_answered_as_absent(client: Client) -> None:
    http, given, base = client
    given.tried = trials = Trials()
    seeing, blind = await two_teams(given)
    body = {
        "purpose": "drafting",
        "candidates": ["model.fake"],
        "cases": [{"process": "invoices", "inputs": {}}],
    }
    refused = await http.post(f"{base}/trials", json=body, headers=bearer(blind))
    assert refused.status_code == 404 and trials.started == []
    started = await http.post(f"{base}/trials", json=body, headers=bearer(seeing))
    assert started.status_code == 201 and len(trials.started) == 1


async def approvers(given: Services) -> tuple[str, str]:
    """A tenant whose `process-owner` role holds `process.approve`: one person holding it, one
    holding no right. Their keys."""
    await given.identities.grant(TENANT, "process-owner", Right.PROCESS_APPROVE)
    _, owner = await given.identity.person(TENANT, "idn_ann")
    await given.identities.set_roles(TENANT, "idn_ann", ["process-owner"])
    _, viewer = await given.identity.person(TENANT, "idn_viewer")
    return owner, viewer


async def test_a_trial_and_a_declined_offer_need_the_right_to_approve_a_version(
    client: Client,
) -> None:
    http, given, base = client
    given.tried = trials = Trials()
    owner, viewer = await approvers(given)
    start = {"purpose": "drafting", "candidates": ["model.fake"]}
    decline = {"purpose": "drafting", "occasion": "introduced", "model": "model.fake"}

    refused = await http.post(f"{base}/trials", json=start, headers=bearer(viewer))
    assert refused.status_code == 403 and "process.approve" in refused.json()["detail"]
    refused = await http.post(f"{base}/trials/offers/decline", json=decline, headers=bearer(viewer))
    assert refused.status_code == 403
    assert trials.started == [] and trials.declined == [], "nothing was started or declined"

    started = await http.post(f"{base}/trials", json=start, headers=bearer(owner))
    assert started.status_code == 201 and len(trials.started) == 1
    declined = await http.post(f"{base}/trials/offers/decline", json=decline, headers=bearer(owner))
    assert declined.status_code == 200 and len(trials.declined) == 1
    # Reading stays open to every person, as before.
    assert (await http.get(f"{base}/trials", headers=bearer(viewer))).status_code == 200


async def test_an_evaluation_case_is_confirmed_or_rejected_only_with_the_right_to_approve(
    client: Client,
) -> None:
    http, given, base = client
    given.evaluated = evaluations = Evaluations()
    owner, viewer = await approvers(given)
    path = f"{base}/processes/replies/evaluation-cases/cor-1"
    for act in ("confirm", "reject"):
        refused = await http.post(f"{path}/{act}", json={}, headers=bearer(viewer))
        assert refused.status_code == 403, refused.text
    assert evaluations.calls == [], "no case changed"
    assert (await http.post(f"{path}/confirm", json={}, headers=bearer(owner))).status_code == 200
    assert (await http.post(f"{path}/reject", json={}, headers=bearer(owner))).status_code == 200
    assert [c[0] for c in evaluations.calls] == ["confirm", "reject"]


async def test_where_no_role_holds_a_right_of_a_process_the_acts_stay_open_as_registration_is(
    client: Client,
) -> None:
    """Registration asks for the rights of a process only once a role holds one (ADR-0257 §2);
    these acts are asked the same way, so that none needs a wider right than registering."""
    http, given, base = client
    given.tried = trials = Trials()
    _, anyone = await given.identity.person(TENANT, "idn_viewer")
    started = await http.post(
        f"{base}/trials",
        json={"purpose": "drafting", "candidates": ["model.fake"]},
        headers=bearer(anyone),
    )
    assert started.status_code == 201 and len(trials.started) == 1

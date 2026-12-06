"""Data-protection requests and the processing evidence on the HTTP surface (UC-11.2, ADR-0176).

The routes reach the same service `taktusctl subject` reaches, over this world's stores. What a
request finds and erases is held by `tests/composition/test_subjects.py`; here: a request is
prepared, shown and listed with the caller as its actor; it is carried out only with the
identity check stated; an export is in the answer; another tenant's request is not found; a
withdrawn request cannot be confirmed; a key is needed; the evidence is read. Every route needs
a role holding `tenant.administer` (ADR-0176 §10): a person without a role, or with a role
without the right, is refused and changes nothing.
"""

from __future__ import annotations

from typing import Any

import httpx
import pytest
from fakes import FakeIdentifiers

from taktus.adapters.driven.memory import (
    MemoryObjectStore,
    MemoryProvenanceStore,
    MemoryRepository,
    MemoryTraceStore,
)
from taktus.adapters.driven.memory.tenant_store import MemoryTenantStore
from taktus.components.governance.application.service import SubjectRequests
from taktus.components.governance.domain.model import SubjectRequest
from taktus.components.identity.domain.model import Right
from taktus.composition.subjects import RunHoldings

from .conftest import OTHER, TENANT, Services, a_run

type Client = tuple[httpx.AsyncClient, Services, str]


def bearer(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


class Evidence:
    async def evidence(self, tenant: str) -> dict[str, Any]:
        return {"tenant": tenant, "legally_reviewed": False, "processing": []}


async def administrator(given: Services, tenant: str, name: str) -> str:
    """A person whose role holds `tenant.administer` in the tenant; their key."""
    _, key = await given.identities.add(tenant, name, (tenant,), roles=("dpo",))
    await given.identities.grant(tenant, "dpo", Right.ADMINISTER)
    return key


def wire(given: Services) -> None:
    async def locations(tenant: str) -> dict[str, str | None]:
        return {}

    given.requested = SubjectRequests(
        MemoryRepository(given.persistence, SubjectRequest),
        RunHoldings(
            runs=given.runs,
            provenance=MemoryProvenanceStore(given.persistence),
            ledger=given.ledger,
            objects=MemoryObjectStore(),
            work=given.persistence,
            tenants=MemoryTenantStore(given.persistence),
            traces=MemoryTraceStore(given.persistence),
            locations=locations,
        ),
        given.ledger,
        given.persistence,
        given.clock,
        FakeIdentifiers(),
    )
    given.evidenced = Evidence()


async def test_a_request_is_prepared_and_carried_out_only_with_the_identity_check(
    client: Client,
) -> None:
    http, given, base = client
    wire(given)
    await a_run(given)
    key = await administrator(given, TENANT, "idn_dpo")

    prepared = await http.post(
        f"{base}/subjects/requests",
        json={"kind": "erasure", "subject": "cust-1"},
        headers=bearer(key),
    )
    assert prepared.status_code == 201, prepared.text
    body = prepared.json()
    request = body["id"]
    assert body["state"] == "prepared" and body["prepared_by"] == "idn_dpo"
    assert body["holds"] == {"runs": 0, "objects": 0, "kept": 0, "in_flight": []}

    listed = (await http.get(f"{base}/subjects/requests", headers=bearer(key))).json()
    assert [r["id"] for r in listed["requests"]] == [request]

    unchecked = await http.post(
        f"{base}/subjects/requests/{request}/confirm",
        json={"identity_checked": False},
        headers=bearer(key),
    )
    assert unchecked.status_code == 409, unchecked.text
    shown = (await http.get(f"{base}/subjects/requests/{request}", headers=bearer(key))).json()
    assert shown["state"] == "prepared"

    done = await http.post(
        f"{base}/subjects/requests/{request}/confirm",
        json={"identity_checked": True},
        headers=bearer(key),
    )
    assert done.status_code == 200, done.text
    assert done.json()["state"] == "carried_out" and done.json()["carried_out_by"] == "idn_dpo"
    async with given.persistence.transaction(TENANT):
        recorded = await given.ledger.entries(TENANT)
    kinds = [e.kind for e in recorded]
    assert "subject.request_prepared" in kinds and "subject.erased" in kinds
    assert "cust-1" not in str([e.document() for e in recorded])


async def test_an_access_export_is_in_the_answer_and_a_withdrawn_request_stays_withdrawn(
    client: Client,
) -> None:
    http, given, base = client
    wire(given)
    key = await administrator(given, TENANT, "idn_dpo")
    access = (
        await http.post(
            f"{base}/subjects/requests",
            json={"kind": "access", "subject": "cust-2"},
            headers=bearer(key),
        )
    ).json()
    exported = await http.post(
        f"{base}/subjects/requests/{access['id']}/confirm",
        json={"identity_checked": True},
        headers=bearer(key),
    )
    assert exported.status_code == 200, exported.text
    assert exported.json()["export"]["subject"] == "cust-2"

    ended = (
        await http.post(
            f"{base}/subjects/requests",
            json={"kind": "erasure", "subject": "cust-2"},
            headers=bearer(key),
        )
    ).json()
    withdrawn = await http.post(
        f"{base}/subjects/requests/{ended['id']}/withdraw", headers=bearer(key)
    )
    assert withdrawn.status_code == 200 and withdrawn.json()["state"] == "withdrawn"
    again = await http.post(
        f"{base}/subjects/requests/{ended['id']}/confirm",
        json={"identity_checked": True},
        headers=bearer(key),
    )
    assert again.status_code == 409, again.text


async def test_another_tenant_s_request_is_not_found_and_a_key_is_needed(client: Client) -> None:
    http, given, base = client
    wire(given)
    key = await administrator(given, TENANT, "idn_dpo")
    stranger = await administrator(given, OTHER, "idn_eve")
    mine = (
        await http.post(
            f"{base}/subjects/requests",
            json={"kind": "access", "subject": "cust-1"},
            headers=bearer(key),
        )
    ).json()
    theirs = await http.get(f"{base}/subjects/requests/{mine['id']}", headers=bearer(stranger))
    assert theirs.status_code == 404
    confirm = await http.post(
        f"{base}/subjects/requests/{mine['id']}/confirm",
        json={"identity_checked": True},
        headers=bearer(stranger),
    )
    assert confirm.status_code == 404
    assert (await http.get(f"{base}/subjects/requests")).status_code == 401
    assert (await http.get(f"{base}/evidence")).status_code == 401


async def test_the_evidence_is_read_for_the_caller_s_tenant(client: Client) -> None:
    http, given, base = client
    wire(given)
    key = await administrator(given, TENANT, "idn_dpo")
    read = await http.get(f"{base}/evidence", headers=bearer(key))
    assert read.status_code == 200, read.text
    assert read.json() == {"tenant": TENANT, "legally_reviewed": False, "processing": []}


ROUTES: dict[str, tuple[str, str, Any]] = {
    "list": ("GET", "/subjects/requests", None),
    "prepare": ("POST", "/subjects/requests", {"kind": "erasure", "subject": "cust-1"}),
    "show": ("GET", "/subjects/requests/{request}", None),
    "confirm": ("POST", "/subjects/requests/{request}/confirm", {"identity_checked": True}),
    "withdraw": ("POST", "/subjects/requests/{request}/withdraw", None),
    "evidence": ("GET", "/evidence", None),
}
"""Every route of the data-protection requests and the evidence, with a body that would act."""

NOT_ADMIN = "an administrative act needs a role holding tenant.administer"


async def recorded(given: Services) -> list[Any]:
    """The tenant's ledger entries, oldest first."""
    async with given.persistence.transaction(TENANT):
        return list(await given.ledger.entries(TENANT))


async def refused_or_served(client: Client, who: str) -> tuple[str, str, str]:
    """A prepared erasure, the administrator's key, and the caller's: no role, a role without
    the right, or the administrator."""
    http, given, base = client
    wire(given)
    key = await administrator(given, TENANT, "idn_dpo")
    request = (
        await http.post(
            f"{base}/subjects/requests",
            json={"kind": "erasure", "subject": "cust-1"},
            headers=bearer(key),
        )
    ).json()["id"]
    if who == "none":
        _, caller = await given.identity.person(TENANT, "idn_plain")
    elif who == "other_right":
        _, caller = await given.identities.add(TENANT, "idn_lead", (TENANT,), roles=("lead",))
        await given.identities.grant(TENANT, "lead", Right.PROCESS_STEER)
    else:
        caller = key
    return request, key, caller


@pytest.mark.parametrize("who", ["none", "other_right"])
@pytest.mark.parametrize("route", sorted(ROUTES))
async def test_every_route_refuses_a_person_whose_roles_do_not_hold_the_right(
    client: Client, route: str, who: str
) -> None:
    http, given, base = client
    request, key, caller = await refused_or_served(client, who)
    before = await recorded(given)
    method, path, body = ROUTES[route]
    answered = await http.request(
        method, f"{base}{path.format(request=request)}", json=body, headers=bearer(caller)
    )
    assert answered.status_code == 403, answered.text
    assert answered.json()["detail"] == NOT_ADMIN
    after = await recorded(given)
    assert len(after) == len(before), "a refused call leaves no entry: nothing read or erased"
    assert "subject.erased" not in [e.kind for e in after]
    shown = (await http.get(f"{base}/subjects/requests/{request}", headers=bearer(key))).json()
    assert shown["state"] == "prepared", "a refused act changes nothing"
    listed = (await http.get(f"{base}/subjects/requests", headers=bearer(key))).json()
    assert [r["id"] for r in listed["requests"]] == [request], "a refused prepare stores nothing"


@pytest.mark.parametrize("route", sorted(ROUTES))
async def test_every_route_serves_a_person_whose_role_holds_the_right(
    client: Client, route: str
) -> None:
    http, given, base = client
    request, _, caller = await refused_or_served(client, "admin")
    before = len(await recorded(given))
    method, path, body = ROUTES[route]
    answered = await http.request(
        method, f"{base}{path.format(request=request)}", json=body, headers=bearer(caller)
    )
    assert answered.status_code < 300, answered.text
    new = (await recorded(given))[before:]
    assert new, "every act and every read is a ledger entry (UC-10.2 §2)"
    assert {e.refs.actor for e in new} == {"idn_dpo"}, "naming who did it"
    assert "cust-1" not in str([e.document() for e in new]), "and never the subject"
    if route == "show":
        [read] = new
        assert (read.kind, read.refs.action) == ("administration.read", "subject.show")
        assert read.refs.subject_request_id == request, "a read of one request names it"


@pytest.mark.parametrize("route", sorted(ROUTES))
async def test_another_tenant_s_administrator_sees_nothing_of_this_tenant(
    client: Client, route: str
) -> None:
    http, given, base = client
    request, key, _ = await refused_or_served(client, "admin")
    stranger = await administrator(given, OTHER, "idn_eve")
    method, path, body = ROUTES[route]
    answered = await http.request(
        method, f"{base}{path.format(request=request)}", json=body, headers=bearer(stranger)
    )
    if route in ("show", "confirm", "withdraw"):
        assert answered.status_code == 404, answered.text
    elif route == "list":
        assert answered.json() == {"requests": []}
    else:
        assert answered.json()["tenant"] == OTHER, "prepared or read in the caller's own tenant"
    shown = (await http.get(f"{base}/subjects/requests/{request}", headers=bearer(key))).json()
    assert shown["state"] == "prepared", "another tenant's act changes nothing here"

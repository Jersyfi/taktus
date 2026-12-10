"""Data-protection requests and the processing evidence on the HTTP surface (UC-11.2, ADR-0176,
ADR-0342).

The routes reach the same service `taktusctl subject` reaches, over this world's stores. What a
request finds and erases is held by `tests/composition/test_subjects.py`; here: every route of a
request needs a role holding `tenant.administer`, and a person without it is refused with
nothing changed; a request is prepared, shown and listed with the caller as its actor; it is
carried out only with the identity check stated and the caller's account key entered again for
that one act; an export is never in the answer but fetched once; an erasure keeps its subject
only as a digest; another tenant's request is not found; a withdrawn request cannot be
confirmed; a key is needed; the evidence is read.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import httpx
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
from taktus.components.governance.domain.model.subjects import subject_digest
from taktus.components.identity.domain.model import Right
from taktus.composition.subjects import RunHoldings

from .conftest import OTHER, TENANT, Services, a_run
from .test_session import SAME_ORIGIN, browser

__all__ = ["browser"]

type Client = tuple[httpx.AsyncClient, Services, str]

WRONG_KEY = "This key is not yours. Nothing was done."


def bearer(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


class Evidence:
    async def evidence(self, tenant: str) -> dict[str, Any]:
        return {"tenant": tenant, "legally_reviewed": False, "processing": []}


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


async def administrator(given: Services, name: str = "idn_dpo", tenant: str = TENANT) -> str:
    """A person whose role holds `tenant.administer`; their account key."""
    await given.identities.grant(tenant, "data-protection", Right.ADMINISTER)
    _, key = await given.identity.person(tenant, name)
    await given.identities.set_roles(tenant, name, ["data-protection"])
    return key


async def prepared(http: httpx.AsyncClient, base: str, key: str, kind: str, subject: str) -> str:
    made = await http.post(
        f"{base}/subjects/requests", json={"kind": kind, "subject": subject}, headers=bearer(key)
    )
    assert made.status_code == 201, made.text
    identifier: str = made.json()["id"]
    return identifier


async def carried_out(
    http: httpx.AsyncClient, base: str, key: str, request: str, *, again: str | None = None
) -> httpx.Response:
    """The two calls of carrying a request out: the check asked, then settled with the key
    (`again`, the caller's own unless given)."""
    path = f"{base}/subjects/requests/{request}/confirm"
    first = await http.post(path, json={"identity_checked": True}, headers=bearer(key))
    assert first.status_code == 428, first.text
    check = first.json()["check"]["id"]
    return await http.post(
        path,
        json={"identity_checked": True, "check": check, "key": again or key},
        headers=bearer(key),
    )


async def state_of(given: Services, request: str) -> str:
    found = await given.subject_requests.get(TENANT, request)
    assert found is not None
    state: str = found.state.value
    return state


async def test_a_request_is_prepared_and_carried_out_only_with_the_identity_check(
    client: Client,
) -> None:
    http, given, base = client
    wire(given)
    await a_run(given)
    key = await administrator(given)

    request = await prepared(http, base, key, "erasure", "cust-1")
    body = (await http.get(f"{base}/subjects/requests/{request}", headers=bearer(key))).json()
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
    assert await state_of(given, request) == "prepared"

    done = await carried_out(http, base, key, request)
    assert done.status_code == 200, done.text
    assert done.json()["state"] == "carried_out" and done.json()["carried_out_by"] == "idn_dpo"
    async with given.persistence.transaction(TENANT):
        recorded = await given.ledger.entries(TENANT)
    kinds = [e.kind for e in recorded]
    assert "subject.request_prepared" in kinds and "subject.erased" in kinds
    assert "subject.identity_checked" in kinds
    assert "cust-1" not in str([e.document() for e in recorded])


async def test_an_erased_subject_is_kept_as_a_digest_only(client: Client) -> None:
    http, given, base = client
    wire(given)
    key = await administrator(given)
    request = await prepared(http, base, key, "erasure", "verify-throwaway-subject")
    done = await carried_out(http, base, key, request)
    assert done.status_code == 200, done.text
    shown = await http.get(f"{base}/subjects/requests/{request}", headers=bearer(key))
    assert shown.json()["subject"] == subject_digest("verify-throwaway-subject")
    assert "verify-throwaway-subject" not in shown.text and "verify-throwaway" not in done.text


async def test_a_person_without_the_right_reads_and_does_nothing_of_a_request(
    client: Client,
) -> None:
    """Stage 0, row 0.1 (paper 12, P1 and P2): a person holding no right was handed the
    dossier of any subject and every request. Now every route of a request refuses them, and
    nothing was prepared, read, carried out or withdrawn."""
    http, given, base = client
    wire(given)
    await a_run(given)
    key = await administrator(given)
    access = await prepared(http, base, key, "access", "cust-1")
    erasure = await prepared(http, base, key, "erasure", "cust-1")
    _, viewer = await given.identity.person(TENANT, "idn_viewer")
    asked = bearer(viewer)
    for answer in (
        await http.get(f"{base}/subjects/requests", headers=asked),
        await http.get(f"{base}/subjects/requests/{erasure}", headers=asked),
        await http.post(
            f"{base}/subjects/requests",
            json={"kind": "access", "subject": "cust-1"},
            headers=asked,
        ),
        await http.post(
            f"{base}/subjects/requests/{access}/confirm",
            json={"identity_checked": True},
            headers=asked,
        ),
        await http.post(f"{base}/subjects/requests/{erasure}/withdraw", headers=asked),
        await http.post(
            f"{base}/subjects/requests/{access}/export", json={"download": "dl_0001"}, headers=asked
        ),
    ):
        assert answer.status_code == 403, answer.text
        assert "tenant.administer" in answer.json()["detail"]
        assert "cust-1" not in answer.text and "export" not in answer.json()
    assert await state_of(given, access) == "prepared"
    assert await state_of(given, erasure) == "prepared"
    listed = (await http.get(f"{base}/subjects/requests", headers=bearer(key))).json()
    assert len(listed["requests"]) == 2, "the viewer prepared nothing"
    # The evidence of what is processed names no subject and stays open to every person.
    assert (await http.get(f"{base}/evidence", headers=asked)).status_code == 200


async def test_carrying_out_asks_the_key_again_and_a_wrong_key_does_nothing(
    client: Client,
) -> None:
    http, given, base = client
    wire(given)
    key = await administrator(given)
    other = await administrator(given, "idn_other_admin")
    request = await prepared(http, base, key, "erasure", "cust-1")
    path = f"{base}/subjects/requests/{request}/confirm"

    first = await http.post(path, json={"identity_checked": True}, headers=bearer(key))
    assert first.status_code == 428
    check = first.json()["check"]
    assert check["operation"] == "subject.carry-out"
    assert check["readback"].startswith(f"Carry out erasure request {request}")
    assert "cannot be undone" in check["readback"] and "cust-1" not in first.text
    assert await state_of(given, request) == "prepared", "asking the key does nothing"

    # A key that proves no identity, and the key of another administrator, are not the caller's.
    for wrong in ("tk_not-a-key", other):
        refused = await http.post(
            path,
            json={"identity_checked": True, "check": check["id"], "key": wrong},
            headers=bearer(key),
        )
        assert refused.status_code == 403 and refused.json()["detail"] == WRONG_KEY
        assert await state_of(given, request) == "prepared"
    closed = await http.post(
        path,
        json={"identity_checked": True, "check": check["id"], "key": "tk_still-wrong"},
        headers=bearer(key),
    )
    assert closed.status_code == 409 and closed.json()["reason"] == "closed"
    late = await http.post(
        path,
        json={"identity_checked": True, "check": check["id"], "key": key},
        headers=bearer(key),
    )
    assert late.status_code == 409, "a closed check is not opened by the right key"
    assert await state_of(given, request) == "prepared"
    async with given.persistence.transaction(TENANT):
        rechecked = await given.ledger.of_kinds(TENANT, ["key.rechecked"])
    assert [e.outcome for e in rechecked] == ["wrong_key", "wrong_key", "closed"]
    assert all(e.refs.actor == "idn_dpo" for e in rechecked)
    assert key not in str([e.document() for e in rechecked]), "the key is never recorded"

    done = await carried_out(http, base, key, request)
    assert done.status_code == 200 and done.json()["state"] == "carried_out"


async def test_a_key_check_settles_one_act_for_five_minutes(client: Client) -> None:
    http, given, base = client
    wire(given)
    key = await administrator(given)
    one = await prepared(http, base, key, "access", "cust-1")
    two = await prepared(http, base, key, "access", "cust-2")
    asked = await http.post(
        f"{base}/subjects/requests/{one}/confirm",
        json={"identity_checked": True},
        headers=bearer(key),
    )
    check = asked.json()["check"]["id"]
    # Bound to its act: the check of one request settles no other.
    elsewhere = await http.post(
        f"{base}/subjects/requests/{two}/confirm",
        json={"identity_checked": True, "check": check, "key": key},
        headers=bearer(key),
    )
    assert elsewhere.status_code == 409 and elsewhere.json()["reason"] == "unknown"
    assert await state_of(given, two) == "prepared"
    # Five minutes long.
    given.clock.current += timedelta(minutes=5)
    ended = await http.post(
        f"{base}/subjects/requests/{one}/confirm",
        json={"identity_checked": True, "check": check, "key": key},
        headers=bearer(key),
    )
    assert ended.status_code == 409 and ended.json()["reason"] == "ended"
    assert await state_of(given, one) == "prepared"
    # One entry, one act: a used check settles nothing again.
    done = await carried_out(http, base, key, two)
    assert done.status_code == 200
    asked_two = await http.post(
        f"{base}/subjects/requests/{one}/confirm",
        json={"identity_checked": True},
        headers=bearer(key),
    )
    fresh = asked_two.json()["check"]["id"]
    settled = await http.post(
        f"{base}/subjects/requests/{one}/confirm",
        json={"identity_checked": True, "check": fresh, "key": key},
        headers=bearer(key),
    )
    assert settled.status_code == 200
    again = await http.post(
        f"{base}/subjects/requests/{one}/confirm",
        json={"identity_checked": True, "check": fresh, "key": key},
        headers=bearer(key),
    )
    assert again.status_code == 409


async def test_an_access_export_is_fetched_once_and_never_in_the_answer(client: Client) -> None:
    http, given, base = client
    wire(given)
    key = await administrator(given)
    other = await administrator(given, "idn_other_admin")
    access = await prepared(http, base, key, "access", "cust-2")
    exported = await carried_out(http, base, key, access)
    assert exported.status_code == 200, exported.text
    answer = exported.json()
    assert "export" not in answer and "keeping" not in exported.text, "no export in the answer"
    download = answer["download"]["id"]
    path = f"{base}/subjects/requests/{access}/export"

    theirs = await http.post(path, json={"download": download}, headers=bearer(other))
    assert theirs.status_code == 404, "a download is the carrier's alone"
    fetched = await http.post(path, json={"download": download}, headers=bearer(key))
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["subject"] == "cust-2" and fetched.json()["request"] == access
    assert fetched.headers["cache-control"] == "no-store"
    assert "attachment" in fetched.headers["content-disposition"]
    twice = await http.post(path, json={"download": download}, headers=bearer(key))
    assert twice.status_code == 409, "fetched once"

    late = await prepared(http, base, key, "portability", "cust-3")
    offered = (await carried_out(http, base, key, late)).json()["download"]["id"]
    given.clock.current += timedelta(minutes=15)
    ended = await http.post(
        f"{base}/subjects/requests/{late}/export", json={"download": offered}, headers=bearer(key)
    )
    assert ended.status_code == 409, "a download ends fifteen minutes after it was made"


async def test_a_withdrawn_request_stays_withdrawn(client: Client) -> None:
    http, given, base = client
    wire(given)
    key = await administrator(given)
    ended = await prepared(http, base, key, "erasure", "cust-2")
    withdrawn = await http.post(f"{base}/subjects/requests/{ended}/withdraw", headers=bearer(key))
    assert withdrawn.status_code == 200 and withdrawn.json()["state"] == "withdrawn"
    again = await http.post(
        f"{base}/subjects/requests/{ended}/confirm",
        json={"identity_checked": True},
        headers=bearer(key),
    )
    assert again.status_code == 409, again.text


async def test_another_tenant_s_request_is_not_found_and_a_key_is_needed(client: Client) -> None:
    http, given, base = client
    wire(given)
    key = await administrator(given)
    stranger = await administrator(given, "idn_eve", tenant=OTHER)
    mine = await prepared(http, base, key, "access", "cust-1")
    theirs = await http.get(f"{base}/subjects/requests/{mine}", headers=bearer(stranger))
    assert theirs.status_code == 404
    confirm = await http.post(
        f"{base}/subjects/requests/{mine}/confirm",
        json={"identity_checked": True},
        headers=bearer(stranger),
    )
    assert confirm.status_code == 404
    assert (await http.get(f"{base}/subjects/requests")).status_code == 401
    assert (await http.get(f"{base}/evidence")).status_code == 401


async def test_the_evidence_is_read_for_the_caller_s_tenant(client: Client) -> None:
    http, given, base = client
    wire(given)
    _, key = await given.identity.person(TENANT, "idn_dpo")
    read = await http.get(f"{base}/evidence", headers=bearer(key))
    assert read.status_code == 200, read.text
    assert read.json() == {"tenant": TENANT, "legally_reviewed": False, "processing": []}


async def test_a_key_issued_after_the_session_began_settles_no_check_asked_in_it(
    browser: Client,
) -> None:
    """ADR-0342 §2 and ADR-0119: a browser session holds only while the key it was exchanged
    for is the identity's key. A key issued after the session began ends the session, so a
    check asked through it is settled neither with the new key nor with the old one."""
    http, given, base = browser
    wire(given)
    key = await administrator(given)
    signed = await http.post(f"{base}/session", headers=bearer(key))
    assert signed.status_code == 201, signed.text
    request = await prepared(http, base, key, "access", "cust-1")
    path = f"{base}/subjects/requests/{request}/confirm"
    asked = await http.post(path, json={"identity_checked": True}, headers=SAME_ORIGIN)
    assert asked.status_code == 428, asked.text
    check = asked.json()["check"]["id"]

    fresh = await given.identities.issue_key(TENANT, "idn_dpo")
    for entered in (fresh, key):
        refused = await http.post(
            path,
            json={"identity_checked": True, "check": check, "key": entered},
            headers=SAME_ORIGIN,
        )
        assert refused.status_code == 401, refused.text
    assert await state_of(given, request) == "prepared", "nothing was carried out"

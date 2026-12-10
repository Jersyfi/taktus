"""An administrative act asked in dialogue, carried out as a plan; an update of Taktus prepared
in dialogue and commissioned by a person; the instance's health and the backup's listing
(ADR-0295, ADR-0296; UC-10.2). A plan is the acts it carries: commissioning one that carries an
administrative act needs the act's right and the person's account key entered again for that
one commissioning (ADR-0342)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx

from taktus.adapters.driving.rest.operation import backup_view
from taktus.components.reporting.application.service import BackupWatched
from taktus.components.reporting.domain.model import BackupRun, BackupState

from .conftest import TENANT, Services
from .test_structure_and_administration import admin, bearer

type Client = tuple[httpx.AsyncClient, Services, str]

LATER = (datetime.now(UTC) + timedelta(days=2)).date().isoformat()
COMPLETE = {
    "due": LATER,
    "autonomy_level": 1,
    "autonomy_reason": "a person carries out every act of the administration",
}


async def entries(given: Services) -> list[tuple[str, str | None]]:
    async with given.persistence.transaction(TENANT):
        return [(e.kind, e.refs.actor) for e in await given.ledger.entries(TENANT)]


async def commissioned_with_key(
    http: httpx.AsyncClient, base: str, draft: str, key: str, *, entered: str | None = None
) -> httpx.Response:
    """The two calls of commissioning a plan that carries an administrative act: the check
    asked, then settled with the key entered again (`entered`, the caller's own unless given)."""
    path = f"{base}/plans/{draft}/commission"
    asked = await http.post(path, headers=bearer(key))
    assert asked.status_code == 428, asked.text
    check = asked.json()["check"]
    assert check["operation"] == "proposal.commission-plan"
    return await http.post(
        path, json={"check": check["id"], "key": entered or key}, headers=bearer(key)
    )


async def test_an_administrative_act_asked_in_dialogue_is_carried_out_as_a_plan_with_the_same_right(
    client: Client,
) -> None:
    http, given, base = client
    key = await admin(given)
    plain = await given.linked()
    await given.identities.add(TENANT, "idn_new", (TENANT,), roles=("clerk",))

    async def drafted(who: str) -> str:
        opened = await http.post(
            f"{base}/plans",
            json={
                "said": "make idn_new a lead",
                "act": "identity.roles",
                "arguments": {"identity": "idn_new"},
            },
            headers=bearer(who),
        )
        assert opened.status_code == 201, opened.text
        shown = opened.json()
        assert shown["question"]["field"] == "administration.roles", "the guided mode asks"
        assert [s["method"] for s in shown["draft"]["steps"]] == ["rule"]
        draft = shown["draft"]["id"]
        answered = await http.post(
            f"{base}/plans/{draft}/answers",
            json={"field": "administration.roles", "value": "lead"},
            headers=bearer(who),
        )
        assert answered.status_code == 200, answered.text
        done = await http.patch(
            f"{base}/plans/{draft}", json={"fields": COMPLETE}, headers=bearer(who)
        )
        assert done.status_code == 200 and done.json()["missing"] == [], done.text
        return str(draft)

    refused = await http.post(
        f"{base}/plans/{await drafted(plain)}/commission", headers=bearer(plain)
    )
    assert refused.status_code == 403, "a plan needs the right the act needs by hand"
    assert "tenant.administer" in refused.json()["detail"]
    assert (await given.identities.identity(TENANT, "idn_new")).roles == ("clerk",)  # type: ignore[union-attr]
    assert not [k for k, _ in await entries(given) if k == "plan.commissioned"], "nothing written"

    commissioned = await commissioned_with_key(http, base, await drafted(key), key)
    assert commissioned.status_code == 200, commissioned.text
    assert (await given.identities.identity(TENANT, "idn_new")).roles == ("lead",)  # type: ignore[union-attr]
    recorded = await entries(given)
    tail = [e for e in recorded if e[0] not in ("plan.revised", "key.rechecked")][-3:]
    assert tail == [
        ("plan.commissioned", "idn_admin"),
        ("administration.carried_out", "idn_admin"),
        ("identity.roles_set", "idn_admin"),
    ], "the plan, the act with its target, and the act's own entry, each naming who did it"


async def test_a_plan_carrying_an_act_asks_the_key_again_and_a_wrong_key_does_nothing(
    client: Client,
) -> None:
    """Stage 0, row 0.4 (R10-1): the session alone no longer commissions a role change."""
    http, given, base = client
    key = await admin(given)
    plain = await given.linked()
    await given.identities.add(TENANT, "idn_new", (TENANT,), roles=("clerk",))
    opened = await http.post(
        f"{base}/plans",
        json={
            "said": "make idn_new an owner",
            "act": "identity.roles",
            "arguments": {"identity": "idn_new", "roles": "owner"},
        },
        headers=bearer(key),
    )
    draft = opened.json()["draft"]["id"]
    await http.patch(f"{base}/plans/{draft}", json={"fields": COMPLETE}, headers=bearer(key))
    path = f"{base}/plans/{draft}/commission"

    asked = await http.post(path, headers=bearer(key))
    assert asked.status_code == 428
    check = asked.json()["check"]
    assert check["readback"].startswith(f"Commission plan draft {draft}")
    assert "identity.roles" in check["readback"] and "owner" in check["readback"]
    for wrong in ("tk_not-a-key", plain):
        refused = await http.post(
            path, json={"check": check["id"], "key": wrong}, headers=bearer(key)
        )
        assert refused.status_code == 403, refused.text
        assert refused.json()["detail"] == "This key is not yours. Nothing was done."
    assert (await given.identities.identity(TENANT, "idn_new")).roles == ("clerk",)  # type: ignore[union-attr]
    assert not [k for k, _ in await entries(given) if k == "plan.commissioned"], "nothing written"

    # A check is bound to the draft as it was: changed since, it settles nothing.
    await http.patch(
        f"{base}/plans/{draft}", json={"fields": {"autonomy_level": 2}}, headers=bearer(key)
    )
    stale = await http.post(path, json={"check": check["id"], "key": key}, headers=bearer(key))
    assert stale.status_code == 409 and stale.json()["reason"] == "unknown"
    assert (await given.identities.identity(TENANT, "idn_new")).roles == ("clerk",)  # type: ignore[union-attr]

    done = await commissioned_with_key(http, base, draft, key)
    assert done.status_code == 200, done.text
    assert (await given.identities.identity(TENANT, "idn_new")).roles == ("owner",)  # type: ignore[union-attr]


async def test_an_act_that_stays_by_hand_is_not_drafted_and_says_why(client: Client) -> None:
    http, given, base = client
    key = await admin(given)
    refused = await http.post(
        f"{base}/plans",
        json={"said": "a key for idn_new", "act": "identity.key"},
        headers=bearer(key),
    )
    assert refused.status_code == 400
    assert "a key never passes through a plan's record" in refused.json()["detail"]


async def test_an_update_prepared_in_dialogue_is_commissioned_by_a_person_and_applies_nothing(
    client: Client,
) -> None:
    http, given, base = client
    key = await admin(given)
    plain = await given.linked()
    assert (
        await http.post(
            f"{base}/administration/update", json={"to": "1.0.1"}, headers=bearer(plain)
        )
    ).status_code == 403
    assert (
        await http.post(f"{base}/administration/update", json={"to": "next"}, headers=bearer(key))
    ).status_code == 422
    prepared = await http.post(
        f"{base}/administration/update", json={"to": "1.0.1"}, headers=bearer(key)
    )
    assert prepared.status_code == 201, prepared.text
    draft = prepared.json()["draft"]
    assert [(s["id"], s["method"]) for s in draft["steps"]] == [
        ("backup", "human"),
        ("upgrade", "human"),
        ("check", "human"),
    ], "every step is a person's: no instance updates itself"
    assert "section 5" in draft["steps"][2]["reason"], "the way back needs no Taktus"
    before = await entries(given)
    unfinished = await http.post(f"{base}/plans/{draft['id']}/commission", headers=bearer(key))
    assert unfinished.status_code == 400, "not applied until a person completed and commissioned"
    assert await entries(given) == before
    await http.patch(f"{base}/plans/{draft['id']}", json={"fields": COMPLETE}, headers=bearer(key))
    commissioned = await commissioned_with_key(http, base, draft["id"], key)
    assert commissioned.status_code == 200, commissioned.text
    kinds = [k for k, _ in await entries(given)]
    assert kinds[-2:] == ["plan.commissioned", "instance.update_commissioned"]
    assert ("instance.update_commissioned", "idn_admin") in await entries(given)


async def test_the_instance_health_needs_the_right_and_says_why_it_is_not_ready(
    client: Client,
) -> None:
    http, given, base = client
    key = await admin(given)
    plain = await given.linked()
    assert (
        await http.get(f"{base}/administration/health", headers=bearer(plain))
    ).status_code == 403
    given.not_ready_reason = "the database did not answer"
    shown = (await http.get(f"{base}/administration/health", headers=bearer(key))).json()
    assert shown["ready"] is False and shown["reason"] == "the database did not answer"
    assert shown["roles"] == ["api", "runner"] and shown["backup"] == "not_recorded"
    assert shown["alerts_in_effect"] == 0 and shown["incidents_open"] == 0
    assert shown["release"]


def test_the_backup_lists_its_newest_runs_with_when_each_ran() -> None:
    at = datetime(2026, 11, 12, 2, 0, tzinfo=UTC)
    watched = BackupWatched(
        state=BackupState(
            watched_since=None,
            last_ok=BackupRun(name="taktus-20261112T020000Z", at=at),
            recent=(
                BackupRun(name="taktus-20261112T020000Z", at=at),
                BackupRun(
                    name="taktus-20261111T020000Z",
                    at=at - timedelta(days=1),
                    reason="store",
                    outcome="failed",
                ),
            ),
        ),
        next_due=None,
        alert=None,
    )
    assert backup_view(watched)["listed"] == [
        {"name": "taktus-20261112T020000Z", "at": at.isoformat(), "outcome": "ok", "reason": None},
        {
            "name": "taktus-20261111T020000Z",
            "at": (at - timedelta(days=1)).isoformat(),
            "outcome": "failed",
            "reason": "store",
        },
    ]

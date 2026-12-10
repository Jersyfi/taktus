"""The daemon holds every run of the conversation process its operator names to the person who
started it, whatever the process's version declares and whatever a migration knew (ADR-0339 §6).

An instance that registered S-09 version 1, which declares nothing, keeps it until a person
registers version 2; and the migration that added the column may have run where the operator's
setting was not set, as a cluster's migration job runs with the database's address alone. The
daemon is wired here from its settings, as `taktusd` wires it, with `TAKTUS_CONVERSATION_PROCESS`
naming a process whose bundle declares no `visibility`.
"""

from __future__ import annotations

import os
from pathlib import Path

import httpx
import psycopg
from sqlalchemy.engine import make_url

from taktus.adapters.driven.configuration import EnvironmentConfiguration
from taktus.adapters.driving.rest import build_app
from taktus.composition.daemon import wire

from .test_daemon_scaling import TENANT, rule_only_bundle, settings, submit


async def test_the_daemon_holds_the_named_conversation_process_s_runs_to_their_starter(
    postgres_url: str, tmp_path: Path
) -> None:
    talk = rule_only_bundle(1)
    talk["id"] = f"talk-{os.getpid()}"
    assert "visibility" not in talk, "the bundle declares nothing, as S-09 version 1"
    other = rule_only_bundle(2)
    configured = settings(postgres_url, tmp_path, TAKTUS_CONVERSATION_PROCESS=talk["id"])
    async with wire(configured, EnvironmentConfiguration({})) as wired:
        turn = await submit(wired, talk)
        plain = await submit(wired, other)
    assert turn.visibility == "starter" and turn.private_to == "idn_test"
    assert plain.visibility == "process" and plain.private_to is None


def _unmark(postgres_url: str, process: str) -> None:
    """What a migration that did not know the operator's setting leaves: the rows unmarked."""
    plain = (
        make_url(postgres_url).set(drivername="postgresql").render_as_string(hide_password=False)
    )
    with psycopg.connect(plain, autocommit=True) as connection:
        connection.execute(
            "UPDATE run SET visibility = NULL WHERE process_version LIKE %(p)s",
            {"p": f"{process}@%"},
        )


async def test_stored_unmarked_turns_are_their_starters_alone_once_the_daemon_starts(
    postgres_url: str, tmp_path: Path
) -> None:
    """Runs of the named conversation process stored before, whose rows are not marked: once an
    instance that names the process starts, another person reads none of them on any route and
    no count shows them; the person who took the turn still reads it."""
    talk = rule_only_bundle(3)
    talk["id"] = f"talk-old-{os.getpid()}"
    before = settings(postgres_url, tmp_path)
    async with wire(before, EnvironmentConfiguration({})) as wired:
        old = [await submit(wired, talk) for _ in range(2)]
        _, mine = await wired.identities.add(TENANT, "idn_test", (TENANT,))
        _, other = await wired.identities.add(TENANT, "idn_other", (TENANT,), roles=("owner",))
    _unmark(postgres_url, talk["id"])

    named = settings(postgres_url, tmp_path, TAKTUS_CONVERSATION_PROCESS=talk["id"])
    async with wire(named, EnvironmentConfiguration({})) as wired:
        async with wired.work.transaction(TENANT):
            stored = [await wired.runs.get(TENANT, run.id) for run in old]
        assert all(r is not None and r.visibility == "starter" for r in stored), stored
        app = build_app(wired, prefix="/", full=True)
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://taktus.test"
        ) as http:
            for run in old:
                for path in (
                    f"/runs/{run.id}",
                    f"/runs/{run.id}/ledger",
                    f"/runs/{run.id}/spend",
                    f"/levels/runs/{run.id}",
                ):
                    seen = await http.get(path, headers={"Authorization": f"Bearer {other}"})
                    assert seen.status_code == 404, (path, seen.text)
                own = await http.get(
                    f"/levels/runs/{run.id}", headers={"Authorization": f"Bearer {mine}"}
                )
                assert own.status_code == 200, own.text
            level = await http.get(
                f"/levels/processes/{talk['id']}", headers={"Authorization": f"Bearer {other}"}
            )
            assert level.status_code == 200, level.text
            assert not level.json().get("runs") and not level.json().get("counts"), level.json()

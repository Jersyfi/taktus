"""Migration 0115: an erasure carried out before keeps its subject only as a digest (ADR-0342 §3),
and a decision request the previous release left `answered` is open again (UC-7.4).

A database at the revision before it holds, in two tenants, an erasure carried out, an erasure
only prepared, an access request carried out, and an erasure carried out whose subject is a
digest already; and decision requests left `answered` — with words and with none — beside one
`open` and one `interpreted`. After the migration the two carried-out erasures that named a
subject name its digest — the same one the product writes from this release on — the two
`answered` requests are open with their words kept as a note, and nothing else changed.

The migration is run by a login role that is no superuser and owns no table, holding nothing
but the application role: row-level security is in force for every statement it makes, as on
an instance whose database the operator does not run as its superuser.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from sqlalchemy.engine import make_url

from taktus.adapters.driven.postgres.migrate import configuration
from taktus.components.governance.domain.model.subjects import subject_digest
from taktus.shared.v1 import DecisionRequest, DecisionStatus

from .test_migrations_expand import administration, blank, run

__all__ = ["blank"]

ROWS = (
    ("acme", "dsr_1", "erasure", "carried_out", "cust-4711"),
    ("acme", "dsr_2", "erasure", "prepared", "cust-4712"),
    ("acme", "dsr_3", "access", "carried_out", "cust-4713"),
    ("acme", "dsr_4", "erasure", "carried_out", subject_digest("cust-4714")),
    ("other", "dsr_5", "erasure", "carried_out", "Zoë Ünal"),
)

EXAMPLE = (
    Path(__file__).parents[3] / "contracts/shared/v1/examples/decision-request/valid/open.json"
)

REQUESTS = (
    # tenant, id, status, the answer as the previous release kept it
    ("acme", "DR-1", "answered", "  Ship only what passes, hold the rest. "),
    ("other", "DR-2", "answered", None),
    ("acme", "DR-3", "open", None),
    ("acme", "DR-4", "interpreted", "A"),
)


@pytest.fixture
def migrator(blank: str) -> Iterator[str]:
    """The URL of a login role of this test's own: no superuser, owner of nothing, a member of
    the application role. The test allows it to move `alembic_version` and nothing else."""
    name = f"migrator_{os.urandom(5).hex()}"
    word = os.urandom(12).hex()
    with administration(blank) as connection:
        connection.execute(f"CREATE ROLE {name} LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD '{word}'")
        connection.execute(f"GRANT taktus_app TO {name}")
        connection.execute(f"GRANT USAGE ON SCHEMA public TO {name}")
    try:
        yield (
            make_url(blank).set(username=name, password=word).render_as_string(hide_password=False)
        )
    finally:
        with administration(blank) as connection:
            connection.execute(f"DROP OWNED BY {name}")
            connection.execute(f"DROP ROLE {name}")


def _request(identifier: str, status: str, answer: str | None) -> dict[str, Any]:
    document: dict[str, Any] = json.loads(EXAMPLE.read_text())
    document.update(id=identifier, status=status)
    if answer is not None:
        document["answer_raw"] = answer
    if status == "interpreted":
        document["answer_interpreted"] = {"option": "A"}
    return document


def test_carried_out_erasures_keep_their_subject_as_a_digest_and_answered_requests_open_again(
    blank: str, migrator: str
) -> None:
    command.upgrade(configuration(blank), "0114")
    login = make_url(migrator).username
    run(blank, f"GRANT SELECT, UPDATE ON alembic_version TO {login}")
    for tenant in ("acme", "other"):
        run(
            blank,
            f"INSERT INTO tenant (id, name, created_at) VALUES ('{tenant}', '{tenant}', now())",  # noqa: S608 — constants of this test
        )
    for tenant, request, kind, state, subject in ROWS:
        document = json.dumps({"id": request, "kind": kind, "state": state, "subject": subject})
        run(
            blank,
            "INSERT INTO subject_request (tenant, id, kind, state, created_at, request) "  # noqa: S608 — constants of this test
            f"VALUES ('{tenant}', '{request}', '{kind}', '{state}', now(), '{document}'::jsonb)",
        )
    for tenant, identifier, status, answer in REQUESTS:
        document = json.dumps(_request(identifier, status, answer)).replace("'", "''")
        by = "NULL" if answer is None else "'person-1'"
        run(
            blank,
            "INSERT INTO decision_request (tenant, id, decider, status, run_id, raised_at, "  # noqa: S608 — constants of this test
            "request, answered_by, answered_at) VALUES "
            f"('{tenant}', '{identifier}', 'role:owner', '{status}', 'run_17342', now(), "
            f"'{document}'::jsonb, {by}, {'NULL' if answer is None else 'now()'})",
        )
    [(superuser,)] = run(
        migrator, "SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = current_user"
    )
    assert superuser is False, "the migration runs with row-level security in force"

    command.upgrade(configuration(migrator), "0115")

    found = dict(run(blank, "SELECT id, request FROM subject_request ORDER BY id"))
    assert found["dsr_1"]["subject"] == subject_digest("cust-4711")
    assert found["dsr_5"]["subject"] == subject_digest("Zoë Ünal"), "every tenant, any letters"
    assert found["dsr_2"]["subject"] == "cust-4712", "a prepared erasure names its subject"
    assert found["dsr_3"]["subject"] == "cust-4713", "an access request is no erasure"
    assert found["dsr_4"]["subject"] == subject_digest("cust-4714"), "a digest is not digested"
    assert {k for k in found["dsr_1"]} == {"id", "kind", "state", "subject"}

    rows = {
        identifier: (status, document, by, at)
        for identifier, status, document, by, at in run(
            blank,
            "SELECT id, status, request, answered_by, answered_at FROM decision_request",
        )
    }
    status, document, by, at = rows["DR-1"]
    reopened = DecisionRequest.model_validate(document)
    assert (status, reopened.status) == ("open", DecisionStatus.OPEN)
    assert reopened.answer_raw is None and reopened.answer_interpreted is None
    assert reopened.last_answer is not None
    assert reopened.last_answer.model_dump() == {
        "text": "Ship only what passes, hold the rest.",
        "read": "unread",
    }, "the words are kept as a note, never acted on"
    assert (by, at) == (None, None)
    status, document, _, _ = rows["DR-2"]
    empty = DecisionRequest.model_validate(document)
    assert (status, empty.status, empty.last_answer) == ("open", DecisionStatus.OPEN, None)
    assert rows["DR-3"][0] == "open" and "last_answer" not in rows["DR-3"][1]
    status, document, by, _ = rows["DR-4"]
    assert (status, document["status"], document["answer_raw"], by) == (
        "interpreted",
        "interpreted",
        "A",
        "person-1",
    ), "a request whose answer was read waits for its confirmation as before"

    command.downgrade(configuration(blank), "0114")
    again = dict(run(blank, "SELECT id, request FROM subject_request ORDER BY id"))
    assert again["dsr_1"]["subject"] == subject_digest("cust-4711"), "it cannot be reversed"

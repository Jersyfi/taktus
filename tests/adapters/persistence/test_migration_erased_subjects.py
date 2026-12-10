"""Migration 0115: an erasure carried out before keeps its subject only as a digest (ADR-0342 §3).

A database at the revision before it holds, in two tenants, an erasure carried out, an erasure
only prepared, an access request carried out, and an erasure carried out whose subject is a
digest already. After the migration the two carried-out erasures that named a subject name its
digest — the same one the product writes from this release on — and nothing else changed.
"""

from __future__ import annotations

import json

from alembic import command

from taktus.adapters.driven.postgres.migrate import configuration
from taktus.components.governance.domain.model.subjects import subject_digest

from .test_migrations_expand import blank, run

__all__ = ["blank"]

ROWS = (
    ("acme", "dsr_1", "erasure", "carried_out", "cust-4711"),
    ("acme", "dsr_2", "erasure", "prepared", "cust-4712"),
    ("acme", "dsr_3", "access", "carried_out", "cust-4713"),
    ("acme", "dsr_4", "erasure", "carried_out", subject_digest("cust-4714")),
    ("other", "dsr_5", "erasure", "carried_out", "Zoë Ünal"),
)


def test_carried_out_erasures_keep_their_subject_as_a_digest_and_nothing_else_changes(
    blank: str,
) -> None:
    command.upgrade(configuration(blank), "0113")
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

    command.upgrade(configuration(blank), "0115")

    found = dict(run(blank, "SELECT id, request FROM subject_request ORDER BY id"))
    assert found["dsr_1"]["subject"] == subject_digest("cust-4711")
    assert found["dsr_5"]["subject"] == subject_digest("Zoë Ünal"), "every tenant, any letters"
    assert found["dsr_2"]["subject"] == "cust-4712", "a prepared erasure names its subject"
    assert found["dsr_3"]["subject"] == "cust-4713", "an access request is no erasure"
    assert found["dsr_4"]["subject"] == subject_digest("cust-4714"), "a digest is not digested"
    assert {k for k in found["dsr_1"]} == {"id", "kind", "state", "subject"}

    command.downgrade(configuration(blank), "0113")
    again = dict(run(blank, "SELECT id, request FROM subject_request ORDER BY id"))
    assert again["dsr_1"]["subject"] == subject_digest("cust-4711"), "it cannot be reversed"

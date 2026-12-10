"""An erasure carried out keeps its subject only as a digest (ADR-0342 §3, UC-11.2).

Revision: 0115
Revises: 0113

What this changes: data, no column. In `subject_request.request`, the document of every request
of kind `erasure` in state `carried_out` whose subject is not a digest yet gets, in place of the
subject's identifier, its digest: `sha256:` and the SHA-256 of the identifier's UTF-8 bytes in
hexadecimal, the same digest `subject_digest` writes for every erasure carried out from this
release on. Nothing else of the document changes; every other request is left as it is.

**This cannot be reversed.** The identifier of a person who asked to be erased is not kept
anywhere after it, by design: nobody reads afterwards who asked. `downgrade` changes nothing and
says so. A backup taken before the upgrade still holds the identifiers; restoring one brings
them back, and this migration replaces them again (docs/guides/administration/upgrading.md).

The rows are tenants' rows under row-level security (ADR-0020): the change is made tenant by
tenant, with the tenant set for the transaction, as the application role would see them. The
previous release reads the digest as the subject's identifier, which it only shows: it changes
no answer it gives about what is held (ADR-0093).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0115"
down_revision = "0113"
branch_labels = None
depends_on = None

SETTING = "taktus.tenant"

DIGESTED = sa.text(
    """
    UPDATE subject_request
    SET request = jsonb_set(
        request,
        '{subject}',
        to_jsonb('sha256:' || encode(sha256(convert_to(request->>'subject', 'UTF8')), 'hex'))
    )
    WHERE tenant = :tenant
      AND kind = 'erasure'
      AND state = 'carried_out'
      AND request->>'subject' NOT LIKE 'sha256:%'
    """
)


def upgrade() -> None:
    bind = op.get_bind()
    tenants = [row[0] for row in bind.execute(sa.text("SELECT id FROM tenant ORDER BY id"))]
    for tenant in tenants:
        bind.execute(
            sa.text("SELECT set_config(:setting, :tenant, true)"),
            {"setting": SETTING, "tenant": tenant},
        )
        bind.execute(DIGESTED, {"tenant": tenant})
    bind.execute(sa.text("SELECT set_config(:setting, '', true)"), {"setting": SETTING})


def downgrade() -> None:
    # Irreversible by design: an erased subject's identifier is kept nowhere to restore it from.
    pass

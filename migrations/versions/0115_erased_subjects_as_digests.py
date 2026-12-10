"""An erasure carried out keeps its subject only as a digest (ADR-0342 §3, UC-11.2), and a
decision request left `answered` is open again (UC-7.4).

Revision: 0115
Revises: 0114

What this changes: data, no column.

- In `subject_request.request`, the document of every request of kind `erasure` in state
  `carried_out` whose subject is not a digest yet gets, in place of the subject's identifier,
  its digest: `sha256:` and the SHA-256 of the identifier's UTF-8 bytes in hexadecimal, the
  same digest `subject_digest` writes for every erasure carried out from this release on.
  Nothing else of the document changes; every other request is left as it is.
- Every decision request in state `answered` — free text from which the previous release
  could read no option, which left the request waiting with no control to answer it again —
  is `open` again, as this release leaves such an answer: its words are kept as
  `last_answer` with the reading `unread`, and the answer, its reader and its time are
  cleared (UC-7.4, ADR-0008). The answer took no effect before and takes none now; the
  ledger keeps the entry of the answer as it was.

**The first change cannot be reversed.** The identifier of a person who asked to be erased is
not kept in the request after it, by design; whoever already suspects an identifier can confirm
it by computing its digest (ADR-0342, "Where this promise ends"). `downgrade` changes
nothing and says so. A backup taken before the upgrade still holds the identifiers; restoring
one brings them back, and this migration replaces them again
(docs/guides/administration/upgrading.md). The second is not reversed either: the previous
release answers an `open` request the same way.

The rows are tenants' rows under forced row-level security (ADR-0020): the change is made as
the application role, tenant by tenant, inside the tenant's own setting — exactly the rows
the application would see — as migration 0114 fills its index. The previous release reads
the digest as the subject's identifier, which it only shows; it does not serve beside this
schema anyway (migration 0114, ADR-0093 §1).
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0115"
down_revision = "0114"
branch_labels = None
depends_on = None

ROLE = "taktus_app"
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

REOPENED = sa.text(
    """
    UPDATE decision_request
    SET status = 'open',
        answered_by = NULL,
        answered_at = NULL,
        request = (request - 'answer_raw' - 'answer_interpreted')
            || jsonb_build_object('status', 'open')
            || CASE
                WHEN btrim(COALESCE(request->>'answer_raw', '')) = '' THEN '{}'::jsonb
                ELSE jsonb_build_object(
                    'last_answer',
                    jsonb_build_object('text', btrim(request->>'answer_raw'), 'read', 'unread')
                )
            END
    WHERE tenant = :tenant
      AND status = 'answered'
    """
)


def upgrade() -> None:
    bind = op.get_bind()
    bind.exec_driver_sql(f"SET ROLE {ROLE}")
    try:
        bind.exec_driver_sql("SELECT set_config('taktus.registry', 'on', false)")
        tenants = [row[0] for row in bind.exec_driver_sql("SELECT id FROM tenant ORDER BY id")]
        bind.exec_driver_sql("SELECT set_config('taktus.registry', '', false)")
        for tenant in tenants:
            bind.execute(sa.text(f"SELECT set_config('{SETTING}', :t, false)"), {"t": tenant})
            bind.execute(DIGESTED, {"tenant": tenant})
            bind.execute(REOPENED, {"tenant": tenant})
        bind.exec_driver_sql(f"SELECT set_config('{SETTING}', '', false)")
    finally:
        bind.exec_driver_sql("RESET ROLE")


def downgrade() -> None:
    # Irreversible by design: an erased subject's identifier is kept nowhere to restore it from,
    # and a request opened again is answered by the previous release as it is.
    pass

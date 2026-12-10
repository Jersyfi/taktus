"""The credential index, and a run that is its starter's alone (ADR-0340, ADR-0339).

Revision: 0114
Revises: 0113

What this adds:

- `credential_index`: one row per credential a person presents before a tenant is known — the
  digest of an account key, of an agent key or of a browser session's token — with its kind,
  its tenant, its identity, when it expires and when it was ended. A key, an agent key or a
  session is looked up by its digest in one indexed read instead of a scan of every tenant's
  identities (ADR-0340). The table belongs to the instance: its policy `tenant_isolation`
  admits a tenant's transaction to its own rows, which it writes beside the credential, and
  `credential_lookup` and `credential_sweep` admit every row for reading and removing to a
  transaction that sets `taktus.credentials` to `on`, as `worker_relay`'s policy does with
  `taktus.relay`. No tenant's transaction sets it.
- `process_version.visibility` and `run.visibility`, nullable: who reads a version's runs.
  Null is `process`, whoever may see the process, which is what every row stored before says.
  `starter`: the person who started the run, and nobody else (ADR-0339).
- The application role may delete a row of `browser_session`: a sign-out removes the session
  instead of keeping when the person used the web app (ADR-0340, ADR-0119 §6).

What it fills in, tenant by tenant, as the application role inside the tenant's own setting:
the index from `identity.key_digest`, `identity.agent_key_digest` and every browser session
that has not ended or expired; and `run.visibility` as `starter` for every run of the
conversation process the instance names in `TAKTUS_CONVERSATION_PROCESS` when the migration
runs, and for every run a person's conversation names as the run of one of its turns
(migration 0113). The instance starts a turn only of the process it names, so every turn taken
before this release is its person's alone too, also one its conversation no longer lists.
Every run records who started it, so each has its person.

**It contracts.** The rows are added, nothing is dropped, but the previous release neither
writes the index nor reads `visibility`. Beside this schema it would issue keys and sessions
nobody can find, and show another person's conversation turn. So the migration moves
`taktus_oldest_code()` to its own revision: the previous release leaves readiness when it runs,
and no replica of it serves beside a new one (ADR-0093 §1). The window is the time from this
migration to the first new replica ready.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from taktus.adapters.driven.configuration import EnvironmentConfiguration

revision = "0114"
down_revision = "0113"
branch_labels = None
depends_on = None

ROLE = "taktus_app"
SETTING = "taktus.tenant"
CURRENT_TENANT = f"NULLIF(current_setting('{SETTING}', true), '')"
LOOKUP = "current_setting('taktus.credentials', true) = 'on'"
TABLE = "credential_index"
OLDEST_CODE = "0114"
"""The head revision of the oldest build this schema serves: this one (ADR-0093 §1)."""
PREVIOUS_OLDEST_CODE = "0091"
"""What migration 0091 named, and what a downgrade names again."""


def conversation_processes() -> list[str]:
    """The process the instance names as its conversation process, where it names one."""
    named = (EnvironmentConfiguration().get("conversation.process") or "").strip()
    return [named] if named else []


def upgrade() -> None:
    op.add_column("process_version", sa.Column("visibility", sa.Text, nullable=True))
    op.add_column("run", sa.Column("visibility", sa.Text, nullable=True))
    op.create_table(
        TABLE,
        sa.Column("tenant", sa.Text, sa.ForeignKey("tenant.id"), nullable=False),
        sa.Column("digest", sa.Text, nullable=False),
        sa.Column("kind", sa.Text, nullable=False),
        sa.Column("identity", sa.Text, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("tenant", "digest"),
    )
    op.create_index("credential_index_digest", TABLE, ["digest"])
    # The role, the grants, the settings and the table name are constants of this file.
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {TABLE} TO {ROLE}")
    op.execute(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY tenant_isolation ON {TABLE} "
        f"USING (tenant = {CURRENT_TENANT}) WITH CHECK (tenant = {CURRENT_TENANT})"
    )
    op.execute(f"CREATE POLICY credential_lookup ON {TABLE} FOR SELECT TO {ROLE} USING ({LOOKUP})")
    op.execute(f"CREATE POLICY credential_sweep ON {TABLE} FOR DELETE TO {ROLE} USING ({LOOKUP})")
    # A sign-out removes its session (ADR-0340); every other grant on it stays as 0063 set it.
    op.execute(f"GRANT DELETE ON browser_session TO {ROLE}")
    _fill()
    op.execute(
        "CREATE OR REPLACE FUNCTION taktus_oldest_code() RETURNS text "
        f"LANGUAGE sql IMMUTABLE AS $$ SELECT '{OLDEST_CODE}'::text $$"
    )


def _fill() -> None:
    """Every tenant's keys, sessions and conversation turns, as the application role inside
    the tenant's setting: row-level security is forced on every table, also for the user
    running this migration."""
    bind = op.get_bind()
    processes = conversation_processes()
    bind.exec_driver_sql(f"SET ROLE {ROLE}")
    try:
        bind.exec_driver_sql("SELECT set_config('taktus.registry', 'on', false)")
        tenants = [row[0] for row in bind.exec_driver_sql("SELECT id FROM tenant ORDER BY id")]
        bind.exec_driver_sql("SELECT set_config('taktus.registry', '', false)")
        for tenant in tenants:
            bind.execute(sa.text(f"SELECT set_config('{SETTING}', :t, false)"), {"t": tenant})
            bind.execute(
                sa.text(
                    "INSERT INTO credential_index (tenant, digest, kind, identity) "
                    "SELECT tenant, key_digest, 'key', id FROM identity "
                    "WHERE tenant = :t AND key_digest IS NOT NULL "
                    "UNION ALL "
                    "SELECT tenant, agent_key_digest, 'agent_key', id FROM identity "
                    "WHERE tenant = :t AND agent_key_digest IS NOT NULL "
                    "UNION ALL "
                    "SELECT tenant, id, 'session', identity FROM browser_session "
                    "WHERE tenant = :t AND ended_at IS NULL AND expires_at > now() "
                    "ON CONFLICT DO NOTHING"
                ),
                {"t": tenant},
            )
            bind.execute(
                sa.text(
                    "UPDATE run SET visibility = 'starter' "
                    "WHERE tenant = :t AND (split_part(process_version, '@', 1) = ANY(:processes) "
                    " OR id IN ("
                    " SELECT turn ->> 'run' FROM conversation, "
                    " jsonb_array_elements(COALESCE(document -> 'turns', '[]'::jsonb)) AS turn "
                    " WHERE conversation.tenant = :t AND turn ->> 'run' IS NOT NULL "
                    " UNION SELECT document ->> 'thinking' FROM conversation "
                    " WHERE conversation.tenant = :t AND document ->> 'thinking' IS NOT NULL))"
                ),
                {"t": tenant, "processes": processes},
            )
        bind.exec_driver_sql(f"SELECT set_config('{SETTING}', '', false)")
    finally:
        bind.exec_driver_sql("RESET ROLE")


def downgrade() -> None:
    # Potentially destructive: never without asking (CLAUDE.md §9). Without the index, a build
    # that knows nothing of it scans every tenant for a key again.
    op.execute(
        "CREATE OR REPLACE FUNCTION taktus_oldest_code() RETURNS text "
        f"LANGUAGE sql IMMUTABLE AS $$ SELECT '{PREVIOUS_OLDEST_CODE}'::text $$"
    )
    op.execute(f"REVOKE DELETE ON browser_session FROM {ROLE}")
    op.execute(f"DROP POLICY credential_sweep ON {TABLE}")
    op.execute(f"DROP POLICY credential_lookup ON {TABLE}")
    op.execute(f"DROP POLICY tenant_isolation ON {TABLE}")
    op.execute(f"REVOKE ALL ON {TABLE} FROM {ROLE}")
    op.drop_table(TABLE)
    op.drop_column("run", "visibility")
    op.drop_column("process_version", "visibility")

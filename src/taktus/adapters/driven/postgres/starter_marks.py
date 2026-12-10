"""The starter marks over PostgreSQL: one `UPDATE` of the column `run.visibility` (ADR-0339 §6).

Only that column changes, inside the tenant's open transaction and under its row-level
security; the run's document columns are not written, so a runner that holds the run meanwhile
loses nothing it wrote.
"""

from __future__ import annotations

from sqlalchemy import or_, update

from taktus.adapters.driven.postgres import _schema as s
from taktus.adapters.driven.postgres.persistence import PostgresPersistence
from taktus.ports.persistence import Tenant

STARTER = "starter"


class PostgresStarterMarks:
    def __init__(self, persistence: PostgresPersistence) -> None:
        self._persistence = persistence

    async def mark(self, tenant: Tenant, process: str) -> int:
        table = s.run
        connection = self._persistence.connection(tenant)
        done = await connection.execute(
            update(table)
            .where(
                table.c.tenant == tenant,
                table.c.process_version.startswith(f"{process}@", autoescape=True),
                or_(table.c.visibility.is_(None), table.c.visibility != STARTER),
            )
            .values(visibility=STARTER)
        )
        return int(done.rowcount or 0)

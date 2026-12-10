"""Persistence over PostgreSQL — the one mandatory dependency (ADR-0002).

SQLAlchemy Core only; no ORM object exists here and none crosses into the domain
(`docs/architecture/project-structure.md` §4). Every transaction assumes the application role
and names its tenant, so that the row-level security of the schema (`migrations/`) applies to
every statement. The ledger and the provenance are append-only in the database itself. The
schema lives in `_schema.py` and is created by the migrations; the two are held together by a
test.
"""

from taktus.adapters.driven.postgres.archive import PostgresTenantArchive
from taktus.adapters.driven.postgres.backup_log import PostgresBackupLog
from taktus.adapters.driven.postgres.claims import PostgresClaims
from taktus.adapters.driven.postgres.credentials import PostgresCredentialIndex
from taktus.adapters.driven.postgres.leadership import PostgresLeadership
from taktus.adapters.driven.postgres.ledger_store import PostgresLedgerStore
from taktus.adapters.driven.postgres.migrate import SchemaOutOfDate, check_schema, upgrade
from taktus.adapters.driven.postgres.org_units import PostgresOrgUnitSpends
from taktus.adapters.driven.postgres.outbox import PostgresOutbox
from taktus.adapters.driven.postgres.persistence import PostgresPersistence
from taktus.adapters.driven.postgres.projection_store import PostgresProjectionStore
from taktus.adapters.driven.postgres.provenance_store import PostgresProvenanceStore
from taktus.adapters.driven.postgres.queue import PostgresQueue
from taktus.adapters.driven.postgres.relay import PostgresRelay
from taktus.adapters.driven.postgres.repository import PostgresRepository
from taktus.adapters.driven.postgres.signal import PostgresLedgerSignal
from taktus.adapters.driven.postgres.starter_marks import PostgresStarterMarks
from taktus.adapters.driven.postgres.tenant_store import PostgresTenantStore
from taktus.adapters.driven.postgres.trace_store import PostgresTraceStore

__all__ = [
    "PostgresBackupLog",
    "PostgresClaims",
    "PostgresCredentialIndex",
    "PostgresLeadership",
    "PostgresLedgerSignal",
    "PostgresLedgerStore",
    "PostgresOrgUnitSpends",
    "PostgresOutbox",
    "PostgresPersistence",
    "PostgresProjectionStore",
    "PostgresProvenanceStore",
    "PostgresQueue",
    "PostgresRelay",
    "PostgresRepository",
    "PostgresStarterMarks",
    "PostgresTenantArchive",
    "PostgresTenantStore",
    "PostgresTraceStore",
    "SchemaOutOfDate",
    "check_schema",
    "upgrade",
]

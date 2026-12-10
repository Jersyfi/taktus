"""In-memory persistence — DEVELOPMENT AND TEST ONLY. Not a supported deployment.

Everything lives in the process; nothing survives it unless a snapshot directory is given, in
which case every committed transaction writes the stores it touched to JSON files there and
reads them back on start. That is what lets `taktusctl run --resume` find a run from an earlier
invocation on a developer's machine without a database. It is not durable, not shared between
instances, and not what ADR-0013 A asks for; the database adapter is.

It answers the same repository test suite as the database adapter (`tests/adapters/persistence`):
a tenant on every call, a unit of work around every call, and a transaction that leaves nothing
behind when it fails.
"""

from taktus.adapters.driven.memory.backup_log import MemoryBackupLog
from taktus.adapters.driven.memory.claims import MemoryClaims
from taktus.adapters.driven.memory.credentials import MemoryCredentialIndex
from taktus.adapters.driven.memory.leadership import MemoryLeadership
from taktus.adapters.driven.memory.ledger_store import MemoryLedgerStore
from taktus.adapters.driven.memory.object_store import MemoryObjectStore
from taktus.adapters.driven.memory.org_units import MemoryOrgUnitSpends
from taktus.adapters.driven.memory.outbox import MemoryOutbox
from taktus.adapters.driven.memory.persistence import MemoryPersistence
from taktus.adapters.driven.memory.projection_store import MemoryProjectionStore
from taktus.adapters.driven.memory.provenance_store import MemoryProvenanceStore
from taktus.adapters.driven.memory.queue import MemoryQueue
from taktus.adapters.driven.memory.relay import MemoryRelay
from taktus.adapters.driven.memory.repository import MemoryRepository
from taktus.adapters.driven.memory.starter_marks import MemoryStarterMarks
from taktus.adapters.driven.memory.tenant_store import MemoryTenantStore
from taktus.adapters.driven.memory.trace_store import MemoryTraceStore

__all__ = [
    "MemoryBackupLog",
    "MemoryClaims",
    "MemoryCredentialIndex",
    "MemoryLeadership",
    "MemoryLedgerStore",
    "MemoryObjectStore",
    "MemoryOrgUnitSpends",
    "MemoryOutbox",
    "MemoryPersistence",
    "MemoryProjectionStore",
    "MemoryProvenanceStore",
    "MemoryQueue",
    "MemoryRelay",
    "MemoryRepository",
    "MemoryStarterMarks",
    "MemoryTenantStore",
    "MemoryTraceStore",
]

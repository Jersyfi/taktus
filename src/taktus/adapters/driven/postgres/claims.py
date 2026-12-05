"""The claims port over PostgreSQL: a transaction-level advisory lock in a namespace of its own,
keyed by the hash of the tenant and the name (ADR-0298). It ends with the transaction; the
connection's `lock_timeout` bounds the wait, and a wait it ends is `ClaimTimedOut`."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError

from taktus.adapters.driven.postgres import _locks
from taktus.adapters.driven.postgres.persistence import PostgresPersistence
from taktus.ports.persistence import ClaimTimedOut, Tenant

LOCK_NOT_AVAILABLE = "55P03"
"""The SQLSTATE of a statement that waited for a lock past `lock_timeout`."""


def _timed_out(error: DBAPIError) -> bool:
    cause = error.orig
    code = getattr(cause, "sqlstate", None) or getattr(cause, "pgcode", None)
    return code == LOCK_NOT_AVAILABLE or "lock timeout" in str(error)


class PostgresClaims:
    def __init__(self, persistence: PostgresPersistence) -> None:
        self._persistence = persistence

    async def hold(self, tenant: Tenant, name: str) -> None:
        connection = self._persistence.connection(tenant)
        key = func.hashtext(f"{tenant}/{name}")
        try:
            await connection.execute(select(func.pg_advisory_xact_lock(_locks.CLAIMS, key)))
        except DBAPIError as error:
            if _timed_out(error):
                raise ClaimTimedOut(
                    f"the claim {name!r} was held by another transaction past the bound on a "
                    "wait for a lock; nothing was written, and asking again may succeed"
                ) from error
            raise

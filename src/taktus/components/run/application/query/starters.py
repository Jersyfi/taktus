"""Which runs are each their starter's alone, and whose (ADR-0339).

A run of a version whose runs are each their starter's alone says so itself (`Run.visibility`).
A read that names runs without holding them — from the ledger, from provenance records, from a
projection — asks here which of them are, and gets each such run's starter, so that the one
visibility predicate can let that person read it and nobody else. It is counted where the runs
are stored: no run's document is read.
"""

from __future__ import annotations

from collections.abc import Iterable

from taktus.components.run.domain.model import Run
from taktus.ports.persistence import Queried, Tenant


async def starters(runs: Queried[Run], tenant: Tenant, ids: Iterable[str]) -> dict[str, str]:
    """Of the runs named, those that are each their starter's alone, with that starter. Inside
    the caller's transaction for `tenant`."""
    wanted = sorted(set(ids))
    if not wanted:
        return {}
    counted = await runs.count(
        tenant, ("id", "identity"), where={"id": wanted, "visibility": ("starter",)}
    )
    return {str(run_id): str(identity) for run_id, identity in counted}

"""The starter marks in memory (ADR-0339 §6): what one `UPDATE` of `run.visibility` is to the
database adapter. The kind of the stored runs is handed in, so that the adapter imports no
component; a run is marked by a copy that differs only in `visibility`."""

from __future__ import annotations

from typing import Any

from taktus.adapters.driven.memory.persistence import MemoryPersistence
from taktus.adapters.driven.memory.repository import MemoryRepository
from taktus.ports.persistence import Tenant

STARTER = "starter"


class MemoryStarterMarks:
    def __init__(self, persistence: MemoryPersistence, kind: type[Any]) -> None:
        self._runs: MemoryRepository[Any] = MemoryRepository(persistence, kind)

    async def mark(self, tenant: Tenant, process: str) -> int:
        marked = 0
        for run in await self._runs.list(tenant):
            if run.process_version.startswith(f"{process}@") and run.visibility != STARTER:
                await self._runs.put(tenant, run.model_copy(update={"visibility": STARTER}))
                marked += 1
        return marked

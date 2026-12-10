"""Who reads the runs of the version a run executes, seen from the run (ADR-0339).

A version declares whether its runs are read by whoever may see its process or by each run's
starter alone. A run copies it when it is created, so that every read of the run asks the run
itself. The process component keeps the version; the composition root answers this port from
it, because components never import each other.
"""

from __future__ import annotations

from typing import Literal, Protocol

from taktus.ports.persistence import Tenant


class StarterMarks(Protocol):
    """Marks stored runs as each their starter's alone (ADR-0339 §6). Only who reads a run
    changes; nothing else of it is written, so a runner that holds the run meanwhile loses
    nothing."""

    async def mark(self, tenant: Tenant, process: str) -> int:
        """Inside the caller's transaction for `tenant`: every stored run of any version of
        `process` that is not yet its starter's alone becomes so; how many changed."""
        ...


class Visibilities(Protocol):
    async def of(self, tenant: Tenant, process_version: str) -> Literal["process", "starter"]:
        """Who reads the version's runs; `process` where the version is not registered, as
        for a plan run without one."""
        ...

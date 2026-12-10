"""The starter marks (ADR-0339 §6), against memory and PostgreSQL: every stored run of every
version of the named process becomes its starter's alone, a run of another process — also one
whose name begins the same — stays as it was, and marking again changes nothing."""

from __future__ import annotations

from typing import Any

from taktus.adapters.driven.memory import MemoryPersistence, MemoryStarterMarks
from taktus.adapters.driven.postgres import PostgresPersistence, PostgresStarterMarks
from taktus.components.run.domain.model import Run

from . import samples
from .conftest import Backend


def _marks(backend: Backend) -> Any:
    if isinstance(backend.work, PostgresPersistence):
        return PostgresStarterMarks(backend.work)
    assert isinstance(backend.work, MemoryPersistence)
    return MemoryStarterMarks(backend.work, Run)


async def test_every_run_of_the_named_process_is_marked_and_no_other(backend: Backend) -> None:
    tenant = await backend.tenant()
    runs = backend.repository(Run)
    stored = {
        "run_a": "talk@1",
        "run_b": "talk@2",
        "run_c": "talker@1",
        "run_d": "other@1",
    }
    async with backend.work.transaction(tenant):
        for run_id, version in stored.items():
            await runs.put(
                tenant,
                samples.run(run_id, tenant).model_copy(update={"process_version": version}),
            )
    marks = _marks(backend)
    async with backend.work.transaction(tenant):
        assert await marks.mark(tenant, "talk") == 2
    async with backend.work.transaction(tenant):
        assert await marks.mark(tenant, "talk") == 0, "marking again changes nothing"
        found = {run_id: await runs.get(tenant, run_id) for run_id in stored}
    assert {k: (r.visibility if r else None) for k, r in found.items()} == {
        "run_a": "starter",
        "run_b": "starter",
        "run_c": "process",
        "run_d": "process",
    }
    before = samples.run("run_a", tenant)
    after = found["run_a"]
    assert after is not None
    assert (
        after.model_copy(
            update={"visibility": "process", "process_version": before.process_version}
        )
        == before
    ), "nothing else of the run changed"

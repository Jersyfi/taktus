"""The levels of a live representation, read for one reader (UC-6.10, ADR-0063).

A level is read from the records of the component that owns them and drawn by
`domain/service/levels.py`; nothing drawn is stored. Whether the reader may see it is the one
predicate of `domain/service/visibility.py`, the same the stream of changes asks (ADR-0055 §5).
A run the reader may not see is answered as absent, exactly as one that does not exist.
"""

from __future__ import annotations

from taktus.components.reporting.domain.model.live import CountedRuns, ProcessRef, Reader, RunRef
from taktus.components.reporting.domain.service import visibility
from taktus.components.reporting.domain.service.levels import (
    OriginLevel,
    OverviewLevel,
    ProcessLevel,
    RunLevel,
    origin_level,
    overview_level,
    process_level,
    run_level,
)
from taktus.components.reporting.domain.service.stages import StageView, stage_view
from taktus.components.reporting.ports.levels import LevelRecords, RunPage

FIRST_PAGE = RunPage()
"""The runs a process level reads unless asked otherwise: those not yet ended, and the first
page of the ended ones."""


class LevelQueries:
    def __init__(self, records: LevelRecords) -> None:
        self._records = records

    @property
    def records(self) -> LevelRecords:
        """The records the levels are drawn from: what the trace of a step is read beside."""
        return self._records

    async def run(self, reader: Reader, run_id: str) -> RunLevel | None:
        """The run level of one run; None when there is no such run or the reader may not
        see it — the two are answered alike."""
        facts = await self._records.run(reader.tenant, run_id)
        if facts is None:
            return None
        ref = RunRef(
            id=facts.id,
            tenant=facts.tenant,
            process_version=facts.process_version,
            starter=facts.read_by,
        )
        if not visibility.may_see(reader, ref):
            return None
        return run_level(facts)

    async def stages(self, reader: Reader, run_id: str) -> StageView | None:
        """The stages of one run (UC-6.15), computed from the run level's records on each
        request; None when there is no such run or the reader may not see it."""
        facts = await self._records.run(reader.tenant, run_id)
        if facts is None:
            return None
        ref = RunRef(
            id=facts.id,
            tenant=facts.tenant,
            process_version=facts.process_version,
            starter=facts.read_by,
        )
        if not visibility.may_see(reader, ref):
            return None
        return stage_view(facts)

    async def process(
        self,
        reader: Reader,
        process_id: str,
        version: str | None = None,
        page: RunPage | None = FIRST_PAGE,
    ) -> ProcessLevel | None:
        """The process level of one version — the active one by default; None when there is
        no such process or version, or the reader may not see it. Only the runs the reader may
        see are drawn, and counted where `may_count` admits the version. Without a `page` no
        run is read: what a reader of the level and the statement alone asks (ADR-0319)."""
        facts = await self._records.process(reader.tenant, process_id, version, page)
        if facts is None:
            return None
        if not visibility.may_see_process(reader, ProcessRef(id=facts.id, tenant=facts.tenant)):
            return None
        ref = facts.ref
        seen = tuple(
            run
            for run in facts.runs
            if visibility.may_see(
                reader,
                RunRef(id=run.id, tenant=run.tenant, process_version=ref, starter=run.read_by),
            )
        )
        counts = tuple(
            c
            for c in facts.counts
            if visibility.may_count(
                reader, CountedRuns(tenant=facts.tenant, process_version=ref, alone=c.alone)
            )
        )
        # `older` stays as it is: it is where the next page starts, handed out as an opaque
        # cursor, and a page of runs the reader may not see is answered as an empty one.
        return process_level(facts.model_copy(update={"runs": seen, "counts": counts}))

    async def overview(self, reader: Reader) -> OverviewLevel:
        """The overview of the reader's tenant. A process the reader may not see is absent, and
        so is every run of it; a run the reader may not see is neither drawn nor counted. The
        runs of a version are counted together, by `may_count` (ADR-0094)."""
        facts = await self._records.overview(reader.tenant)
        processes = tuple(
            p
            for p in facts.processes
            if visibility.may_see_process(reader, ProcessRef(id=p.id, tenant=facts.tenant))
        )
        runs = tuple(
            r
            for r in facts.runs
            if visibility.may_see_process(reader, ProcessRef(id=r.process, tenant=r.tenant))
            and visibility.may_see(
                reader,
                RunRef(
                    id=r.id,
                    tenant=r.tenant,
                    process_version=r.process_version,
                    starter=r.read_by,
                ),
            )
        )
        counts = tuple(
            c
            for c in facts.counts
            if visibility.may_see_process(reader, ProcessRef(id=c.process, tenant=c.tenant))
            and visibility.may_count(
                reader,
                CountedRuns(tenant=c.tenant, process_version=c.process_version, alone=c.alone),
            )
        )
        return overview_level(
            facts.model_copy(update={"processes": processes, "counts": counts, "runs": runs})
        )

    async def origin(self, reader: Reader, run_id: str, step_id: str) -> OriginLevel | None:
        """The origin of one step's result; None when there is no such result or the reader may
        not see its run. A step or input on the path whose run the reader may not see is absent,
        and the path ends there."""
        facts = await self._records.origin(reader.tenant, run_id, step_id)
        if facts is None:
            return None
        seen = tuple(
            record
            for record in facts.records
            if visibility.may_see(
                reader,
                RunRef(
                    id=record.run_id,
                    tenant=facts.tenant,
                    process_version=record.process_version,
                    starter=facts.read_by.get(record.run_id),
                ),
            )
        )
        if not seen or (seen[0].run_id, seen[0].step_id) != (run_id, step_id):
            return None
        return origin_level(facts.model_copy(update={"records": seen}))

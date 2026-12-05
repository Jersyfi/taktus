"""A private process is seen by no reader, whoever they are (ADR-0325 §7, UC-1.14).

The predicate every reading path asks hides a private process, its runs, every count of them
and every trace inside them from every reader — an ordinary role, the owner's, a role a trace is
shared with — and from a reader formed without the structure's `unseen` as from one formed
with it. Only the conversation, starting a turn as its person, asks whether it may, and the
organisation's structure still decides that. Every other process is seen as before.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from taktus.components.reporting.domain.model.live import CountedRuns, ProcessRef, Reader, RunRef
from taktus.components.reporting.domain.service import visibility

TENANT = "t"
PRIVATE = "s09-conversation-turn"


@pytest.fixture(autouse=True)
def private() -> Iterator[None]:
    visibility.keep_private((PRIVATE,))
    yield
    visibility.keep_private(())


READERS = (
    Reader(tenant=TENANT, identity="idn_bea", roles=("ops",)),
    Reader(tenant=TENANT, identity="idn_own", roles=("owner",)),
    Reader(tenant=TENANT, identity="idn_adm", roles=("admin", "owner"), unseen=("elsewhere",)),
    Reader(tenant=TENANT, identity="idn_ada", roles=("ops",)),
)


def test_no_reader_sees_counts_or_traces_a_private_process() -> None:
    run = RunRef(id="run_1", tenant=TENANT, process_version=f"{PRIVATE}@1")
    for reader in READERS:
        assert not visibility.may_see(reader, run), reader
        assert not visibility.may_count(
            reader, CountedRuns(tenant=TENANT, process_version=f"{PRIVATE}@1")
        )
        assert not visibility.may_see_process(reader, ProcessRef(id=PRIVATE, tenant=TENANT))
        assert not visibility.may_see_trace(reader, run, shared_with=("ops", "owner", "admin"))


def test_every_other_process_is_seen_as_before() -> None:
    run = RunRef(id="run_2", tenant=TENANT, process_version="daily@1")
    for reader in READERS:
        assert visibility.may_see(reader, run)
        assert visibility.may_count(reader, CountedRuns(tenant=TENANT, process_version="daily@1"))
        assert visibility.may_see_process(reader, ProcessRef(id="daily", tenant=TENANT))
    owner, shared = READERS[1], READERS[0]
    assert visibility.may_see_trace(owner, run, shared_with=())
    assert visibility.may_see_trace(shared, run, shared_with=("ops",))
    assert not visibility.may_see_trace(shared, run, shared_with=())


def test_without_the_rule_a_private_process_is_an_ordinary_one() -> None:
    visibility.keep_private(())
    run = RunRef(id="run_1", tenant=TENANT, process_version=f"{PRIVATE}@1")
    assert visibility.may_see(READERS[0], run)
    assert not visibility.may_converse(READERS[0], ProcessRef(id=PRIVATE, tenant=TENANT))


def test_only_a_private_process_the_structure_lets_a_person_see_starts_as_their_turn() -> None:
    person = Reader(tenant=TENANT, identity="idn_ada", roles=("ops",))
    assert visibility.may_converse(person, ProcessRef(id=PRIVATE, tenant=TENANT))
    assert not visibility.may_converse(person, ProcessRef(id="daily", tenant=TENANT))
    placed = person.model_copy(update={"unseen": (PRIVATE,)})
    assert not visibility.may_converse(placed, ProcessRef(id=PRIVATE, tenant=TENANT))
    other = Reader(tenant="u", identity="idn_ada")
    assert not visibility.may_converse(other, ProcessRef(id=PRIVATE, tenant=TENANT))


def test_the_only_composition_that_serves_a_read_names_the_private_processes_first() -> None:
    """The private process is module state the composition fills: it fails open only where a
    composition serves a read without filling it. Only `taktusd`'s `wire` builds the HTTP
    surface, and it names the private processes before it yields what serves (ADR-0325 §7)."""
    root = Path(__file__).resolve().parents[3] / "src" / "taktus"
    building = sorted(
        str(p.relative_to(root))
        for p in root.rglob("*.py")
        if "build_app(" in p.read_text(encoding="utf-8")
    )
    assert building == ["adapters/driving/rest/app.py", "composition/daemon.py"]
    daemon = (root / "composition" / "daemon.py").read_text(encoding="utf-8")
    wire = daemon[daemon.index("async def wire(") : daemon.index("async def serve(")]
    assert wire.index("visibility.keep_private(") < wire.index("yield")


def test_a_marked_run_is_seen_by_no_reader_whatever_process_is_private() -> None:
    visibility.keep_private(())
    marked = RunRef(id="run_3", tenant=TENANT, process_version="renamed@1", private=True)
    for reader in READERS:
        assert not visibility.may_see(reader, marked), reader
        assert not visibility.may_see_trace(reader, marked, shared_with=("ops", "owner"))
    assert visibility.may_see(READERS[0], marked.model_copy(update={"private": False}))

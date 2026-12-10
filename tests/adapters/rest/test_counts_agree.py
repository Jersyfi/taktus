"""Every count opens a list of that many (UC-13.7 §2, ADR-0318).

Three counts disagreed with the lists they head (paper 10 claim 17; 09a D4, 09b D3, 09c D5):
Today's "waits for you" left out the failures its own list carries; Health counted every
incident of the tenant while the incidents list shows only those whose process the reader may
see; and the owner's signals list hid signals the owner's daily report beside it names. Each
test below compares the number with the list it heads, under the same reader.
"""

from __future__ import annotations

import httpx
import pytest

from taktus.components.reporting.domain.model import ProcessRef, Reader
from taktus.components.reporting.domain.service import visibility

from .conftest import TENANT, Services
from .test_operation import OUTSIDER, OWNER, missing, overdue_closed, readers
from .test_structure_and_administration import admin, bearer
from .test_today import scene

type Client = tuple[httpx.AsyncClient, Services, str]


def hiding(monkeypatch: pytest.MonkeyPatch, *processes: str) -> None:
    """The one predicate, narrowed so that no reader sees the processes named."""
    original = visibility.may_see_process

    def narrowed(reader: Reader, process: ProcessRef) -> bool:
        return process.id not in processes and original(reader, process)

    monkeypatch.setattr(visibility, "may_see_process", narrowed)


async def test_todays_waits_for_you_is_the_length_of_the_list_it_heads(client: Client) -> None:
    http, given, base = client
    keys = await scene(given)
    for reader in (OWNER, OUTSIDER):
        today = (await http.get(f"{base}/levels/today", headers=keys[reader])).json()
        assert len(today["waits"]) < 5, "the scene lists fewer than the five Today shows"
        assert today["counts"]["waiting_for_you"] == len(today["waits"]), reader
    outsider = (await http.get(f"{base}/levels/today", headers=keys[OUTSIDER])).json()
    assert outsider["counts"]["waiting_for_you"] == 1, "the failure it lists is counted"


async def test_healths_open_incidents_are_those_the_incidents_list_shows_open(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    http, given, base = client
    key = await admin(given)
    given.operation.incidents_of[TENANT] = [
        missing(),
        missing(process="hidden"),
        overdue_closed(),
    ]
    hiding(monkeypatch, "hidden")
    health = (await http.get(f"{base}/administration/health", headers=bearer(key))).json()
    listed = (await http.get(f"{base}/incidents", headers=bearer(key))).json()["incidents"]
    today = (await http.get(f"{base}/levels/today", headers=bearer(key))).json()
    open_listed = sum(1 for i in listed if i["state"] == "open")
    assert open_listed == 1
    assert health["incidents_open"] == open_listed
    assert today["counts"]["open_incidents"] == open_listed


async def test_the_owners_signals_list_every_signal_the_daily_report_is_raised_from(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    http, given, base = client
    keys = await readers(given)
    hiding(monkeypatch, "orders")
    raised_from = [c.signal for c, _ in given.operation.signals_of[TENANT]]
    owners = (await http.get(f"{base}/signals", headers=keys[OWNER])).json()["signals"]
    assert [s["signal"] for s in owners] == raised_from, "the daily report's predicate"
    seen = (await http.get(f"{base}/operation", headers=keys[OWNER])).json()["signals"]
    assert seen["total"] == len(owners) and seen["red"] == 1
    today = (await http.get(f"{base}/levels/today", headers=keys[OWNER])).json()
    assert today["marks"]["operation"]["signals"] == seen
    others = (await http.get(f"{base}/signals", headers=keys[OUTSIDER])).json()["signals"]
    assert "orders.late" not in [s["signal"] for s in others], "others keep the one predicate"
    counted = (await http.get(f"{base}/operation", headers=keys[OUTSIDER])).json()["signals"]
    assert counted["total"] == len(others)

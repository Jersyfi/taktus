"""The account key asked again, in a real browser against the smoke instance (lane `web-smoke`;
stage 0, rows 0.1 and 0.4; ADR-0342 §2, UC-11.2, UC-7.3).

- **Data protection.** The administrator prepares an access request on the page, carries it out,
  and is asked for the key in the sheet: a wrong key is refused and nothing is done; the right
  key carries it out; the export is fetched once, saved as a file, and a second fetch of the
  same download is refused.
- **An administrative plan.** A plan that changes a person's roles is commissioned on the plans
  page only through the same sheet: a wrong key does nothing, the right key commissions it.
- **A viewer.** A person whose roles hold no right is refused on the Data protection page and
  by every request it would send.

The keys are the instance's test values; none reaches the output.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Page

from .conftest import ADMIN, CLERK, VIEWER, Instance, _http
from .test_smoke import SETTLE_MS, SETTLED, signed_in

NOT_YOURS = "This key is not yours. Nothing was done."
SHEET = "section.keysheet"


def _enter(page: Page, key: str) -> None:
    sheet = page.locator(SHEET)
    sheet.locator("input[type=password]").fill(key)
    sheet.get_by_role("button", name="Confirm").click(timeout=3000)


def _fetch(page: Page, url: str, body: dict[str, Any]) -> int:
    """The status of one POST the page's session sends, as the app would."""
    return int(
        page.evaluate(
            """async ([url, body]) => (await fetch(url, {
                method: 'POST', credentials: 'same-origin',
                headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
                body: JSON.stringify(body)
            })).status""",
            [url, body],
        )
    )


def test_a_data_protection_request_is_carried_out_only_with_the_right_key(
    browser: Browser, instance: Instance, tmp_path: Path
) -> None:
    subject = f"smoke-subject-{os.urandom(3).hex()}"
    context = signed_in(browser, instance, ADMIN, "desktop")
    page = context.new_page()
    try:
        page.goto(instance.app + "#/subjects")
        page.wait_for_function(SETTLED, timeout=SETTLE_MS)
        form = page.locator("form").filter(has=page.get_by_role("button", name="Prepare"))
        form.locator("select").select_option("access")
        form.locator("input[type=text]").fill(subject)
        with page.expect_response(
            lambda r: r.url.endswith("/subjects/requests") and r.request.method == "POST"
        ) as made:
            form.get_by_role("button", name="Prepare").click(timeout=3000)
        assert made.value.status == 201, made.value.text()
        request = made.value.json()["id"]

        page.get_by_label("I checked that the person asking is the subject").check()
        page.get_by_role("button", name="Carry it out").click(timeout=3000)
        sheet = page.locator(SHEET)
        sheet.wait_for(timeout=SETTLE_MS)
        reading = sheet.locator(".reading").inner_text()
        assert request in reading and "access" in reading, "the act is read back"
        assert subject not in reading, "by the request, never by its subject"

        with page.expect_response(lambda r: r.url.endswith("/confirm")) as wrong:
            _enter(page, instance.keys[VIEWER])
        assert wrong.value.status == 403
        assert sheet.locator(".message").inner_text() == NOT_YOURS
        assert sheet.locator("input[type=password]").input_value() == "", "the field is emptied"
        held = _http("GET", f"{instance.base}/subjects/requests/{request}", instance.keys[ADMIN])
        assert held["state"] == "prepared", "a wrong key carried nothing out"

        exports: list[str] = []
        page.on(
            "request",
            lambda r: exports.append(r.url) if r.url.endswith("/export") else None,
        )
        with page.expect_response(lambda r: r.url.endswith("/confirm")) as right:
            _enter(page, instance.keys[ADMIN])
        assert right.value.status == 200, right.value.text()
        download = right.value.json()["download"]["id"]
        saved = page.get_by_role("link", name="Save the export")
        saved.wait_for(timeout=SETTLE_MS)
        assert not page.locator(SHEET).count(), "the sheet closed"
        beside = saved.locator("xpath=..").inner_text()
        assert "Fetched once" in beside and "only this page holds it" in beside, beside
        with page.expect_download() as fetched:
            saved.click(timeout=3000)
        file = tmp_path / fetched.value.suggested_filename
        fetched.value.save_as(file)
        assert json.loads(file.read_text("utf-8")), "the export is a document"
        assert len(exports) == 1, "the export is fetched once"
        assert _fetch(page, exports[0], {"download": download}) >= 400, "and never again"
        done = _http("GET", f"{instance.base}/subjects/requests/{request}", instance.keys[ADMIN])
        assert done["state"] == "carried_out"
    finally:
        context.close()


def test_an_administrative_plan_is_commissioned_only_with_the_right_key(
    browser: Browser, instance: Instance
) -> None:
    admin = instance.keys[ADMIN]
    goal = f"smoke: make {CLERK} a lead ({os.urandom(3).hex()})"
    opened = _http(
        "POST",
        f"{instance.base}/plans",
        admin,
        {"said": goal, "act": "identity.roles", "arguments": {"identity": CLERK, "roles": "lead"}},
    )
    draft = opened["draft"]["id"]
    due = (datetime.now(UTC) + timedelta(days=2)).date().isoformat()
    complete = {
        "due": due,
        "autonomy_level": 1,
        "autonomy_reason": "a person carries out every act of the administration",
    }
    shown = _http("PATCH", f"{instance.base}/plans/{draft}", admin, {"fields": complete})
    assert shown["missing"] == [], shown

    context = signed_in(browser, instance, ADMIN, "desktop")
    page = context.new_page()
    try:
        page.goto(instance.app + "#/plans")
        page.wait_for_function(SETTLED, timeout=SETTLE_MS)
        page.get_by_role("button", name=goal).click(timeout=SETTLE_MS)
        commission = page.get_by_role("button", name="Commission version")
        with page.expect_response(lambda r: r.url.endswith("/commission")) as asked:
            commission.click(timeout=SETTLE_MS)
        assert asked.value.status == 428
        sheet = page.locator(SHEET)
        sheet.wait_for(timeout=SETTLE_MS)
        assert "identity.roles" in sheet.locator(".reading").inner_text()

        with page.expect_response(lambda r: r.url.endswith("/commission")) as wrong:
            _enter(page, instance.keys[VIEWER])
        assert wrong.value.status == 403
        assert sheet.locator(".message").inner_text() == NOT_YOURS
        assert not _http("GET", f"{instance.base}/plans/{draft}", admin).get("commissioned")

        with page.expect_response(lambda r: r.url.endswith("/commission")) as right:
            _enter(page, admin)
        assert right.value.status == 200, right.value.text()
        assert _http("GET", f"{instance.base}/plans/{draft}", admin).get("commissioned")
    finally:
        context.close()


def test_a_viewer_is_refused_on_data_protection(browser: Browser, instance: Instance) -> None:
    context = signed_in(browser, instance, VIEWER, "desktop")
    page = context.new_page()
    try:
        with page.expect_response(
            lambda r: r.url.endswith("/subjects/requests") and r.request.method == "GET"
        ) as listed:
            page.goto(instance.app + "#/subjects")
        assert listed.value.status == 403
        page.wait_for_function(SETTLED, timeout=SETTLE_MS)
        main = page.locator("main").inner_text()
        assert "tenant.administer" in main, main[:300]
        assert not page.get_by_role("button", name="Prepare").count()
        assert not page.get_by_role("button", name="Carry it out").count()
        prepared = _fetch(
            page,
            listed.value.url,
            {"kind": "access", "subject": "smoke-viewer"},
        )
        assert prepared == 403, "the viewer prepares nothing either"
    finally:
        context.close()

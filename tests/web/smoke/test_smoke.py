"""The smoke crawl of the web app (lane `web-smoke`; row 0.11 of stage 0, NTC-0303).

Every one of the app's 49 routes is opened, as the administrator and as a viewer, at 1440 and
at 390 pixels wide, with the content security policy reporting (ADR-0341). A route fails on an
answer of 5xx to any request it makes, an uncaught script error, a report of the policy, or a
page that shows nothing — an empty main area, or one still reading after fifteen seconds. Every
failure of the crawl is listed before the test fails, never only the first.

The account menu's five pointer acts are clicked with the pointer at the desktop width — open
it, choose a theme, choose how pages show, reduce motion, sign out (09a D1) — and on a phone the
Ask page's form is checked to be above the bottom bar (09c D2).

A route with an identifier opens the seeded process, its run and that run's first step; where
the instance holds no record of a kind (a change, a report, a stream, a trial) the route opens
an identifier that does not exist, and must say so rather than break. The routes are the files
`web/src/routes/**/+page.svelte`; a route added without a line here fails the first test.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, BrowserContext, Page, Response, sync_playwright
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from .conftest import ADMIN, ROOT, VIEWER, Instance

WIDTHS = {"desktop": (1440, 900), "phone": (390, 844), "short phone": (390, 480)}
"""The crawl's two widths, and a phone whose page is longer than its screen — as it is with a
conversation, or with the on-screen keyboard open — where a form held to the screen's bottom
edge meets the bottom bar."""
CRAWLED = ("desktop", "phone")
SETTLE_MS = 15_000
QUIET_MS = 600
REPORT = ROOT / "build" / "web-smoke" / "report.json"

ROUTES: dict[str, str] = {
    "/": "",
    "/administration": "administration",
    "/alerts": "alerts",
    "/ask": "ask",
    "/autonomy": "autonomy",
    "/backup": "backup",
    "/catalogue": "catalogue",
    "/chains": "chains",
    "/changes/[id]": "changes/{change}",
    "/coach": "coach",
    "/dependencies": "dependencies",
    "/dependencies/remove/[adapter]": "dependencies/remove/model",
    "/dependencies/wrong/[run]/[step]": "dependencies/wrong/{run}/{step}",
    "/discoveries": "discoveries",
    "/findings": "findings",
    "/gallery": "gallery",
    "/health": "health",
    "/incidents": "incidents",
    "/introduction": "introduction",
    "/me": "me",
    "/needs": "needs",
    "/origins/[run]/[step]": "origins/{run}/{step}",
    "/plans": "plans",
    "/processes": "processes",
    "/processes/[id]/[[version]]": "processes/{process}",
    "/proposed": "proposed",
    "/register": "register",
    "/reports/[id]": "reports/{report}",
    "/requests/[[id]]": "requests",
    "/role-reports": "role-reports",
    "/runs": "runs",
    "/runs/[id]": "runs/{run}",
    "/runs/[id]/steps/[step]": "runs/{run}/steps/{step}",
    "/signals": "signals",
    "/spend/processes/[id]": "spend/processes/{process}",
    "/spend/runs/[id]/[[against]]": "spend/runs/{run}",
    "/stages/[id]": "stages/{blueprint}",
    "/streams": "streams",
    "/streams/[id]": "streams/{stream}",
    "/structure": "structure",
    "/subjects": "subjects",
    "/subjects/evidence": "subjects/evidence",
    "/tenants": "tenants",
    "/trials": "trials",
    "/trials/[id]": "trials/{trial}",
    "/value": "value",
    "/variants/[id]": "variants/{process}",
    "/views": "views",
    "/waits": "waits",
}

# Before any script of the page: every report of the policy, and every uncaught error, kept on
# the page for the crawl to read.
WATCH = """
window.__smoke = { reports: [] };
document.addEventListener('securitypolicyviolation', (e) => {
  window.__smoke.reports.push({
    directive: e.effectiveDirective, blocked: e.blockedURI, source: e.sourceFile,
    line: e.lineNumber, sample: e.sample
  });
});
"""

SETTLED = """
() => {
  const main = document.querySelector('main');
  if (!main) return false;
  if (main.querySelector('[data-state="loading"]')) return false;
  return main.innerText.trim().length > 0;
}
"""


def test_every_route_of_the_web_app_is_crawled() -> None:
    pages = ROOT / "web" / "src" / "routes"
    found = {
        "/" + str(p.parent.relative_to(pages)).replace("\\", "/")
        for p in pages.rglob("+page.svelte")
    }
    found = {"/" if f == "/." else f for f in found}
    assert found == set(ROUTES), "a route of the app is missing from the crawl, or one is gone"
    assert len(ROUTES) == 49


@pytest.fixture(scope="session")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        launched = playwright.chromium.launch()
        try:
            yield launched
        finally:
            launched.close()


def signed_in(browser: Browser, instance: Instance, who: str, width: str) -> BrowserContext:
    w, h = WIDTHS[width]
    context = browser.new_context(viewport={"width": w, "height": h})
    context.add_init_script(WATCH)
    page = context.new_page()
    page.goto(instance.app)
    status = page.evaluate(
        """async (key) => (await fetch(new URL('../session', location.href), {
            method: 'POST', credentials: 'same-origin',
            headers: { Authorization: 'Bearer ' + key, Accept: 'application/json' }
        })).status""",
        instance.keys[who],
    )
    assert status in (200, 201), f"{who} could not sign in: {status}"
    page.close()
    return context


def load(page: Page, url: str) -> tuple[list[str], int]:
    """Open one route in a fresh document; say what failed on it, and how many elements of the
    page carry a style attribute a component computed (ADR-0341 §4 measures them)."""
    failures: list[str] = []
    errors: list[str] = []
    broken: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)[:300]))

    def answered(r: Response) -> None:
        if r.status >= 500:
            broken.append(f"{r.status} {r.request.method} {r.url}")

    page.on("response", answered)
    page.goto("about:blank")
    document = page.goto(url, wait_until="load")
    if document is None or "content-security-policy-report-only" not in document.headers:
        failures.append("the page carries no content security policy to report against")
    try:
        page.wait_for_function(SETTLED, timeout=SETTLE_MS)
    except PlaywrightTimeout:  # a page that never settles is the failure itself
        text = page.evaluate("document.querySelector('main')?.innerText.trim() ?? ''")
        failures.append("blank: " + ("still reading" if text else "nothing shown"))
    page.wait_for_timeout(QUIET_MS)
    if page.locator("section.door").count():
        failures.append("the sign-in door instead of the page: the session was lost")
    reports = page.evaluate("window.__smoke ? window.__smoke.reports : []")
    failures += [f"policy report: {json.dumps(r)}" for r in reports]
    failures += [f"uncaught error: {e}" for e in errors]
    failures += [f"server error: {b}" for b in broken]
    styled = int(page.evaluate("document.querySelectorAll('main [style]').length"))
    return failures, styled


def record(key: str, value: object) -> None:
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    found = json.loads(REPORT.read_text("utf-8")) if REPORT.is_file() else {}
    found[key] = value
    REPORT.write_text(json.dumps(found, indent=2, sort_keys=True), "utf-8")


@pytest.mark.parametrize("width", CRAWLED)
@pytest.mark.parametrize("who", [ADMIN, VIEWER])
def test_every_route_loads_without_a_server_error_a_script_error_a_report_or_a_blank_page(
    browser: Browser, instance: Instance, who: str, width: str
) -> None:
    record("seconds_instance", instance.seconds)
    started = time.monotonic()
    context = signed_in(browser, instance, who, width)
    failed: dict[str, list[str]] = {}
    styled: dict[str, int] = {}
    try:
        for route, path in ROUTES.items():
            page = context.new_page()
            try:
                found, styled[route] = load(page, instance.app + "#/" + path.format(**instance.ids))
            finally:
                page.close()
            if found:
                failed[route] = found
    finally:
        context.close()
    seconds = round(time.monotonic() - started, 1)
    record(
        f"{who}@{width}",
        {
            "routes": len(ROUTES),
            "failed": failed,
            "seconds": seconds,
            "ids": instance.ids,
            "styled": {r: n for r, n in styled.items() if n},
        },
    )
    listed = "\n".join(f"{route}: {'; '.join(why)}" for route, why in failed.items())
    shown = f"{len(failed)} of {len(ROUTES)} routes failed as {who} at {width}:\n{listed}"
    assert not failed, shown


def test_the_account_menus_pointer_acts_work_with_a_mouse_on_the_desktop(
    browser: Browser, instance: Instance
) -> None:
    """09a D1: the scrim lay over the open menu, and every click only closed it."""
    context = signed_in(browser, instance, ADMIN, "desktop")
    page = context.new_page()
    try:
        page.goto(instance.app + "#/")
        page.wait_for_function(SETTLED, timeout=SETTLE_MS)
        menu = page.locator("#account-menu")
        opener = page.locator("button[aria-controls='account-menu']")

        opener.click(timeout=3000)  # 1. open the menu
        assert menu.is_visible()

        page.locator("#account-menu").get_by_role("button", name="Dark").click(timeout=3000)
        assert page.evaluate("document.documentElement.dataset.theme") == "dark", "2. theme"

        text = menu.get_by_role("button", name="Text")
        text.click(timeout=3000)
        assert text.get_attribute("aria-pressed") == "true", "3. show pages as"

        motion = menu.get_by_role("button", name="Reduce motion")
        if motion.is_enabled():
            motion.click(timeout=3000)
            assert motion.get_attribute("aria-pressed") == "true", "4. reduce motion"

        page.mouse.click(5, 450)  # a click beside the open menu closes it
        assert not menu.is_visible()

        opener.click(timeout=3000)
        with page.expect_request(
            lambda r: r.method == "DELETE" and r.url.endswith("/session")
        ) as ended:
            menu.get_by_role("button", name="Sign out").click(timeout=3000)  # 5. sign out
        assert ended.value.method == "DELETE"
        page.wait_for_selector("section.door", timeout=SETTLE_MS)
    finally:
        context.close()


def test_on_a_phone_the_ask_pages_form_lies_above_the_bottom_bar(
    browser: Browser, instance: Instance
) -> None:
    """09c D2: the bottom bar covered the text box and Send; a tap in the box opened Today."""
    context = signed_in(browser, instance, ADMIN, "short phone")
    page = context.new_page()
    try:
        page.goto(instance.app + "#/ask")
        page.wait_for_function(SETTLED, timeout=SETTLE_MS)
        for selector in ("#ask-text", "form.say button[type=submit]"):
            box = page.locator(selector).bounding_box()
            assert box is not None, selector
            x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
            hit = page.evaluate(
                "([x, y, s]) => { const e = document.elementFromPoint(x, y);"
                " return !!e && !!e.closest(s); }",
                [x, y, selector],
            )
            assert hit, f"{selector} is covered at its centre"
        bar = page.locator("nav.bottom").bounding_box()
        form = page.locator("form.say").bounding_box()
        assert bar is not None and form is not None
        assert form["y"] + form["height"] <= bar["y"] + 0.5, "the form ends above the bottom bar"
    finally:
        context.close()

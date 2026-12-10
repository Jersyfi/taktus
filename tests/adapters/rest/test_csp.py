"""The web app's content security policy, in report-only mode, and its report route (ADR-0341).

The page carries the policy: its own files, its one inline script by the hash of its text, the
style attributes the build writes whole by the hash of their value, no form posted elsewhere, no
plugin, no frame around it, and the reports to `{prefix}/csp-report`. A build whose recorded
hashes disagree with its files is refused at the start. A report is counted by kind, without a
session, and nothing of it is kept but the count.
"""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

import httpx
import pytest

from taktus.adapters.driving.rest import build_app, csp

from .conftest import services

BOOTSTRAP = "\n\t{ __sveltekit_x = { base: '.' }; import('./_app/start.js'); }\n"
ANNOUNCER = "position: absolute; width: 1px"
PAGE = (
    '<!doctype html><title>Taktus</title><body><div style="display: contents">'
    f'<script>{BOOTSTRAP}</script><script src="./_app/x.js"></script></div></body>'
)


def sha(text: str) -> str:
    return "sha256-" + base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()


def build(directory: Path, recorded: dict[str, list[str]] | None = None) -> None:
    (directory / "index.html").write_text(PAGE, "utf-8")
    (directory / "_app" / "immutable").mkdir(parents=True)
    (directory / "_app" / "immutable" / "root.js").write_text(
        f'const t = `<div id="announcer" style="{ANNOUNCER}"></div><b style="w: {{x}}"></b>`;',
        "utf-8",
    )
    if recorded is not None:
        (directory / "csp.json").write_text(json.dumps(recorded), "utf-8")


async def test_the_page_carries_the_policy_with_the_bootstraps_hash_in_report_only_mode(
    prefix: str, tmp_path: Path
) -> None:
    styles = sorted([sha("display: contents"), sha(ANNOUNCER)])
    build(tmp_path, {"script-src": [sha(BOOTSTRAP)], "style-src-attr": styles})
    app = build_app(services(), prefix=prefix, web=tmp_path)
    base = "" if prefix == "/" else prefix
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://taktus.test"
    ) as http:
        page = await http.get(f"{base}/app/")
    assert "content-security-policy" not in page.headers, "report-only: nothing is enforced"
    assert page.headers["referrer-policy"] == "no-referrer"
    directives = dict(
        d.partition(" ")[::2]
        for d in page.headers["content-security-policy-report-only"].split("; ")
    )
    assert directives["default-src"] == "'self'"
    assert directives["script-src"] == f"'self' '{sha(BOOTSTRAP)}'"
    assert directives["style-src"] == "'self'"
    assert directives["style-src-attr"] == " ".join(
        ["'unsafe-hashes'", *(f"'{h}'" for h in styles)]
    )
    assert directives["form-action"] == "'self'"
    assert directives["object-src"] == "'none'"
    assert directives["base-uri"] == "'none'"
    assert directives["frame-ancestors"] == "'none'"
    assert directives["report-uri"] == f"{base}/csp-report"


def test_a_build_whose_recorded_hashes_disagree_with_its_page_is_refused(tmp_path: Path) -> None:
    build(tmp_path, {"script-src": [sha("an older bootstrap")]})
    with pytest.raises(csp.BuildMismatch, match="build the web app again"):
        build_app(services(), prefix="/", web=tmp_path)


async def test_a_report_is_counted_by_kind_without_a_session(tmp_path: Path) -> None:
    build(tmp_path)
    app = build_app(services(), prefix="/", web=tmp_path)
    one = {
        "csp-report": {
            "document-uri": "http://taktus.test/app/",
            "effective-directive": "style-src-attr",
            "blocked-uri": "inline",
            "source-file": "http://taktus.test/app/_app/immutable/x.js",
        }
    }
    reported = [
        {
            "type": "csp-violation",
            "body": {
                "effectiveDirective": "img-src",
                "blockedURL": "https://elsewhere.example/a/b.png",
            },
        }
    ]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://taktus.test"
    ) as http:
        for _ in range(2):
            sent = await http.post(
                "/csp-report",
                content=json.dumps(one),
                headers={"Content-Type": "application/csp-report"},
            )
            assert sent.status_code == 204
        sent = await http.post(
            "/csp-report",
            content=json.dumps(reported),
            headers={"Content-Type": "application/reports+json"},
        )
        assert sent.status_code == 204
        refused = await http.post(
            "/csp-report", content="x", headers={"Content-Type": "text/plain"}
        )
        assert refused.status_code == 415
    counts = app.state.csp_reports.counts
    assert counts == {
        ("style-src-attr", "inline"): 2,
        ("img-src", "https://elsewhere.example"): 1,
    }, "the kind only: no path, no page, no reader"


def test_a_report_cannot_invent_kinds_write_control_characters_or_flood_the_count() -> None:
    """Anyone may send a report, so what one leaves is bounded: a directive the policy does not
    name counts as `other`; where a resource came from loses its control characters and is cut
    short; and beyond the reports read in a minute, one is counted as `dropped`, unread."""
    invented = {"csp-report": {"effective-directive": "evil\nline", "blocked-uri": "inline"}}
    assert csp.kinds_of(invented) == [("other", "inline")]
    forged = {
        "csp-report": {
            "effective-directive": "img-src",
            "blocked-uri": "https://a\r\nb.example\x00\u2028" + "x" * 500 + "/path",
        }
    }
    [(directive, origin)] = csp.kinds_of(forged)
    assert directive == "img-src"
    assert len(origin) <= csp.ORIGIN_LIMIT
    assert not any(ord(c) < 32 or c in "\x7f\u2028\u2029" for c in origin), origin

    now = [0.0]
    reports = csp.Reports(clock=lambda: now[0])
    read = [reports.admitted() for _ in range(csp.PER_MINUTE + 5)]
    assert read.count(True) == csp.PER_MINUTE
    assert reports.counts[("dropped", "none")] == 5
    now[0] = 61.0
    assert reports.admitted(), "a new minute reads again"

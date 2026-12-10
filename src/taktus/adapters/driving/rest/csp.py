"""The web app's content security policy, in report-only mode (ADR-0341).

The page the web app is served as carries `Content-Security-Policy-Report-Only`: the browser
enforces nothing, and reports what an enforced policy would have refused to
`{prefix}/csp-report`. The policy allows the app's own files, the one inline script the build
writes, the bootstrap, by the hash of its text, and the style attributes the build writes whole
by the hash of their value. The hashes are computed after `web/scripts/relative.js` rewrote
the page, by `web/scripts/csp.js`, into `csp.json` beside the page; when the instance starts it
computes them itself from the build's files and refuses a build whose file says otherwise, so
that a page and its policy never disagree unnoticed.

The report route keeps a count per kind of report — the directive, and where the refused
resource came from, without its path — and logs a kind the first time it is met. It keeps no
report's text, no address of a page and nothing of the reader: a report is sent without the
reader's session, and anyone can send one. So what it keeps is bounded: a directive is one of
the policy's directive names, and any other word counts as `other`; where a resource came from
loses every control character and is cut to `ORIGIN_LIMIT` characters; at most `KINDS_LIMIT`
kinds are kept apart; and beyond `PER_MINUTE` reports in a minute, a report is counted as
`dropped` and not read.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import time
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import Response

log = structlog.get_logger("taktusd")

REPORT_PATH = "/csp-report"
"""Where a browser sends a report, under the instance's prefix."""
RECORDED_HASHES = "csp.json"
"""The file the build writes beside the page: `{"script-src": [...], "style-src-attr": [...]}`."""
REPORT_LIMIT = 64 * 1024
"""The most of a report's body that is read; a longer one is counted as `oversized`."""
KINDS_LIMIT = 256
"""The most kinds of report kept apart; every further one counts as `other`."""
REPORT_TYPES = ("application/csp-report", "application/reports+json", "application/json")
ORIGIN_LIMIT = 128
"""The most characters of where a refused resource came from that are kept."""
PER_MINUTE = 600
"""The most reports this process reads in a minute; every further one counts as `dropped`."""
DIRECTIVES = frozenset(
    {
        "base-uri",
        "child-src",
        "connect-src",
        "default-src",
        "fenced-frame-src",
        "font-src",
        "form-action",
        "frame-ancestors",
        "frame-src",
        "img-src",
        "manifest-src",
        "media-src",
        "object-src",
        "prefetch-src",
        "require-trusted-types-for",
        "sandbox",
        "script-src",
        "script-src-attr",
        "script-src-elem",
        "style-src",
        "style-src-attr",
        "style-src-elem",
        "trusted-types",
        "upgrade-insecure-requests",
        "worker-src",
    }
)
"""The directive names a report may name; any other is counted as `other`."""
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\s]+")

_INLINE_SCRIPT = re.compile(
    r"<script(?![^>]*\bsrc\s*=)[^>]*>(.*?)</script\s*>", re.IGNORECASE | re.DOTALL
)
_STATIC_STYLE = re.compile(r'\bstyle="([^"{}]*)"')
"""A style attribute written whole into the page or into a template of the build's scripts: a
template is parsed as HTML when a component is first drawn, and the browser checks its
attributes against the policy then. A style a component computes is set through the style
object, which the policy does not check (ADR-0341, as measured)."""


class BuildMismatch(RuntimeError):
    """The page's inline scripts are not the ones the build hashed."""


def _hash(text: str) -> str:
    return "sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode()


def inline_hashes(page: str) -> list[str]:
    """The CSP hash source of each inline script of the page, in the page's order. The same
    expression as `web/scripts/csp.js`: the text between the tags, as UTF-8, SHA-256, base64."""
    return [_hash(text) for text in _INLINE_SCRIPT.findall(page)]


def style_hashes(texts: list[str]) -> list[str]:
    """The hash source of every distinct style attribute written whole into these texts, sorted.
    The same expression as `web/scripts/csp.js`."""
    return sorted({_hash(value) for text in texts for value in _STATIC_STYLE.findall(text)})


def hashes(directory: Path) -> dict[str, list[str]]:
    """The hashes of the built page's inline scripts and of the style attributes written whole
    into the page or the build's scripts, checked against what the build wrote. Without the
    build's file the build's own are taken; with it, a difference refuses the start."""
    page = (directory / "index.html").read_text(encoding="utf-8")
    scripts = sorted((directory / "_app").rglob("*.js")) if (directory / "_app").is_dir() else []
    found = {
        "script-src": inline_hashes(page),
        "style-src-attr": style_hashes([page, *(f.read_text("utf-8") for f in scripts)]),
    }
    written = directory / RECORDED_HASHES
    if written.is_file():
        built = json.loads(written.read_text(encoding="utf-8"))
        for directive, mine in found.items():
            theirs = built.get(directive, [])
            if sorted(theirs) != sorted(mine):
                raise BuildMismatch(
                    f"{written}: the build hashed {theirs} for {directive}, the build's files "
                    f"hash to {mine}; build the web app again (npm run build)"
                )
    return found


def policy(base: str, found: dict[str, list[str]]) -> str:
    """The policy the page carries. `base` is the instance's prefix, empty at the root. A style
    attribute the build writes whole is allowed by its hash alone (`'unsafe-hashes'`); every
    other style attribute is reported."""
    script_src = " ".join(["'self'", *(f"'{h}'" for h in found.get("script-src", []))])
    styles = found.get("style-src-attr", [])
    directives = [
        "default-src 'self'",
        f"script-src {script_src}",
        "style-src 'self'",
    ]
    if styles:
        directives.append(
            "style-src-attr " + " ".join(["'unsafe-hashes'", *(f"'{h}'" for h in styles)])
        )
    directives += [
        "form-action 'self'",
        "object-src 'none'",
        "base-uri 'none'",
        "frame-ancestors 'none'",
        f"report-uri {base}{REPORT_PATH}",
    ]
    return "; ".join(directives)


def _origin(blocked: object) -> str:
    """Where a refused resource came from, without its path: `inline`, `eval`, a scheme, or a
    scheme and host; without control characters, and at most `ORIGIN_LIMIT` long."""
    if not isinstance(blocked, str) or not blocked:
        return "none"
    if blocked in ("inline", "eval", "self", "wasm-eval", "trusted-types-policy"):
        return blocked
    try:
        parts = urlsplit(_CONTROL.sub("", blocked))
        found = f"{parts.scheme}://{parts.netloc}" if parts.netloc else parts.scheme
    except ValueError:
        return "other"
    return _CONTROL.sub("", found)[:ORIGIN_LIMIT] or "other"


def _directive(named: object) -> str:
    """One of the policy's directive names, or `other`."""
    word = str(named).split(" ")[0].strip().lower()
    return word if word in DIRECTIVES else "other"


def kinds_of(body: Any) -> list[tuple[str, str]]:
    """The kinds of the reports in one body, as `(directive, origin)`: the `report-uri` form
    (`{"csp-report": {...}}`) and the Reporting API's form (a list of `{"body": {...}}`)."""
    if isinstance(body, dict) and isinstance(body.get("csp-report"), dict):
        found = [body["csp-report"]]
    elif isinstance(body, list):
        found = [r.get("body") for r in body if isinstance(r, dict)]
    else:
        return [("unreadable", "none")]
    kinds: list[tuple[str, str]] = []
    for one in found:
        if not isinstance(one, dict):
            kinds.append(("unreadable", "none"))
            continue
        directive = one.get("effective-directive") or one.get("effectiveDirective")
        directive = directive or one.get("violated-directive") or "unknown"
        blocked = one.get("blocked-uri") or one.get("blockedURL")
        kinds.append((_directive(directive), _origin(blocked)))
    return kinds


class Reports:
    """How many reports of each kind this process received since it started."""

    def __init__(self, clock: Any = time.monotonic) -> None:
        self.counts: Counter[tuple[str, str]] = Counter()
        self._clock = clock
        self._minute = clock()
        self._read = 0

    def admitted(self) -> bool:
        """Whether one more report is read in this minute; one that is not counts as
        `dropped`."""
        now = self._clock()
        if now - self._minute >= 60:
            self._minute, self._read = now, 0
        self._read += 1
        if self._read > PER_MINUTE:
            self.counts[("dropped", "none")] += 1
            return False
        return True

    def count(self, kind: tuple[str, str]) -> None:
        if kind not in self.counts and len(self.counts) >= KINDS_LIMIT:
            kind = ("other", "none")
        if kind not in self.counts:
            log.warning("csp.report", directive=kind[0], blocked=kind[1])
        self.counts[kind] += 1


def mount(app: FastAPI, base: str, directory: Path) -> str:
    """Add the report route and answer the policy the web app's page carries."""
    reports = Reports()
    app.state.csp_reports = reports

    async def report(request: Request) -> Response:
        kind = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if kind not in REPORT_TYPES:
            return Response(status_code=415)
        if not reports.admitted():
            return Response(status_code=204)
        body = b""
        async for chunk in request.stream():
            body += chunk
            if len(body) > REPORT_LIMIT:
                reports.count(("oversized", "none"))
                return Response(status_code=204)
        try:
            parsed = json.loads(body)
        except ValueError:
            parsed = None
        for one in kinds_of(parsed):
            reports.count(one)
        return Response(status_code=204)

    app.add_api_route(f"{base}{REPORT_PATH}", report, methods=["POST"], include_in_schema=False)
    return policy(base, hashes(directory))

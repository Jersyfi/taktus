"""The instance the smoke crawl loads the web app from (lane `web-smoke`, ADR-0341, NTC-0303).

The image is built from this checkout and started with its database under a compose project of
its own, on a port of its own, so that no other instance on the machine is touched. It is seeded
as a person installs one: `taktusctl first start` creates the tenant and its administrator; the
administrator's role is granted `tenant.administer` on the command line; a second identity, a
viewer with a role and no right, is added, and a third, a clerk whose roles an administrative
plan changes (`test_key_sheets.py`); and through the HTTP surface the administrator takes
the first process the gallery offers and rehearses it, which makes one run.

The account keys are test values of this instance alone; they reach neither the output nor a
file. The containers are stopped at the end; every volume stays, as every volume does
(CLAUDE.md §9), and a later crawl reuses them: the tenant exists then, and the keys are issued
again. `TAKTUS_SMOKE_KEEP=1` leaves the containers running for a look by hand.

Needs Docker with the compose plugin and the Chromium of `make browser`. Where either is missing
the crawl fails and says so: a smoke lane that goes green because it could not look is broken.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, sync_playwright

ROOT = Path(__file__).resolve().parents[3]
COMPOSE = ROOT / "deploy" / "docker" / "compose.yml"
PROJECT = os.environ.get("TAKTUS_SMOKE_PROJECT", "taktus-smoke")
PORT = os.environ.get("TAKTUS_SMOKE_PORT", "18491")
IMAGE = os.environ.get("TAKTUS_SMOKE_IMAGE", "taktus-smoke:local")
"""A tag of its own: building `taktus:local` would replace the image another project on this
machine runs."""
ADMIN = "idn_admin"
VIEWER = "idn_viewer"
CLERK = "idn_clerk"
ADMIN_ROLE = "administrator"
VIEWER_ROLE = "viewer"
CLERK_ROLE = "clerk"
KEY = re.compile(r"(tka_[A-Za-z0-9_\-]+)")


@dataclass
class Instance:
    """The running instance, its two identities' keys, and the identifiers the parametrised
    routes are opened with."""

    base: str
    keys: dict[str, str]
    ids: dict[str, str] = field(default_factory=dict)
    seconds: dict[str, float] = field(default_factory=dict)

    @property
    def app(self) -> str:
        return f"{self.base}/app/"


def _environment() -> dict[str, str]:
    return {
        **os.environ,
        "TAKTUS_HTTP_PORT": PORT,
        "TAKTUS_IMAGE": IMAGE,
        "TAKTUS_BACKUP_IMAGE": f"{IMAGE.rsplit(':', 1)[0]}-backup:local",
    }


def _compose(*arguments: str, capture: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 — fixed commands of this repository
        ["docker", "compose", "-f", str(COMPOSE), "-p", PROJECT, *arguments],  # noqa: S607
        cwd=ROOT,
        env=_environment(),
        text=True,
        capture_output=capture,
        check=False,
    )


def _taktusctl(*arguments: str) -> str:
    done = _compose("exec", "-T", "taktus", "taktusctl", *arguments, capture=True)
    if done.returncode != 0:
        shown = KEY.sub("tka_…", done.stderr + done.stdout)
        raise AssertionError(f"taktusctl {arguments[:2]} failed: {shown[-800:]}")
    return done.stdout


def _key(output: str) -> str:
    found = KEY.search(output)
    assert found, "taktusctl printed no account key"
    return found.group(1)


def _http(method: str, url: str, key: str, body: Any = None) -> Any:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method)  # noqa: S310 — our instance
    request.add_header("Authorization", f"Bearer {key}")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(request, timeout=30) as answer:  # noqa: S310
        raw = answer.read()
    return json.loads(raw) if raw else None


def _first(found: Any, *keys: str) -> str | None:
    """The `id` of the first entry of the first list found under one of `keys`."""
    if isinstance(found, dict):
        for key in keys:
            listed = found.get(key)
            if isinstance(listed, list) and listed and isinstance(listed[0], dict):
                value = listed[0].get("id")
                return str(value) if value is not None else None
    if isinstance(found, list) and found and isinstance(found[0], dict):
        value = found[0].get("id")
        return str(value) if value is not None else None
    return None


def _seed(base: str) -> tuple[dict[str, str], dict[str, str]]:
    made = _taktusctl("first", "start", "--name", "Smoke", "--address", f"{base}/app/")
    tenant = made.splitlines()[0].removeprefix("tenant ").strip()
    admin = (
        _key(made)
        if KEY.search(made)
        else _key(_taktusctl("identity", "key", ADMIN, "--tenant", tenant))
    )
    _taktusctl("identity", "roles", ADMIN, "--role", ADMIN_ROLE, "--tenant", tenant)
    _taktusctl(
        "identity", "grant", "--role", ADMIN_ROLE, "--right", "tenant.administer",
        "--tenant", tenant,
    )  # fmt: skip
    added = _taktusctl("identity", "add", VIEWER, "--role", VIEWER_ROLE, "--tenant", tenant)
    viewer = (
        _key(added)
        if KEY.search(added)
        else _key(_taktusctl("identity", "key", VIEWER, "--tenant", tenant))
    )
    keys = {ADMIN: admin, VIEWER: viewer}
    # The identity an administrative plan changes the roles of; its role is set back on every
    # seed, so that a crawl reusing the volumes starts from the same roles.
    _taktusctl("identity", "add", CLERK, "--role", CLERK_ROLE, "--tenant", tenant)
    _taktusctl("identity", "roles", CLERK, "--role", CLERK_ROLE, "--tenant", tenant)

    gallery = _http("GET", f"{base}/gallery", admin)
    chosen = next(
        (b["id"], p["id"])
        for b in gallery["blueprints"]
        for p in b["processes"]
        if "refused" not in p
    )
    blueprint, process = chosen
    proposal = _http("POST", f"{base}/gallery/{blueprint}/{process}/proposals", admin, {})["id"]
    rehearsed = _http(
        "POST", f"{base}/processes/{process}/proposals/{proposal}/rehearse", admin, {}
    )
    run = rehearsed["run"]
    step = "step"
    for _ in range(30):
        level = _http("GET", f"{base}/levels/runs/{run}", admin)
        steps = level.get("steps") if isinstance(level, dict) else None
        if isinstance(steps, list) and steps:
            step = str(steps[0].get("id") or steps[0].get("step_id") or step)
            break
        time.sleep(1)
    ids = {"blueprint": blueprint, "process": process, "run": run, "step": step}
    for name, path, keys_of in (
        ("change", "/changes/recent", ("changes",)),
        ("report", "/owner/reports", ("reports",)),
        ("stream", "/streams", ("streams",)),
        ("trial", "/trials", ("trials",)),
    ):
        try:
            found = _first(_http("GET", f"{base}{path}", admin), *keys_of)
        except (urllib.error.URLError, ValueError):
            found = None
        ids[name] = found or "smoke-none"
    return keys, ids


def _ready(base: str, seconds: int) -> None:
    for _ in range(seconds):
        try:
            with urllib.request.urlopen(f"{base}/ready", timeout=5) as answer:  # noqa: S310
                if answer.status == 200:
                    return
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(1)
    raise AssertionError(f"{base}/ready did not answer 200 within {seconds} s")


@pytest.fixture(scope="session")
def browser() -> Iterator[Browser]:
    """One Chromium for every test of the lane: a second driver started beside the first would
    find its loop running."""
    with sync_playwright() as playwright:
        launched = playwright.chromium.launch()
        try:
            yield launched
        finally:
            launched.close()


@pytest.fixture(scope="session")
def instance() -> Iterator[Instance]:
    base = f"http://127.0.0.1:{PORT}"
    started = time.monotonic()
    secrets = subprocess.run(  # noqa: S603
        [str(ROOT / "deploy" / "docker" / "secrets.sh")], cwd=ROOT, capture_output=True,
        text=True, check=False,
    )  # fmt: skip
    assert secrets.returncode == 0, secrets.stderr
    built = _compose("build", "taktus")
    assert built.returncode == 0, "the image did not build"
    image = time.monotonic()
    up = _compose("up", "--detach", "--wait", "taktus")
    assert up.returncode == 0, "the instance did not become ready"
    _ready(base, 120)
    ready = time.monotonic()
    try:
        keys, ids = _seed(base)
        seeded = time.monotonic()
        yield Instance(
            base=base,
            keys=keys,
            ids=ids,
            seconds={
                "image": round(image - started, 1),
                "start": round(ready - image, 1),
                "seed": round(seeded - ready, 1),
            },
        )
    finally:
        if os.environ.get("TAKTUS_SMOKE_KEEP") != "1":
            _compose("stop")

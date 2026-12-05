#!/usr/bin/env python3
"""`make start`: install Taktus on one machine in one command, and measure the time to a first
rehearsed process (UC-10.4, ADR-0136 §6).

It writes the secrets and builds the image as `make up` does, starts the two containers until
the instance is ready, and runs `taktusctl first start`, which creates the first tenant and its
first person, who holds the roles `owner` and `administrator`. The account key is printed once,
where this command's output is a terminal or `--show-key` asks for it, so that it never reaches
a file the output was sent to by default. Then it keeps a clock: every five seconds it
asks `taktusctl first rehearsal` whether the tenant's first rehearsal has finished. When it has,
it prints the time since this command started, stage by stage, and writes what it measured to
`deploy/docker/first-process.json` (git ignores it). Ctrl-C stops the clock; Taktus keeps
running.

The record holds times, the machine's system, architecture and processor count, and whether
the time was within ten minutes. It never holds the account key, and it names no person.

Needs only what `make up` needs: docker with the compose plugin, and python3. Standard library
only. Exit code 0 once the rehearsal finished; 1 where it did not before `--give-up-after`; 2
where a stage of the install failed; 130 when the clock was stopped.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
COMPOSE_YAML = ROOT / "deploy" / "docker" / "compose.yml"
CONNECTORS_YAML = ROOT / "deploy" / "docker" / "compose.connectors.yml"
"""The operator's further connectors, written from connectors.json (connectors.py)."""
RECORD = ROOT / "deploy" / "docker" / "first-process.json"
TEN_MINUTES = 600
POLL_SECONDS = 5


def now() -> datetime:
    return datetime.now(UTC)


def port_of(given: str | None) -> str:
    """The published port: given, from the environment, from deploy/docker/.env, or 8080."""
    if given:
        return given
    if os.environ.get("TAKTUS_HTTP_PORT"):
        return os.environ["TAKTUS_HTTP_PORT"]
    settings = ROOT / "deploy" / "docker" / ".env"
    if settings.is_file():
        for line in settings.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "TAKTUS_HTTP_PORT" and value.strip():
                return value.strip()
    return "8080"


class Install:
    def __init__(self, project: str | None, port: str) -> None:
        self.project = project
        self.compose = ["docker", "compose", "-f", str(COMPOSE_YAML)]
        if CONNECTORS_YAML.is_file():
            self.compose += ["-f", str(CONNECTORS_YAML)]
        if project:
            self.compose += ["-p", project]
        self.environment = {**os.environ, "TAKTUS_HTTP_PORT": port}

    def on_the_host(self) -> str:
        """How a person runs `taktusctl` in this instance from the repository's directory, as
        the installation guide writes it."""
        files = [COMPOSE_YAML, *([CONNECTORS_YAML] if CONNECTORS_YAML.is_file() else [])]
        named = " ".join(f"-f {f.relative_to(ROOT)}" for f in files)
        project = f" -p {self.project}" if self.project else ""
        return f"docker compose {named}{project} exec taktus taktusctl"

    def run(self, *arguments: str, capture: bool = False) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603 — fixed commands of this repository
            list(arguments),
            cwd=ROOT,
            env=self.environment,
            text=True,
            capture_output=capture,
            check=False,
        )

    def taktusctl(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return self.run(
            *self.compose, "exec", "-T", "taktus", "taktusctl", *arguments, capture=True
        )


KEY_LINE = "Your account key, shown once — keep it like a password: "
"""How `taktusctl first start` begins the key's line (`first_command.KEY_LINE`)."""


def shows_key(asked: bool) -> bool:
    """Whether the account key is printed: where the output is a person's terminal, or where
    the caller asked for it. Shared with the cluster's `deploy/k8s/start.py` (ADR-0228)."""
    return asked or sys.stdout.isatty()


def first_start(
    taktusctl: Callable[..., subprocess.CompletedProcess[str]],
    name: str,
    address: str,
    *,
    show_key: bool,
    on_the_host: str,
) -> tuple[subprocess.CompletedProcess[str], str, list[str]]:
    """`taktusctl first start`, asked for the key only where it is shown. The answer, the
    tenant it names, and the lines to print, never a key's line where none is shown. A
    command the lines name is written as it is typed on the host: `on_the_host` runs
    `taktusctl` in the instance."""
    asked = ["--show-key"] if show_key else []
    made = taktusctl("first", "start", "--name", name, "--address", address, *asked)
    lines = made.stdout.splitlines()
    tenant = lines[0].removeprefix("tenant ").strip() if lines else ""
    told = [
        line.replace("taktusctl ", f"{on_the_host} ")
        for line in lines[1:]
        if show_key or not line.startswith(KEY_LINE)
    ]
    return made, tenant, told


def stage(name: str, result: subprocess.CompletedProcess[str]) -> None:
    if result.returncode != 0:
        if result.stderr:
            sys.stderr.write(result.stderr)
        print(f"start: {name} failed (exit code {result.returncode}); Taktus is not installed")
        sys.exit(2)


def seconds(start: datetime, end: datetime | None) -> float | None:
    return None if end is None else round((end - start).total_seconds(), 1)


def wait_for_rehearsal(
    taktusctl: Callable[..., subprocess.CompletedProcess[str]],
    tenant: str,
    started: datetime,
    give_up_after: float | None,
    poll_seconds: float = POLL_SECONDS,
) -> tuple[dict[str, str | None], datetime | None, bool]:
    """The clock (ADR-0136 §6): asks `taktusctl first rehearsal` until the tenant's first
    rehearsal has finished, or the time to give up has passed, or a person stopped it. What it
    read last, when the rehearsal finished, and whether the clock was stopped by hand. Shared
    with the cluster's `deploy/k8s/start.py` (ADR-0228)."""
    reading: dict[str, str | None] = {}
    try:
        while True:
            answer = taktusctl("first", "rehearsal", "--tenant", tenant)
            if answer.returncode == 0 and answer.stdout.strip():
                reading = json.loads(answer.stdout.strip().splitlines()[-1])
                if reading.get("rehearsal_finished_at"):
                    finished = datetime.fromisoformat(str(reading["rehearsal_finished_at"]))
                    return reading, finished, False
            elapsed = (now() - started).total_seconds()
            if give_up_after is not None and elapsed > give_up_after:
                return reading, None, False
            time.sleep(poll_seconds)
    except KeyboardInterrupt:
        return reading, None, True


def machine() -> dict[str, object]:
    return {
        "system": platform.system(),
        "release": platform.release(),
        "architecture": platform.machine(),
        "processors": os.cpu_count(),
    }


def told(record: dict[str, Any], path: str, *, stopped: bool, before: bool) -> int:
    """The measurement written and said; the exit code of the clock."""
    Path(path).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    total = record["seconds"]["total"]
    if stopped:
        print(f"\nstart: the clock was stopped; Taktus keeps running. Written: {path}")
        return 130
    if before:
        print("\nstart: this tenant's first rehearsal finished before; nothing was measured.")
        return 0
    if total is None:
        print(f"\nstart: no rehearsal finished in time. Written: {path}")
        return 1
    minutes, rest = divmod(int(total), 60)
    print(f"\nstart: your first rehearsal finished {minutes} min {rest} s after the install began.")
    for name, value in record["seconds"].items():
        print(f"  {name:<18} {value} s")
    print(f"Written: {path}")
    return 0


def main() -> int:
    # Each line reaches the person, or the file the output goes to, as it is printed: the key
    # and the instructions must not wait in a buffer behind the clock.
    sys.stdout.reconfigure(line_buffering=True)  # type: ignore[union-attr]
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", default="My organisation", help="the first tenant's name")
    parser.add_argument("--project", default=None, help="a compose project of its own")
    parser.add_argument("--port", default=None, help="the port the web app is published on")
    parser.add_argument("--record", default=str(RECORD), help="where the measurement is written")
    parser.add_argument("--give-up-after", type=float, default=None, help="seconds; none: wait")
    parser.add_argument(
        "--show-key",
        action="store_true",
        help="print the account key even where the output is not a terminal",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="build as on a new machine: pull the base images, use no cached layer",
    )
    options = parser.parse_args()
    port = port_of(options.port)
    connectors = [sys.executable, str(ROOT / "deploy" / "docker" / "connectors.py")]
    stage(
        "configuring the connectors",
        subprocess.run(connectors, capture_output=True, text=True, check=False),  # noqa: S603
    )
    install = Install(options.project, port)
    address = f"http://localhost:{port}/app/"
    marks: dict[str, datetime] = {"started": now()}
    print("start: installing Taktus. The first build of the image takes several minutes.")

    stage("writing the secrets", install.run(str(ROOT / "deploy" / "docker" / "secrets.sh")))
    store = [sys.executable, str(ROOT / "deploy" / "docker" / "secret_store.py")]
    stage("reading the secret store", install.run(*store))
    fresh = ["--no-cache", "--pull"] if options.no_cache else []
    if os.environ.get("TAKTUS_IMAGE"):
        # Published images, a release's: pulled, nothing built (ADR-0222).
        stage("pulling the images", install.run(*install.compose, "pull", "taktus", "backup"))
    else:
        stage("building the image", install.run(*install.compose, "build", *fresh, "taktus"))
    marks["image_built"] = now()
    stage("starting the containers", install.run(*install.compose, "up", "--detach", "--wait"))
    marks["ready"] = now()
    made, tenant, lines = first_start(
        install.taktusctl,
        options.name,
        address,
        show_key=shows_key(options.show_key),
        on_the_host=install.on_the_host(),
    )
    stage("creating the first tenant", made)
    marks["tenant_ready"] = now()
    print("\n".join(lines))
    print(
        "\nIn the web app, open the gallery, choose a first process and rehearse it. The clock "
        "runs until that rehearsal has finished. Ctrl-C stops the clock; Taktus keeps running."
    )

    reading, finished, stopped = wait_for_rehearsal(
        install.taktusctl, tenant, marks["started"], options.give_up_after
    )
    started_rehearsal = reading.get("rehearsal_started_at")
    rehearsal_started = None if not started_rehearsal else datetime.fromisoformat(started_rehearsal)
    before = finished is not None and finished < marks["started"]
    total = None if finished is None or before else seconds(marks["started"], finished)
    record = {
        "measures": "from the install command to the end of the first rehearsal (UC-10.4)",
        "started_at": marks["started"].isoformat(),
        "stages": {
            "image_built_at": marks["image_built"].isoformat(),
            "ready_at": marks["ready"].isoformat(),
            "tenant_ready_at": marks["tenant_ready"].isoformat(),
            "rehearsal_started_at": started_rehearsal,
            "rehearsal_finished_at": None if finished is None else finished.isoformat(),
        },
        "seconds": {
            "image": seconds(marks["started"], marks["image_built"]),
            "start": seconds(marks["image_built"], marks["ready"]),
            "first_start": seconds(marks["ready"], marks["tenant_ready"]),
            "to_the_rehearsal": seconds(marks["tenant_ready"], rehearsal_started),
            "rehearsal": None
            if rehearsal_started is None
            else seconds(rehearsal_started, finished),
            "total": total,
        },
        "within_ten_minutes": total is not None and total <= TEN_MINUTES,
        "build_cache": "none" if options.no_cache else "the machine's",
        "rehearsal_run": reading.get("run"),
        "finished_before_this_start": before,
        "clock_stopped_by_hand": stopped,
        "machine": machine(),
    }
    return told(record, options.record, stopped=stopped, before=before)


if __name__ == "__main__":
    sys.exit(main())

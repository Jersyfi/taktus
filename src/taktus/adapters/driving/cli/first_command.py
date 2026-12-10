"""`taktusctl first`: the first start of a new instance, and its clock (UC-10.4, ADR-0136 §6).

`start` makes a new instance usable from the web app alone. On an instance that serves no
tenant but `default`, it creates a tenant and the identity `idn_admin` in it. That first person
holds the roles `owner` and `administrator`, and the role `administrator` is granted the rights
an administrator needs in the web app (ADR-0136 §6, DEC-0245). The three rights of a process are
not granted: holding one would change registration for every other person of the tenant
(ADR-0257 §2). The account key is printed once, with the web app's address, where the output is
a terminal or the caller asked for it with `--show-key`; it never reaches a file by default. On
an instance that serves another tenant already, it creates and grants nothing, and names the
oldest such tenant. `make start` runs it after the instance is ready, so that a person new to
Taktus types no further command.

`rehearsal` prints, as one JSON object, when the tenant's first rehearsal of a proposal started
and when the first one finished, from the runs' own records; `null` for what has not happened
yet. `make start`'s clock reads it until the rehearsal has finished.

The command line authenticates by holding the instance's state, as `taktusctl identity` does:
whoever can run it against the database is the instance's administrator (ADR-0040 §6).
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated, Any

import typer

from taktus.adapters.driving.cli.run_command import (
    DEFAULT_STATE_DIR,
    DEFAULT_TENANT,
    DEFAULT_WORKER,
)
from taktus.adapters.driving.cli.wiring import NotOperable, Services, Wiring
from taktus.components.identity.application.service import IdentityError, TenantError
from taktus.components.identity.domain.model import Right
from taktus.components.run.domain.model import RunState

first = typer.Typer(help="The first start of a new instance.", no_args_is_help=True)

ADMINISTRATOR = "idn_admin"
"""The identity `start` adds: the name the installation guide uses."""

OWNER = "owner"
"""The role the product addresses the tenant's own decisions to (ADR-0042)."""
ADMINISTRATOR_ROLE = "administrator"
"""The role that administers the tenant in the web app (organising.md)."""
ADMINISTRATOR_RIGHTS = (
    Right.ADMINISTER,
    Right.SHAPE_STRUCTURE,
    Right.COMPANY_PROJECT,
    Right.STEER_RUN,
)
"""What an administrator needs in the web app: identities, keys, roles and rights; the
structure; a project for the whole company; pausing or cancelling any run. Never one of the three
rights of a process, which are asked for once any role holds one (ADR-0257 §2)."""

KEY_LINE = "Your account key, shown once — keep it like a password: "
"""How the key's line begins; `make start` and its verification read it."""
NOT_SHOWN = "Your account key is not shown: this output is not a terminal."
"""How the line begins that replaces the key's; the start scripts name their own command."""

StateDir = Annotated[
    Path,
    typer.Option("--state-dir", envvar="TAKTUS_STATE_DIR", help="Where the state is written."),
]


def _with[T](ctx: typer.Context, state_dir: Path, act: Callable[[Services], Awaitable[T]]) -> T:
    wiring: Wiring = ctx.obj
    where = Path(os.path.expanduser(state_dir))

    async def opened() -> T:
        async with wiring.services(state_dir=where, worker_endpoint=DEFAULT_WORKER) as services:
            return await act(services)

    try:
        return asyncio.run(opened())
    except (TenantError, IdentityError, NotOperable) as error:
        typer.echo(f"error: {error}", err=True)
        raise typer.Exit(code=2) from error


@first.command("start")
def start(
    ctx: typer.Context,
    name: Annotated[
        str, typer.Option("--name", help="The new tenant's display name.")
    ] = "My organisation",
    address: Annotated[
        str,
        typer.Option("--address", help="The web app's address, as the person opens it."),
    ] = "http://localhost:8080/app/",
    show_key: Annotated[
        bool,
        typer.Option(
            "--show-key",
            help="Print the account key even where the output is not a terminal.",
        ),
    ] = False,
    state_dir: StateDir = Path(DEFAULT_STATE_DIR),
) -> None:
    """Create the first tenant and its first person, owner and administrator, once, and print
    how to sign in."""

    async def act(services: Services) -> tuple[str, str | None, tuple[Right, ...]]:
        served = [t for t in await services.tenants.every() if t.id != DEFAULT_TENANT]
        if served:
            return served[0].id, None, await _repaired(services, [t.id for t in served])
        created = await services.tenants.create(name)
        _, key = await services.identities.add(
            created.id, ADMINISTRATOR, (created.id,), roles=(OWNER, ADMINISTRATOR_ROLE)
        )
        for right in ADMINISTRATOR_RIGHTS:
            await services.identities.grant(created.id, ADMINISTRATOR_ROLE, right, by=ADMINISTRATOR)
        return created.id, key, ()

    tenant, key, repaired = _with(ctx, state_dir, act)
    typer.echo(f"tenant {tenant}")
    renewed = f"taktusctl identity key {ADMINISTRATOR} --tenant {tenant}"
    if key is None:
        typer.echo(
            f"This instance serves a tenant already; nothing was created. A new key for "
            f"{ADMINISTRATOR}: {renewed}"
        )
        if repaired:
            typer.echo(
                f"Repaired: the role {ADMINISTRATOR_ROLE} was granted "
                f"{', '.join(r.value for r in repaired)}, which an earlier first start had "
                "left out."
            )
        return
    if show_key or sys.stdout.isatty():
        typer.echo(f"{KEY_LINE}{key}")
        typer.echo(f"Open {address} in your browser and sign in with it.")
    else:
        typer.echo(f"{NOT_SHOWN} In a terminal, {renewed} issues a new one.")
        typer.echo(f"Open {address} in your browser and sign in with that key.")
    typer.echo(
        f"You are this organisation's {OWNER} and its {ADMINISTRATOR_ROLE}. In the web app, "
        "you add people and issue keys under Administration, read the instance under "
        "Operation, tab Health, and shape the Structure."
    )


async def _repaired(services: Services, served: list[str]) -> tuple[Right, ...]:
    """The rights of the role `administrator` an interrupted first start left out, granted
    now. Only where the instance serves one tenant besides `default` and its identity
    `idn_admin` holds the role `administrator`: that is the tenant `first start` created.
    Anywhere else nothing is granted (ADR-0136 §6)."""
    if len(served) != 1:
        return ()
    tenant = served[0]
    first_person = await services.identities.identity(tenant, ADMINISTRATOR)
    if first_person is None or ADMINISTRATOR_ROLE not in first_person.roles:
        return ()
    held = {
        right
        for granted in await services.identities.granted(tenant)
        if granted.id == ADMINISTRATOR_ROLE
        for right in granted.rights
    }
    missing = tuple(r for r in ADMINISTRATOR_RIGHTS if r not in held)
    for right in missing:
        await services.identities.grant(tenant, ADMINISTRATOR_ROLE, right, by=ADMINISTRATOR)
    return missing


@first.command("rehearsal")
def rehearsal(
    ctx: typer.Context,
    tenant: Annotated[str, typer.Option("--tenant", help="The tenant to read.")],
    state_dir: StateDir = Path(DEFAULT_STATE_DIR),
) -> None:
    """When the tenant's first rehearsal of a proposal started and finished, as JSON."""

    async def act(services: Services) -> dict[str, Any]:
        async with services.work.transaction(tenant):
            runs = [
                r
                for r in await services.runs.list(tenant)
                if r.rehearsal and "@proposal-" in r.process_version
            ]
        started = min(runs, key=lambda r: r.created_at, default=None)
        done = [r for r in runs if r.state is RunState.FINISHED]
        finished = min(done, key=lambda r: r.updated_at, default=None)
        return {
            "tenant": tenant,
            "rehearsal_started_at": None if started is None else started.created_at.isoformat(),
            "rehearsal_finished_at": None if finished is None else finished.updated_at.isoformat(),
            "run": None if finished is None else finished.id,
        }

    typer.echo(json.dumps(_with(ctx, state_dir, act)))

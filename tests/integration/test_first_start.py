"""The first start of a new instance, and the clock's reading (UC-10.4, ADR-0136 §6, #405).

`taktusctl first start` on a database that serves no tenant but `default` creates a tenant and
its first person. That person holds the roles `owner` and `administrator`, and the role
`administrator` holds the rights an administrator needs in the web app, never one of the three
rights of a process (DEC-0245). The account key is printed once where the output is a terminal
or `--show-key` asks for it; here the output is a pipe. Run again, the command creates and
grants nothing and names the same tenant. On an instance that serves a tenant already, it
creates and grants nothing either. A second run repairs what an interrupted one left out: a
right of the role `administrator` missing in the one tenant whose `idn_admin` holds that role.
`taktusctl first rehearsal` reads, as JSON, that no rehearsal has run yet. The database is the
test's own, as for the tenant registry: the shared one holds other tests' tenants.
"""

from __future__ import annotations

import json
import os
import pty
import subprocess
from typing import Any

from sqlalchemy import create_engine, text

from taktus.adapters.driven.postgres.url import for_sqlalchemy

from .test_first_slice import PLAIN, taktusctl
from .test_tenant_registry import own_database, tenant_command

__all__ = ["own_database"]

ADMINISTERING = "administrator: project.company, run.steer, structure.shape, tenant.administer"


def command(url: str, *arguments: str) -> subprocess.CompletedProcess[str]:
    environment = {**os.environ, **PLAIN, "TAKTUS_DATABASE_URL": url}
    return subprocess.run(  # noqa: S603 — our own entry point, fixed arguments
        [taktusctl(), *arguments],
        capture_output=True,
        text=True,
        env=environment,
        check=False,
    )


def first(url: str, *arguments: str) -> subprocess.CompletedProcess[str]:
    return command(url, "first", *arguments)


def stored(url: str, tenant: str) -> dict[str, Any]:
    """The identities' roles and the ledger's kinds of identity entries, read as the tenant."""
    engine = create_engine(for_sqlalchemy(url))
    with engine.begin() as connection:
        connection.execute(text("SELECT set_config('taktus.tenant', :t, true)"), {"t": tenant})
        roles = {
            row.id: list(row.roles)
            for row in connection.execute(
                text("SELECT id, roles FROM identity WHERE tenant = :t"), {"t": tenant}
            )
        }
        kinds = [
            row.kind
            for row in connection.execute(
                text(
                    "SELECT kind FROM ledger_entry WHERE tenant = :t AND kind LIKE 'identity.%' "
                    "ORDER BY seq"
                ),
                {"t": tenant},
            )
        ]
    engine.dispose()
    return {"roles": roles, "kinds": kinds}


def test_the_first_start_creates_one_tenant_once_with_its_owner_and_administrator(
    own_database: str,
) -> None:
    made = first(own_database, "start", "--name", "The Jansens", "--show-key")
    assert made.returncode == 0, made.stderr
    lines = made.stdout.splitlines()
    tenant = lines[0].removeprefix("tenant ")
    assert tenant.startswith("tnt_"), made.stdout
    assert "shown once" in made.stdout and "tka_" in made.stdout
    assert "http://localhost:8080/app/" in made.stdout
    assert "owner and its administrator" in made.stdout
    rights = command(own_database, "identity", "rights", "--tenant", tenant)
    assert rights.returncode == 0, rights.stderr
    assert rights.stdout.splitlines() == [ADMINISTERING]
    assert "process." not in rights.stdout and "autonomy." not in rights.stdout
    before = stored(own_database, tenant)
    assert before["roles"] == {"idn_admin": ["owner", "administrator"]}
    assert before["kinds"].count("identity.created") == 1
    assert before["kinds"].count("identity.right_granted") == 4

    again = first(own_database, "start", "--show-key")
    assert again.returncode == 0, again.stderr
    assert again.stdout.splitlines()[0] == f"tenant {tenant}"
    assert "nothing was created" in again.stdout and "tka_" not in again.stdout
    assert stored(own_database, tenant) == before, "a second start grants nothing"
    read = first(own_database, "rehearsal", "--tenant", tenant)
    assert read.returncode == 0, read.stderr
    assert json.loads(read.stdout) == {
        "tenant": tenant,
        "rehearsal_started_at": None,
        "rehearsal_finished_at": None,
        "run": None,
    }


def test_the_key_is_not_printed_where_the_output_is_not_a_terminal(own_database: str) -> None:
    made = first(own_database, "start")
    assert made.returncode == 0, made.stderr
    tenant = made.stdout.splitlines()[0].removeprefix("tenant ")
    assert "tka_" not in made.stdout and "tka_" not in made.stderr
    assert "not shown" in made.stdout
    assert f"taktusctl identity key idn_admin --tenant {tenant}" in made.stdout


def test_an_instance_that_serves_a_tenant_already_gets_no_role_and_no_right(
    own_database: str,
) -> None:
    created = tenant_command(own_database, "create", "Existing GmbH")
    assert created.returncode == 0, created.stderr
    tenant = created.stdout.split()[1]
    made = first(own_database, "start", "--show-key")
    assert made.returncode == 0, made.stderr
    assert made.stdout.splitlines()[0] == f"tenant {tenant}"
    assert "nothing was created" in made.stdout and "tka_" not in made.stdout
    rights = command(own_database, "identity", "rights", "--tenant", tenant)
    assert rights.stdout.strip() == f"no role of {tenant} holds a right"
    assert stored(own_database, tenant) == {"roles": {}, "kinds": []}


def test_the_key_is_printed_where_the_output_is_a_terminal(own_database: str) -> None:
    environment = {**os.environ, **PLAIN, "TAKTUS_DATABASE_URL": own_database}
    leader, follower = pty.openpty()
    process = subprocess.Popen(  # noqa: S603 — our own entry point, fixed arguments
        [taktusctl(), "first", "start"],
        stdout=follower,
        stderr=subprocess.PIPE,
        env=environment,
    )
    os.close(follower)
    out = b""
    while True:
        try:
            chunk = os.read(leader, 4096)
        except OSError:
            break
        if not chunk:
            break
        out += chunk
    os.close(leader)
    process.wait(timeout=120)
    assert process.returncode == 0
    shown = out.decode()
    assert "shown once" in shown and "tka_" in shown and "not shown" not in shown


def test_a_second_start_grants_what_an_interrupted_one_left_out(own_database: str) -> None:
    made = first(own_database, "start")
    assert made.returncode == 0, made.stderr
    tenant = made.stdout.splitlines()[0].removeprefix("tenant ")
    for right in ("run.steer", "project.company"):
        taken = command(
            own_database, "identity", "withdraw", "--role", "administrator", "--right", right,
            "--tenant", tenant,
        )  # fmt: skip
        assert taken.returncode == 0, taken.stderr
    again = first(own_database, "start")
    assert again.returncode == 0, again.stderr
    assert "nothing was created" in again.stdout
    assert "Repaired: the role administrator was granted project.company, run.steer" in again.stdout
    rights = command(own_database, "identity", "rights", "--tenant", tenant)
    assert rights.stdout.splitlines() == [ADMINISTERING]
    third = first(own_database, "start")
    assert "Repaired" not in third.stdout, "a whole first start is not repaired again"


def test_nothing_is_repaired_where_idn_admin_does_not_hold_the_administrator_role(
    own_database: str,
) -> None:
    made = first(own_database, "start")
    tenant = made.stdout.splitlines()[0].removeprefix("tenant ")
    for arguments in (
        ("identity", "withdraw", "--role", "administrator", "--right", "run.steer"),
        ("identity", "roles", "idn_admin", "--role", "owner"),
    ):
        done = command(own_database, *arguments, "--tenant", tenant)
        assert done.returncode == 0, done.stderr
    again = first(own_database, "start")
    assert again.returncode == 0, again.stderr
    assert "Repaired" not in again.stdout
    rights = command(own_database, "identity", "rights", "--tenant", tenant)
    assert "run.steer" not in rights.stdout
